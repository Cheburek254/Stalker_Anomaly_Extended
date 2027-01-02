"""Read local X-Ray logs. No game, uploads, Lua or third party packages required."""
import argparse
from collections import Counter, deque
from datetime import datetime
import html
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = Path('C:/Games/LivingZone/Anomaly-MT/appdata/logs')
VERSION = '0.35.9'
BOOT = re.compile(r'\[Living Zone\]\s+([\d.]+)\s+core ready')
FATAL = re.compile(r'FATAL ERROR|unhandled exception|access violation|DXGI_ERROR_DEVICE_\w+|out of memory|stack overflow',re.I)
SCRIPT = re.compile(r'lua error|script (?:runtime )?error|stack traceback|attempt to (?:index|call|perform|compare)|bad argument #|assertion failed|cannot open script|cannot load.*\.script|(?:lz_\w+\.script:\d+).*(?:error|nil)|\[Living Zone\].*(?:error|failed|skipped|unavailable)',re.I)
MASK = re.compile(r'(?i)(?:[a-z]:[\\/]|/)(?:users|home)[\\/][^\\/\s]+|[\w.+-]+@[\w.-]+\.[\w.-]+|\b(?:\d{1,3}\.){3}\d{1,3}\b|(?:token|password|authorization)\s*[=:]\s*\S+')
def redact(s):
    return MASK.sub('[скрыто]',s.replace('\x00',''))[:360]

def decode(line):
    try:
        return line.decode('utf-8-sig')
    except UnicodeDecodeError:
        return line.decode('cp1251','replace')

def integer(row,key,default=-1):
    try:
        return int(row.get(key,''))
    except ValueError:
        return default

