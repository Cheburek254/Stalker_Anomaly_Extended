import campaign
from summary_report import write

vm = campaign.engine()
case = vm.eval("""
function(k)
    local m=lz_health
    local t=m.new(0,153)
    assert(m.expose(t,k,1))
    local a=t.ill
    m.advance(t,a.onset)
    local prices={m.fee(t,0),m.fee(t,20)}
    local natural=(a.finish-t.now)/60
    local result={}
    for i=1,3 do
        local c=m.clone(t)
        assert(m.treat(c,i) and not m.treat(c,i))
        result[i]=(c.ill.finish-c.now)/60
        assert(result[i]<natural)
    end
    return natural,prices[1],prices[2],result[1],result[2],result[3]
end
""")
rows = []
for k, name in [('fracture', 'Перелом'), ('wound', 'Инфекция раны'), ('chill', 'Переохлаждение'),
                ('airways', 'Дыхание'), ('dust', 'Пыль'), ('enteric', 'Кишечная инфекция'),
                ('gut', 'Пищевое отравление'), ('fallout', 'Облучение'), ('fatigue', 'Истощение')]:
    rows.append([name, *case(k), 'Антирад' if k == 'fallout' else 'Медикаменты'])
write('clinic30', 'Медпункт или врач', 'Игровые часы после появления симптомов. Врач сокращает срок до часа. Цены показаны в рублях для начального и максимального уровня харизмы.',
      ['Состояние', 'Без помощи', 'Врач 0', 'Врач 20', 'База I', 'База II', 'База III', 'Расход'], rows,
      'На базе расходуется одна единица из местного запаса. Медпункт не увеличивает оставшийся срок при уже оказанной полевой помощи. Дополнительный отдых в убежище может ускорить восстановление.')
