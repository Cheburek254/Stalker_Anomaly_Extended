from pathlib import Path
import argparse, csv, re, json, zipfile
from xml.etree import ElementTree
from payload import files as payload, MOD, content
import traders
R=Path(__file__).resolve().parents[1]
def load():
    modules=[]
    for line in (R/'docs/modules.txt').read_text('utf8').splitlines():
        stage,key,name,deps,file,fields,rules,test=line.split('|')
        parents=deps.split() if deps!='-' else []
        if key in [n['key'] for n in modules] or not all(any(n['key']==p and n['stage']<int(stage) for n in modules) for p in parents):
            raise ValueError('Dependency error: '+key)
        modules.append(dict(stage=int(stage),key=key,name=name,parents=parents,file=file,fields=fields,rules=rules,test=test))
    return modules
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--game',type=Path)
    parser.add_argument('--mt',type=Path,help='Unpacked Modded Exes overlay')
    parser.add_argument('--package',action='store_true')
    arg=parser.parse_args()
    if arg.mt and (not arg.game or not (arg.mt/'scripts/axr_main.script').is_file()):
        parser.error('--mt needs unpacked MT scripts and --game')
    m=load()
    with (R/'data/traders.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f,delimiter=';'))
    if len(set(r['npc_id'] for r in rows))!=len(rows) or len(rows)!=66:raise ValueError('trader ids')
    if sum(bool(r['bank']) for r in rows)!=34 or sum(not (r['bank'] or r['crypto']) for r in rows)!=29:raise ValueError('policy mismatch')
    files=payload()
    scripts=[p for p in files if p.suffix=='.script']
    if traders.OUT.read_bytes().replace(b'\r\n',b'\n')!=traders.generate():
        raise ValueError('Run tools/traders.py to update the trader list')
    labels=set()
    for p in files:
        if p.suffix=='.xml':
            for entry in ElementTree.parse(p).getroot().findall('string'):
                key=entry.get('id')
                if not key or key in labels or not entry.findtext('text'):
                    raise ValueError((p,key))
                labels.add(key)
    if not {'st_lz_finance','st_lz_ak_cover','st_lz_bench_base','st_lz_prot_body','st_lz_grid_pack',
            'st_lz_grid_wear','st_lz_cloth_cargo','st_lz_home_tab','st_lz_cloth_contract'} <= labels:
        raise ValueError('Missing labels')
    hooks=set()
    for p in scripts:
        code=p.read_bytes().decode('cp1251')
        hooks.update(re.findall(r'RegisterScriptCallback\("(\w+)"',code))
    if not scripts or not hooks:raise ValueError('scripts missing')
    print(len(m),'modules,',len(rows),'traders,',len(scripts),'scripts,',len(hooks),'event names')
    if arg.game:
        def read(k):
            root = arg.mt if arg.mt and (arg.mt/k).is_file() else arg.game
            return (root/k).read_bytes().decode('cp1251',errors='replace')
        if 'Anomaly 1.5.3' not in read('configs/text/rus/_game_version.xml'):raise ValueError('expected 1.5.3')
        found=set(re.findall(r'^\s*(\w+)\s*=\s*\{',read('scripts/axr_main.script'),re.M))
        if arg.mt:
            callbacks=read('scripts/callbacks_gameobject.script')
            found.update(re.findall(r'^\s*AddScriptCallback\("(\w+)"\)',callbacks,re.M))
        if hooks-found:raise ValueError(sorted(hooks-found))
        if 'SendScriptCallback("on_get_item_cost"' not in read('scripts/utils_item.script'):raise ValueError('price callback missing')
        inventory=read('scripts/ui_inventory.script')
        for method in ('TMode_Buy','TMode_Sell','UpdateCharacter','UpdateInventories','Reset','OnKeyboard',
                       'Update','Action_Move','Action_Move_All','LMode_TakeAll','ParseInventory','Picker_Toggle'):
            if 'function UIInventory:'+method+'(' not in inventory:raise ValueError(method)
        cells=read('scripts/utils_ui.script')
        for method in ('Reinit','FindFreeCell','FindSimilar','GetCell_ID','TakeRoom','Grow','Scroll_Reinit','Scroll_SetPos'):
            if 'function UICellContainer:'+method+'(' not in cells:raise ValueError(method)
        if arg.mt and 'function register(' not in read('scripts/pda_dynamic_tabs.script'):
            raise ValueError('Missing PDA tabs')
        print('Static check OK. No game launched.')
    target=R/'build';target.mkdir(exist_ok=True)
    (target/'modules.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
    if arg.package:
        version=json.loads((R/'data/dependencies.json').read_text('utf8'))['prototype']
        with zipfile.ZipFile(target/f'LivingZone-{version}-MO2.zip','w',zipfile.ZIP_DEFLATED)as z:
            for p in sorted(files):
                info=zipfile.ZipInfo(p.relative_to(MOD).as_posix(),(2026,1,1,0,0,0))
                info.create_system=3
                info.external_attr=0o100644 << 16
                z.writestr(info,content(p),compress_type=zipfile.ZIP_DEFLATED)
if __name__=='__main__':main()
