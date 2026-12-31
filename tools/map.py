from check import R,load
import json,subprocess,argparse
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--audit',type=Path)
args=p.parse_args()
target=R/'build'
target.mkdir(exist_ok=True)
def read(s):return s.read_text('utf-8-sig')
def convert(name,src):
    f=target/(name+'.md')
    f.write_text(src,'utf8')
    subprocess.run(['pwsh','-NoProfile','-NonInteractive','-Command',f"(ConvertFrom-Markdown -Path '{name}.md').Html | Set-Content -Encoding utf8 -Path '{name}.html'"],cwd=target,check=True)
    s=read(target/(name+'.html'))
    return s.replace('<table>','<div class="scroll"><table>').replace('</table>','</table></div>').replace('<a href=', '<a target="_blank" rel="noopener" href=')
mods=load()
d=read(R/'docs/engine.md')
h=read(R/'tools/map.html')
plan=read(R/'docs/plan.md')
guide=read(R/'docs/homes-19.md').replace('../build/wardrobe.html','wardrobe.html').replace('](inventory-18.md)','](../docs/inventory-18.md)').replace('](plan.md)','](Living_Zone_0.6.html)')
header=h.split('<body>')[0].replace('Карта разработки','Убежища и личные склады')
body=convert('homes',guide)
(target/'homes.html').write_text(header+'<body><main>'+body+'</main></body></html>','utf8')
plan=plan.replace('](homes-19.md)','](homes.html)').replace('](campaign-20.md)','](campaign20.html)')
plan=plan.replace('](cargo-28.md)','](cargo28.html)')
plan=plan.replace('](exposure-29.md)','](exposure29.html)')
plan=plan.replace('](clinic-30.md)','](clinic30.html)')
plan=plan.replace('](special-27.md)','](special27.html)')
plan=plan.replace('](network-26.md)','](network26.html)')
plan=plan.replace('](people-25.md)','](people25.html)')
plan=plan.replace('](health-24.md)','](health24.html)')
plan=plan.replace('](orders-23.md)','](orders23.html)')
plan=plan.replace('](strategy-22.md)','](strategy22.html)')
plan=plan.replace('](front-21.md)','](front21.html)')
audit=read(args.audit) if args.audit else '## Локальная проверка\n\nВыполнить проверку установленной игры и вызвать tools/check.py с параметром --game. Локальные сведения о компьютере в общий репозиторий не входят.'
parts=dict(plan=plan,downloads=d.split('## Каталоги')[0],engine='## Каталоги'+d.split('## Каталоги')[1],audit=audit)
for k,s in parts.items():h=h.replace('@@'+k+'@@',convert(k,s))
h=h.replace('@@data@@',json.dumps(mods,ensure_ascii=False).replace('<','\\u003c'))
assert '@@' not in h
names={n['key']:n['name'] for n in mods}
chapter='\n\n## Карта зависимостей\n\n'+ '\n\n'.join('### '+str(i+1)+'. '+m['name']+'\n\nМодуль '+m['file']+'. Зависит от '+(', '.join(names[k] for k in m['parents']) or 'исходной игры')+'.\n\n'+m['rules']+'\n\nДанные — '+m['fields']+'.\n\nПроверка — '+m['test'] for i,m in enumerate(mods))
(target/'Living_Zone_0.6.html').write_text(h,'utf8')
(target/'Living_Zone_0.6.md').write_text(plan+chapter+'\n\n'+d+'\n\n'+audit,'utf8')
print('Map ready',len(mods))
