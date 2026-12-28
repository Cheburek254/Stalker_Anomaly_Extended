from pathlib import Path
import argparse, csv, re, json, zipfile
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
    parser.add_argument('--package',action='store_true')
    arg=parser.parse_args()
    m=load()
    with (R/'data/traders.csv').open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f,delimiter=';'))
    if len(set(r['npc_id'] for r in rows))!=len(rows) or len(rows)!=66:raise ValueError('trader ids')
    if sum(bool(r['bank']) for r in rows)!=34 or sum(not (r['bank'] or r['crypto']) for r in rows)!=29:raise ValueError('policy mismatch')
    scripts=sorted((R/'mod/gamedata/scripts').glob('lz_*.script'))
    hooks=set()
    for p in scripts:
        code=p.read_bytes().decode('cp1251')
        hooks.update(re.findall(r'RegisterScriptCallback\("(\w+)"',code))
    if not scripts or not hooks:raise ValueError('scripts missing')
    print(len(m),'modules,',len(rows),'traders,',len(scripts),'scripts,',len(hooks),'event names')
    if arg.game:
        def read(k):return (arg.game/k).read_bytes().decode('cp1251',errors='replace')
        if 'Anomaly 1.5.3' not in read('configs/text/rus/_game_version.xml'):raise ValueError('expected 1.5.3')
        found=set(re.findall(r'^\s*(\w+)\s*=\s*\{',read('scripts/axr_main.script'),re.M))
        if hooks-found:raise ValueError(sorted(hooks-found))
        if 'SendScriptCallback("on_get_item_cost"' not in read('scripts/utils_item.script'):raise ValueError('price callback missing')
        print('Static check OK. No game launched.')
    target=R/'build';target.mkdir(exist_ok=True)
    (target/'modules.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
    if arg.package:
        with zipfile.ZipFile(target/'LivingZone-prototype-0.3-check.zip','w',zipfile.ZIP_DEFLATED)as z:
            for p in scripts:z.write(p,p.relative_to(R/'mod'))
if __name__=='__main__':main()
