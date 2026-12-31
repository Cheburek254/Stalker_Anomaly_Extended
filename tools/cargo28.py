"""Paired cargo economics with the production Lua transition functions."""
import csv
from pathlib import Path
import campaign

OUT = Path(__file__).resolve().parents[1] / "build"
OUT.mkdir(exist_ok=True)
vm = campaign.engine()
simulate = vm.eval("""
function(mode,insured,risk,guard)
    local m=lz_consign
    local net,success,loss=0,0,0
    local first
    for day=0,41 do
        local env={h=day*24,region="l01_escape",factor=1,demand=1+.07*math.sin(day*.61+9),
            risk=risk,guard=guard and 1 or nil,charm=0,logistics=0}
        local x={mode=mode,insured=insured,id=42,sec='af_medusa',cost=10000,condition=1}
        for roll=0,99 do
            local s=m.new()
            local q=m.preview(s,x,env)
            first=first or q
            local now,sale=m.start(s,q,10000,roll)
            if mode~="instant" then
                m.update(s,1,q.eta,false)
                m.update(s,1,q.eta+24,false)
                local d=s.contracts[1]
                if d then assert(m.pay(s,1,d.revision,q.eta+24,d.due)) end
            end
            assert(#s.log==1 and not next(s.contracts))
            local r=s.log[1]
            assert(r.net==(r.result=="sold" and q.net or q.now+q.cover))
            net=net+r.net
        end
    end
    return first.now,first.net,first.now+first.cover,first.risk,math.floor(net/4200+.5)
end
""")
rows = []
for title, risk, guard in [('Мирно', 0, False), ('Бой', 12, False), ('Бой со знакомым', 12, True), ('Пост занят', 30, False)]:
    for mode, name in [('instant', 'На месте'), ('advance', 'Аванс'), ('wait', 'Отсрочка')]:
        for insured in (False, True):
            if mode == 'instant' and insured:
                continue
            now, ok, lost, chance, average = simulate(mode, insured, risk, guard)
            rows.append([title, name, 'да' if insured else 'нет', now, ok, lost if chance else '—', chance, average])
head = ['При сдаче', 'Сделка', 'Полис', 'Сейчас', 'Успех', 'Потеря', 'Риск, %', 'В среднем']
with (OUT/'cargo28.csv').open('w', newline='', encoding='utf-8-sig') as f:
    csv.writer(f, delimiter=';').writerows([head, *rows])
content = """<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Караваны • Живая Зона</title><style>body{background:#161c20;color:#ebe8d8;font:17px/1.5 system-ui;max-width:980px;margin:4% auto;padding:1em}
a,h1,b{color:#ecc16d}div{overflow:auto}table{width:100%;border-collapse:collapse}td,th{padding:.5em;text-align:right}
td:first-child,td:nth-child(2){text-align:left}tr:nth-child(even){background:#222c31}tr:nth-child(5n+2){border-top:2px solid #87978b}
td:last-child{color:#93d0ae;font-weight:bold}</style><h1>Цена ожидания</h1>
<p>Пример с условным артефактом за 10 000 ₽. Выкуп на месте приносит 3 400 ₽. В остальных случаях груз идёт двое суток. При потере полис возвращает непокрытую авансом часть местной цены через сутки после срока доставки.</p>
<p>Суммы при успехе и потере уже включают аванс и взнос для первого дня. Последний столбец усредняет 42 дня и 100 вариантов исхода за день при свободной дороге к сроку доставки. Если блокада продержится ещё 48 часов, груз пропадёт независимо от броска.</p>
<div><table>"""
for i, row in enumerate([head, *rows]):
    tag = 'td' if i else 'th'
    content += '<tr>' + ''.join(f'<{tag}>{v}</{tag}>' for v in row) + '</tr>'
(OUT/'cargo28.html').write_text(content+'</table></div><p><a href="cargo28.csv">Скачать таблицу</a></p></html>', 'utf8')
print('Cargo', len(rows)*4200, 'outcomes', rows[3], rows[-2:])
