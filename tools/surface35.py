"""Build original DDS UI resources and reference authored item models by path.
Requires Pillow to regenerate. Does not read or modify the game's textures.
"""
import argparse
from collections import Counter
import re
import struct
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image,ImageDraw
from economy import ROOT,parse,lookup
from props35 import ITEMS

DATA=ROOT/'mod/gamedata'
CFG=DATA/'configs'
UI=DATA/'textures/ui'
DESC=CFG/'ui/textures_descr/ui_lz_terminal.xml'
PATCH=CFG/'mod_system_zz_lz_surface.ltx'
DIGITS=['75557','26227','71747','71717','55711','74717','74757','71111','75757','75717']

def label(draw,x,y,value,col):
    for i,c in enumerate(str(value).zfill(3)):
        for dy,mask in enumerate(DIGITS[int(c)]):
            for dx in range(3):
                if int(mask)&(4>>dx):
                    draw.point((x+i*4+dx,y+dy),fill=col)

def dds(name,img):
    UI.mkdir(exist_ok=True,parents=True)
    # DDS A8R8G8B8, no DX10 header, no mip filtering between adjacent UI sprites.
    w,h=img.size
    head=[124,0x100f,h,w,w*4,0,0]+[0]*11+[32,65,0,32,0xff0000,0xff00,0xff,0xff000000,0x1000,0,0,0,0]
    (UI/(name+'.dds')).write_bytes(b'DDS '+struct.pack('<31I',*head)+img.tobytes('raw','BGRA'))

def panel():
    img=Image.new('RGBA',(1024,1024))
    root=ET.Element('w')
    sheet=ET.SubElement(root,'file',name=r'ui\lz_terminal')
    def sprite(k,x,y,w,h,body):
        img.paste(body,(x,y))
        ET.SubElement(sheet,'texture',id=k,x=str(x),y=str(y),width=str(w),height=str(h))
    for k,y,h in [('header',0,91),('body',96,536)]:
        tile=Image.new('RGBA',(752,h))
        draw=ImageDraw.Draw(tile)
        for v in range(h):
            n=int((1-v/h)*10)-(v%3==0)*3
            if (k=='body' and v>=490) or (k=='header' and v<31): n=-4
            draw.line((0,v,751,v),(20+n,32+n,28+n,245))
        draw.rectangle((0,0,751,h-1),outline='#43534b')
        draw.line((0,1,751,1),'#738170')
        for v in ([31] if k=='header' else [38,398,490]):
            draw.line((15,v,736,v),'#535f50')
        for x in (4,747):
            draw.line((x,5,x,15),'#b89459')
        if k=='body':
            for j in range(12):
                draw.line((16,66+j*28,735,66+j*28),'#344035')
            for j in range(7):
                draw.line((734-j*5,h-10,740-j*5,h-16),'#637263')
        sprite('lz_screen_'+k,0,y,752,h,tile)
    sel=Image.new('RGBA',(724,26),(136,110,56,85))
    ImageDraw.Draw(sel).rectangle((0,0,3,25),fill='#e8ba74')
    sprite('lz_screen_selection',0,635,724,26,sel)
    cell=Image.new('RGBA',(22,17),'#cad3c6')
    ImageDraw.Draw(cell).rectangle((0,0,21,16),outline='#ffffff')
    sprite('lz_screen_cell',730,635,22,17,cell)
    for i,(tag,col) in enumerate(zip('edht',['#cbdbb8','#617062','#ffe1a0','#f3b864'])):
        button=Image.new('RGBA',(148,28),['#293931','#1c2520','#544a32','#413620'][i])
        ImageDraw.Draw(button).rectangle((0,0,147,27),outline=['#58695b','#384339','#d1ab66','#eaba71'][i])
        sprite('lz_btn_'+tag,0,680+i*32,148,28,button)
        for j,key in enumerate(['finance','armory','home_tab']):
            tile=Image.new('RGBA',(48,48))
            d=ImageDraw.Draw(tile)
            def line(*points):d.line(points,fill=col,width=3,joint='curve')
            if j==0:
                d.rounded_rectangle((5,13,40,39),4,outline=col,width=3)
                line(7,14,9,8,34,8,34,13)
                d.rectangle((27,21,43,31),fill='#172420',outline=col,width=2)
                d.ellipse((30,24,34,28),fill=col)
            if j==1:
                d.ellipse((7,7,41,41),outline=col,width=3)
                for a,b in [(1,0),(-1,0),(0,1),(0,-1)]:
                    line(24+a*9,24+b*9,24+a*22,24+b*22)
                d.ellipse((22,22,26,26),fill=col)
            if j==2:
                line(3,22,24,5,45,22)
                line(9,20,9,40,39,40,39,20)
                line(19,40,19,24,29,24,29,40)
            sprite('st_lz_'+key+'_'+tag,175+i*52,680+j*52,48,48,tile)
    dds('lz_terminal',img)
    DESC.parent.mkdir(exist_ok=True,parents=True)
    ET.indent(root)
    DESC.write_bytes(ET.tostring(root)+b'\n')

