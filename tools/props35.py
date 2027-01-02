"""Original single-joint X-Ray props, generated without any source game assets.
Units in the authoring table are centimetres. X across, Y up, Z forward.
"""
from pathlib import Path
import math
from struct import pack
import random
from functools import lru_cache
from economy import parse

DATA=Path(__file__).resolve().parents[1]/'mod/gamedata'
NAMES=('cover','rail','stock','grip','front','balance','lamp','dot','case','garden')
ITEMS={}
for group in ('arsenal','clothes','notes'):
    for key,row in parse(DATA/f'configs/mod_system_lz_{group}.ltx').items():
        if key.startswith(('ammo_lz_','lz_')):
            ITEMS[key]=row
NAMES+=tuple(ITEMS)+('porter','medbag','guard')
CALIBERS={'127':(1.40,6.8),'338':(1.28,9.3),'357':(1.10,4.0),'45':(1.19,3.2),
          '545':(1,5.7),'556':(.96,5.7),'57':(.8,4.1),'76225':(1,3.5),'76239':(1.13,5.6),
          '76251':(1.2,7.1),'76254':(1.24,7.7),'918':(1,2.5),'919':(1,2.9),'939':(1.12,5.6),'g12':(2,6.2)}
PALETTE=['242927','434b45','737970','b0985f','714d34','8b3630','60794a','9ba797',
         '2a353d','485156','8d989a','dacf99','9d724a','a86337','385436','b4bdac']

