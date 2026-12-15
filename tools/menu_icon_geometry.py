"""Shared vector geometry for large menu artwork and inline row masks."""
import math
import re
from PIL import Image, ImageDraw

CARTRIDGE = [
    ('rect',(42,24,214,232),6,255),
    ('rect',(58,44,198,150),4,0),
    # Fuji mark: central pillar and two outward-curving arms on the label.
    ('rect',(121,73,135,130),0,255),
    ('path','M 111 73 L 97 73 C 98 96 88 112 74 116 L 74 131 C 99 127 113 103 111 73 Z',0,255),
    ('path','M 145 73 L 159 73 C 158 96 168 112 182 116 L 182 131 C 157 127 143 103 145 73 Z',0,255),
]
BACKUP = CARTRIDGE + [
    ('rect',(119,166,137,193),0,0),
    ('polygon',((103,187),(153,187),(128,215)),0,0),
]
RESTORE = CARTRIDGE + [
    ('rect',(119,185,137,214),0,0),
    ('polygon',((103,190),(153,190),(128,163)),0,0),
]
STAR = tuple((128+math.cos(-math.pi/2+i*math.pi/5)*(23 if i%2==0 else 10),87+math.sin(-math.pi/2+i*math.pi/5)*(23 if i%2==0 else 10)) for i in range(10))
TROPHY = [
    ('ellipse',(26,50,112,137),0,255),('ellipse',(43,66,96,119),0,0),
    ('ellipse',(144,50,230,137),0,255),('ellipse',(160,66,213,119),0,0),
    ('path','M 68 37 L 188 37 L 181 96 C 177 124 153 147 128 147 C 103 147 79 124 75 96 Z',0,255),
    ('rect',(64,29,192,47),6,255),('polygon',STAR,0,0),
    ('rect',(118,140,138,195),0,255),('rect',(87,192,169,214),4,255),
    ('rect',(69,215,187,234),4,255),
]
FOLDER = [
    ('path','M 24 88 L 24 61 Q 24 48 38 48 L 94 48 L 119 72 L 220 72 Q 234 72 234 87 L 234 200 Q 234 214 220 214 L 38 214 Q 24 214 24 200 Z',0,255),
    ('rect',(42,92,216,196),5,0),
]
BACK = [('polygon',((215,116),(76,116),(132,60),(114,42),(28,128),(114,214),(132,196),(76,140),(215,140)),0,255)]
USB = [
    ('rect',(88,24,168,108),8,255),('rect',(100,40,116,68),2,0),('rect',(140,40,156,68),2,0),
    ('rect',(72,92,184,232),16,255),('rect',(120,120,136,184),6,0),('ellipse',(120,202,136,218),0,0),
]
CLOCK = [('ellipse',(24,24,232,232),0,255),('ellipse',(43,43,213,213),0,0),
         ('rect',(119,61,137,137),7,255),('rect',(125,119,183,137),7,255)]
MENU_ICONS = dict(recent=CLOCK,cartridge=CARTRIDGE,backup=BACKUP,high_scores=TROPHY,high_scores_restore=RESTORE,usb=USB,folder=FOLDER,back=BACK)

def path_points(path):
    tokens=re.findall(r'[MLCQZ]|-?\d+(?:\.\d+)?',path);i=0;points=[];current=(0,0)
    while i<len(tokens):
        command=tokens[i];i+=1
        if command=='Z':continue
        count={'M':2,'L':2,'C':6,'Q':4}[command]
        values=list(map(float,tokens[i:i+count]));i+=count
        if command in ('M','L'):current=tuple(values);points.append(current);continue
        start=current;end=tuple(values[-2:])
        for step in range(1,33):
            t=step/32;u=1-t
            if command=='C':point=tuple(u**3*start[k]+3*u*u*t*values[k]+3*u*t*t*values[k+2]+t**3*end[k] for k in (0,1))
            else:point=tuple(u*u*start[k]+2*u*t*values[k]+t*t*end[k] for k in (0,1))
            points.append(point)
        current=end
    return points

def rasterize(layers,size=256,scale=4):
    image=Image.new('L',(size*scale,size*scale),0);draw=ImageDraw.Draw(image);factor=size*scale/256
    for shape,coordinates,radius,value in layers:
        if shape in ('polygon','path'):
            points=path_points(coordinates) if shape=='path' else coordinates
            draw.polygon([(round(x*factor),round(y*factor)) for x,y in points],fill=value)
        else:
            box=tuple(round(v*factor) for v in coordinates)
            if shape=='rect':draw.rounded_rectangle(box,radius=radius*factor,fill=value)
            else:draw.ellipse(box,fill=value)
    return image.resize((size,size),Image.Resampling.LANCZOS)