def icon(n,k,row,w):
    img=Image.new('RGBA',(w,50))
    d=ImageDraw.Draw(img)
    kind=row.get('lz_slot') or k.rsplit('_',1)[1]
    gold='#dab376'
    black='#151b18'
    light='#a8b5a2'
    colors=['#8c9576','#897763','#7a8d93','#706b5b','#9c8958','#6c8168','#756b69']
    col=colors[sum(map(ord,k))%len(colors)]
    x=w//2
    def box(a,b,c,e,color):
        d.rounded_rectangle((a,b,c,e),2,fill=color,outline=black)
        if c-a>4:d.line((a+2,b+1,c-2,b+1),fill=light)
    if k.startswith('ammo_'):
        ap=float(row['k_ap'])
        stripe='#ca7742' if ap>=.5 else '#7c9fb4' if ap>=.25 else '#91a868'
        box(4,11,w-5,41,col)
        d.rectangle((6,16,w-7,20),fill=stripe)
        for j in range(9,w-17,6):
            d.polygon([(j,37),(j,25),(j+2,22),(j+4,25),(j+4,37)],fill=gold,outline=black)
            d.line((j+2,26,j+2,33),fill='#fff0c1')
        if row.get('tracer')=='on' or row.get('4to1_tracer')=='true':
            d.rectangle((7,12,16,16),fill='#ff5832')
    elif k.startswith('lz_notes_'):
        tint={'rub':'#8297ac','usd':'#799362','eur':'#b46256','uah':'#b0804d'}[kind]
        for j in [5,3,1]:
            box(2,11+j,47,32+j,'#d7c9a7')
        d.rectangle((5,14,44,31),fill=tint,outline=black)
        d.ellipse((8,16,19,29),fill='#d7c9a7')
        d.rectangle((21,11,27,36),fill=light,outline=black)
        d.rectangle((28,17,45,26),fill=black)
        label(d,29,19,{'rub':1000,'usd':10,'eur':10,'uah':500}[kind],gold)
    elif kind=='upper':
        d.polygon([(x-26,33),(x-22,12),(x-7,6),(x+7,6),(x+22,12),(x+26,33),(x+17,35),(x+15,42),(x-15,42),(x-17,35)],fill=col,outline=black)
        d.polygon([(x-8,6),(x,15),(x+8,6)],fill=black)
        d.line((x,15,x,41),fill=black)
        for i in [-14,3]:box(x+i,20,x+i+10,29,col)
        d.line((x-20,13,x-8,8),light)
    elif kind=='lower':
        for i in (-16,1):
            box(x+i,9,x+i+15,42,col)
            box(x+i,17,x+i+14,24,col)
        box(x-17,6,x+17,12,black)
        d.rectangle((x-3,8,x+3,11),fill=gold)
    elif kind in ('hands','feet'):
        for i in [3,20]:
            if kind=='hands':
                for a in range(4):box(i+a*4,9+abs(a-1)*2,i+a*4+3,26,col)
                box(i,21,i+15,35,col)
                box(i+12,21,i+19,28,col)
                box(i+1,33,i+15,39,black)
            else:
                box(i,10,i+13,34,col)
                for y in [16,20,24]:d.line((i+7,y,i+13,y),gold)
                box(i,27,i+22,37,col)
                d.line((i,37,i+22,37),black,width=3)
    else:
        # Distinct profiles for the interchangeable fittings.
        if kind in ('rail','cover','front'):
            box(5,20,44,30,col)
            for x1 in range(7,44,5):box(x1,16 if kind=='rail' else 22,x1+3,22 if kind=='rail' else 28,black)
            if kind=='cover':d.arc((7,11,42,30),180,360,light,3)
            if kind=='front':box(10,13,38,20,col)
        elif kind in ('stock','grip'):
            if kind=='stock':d.polygon([(6,11),(39,15),(44,24),(19,26),(9,36),(5,36)],fill=col,outline=black)
            else:
                box(10,9,36,16,col)
                box(15,15,29,37,col)
                for y in range(20,37,4):d.line((17,y,27,y-2),black)
        elif kind in ('lamp','dot'):
            box(10,26,38,32,col)
            box(9,14,39,26,col)
            d.ellipse((25,10,43,29),fill=black,outline=light,width=2)
            d.ellipse((29,14,39,25),fill='#843e31' if kind=='dot' else '#d3c99e')
            d.line((32,16,35,16),fill='white')
        else:
            box(8,13,41,32,col)
            for x1 in (14,32):d.line((x1,14,x1,31),black,3)
            if kind=='case':box(20,9,29,16,black)
        d.rectangle((5,39,17,41),fill=col)
    d.rectangle((w-18,37,w-4,45),fill=black)
    label(d,w-16,39,n,gold)
    return img

