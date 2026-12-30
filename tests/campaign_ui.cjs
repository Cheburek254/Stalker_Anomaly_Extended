// Exercise the offline report without opening a browser, Anomaly or MO2.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const html=fs.readFileSync(path.resolve(__dirname,'../build/campaign20.html'),'utf8');
const nodes={};
const doc={getElementById(id){
    assert(html.includes('id="'+id+'"'));
    return nodes[id]??={};
}};
const ctx=vm.createContext({document:doc});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const info=vm.runInContext('data',ctx);
assert.equal(info.rows.length,243);
assert.equal(Object.keys(info.origins).length,12);
assert(info.rows.every(r=>!r.short && r.paid+r.owed===r.total));
for(const origin of Object.keys(info.origins)){
    for(const pace of info.paces){
        nodes.origin.value=origin;
        nodes.pace.value=String(pace);
        nodes.pace.onchange();
        for(const k of ['cards','plot','compare','choices','note','factory','verdict']){
            assert(!/NaN|undefined|Infinity|@@/.test(nodes[k].innerHTML??nodes[k].textContent));
        }
        assert.equal(nodes.plot.innerHTML.match(/<polyline/g).length,2);
        assert(nodes.compare.innerHTML.includes('class="active"'));
        const rows=info.rows.filter(r=>r.case==='main' && r.origin===origin && r.pace===pace);
        assert.equal(rows.length,3);
        for(const r of rows){
            const a=info.chart[r.key];
            assert.equal(a.length,42);
            assert.equal(a[41][0],r.funds);
            assert.equal(a[41][1],r.owed);
        }
    }
}
console.log("Campaign UI OK: 60 combinations, 243 runs, 42-day charts");
