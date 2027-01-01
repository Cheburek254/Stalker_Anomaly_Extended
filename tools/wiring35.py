"""Trace literal Lua dependencies in the actual MO2 payload against the project map."""
from collections import defaultdict,deque
from pathlib import Path
import re
from lupa.luajit21 import LuaRuntime

import check
import release35 as release
from summary_report import write

CALL=re.compile(r'(?<![\w.:])(lz_\w+)\s*\.\s*(\w+)')
LITERALS=re.compile(r'''--\[\[.*?\]\]|--[^\n]*|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\[\[.*?\]\]''',re.S)


def refs(src):
    return set(CALL.findall(LITERALS.sub(" ",src)))


def scan(files,modules):
    labels=defaultdict(list)
    for row in modules:
        for name in re.findall(r'\blz_\w+',row['file']):
            labels[name].append(row['name'])
    if set(files)!=set(labels):
        raise ValueError(f'Update module map: {sorted(set(files)^set(labels))}')
    vm=LuaRuntime(encoding='cp1251')
    vm.execute((release.TOOLS/'sandbox35.lua').read_bytes())
    g=vm.globals()
    for name in sorted(files):
        g.load_module(name,files[name])
    roots=[]
    graph={}
    registrations={}
    for name,src in files.items():
        edges=refs(src.decode('cp1251'))
        graph[name]=edges
        for other,member in edges:
            if other not in files or g[other][member] is None:
                raise ValueError(f'{name} uses missing {other}.{member}')
        if g[name].on_game_start:
            roots.append(name)
        registrations[name]=set(re.findall(rb'RegisterScriptCallback\("(\w+)"',src))
    parents={k:None for k in roots}
    queue=deque(sorted(roots))
    while queue:
        node=queue.popleft()
        for other,_ in sorted(graph[node]):
            if other not in parents:
                parents[other]=node
                queue.append(other)
    if set(files)-parents.keys()!={'lz_campaign'}:
        raise ValueError(f'Check isolated scripts: {sorted(set(files)-parents.keys())}')
    rows=[]
    for name in sorted(files):
        kind='Модель кампании' if name=='lz_campaign' else 'Запуск' if name in roots else 'Модуль'
        incoming=parents.get(name) or '—'
        rows.append([name,', '.join(labels[name]),kind,incoming,len(graph[name]),len(registrations[name])])
    return rows,len(roots),sum(map(len,graph.values()))


if __name__=='__main__':
    files=release.scripts(release.verify(release.ARCHIVE))
    rows,roots,n=scan(files,check.load())
    write('wiring35','Связи скриптов в архиве',
          f'{len(rows)} скриптов, {roots} точек запуска и {n} прямых ссылок на поля и функции. Все файлы перечислены на карте. Названия проверены в LuaJIT.',
          ['Скрипт','Раздел','Тип','Пример входа','Прямых ссылок','Событий'],rows,
          'Проверяются явные обращения вида lz_module.field. Число событий относится к регистрации по имени в файле. Косвенные вызовы через переменные и действия самого движка требуют отдельных проверок. lz_campaign используется только для симуляций.')
