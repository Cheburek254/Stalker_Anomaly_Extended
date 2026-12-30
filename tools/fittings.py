"""Single source for fitting slots, ownership, shops, localization and Lua routing."""
from dataclasses import dataclass
from economy import ROOT, lookup

LUA=ROOT/'mod/gamedata/scripts/lz_fittings.script'
# Group by equipment, not calibre. Alternate optic sections stay in the same family.
FAMILIES={
 'ak':('АК','Крышка ствольной коробки','Приклад','Быстросъёмная рукоять',100,'duty military csky_spore'),
 'ar':('AR','Верхняя накладка','Приклад','Быстросъёмная рукоять',115,'freedom mercenary'),
 'bull':('Булл-пап','Верхний кожух','Затыльник','Накладка цевья',120,'freedom mercenary'),
 'rifle':('Винтовки','Верхняя накладка','Плечевой упор','Накладка рукояти',100,'military freedom duty'),
 'mg':('Пулемёты','Кожух','Плечевой упор','Накладка рукояти',140,'military duty mercenary'),
 'smg':('ПП','Верхняя накладка','Упор','Накладка рукояти',85,'csky_spore freedom mercenary'),
 'pistol':('Пистолеты','Прицельная вставка','Щёчки рукояти','Накладка хвата',55,'stalker_sidorovich csky_spore military mercenary'),
 'sniper':('Снайперские','Прицельная вставка','Щека приклада','Накладка цевья',145,'military mercenary freedom'),
 'shotgun':('Дробовики','Прицельная планка','Затыльник','Накладка хвата',80,'stalker_sidorovich csky_spore duty'),
 'short':('Обрезы','Мушка','Рукоять','Обмотка рукояти',55,'stalker_sidorovich csky_spore'),
 'gauss':('Гаусс','Верхний кожух','Плечевой упор','Накладка хвата',220,'military'),
 'launcher':('Гранатомёты','Прицельная рамка','Плечевой упор','Накладка хвата',155,'military duty'),
}
CARRY={
 'knife':('Ножи','Лёгкие ножны',430,'stalker_sidorovich csky_spore'),
 'axe':('Топоры','Лёгкий чехол',960,'csky_spore duty'),
 'throw':('Ручные гранаты','Лёгкий чехол',65,'military freedom'),
}
LABELS={k:v[0] for k,v in {**FAMILIES,**CARRY}.items()}
KEYS={'top':'Home','rear':'End','hold':'Insert','side':'PgDn','front':'[','device':']'}
MODULAR=set(FAMILIES)-{'short','launcher','gauss'}
EFFECTS={
 'ZoomCamDispersion':'отклонение камеры в прицеле',
 'CamDispersion':'отклонение камеры от бедра',
 'CamDispersionInc':'прирост отклонения камеры',
 'CamRelaxSpeed':'скорость возврата камеры',
 'CamMaxAngleVert':'предел вертикального отклонения',
 'CamMaxAngleHorz':'предел бокового отклонения',
 'CamStepAngleHorz':'боковое смещение камеры',
 'weight':'масса предмета в рюкзаке'
}
def family(sec,kind):
    if kind=='w_melee':return 'axe' if sec.startswith('wpn_axe') else 'knife'
    if kind=='w_explosive':return 'throw' if sec.startswith('grenade_') else 'launcher'
    if sec in ('wpn_gauss','pri_a17_gauss_rifle'):return 'gauss'
    if sec.startswith('wpn_toz34_obrez') or sec in ('wpn_bm16','wpn_bm16_alt'):return 'short'
    if kind=='w_rifle':
        base=sec.split('_')[1]
        if base in {'m249','m60','pkm','pkp','rpd','rpk','rpk74'} or sec.startswith('wpn_ak74_rpk'):return 'mg'
        if base.startswith('ak'):return 'ak'
        if base in {'hk416','hk417','m4','m4a1','m16','m16a2','lr300'}:return 'ar'
        if base in {'aug','fn2000','famas3','l85','l85a2','groza','ash12'}:return 'bull'
        if base=='ppsh41':return 'smg'
    return {'w_rifle':'rifle','w_pistol':'pistol','w_shotgun':'shotgun',
            'w_smg':'smg','w_sniper':'sniper'}[kind]

