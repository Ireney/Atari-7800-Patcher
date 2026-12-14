#!/usr/bin/env python3
"""Build menu SVGs and normalize licensed console PNGs for runtime tinting."""
from pathlib import Path
from xml.sax.saxutils import quoteattr
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SIZE = 256
SCALE = 4
# Layers share geometry between SVG and PNG. Black layers cut transparent holes.
ICONS = {
    'cartridge': [
        ('rect', (40,32,216,224), 14, 255),
        ('rect', (60,52,196,118), 6, 0),
        ('rect', (64,148,192,160), 4, 0),
        ('rect', (64,174,160,186), 4, 0),
    ],
    'backup': [
        ('rect', (60,20,196,124), 10, 255),
        ('rect', (80,38,176,66), 4, 0),
        ('rect', (80,92,176,104), 4, 0),
        ('rect', (44,184,212,236), 10, 255),
        ('rect', (60,180,196,220), 0, 0),
        ('rect', (116,132,140,180), 0, 255),
        ('polygon', ((92,168),(164,168),(128,204)), 0, 255),
    ],
    'high_scores': [
        ('rect',(66,28,190,122),18,255),
        ('rect',(88,46,168,90),4,0),
        ('rect',(108,116,148,194),4,255),
        ('rect',(68,200,188,224),6,255),
        ('rect',(36,42,78,108),14,255),
        ('rect',(48,54,66,90),5,0),
        ('rect',(178,42,220,108),14,255),
        ('rect',(190,54,208,90),5,0),
    ],
    'high_scores_restore': [
        ('rect',(44,28,212,80),10,255),
        ('rect',(60,44,196,82),0,0),
        ('rect',(116,72,140,130),0,255),
        ('polygon',((92,98),(164,98),(128,62)),0,255),
        ('rect',(60,140,196,236),10,255),
        ('rect',(80,158,176,186),4,0),
        ('rect',(80,208,176,218),4,0),
    ],
    'usb': [
        ('rect', (88,24,168,108), 8, 255),
        ('rect', (100,40,116,68), 2, 0),
        ('rect', (140,40,156,68), 2, 0),
        ('rect', (72,92,184,232), 16, 255),
        ('rect', (120,120,136,184), 6, 0),
        ('ellipse', (120,202,136,218), 0, 0),
    ],

}



def console_icon_mask(source):
    """Retain the licensed artwork's alpha, fit its bounds to the shared icon size."""
    image=Image.open(source).convert('RGBA')
    alpha=image.getchannel('A')
    bounds=alpha.getbbox()
    if not bounds:
        raise ValueError(f'Empty icon: {source}')
    shape=alpha.crop(bounds)
    shape.thumbnail((208,208),Image.Resampling.LANCZOS)
    canvas=Image.new('L',(SIZE,SIZE),0)
    canvas.paste(shape,((SIZE-shape.width)//2,(SIZE-shape.height)//2))
    result=Image.new('RGBA',(SIZE,SIZE),(255,255,255,255))
    result.putalpha(canvas)
    return result


def build():
    destination = ROOT/'examples/menu-icons'
    destination.mkdir(parents=True, exist_ok=True)
    for name,layers in ICONS.items():
        mask = Image.new('L',(SIZE*SCALE,SIZE*SCALE),0)
        draw = ImageDraw.Draw(mask)
        svg = []
        for shape,coordinates,radius,value in layers:
            color = '#fff' if value else '#000'
            if shape=='polygon':
                points = [(x*SCALE,y*SCALE) for x,y in coordinates]
                draw.polygon(points,fill=value)
                svg.append(f'<polygon points={quoteattr(" ".join(f"{x},{y}" for x,y in coordinates))} fill="{color}"/>')
            else:
                x0,y0,x1,y1 = coordinates
                scaled = tuple(v*SCALE for v in coordinates)
                if shape=='rect':
                    draw.rounded_rectangle(scaled,radius=radius*SCALE,fill=value)
                    svg.append(f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" rx="{radius}" fill="{color}"/>')
                else:
                    draw.ellipse(scaled,fill=value)
                    svg.append(f'<ellipse cx="{(x0+x1)/2:g}" cy="{(y0+y1)/2:g}" rx="{(x1-x0)/2:g}" ry="{(y1-y0)/2:g}" fill="{color}"/>')
        alpha = mask.resize((SIZE,SIZE),Image.Resampling.LANCZOS)
        image = Image.new('RGBA',(SIZE,SIZE),(255,255,255,255))
        image.putalpha(alpha)
        target = destination
        target.mkdir(parents=True,exist_ok=True)
        image.save(target/f'{name}.png',optimize=True)
        source = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" color="#E82020">\n'
                  '  <defs><mask id="shape" maskUnits="userSpaceOnUse" x="0" y="0" width="256" height="256">\n'
                  + '\n'.join('    '+element for element in svg)
                  + '\n  </mask></defs>\n'
                  '  <rect width="256" height="256" fill="currentColor" mask="url(#shape)"/>\n</svg>\n')
        (target/f'{name}.svg').write_text(source)
        print(target/f'{name}.png')
    for name,number in (('Atari 2600','2012291'),('Atari 7800','2012293')):
        source=ROOT/'assets/noun-project'/f'{name.lower().replace(" ","-")}-{number}.png'
        target=ROOT/'examples/folder-icons'/f'{name}.png'
        console_icon_mask(source).save(target,optimize=True)
        print(target)
    # The backups folder uses the same symbol as the top-level backup action.
    import shutil
    for extension in ('png','svg'):
        shutil.copyfile(destination/f'backup.{extension}',
                        ROOT/'examples/folder-icons'/f'ROM Backups.{extension}')


if __name__=='__main__':
    build()
