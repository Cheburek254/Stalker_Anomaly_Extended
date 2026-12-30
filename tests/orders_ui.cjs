const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const html=fs.readFileSync(path.resolve(__dirname,'../build/orders23.html'),'utf8');
const nodes={};
const document={getElementById(id){
    assert(html.includes('id="'+id+'"'));
    return nodes[id]??={value:({level:'10',group:'Все',decision:'Взять',house:'0',pace:'3.5'})[id],
        setAttribute(k,v){this[k]=v}};
}};
const ctx=vm.createContext({document});
const run=s=>vm.runInContext(s,ctx);
run(html.split('<script>')[1].split('</script>')[0]);
assert.equal(nodes.count.textContent,'16 из 60');
assert.deepEqual(Array.from(run('calc(0)')),[30,50,15,18,12]);
assert.deepEqual(Array.from(run('calc(20)'),n=>Math.round(n*100)/100),[33,54,12.75,21.6,10.56]);
nodes.decision.value='Все';
for(const g of ['Все','Тело','Психика','Практика','Бой','BEAR','USEC','Зона','Архив']){
    nodes.group.value=g;
    nodes.group.onchange();
    assert(nodes.list.innerHTML.includes('<tr>'));
}
nodes.h.onclick();
assert(nodes.skills.hidden&&!nodes.houses.hidden);
for(let i=0;i<6;i++){
    nodes.house.value=String(i);
    nodes.house.onchange();
    assert.equal(nodes.rooms.innerHTML.match(/<tr>/g).length,[3,4,10,12,24,21][i]);
    assert(!/NaN|undefined|Infinity|@@/.test(nodes.rooms.innerHTML));
}
nodes.o.onclick();
for(const pace of ['2','3','3.5','4','6']){
    nodes.pace.value=pace;
    nodes.pace.onchange();
    assert.equal(nodes.runs.innerHTML.match(/<tr>/g).length,pace==='3.5'?16:4);
    assert(!/NaN|undefined|Infinity|@@/.test(nodes.runs.innerHTML));
}
console.log("Orders UI OK: 60 skills, 6 homes, 32 comparisons");
