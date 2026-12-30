"""Living Zone garment definitions. Reference only assets in the local game."""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse
import json
import csv
from economy import ROOT, parse, lookup

# section suffix, slot, name, price, mass, weight allowance, pocket, supply level
ITEMS=[
 ('wind','upper','Ветровка «Ветер»',1250,.38,.5,'1x1',1),
 ('field','upper','Полевая куртка «Егерь»',3450,1.15,2,'1x2',2),
 ('courier','upper','Куртка курьера «Маршрут»',6100,1.35,1,'2x2',3),
 ('load','upper','Куртка с плечевой системой «Тяга»',7350,1.6,3.5,'2x1',4),
 ('jeans','lower','Походные джинсы',970,.65,.5,'1x1',1),
 ('cargo','lower','Брюки карго «След»',2850,.95,1,'2x1',2),
 ('tech','lower','Брюки техника «Монтаж»',5100,1.2,1.5,'3x1',3),
 ('hike','lower','Брюки с поясом «Перевал»',4600,1,2.5,'1x1',3),
 ('shoes','feet','Лёгкие ботинки «Тропа»',1550,.65,1.5,'0x0',1),
 ('boots','feet','Трекинговые ботинки «Хребет»',5150,1.45,3.5,'0x0',3),
 ('cotton','hands','Хлопковые перчатки',480,.08,.25,'0x0',1),
 ('grip','hands','Рабочие перчатки «Хват»',1940,.24,1,'0x0',2)]
PARENTS={'upper':'underwear','lower':'underwear','feet':'boots','hands':'gloves'}
MERCHANTS={'stalker_sidorovich':2,'stalker_owl':4,'duty':4,'military':4,'mercenary':4,'freedom':4,'csky_spore':3}

SPECIAL={}
SOURCE={}
with (ROOT/'data/clothes.csv').open(encoding='utf-8-sig',newline='') as stream:
    for r in csv.DictReader(stream,delimiter=';'):
        key=r['key']
        SOURCE[key]=r['seller']
        SPECIAL.setdefault(r['shop'],[]).append((key,r['slot'],r['name'],int(r['price']),
            float(r['mass']),float(r['bonus']),r['pocket'],int(r['rank'])))
ALL=ITEMS+[r for rows in SPECIAL.values() for r in rows]
assert len({r[0] for r in ALL})==len(ALL)

def stock(shop,rank):
    return [f'lz_cloth_{key} = 1, 0.45' for key,*_,tier in SPECIAL.get(shop,[]) if rank==tier]+[
            f'lz_cloth_{key} = 1, '+('0.8' if tier==1 else '0.5' if tier<4 else '0.25')
            for key,_,_,_,_,_,_,tier in ITEMS if rank==tier and tier<=MERCHANTS.get(shop,0)]

def classify(k,source):
    if source in ('o_assault_vest','o_csky') or k in ('army_outfit','isg_camo_outfit','merc_wolven_outfit',
            'greh_armored_outfit','greh_armored_camo_outfit','greh_ps5_outfit'):
        return 'vest','0x0','0x0'
    if source in ('o_novice','o_trenchcoat'):
        return 'coat','2x1' if source=='o_novice' else '1x2','0x0'
    if source in ('o_seva','o_nbc','o_ssp_99'):
        return 'full','1x1','1x1'
    if source in ('o_exoskeleton','o_nosorog','o_proto_exo','o_exolight'):
        return 'full','2x2','2x1'
    if source=='o_explorer':
        return 'full','2x2','3x1'
    return 'full','1x2','2x1'

