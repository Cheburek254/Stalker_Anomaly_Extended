"""Static Russian player notes, priced from Lua, plus the 42-day comparisons."""
from faction_report import table, num

def render(vm,rows,path):
    api=vm.globals()
    s=api.lz_factions.new(api.lz_supply.new(0))
    api.lz_factions.add_team(s,'csky','base',0)
    api.lz_industry.enable(s,40000,5000,90)
    api.lz_industry.plant(s,'csky',None)
    deals=[]
    for label,role,channel in [
            ('Штатная доставка','courier','official'),
            ('Курьер посредника','courier','shadow'),
            ('Собственные деньги','invest','shadow')]:
        q=api.lz_imports.quote(s,'csky',channel,role)
        deals.append((label,q.eta,q.stake,q.reward-q.stake,
            -q.stake if q.risk else 'Возврат',str(q.risk)+'%',
            q.reward*(100-q.risk)//100-q.stake))
    labels=['Старая модель 0.11','Только местное сырьё','Обычные поставки',
            'Только контрабанда','Оба канала','Богатый пост · оба канала',
            'Контрабанда · первая потеря']
    assert len(labels)==len(rows)
    summary=[(label,r['batches'],r['received'],r['lost'],r['spent'],r['empty'],r['guarded'],
              r['cash'],r['missed']) for label,r in zip(labels,rows)]
    local,legal,mixed=rows[1],rows[2],rows[4]
    path.write_text(f"""<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Живая Зона • Снабжение 0.12</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#111917;color:#dce7dc;font:17px/1.55 system-ui,sans-serif}}
main{{margin:auto;max-width:1180px;padding:4vw 4vw 6rem}}h1,h2{{line-height:1.12;letter-spacing:-.03em}}
h1{{font-size:clamp(34px,6vw,74px);margin:.35em 0}}h2{{margin:2em 0 .65em;font-size:30px}}
b,small,strong{{color:#f3c781}}small{{text-transform:uppercase;letter-spacing:.13em;font-weight:650}}
p{{max-width:82ch}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}}
article,.scroll{{border:1px solid #3b5046;background:#1a2622;border-radius:10px}}article{{padding:20px}}
strong{{display:block;font-size:30px}}.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse;font-size:15px;
font-variant-numeric:tabular-nums}}th,td{{text-align:right;padding:12px;border-bottom:1px solid #35443f}}
th{{color:#adcfbf}}td{{white-space:nowrap}}th:first-child,td:first-child{{text-align:left}}
tr:hover{{background:#293c33}}summary{{cursor:pointer;color:#b1d6c1}}details{{margin-top:24px}}
</style><main><small>Живая Зона　 /　 0.12　 /　 Модель без запуска игры</small>
<h1>Чем снабжать Болота</h1>
<p>«Чистое небо» удерживает пост и делит мастерскую с игроком. Одна партия на станке сегодня
может определить, выйдет ли отряд на дежурство завтра.</p>
<h2>Что делать с двумя единицами сырья</h2>
<section><article><small>Сдать сразу</small><strong>800 ₽</strong>Шесть часов на сбор. Если штабу нужны обе единицы, он заплатит по 400 ₽. Вложения не нужны.</article>
<article><small>Занять мастерскую</small><strong>1 500 ₽ чистыми</strong>Ещё 12 часов и 300 ₽ за работу. Два комплекта боеприпасов можно сдать по 900 ₽, пока есть спрос.</article>
<article><small>Если штаб передумал</small><strong>Цена торговца</strong>Штаб мог пополнить склад за время ожидания. Оставить товар себе или сдать связанному торговцу при дефиците по его текущей цене.</article></section>
<p>На одном посту игрок и охрана собирают из общего запаса. Если к возвращению путь перекрыт, сырьё остаётся на точке.
Две порции лекарственных растений дают один медицинский комплект за 12 часов. Две единицы обычного сырья дают также выбор приготовить два пайка за 6 часов.</p>
<h2>Рейс с Большой земли</h2>
{table(['Роль','Часы','Вложить, ₽','Прибыль, ₽','При срыве, ₽','Риск потери','В среднем, ₽'],deals)}
<p>Для обычного рейса нужны связь и разрешение. За шесть комплектов штаб отдаёт поставщику 2 520 ₽.
Если путь перекрыли, груз ждёт до суток и возвращается. Курьер получает деньги только по факту доставки.</p>
<p>Посредник привозит четыре комплекта за 3 000 ₽. Связь с Большой землёй ему не нужна. При вложении своих денег
игрок за успешный рейс получит 5 300 ₽ вместе с возвратом вложений. Средние значения учитывают полную потерю
груза, для штатной доставки предполагают открытый путь. Один комплект заменяет местное сырьё для целой партии штаба.</p>
<h2>42 дня на Болотах</h2>
<section><article><small>Местные ресурсы</small><strong>{num(local['empty'])} ч</strong>без боеприпасов у штаба</article>
<article><small>Обычный импорт</small><strong>{num(legal['empty'])} ч</strong>без боеприпасов у штаба</article>
<article><small>Два канала</small><strong>{num(mixed['empty'])} ч</strong>без боеприпасов у штаба</article></section>
<p>Чем меньше часов с пустым складом, тем чаще штаб может оплачивать выходы снаряжённых отрядов.
Продолжительность охраны зависит ещё и от денег, усталости, боёв и других поручений.</p>
{table(['Сценарий','Партий','Пришло','Потери','Импорт, ₽','Пусто, ч','Охрана, ч','Казна, ₽','Долги по зарплате'],summary)}
<details open><summary>Как читать результаты</summary>
<p>Первые пять строк начинаются с двух единиц сырья у штаба и двух на посту. В 0.12 ещё восемь можно добыть из залежи по одной в день.
В богатом варианте начальные остатки по 18 и залежь на 42. Последняя строка меняет только случайный исход рейсов относительно строки «Только контрабанда».</p>
<p>Приход и потери указаны в комплектах. «Пусто» и «Охрана» — число шестичасовых наблюдений с соответствующим состоянием, умноженное на шесть.
Казна и число невыплаченных дневных ставок указаны на конец срока. Стоимость импорта не включает работу мастерской.</p>
<p>12 группировок, 15 отрядов, один спорный пост. Новая линия работает у «Чистого неба».
С восьмого по двадцать первый день внешняя связь отключена. Территория, доступ и конфиги торговли взяты из локальной Anomaly 1.5.3.
Запасы, тарифы, рецепты и вероятности заданы для эксперимента. Это отдельные прогоны, по ним нельзя предсказать средний результат кампании.</p></details>
<h2>Кто с кем торгует</h2>
{table(['Доступ по умолчанию','Группировки'],[
('Официальный','Военные, учёные, «Долг»'),
('Оба канала','Одиночки, «Чистое небо», «Свобода»'),
('Через посредника','Бандиты, ренегаты, наёмники, ИИГ'),
('Местное снабжение','«Грех», «Монолит»')])}
<p>Всё выше работает в автономной модели. Рейсы пока проходят по таймеру. Игровые диалоги, настоящий инвентарь,
КПК и передвижение каравана на карте ещё предстоит подключить.</p></main></html>""",'utf8')
