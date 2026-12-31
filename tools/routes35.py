"""Cross-check every relay path, then optionally build and run the pinned MT test."""
import argparse
from pathlib import Path
import statistics
import subprocess
from lupa.luajit21 import LuaRuntime

import engine35
from scenarios import SCRIPTS
from summary_report import OUT,write

TOOLS=Path(__file__).parent

def fixture(directory):
    directory.mkdir(exist_ok=True,parents=True)
    vm=LuaRuntime(encoding='cp1251')
    vm.execute(b'\n'.join(p.read_bytes() for p in (SCRIPTS/'lz_network.script',
        TOOLS/'route_reference.lua',TOOLS/'route_fixture.lua')))
    g=vm.globals()
    with (directory/'routes.txt').open('w',encoding='ascii',newline='\n') as stream:
        stream.write(g.graph())
        for h in range(0,1008,24):
            block=g.cases(h,h+23)
            assert block.count('\n')==24*24*4*2
            stream.write(block)
    print('LuaJIT relay paths identical for 193536 queries')


def native(source):
    binary=engine35.executable(engine35.sources(source),'mt_routes')
    text=subprocess.check_output([binary],cwd=binary.parent,timeout=30,text=True)
    rows=[]
    for i,name in enumerate(('Последовательно','xr_parallel_for','xr_task_group')):
        samples=[s.split() for s in text.splitlines() if s.startswith(str(i)+' ')]
        assert len(samples)==5 and all(int(s[1])==193536 for s in samples)
        median=round(statistics.median(float(s[4]) for s in samples),2)
        threads=max(int(s[2]) for s in samples)
        logical=max(int(s[3]) for s in samples)
        if i and min(threads,logical)<2:
            raise ValueError('No parallelism observed')
        rows.append([name,len(samples),193536,threads,logical,median,0])
    write('routes35','Маршруты КПК на нескольких ядрах',
        'Сравнили 42 дня на 24 картах для четырёх уровней радио в обычных условиях и при перебоях. Сверяем каждый переход до кассы и внешнего шлюза с прежней и новой версиями Lua.',
        ['Расчёт C++','Серий','Запросов за серию','До потоков','До логич. процессоров','Медиана, мс','Расхождений'],rows,
        'Отдельный тест на заголовке xrCore. Каждый поток читает снимок сети и записывает только свой участок. Время дано для большой партии без загрузки данных. В игру включён однопроходный поиск Lua. Вызовов движка и Lua из рабочих потоков нет. Для сравнения FPS нужен игровой прогон.')
    print(rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path)
    args=parser.parse_args()
    fixture(OUT/'probe')
    if args.source:
        native(args.source)
