"""Generate the Russian field guide without internet, MO2 or game processes."""
import argparse
import csv
import json
from scenarios import engine, starts, populate, render_lua, SCRIPTS
from economy import ROOT, OUT, Path, catalog

PLACES = dict(l01_escape='Кордон',l02_garbage='Свалка',l03_agroprom='Агропром',
    l04_darkvalley='Тёмная долина',l05_bar='Росток',k01_darkscape='Тёмная лощина',
    k00_marsh='Болота',k02_trucks_cemetery='Кладбище техники',l09_deadcity='Мёртвый город',
    l08_yantar='Янтарь',l07_military='Армейские склады',l10_red_forest='Рыжий лес',
    jupiter='Юпитер',zaton='Затон',l11_pripyat='Припять',pripyat='Восточная Припять')

def example(vm,world):
    a=vm.globals().lz_supply
    dest,source='esc_2_12_stalker_trader','esc_main_base_trader_mlr'
    g=world.shops[dest].goods.bandage
    series=[]
    def snapshot(label):
        price=a.prices(world,dest,'bandage')[0] if g.stock else None
        series.append([world.hour,label,g.stock,g.incoming,price])
    snapshot('До вылазок')
    a.demand(world,dest,'bandage',1,10000)
    a.advance(world,6)
    snapshot('Купили один')
    a.advance(world,12)
    route=a.reserve(world,source,dest,'bandage',2,1600)
    assert a.route(world,route,'dispatch')
    snapshot('Лемур отправил два')
    a.advance(world,18)
    assert a.route(world,route,'delay')
    snapshot('Задержка в пути')
    a.advance(world,24)
    snapshot('Полка пуста')
    a.advance(world,30)
    snapshot('Спрос не покрыт')
    assert a.route(world,route,'arrive')
    snapshot('Пришли два')
    assert not a.route(world,route,'arrive')
    return series

def report(game):
    facts=catalog(game)
    vm=engine()
    rows=starts(vm,facts)
    assert (SCRIPTS/'lz_debtor.script').read_bytes().replace(b'\r\n',b'\n')==render_lua(rows)
    world=populate(vm,facts)
    a=vm.globals().lz_supply
    shops=[]
    OUT.mkdir(exist_ok=True)
    with (OUT/'prices153.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(['Район','Продавец','ID','Предмет','Цель','Продажа NPC','Скупка NPC','Последняя единица','Избыток 50%'])
        for t in facts['traders']:
            name=t['name']
            place=PLACES[t['area']]
            shop=dict(name=name,place=place,id=t['id'],goods=[])
            for k,p in sorted(facts['profiles'][t['profile']].items()):
                g=world.shops[t['id']].goods[k]
                ask,bid=a.prices(world,t['id'],k)
                g.stock=1
                last=a.prices(world,t['id'],k)[0]
                g.stock=(3*g.target+1)//2
                surplus=a.prices(world,t['id'],k)[0]
                g.stock=g.target
                vals=[k,p['target'],ask,bid,last,surplus]
                shop['goods'].append(vals)
                writer.writerow([place,name,t['id'],*vals])
            shops.append(shop)
    payload=dict(rows=rows,shops=shops,series=example(vm,world))
    page=(ROOT/'tools/fieldbook.html').read_text('utf8')
    data=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    (OUT/'economy.html').write_text(page.replace('/*MODEL*/',data),'utf8')
    print(payload['series'])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument('game',type=Path)
    report(p.parse_args().game)
