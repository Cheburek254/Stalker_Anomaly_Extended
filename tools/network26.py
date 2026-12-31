"""Sample every game hour without launching X-Ray."""
import csv
from html import escape
from pathlib import Path
import os
import re
import campaign as sim

def export():
    v=sim.engine()
    measure=v.execute("""
    return function(k,radio)
        local nw=lz_network
        local s=nw.new()
        local stats={bank=0,zone=0,external=0,both=0,worst=0}
        local gap=0
        for h=0,1007 do
            local x=nw.reach(s,k,h,{},false,radio)
            for _,name in ipairs({"bank","zone","external"}) do if x[name] then stats[name]=stats[name]+1 end end
            if x.bank and x.external then stats.both=stats.both+1 end
            gap=x.bank and 0 or gap+1
            stats.worst=math.max(gap,stats.worst)
        end
        return stats
    end
    """)
    names={}
    if os.getenv("LZ_GAME"):
        for path in (Path(os.environ["LZ_GAME"])/"configs/text/rus").glob("*.xml"):
            names.update(re.findall(r'<string\s+id="(\w+)"\s*>\s*<text>([^<>]+)</text>',path.read_text("cp1251",errors="ignore")))
    rows=[]
    for k in v.globals().lz_network.regions.values():
        u=sim.plain(measure(k,0))
        rows.append(dict(map=k,name=names.get(k,k),**u))
    sim.OUT.mkdir(exist_ok=True)
    with (sim.OUT/'network26.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],delimiter=';')
        out.writeheader()
        out.writerows(rows)
    html="""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Живая Зона · Покрытие</title><style>body{margin:auto;padding:4vw;max-width:980px;background:#111b1c;color:#e3e9de;font:17px/1.5 system-ui}h1,b,a{color:#efc586}table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{padding:9px;text-align:right;border-bottom:1px solid #3c504a}td:first-child,th:first-child{text-align:left}div{overflow:auto}td{background:linear-gradient(to right,#285349 var(--n),transparent var(--n));border-left:2px solid #111b1c}p{color:#b6c8bc}</style>
<b>ЖИВАЯ ЗОНА　 /　 0.26　 /　 СВЯЗЬ</b><h1>Где работает КПК</h1>
<p>За 42 дня проверены все 1 008 часов каждой наземной локации. Учитывается расписание питания узлов. Бои, выбросы и домашние ретрансляторы в этой таблице отключены.</p>
<div><table><thead><tr><th>Район</th><th>Местная сеть</th><th>Банк</th><th>Шлюз</th><th>Банк и шлюз</th><th>Без банка подряд</th></tr></thead><tbody>"""
    for r in rows:
        html+='<tr><th>'+escape(r['name'])+'</th>'
        for k in ('zone','bank','external','both'):
            rate=r[k]/10.08
            html+=f'<td style="--n:{rate:.1f}%">{rate:.1f}%</td>'
        html+='<th>'+str(r['worst'])+' ч</th></tr>'
    html+="""</tbody></table></div><h2>Если связи нет</h2>
<p>Карта и архив писем остаются доступны. На Кордоне, Болотах, в Баре, на Янове и Затоне кассиры могут принять взнос под квитанцию. Снятие и обмен требуют связи с банком. Для криптовалюты нужен также внешний шлюз.</p>
<p>КПК → Финансы → Связь. Отправь письмо семье, запрос курсов, сводку дождя или местный отчёт о дорогах. Письмо ждёт восстановления связи. Рядом с кассиром можно заказать доставку за 450 ₽.</p>
<p><a href="network26.csv">Точные значения по часам</a></p></html>"""
    (sim.OUT/'network26.html').write_text(html,'utf8')
    print(len(rows),'regions,',len(rows)*1008,'hourly checks, no bank:',[r['map'] for r in rows if not r['bank']])

if __name__=='__main__':
    export()
