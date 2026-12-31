"""Read-only mod overlay audit. No scripts from optional mods are executed."""
import argparse
from pathlib import Path
from summary_report import write

WATCH = {
    'actor_effects': ('Анимации', 'play_item_fx', 'item_in_use'),
    'actor_status_sleep': ('Потребности', 'get_sleep_deprivation', 'last_sleep'),
    'actor_status_thirst': ('Потребности', 'get_water_deprivation', 'last_drink'),
    'ui_mutant_loot': ('Разделка', 'UIMutantLoot:Loot'),
    'bind_stalker_ext': ('Травмы', 'actor_on_hit_callback'),
    'item_repair': ('Ремонт', 'UIRepair:OnRepair'),
    'ka_travel': ('Проводники', 'get_travel_cost_for'),
    'ui_inventory': ('Инвентарь', 'TMode_Buy', 'TMode_Sell'),
    'pda_dynamic_tabs': ('КПК', 'function register(')
}


def audit(roots):
    rows = []
    for script, (feature, *markers) in WATCH.items():
        copies = []
        for index, root in enumerate(roots):
            path = root / 'scripts' / (script + '.script')
            if path.is_file():
                copies.append((index, path.read_bytes()))
        if copies:
            i, data = copies[-1]
            missing = [key for key in markers if key.encode() not in data]
            status = 'Нет ' + ', '.join(missing) if missing else 'Маркеры найдены'
            source = ['Игра', 'MT'][i] if i < 2 else f'Мод {i-1}'
            if i >= 2 and (len(copies) < 2 or data != copies[-2][1]):
                status += ' · проверить замену'
        else:
            source, status = '—', 'Файл отсутствует'
        rows.append([feature, script, source, len(copies), status])
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('roots', type=Path, nargs='*', help='Unpacked data, MT, then mod gamedata directories in ascending priority')
    roots = parser.parse_args().roots
    if not roots:
        data = Path(__file__).resolve().parents[2] / 'work/inspect153'
        roots = [data/'data', data/'mt']
    if len(roots) < 2 or not all((root/'scripts').is_dir() for root in roots):
        parser.error('Supply game data and MT folders containing scripts/')
    write('compat31', 'Точки пересечения дополнений', 'Слои в порядке загрузки от игры и MT до последнего мода. Проверяются имена API в верхней копии каждого файла. Скрипты не исполняются.',
          ['Раздел', 'Скрипт', 'Источник', 'Копий', 'Результат'], audit(roots),
          'Проверка имён не подтверждает совместимость. Аддоны с отдельными файлами могут менять обработчики динамически. В КПК можно раздельно отключить вмешательство в травмы, потребности и длительность анимаций.')
