"""Audit an installed MT copy and exercise only its pinned xrCore PPL header."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from summary_report import OUT, write

PIN = '5bfd2f82bd1f90800c9d40ca5b8e260e83c5cf12'
HEADER = 'a7f172e60a01b1761377869449a5726c7f7f09df2da639b6b44faa6d7ce031dd'
TOOLS = Path(__file__).resolve().parent


def inventory(root, archive):
    rows = []
    with ZipFile(archive) as z:
        for i in z.infolist():
            if i.is_dir():
                continue
            if not re.fullmatch(r'(?:bin/|db/mods/)[a-zA-Z0-9._-]+', i.filename):
                raise ValueError('Unexpected MT archive path')
            file = root/i.filename
            match = file.is_file() and file.stat().st_size == i.file_size
            if match:
                with file.open('rb') as installed, z.open(i) as original:
                    match = hashlib.file_digest(installed, 'sha256').digest() == hashlib.file_digest(original, 'sha256').digest()
            rows.append((i.filename, match))
    return rows


def settings(root):
    cfg = (root/'appdata/user.ltx').read_text('cp1251', errors='replace')
    flags = dict(re.findall(r'^(mt_\w+|r2_mt)\s+(\S+)',cfg,re.M))
    args = (root/'commandline.txt').read_text('utf8', errors='replace').strip()
    log = max((root/'appdata/logs').glob('xray*.log'), key=lambda p:p.stat().st_mtime)
    text = log.read_text('cp1251', errors='replace')
    def match(pattern):
        m = re.search(pattern,text)
        return m[1] if m else None
    return dict(flags=flags, switches=re.findall(r'-(?:cpu_affinity|max-threads(?:\s+\d+)?)\b',args),
                cpu=match(r'CPU cores/threads:\s*([0-9/]+)'), version=match(r'Modded Exes MT version ([0-9.]+)'),
                core=match(r"'xrCore' build (\d+)"), previous=match(r'\[Living Zone\] ([0-9.]+) core ready'),
                fatal='FATAL ERROR' in text)


def sources(path):
    with ZipFile(path) as z:
        if z.comment.decode('ascii') != PIN:
            raise ValueError('Unexpected source revision')
        def source(k):
            return z.read('xray-monolith-main/src/'+k)
        header = source('xrCore/_thread_types.h')
        if hashlib.sha256(header).hexdigest() != HEADER:
            raise ValueError('Unexpected engine header')
        checks = {'xrEngine/device.cpp': ['secondary_tasks.run','secondary_tasks.wait','CalculateBonesThread','GameThread'],
                  'xrCore/_thread_types.h':['concurrency::task_group','concurrency::parallel_for'],
                  'xrGame/Level_Bullet_Manager.cpp':['mtBullets','seqParallel'],
                  'xrEngine/EngineThreading.cpp':['mt_Scheduler','Device.seqParallel'],
                  'xrCPU_Pipe/ttapi.cpp':['CPU::GetProcessThreadCount','-max-threads']}
        for file, markers in checks.items():
            data = source(file)
            if not all(m.encode() in data for m in markers):
                raise ValueError(file)
        return header


def executable(header, target):
    if target not in ("mt_probe","mt_routes"):
        raise ValueError("Unexpected probe")
    if hashlib.sha256(header).hexdigest()!=HEADER:
        raise ValueError('Header mismatch')
    directory = OUT/'probe'
    directory.mkdir(exist_ok=True,parents=True)
    (directory/'_thread_types.h').write_bytes(header)
    vswhere = Path(os.environ['ProgramFiles(x86)'])/'Microsoft Visual Studio/Installer/vswhere.exe'
    where = subprocess.check_output([vswhere,'-products','*','-latest','-requires',
        'Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath','-utf8']).decode('utf8').strip()
    if not where:
        raise ValueError('No MSVC x64 tools')
    env = dict(os.environ,LZ_VCVARS=str(Path(where)/'VC/Auxiliary/Build/vcvarsall.bat'))
    subprocess.run([str(TOOLS/(target+'.cmd'))], check=True, cwd=directory, env=env, timeout=90)
    return directory/(target+'.exe')


def probe(header):
    binary=executable(header,'mt_probe')
    return parse(subprocess.check_output([binary],cwd=binary.parent,timeout=30,text=True))


def parse(text):
    rows = []
    wall=cpu=0
    for line in text.splitlines():
        p = line.split()
        if p[0]=='combined':
            wall,cpu=map(float,p[1:])
            continue
        name,threads,logical,cores,peak,ms,_,match=p
        if match!='1':
            raise ValueError('Parallel result mismatch')
        rows.append([name,int(threads),int(logical),int(cores),int(peak),float(ms),'да'])
    if len(rows)!=17 or rows[0][0]!='serial' or min(min(r[1],r[2],r[3],r[4]) for r in rows[1:])<2 or wall<=0 or cpu<=wall*1.1:
        raise ValueError('Multicore execution not demonstrated')
    return rows,round(cpu/wall,2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('game',type=Path,help='Working Anomaly-MT installation')
    parser.add_argument('archive',type=Path,help='MT distribution ZIP')
    parser.add_argument('source',type=Path,help='Pinned xray-monolith-main ZIP')
    args = parser.parse_args()
    checks=inventory(args.game,args.archive)
    if not checks or not all(ok for _,ok in checks):
        raise SystemExit('MT copy does not match archive: '+str([k for k,ok in checks if not ok]))
    cfg=settings(args.game)
    rows,ratio=probe(sources(args.source))
    seen=[r[3] for r in rows[1:]]
    span=str(max(seen)) if min(seen)==max(seen) else f'{min(seen)}–{max(seen)}'
    (OUT/'engine35.json').write_text(json.dumps(dict(commit=PIN,checks=checks,config=cfg,
        trials=rows,cpu_to_wall=ratio),indent=2),'utf8')
    flags='  '.join(f'{k}={v}' for k,v in cfg['flags'].items())
    write('engine35','Проверка нескольких ядер',
        f"Совпали все файлы MT из локального ZIP ({len(checks)}). Старый журнал сообщает MT {cfg['version']}, xrCore {cfg['core']}, процессор {cfg['cpu']}, мод {cfg['previous']}. В 16 параллельных проходах использовано {span} физических ядер. Суммарное процессорное время / время по часам = {ratio}.",
        ['Функция','Потоки','Логические','Ядра','Активные вызовы','мс','Совпало'],rows,
        'Проверен локальный заголовок xrCore с MSVC и PPL. Поток может мигрировать между ядрами. Активные вызовы включают вытесненные. Данные не измеряют FPS или стабильность Anomaly. Параметры из user.ltx — '+flags)
    print(cfg,'CPU/wall',ratio)


if __name__=='__main__':
    main()
