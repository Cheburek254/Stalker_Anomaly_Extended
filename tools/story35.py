"""Compile original campaign dialogue into a CP1251 table and a spoiler guide."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
acts=['Зарплата мёртвого','Четвёртый в списке','Письма под копирку','Нулевой пациент','Обратный адрес']

def build():
    rows=[]
    for i,line in enumerate((ROOT/'data/return_address.txt').read_text('utf8').splitlines(),1):
        m,title,voice,text,goal,rule,*extra=line.split('|')
        item=dict(minutes=int(m),title=title,voice=voice,text=text,goal=goal,rule=rule,act=acts[(i-1)//8])
        if extra and extra[0].startswith('~'):
            item.update(alt=extra[0][1:],other=extra[1])
        elif extra:
            a,b,u,v=extra
            item.update(a=a,b=b,u=u,v=v)
        rows.append(item)
    return rows

def compile_rows(rows):
    def lua(r):
        return '{'+','.join(k+'='+json.dumps(v,ensure_ascii=False) for k,v in r.items())+'}'
    return ('-- Generated from data/return_address.txt by tools/story35.py\nepisodes={\n'+
            ''.join('    '+lua(r)+',\n' for r in rows)+'}\n').encode('cp1251')

def guide(rows):
    lines=['# Обратный адрес · сценарий со спойлерами','',
           'Новая игра за одиночку в сюжетном режиме. В КПК открой «Финансы» и «Сюжет». После подтверждения глава попадает в архив. Выбор кредитной истории независим.','',
           'Время включает путь, сбор снаряжения и родные задания трёх сюжеток. Это авторская оценка для первого прохождения. В игре нет таймера ожидания глав.','']
    for i,r in enumerate(rows):
        if i%8==0:
            minutes=sum(x['minutes'] for x in rows[i:i+8])
            lines+=['## '+r['act']+' · '+str(minutes)+' мин','']
        lines+=[f"### {i+1}. {r['title']} · {r['minutes']} мин",'',r['voice'],'',r['text'],'',r['goal'],'']
        if 'a' in r:
            for a,b in [('a','u'),('b','v')]:lines+=['- **'+r[a]+'**. '+r[b]]
            lines+=['']
        if 'other' in r:lines+=['При втором решении предыдущей главы потребуется другой путь. '+r['other'],'']
    return '\n'.join(lines)
if __name__=='__main__':
    rows=build()
    assert len(rows)==40 and sum(r['minutes'] for r in rows)==3000
    (ROOT/'mod/gamedata/scripts/lz_episodes.script').write_bytes(compile_rows(rows))
    (ROOT/'docs/return-address.md').write_bytes(guide(rows).encode('utf8'))
