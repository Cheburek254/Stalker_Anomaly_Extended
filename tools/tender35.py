"""Show accepted methods and every supported change in exchange rate."""
import campaign
from scenarios import SCRIPTS
from summary_report import write

vm = campaign.engine()
vm.execute('function load_api(k,src) local t=setmetatable({},{__index=_G});_G[k]=t;setfenv(assert(loadstring(src)),t)() end')
vm.globals().load_api('lz_payment',(SCRIPTS/'lz_payment.script').read_bytes())
g = vm.globals()
rows = []
total = 0
for i in range(1, g.lz_traders.count()+1):
    r = g.lz_traders.at(i)
    choices = g.lz_payment.list(r.id)
    assert choices
    for j in range(1, len(choices)+1):
        m = choices[j]
        assert g.lz_traders.accepts(r.id, m.method, m.code)
        for day in range(42):
            for rub in (1, 50, 100, 500, 2200, 10000, 250000):
                buy=g.lz_payment.units(m.code, day, rub, True)
                sell=g.lz_payment.units(m.code, day, rub, False)
                assert 0 <= sell <= buy and buy-sell <= 1
                total += 1
    fee=g.lz_cashier.rate(r.id)
    rows.append([r.name,r.location,r.cash,r.bank or '—',r.crypto or '—',r.desk or '—',str(fee)+'%' if fee else '—'])
write('tender35','Оплата у торговцев',f'{len(rows)} торговцев. Проверено {total:,} пар цен за 42 дня. Нажмите V в торговле для выбора доступного способа. Валютные сделки и переводы требуют повторного подтверждения.',
      ['Торговец','Карта','Наличные','Счёт','Крипта','Касса','Снятие'],rows,
      'Доступность перевода зависит от банка. Криптовалюта дополнительно требует внешнего шлюза. Комиссии снятия указаны до скидки. Сдача между валютами автоматически не пересчитывается.')
print('tender pairs',total,'channels',total//294)