def palette():
    w=256
    head=[124,0x100f,w,w,w*4,0,0]+[0]*11+[32,65,0,32,0xff0000,0xff00,0xff,0xff000000,0x1000,0,0,0,0]
    raw=bytearray(b'DDS '+pack('<31I',*head))
    rng=random.Random(359)
    for y in range(w):
        for x in range(w):
            rgb=bytes.fromhex(PALETTE[x//64+y//64*4])
            v=rng.randint(-6,6)+(5 if y%13==0 else 0)
            if (x+y*17)%907==0:v+=31
            raw.extend([*(n+v for n in reversed(rgb)),255])
    file=DATA/'textures/lz/field.dds'
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_bytes(raw)

def design(name):
    parts=[]
    def bar(x,y,z,a,b,c,k,cut=0):
        u,v=a/2,b/2
        q=min(cut,min(u,v)*.83)
        corners=[(-u+q,-v),(u-q,-v),(u,-v+q),(u,v-q),(u-q,v),(-u+q,v),(-u,v-q),(-u,-v+q)]
        parts.append(([(x+dx,y+dy) for dx,dy in (corners if q else corners[::2])],z-c/2,z+c/2,k))
    def tube(x,y,z,r,length,k):
        parts.append(([(x+r*math.cos(j*math.pi/8),y+r*math.sin(j*math.pi/8)) for j in range(16)],z-length/2,z+length/2,k))
    if name in ('porter','medbag','guard'):
        cargo=name=='porter'
        w,h=(38,41) if cargo else (30,26)
        bar(0,0,0,w,h,16,4 if cargo else 14,4)
        bar(0,h/2-3,0,w+1,7,17,6 if cargo else 1,1)
        for x in (-w*.32,w*.32):
            bar(x,0,0,3,h+.5,17.4,0)
            bar(x,h*.19,9,4,4,1,3,.6)
        bar(0,-3,10,w*.53,h*.42,5,4 if cargo else 6,1.3)
        if name=='medbag':
            bar(0,-3,12.6,9,9,.5,11)
            bar(0,-3,13,7,2,.4,5)
            bar(0,-3,13,2,7,.4,5)
        elif cargo:
            bar(0,22,0,34,10,12,2,4.8)
            for x in (-10,10):bar(x,22,0,3,10.6,12.6,0)
            bar(0,-3,13,13,7,1,11)
            for j in range(5):bar(-5+j*2,-3,13.6,.6+j%2*.6,5,.3,0)
        else:
            for y in (-7,-3,1):bar(0,y,13,16,1.8,1,1)
    elif name.startswith('lz_notes_'):
        color={'rub':10,'usd':6,'eur':5,'uah':12}[name[-3:]]
        for j in range(5):bar(.08*(j%2),j*.17,0,15,.16,7,11 if j%2 else 15)
        bar(0,.82,0,14.9,.05,6.95,color)
        bar(0,.86,0,14,.05,6,11)
        bar(-4.6,.90,0,3.7,.04,5,color)
        for j in range(5):bar(3.9,.9,j*.75-1.6,4.1-j*.29,.05,.22,color)
        bar(-.45,.42,0,2.8,1.1,7.2,7)
        bar(-.45,1.01,0,2.85,.1,1.2,color)
    elif name.startswith('ammo_lz_'):
        row=ITEMS[name]
        cal=name.split('_')[2]
        dia,length=CALIBERS[cal]
        ap=float(row['k_ap'])
        tracer=row.get('tracer')=='on' or row.get('4to1_tracer')=='true'
        mark=13 if ap>=.5 else 10 if ap>=.25 else 6
        base=[4,8,2,14,9,12][list(CALIBERS).index(cal)%6]
        w=max(8,dia*5.8)
        depth=length+1.5
        bar(0,0,0,w,3.7,depth,base,.25)
        bar(0,1.45,0,w+.15,.88,depth+.12,1,.13)
        bar(0,1.5,0,w+.19,.42,depth+.16,mark)
        bar(0,-.24,depth/2,w-.9,1.75,.12,11,.16)
        n=list(ITEMS).index(name)+1
        for bit in range(8):
            bar((bit-3.5)*.75,-.24,depth/2+.1,.51 if n&(1<<bit) else .14,1.24,.12,0)
        for j in [-1,0,1]:
            x,y=j*dia*1.15,1.9+dia*.5
            z=-length*.5
            shell=cal=='g12'
            tube(x,y,z+.13,dia*.53,.26,3)
            tube(x,y,z+length*.41,dia*.49,length*.72,5 if shell else 3)
            if shell:
                tube(x,y,z+.55,dia*.51,1.04,3)
                tube(x,y,z+length*.88,dia*.49,length*.24,mark)
            else:
                tube(x,y,z+length*.78,dia*.39,length*.09,3)
                tube(x,y,z+length*.88,dia*.31,length*.16,12)
                tube(x,y,z+length*.975,dia*.21,length*.05,5 if tracer else mark)
    elif name.startswith('lz_cloth_'):
        row=ITEMS[name]
        slot=row['lz_slot']
        n=[k for k in ITEMS if k.startswith('lz_cloth_')].index(name)
        col=[6,8,4,9,1,14,2][n%7]
        trim=[1,4,8,6,0,9][n//7]
        if slot in ('upper','lower'):
            w=27 if slot=='upper' else 22
            bar(0,0,0,w,7,31,col,2)
            bar(0,3,0,w+.4,3,31.2,col,1)
            bar(0,4.6,0,1,.6,30,0)
            for s in (-1,1):
                bar(s*w*.27,5,1,8,1.1,10,trim,.4)
                bar(s*w*.27,5.7,-2,8.5,.5,3,col)
                bar(s*w*.27,6,-1.7,1,.3,1,3)
            if slot=='upper':
                bar(0,6,-12,14,4,6,trim,1.6)
                bar(0,7,-12,10,2.4,4,0,.7)
            else:
                bar(0,5,-12,22,1.5,4,trim)
                bar(0,6,-12,5,1,4,3)
        else:
            for side in (-1,1):
                x=side*6.2
                if slot=='hands':
                    bar(x,0,0,9,3,12,col,1)
                    bar(x,0,-6,9.7,3.4,4,trim,.8)
                    for j in range(4):bar(x-3.3+j*2.2,0,8,2,2.6,7-abs(j-1)*.9,col,.8)
                    bar(x+side*4.8,0,2,2.8,3,7,trim,1)
                else:
                    bar(x,0,0,11,2.5,27,0,1)
                    bar(x,3,0,10.8,6.6,26,col,2)
                    bar(x,9,-7,10.6,12,12,col,1.6)
                    bar(x,15,-7,11.1,2,12.6,trim,.8)
                    bar(x,16,-7,8,.35,9,0)
                    for i in range(4):bar(x,7+i*1.7,-.5,7,.7,.8,3)
    elif name in ITEMS:
        kind=name.split('_')[-1]
        typ=name.split('_')[-2]
        i=['ak','ar','bull','rifle','mg','smg','pistol','sniper','shotgun','short','gauss','launcher','knife','axe','throw'].index(typ)
        scale=.92+i*.012
        for points,z0,z1,color in design(kind):
            finish=[1,8,6,9,14,4,0,2][i%8] if color in (1,4,8) else color
            parts.append((points,z0*scale,z1*scale,finish))
    elif name=='cover':
        bar(0,0,0,5,4,22,1,1.3)
        bar(0,-1.7,0,5.5,.7,22.3,0,.2)
        for z in [-6,-2,2,6]:bar(0,0,z,5.2,4.2,.65,2,1.3)
        bar(0,.1,-11,2,1.5,1.4,8,.35)
    elif name=='rail':
        bar(0,0,0,2.4,1.5,17,1,.3)
        for n in range(14):bar(0,.95,n*1.2-7.8,3,.65,.78,9,.17)
        for z in [-6,6]:bar(0,-1,z,3.8,1,2.2,0,.2)
    elif name=='stock':
        bar(0,.9,1,4,3.7,19,1,1)
        bar(0,-2,-9,4.4,10,3.3,8,1)
        bar(0,-2,-11,4.6,10.2,1,0,1)
        for j in range(7):bar(0,-4+j*.65,-7+j*1.65,3.2,3,2.4,1,.45)
        bar(0,2.9,-3,4.8,1.5,11,4,.65)
        bar(0,.9,11,3.5,3.2,3.4,2,.25)
    elif name=='grip':
        bar(0,4.6,1,4.3,1.5,6.6,9,.3)
        bar(0,-.7,0,3.5,10,4.1,4,.85)
        for j in range(7):bar(0,2.75-j*1.18,0,3.8,.52,4.45,0,.22)
        bar(0,-5.7,0,4.4,1.2,5.1,1,.55)
    elif name=='front':
        bar(0,0,0,5.2,5.6,14,4,1.2)
        for z in [-6.6,6.6]:bar(0,0,z,5.6,6,1.3,1,1.25)
        for side in (-1,1):
            for j in range(4):bar(side*2.6,.6,-4.5+j*3,.35,1.3,1.6,0)
    elif name=='balance':
        bar(0,0,0,4.7,3.2,6.4,1,.7)
        for x in [-1.4,1.4]:tube(x,0,0,.6,6.8,2)
        bar(0,-1.6,0,4,.8,4.6,0)
    elif name in ('lamp','dot'):
        tube(0,0,0,1.42,10,8)
        for z in [-4.6,-1.8,1.3,3.6]:tube(0,0,z,1.6,.6,1)
        tube(0,0,5,2 if name=='lamp' else 1.65,2,9)
        tube(0,0,6,1.55 if name=='lamp' else .8,.15,11 if name=='lamp' else 5)
        bar(0,-1.8,0,3,1.4,4,0,.32)
        bar(0,1.45,-2,1.3,.5,1.2,13,.1)
    elif name=='case':
        bar(0,0,0,9,3.2,17,4,1)
        for z in [-6,6]:bar(0,0,z,9.3,3.6,2,0,.6)
        bar(0,1.8,0,5,.3,4,3)
        bar(0,2,0,3,.2,1,1)
    elif name=='garden':
        bar(0,6,0,40,12,30,4,.65)
        for z in [-14,14]:bar(0,11,z,42,3,3,12)
        for x in [-19,19]:bar(x,11,0,3,3,29,12)
        bar(0,12,0,35,1,25,0)
        for x in [-11,0,11]:
            for z in [-7,6]:
                bar(x,16,z,1,9,1,14)
                for j in [-1,1]:
                    bar(x+j*1.8,17+j,z,4,2,3,6,.86)
                    bar(x+j*2.5,20+j,z,3,2.6,4,14,.82)
    else:raise KeyError(name)
    return parts

def mesh(name):
    verts,faces=[],[]
    def face(points,normal,tangent,color):
        off=len(verts)
        for j in range(1,len(points)-1):faces.extend((off,off+j,off+j+1))
        x,y,z=normal
        u,v,w=tangent
        bitan=(y*w-z*v,z*u-x*w,x*v-y*u)
        for j,p in enumerate(points):
            theta=2*math.pi*j/len(points)
            uv=((color%4+.5+.4*math.cos(theta))/4,(color//4+.5+.4*math.sin(theta))/4)
            verts.append((*(n*.01 for n in p),*normal,*tangent,*bitan,*uv,0))
    for loop,a,b,k in design(name):
        face([(x,y,b) for x,y in loop],(0,0,1),(1,0,0),k)
        face([(x,y,a) for x,y in reversed(loop)],(0,0,-1),(1,0,0),k)
        for p,q in zip(loop,loop[1:]+loop[:1]):
            dx,dy=q[0]-p[0],q[1]-p[1]
            d=math.hypot(dx,dy)
            face([(*p,a),(*q,a),(*q,b),(*p,b)],(dy/d,-dx/d,0),(dx/d,dy/d,0),k)
    return verts,faces

def chunk(tag,body):
    return pack('<II',tag,len(body))+body

@lru_cache(maxsize=256)
def encode(name):
    vertices,idx=mesh(name)
    lower=tuple(min(v[i] for v in vertices) for i in range(3))
    upper=tuple(max(v[i] for v in vertices) for i in range(3))
    mid=tuple((a+b)*.5 for a,b in zip(lower,upper))
    half=tuple((b-a)*.5 for a,b in zip(lower,upper))
    radius=math.hypot(*half)
    def header(kind):
        return chunk(1,pack('<BBH10f',4,kind,0,*lower,*upper,*mid,radius))
    geometry=header(5)+chunk(2,b'lz\\field\0models\\model\0')
    geometry+=chunk(3,pack('<II',1,len(vertices))+b''.join(pack('<14fI',*v) for v in vertices))
    geometry+=chunk(4,pack('<I',len(idx))+pack(f'<{len(idx)}H',*idx))
    obb=pack('<15f',1,0,0,0,1,0,0,0,1,*mid,*half)
    bone=chunk(13,pack('<I',1)+b'lz_root\0\0'+obb)
    shape=pack('<HH',1,0)+obb+pack('<12f',*mid,radius,*mid,0,1,0,half[1]*2,max(half[0],half[2]))
    limits=pack('<4f',0,0,1,1)*3
    joint=pack('<I',0)+limits+pack('<ffIfff',1,1,0,0,0,0)
    bind=pack('<10f',0,0,0,0,0,0,1 if name=='garden' else .24,*mid)
    ik=chunk(16,pack('<I',1)+b'default_object\0'+shape+joint+bind)
    return header(10)+chunk(9,chunk(0,geometry))+bone+ik

if __name__=='__main__':
    palette()
    folder=DATA/'meshes/dynamics/lz'
    folder.mkdir(parents=True,exist_ok=True)
    for k in NAMES:
        (folder/(k+'.ogf')).write_bytes(encode(k))
        print(k,len(mesh(k)[1])//3,'triangles')