def catalog(game):
    sections={}
    for f in sorted((game/'configs/items').rglob('*.ltx')):
        if 'trade' not in f.parts: sections.update(parse(f))
    own=ITEMS
    sections.update(own)
    for k,row in own.items():
        if not k.startswith(('ammo_lz_','lz_')):continue
        size=tuple(int(lookup(sections,k,'inv_grid_'+axis)) for axis in ['width','height'])
        if size not in ((1,1),(2,1)):raise ValueError((k,size))
        model='lz/'+k
        visual=('dynamics/'+model+'.ogf').replace('/','\\')
        yield k,row,size[0],visual

def model_path(path):
    return path.replace(chr(92),"/").startswith("dynamics/lz/")

def items(game,meshes):
    img=Image.new('RGBA',(1024,1024))
    x=y=0
    patch=['; Original pictograms, original 1.5.3 models, no item or balance changes.']
    counts=Counter()
    for n,(k,row,w,path) in enumerate(catalog(game),1):
        p=(DATA/"meshes" if model_path(path) else meshes)/path.replace('\\','/')
        header=p.read_bytes()[:10]
        if header[8:10] not in (b'\x04\x0a',b'\x04\x03'):raise ValueError(p)
        if x+w>20:x=0;y+=1
        if y>=20:raise ValueError('atlas full')
        img.paste(icon(n,k,row,w*50),(50*x,50*y))
        patch.extend(['',f'![{k}]',r'icons_texture = ui\lz_gear',f'inv_grid_x = {x}',f'inv_grid_y = {y}',f'visual = {path}'])
        counts[path]+=1
        x+=w
    PATCH.write_bytes(('\n'.join(patch)+'\n').encode('ascii'))
    dds('lz_gear',img)
    print(sum(counts.values()),'unique item cells,',len(counts),'model paths')

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('game',type=Path)
    args.add_argument('meshes',type=Path)
    opt=args.parse_args()
    panel()
    items(opt.game,opt.meshes)
