"""Measure only root offsets, bounds and barrel axes in the installed OGF pair."""
import argparse
import re
from pathlib import Path
import struct
from functools import lru_cache

from economy import ROOT,parse,lookup
from fitting_lab import chunks,bones

SCRIPTS=ROOT/'mod/gamedata/scripts'
@lru_cache(maxsize=2048)
def describe(path):
    if not path.is_file():return
    names=bones(path)
    if not names or names[0] not in ('wpn_body','body','wpn','root','bip01'):return
    data=dict(chunks(path.read_bytes()))
    box=struct.unpack_from('<6f',data[1],4)
    if 16 not in data or not .1<box[5]-box[2]<2:return
    ik=data[16]
    pose={}
    i=0
    for name in names:
        j=ik.index(0,i+4)+1+112+76
        values=struct.unpack_from('<6f',ik,j)
        if i==0 and max(abs(n) for n in values[:3])>.03:return
        pose[name]=values[3:]
        i=j+40
    return box,pose,pose[names[0]],names[0]

def measure(cfg,meshes,section,hud):
    sec=lookup(cfg,section,'hud') if hud else section
    path=lookup(cfg,sec,'item_visual' if hud else 'visual')
    if not path:return
    result=describe((meshes/path.replace('\\','/')).with_suffix('.ogf'))
    if not result:return
    box,pose,root,key=result
    point=lookup(cfg,sec,'fire_point')
    if not point:return
    values=[float(x) for x in re.split(r'\s*,\s*',point.strip())]
    if len(values)!=3:return
    x,y,z=values
    if hud:
        bone=lookup(cfg,sec,'fire_bone') or key
        if bone not in pose:return
        if bone!=key:
            x+=pose[bone][0]
            y+=pose[bone][1]
            z+=pose[bone][2]
    else:
        x-=root[0];y-=root[1];z-=root[2]
    if abs(x)>.04 or abs(y)>.19 or not .075<z<1.6:return
    if not box[1]-.02<=root[1]+y<=box[4]+.02:return
    back=root[2]-box[2]
    return tuple(round(n*1000) for n in (y,z,back))
def render(game,meshes):
    cfg={}
    for p in sorted((game/'configs/items/weapons').glob('*.ltx')):cfg.update(parse(p))
    lines=['-- Root-relative bore height, length and rear extent in mm. World then HUD.','sites={']
    rows=re.findall(r'\["([^"]+)"\]="(\w+)"',(SCRIPTS/'lz_fittings.script').read_text('cp1251'))
    for sec,group in rows:
        if group in ('knife','axe','throw','launcher','gauss'):continue
        a,b=[measure(cfg,meshes,sec,h) for h in (False,True)]
        if a and b:lines.append('    ["'+sec+'"]={'+','.join(map(str,a+b))+'},')
    return '\n'.join(lines+['}','']).encode('ascii')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('game',type=Path)
    parser.add_argument('meshes',type=Path)
    opt=parser.parse_args()
    buf=render(opt.game,opt.meshes)
    (SCRIPTS/'lz_mounts.script').write_bytes(buf)
    print(buf.count(b'["'),'verified pairs of roots')
