"""Living Zone 0.17. Emit DLTX data for MT's existing protection stages."""
import argparse
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
import ammo_lab
import build_ammo
from economy import ROOT, parse, lookup

CFG=ROOT/'mod/gamedata/configs'
# Game coefficients only. Skin, non-penetrating damage fraction, small variant delta.
HIDES={
 'rat':('Крыса',0,1,0),'tushkano':('Тушкан',.005,.94,0),
 'dog':('Слепой пёс',.01,.90,.002),'cat':('Кот',.009,.91,.002),
 'flesh':('Плоть',.027,.735,.003),'pseudodog':('Псевдособака',.017,.86,.002),
 'psy_dog':('Пси-собака',.017,.86,.002),'lurker':('Люркер',.025,.79,.002),
 'karlik':('Карлик',.011,.9,0),'poltergeist':('Полтергейст',.065,.6,0),
 'snork':('Снорк',.019,.855,.002),'controller':('Контролёр',.013,.88,0),
 'bloodsucker':('Кровосос',.015,.89,.002),'psysucker':('Пси-кровосос',.015,.89,.002),
 'burer':('Бюрер',.035,.695,.004),'boar':('Кабан',.077,.535,.009),
 'chimera':('Химера',.03,.735,.003),'giant':('Псевдогигант',.15,.38,.015),
 'gigant_jumper':('Прыгающий гигант',.13,.42,0),'borya':('Боря',.105,.45,0),
 'bibliotekar':('Библиотекарь',.14,.405,.01),
 # No protection section in vanilla. MT uses the 0/0.1 branch. Preserve
 # this because their fire_wound_immunity is already very high.
 'zombie':('Зомби',0,.1,0),'fracture':('Излом',0,.1,0)}
LEVELS=('Без класса','I','II','III','IV','V','VI')
ZONES={'chest':'bip01_spine2','head':'bip01_head','arm':'bip01_l_forearm',
       'leg':'bip01_l_calf','neck':'bip01_neck'}
# Preserve gaps instead of applying a uniform multiplier to the whole suit.
RESCALE={.075:.085,.1:.105,.125:.13,.15:.155,.2:.205,.25:.235,.3:.28,
         .35:.31,.4:.37,.43:.405,.45:.42,.47:.46,.5:.50}
WEAR=(.07,.045,.031,.023,.016,.011,.008)

def grade(value):
    return sum(value>=threshold for threshold in (.075,.15,.23,.31,.40,.46))

def number(value):
    return f'{value:.6f}'.rstrip('0').rstrip('.')

