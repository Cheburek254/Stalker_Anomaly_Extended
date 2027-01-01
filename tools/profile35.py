"""Read-only inventory of portable MO2. Never writes to any game folder."""
import argparse
import json
from pathlib import Path
import re
import release35 as release
from summary_report import OUT,write


def entry(raw,key):
    match=re.search('^'+re.escape(key)+r'=(.*)$',raw,re.M)
    return match[1].removeprefix('@ByteArray(').removesuffix(')').replace('\\\\','\\') if match else ''


def local(root,data):
    if not (root/'portable.txt').is_file():
        raise ValueError("Expected portable MO2")
    cfg=(root/'ModOrganizer.ini').read_text('utf-8-sig')
    active=entry(cfg,'selected_profile')
    binary=Path(entry(cfg,'1\\binary'))
    game=Path(entry(cfg,'gamePath'))
    profile_dir=root/'profiles'
    profiles={}
    for path in sorted(profile_dir.glob('*/modlist.txt')):
        profiles[path.parent.name]=[s[1:] for s in path.read_text('utf-8-sig').splitlines() if s.startswith('+')]
    if active not in profiles:
        raise ValueError("Selected profile missing")
    folder=root/'mods/Living Zone'
    def index(path):
        return {p.relative_to(path).as_posix().lower():p for p in (path/'gamedata').rglob('*') if p.is_file()}
    installed=index(folder)
    overlays={'overwrite':index(root/'overwrite')}
    for name in profiles[active]:
        if name!='Living Zone' and name not in ('.','..') and not re.search(r'[\\/:]',name):
            overlays[name]=index(root/'mods'/name)
    rows=[]
    for name,src in data.items():
        path=installed.pop(name.lower(),None)
        status='Добавится' if not path else 'Совпадает' if src==path.read_bytes() else 'Изменится'
        other=[mod for mod,files in overlays.items() if name.lower() in files]
        rows.append([name,status,', '.join(other) or '—'])
    for k in sorted(installed):
        rows.append([k,'Вне архива','—'])
    actual=folder/'gamedata/scripts/lz_core.script'
    version=None
    if actual.is_file():
        m=re.search(rb'\[Living Zone\] ([0-9.]+) core ready',actual.read_bytes())
        version=m[1].decode() if m else None
    stats={k:sum(r[1]==k for r in rows) for k in ('Добавится','Изменится','Совпадает','Вне архива')}
    from diagnostics35 import NAME,REL,SRC,content
    diag=root/'mods'/NAME/REL
    diagnostics=NAME in profiles[active] and diag.is_file() and diag.read_bytes()==content(SRC)
    return dict(diagnostics=diagnostics,selected=active,enabled='Living Zone' in profiles[active],version=version,
                dx11=binary.is_file() and binary.resolve()==(game/'bin/AnomalyDX11.exe').resolve(),
                conflicts=sum(r[2]!='—' for r in rows),stats=stats),rows


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mo2',type=Path)
    opt=parser.parse_args()
    details,rows=local(opt.mo2,release.verify(release.ARCHIVE))
    print(details)
    s=details['stats']
    note=' '.join(k+' '+str(n)+'.' for k,n in s.items())
    write('profile35','Сравнение с профилем MO2',
          f"Активный профиль «{details['selected']}». На диске {details['version'] or 'версия не определена'}, архив {release.VERSION}. {note} Пересечений с включёнными дополнениями и overwrite по имени файла — {details['conflicts']}.",
          ['Файл','Состояние при обновлении','Совпадающий путь'],rows,
          'Проверка только для чтения. Сравнение путей не устанавливает совместимость скриптов и DLTX. Архив рассчитан на новую игру. Не смешивайте версии в одной папке.')
    (OUT/'profile35.json').write_text(json.dumps(details,ensure_ascii=False,indent=2),'utf8')


if __name__=='__main__':
    main()
