"""Reproducible 42-day comparisons of the shipped Lua health module."""
import csv
from html import escape
from statistics import mean
from xml.etree import ElementTree
import campaign as sim

N=128
POLICIES={'field':'Полевой запас','clinic':'Врач вечером','risk':'Недосып и риск'}
PACE={2:'2',3.5:'3–4',6:'6'}

def trials(n=N):
    vm=sim.engine()
    run=vm.execute((sim.TOOLS/'physiology.lua').read_bytes())
    for pace in PACE:
        for i in range(1,n+1):
            seed=(i*104729+153)*127%2147483647
            plan=sim.schedule([0],pace,seed)
            days=vm.table_from(plan,recursive=True)
            for mode in POLICIES:
                yield dict(pace=pace,seed=seed,mode=mode,jobs=sum(d['n'] for d in plan),
                           **sim.plain(run(days,seed,mode)))

def summary(rows):
    for pace in PACE:
        for mode in POLICIES:
            group=[r for r in rows if r['pace']==pace and r['mode']==mode]
            result={k:mean(r[k] for r in group) for k in group[0] if k not in ('seed','mode')}
            yield dict(result,mode=mode,none=mean(r['total']==0 for r in group)*100)

def guide():
    root=ElementTree.parse(sim.ROOT/'mod/gamedata/configs/text/rus/st_lz_home.xml')
    tr={s.attrib['id'][15:]:s.findtext('text') for s in root.getroot() if s.attrib['id'].startswith('st_lz_home_vit_')}
    sk=sim.engine().globals().lz_skills
    for i in range(1,17):
        key=sk.order[i]
        items=sk.effects(key,20)
        effects=' · '.join(escape(tr[items[j].key])+f' <b>{items[j].p:+g}%</b>' for j in range(1,len(items)+1))
        yield f'<article><h3>{i:02}　{tr[key]}</h3>{tr["how_"+key]}<p>{effects}</p></article>'

def export():
    rows=list(trials())
    sim.OUT.mkdir(exist_ok=True)
    with (sim.OUT/'health24.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],delimiter=';')
        out.writeheader()
        out.writerows(rows)
    lines=[]
    for r in summary(rows):
        v=[PACE[r['pace']],POLICIES[r['mode']],f"{r['total']:.2f}",f"{r['none']:.0f}%",f"{r['hours']:.1f}",f"{r['fee']:.0f} ₽",
           ' / '.join(str(round(r[k])) for k in ('endurance','metabolism','harvest'))]
        print(*v)
        lines.append('<tr>'+''.join('<td>'+x+'</td>' for x in v)+'</tr>')
    page="""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Живая Зона · Персонаж 0.24</title>
<style>
body{background:#121b1c;color:#e3e9de;font:17px/1.53 system-ui;margin:auto;max-width:1120px;padding:4vw}
h1{font-size:clamp(35px,5vw,63px);line-height:1.04;margin:.4em 0}h2{margin-top:2em}
header,b,h3,a{color:#efc586}p,small{color:#b6c8c0}header{letter-spacing:.13em}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr));gap:14px}
article{background:#1b292a;padding:20px;border-top:2px solid #536957}
article h3{margin-top:0}article p{margin-bottom:0}div{overflow:auto}td,th{padding:10px;text-align:right;border-bottom:1px solid #39504d;white-space:nowrap}td:nth-child(2){text-align:left}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}tr:nth-child(n+4):nth-child(-n+6){background:#243734}
</style><header>ЖИВАЯ ЗОНА　 /　 0.24　 /　 ANOMALY 1.5.3 MT</header>
<h1>Персонаж за 42 дня</h1>
<p>КПК → Убежища → Персонаж → Навыки. В первой вкладке показаны запасы сил, симптомы и доступное лечение. Вторая объясняет, за что растут 16 навыков.</p>
<h2>Сколько стоят болезни</h2>
<p>Средние за всю кампанию. Для каждой строки проверено 128 стартов LuaJIT. Выделен твой темп с 147 заказами, 168 тушами и 15 продаваемыми артефактами за шесть недель.</p>
<div><table><thead><tr><th>Заказов в день</th><th>Режим</th><th>Случаев</th><th>Без болезней</th><th>Часы симптомов</th><th>Лечение</th><th>Уровни¹</th></tr></thead><tbody>ROWS</tbody></table></div>
<p>¹ Выносливость / метаболизм / разделка к концу 42-го дня. Часы включают сон и восстановление, передвигаться можно. Расходы показывают цену помощи при заболевании. Провизия, перевязки и обычная медицина из бюджета 0.20 отдельно. Не прибавляй стоимость антирада второй раз, если он уже в запасах.</p>
<p><b>Полевой запас</b> расходуется при симптомах в часы бодрствования. В модели использованы цены медика Ростка из таблицы 1.5.3. <b>Врач вечером</b> доступен с 18 часов, действует скидка за харизму. Риски в этих двух вариантах совпадают до вмешательства. <b>Недосып и риск</b> означает сон по 4 часа, меньше воды, частое сырое мясо и запоздалые перевязки. Лекарства не покупаются. Это отдельный стиль игры.</p>
<p>Это сценарии кода. Частоту ранений и питание задаёт тест. Движок, реальные маршруты и наличие врача ещё предстоит проверить. <a href="health24.csv">Все 1152 прогона в CSV</a></p>
<h2>Питание в дороге</h2><p>Если в течение шести игровых часов съесть гарнир, белковую пищу и выпить воды или чая, расход сил снизится на 4%. Пример — хлеб, стейк и фляга. Сухпаёк заменяет оба блюда. Бонус закончится через шесть часов после самого раннего компонента. Однообразная еда по-прежнему утоляет голод.</p>
<h2>Если появились симптомы</h2>
<section><article><h3>Пищевое отравление</h3>Сырое мясо или старый хлеб. После появления симптомов противорвотное сокращает срок до 6 ч. Врач берёт до 1 250 ₽.</article>
<article><h3>Раневая инфекция</h3>Первые два часа — окно для перевязки. Игровая вакцина даёт сутки защиты. После появления симптомов игровой антибиотик сокращает срок до 10 ч. У врача до 2 800 ₽.</article>
<article><h3>Истощение</h3>Три часа недосыпа вместе с голодом или жаждой. Сон от 6 ч сокращает восстановление. У врача до 900 ₽.</article>
<article><h3>Лучевое недомогание</h3>Час при высокой радиации. Антирад или антидот сокращает срок до 6 ч. У врача до 2 200 ₽. Источник облучения нужно убрать отдельно.</article></section>
<p>После лечения у медика остаётся до часа восстановления. Внутри дома сон дополнительно помогает после начала лечения. После выздоровления новые болезни исключены на двое суток.</p>
<h2>Что даёт 20-й уровень</h2><p>Первый уровень за 11 XP, последний за 600. Суточный максимум каждого навыка равен 15 XP. На 10-м уровне действует половина указанных процентов.</p>
<section>GUIDE</section>
<p>Дальность броска расчётная. Подсказка детектора дополнительная. Тихий шаг меняет реакции Lua, общая слышимость ИИ сохраняется. Скорость применения и разделки зависит от штатной очереди эффектов. <a href="../docs/health-24.md">Технические ограничения и методика</a></p>
</html>"""
    (sim.OUT/'health24.html').write_text(page.replace('ROWS',''.join(lines)).replace('GUIDE',''.join(guide())),'utf8')

if __name__=='__main__':
    export()