def protections(game):
    root=game/'configs'
    creatures=root/'creatures'
    parts={}
    out=['; Living Zone 0.17 / Anomaly 1.5.3 MT. Native damage stages only.']
    def write(sec,fields,parent=None):
        header=f'![{sec}]' if parent is None else f'[{sec}]'+(':'+parent if parent else '')
        if fields:out.extend(['',header]+[f'{k} = {v}' for k,v in fields.items()])
    def get(k,key):return lookup(parts,k,key) or ''
    def val(k,key,fallback=0):return float(get(k,key) or fallback)
    def bone(k,name):
        pair=get(k,name).split(',')
        return float(pair[1]) if len(pair)>1 else 0
    def zones(k):
        return {zone:RESCALE.get(bone(k,key),bone(k,key)) for zone,key in ZONES.items()}
    text=ET.Element('string_table')
    def string(key,value):
        ET.SubElement(ET.SubElement(text,'string',id='st_lz_prot_'+key),'text').text=value
    for k,s in [('body','Корпус'),('head','Голова'),('wear','Состояние'),
                ('unrated','Без класса'),('base','Базовая защита'),('condition','Защита с износом')]:
        string(k,s)
    dm=parse(creatures/'damages.ltx')
    parts.update(dm)
    _,model=ammo_lab.engine()
    classes=[list(model.classes[i].values()) for i in range(1,8)]
    def floor(raw,tier):
        if not tier:return raw
        return round(min(1,raw*.25+classes[tier][2]*.75),4)
    for k,r in dm.items():
        if not k.startswith(('body_damage_','head_damage_')) or 'test' in k:continue
        fields={}
        for name,value in r.items():
            if name=='_parents' or ',' not in value:continue
            columns=[v.strip() for v in value.split(',')]
            old=float(columns[1])
            if old in RESCALE:
                columns[1]=number(RESCALE[old])
                fields[name]=', '.join(columns)
        write(k,fields)
    npc={}
    for k in sorted(dm):
        if not k.startswith('stalker_'):continue
        z=zones(k)
        tier=grade(z['chest'])
        fraction=floor(val(k,'hit_fraction_npc',.1),tier)
        scale=val(k,'ap_scale',1)
        if tier:write(k,{'hit_fraction_npc':number(fraction)})
        npc[k]=dict(tier=tier,zones=z,scale=scale,floor=fraction)
    for path in sorted((root/'items/outfits').glob('*.ltx')):parts.update(parse(path))
    # A dedicated child keeps the six Nosorog sections separate from common exos.
    plate='lz_armor_nosorog'
    write(plate,{k:'1, 0.5' for k in ('bip01_pelvis','bip01_spine','bip01_spine1','bip01_spine2')},'actor_armor_class5')
    suits={}
    titles={}
    for path in (root/'text/rus').glob('st_items*.xml'):
        raw=path.read_text('cp1251',errors='replace')
        titles.update(re.findall(r'<string\s+id="([^"]+)">\s*<text>([^<]*)</text>',re.sub('<!--.*?-->','',raw,flags=re.S)))
    for k in sorted(parts):
        armor=get(k,'bones_koeff_protection')
        if not armor or k=='tch_helmet':continue
        assert armor in dm,k
        helmet=get(k,'class')=='E_HLMET'
        z=zones(armor)
        extra={}
        if 'nosorog' in k:
            assert armor=='actor_armor_class5'
            extra['bones_koeff_protection']=plate
            z['chest']=.50
        tier=grade(z['head' if helmet else 'chest'])
        old=val(k,'hit_fraction_actor')
        immune=get(k,'immunities_sect')
        wear=val(immune,'fire_wound_immunity')
        assert 0<old<=1 and 0<wear<1,(k,immune,old,wear)
        frac=floor(old,tier)
        newwear=round(.55*wear+.45*WEAR[tier],6) if tier else wear
        if newwear!=wear:
            child='lz_wear_'+k
            write(child,{'fire_wound_immunity':number(newwear)},immune)
            extra['immunities_sect']=child
        write(k,dict(**extra,hit_fraction_actor=number(frac),lz_protection_tier=tier,
                    lz_protection_body=number(z['chest']),lz_protection_head=number(z['head'])))
        suits[k]=dict(title=titles.get(get(k,'inv_name'),k),tier=tier,zones=z,helmet=helmet,
                      scale=val(armor,'ap_scale',1),floor=frac,wear=newwear,oldWear=wear)
    active=re.findall(r'^\s*#include\s+"(m_\w+\.ltx)"',(creatures/'monsters.ltx').read_text('cp1251',errors='replace'),re.M)
    files={}
    for name in active:
        data=parse(creatures/name)
        parts.update(data)
        files[name[2:-4]]=data
    monsters={}
    templates={}
    for family,data in files.items():
        if family not in HIDES:continue
        for k in sorted(data):
            if not get(k,'visual') or not get(k,'immunities_sect') or not get(k,'class').startswith('SM_'):continue
            if any(word in k for word in ('phantom','fake','ghost','arena')):
                # Keep any explicit stock protection even if a parent is patched.
                write(k,{f:get(k,f) for f in ('protections_sect','immunities_sect') if get(k,f)})
                continue
            group=family
            for other in ('karlik','psysucker','psy_dog'):
                if k.startswith(other):group=other
            name,skin,minimum,step=HIDES[group]
            rank=0
            if step:
                if 'weak' in k:rank=-1
                elif 'hard' in k or 'strong' in k:rank=1
            skin=round(skin+step*rank,4)
            minimum=round(max(.085,minimum-step*rank),4)
            protection=get(k,'protections_sect')
            oldskin=val(protection,'skin_armor')
            oldmin=val(protection,'hit_fraction_monster',.1)
            immune_sec=get(k,'immunities_sect')
            oldimmune=immune=val(immune_sec,'fire_wound_immunity')
            if (skin,minimum)!=(oldskin,oldmin):
                tag='lz_hide_'+group+('_weak' if rank<0 else '_strong' if rank else '')
                if tag not in templates:
                    write(tag,{'skin_armor':number(skin),'hit_fraction_monster':number(minimum)},'')
                    templates[tag]=(skin,minimum)
                assert templates[tag]==(skin,minimum)
                # Preserve each variant's original response to the reference PS.
                # Change the relative ammo curve without making a chimera fragile.
                immune=round(oldimmune*model.hide(.34,oldskin,oldmin)/model.hide(.34,skin,minimum),6)
                child='lz_tissue_'+k
                write(child,{'fire_wound_immunity':number(immune)},immune_sec)
                write(k,{'protections_sect':tag,'immunities_sect':child})
            monsters[k]=dict(title=name,group=group,rank=rank,skin=skin,floor=minimum,
                oldSkin=oldskin,oldFloor=oldmin,immunity=immune,oldImmunity=oldimmune,health=val(k,'health_hit_part',1))
    ET.indent(text)
    files={'mod_system_lz_protection.ltx':('\n'.join(out)+'\n').encode('ascii'),
           'text/rus/st_lz_protection.xml':ET.tostring(text,encoding='windows-1251',xml_declaration=True)+b'\n'}
    return files,dict(suits=suits,npc=npc,monsters=monsters,classes=classes,levels=LEVELS)

