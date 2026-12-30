// Check the generated, self-contained reader with a minimal DOM.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const html=fs.readFileSync(path.resolve(__dirname,'../build/front21.html'),'utf8');
const nodes={pace:{value:'3.5'}};
const document={getElementById(id){
    assert(html.includes('id="'+id+'"'));
    return nodes[id]??={};
}};
const ctx=vm.createContext({document});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const info=vm.runInContext('data',ctx);
assert.equal(info.n,225);
assert.equal(info.origins.length,12);
assert.equal(info.summary.length,20);
for(const pace of [2,3,3.5,4,6]){
    nodes.pace.value=String(pace);
    nodes.pace.onchange();
    const rows=info.summary.filter(x=>x.pace===pace);
    assert.deepEqual(Array.from(rows,r=>r.variant),['patrol','attack','bypass','workshop']);
    for(const k of ['bars','effect','table','work','origins','runs']){
        assert(!/NaN|undefined|Infinity|@@/.test(nodes[k].innerHTML??nodes[k].textContent));
    }
    assert.equal(nodes.bars.innerHTML.match(/class="track"/g).length,4);
    assert(rows[1].blocked>=rows[0].blocked && rows[2].detours>0);
    assert(rows[3].hire>0 && rows[3].batches>0);
}
console.log("Roads UI OK: 5 paces, 4 strategies, 12 origins");
