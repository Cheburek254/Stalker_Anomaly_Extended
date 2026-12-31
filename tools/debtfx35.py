"""Foreign contract values over 42 days, including rounding and change."""
import json
import math
import campaign
from scenarios import STARTS
from summary_report import write

vm = campaign.engine()
g = vm.globals()
vm.execute("""
    local t=lz_core.journal()
    for _,k in ipairs({"USD","EUR","UAH"})do t.lots[k]=50000 end
    function RegisterScriptCallback(name,cb) if name=="load_state" then cb({living_zone=t}) end end
    printf=function()end
    lz_core.on_game_start()
""")
rows = []
checks = 0
for entry in json.loads(STARTS.read_text('utf8')):
    face, code, _ = g.lz_debtor.profile(entry['id'])
    values = []
    for day in range(42):
        for amount in (1000,5000,10000,50000,face//6,face//2,face):
            if code=="RUB":
                continue
            q=g.lz_core.debt_quote(day,"bank",None,code,amount)
            assert math.floor(q.units*q.rate)==amount+q.change and 0<=q.change<q.rate
            checks += 1
            if amount==face//6:
                values.append(int(q.units)*(50 if code=='UAH' else 1))
    if not values:
        values = [face//6]
    rows.append([entry['name'],code,int(face),int(face//6),values[0],min(values),max(values)])
write('debtfx35','Расчёт в валюте кредитора',f'{checks} проверок списания и сдачи за 42 дня. Показаны суммы для первого взноса по исходной расписке.',
      ['Группировка','Валюта','Всего, RUB','Взнос, RUB','На старте','Минимум','Максимум'],rows,
      'Сравниваем один и тот же взнос по курсам разных дней. В последние три столбца входят целые купюры до сдачи. Гривны указаны в единицах, один лот равен 50 UAH. Во всех ветках можно платить рублями.')
