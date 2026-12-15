from pathlib import Path
import unittest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


class MenuIconTests(unittest.TestCase):
    def test_icons_are_white_alpha_masks_with_preserved_sources(self):
        for folder,name in [('menu-icons',n) for n in ('cartridge','backup','usb','high_scores','high_scores_restore','folder','back','recent')]+[('folder-icons',n) for n in ('Atari 2600','Atari 7800','ROM Backups')]:
            with self.subTest(name=name):
                path = ROOT/'examples'/folder/name
                with Image.open(path.with_suffix('.png')) as image:
                    self.assertEqual(image.mode,'RGBA')
                    self.assertEqual(image.size,(256,256))
                    self.assertEqual(image.getextrema()[:3],((255,255),)*3)
                    self.assertEqual(image.getextrema()[3],(0,255))
                    # Antialiased contours have intermediate alpha, not gray RGB.
                    self.assertGreater(len(set(image.getchannel('A').getdata())),2)
                if name not in ('Atari 2600','Atari 7800'):
                    self.assertIn('fill="currentColor"',path.with_suffix('.svg').read_text())
                else:
                    import sys
                    sys.path.insert(0,str(ROOT/'tools'))
                    from build_menu_icons import console_icon_mask
                    number='2012291' if name=='Atari 2600' else '2012293'
                    source=ROOT/'assets/noun-project'/f'{name.lower().replace(" ","-")}-{number}.png'
                    expected=console_icon_mask(source)
                    with Image.open(path.with_suffix('.png')) as normalized:
                        self.assertEqual(normalized.tobytes(),expected.tobytes())
                        bounds=normalized.getchannel('A').getbbox()
                        self.assertEqual(max(bounds[2]-bounds[0],bounds[3]-bounds[1]),208)
                        self.assertLessEqual(abs(bounds[0]+bounds[2]-256),1)
                        self.assertLessEqual(abs(bounds[1]+bounds[3]-256),1)

    def test_cartridge_backup_and_restore_share_the_fuji_label(self):
        images=[Image.open(ROOT/'examples/menu-icons'/name).convert('RGBA') for name in ('cartridge.png','backup.png','high_scores_restore.png')]
        labels=[im.crop((0,0,256,158)).tobytes() for im in images]
        self.assertEqual(labels[0],labels[1]);self.assertEqual(labels[1],labels[2])
        self.assertNotEqual(images[0].tobytes(),images[1].tobytes());self.assertNotEqual(images[1].tobytes(),images[2].tobytes())
        self.assertEqual(images[0].getpixel((128,100))[3],255)
        self.assertEqual(images[0].getpixel((65,70))[3],0)
