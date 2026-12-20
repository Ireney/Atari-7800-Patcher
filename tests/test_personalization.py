import argparse
import base64
from io import BytesIO
import struct
import subprocess
import sys
import unittest
import zlib
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from add_transition_screens import load_patcher, ROOT


class PersonalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patcher = load_patcher()

    def test_message_validation_and_cli_errors_before_reading_firmware(self):
        validate = self.patcher['personalized_message']
        self.assertEqual(validate('  Jose\u0301  '), 'José')
        for value in ('', '   ', 'Alex\nSmith', 'Alex\0Smith', 'a'*64, '🙂'):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                validate(value)
        self.assertEqual(validate('a'*63), 'a'*63)
        self.assertEqual(validate('é'*31), 'é'*31)
        self.assertEqual(validate('Łukasz Żółć'), 'Łukasz Żółć')
        with self.assertRaises(argparse.ArgumentTypeError):
            validate('é'*32)
        result = subprocess.run([sys.executable, str(ROOT/'patch_atari_usb_menu.py'),
                                 'missing.img', '--message', '🙂'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('console font', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_accents_preserve_original_glyphs_and_font_checksums(self):
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.ttGlyphPen import TTGlyphPen
        from fontTools.ttLib import TTFont
        chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz/ı´ˇ˛˘`ˆ˜ˉ˙¨˚˝¸'
        order = ['.notdef'] + ['u%04x' % ord(char) for char in chars]
        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder(order)
        glyphs = {}
        for name in order:
            pen = TTGlyphPen(None)
            pen.moveTo((0,0)); pen.lineTo((400,0)); pen.lineTo((400,700)); pen.lineTo((0,700)); pen.closePath()
            glyphs[name] = pen.glyph()
        builder.setupGlyf(glyphs)
        builder.setupHorizontalMetrics({name:(500,0) for name in order})
        builder.setupHorizontalHeader(ascent=900, descent=-200)
        builder.setupCharacterMap({ord(char):order[i+1] for i,char in enumerate(chars)})
        builder.setupNameTable({'familyName':'Test', 'styleName':'Regular'})
        builder.setupOS2(); builder.setupPost(); builder.setupMaxp()
        original = BytesIO(); builder.save(original)
        raw = original.getvalue()
        name = 'ĄąĆćČčĎďĘęĚěĢģĶķĹĺĻļĽľŁłŃńŅņŇňŐőŔŕŘřŚśŠšŤťŮůŰűŹźŻżŽžĂă'
        updated = self.patcher['add_accents'](raw, name)
        before, after = TTFont(BytesIO(raw)), TTFont(BytesIO(updated))
        cmap = after.getBestCmap()
        self.assertTrue(all(ord(char) in cmap for char in name))
        for char, glyph in before.getBestCmap().items():
            target = cmap[char]
            self.assertEqual(before['hmtx'][glyph], after['hmtx'][target])
            self.assertEqual(before['glyf'][glyph].getCoordinates(before['glyf']),
                             after['glyf'][target].getCoordinates(after['glyf']))
        for char in name:
            glyph = after['glyf'][cmap[ord(char)]]
            self.assertEqual(glyph.numberOfContours, -1)
            self.assertEqual(len(glyph.components), 2)
        padded = updated + bytes(-len(updated) % 4)
        self.assertEqual(sum(struct.unpack('>%dI' % (len(padded)//4), padded)) & 0xffffffff, 0xb1b0afba)
        self.assertEqual(self.patcher['add_accents'](updated, name), updated)

    def test_payload_rebuild(self):
        from build_personalization import build
        payload, offset, version_offset = build()
        self.assertEqual(payload, zlib.decompress(base64.b64decode(self.patcher['PERSONALIZATION'])))
        self.assertEqual(offset, self.patcher['PERSONALIZATION_MESSAGE_OFFSET'])
        self.assertEqual(version_offset, self.patcher['PERSONALIZATION_VERSION_OFFSET'])

    def test_cli_reports_patch_version_without_firmware(self):
        result = subprocess.run([sys.executable, str(ROOT/'patch_atari_usb_menu.py'), '--version'],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), 'Atari 7800+ USB Menu ' + self.patcher['PATCH_VERSION'])

    def test_arm_version_message_status_alignment_and_native_state_preserved(self):
        for name in (None, 'Alex', 'José', 'Irek Bereźniak', 'Łukasz Żółć', 'a'*63):
            for connected, status in (((), 'USB: No device'),
                                      (('/sys/bus/usb/devices/1-1',), 'USB: Device connected'),
                                      (('/sys/bus/usb/devices/1-1','/sys/block/sda'), 'USB: Drive detected')):
                with self.subTest(name=name, status=status):
                    self.check_draw(name, connected, status)

    def check_draw(self, name, connected, status):
        u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        for address, size in ((0x10000,0x200000),(0x500000,0x1000),(0x600000,0x1000),(0x700000,0x10000)):
            u.mem_map(address,size)
        payload = self.patcher['personalization_payload'](name)
        u.mem_write(0x1cb98, bytes(payload))
        u.mem_write(0x500000,b'2.0.1.7\0')
        u.mem_write(0x500100,b'\xff\xff\xff\xff')
        u.mem_write(0x70ff00,struct.pack('<II',0x500000,0x500200))
        u.reg_write(UC_ARM_REG_SP,0x70ff00)
        u.reg_write(UC_ARM_REG_LR,0x600000)
        for reg, value in ((UC_ARM_REG_R0,1110),(UC_ARM_REG_R1,620),
                           (UC_ARM_REG_R2,0x500300),(UC_ARM_REG_R3,0x500100)):
            u.reg_write(reg,value)
        saved={reg:0xabc000+reg for reg in (UC_ARM_REG_R4,UC_ARM_REG_R5,UC_ARM_REG_R6,
               UC_ARM_REG_R7,UC_ARM_REG_R8,UC_ARM_REG_R9,UC_ARM_REG_R10,UC_ARM_REG_R11)}
        for reg,value in saved.items():u.reg_write(reg,value)
        draws=[]
        def text(pointer):
            out=bytearray()
            while True:
                char=bytes(u.mem_read(pointer+len(out),1))
                if char==b'\0':return out.decode()
                out+=char
        def hook(emu,address,size,data):
            if address==0x600000:
                emu.emu_stop();return
            r0,r1,r2,r3=[emu.reg_read(reg) for reg in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
            if address==0x11f18:
                emu.mem_write(r2,struct.pack('<I',len(text(r1))*10))
                emu.mem_write(r3,struct.pack('<I',14))
            elif address==0x11e64:
                emu.reg_write(UC_ARM_REG_R0,0 if text(r0) in connected else 0xffffffff)
            elif address==0x1abe8:
                pointer,surface=struct.unpack('<II',emu.mem_read(emu.reg_read(UC_ARM_REG_SP),8))
                draws.append((text(pointer),r0,r1,r2,r3,surface))
            else:return
            emu.reg_write(UC_ARM_REG_PC,emu.reg_read(UC_ARM_REG_LR))
        u.hook_add(UC_HOOK_CODE,hook)
        u.emu_start(0x1cb98,0x600004,count=10000)
        self.assertEqual(u.reg_read(UC_ARM_REG_PC),0x600000)
        self.assertEqual(u.reg_read(UC_ARM_REG_SP),0x70ff00)
        for reg,value in saved.items():self.assertEqual(u.reg_read(reg),value)
        firmware = 'Firmware 2.0.1.7'
        expected = [(firmware,1180-len(firmware)*10,600,0x500300,0x500100,0x500200)]
        version = 'USB Menu ' + self.patcher['PATCH_VERSION']
        expected.append((version,1180-len(version)*10,620,0x500300,0x500100,0x500200))
        if name is not None:
            expected.append((name,1180-len(name)*10,560,0x500300,0x500100,0x500200))
        expected.append((status,1180-len(status)*10,580,0x500300,0x500100,0x500200))
        self.assertEqual(draws, expected)


if __name__ == '__main__':
    unittest.main()
