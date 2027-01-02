"""Package a separate, opt-in MO2 observer. No writes to the Anomaly installation."""
import argparse
from pathlib import Path
import zipfile
from payload import ROOT, content

NAME='Living Zone Diagnostics'
SCRIPT='zzz_lz_diagnostics.script'
SRC=ROOT/'tools/diagnostics'/SCRIPT
REL='gamedata/scripts/'+SCRIPT
OUT=ROOT/'build'
ARCHIVE=OUT/'LivingZone-Diagnostics-0.35.9-MO2.zip'

def package():
    OUT.mkdir(exist_ok=True)
    data=content(SRC)
    data.decode('ascii')
    with zipfile.ZipFile(ARCHIVE,'w') as archive:
        archive.writestr(zipfile.ZipInfo(REL),data,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(ARCHIVE) as archive:
        if archive.namelist()!=[REL] or archive.read(REL)!=data:
            raise ValueError('Observer archive mismatch')
    return data

def deploy(root,data):
    root=root.resolve(strict=True)
    mod=root/'mods'/NAME
    target=mod/REL
    profile=root/'profiles/Living Zone/modlist.txt'
    core=root/'mods/Living Zone/gamedata/scripts/lz_core.script'
    if not (root/'portable.txt').is_file() or any(p.resolve()!=p for p in (target,profile,core)):
        raise ValueError('Expected portable MO2 with local folders')
    if b'[Living Zone] 0.35.9 core ready' not in core.read_bytes():
        raise ValueError('Install Living Zone 0.35.9 first')
    raw=profile.read_bytes()
    text=raw.decode('utf-8-sig')
    rows=text.splitlines()
    if rows.count('+Living Zone')!=1:
        raise ValueError('Expected one enabled Living Zone')
    for p in mod.rglob('*'):
        if p.is_file() and p not in (target,mod/'meta.ini'):
            raise ValueError('Unexpected files in observer directory')
    if target.exists() and not target.read_bytes().startswith((b'-- Living Zone 0.35.8 optional observer.', b'-- Living Zone 0.35.9 optional observer.')):
        raise ValueError('Unknown observer file')
    rows=[r for r in rows if r not in ('+'+NAME,'-'+NAME)]
    rows.insert(rows.index('+Living Zone'),'+'+NAME)
    nl='\r\n' if '\r\n' in text else '\n'
    updated=(nl.join(rows)+nl).encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf8')
    backup=OUT/'modlist-before-diagnostics.txt'
    if not backup.exists():
        backup.write_bytes(raw)
    target.parent.mkdir(parents=True,exist_ok=True)
    for path,blob in [(target,data),(profile,updated)]:
        if path.exists() and path.read_bytes()==blob:
            continue
        if path==profile and path.read_bytes()!=raw:
            raise ValueError('Profile changed during install')
        temp=path.with_name(path.name+'.lz-new')
        with temp.open('xb') as f:
            f.write(blob)
        temp.replace(path)
        if path.read_bytes()!=blob:
            raise ValueError('Write verification failed')
    print('Verified',NAME,profile.parent.name)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--mo2',type=Path)
    opt=parser.parse_args()
    data=package()
    if opt.mo2:
        deploy(opt.mo2,data)
    print(ARCHIVE)