def roster(configs,guns):
    active=set(guns)-{'mounted_weapon','stationary_mgun'}
    for k in configs:
        kind=lookup(configs,k,'kind')
        if kind=='w_melee' or (kind=='w_explosive' and k.startswith('grenade_')):
            active.add(k)
    return {k:family(k,lookup(configs,k,'kind')) for k in sorted(active)}

@dataclass(frozen=True)
class Kit:
    group:str
    slot:str
    name:str
    cost:int
    stat:str
    factor:float
    rank:int
    shops:str
    requires:str=''
    @property
    def field(self):
        return self.slot in ('hold','side','device')
    @property
    def grams(self):
        if self.group in CARRY:return 20
        return {'top':160,'rear':240,'hold':90,'side':120,'front':190,
                'device':110 if self.stat=='lamp' else 70}[self.slot]
    @property
    def effect(self):
        if self.stat=='lamp':return 'белая подсветка перед игроком'
        if self.stat=='dot':return 'красная метка на поверхности в центре экрана'
        return f'{EFFECTS[self.stat]} {round(100*self.factor)-100:+d}%'
    @property
    def description(self):
        place='В поле и на базе' if self.field else 'Только на базе'
        note=' Требуется основание «Мост».' if self.requires else ''
        if self.slot=='device':note=' Требуется крепление «Контур». Фонарь и ЛЦУ занимают одно место.'
        if self.group=='throw':note+=' Чехол расходуется вместе с предметом.'
        return f'{place}. {KEYS[self.slot]} · {self.effect}.{note}'

def catalog():
    parts={}
    for group,(label,top,rear,hold,scale,shops) in FAMILIES.items():
        prefix='lz_ak_' if group=='ak' else 'lz_fit_'+group+'_'
        def add(suffix,slot,title,price,stat,factor,rank,requires=''):
            parts[prefix+suffix]=Kit(group,slot,title+' · '+label,round(price*scale/100),
                                     stat,factor,rank,shops,requires)
        extra=int(group in ('gauss','launcher','mg','sniper'))
        add('cover','top',top+' «Север»',2800,
            'CamMaxAngleHorz' if group=='launcher' else 'ZoomCamDispersion',0.93,2+extra)
        add('rail','top','Модульное основание «Мост»',3050,'CamMaxAngleVert',0.94,3+extra)
        add('stock','rear',rear+' «Марш»',3500,'CamDispersion',0.90,2+extra)
        if group=='ak':
            add('grip','hold',hold+' «Тропа»',1800,'CamDispersionInc',0.92,1)
        else:
            add('grip','hold',hold+' «Тропа»',1800,'CamRelaxSpeed',1.08,1+extra)
        add('balance','side','Съёмный балансир «Вектор»',2100,'CamStepAngleHorz',0.92,3+extra,prefix+'rail')
        if group in MODULAR:
            front='Планка' if group=='pistol' else 'Модульное цевьё'
            add('front','front',front+' «Контур»',2600,'CamMaxAngleHorz',0.95,2+extra)
            add('lamp','device','Фонарь «Луч»',1650,'lamp',1,2+extra,prefix+'front')
            add('dot','device','ЛЦУ «Искра»',2450,'dot',1,3+extra,prefix+'front')
    for group,(label,name,price,shops) in CARRY.items():
        parts['lz_fit_'+group+'_case']=Kit(group,'hold',name+' · '+label,price,'weight',0.88,1,shops)
    return parts

PARTS=catalog()
def generate(roster):
    rows=['-- Generated by tools/build_ammo.py. Exact sections only.','groups={']
    rows.extend(f'    ["{key}"]="{group}",' for key,group in roster.items())
    rows+=['}','parts={']
    for key,p in PARTS.items():
        req=f',requires="{p.requires}"' if p.requires else ''
        rows.append(f'    {key}={{group="{p.group}",slot="{p.slot}",stat="{p.stat}",'
                    f'factor={p.factor},field={str(p.field).lower()},cost={p.cost},grams={p.grams},rank={p.rank}{req}}},')
    rows+=['}','slots={']
    for group in LABELS:
        blocks=[]
        for slot in KEYS:
            keys=[f'"{k}"' for k,v in PARTS.items() if v.group==group and v.slot==slot]
            if keys:blocks.append(slot+'={'+','.join(keys)+'}')
        rows.append('    '+group+'={'+','.join(blocks)+'},')
    return ('\n'.join(rows+['}'])+'\n').encode('ascii')
