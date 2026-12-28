"""Static offline report built from the same Lua runs as the regression suite."""
from html import escape
import json
from economy import OUT,ROOT

ACTIONS=dict(idle='На базе',travel='В пути',guard='Охрана',occupy='Закрепление',
    work='Заказ',rest='Отдых',heal='Лечение',kitchen='За паёк',escort='Сопровождение',
    wait_convoy='Ждёт прохода',await_meds='Ждёт врача',online='В игре')
ACTIONS['return']='Отход'
MODES=dict(conflict='Конфликт',truce='Перемирие',corridor='Коридор',poor='Пустая казна')
NOTES={
    'stalker':'Сопровождение торговцев и короткие вылазки с небольшим резервом.',
    'dolg':'Приоритет удержания подходов к Ростоку и смены караулов.',
    'freedom':'Мобильные патрули и защита путей к Армейским складам.',
    'csky':'Полевые исследования и снабжение экспедиций на Болотах.',
    'renegade':'Дешёвые вылазки, мало лекарств. Ранения быстро сокращают число дозоров.',
    'army':'Большой начальный запас и высокий резерв на содержание гарнизонов.',
    'bandit':'Низкий порог для захвата поста. Нужен оборот на дорогах.',
    'killer':'Дорогие контракты и большое жалованье. Длительная блокада обходится дорого.',
    'ecolog':'Высокий порог для вылазок. Предпочтение лабораторным контрактам.',
    'monolith':'Низкие расходы на содержание и высокий приоритет охраны постов.',
    'greh':'Малая казна, упор на местное снабжение и возврат сырья.',
    'isg':'Высокие ставки за работу, дорогие отряды и крупный защищённый резерв.'}
def num(n):
    return f'{n:,}'.replace(',',' ') if isinstance(n,int) else escape(str(n))
def table(header,rows):
    return ('<div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(k)+'</th>' for k in header)
        +'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+num(x)+'</td>' for x in r)+'</tr>' for r in rows)
        +'</tbody></table></div>')
