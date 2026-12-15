#!/usr/bin/env python3
"""Build the ARM menu extension using clang and pyelftools (no cross sysroot)."""
import argparse
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

ROOT = Path(__file__).resolve().parents[1]
BASE_SYMBOLS = {'draw': 0x22cb0, 'text': 0x23fec, 'ents': 0x44fa4,
                'ne': 0x44fac, 'sel': 0x44b98, 'fsm': 0x44b90}


def align(n, alignment):
    return (n+alignment-1)//alignment*alignment


def branch(site, target, link=True):
    delta = target-site-8
    assert delta % 4 == 0 and -(1 << 25) <= delta < (1 << 25)
    return (0xeb000000 if link else 0xea000000) | ((delta >> 2) & 0xffffff)


def build(binary, output):
    old = binary.read_bytes()
    if b'ROMENU_PANEL_V1' in old:
        raise ValueError('Menu is already extended; rebuild from its saved panel-base copy')
    with binary.open('rb') as handle:
        elf = ELFFile(handle)
        assert elf['e_machine'] == 'EM_ARM' and elf.little_endian
        symbols = {s.name: s['st_value'] for s in elf.get_section_by_name('.symtab').iter_symbols()}
        for name, address in BASE_SYMBOLS.items():
            if symbols.get(name) != address:
                raise ValueError(f'Unsupported native menu layout: {name}')
        plt = elf.get_section_by_name('.plt')
        rel = elf.get_section_by_name('.rel.plt')
        dyn = elf.get_section(rel['sh_link'])
        imports = {dyn.get_symbol(r['r_info_sym']).name: plt['sh_addr']+32+16*i
                   for i, r in enumerate(rel.iter_relocations())}
        # This menu uses 16-byte ARM PLT slots after a 32-byte resolver header.
        assert imports['snprintf'] == 0x24510
        symbols.update(imports)
        segments = list(elf.iter_segments())
        # Linux maps entire pages, not just each segment's byte range. Extending
        # .text toward the following data segment can silently be overwritten by
        # that segment's page mapping (and its RELRO protection). Give the payload
        # its own mapping after all original load segments instead. Move the
        # program-header table into an expanded read-only header mapping. Linux
        # 4.4 computes AT_PHDR from the first load address plus e_phoff, so merely
        # placing a relocated PT_PHDR in the extension mapping does not work.
        offset = align(len(old), 4096)
        mapping_base = align(max(s['p_vaddr']+s['p_memsz'] for s in segments
                                 if s['p_type']=='PT_LOAD'),4096)
        phoff, phsize = elf['e_phoff'], elf['e_phentsize']
        assert phsize==32
        table_size=(len(segments)+1)*phsize
        header_index=next(i for i,s in enumerate(segments) if s['p_type']=='PT_LOAD')
        header=segments[header_index]
        assert header['p_offset']==0 and header['p_flags']==4
        table_vaddr=header['p_vaddr']+offset
        header_size=offset+table_size
        next_load_page=min(s['p_vaddr']&~4095 for i,s in enumerate(segments)
                           if s['p_type']=='PT_LOAD' and i!=header_index)
        if align(header['p_vaddr']+header_size,4096)>next_load_page:
            raise ValueError('Not enough room for Linux 4.4-compatible ELF headers')
        payload_offset=align(offset+table_size,4096)
        base=mapping_base
        draw_start = symbols['draw']
        draw_size = next(s['st_size'] for s in elf.get_section_by_name('.symtab').iter_symbols()
                         if s.name == 'draw')
        def file_offset(address):
            for seg in segments:
                if seg['p_type'] == 'PT_LOAD' and seg['p_vaddr'] <= address < seg['p_vaddr']+seg['p_filesz']:
                    return seg['p_offset']+address-seg['p_vaddr']
            raise ValueError(hex(address))
        patches = []
        for site in range(draw_start, draw_start+draw_size, 4):
            instruction = struct.unpack_from('<I', old, file_offset(site))[0]
            if instruction >> 24 != 0xeb:
                continue
            displacement = (instruction & 0xffffff) << 2
            if displacement & (1 << 25):
                displacement -= 1 << 26
            target = site+8+displacement
            targets={symbols['text']:'menu_text', imports['SDL_RenderPresent']:'menu_present',
                     imports['SDL_SetRenderDrawColor']:'menu_color', imports['SDL_RenderCopy']:'menu_copy',
                     imports['SDL_RenderFillRect']:'menu_fill'}
            if target in targets:
                patches.append((site,file_offset(site),targets[target],True))
        assert sum(p[2] == 'menu_text' for p in patches) == 8
        assert sum(p[2] == 'menu_present' for p in patches) == 1
        assert sum(p[2] == 'menu_color' for p in patches) >= 2
        assert sum(p[2] == 'menu_copy' for p in patches) == 1
        assert sum(p[2] == 'menu_fill' for p in patches) == 5
        scan = next(s for s in elf.get_section_by_name('.symtab').iter_symbols() if s.name=='scan')
        for site in range(scan['st_value'],scan['st_value']+scan['st_size'],4):
            instruction=struct.unpack_from('<I',old,file_offset(site))[0]
            if instruction>>24!=0xeb:continue
            displacement=(instruction&0xffffff)<<2
            if displacement&(1<<25):displacement-=1<<26
            if site+8+displacement==imports['readdir']:
                patches.append((site,file_offset(site),'menu_readdir',True))
        assert sum(p[2] == 'menu_readdir' for p in patches) == 1
        main = next(s for s in elf.get_section_by_name('.symtab').iter_symbols() if s.name=='main')
        for site in range(main['st_value'],main['st_value']+main['st_size'],4):
            instruction=struct.unpack_from('<I',old,file_offset(site))[0]
            if instruction>>24!=0xeb:continue
            displacement=(instruction&0xffffff)<<2
            if displacement&(1<<25):displacement-=1<<26
            if site+8+displacement==imports['SDL_Delay']:
                patches.append((site,file_offset(site),'menu_delay',True))
        assert sum(p[2] == 'menu_delay' for p in patches) == 1
        # Redirect navigation callers, leaving original functions callable by the hooks.
        navigation={symbols['enter']:'menu_enter',symbols['act']:'menu_act',symbols['go_up']:'menu_up',symbols['draw']:'menu_draw'}
        for function in elf.get_section_by_name('.symtab').iter_symbols():
            if function['st_info']['type']!='STT_FUNC' or not function['st_size']:
                continue
            for site in range(function['st_value'],function['st_value']+function['st_size'],4):
                instruction=struct.unpack_from('<I',old,file_offset(site))[0]
                if instruction>>24 not in (0xea,0xeb):continue
                displacement=(instruction&0xffffff)<<2
                if displacement&(1<<25):displacement-=1<<26
                target=site+8+displacement
                if target in navigation:patches.append((site,file_offset(site),navigation[target],instruction>>24==0xeb))
        for name in navigation.values():
            assert any(p[2]==name for p in patches),name
        assert sum(p[2]=='menu_draw' for p in patches)==2
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            header = '\n'.join(f'#define ADDR_{name} 0x{addr:x}u' for name, addr in symbols.items()
                               if name.isidentifier())
            (work/'romenu_addresses.h').write_text(header+'\n')
            obj_path = work/'panel.o'
            subprocess.run(['clang', '--target=armv7-linux-gnueabihf', '-marm', '-mfpu=neon',
                            '-mfloat-abi=hard', '-Os', '-ffreestanding', '-fno-builtin', '-fno-pic',
                            '-fno-stack-protector', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables',
                            '-I', str(work), '-c', str(ROOT/'firmware/romenu_panel.c'), '-o', str(obj_path)], check=True)
            with obj_path.open('rb') as obj_file:
                obj = ELFFile(obj_file)
                section_addresses = {}
                payload = bytearray()
                for section_index, section in enumerate(obj.iter_sections()):
                    if not section['sh_flags'] & 2 or section['sh_type'] == 'SHT_ARM_EXIDX':
                        continue
                    start = align(len(payload), max(1, section['sh_addralign']))
                    payload.extend(bytes(start-len(payload)))
                    section_addresses[section_index] = base+start
                    payload.extend(bytes(section['sh_size']) if section['sh_type'] == 'SHT_NOBITS' else section.data())
                symtab = obj.get_section_by_name('.symtab')
                resolved = {}
                for symbol_index, symbol in enumerate(symtab.iter_symbols()):
                    section_index = symbol['st_shndx']
                    if section_index in section_addresses:
                        resolved[symbol_index] = section_addresses[section_index]+symbol['st_value']
                    elif section_index == 'SHN_ABS':
                        resolved[symbol_index] = symbol['st_value']
                for relocation_section in obj.iter_sections():
                    if not isinstance(relocation_section, RelocationSection) or relocation_section['sh_info'] not in section_addresses:
                        continue
                    for rel in relocation_section.iter_relocations():
                        if rel['r_info_sym'] not in resolved:
                            raise ValueError('Unresolved symbol '+symtab.get_symbol(rel['r_info_sym']).name)
                        target = resolved[rel['r_info_sym']]
                        address = section_addresses[relocation_section['sh_info']]+rel['r_offset']
                        pos = address-base
                        value = struct.unpack_from('<I', payload, pos)[0]
                        kind = rel['r_info_type']
                        if kind == 2:  # R_ARM_ABS32
                            value = (target+value) & 0xffffffff
                        elif kind in (28, 29):  # R_ARM_CALL / JUMP24; REL addend includes PC bias.
                            addend = (value & 0xffffff) << 2
                            if addend & (1 << 25):
                                addend -= 1 << 26
                            displacement = target+addend-address
                            assert displacement % 4 == 0 and -(1 << 25) <= displacement < (1 << 25)
                            value = (value & 0xff000000) | ((displacement >> 2) & 0xffffff)
                        elif kind in (43, 44):  # ARM MOVW/MOVT absolute relocation.
                            immediate = ((value >> 4) & 0xf000) | (value & 0xfff)
                            result = target+(immediate << 16 if kind == 44 else immediate)
                            immediate = (result >> 16 if kind == 44 else result) & 0xffff
                            value = (value & ~0x000f0fff) | ((immediate & 0xf000) << 4) | (immediate & 0xfff)
                        else:
                            raise ValueError(f'Unsupported ARM relocation {kind}')
                        struct.pack_into('<I', payload, pos, value)
                exports = {s.name: resolved[i] for i, s in enumerate(symtab.iter_symbols()) if i in resolved and s.name in ('menu_text','menu_present','menu_color','menu_copy','menu_fill','menu_readdir','menu_delay','menu_draw','menu_enter','menu_act','menu_up','hs_show','hs_load')}
        result = bytearray(old)+bytes(payload_offset-len(old))+payload+b'ROMENU_PANEL_V1\0'
        size = len(result)-payload_offset
        for i,segment in enumerate(segments):
            start=offset+i*phsize
            result[start:start+phsize]=old[phoff+i*phsize:phoff+(i+1)*phsize]
            if i==header_index:
                struct.pack_into('<II',result,start+16,header_size,header_size)
            if segment['p_type']=='PT_PHDR':
                struct.pack_into('<8I',result,start,6,offset,table_vaddr,table_vaddr,
                                 table_size,table_size,4,4)
        struct.pack_into('<8I',result,offset+len(segments)*phsize,
                         1,payload_offset,mapping_base,mapping_base,size,size,7,4096)
        struct.pack_into('<I',result,28,offset)  # ELF32 e_phoff
        struct.pack_into('<H',result,44,len(segments)+1)  # ELF32 e_phnum
        for site, pos, name, link in patches:
            struct.pack_into('<I', result, pos, branch(site, exports[name],link))
        # A connected USB drive may contain only score backups, without ROMs.
        # Keep initializing the menu instead of exiting on an empty ROM scan.
        empty_site=0x21038
        assert struct.unpack_from('<I',old,file_offset(empty_site))[0] in (0x1a000002,0xea000002)
        struct.pack_into('<I',result,file_offset(empty_site),branch(empty_site,0x21048,False))
        output.write_bytes(result)
        return {'source_sha256': hashlib.sha256(old).hexdigest(), 'sha256': hashlib.sha256(result).hexdigest(),
                'base': base, 'mapping_base': mapping_base, 'payload_size': len(payload), 'exports': exports, 'patched_calls': len(patches)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error('Input and output must differ')
    print(build(args.input, args.output))