def analyze(path):
    history=deque(maxlen=10)
    calls={}
    denies=Counter()
    counts=Counter()
    types=Counter()
    findings=[]
    totals=Counter()
    versions=[]
    last_seq=epoch=receipt=chapter=None
    session=n=0
    close=False
    fatal=None
    marker=None
    def add(rank,title,detail='',hint=''):
        nonlocal fatal
        totals[rank]+=1
        types[title]+=1
        if types[title]>30 and rank!='Метка':
            return None
        row=dict(rank=rank,title=title,line=n,session=session,load=epoch if epoch is not None else '—',detail=detail,
                 hint=hint,context=list(history),trace=[])
        findings.append(row)
        return row

    def incomplete():
        for op,line in list(calls.values())[-8:]:
            add('P1','Нет результата операции',f'{op} · начало L{line}','Сверить со стеком и концом файла. Запись могла оборваться.')
        calls.clear()

    with path.open('rb') as stream:
        for n,b in enumerate(stream,1):
            line=decode(b).strip()
            if not line:
                continue
            if (m:=BOOT.search(line)):
                versions.append(m[1])
                history.append(f'L{n} core {m[1]}')
                if m[1]!=VERSION:
                    add('Версия','Другая сборка',m[1],'Проверить активный профиль и дату файла.')
            if '[xrLogger] InternalCloseLog' in line:
                close=True
            if '[LZTEST]' not in line:
                if FATAL.search(line):
                    fatal=add('P0','Сбой движка',redact(line),'Сохранить лог до перезапуска, отметить последнее сохранение и приложить стек.')
                elif fatal is not None and n-fatal['line']<=22:
                    fatal['trace'].append(redact(line))
                elif SCRIPT.search(line) or ('lz_' in line.lower() and re.search(r'cannot find|not found|failed to|missing texture',line,re.I)):
                    fatal=add('P1','Ошибка скрипта или ресурса',redact(line),'Сверить имя файла и номер строки с установленным пакетом.')
                continue
            fatal=None
            raw=line.split('[LZTEST]',1)[1].strip()
            d=dict(re.findall(r'\b(\w+)=([^\s]+)',raw))
            event=d.get('event','')
            seq=integer(d,'seq')
            turn=integer(d,'load')
            if not event or seq<1 or turn<0 or d.get('v')!='1':
                add('P2','Неполная строка диагностики',redact(raw))
                continue
            if event=='boot':
                incomplete()
                session+=1
                last_seq=epoch=None
                history.clear()
                close=False
                if d.get('build')!=VERSION:
                    add('Версия','Другая версия диагностики',redact(raw))
            if turn!=epoch or event in ('load','boot'):
                incomplete()
                denies.clear()
                receipt=chapter=None
                epoch=turn
                if event=='load':
                    history.clear()
                marker=None
            if last_seq is not None and seq!=last_seq+1:
                add('P2','Нарушена последовательность',f'{last_seq} → {seq}','Проверить пропуски в файле или повторную загрузку модуля.')
            last_seq=seq
            counts[event]+=1
            info=redact(raw)
            if marker is not None and event!='mark' and len(marker['trace'])<4:
                marker['trace'].append(f'L{n} '+info)
            if event=='mark':
                marker=add('Метка','F10 №'+d.get('id','?'),info,'Внести номер в карточку ошибки.')
            elif event=='begin':
                calls[d.get('call')]=(d.get('op','?'),n)
            elif event=='end':
                pair=calls.pop(d.get('call'),None)
                if pair is None or pair[0]!=d.get('op'):
                    add('P2','Результат без соответствующего начала',info)
                op=d.get('op')
                if d.get('result')=='deny':
                    key=(op,d.get('reason'))
                    denies[key]+=1
                    if denies[key]==3:
                        add('P2','Повторные отказы',info,'Проверить подсказку и условия. Отказ может быть штатным.')
                else:
                    for key in list(denies):
                        if key[0]==op:
                            denies.pop(key)
            elif event=='receipt':
                rid=integer(d,'id')
                if rid<1 or (receipt is not None and rid<=receipt):
                    add('P1','Повтор или откат квитанции',info,'Сверить остатки до и после операции в пределах одной загрузки.')
                elif receipt is not None and rid>receipt+1:
                    add('P2','Пропуск квитанций',info)
                receipt=rid
                if integer(d,'fee',0)<0:
                    add('P1','Отрицательная комиссия',info)
            elif event=='state':
                if 'chapter' in d:
                    step=integer(d,'chapter')
                    if not 1<=step<=41 or (chapter is not None and step<chapter):
                        add('P1','Откат или неверный номер главы',info,'Сравнить с архивом КПК в той же загрузке.')
                    if step==41 and integer(d,'ending',0) not in (1,2,3,4):
                        add('P1','Нет эпилога после финала',info)
                    chapter=step
                for key,value in d.items():
                    if key.startswith(('cash_','bank_')):
                        try:
                            number=float(value)
                        except ValueError:
                            number=math.nan
                        if number<0 or not math.isfinite(number):
                            add('P1','Некорректный остаток',key+'='+redact(value),'Сверить с КПК и инвентарём. Не суммировать разные валюты.')
            elif event=='counts':
                for key in set(d)-{'ms','v','map','seq','event','load'}:
                    counts['sum.'+key]+=integer(d,key,0)
            elif event=='delay':
                add('P2','Пауза между обновлениями',info,'Сверить с меню и PresentMon. Это интервал вызовов Lua, а не время кадра.')
            elif event in ('missing','rollback','observer_error','unavailable'):
                add('P1' if event in ('rollback','observer_error') else 'P2',
                    {'missing':'Журнал квитанций неполон','rollback':'Счётчик операций уменьшился',
                     'observer_error':'Ошибка диагностики','unavailable':'Перехват недоступен'}[event],info)
            history.append(f'L{n} '+info)
    incomplete()
    if not session:
        add('Версия','Нет старта диагностики','Проверить дату и наличие +Living Zone Diagnostics в профиле.')
    if not versions:
        add('Версия','Нет подтверждения версии ядра')
    if session and not counts['ready']:
        add('P2','Нет первого обновления персонажа','Мир мог ещё не загрузиться.')
    if session and not close:
        add('P2','Нет записи о закрытии журнала','Игра может быть ещё открыта. Это не доказательство вылета.')
    return dict(lines=n,versions=versions,sessions=session,closed=close,
                time=datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec='seconds'),
                counts=dict(counts),totals=dict(totals),types=dict(types),findings=findings)

