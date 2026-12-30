"""Read local OGF skeletons and build a private offline fitting reference."""
import argparse
import collections
import json
import re
import struct
from pathlib import Path
import fittings as ft
import ammo_lab
from economy import parse, lookup, ROOT

def bones(path):
    # OGF v4: OGF_S_BONE_NAMES holds two NUL strings and a 60-byte Fobb per joint.
    with path.open('rb') as f:
        while header:=f.read(8):
            if len(header)!=8:raise ValueError(path)
            chunk,size=struct.unpack('<II',header)
            if chunk!=13:
                f.seek(size,1)
                continue
            if size>2**20:raise ValueError(path)
            data=f.read(size)
            if len(data)!=size or size<4:raise ValueError(path)
            count=struct.unpack_from('<I',data)[0]
            offset=4
            result=[]
            for _ in range(count):
                end=data.index(0,offset)
                result.append(data[offset:end].decode('cp1251'))
                offset=data.index(0,end+1)+61
            if offset!=size:raise ValueError(path)
            return result
    return []

def chunks(data):
    offset=0
    while offset<len(data):
        if offset+8>len(data):raise ValueError('Short OGF header')
        tag,size=struct.unpack_from('<II',data,offset)
        offset+=8
        if offset+size>len(data):raise ValueError('Truncated OGF chunk')
        yield tag,data[offset:offset+size]
        offset+=size

def weighted_vertices(path,joint):
    """Direct influences only. Unknown vertex layouts return None, never a false zero."""
    root=dict(chunks(memoryview(path.read_bytes())))
    if 9 not in root:return None
    count=0
    found=False
    for _,child in chunks(root[9]):
        data=dict(chunks(child)).get(3)
        if not data:return None
        kind,n=struct.unpack_from('<II',data)
        if kind in (1,0x12071980):fmt='<56xI'
        elif kind==2:fmt='<2H48xf8x'
        elif kind==3:fmt='<3H48x2f8x'
        else:return None
        if len(data)!=8+n*struct.calcsize(fmt):raise ValueError(path)
        found=True
        for row in struct.iter_unpack(fmt,data[8:]):
            if kind==2:
                a,b,r=row
                used=(a==joint and r<1) or (b==joint and r>0)
            elif kind==3:
                a,b,c,r,s=row
                used=(a==joint and r>0) or (b==joint and s>0) or (c==joint and r+s<1)
            else:used=row[0]==joint
            count+=int(used)
    return count if found else None

def inspect(game,meshes):
    configs={}
    for path in sorted((game/'configs/items/weapons').glob('*.ltx')):configs.update(parse(path))
    roster=ft.roster(configs,ammo_lab.scan(game)['guns'])
    def read(sec,key):return lookup(configs,sec,key)
    titles={}
    for p in (game/'configs/text/rus').glob('st_items*.xml'):
        raw=p.read_text('cp1251',errors='replace')
        titles.update(re.findall(r'<string\s+id="([^"]+)">\s*<text>([^<]*)</text>',
                                 re.sub(r'<!--.*?-->','',raw,flags=re.S)))
    models={}
    weights={}
    rows=[]
    for sec,group in roster.items():
        def model(key):
            name=key.lower().replace('\\','/')
            if not name.endswith('.ogf'):name+='.ogf'
            if name not in models:
                path=(meshes/name).resolve()
                if not path.is_relative_to(meshes.resolve()):raise ValueError(name)
                models[name]=bones(path) if path.is_file() else None
            return name
        hud=model(read(read(sec,'hud'),'item_visual'))
        world=model(read(sec,'visual'))
        both=set(models[hud] or []) & set(models[world] or [])
        if 'priklad' in both:
            for name in (world,hud):
                if name not in weights:
                    weights[name]=weighted_vertices(meshes/name,models[name].index('priklad'))
        ready=[]
        for slot in ft.KEYS:
            keys={k for k,p in ft.PARTS.items() if p.group==group and p.slot==slot}
            if keys and keys|{'lz_default_'+slot}<=both:ready.append(slot)
        native=[]
        def display(key):return titles.get(read(key,'inv_name'),key)
        optics=[x.strip() for x in (read(sec,'scopes') or '').split(',') if x.strip()]
        if optics:native.append('Прицелы — '+', '.join(display(k) for k in optics))
        for field,label in (('silencer','Глушитель'),('grenade_launcher','Подствольник')):
            addon=read(sec,field+'_name')
            if addon and read(sec,field+'_status')=='2':native.append(label+' — '+display(addon))
        rows.append(dict(sec=sec,title=titles.get(read(sec,'inv_name'),sec),group=group,native=native,
                         hud=hud,world=world,ready=ready))
    shops={'duty':'Долг','freedom':'Свобода','mercenary':'Наёмники','military':'Военные',
           'csky_spore':'Спора','stalker_sidorovich':'Сидорович','stalker_owl':'Сыч'}
    kits=[]
    for key,p in ft.PARTS.items():
        sellers=[title for shop,title in shops.items() if shop=='stalker_owl' or
                 (shop in p.shops.split() and (shop!='stalker_sidorovich' or p.rank<=2))]
        kits.append(dict(id=key,group=p.group,slot=p.slot,name=p.name,desc=p.description,
                         cost=p.cost,grams=p.grams,rank=p.rank,shops=sellers,needs=p.requires))
    return dict(rows=rows,models=models,weights=weights,kits=kits,groups=ft.LABELS,keys=ft.KEYS)

def render(report):
    data=json.dumps(report,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return Path(__file__).with_name('fitting_template.html').read_text('utf8').replace('/*DATA*/',data)

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('game',type=Path)
    args.add_argument('meshes',type=Path)
    opt=args.parse_args()
    data=inspect(opt.game,opt.meshes)
    target=ROOT/'build'
    target.mkdir(exist_ok=True)
    (target/'fittings.html').write_text(render(data),'utf8')
    (target/'fittings.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
    rows=data['rows']
    print(len(rows),'sections,',len(data['kits']),'kits,',len(data['models']),'models')
    print('Missing / without skeletons:',sum(not v for v in data['models'].values()))
    print('Tagged sections:',sum(bool(r['ready']) for r in rows))
    print('Both priklad:',sum(all('priklad' in (data['models'][r[k]] or []) for k in ('hud','world')) for r in rows))
    print(collections.Counter(r['group'] for r in rows))
