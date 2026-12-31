"""Build the Russian shortlist and flag file conflicts without running mods."""
import argparse
import json
from html import escape
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from compat31 import WATCH
from payload import ROOT, files, MOD
from summary_report import OUT, write

DATA = ROOT/'data/addons.json'
DOC = ROOT/'docs/addons-35.md'
GROUPS = {'A':'Первый профиль анимаций', 'B':'Вторая очередь и отдельные варианты',
          'C':'Только для новой игры с расширенной картой', 'D':'Исключить из текущей сборки'}
GAMMA = 'https://github.com/Grokitach/Stalker_GAMMA/blob/main/G.A.M.M.A/modpack_data/modlist.txt'
NOTE = ('Начинаем с Anomaly 1.5.3, MT 2026.12.26 и «Живой Зоны». После контрольной новой игры подключаем по одному пакету. '
        'Порядок ниже выбран для проверки проекта. Столбец «После» задаёт порядок прогона и не заменяет требования автора. '
        'Внешние архивы не включены в наш ZIP. Совместимость с игровым клиентом ещё не проверена.')


def load(path=DATA):
    entries=json.loads(path.read_text('utf8'))
    known={}
    for row in entries:
        key=row['id']
        if key in known or row['phase'] not in GROUPS or not row['url'].startswith('https://'):
            raise ValueError(key)
        for name in row['after']:
            if name not in known or known[name]['phase']>row['phase']:
                raise ValueError('Load order: '+key)
        known[key]=row
        row['order']=', '.join(known[k]['name'] for k in row['after']) or 'MT'
    return entries


def render(entries):
    doc=['# Дополнения к «Живой Зоне»', '', NOTE, '',
         f'Номера взяты из [списка GAMMA]({GAMMA}). Имена важнее номеров, порядок меняется между обновлениями. '
         'По возможности используем исходный пакет автора, сохраняем его версию и отдельную папку MO2. '
         'Упоминание в сборке не подтверждает совместимость с нашей версией.', '']
    html=['''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Дополнения • Живая Зона</title><style>
body{background:#121918;color:#e3e9e3;font:17px/1.5 system-ui;margin:auto;max-width:1060px;padding:3vw}
h1{font-size:clamp(2rem,4vw,3rem);line-height:1.13}h2{font-size:1.3rem;color:#c5d6c7;margin-top:2em}
a{color:#eac383}article{padding:1em 1.25em;background:#1a2424;border-left:3px solid #6b977d;margin-block:1em}
article p{margin-bottom:0}small{color:#a7c3b9}button,input{padding:.65em 1em;color:inherit;background:#203333;
border:1px solid #47665d;border-radius:4px;font:inherit;margin:.15em}button{cursor:pointer}button[aria-pressed=true]{background:#eac383;color:#121918}
nav{display:flex;flex-wrap:wrap;align-items:center}input{min-width:0}a:focus,button:focus{outline:2px solid #ddf}
</style><main><h1>Что взять для сборки</h1>''',
          '<p>'+escape(NOTE)+'</p><p><a href="'+GAMMA+'">Список GAMMA</a> · Номера могут меняться между версиями.</p>',
          '<nav><input type="search" aria-label="Поиск" placeholder="Поиск по названию"><button data-mode="*" aria-pressed="true">Все</button>']
    for k,caption in zip(GROUPS,('Сначала','Потом','Карты','Исключить')):
        html.append(f'<button data-mode="{k}" aria-pressed="false">{caption}</button>')
    html.append('</nav><p id="count" aria-live="polite"></p>')
    for k,title in GROUPS.items():
        doc.extend(['## '+title, '', '| Пакет и источник | GAMMA | После | Что проверить |','|---|---|---|---|'])
        html.append(f'<section data-phase="{k}"><h2>{title}</h2>')
        for r in entries:
            if r['phase']!=k:
                continue
            doc.append('| [{name}]({url}) | {number} | {order} | {note} |'.format(**r))
            html.append(('<article><strong><a target="_blank" rel="noopener" href="{url}">{name}</a></strong>'
                         '<br><small>GAMMA · {number} &nbsp; / &nbsp; После · {order}</small><p>{note}</p></article>').format(
                         **{key:escape(v) for key,v in r.items() if isinstance(v,str)}))
        doc.append('')
        html.append('</section>')
    doc.extend(['## Контроль конфликтов','',
        'Сравнить пакеты до установки через `python tools/addons35.py --scan путь_к_пакету ...`. '
        'Поддерживаются ZIP и распакованные папки. В отчёт попадают замены скриптов, игровых конфигов, карт, файлов MT и совпадения между пакетами. '
        'Файлы из пакетов не запускаются. Скриптовые перехваты под другими именами и конфликты секций DLTX при этом могут остаться незамеченными.', '',
        'В «Персонаж → Дополнения» передать таймеры анимаций внешней сборке при проверке FDDA. '
        'В профиле «LZ Animations» оставить только один набор рук и один вариант каждого действия. '
        'После каждого слоя проверить отмену, расход одного заряда и повтор после загрузки. '
        'На полный прогон переходить после проверки базового профиля.', ''])
    html.append('''<p>Для FDDA откройте «Персонаж → Дополнения» и переключите анимации на внешнюю сборку.
Проверьте отмену действия, расход одной дозы и повтор после загрузки.</p></main>
<script>
const input=document.querySelector('input'),buttons=[...document.querySelectorAll('button')];
let mode='*';
function filter(){
 let n=0;
 for(const section of document.querySelectorAll('section')){
   let visible=0;
   for(const a of section.querySelectorAll('article')){
     a.hidden=!(mode==='*'||mode===section.dataset.phase)||!a.textContent.toLowerCase().includes(input.value.toLowerCase().trim());
     if(!a.hidden){visible++;n++}
   }
   section.hidden=!visible;
 }
 document.querySelector('#count').textContent='Показано пакетов и групп · '+n;
}
for(const btn of buttons)btn.onclick=()=>{mode=btn.dataset.mode;buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));filter()};
input.oninput=filter;filter();
</script></html>''')
    return '\n'.join(doc),''.join(html)