def ammo(game,report):
    matrix=ammo_lab.scan(game)
    configs={}
    for p in sorted((game/'configs/items/weapons').glob('*.ltx')):configs.update(parse(p))
    patch=build_ammo.generate(game)['mod_system_lz_arsenal.ltx'].decode('ascii')
    # Read the emitted attributes instead of estimating pellet or price scaling.
    for block in patch.split('\n\n'):
        head,*lines=block.splitlines()
        if not head.lstrip('!').startswith('[ammo_'):continue
        key=head.split('[')[1].split(']')[0]
        if key not in configs:configs[key]={'_parents':[head.split(':')[1]]}
        for line in lines:
            name,_,value=line.partition('=')
            configs[key][name.strip()]=value.strip()
    rounds={}
    for key,r in matrix['profiles'].items():
        if r['family']=='special':continue
        sec=build_ammo.section(key)
        def value(k):return float(lookup(configs,sec,k))
        pellets=int(value('buck_shot'))
        rounds[sec]=dict(name=r['name'],family=r['label'],tier=r['tier'],pellets=pellets,
            role=build_ammo.role(r),tracer=lookup(configs,sec,'tracer')=='on',
            power=round(50*value('k_hit')*pellets,3),ap=value('k_ap'),price=value('cost')/value('box_size'))
    report['rounds']=rounds
    report['guns']={k:[build_ammo.section(x) for x in w['base']+w['extra'] if build_ammo.section(x) in rounds]
                    for k,w in matrix['guns'].items() if w['base'][0] in rounds}
    report['upgrades']={k:[build_ammo.section(x) for x in w['base']+w['extra']] for k,w in matrix['upgrades'].items()
                        if w['base'][0] in rounds}

def render(report):
    data=json.dumps(report,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    return Path(__file__).with_name('ballistics_template.html').read_text('utf8').replace('/*DATA*/',data)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('game',type=Path)
    game=cli.parse_args().game
    files,report=protections(game)
    ammo(game,report)
    for k,v in files.items():(CFG/k).write_bytes(v)
    print({k:len(v) for k,v in report.items()})
    dest=ROOT/'build'
    dest.mkdir(exist_ok=True)
    (dest/'ballistics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')
    (dest/'ballistics.html').write_text(render(report),'utf8')