def render(files,out):
    out.mkdir(parents=True,exist_ok=True)
    records=[analyze(file) for file in files]
    title='Living Zone · разбор X-Ray'
    body=['# '+title,'','По убыванию даты изменения. P0 — сбой, P1 — проверить в первую очередь, P2 — сигнал для ручной проверки. Первые 30 случаев каждого типа и все метки. Имена файлов заменены номерами. Перед передачей проверьте содержимое.','']
    if not records:
        body.append('Журналы xray*.log не найдены.')
    for i,r in enumerate(records,1):
        body.extend([f"## Журнал {i} · {r['time']} · {r['lines']} строк",
                     'Ядро '+(', '.join(r['versions']) or 'не определено')+f" · запусков диагностики {r['sessions']}",
                     'Сводка   '+'   '.join(f'{k} × {v}' for k,v in r['types'].items()),
                     'События   '+'   '.join(f'{k} × {v}' for k,v in r['counts'].items()),''])
        for a in sorted(r['findings'],key=lambda x:('P0','P1','Версия','Метка','P2').index(x['rank'])):
            body.extend([f"### {a['rank']} · {a['title']} · L{a['line']} · сеанс {a['session']} / загрузка {a['load']}",
                         a['hint'],'',*['    '+x for x in a['context']+['→ '+a['detail']]+a['trace']],''])
    md='\n'.join(body)
    markup=['<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+title+'</title><style>body{background:#151b1b;color:#d4dfd9;font:16px/1.6 system-ui;max-width:1100px;margin:4% auto;padding:16px;overflow-wrap:anywhere}h2,summary{color:#efb966}details{background:#233030;margin:10px 0;padding:12px}summary{cursor:pointer}code{display:block;color:#a8c1be;font:14px/1.6 monospace}b{color:#ff987e}</style>']
    opened=False
    for line in body:
        s=html.escape(line)
        if line.startswith('#'):
            if opened:
                markup.append('</details>')
            opened=line.startswith('### ')
            if opened:
                markup.append('<details'+(' open' if line.startswith(('### P0','### Версия')) else '')+'><summary>'+s[4:]+'</summary>')
            else:
                markup.append('<h2>'+s.lstrip('# ')+'</h2>')
        elif line.startswith('    '):
            tag='b' if line.startswith('    →') else 'code'
            markup.append(f'<{tag}>{s}</{tag}>')
        elif line:
            markup.append('<p>'+s+'</p>')
    markup.append(('</details>' if opened else '')+'</html>')
    for ext,content in [('json',json.dumps(records,ensure_ascii=False,indent=2)),('md',md),('html','\n'.join(markup))]:
        (out/('analysis35.'+ext)).write_text(content,'utf8')
    return records

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('paths',nargs='*',type=Path)
    parser.add_argument('--out',type=Path,default=ROOT/'build')
    args=parser.parse_args()
    files=set()
    for path in args.paths or [DEFAULT]:
        if path.is_file():
            files.add(path.resolve())
        elif path.is_dir():
            files.update(p.resolve() for p in path.glob('xray*.log*') if p.is_file() and not p.is_symlink())
        else:
            parser.error('Нет файла или папки логов')
    reports=render(sorted(files,key=lambda p:p.stat().st_mtime,reverse=True),args.out)
    for i,r in enumerate(reports,1):
        print(i,r['time'],r['lines'],r['versions'],r['totals'])
    print(args.out/'analysis35.html')

if __name__=='__main__':
    main()
