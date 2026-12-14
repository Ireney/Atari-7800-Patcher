import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import base64
import zlib

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('transitions', ROOT / 'tools/add_transition_screens.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TransitionScreens(unittest.TestCase):
    def setUp(self):
        self.payloads = {name: zlib.decompress(base64.b64decode(blob))
                         for name, blob in module.load_patcher()['FILES'].items()}

    def test_embedded_shells_and_repeatable_update(self):
        self.assertEqual(module.update(self.payloads), self.payloads)
        for name in ('dmenu.bin', 'romenu_hotkey.sh', 'romenu_transition.sh'):
            subprocess.run(['/bin/bash', '-n'], input=self.payloads[name], check=True)

    def test_pixels_replace_stale_screen_on_all_pages(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'romenu_font.txt').write_bytes(self.payloads['romenu_font.txt'])
            # Include stride padding and two virtual pages.
            width, height, stride = 640, 480, 2624
            (folder / 'virtual_size').write_text(f'{width},{height*2}\n')
            (folder / 'modes').write_text(f'U:{width}x{height}p-60\n')
            (folder / 'stride').write_text(f'{stride}\n')
            (folder / 'bits_per_pixel').write_text('32\n')
            fb = folder / 'fb'
            env = dict(os.environ, ROMENU_BIN=temp, ROMENU_GFX=temp, ROMENU_FB=str(fb))
            screens = []
            for mode in ('game', 'cartridge', 'menu'):
                fb.write_bytes(b'\x55' * (stride*height*2))
                subprocess.run(['/bin/bash', str(ROOT / 'firmware/romenu_transition.sh'), mode],
                               env=env, check=True, timeout=20)
                data = fb.read_bytes()
                self.assertEqual(len(data), stride*height*2)
                self.assertNotIn(b'\x55', data)
                self.assertEqual(data[:stride*height], data[stride*height:])
                self.assertTrue(b'\xe8\xe8\xe8\xff' in data, 'Missing text pixels')
                self.assertEqual(data[stride*96:stride*height], bytes(stride*(height-96)))
                screens.append(data)
            self.assertEqual(len(set(screens)), 3)
            # Unsupported pixel layouts must remain untouched.
            (folder / 'bits_per_pixel').write_text('16\n')
            fb.write_bytes(b'unchanged')
            subprocess.run(['/bin/bash', str(ROOT / 'firmware/romenu_transition.sh'), 'menu'],
                           env=env, check=True)
            self.assertEqual(fb.read_bytes(), b'unchanged')


if __name__ == '__main__':
    unittest.main()
