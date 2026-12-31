"""Validate the evidence spots against the Russian Anomaly smart terrain registry."""
import os
from pathlib import Path
from xml.etree import ElementTree as ET

import campaign
from summary_report import write


def routes(root):
    cfg = root/'configs'
    xml = ET.parse(cfg/'text/rus/st_smart_names.xml').getroot()
    labels = {e.get('id'): e.findtext('text') for e in xml.findall('string')}
    props = (cfg/'misc/simulation_objects_props.ltx').read_text('cp1251', errors='replace')
    v = campaign.engine().globals()
    rows = []
    for side, entry in campaign.ORIGINS.items():
        region, smart = v.lz_lending.point(side)
        assert f'[{smart}]' in props, smart
        label = labels['st_'+smart+'_name']
        amount = v.lz_debtor.profile(side)[0]
        rows.append([entry['name'], region, label, amount, amount//4, 3*amount//4])
    return rows


if __name__ == '__main__':
    rows = routes(Path(os.environ['LZ_GAME']))
    write('lending33', 'Оспаривание долга', 'Двенадцать точек для записи в КПК. Для получения копии нужен действующий график. Для подачи заявления потребуется банковский канал.',
          ['Группировка', 'Карта', 'Место', 'Долг', 'Снижение', 'Итог'], rows,
          'Суммы в рублях. Излишек поступает на счёт. Имена точек сверены с локальными конфигами, доступность подхода проверяется в игре.')
