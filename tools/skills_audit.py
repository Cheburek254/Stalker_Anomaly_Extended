"""Price callbacks and 42-day comparisons from unpacked Anomaly, without a running game."""
import argparse
import json
import re
from pathlib import Path
from statistics import mean
import campaign as sim


def prices(vm,game,facts):
    stock=(game/'scripts/utils_item.script').read_text('cp1251')
    vm.execute(re.search(r'^function get_item_cost\(obj, profile\).*?^end\b',stock,re.M|re.S)[0])
    check=vm.execute("""
        local item,base,loc,eco,road,current
        local obj={section=function()return item end,cost=function()return base end,condition=function()return 1 end}
        -- economy.catalog already applied the item row and preset discount.
        trade_manager={get_trade_cfg=function()return nil end}
        function IsItem()return false end
        local hooks={}
        function RegisterScriptCallback(k,fn)hooks[k]=fn end
        function SendScriptCallback(k,...)hooks[k](...)end
        utils_item={get_item_cost=get_item_cost}
        function level.name()return loc end
        function lz_wallet.get_day()return current end
        lz_patrol={factor=function()return road end}
        game_difficulties={get_eco_factor=function(k)return k=="buy" and eco or 2-eco end}
        lz_market.on_game_start()
        return function(place,profile,key,cost,ask,bid)
            loc,item,base=place,key,cost
            local file=profile..".ltx"
            local sell={mode=1,cfg=file,cond_exponent=1}
            local buy={mode=2,cfg=file,cond_exponent=1,lz_bid=sell}
            local changed,inverted,n=0,0,0
            local example={}
            for _,b in ipairs({1,1.25,0.75}) do
                eco=b
                buy.discount,sell.discount=ask*(2-b),bid*b
                for _,d in ipairs({0,21,41}) do
                    current=d
                    for _,factor in ipairs({1,1.12,1.30}) do
                        road=factor
                        buy.lz_rank=0
                        local full=get_item_cost(obj,buy)
                        local back=get_item_cost(obj,sell)
                        buy.lz_rank=20
                        local low=get_item_cost(obj,buy)
                        assert(low<=full and low>=full*.95-.0001)
                        assert(get_item_cost(obj,sell)==back)
                        if low<full then
                            changed=changed+1
                            assert(low>=back+1-.0001 and low>=back*1.05-.0001)
                        end
                        if math.floor(back)>math.floor(full) then inverted=inverted+1 end
                        if math.floor(back)>math.floor(low) then assert(full==low) end
                        if b==1 and d==0 and factor==1 then
                            example.full,example.low,example.bid=math.floor(full),math.floor(low),math.floor(back)
                            example.values={}
                            for rank=0,20 do
                                buy.lz_rank=rank
                                table.insert(example.values,math.floor(get_item_cost(obj,buy)))
                            end
                        end
                        n=n+1
                    end
                end
            end
            return n,changed,inverted,example
        end
    """)
    totals=dict(tests=0,discounted=0,inverted=0,entries=0,traders=len(facts['traders']),
                profiles=len(facts['profiles']),missing=facts['missing'])
    rows=[]
    samples=[]
    for trader in facts['traders']:
        for k,r in facts['profiles'][trader['profile']].items():
            n,discounted,inverted,x=check(trader['area'],trader['profile'],k,r['base'],r['ask'],r['bid'])
            totals['tests']+=n
            totals['discounted']+=discounted
            totals['inverted']+=inverted
            totals['entries']+=1
            rows.append(dict(trader=trader['name'],npc=trader['id'],section=k,normal=x.full,
                             maximum=x.low,bid=x.bid,span=x.full-x.low,checks=n,inverted=inverted))
            if trader['id'] in ('esc_2_12_stalker_trader','bar_visitors_barman_stalker_trader',
                                'yan_stalker_sakharov','mar_base_owl_stalker_trader','mil_smart_terrain_7_10_freedom_trader') and k in ('bread','ammo_9x18_fmj','wpn_ak74','medkit','mineral_water'):
                samples.append(dict(name=trader['name'],item=k,costs=list(x['values'].values()),bid=x.bid))
    samples.sort(key=lambda t:(t['name']!='Сидорович',t['item']!='wpn_ak74',t['name'],t['item']))
    return totals,rows,samples


def export(game):
    data=sim.inputs(game)
    totals,rows,examples=prices(sim.engine(),game,data[0][0])
    print(totals,examples[0])
    sim.OUT.mkdir(exist_ok=True)
    sim.write_csv('charisma23.csv',rows)
    runs=[]
    for mode in ('instant','wait'):
        for seed in sim.SEEDS:
            for rank in (0,10,20):
                r,h=sim.run(data,origin='stalker',seed=seed,pace=3.5,front='raid',bypass=True,
                            gear=False,strategy='observe',charisma=rank,sale=mode,insure=mode=='wait')
                if rank==0:
                    base=r['funds']
                runs.append(dict(rank=rank,method=mode,extra=r['funds']-base,**r))
    sim.write_csv('charisma23_runs.csv',runs)
    summary=[dict(rank=rank,method=mode,extra=round(mean(r['extra'] for r in runs
             if r['rank']==rank and r['method']==mode))) for mode in ('instant','wait') for rank in (0,10,20)]
    print(summary)
    (sim.OUT/'charisma23.json').write_text(json.dumps(dict(samples=examples,summary=summary,**totals),
                                                    ensure_ascii=False),'utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    export(parser.parse_args().game)