def generate(game):
    root=game/'configs/items'
    cfg={}
    for path in (root/'items').glob('*.ltx'):cfg.update(parse(path))
    for k in PARENTS.values():assert k in cfg,k
    out=['; Living Zone 0.19 / wearable clothing and integrated pockets.']
    text=ET.Element('string_table')
    def string(key,value):
        ET.SubElement(ET.SubElement(text,'string',id='st_'+key),'text').text=value
    for key,label in dict(wear='Одежда · H',whole='Цельный костюм',coat='Верх занят курткой или плащом',
            jacket='Верх',trousers='Брюки',shoes='Ноги',gloves='Руки',
            locked_suit='Цельный костюм занимает все места одежды.',worn='Надето',off='Снято',
            remove='Сначала снимите одежду клавишей H.',gear_full='Вещи не помещаются после смены одежды.',
            clothes_info='H — надеть или снять одежду. Все вещи останутся при вас.').items():
        string('lz_grid_'+key,label)
    slots={'upper':'Верх','lower':'Брюки','feet':'Обувь','hands':'Перчатки'}
    for key,slot,name,price,mass,carry,pocket,tier in ALL:
        sec='lz_cloth_'+key
        string(sec,name)
        extra='' if pocket=='0x0' else ' Дополнительный карман '+pocket.replace('x',' × ')+'.'
        if key in SOURCE:extra+=' Поставщик — '+SOURCE[key]+'.'
        string(sec+'_desc',slots[slot]+'. Лимит веса +'+str(carry).replace('.',',')+' кг.'+extra+
               ' Наведите курсор и нажмите H. Цельный костюм исключает отдельную одежду.')
        out+=['',f'[{sec}]:{PARENTS[slot]}',f'inv_name = st_{sec}',f'inv_name_short = st_{sec}',
            f'description = st_{sec}_desc',f'cost = {price}',f'inv_weight = {mass}',f'tier = {tier}',
            'dont_stack = true','repair_part_bonus = 0',f'lz_slot = {slot}',f'lz_bonus = {carry}',f'lz_pocket = {pocket}']
    sources={}
    for path in sorted((root/'outfits').glob('*.ltx')):
        items=parse(path)
        cfg.update(items)
        sources.update({k:path.stem for k in items})
    for k,src in sorted(sources.items()):
        if lookup(cfg,k,'class') not in ('EQU_STLK','E_STLK') or not lookup(cfg,k,'bones_koeff_protection'):continue
        mode,upper,lower=classify(k,src)
        out+=['',f'![{k}]',f'lz_layers = {mode}',f'lz_upper = {upper}',f'lz_lower = {lower}']
    ET.indent(text)
    return {'mod_system_lz_clothes.ltx':('\n'.join(out)+'\n').encode('ascii'),
            'text/rus/st_lz_clothes.xml':ET.tostring(text,encoding='windows-1251',xml_declaration=True)+b'\n'}

def wardrobe(game):
    import ballistics
    _,model=ballistics.protections(game)
    suits={}
    for block in generate(game)['mod_system_lz_clothes.ltx'].decode().split('\n\n')[1:]:
        if not block.startswith('!'):continue
        head,*rows=block.splitlines()
        key=head[2:-1]
        suits[key]=[model['suits'][key]['title']]+[r.split(' = ')[1] for r in rows]
    original=(ROOT/'docs/field-kit.html').read_text('utf8')
    top=original.split('<h2 id="ideas">')[0]
    js=original.split('<script>')[-1].split('</script>')[0]
    top=top.split('<header>')[0]+'''<header><small>ЖИВАЯ ЗОНА　 /　 0.19</small>
    <nav><a href="ballistics.html">Баллистика</a><a href="fittings.html">Оружейная</a></nav></header>
    <h1>Одежда и карманы</h1><p>Собери комплект и проверь, куда помещается добыча. Выбери «Зарю» или «СЕВУ», чтобы увидеть встроенные карманы. В макете персонаж уже носит броню.</p>
    '''+top[top.index('<!-- wardrobe -->'):]
    html,logic=Path(__file__).with_name('wardrobe_ui.html').read_text('utf8').split('<script>')
    html,pockets=html.split('<!-- pockets -->')
    top=top.replace('<!-- wardrobe -->',html).replace('<!-- pockets -->',pockets)
    top=top.replace('<option value="7,6">','<option value="6,6">6 × 6</option><option value="7,7">7 × 7</option><option value="7,6">')
    data=json.dumps(dict(items=ALL,suits=suits,source=SOURCE),ensure_ascii=False).replace('<',r'\u003c')
    return top+'<script>\n'+js+'\n'+logic.replace('/*DATA*/',data)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('game',type=Path)
    game=cli.parse_args().game
    for name,value in generate(game).items():
        (ROOT/'mod/gamedata/configs'/name).write_bytes(value)
        print(name,len(value))
    (ROOT/'build').mkdir(exist_ok=True)
    (ROOT/'build/wardrobe.html').write_text(wardrobe(game),'utf8')
