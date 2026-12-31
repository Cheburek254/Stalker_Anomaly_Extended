"""Check all 18 special orders using unpacked dimensions and the actual grid."""
import os
from pathlib import Path
import economy
import scenarios
import special27
from summary_report import write

game=Path(os.environ['LZ_GAME'])
vm=scenarios.engine('lz_grid','lz_ruck','lz_home','lz_orders')
test=vm.execute("""
    db={actor={iterate_ruck=function() end}}
    return function(sec,w,h,mass,pack,rig)
        function SYS_GetParam(_,_,key)
            return ({inv_grid_width=w,inv_grid_height=h,inv_weight=mass})[key]
        end
        lz_ruck.current=function()return lz_grid.build(lz_grid.shape(pack,rig),{})end
        lz_ruck.available=function()return mass-.01 end
        local ok,k=lz_ruck.accepts({sec})
        assert(not ok and k=="heavy")
        lz_ruck.available=function()return mass end
        return (lz_ruck.accepts({sec}))
    end
""")
defs={}
for folder in ('weapons','outfits'):
    for path in sorted((game/'configs/items'/folder).rglob('*.ltx')):
        for k,v in economy.parse(path).items():
            if k not in defs or 'cost' in v:
                defs[k]=v
rows=[]
for r in special27.source(game):
    sec=r['sec']
    w,h,mass=[float(economy.lookup(defs,sec,k)) for k in ('inv_grid_width','inv_grid_height','inv_weight')]
    fits=[test(sec,w,h,mass,p,rig) for p,rig in ((None,False),(None,True),('itm_backpack',False),('equ_tourist_pack',True))]
    assert fits[-1] and mass>0 and w>=1 and h>=1
    rows.append([sec,f'{int(w)} × {int(h)}',mass,*['да' if x else 'нет' for x in fits]])
orders=vm.globals().lz_orders
checks=0
for site in range(1,len(vm.globals().lz_home.sites)+1):
    for blocked in (True,False):
        a=vm.table_from(dict(status='ready',arrived=0,total=510,rev=1))
        assert orders.courier(a,site,11,0,blocked)
        assert not orders.courier(a,site,11,0,blocked)
        for t in range(145):
            for cut in (False,True):
                eta=48 if blocked else 24
                expect='moving' if t<eta else 'returned' if t>=eta+72 else 'blocked' if cut else 'home'
                assert orders.window(a,t,cut)==expect
                checks+=1
write('parcel35','Получение снаряжения',f'{len(rows)} спецзаказов. Проверены размер и предельная масса в четырёх вариантах экипировки. Для шести убежищ проверено {checks} состояний курьера.',
      ['Предмет','Ячейки','кг','Карманы','Разгрузка','Рюкзак 6 × 4','Туристический'],rows,
      'Показан пустой инвентарь при достаточном запасе массы. На практике проверяются свободные ячейки перед выдачей. Курьер доставляет заказ в привязанный ящик за 10% цены с округлением вверх. Доплата взимается при получении.')
