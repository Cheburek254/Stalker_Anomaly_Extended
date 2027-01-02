"""Offline inspection of the original shipped OGF geometry and its palette."""
import json
from xml.etree import ElementTree as ET
import struct
from pathlib import Path
from fitting_lab import chunks
import props35
from summary_report import OUT

names=['Крышка','Планка','Приклад','Рукоять','Цевьё','Балансир','Фонарь','Целеуказатель','Футляр','Грядка']
def data():
    entries=[]
    strings={v.get('id'):v.findtext('text') for f in (props35.DATA/'configs/text/rus').glob('st_lz_*.xml')
             for v in ET.parse(f).getroot().findall('string')}
    titles=dict(zip(props35.NAMES,names))
    titles.update(porter='Караван · груз',medbag='Сумка медика',guard='Ранец охраны')
    for k in props35.NAMES:
        title=titles.get(k) or strings[props35.ITEMS[k]['inv_name']]
        group=('Патроны' if k.startswith('ammo_') else 'Одежда' if k.startswith('lz_cloth_') else
               'Деньги' if k.startswith('lz_notes_') else 'Обвесы' if k in props35.ITEMS else 'Снаряжение')
        b=(props35.DATA/'meshes/dynamics/lz'/(k+'.ogf')).read_bytes()
        sub=dict(chunks(dict(chunks(dict(chunks(b))[9]))[0]))
        v=list(struct.iter_unpack('<14fI',sub[3][8:]))
        triangles=[]
        points={}
        index=[points.setdefault(tuple(round(x*1000,2) for x in pt[:3]),len(points)) for pt in v]
        for a,c,d in struct.iter_unpack('<HHH',sub[4][4:]):
            color=int(v[a][12]*4)+int(v[a][13]*4)*4
            triangles.append([index[a],index[c],index[d],color])
        entries.append(dict(key=k,name=title,group=group,vertices=list(points),faces=triangles))
    return dict(items=entries,colors=props35.PALETTE)
if __name__=='__main__':
    page=Path(__file__).with_suffix('.html').read_text('utf8')
    (OUT/'gallery35.html').write_text(page.replace('@@DATA@@',json.dumps(data(),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')),'utf8')