def names(root):
    if root.is_dir():
        prefix='gamedata/' if root.name.lower()=='gamedata' else ''
        for p in root.rglob('*'):
            if p.is_file():
                yield prefix+p.relative_to(root).as_posix()
    else:
        with ZipFile(root) as z:
            for i in z.infolist():
                if not i.is_dir():
                    yield i.filename


def scan(roots):
    project={p.relative_to(MOD).as_posix().lower() for p in files()}
    seen={}
    rows=[]
    for i,root in enumerate(roots,1):
        flagged=0
        for raw in names(root):
            p=PurePosixPath(raw.replace('\\','/').lower())
            key=p.as_posix()
            if 'gamedata' in p.parts:
                key='/'.join(p.parts[p.parts.index('gamedata'):])
            flags=[]
            if p.is_absolute() or '..' in p.parts or ':' in key:
                flags.append('Недопустимый путь')
            if 'bin' in p.parts or p.suffix in ('.exe','.dll','.bat','.cmd','.asi','.ps1'):
                flags.append('Бинарный файл или команда')
            if key in project:
                flags.append('Заменяет «Живую Зону»')
            if p.suffix=='.script' and p.stem in WATCH:
                flags.append(WATCH[p.stem][0])
            if p.name in ('axr_main.script','pda_dynamic_tabs.script','ui_main_menu.script','_g.script',
                          'system.ltx','game.graph','all.spawn','actor.ltx','trade_presets.ltx','items_weapons.ltx'):
                flags.append('Системный файл')
            if key in seen:
                flags.append('Совпадение со слоем '+str(seen[key]))
            if flags:
                flagged+=1
                rows.append([i,root.name,key,', '.join(flags)])
            seen[key]=i
        if not flagged:
            rows.append([i,root.name,'—','Явные замены не найдены'])
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--scan',type=Path,nargs='+')
    args=parser.parse_args()
    entries=load()
    doc,page=render(entries)
    OUT.mkdir(exist_ok=True,parents=True)
    if args.write:
        DOC.write_text(doc,'utf8')
    if DOC.read_text('utf8')!=doc:
        raise ValueError('Update docs/addons-35.md with --write')
    (OUT/'addons35.html').write_text(page,'utf8')
    if args.scan:
        write('conflicts35','Пересечения пакетов','Порядок соответствует аргументам команды.',
              ['Слой','Пакет','Путь','Проверка'],scan(args.scan),
              'Совпадения требуют проверки содержимого. Не каждое совпадение приводит к ошибке.')
    print('Add-on groups',len(entries))
