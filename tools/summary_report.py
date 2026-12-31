"""Shared UTF-8/Excel and mobile HTML for deterministic balance checks."""
import csv
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'build'


def write(key, title, lead, head, rows, note):
    OUT.mkdir(exist_ok=True)
    assert rows and all(len(row) == len(head) for row in rows)
    with (OUT / (key+'.csv')).open('w', newline='', encoding='utf-8-sig') as f:
        csv.writer(f, delimiter=';').writerows([head, *rows])
    html = f"""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{escape(title)}</title><style>
body{{margin:4% auto;max-width:1080px;padding:1em;font:17px/1.5 system-ui;background:#171e21;color:#e3e5da}}
a,h1{{color:#f4c572}}h1{{line-height:1.15}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{padding:.5em;text-align:right}}tr:nth-child(even){{background:#242f34}}th{{color:#b4d7cd}}
tr:hover{{background:#34413e}}td:first-child,th:first-child{{text-align:left}}div{{overflow:auto}}</style>
<h1>{escape(title)}</h1><p>{escape(lead)}</p><div><table>"""
    for i, row in enumerate([head, *rows]):
        tag = 'td' if i else 'th'
        html += '<tr>' + ''.join(f'<{tag}>{escape(str(v))}</{tag}>' for v in row) + '</tr>'
    html += f'</table></div><p>{escape(note)}</p><p><a href="{key}.csv">Скачать таблицу</a></p></html>'
    (OUT / (key+'.html')).write_text(html, 'utf8')
    print(key, len(rows), rows[0], rows[-1])
