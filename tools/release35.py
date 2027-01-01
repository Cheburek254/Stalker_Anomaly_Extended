"""Validate and play the shipped scripts inside LuaJIT with engine doubles."""
import hashlib
import json
import marshal
import os
import re
import zipfile
from pathlib import Path

from lupa.luajit21 import LuaRuntime

import campaign
import economy
from payload import MOD, ROOT, files, content as canonical
from summary_report import OUT, write

TOOLS = ROOT / 'tools'
CONFIG = json.loads((ROOT/'data/dependencies.json').read_text('utf8'))
VERSION = CONFIG['prototype']
ARCHIVE = OUT / f'LivingZone-{VERSION}-MO2.zip'


def verify(archive):
    expected = {p.relative_to(MOD).as_posix(): p for p in files()}
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist()) != len(expected) or set(z.namelist()) != set(expected) or z.testzip():
            raise ValueError('Missing, duplicate, corrupt or unapproved archive entries')
        data = {n: z.read(n) for n in z.namelist()}
    for n, content in data.items():
        if content != canonical(expected[n]):
            raise ValueError('Payload drift: '+n)
    return data


def write_manifest(archive, data):
    inventory = {name: hashlib.sha256(buf).hexdigest() for name, buf in sorted(data.items())}
    manifest = dict(version=VERSION, game=CONFIG['game'], new_game=CONFIG['new_game'],
                    renderer=CONFIG['renderer'], engine=CONFIG['engine']['candidate_tag'],
                    verified_in_game=False, archive=archive.name,
                    sha256=hashlib.sha256(archive.read_bytes()).hexdigest(), files=inventory)
    (OUT/f'LivingZone-{VERSION}-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf8')
    return manifest


def callback(game):
    src = (game/'scripts/task_manager.script').read_bytes()
    body = re.search(rb'^function task_callback\(tsk, state\).*?^end\b', src, re.M | re.S)
    if not body:
        raise ValueError('Task manager callback was changed')
    return body[0]


def boot(code, task, side, seed, dump=None):
    vm = LuaRuntime(encoding='cp1251')
    vm.execute((TOOLS/'sandbox35.lua').read_bytes())
    vm.execute(task)
    observed='zzz_lz_diagnostics' in code
    if observed:
        vm.execute("""
        tick=0
        time_global=function()return tick end
        device=function()return {is_paused=function()return false end} end
        log_errors=0
        log_receipts=0
        printf=function(s)
            if s:find("event=observer_error") or s:find("event=missing") or
               s:find("event=unavailable") or s:find("event=rollback") then log_errors=log_errors+1;last_error=s end
            if s:find("event=receipt") then log_receipts=log_receipts+1 end
        end
        """)
    g = vm.globals()
    for name in sorted(code):
        g.load_module(name, code[name])
    for name in sorted(code):
        fn = g[name].on_game_start
        if fn:
            fn()
    g.boot(side, seed, None if dump is None else vm.table_from(dump, recursive=True))
    if observed:
        vm.execute("""
        local function last(k) hooks[k][#hooks[k]]() end
        last("actor_on_first_update")
        local original=step
        step=function(...)
            original(...)
            tick=tick+800
            last("actor_on_update")
            assert(log_errors==0 and log_receipts>0,last_error or "no observed receipts")
        end
        """)
    return vm


def scripts(data):
    return {Path(n).stem: v for n, v in data.items() if n.endswith('.script')}


def run(code, task, side, seed, days, expense, late=False, resume=False):
    vm = boot(code, task, side, seed)
    for i, day in enumerate(days, 1):
        vm.globals().step(i, vm.table_from(day, recursive=True), expense, late)
        if i == 21 and resume:
            dump = marshal.loads(marshal.dumps(campaign.plain(vm.globals().snapshot())))
            vm = boot(code, task, side, seed, dump)
    result = campaign.plain(vm.globals().result())
    assert result['tasks'] == sum(x['n'] for x in days)
    return result


def compare(code, game):
    task = callback(game)
    pools = economy.reward_pools(game)
    rows = []
    for side, entry in campaign.ORIGINS.items():
        for pace, late in [(2, False), (3.5, False), (3.5, True), (6, False)]:
            seed = 153
            days = campaign.schedule(pools[entry['sample']], pace, seed)
            results = [run(code, task, side, seed, days, 9500, late, resume) for resume in (False, True)]
            assert results[0] == results[1], (side, pace, results)
            r = results[0]
            rows.append([entry['name'], '3–4' if pace == 3.5 else pace, 'да' if late else 'нет', r['tasks'],
                         r['paid'], r['remaining'], r['cash'], r['unfunded'], r['warnings'], r['hunts']])
    return rows


def main():
    data = verify(ARCHIVE)
    rows = compare(scripts(data), Path(os.environ['LZ_GAME']))
    import diagnostics35
    observed=scripts(data)
    observed[diagnostics35.SRC.stem]=diagnostics35.package()
    assert rows==compare(observed,Path(os.environ['LZ_GAME'])), 'Observer affected playthrough'
    print('Matched 96 instrumented runs')
    manifest = write_manifest(ARCHIVE, data)
    write('release35', 'Проверка сборки '+VERSION,
          f"{len(data)} файлов внутри архива. Для каждой строки сравнили два прохождения по 42 дня. Одно шло непрерывно, другое продолжалось после переноса сохранения на 21-й день в новую среду LuaJIT. Итоги совпали. Повтор с включённым логером дал те же показатели во всех 96 прогонах.",
          ['Старт', 'Темп', 'Задержка', 'Задания', 'Внесено', 'Долг', 'Остаток', 'Дефицит', 'Письма', 'Дни поиска'], rows,
          'Игра и MO2 не запускались. Карта, инвентарь, касса и доступ к дому имитируются. Размеры наград взяты из локальных конфигов. Заложены расходы 9 500 ₽ в день, заём, водосборник и один дополнительный груз. Дефицит показывает расходы, на которые не хватило наличных. При задержке взносы начинаются с 15-го дня. Дни поиска включают действующие заказы без назначенной группы.')
    print('Verified', len(rows)*2, 'runs,', manifest['sha256'])


if __name__ == '__main__':
    main()
