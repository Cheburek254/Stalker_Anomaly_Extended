const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const html=fs.readFileSync(path.resolve(__dirname,'../build/strategy22.html'),'utf8');
const nodes={pace:{value:'3.5'},seed:{value:'153'}};
const document={getElementById(id){
    assert(html.includes('id="'+id+'"'));
    return nodes[id]??={};
}};
const ctx=vm.createContext({document});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const data=vm.runInContext('data',ctx);
assert.equal(data.n,60);
assert.equal(data.summary.length,20);
assert.equal(data.days.length,2520);
for(const pace of [2,3,3.5,4,6]){
    nodes.pace.value=String(pace);
    nodes.pace.onchange();
    assert.equal(Boolean(nodes.control.textContent),pace===3.5);
    for(const seed of [153,2026,4060]){
        nodes.seed.value=String(seed);
        nodes.seed.onchange();
        for(const k of ['tracks','results','stats','control','result','detail']){
            assert(!/NaN|undefined|Infinity|@@/.test(nodes[k].innerHTML??nodes[k].textContent));
        }
        assert.equal(nodes.tracks.innerHTML.match(/<button/g).length,168);
        nodes.tracks.onclick({target:{dataset:{index:'167'}}});
        assert.match(nodes.detail.textContent,/Коридор · День 42/);
    }
}
console.log("Strategy UI OK: 5 paces, 3 seeds, 4 policies, 2520 days");
