import campaign
from summary_report import write

vm = campaign.engine()
simulate = vm.eval("""
function(gear,hygiene,storm)
    local total,well,hours=0,0,0
    local counts={chill=0,dust=0,airways=0,enteric=0}
    local m,e=lz_health,lz_exposure
    for i=1,120 do
        local t=m.new(0,i*51437)
        local env={coat=gear,mask=gear}
        for day=0,41 do
            local base=day*1440
            m.advance(t,base)
            e.dirty(t)
            if hygiene then m.consume(t,"flask",0,.1) end
            m.consume(t,"bread",.1,0)
            env.wet=day%(storm and 2 or 5)==0
            env.dust=not env.wet and (storm or day%3==1)
            t.rest=storm and .25 or .7
            for dt=5,240,5 do
                m.advance(t,base+dt)
                e.sample(t,env,5)
            end
            if t.count>total then
                counts[t.ill.kind]=counts[t.ill.kind]+1
                total=t.count
            end
            m.advance(t,base+960)
            m.sleep(t,8,true)
        end
        if t.count==0 then well=well+1 end
        total=0
    end
    return counts.chill,counts.dust,counts.airways,counts.enteric,well
end
""")
rows = []
for storm in (False, True):
    for rating in (0, .5, 1):
        for clean in (False, True):
            *counts, well = simulate(rating, clean, storm)
            rows.append(['Часто' if storm else 'Обычно', f'{rating:.0%}', 'да' if clean else 'нет',
                         *counts, round(sum(counts)/120, 2), f'{well/120:.0%}'])
assert rows[5][-2] == rows[-1][-2] == 0
write('exposure29', 'Состояние персонажа за 42 дня',
      'В каждой строке 120 походов по 42 дня. Ежедневно одна разделка перед едой и четыре часа на маршруте. Обычный маршрут даёт дождь каждый пятый день и промышленную пыль примерно каждый третий. Тяжёлый чередует дождь и пыль при недосыпе.',
      ['Риски', 'Защита', 'Вода', 'Холод', 'Пыль', 'Дыхание', 'Кишечник', 'На поход', 'Без болезни'], rows,
      'Подсчитаны случаи по четырём новым причинам. Защита задаёт эффективность маски и верхней одежды вместе. Каждый вечер персонаж спит в убежище. Частота относится только к этому сценарию.')
