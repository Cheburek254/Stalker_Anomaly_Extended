"""Verify every local contact against the merchant list without revealing endings."""
import campaign
from scenarios import SCRIPTS
from summary_report import write

vm=campaign.engine()
vm.execute('function load_api(k,src) local t=setmetatable({},{__index=_G});_G[k]=t;setfenv(assert(loadstring(src)),t)() end')
g=vm.globals()
g.load_api('lz_correspondence',(SCRIPTS/'lz_correspondence.script').read_bytes())
story=g.lz_correspondence
traders={g.lz_traders.at(i).id:g.lz_traders.at(i) for i in range(1,g.lz_traders.count()+1)}
seen=set()
rows=[]
for side,entry in campaign.ORIGINS.items():
    contact=story.agent(side)
    amount,code,area=g.lz_debtor.profile(side)
    assert story.accepts(side,code)
    if side!='renegade':
        trader=traders[contact]
        assert trader.location==area and trader.name.removeprefix('Профессор ')==entry['channel']
    else:
        assert contact=='lz_boathouse' and g.lz_lending.point(side)==('k00_marsh','mar_smart_terrain_3_3')
    s=g.lz_credit.new_for(side)
    s.origin=side
    for stage in range(1,4):
        if stage==2:
            s.family.paid=amount
        if stage==3:
            s.family.proof=True
        v=story.letter(s)
        assert v.stage==stage and v.text not in seen and len(v.text)<=66
        seen.add(v.text)
    rows.append([entry['name'],entry['title'],entry['channel'],area,'10 м' if side=='renegade' else '4 м',
        ', '.join(c for c in dict.fromkeys(('RUB',code)) if story.accepts(side,c)),
        'закрытая' if story.private(side) else 'внешняя'])
write('letters35','Связные группировок',f'{len(rows)} сюжетов, 11 посредников и тайник. Проверено {len(seen)} разных ответов. Развязки скрыты.',
      ['Группировка','История','Связной','Район','Радиус','Принимает','Почта'],rows,
      'Финансы → Долг → Платежи → Источник → Посредник. Нужны наличные. Этот способ доступен только для своей расписки. Ответ приходит через восемь игровых часов после отправки, если сеть доступна.')