def render(vm,samples,stress):
    names={f['id']:f['name'] for f in json.loads((ROOT/'data/debtors.json').read_text('utf8'))}
    at18=[(MODES[k],names[r['owner']],r['cash'],r['stock'],r['delivered'],r['price']) for k,rows in samples.items() for r in [rows[3]]]
    cards=[]
    for mode,rows in samples.items():
        lines=[(r['hour'],names[r['owner']],'да' if r['opened'] else 'нет',
                ACTIONS[r['scout']],ACTIONS[r['escort']],ACTIONS[r['rival']],
                r['stock'],r['incoming'],r['price'] or '—',r['cash']) for r in rows]
        cards.append('<details><summary>'+MODES[mode]+' · ход событий за 72 часа</summary>'+
            table(['Час','Пост','Проход','Дозор ЧН','Второй отряд ЧН','Ренегаты','На полке','В пути','Цена, ₽','Казна ЧН, ₽'],lines)+'</details>')
    ledger=[]
    profiles=[]
    for key,name in names.items():
        f=vm.globals().lz_faction_profiles.get(key)
        ledger.append((name,f.cash,f.reserve,f.pay,f.job,f.sortie,f.food,f.ammo,f.meds,f.raw,f.threshold))
        profiles.append('<li><b>'+escape(name)+'</b> · '+escape(NOTES[key])+'</li>')
    crisis=[(title,x['fund'],*(d['hungry'] for d in x['days']),x['days'][-1]['missed'],x['days'][-1]['cash'])
        for title,x in zip(['Без тыла','Тыл · 80 тыс. на штаб','Тыл · 64 тыс. на отряд','Тыл · 80 тыс. на отряд'],stress)]
    page="""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Живая Зона · Бюджет и контроль дорог</title><style>
*{box-sizing:border-box}body{margin:0;background:#121918;color:#e3e8de;font:16px/1.55 "Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1180px;padding:32px;margin:auto}header{border-top:3px solid #deb06d;display:flex;justify-content:space-between;padding-top:16px;flex-wrap:wrap}
small,th,header{font:600 12px/1.5 Consolas,monospace;text-transform:uppercase;letter-spacing:1px;color:#b1c2b9}h1{font-size:clamp(34px,5vw,58px);letter-spacing:-1.6px;line-height:1.04;margin-bottom:16px}h2{font-size:25px;margin:0 0 12px}b,summary,header span{color:#ebc27f}
section{margin:22px 0;padding:24px;border:1px solid #394740;border-radius:8px;background:#1a2421}p{max-width:93ch;margin:12px 0}table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right;font-size:15px}th,td{padding:10px 9px;border-bottom:1px solid #36443f}td:first-child,th:first-child{text-align:left}th{font-size:11px;letter-spacing:.3px}td:last-child{color:#b3dfc5}.scroll{overflow:auto}summary{cursor:pointer;padding:9px 0}details{border-top:1px solid #435049}.notes{font-size:14px;color:#b9c9c1}
ul{padding:0;list-style:none}li{margin:9px 0;break-inside:avoid}aside{border-left:3px solid #deb06d;padding:5px 16px;margin:22px 0;background:#222d28}
@media(min-width:950px){ul{columns:2;column-gap:35px}}@media(max-width:700px){main{padding:15px}section{padding:14px}}
</style><main><header><span>Живая Зона　/　0.11</span> Anomaly 1.5.3　·　Тест логики Lua</header>
<h1>Кому достанется дорога</h1>
<p>Болота. Два отряда «Чистого неба» и дозор ренегатов. У Споры пять пачек 9×18, Сидорович может отправить ещё три. Сравниваем четыре решения штаба при одинаковом местном спросе.</p>
<section><small>01　/　Контрольная точка</small><h2>Положение через 18 игровых часов</h2>"""
    page+=table(['Сценарий','Владелец поста','Казна ЧН, ₽','На полке','Доставлено','Цена пачки, ₽'],at18)
    page+="""
<aside><p><b>Чтобы быстрее снабдить базу, выгоднее договориться.</b> Перемирие даёт те же две пачки к 18-му часу, что и коридор. При этом у штаба остаётся больше денег. При коридоре бой за пост продолжается.</p></aside>
<p>В трёх основных прогонах у «Чистого неба» в начале 64 000 ₽. В кризисном прогоне осталось 9 000 ₽ при защищённом резерве 16 000 ₽, фонд оплачиваемых поручений исчерпан. Договоры длятся 48 часов и заключены до первого решения штаба.</p>
<p class="notes">ЧН — «Чистое небо». Владелец и возможность прохода учитываются отдельно. Цена указана за полную пачку в модели. Задания, сила отрядов, дорога и торговый спрос заданы для опыта. Это не запись игрового прохождения.</p>"""+''.join(cards)
    page+="""
</section><section><small>02　/　Решения A-Life</small><h2>Что делает отряд, когда кончаются деньги</h2>
<ul><li><b>Без снабжения</b> раненые возвращаются за лекарствами. Голодный отряд может получить до двух пайков за смену на кухне. В тот же ход зарабатывать или воевать он не может.</li>
<li><b>Задержка жалованья</b> снимает отряд с поста и блокирует новые вылазки. Долг выплачивается целиком вместе с очередным жалованьем.</li>
<li><b>Сопровождение</b> требует свободного отряда. При блокаде груз ждёт, через сутки после отправки возвращается поставщику. Пока груз в пути, его нет на полке.</li>
<li><b>Захват</b> требует двух последовательных проверок присутствия. Основные базы, убежища и сюжетные точки исключены. Повторный захват заблокирован на сутки.</li>
<li><b>Охрана</b> привозит сырьё только при возвращении. При доставке через свой охраняемый пост штаб получает 10% оптового счёта из выручки поставщика. Покупатель повторно не платит.</li>
<li><b>Если нет смены</b>, через 18 часов после последнего подтверждения охраны пост перестаёт перекрывать дорогу. Другой стороне он автоматически не передаётся.</li>
<li><b>Вмешательство игрока</b> позволяет открыть отдельную дорогу, договориться о перемирии до 72 часов или передать необходимые запасы за деньги штаба.</li>
<li><b>Онлайн и офлайн</b> используют один идентификатор отряда. Пока он в зоне активной симуляции, расчёт на расстоянии не ведёт за него второй бой.</li></ul></section>
<section><small>03　/　Стресс-тест</small><h2>42 дня, 12 штабов, 15 отрядов</h2>"""
    page+=table(['Условия','Фонд работ, ₽','Без еды · д. 7','д. 21','д. 42','Невыплат · д. 42','Казна ЧН, ₽'],crisis)
    page+="""
<p>Невыплата — одни просроченные сутки жалованья одного отряда. Фонд работ принадлежит заказчикам, отряды должны заработать эти деньги. При одинаковом общем фонде переход от 80 тысяч на штаб к 64 тысячам на стартовый отряд сократил невыплаты с 74 до 4. В последнем прогоне общий фонд увеличен на 240 000 ₽.</p>
<p>При подключении тыла на штаб выделено 300 пайков по 450 ₽. Пайки можно купить или отработать. К концу всех прогонов с тылом у «Чистого неба» закончились боеприпасы. Одних денег для удержания дороги не хватает.</p>
<p class="notes">На Болотах действуют три отряда ЧН и два отряда ренегатов. У остальных по одному. Оспариваемый пост один. Это проверка длительного учёта запасов и денег, а не баланс войны на всей карте.</p></section>
<section><small>04　/　Предлагаемый баланс</small><h2>С чем начинают группировки</h2>"""
    page+=table(['Группировка','Казна','Резерв','В сутки','Заказ','Выход','Еда','БК','Мед.','Сырьё','Порог'],ledger)
    page+="""
<p class="notes">Первые пять денежных показателей — в рублях. Жалованье указано за сутки на один отряд, заказ — за смену. Еда, боекомплект, лекарства и сырьё измеряются в условных единицах. Чем выше порог, тем важнее должен быть пост, чтобы штаб отправил отряд. Эти значения предложены для тестов.</p>
<h2>Роли группировок по замыслу</h2><ul>"""+''.join(profiles)+"""</ul></section>
<p class="notes">Модель 0.11 использует локальные конфиги отношений, разрешённые группировки на mar_smart_terrain_8_8 и торговые таблицы 1.5.3. Полевой бой сведён к сравнению силы, усталости, ранений и защищённости позиции. Синхронизация с игровым A-Life, выдача квестов и диалоги ещё не подключены.</p></main></html>"""
    (OUT/'factions.html').write_text(page,'utf8')
