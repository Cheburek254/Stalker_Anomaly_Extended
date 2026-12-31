const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const page=fs.readFileSync(path.resolve(__dirname,'../build/people25.html'),'utf8')
const rows={}
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) rows[id]={value:'',innerHTML:'',textContent:''}
for(const [id,value] of Object.entries({side:'stalker',person:'0',mode:'normal',day:'42'})) rows[id].value=value
const context={document:{getElementById:id=>rows[id]}}
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+';this.env=data',context)
const {env}=context
assert.equal(Object.keys(env.sides).length,12)
let count=0
for(const side of Object.keys(env.sides)) {
  rows.side.value=side
  rows.side.onchange()
  assert.equal(rows.person.innerHTML.match(/<option/g).length,8)
  for(const mode of Object.keys(env.modes)) {
    rows.mode.value=mode
    rows.mode.onchange()
    for(let i=0;i<8;i++){
      rows.person.value=String(i)
      rows.person.onchange()
      const p=env.cases[mode][side][i]
      assert.equal(p.days.length,42)
      assert.equal(rows.role.textContent,env.labels[p.role])
      for(let d=0;d<42;d++){
        rows.day.value=String(d+1)
        rows.day.oninput()
        const [cash,earned,spent,paid,...rest]=p.days[d]
        assert.equal(cash,earned-spent-paid)
        assert.ok(rest.slice(0,4).every(n=>n>=0 && n<=100))
        assert.ok(!/undefined|NaN/.test(rows.plot.innerHTML+rows.job.textContent+rows.facts.innerHTML+rows.skills.innerHTML+rows.needs.innerHTML))
        count++
      }
    }
  }
}
assert.equal(count,12096)
console.log('NPC report OK: 12 factions, 3 routes, 8 profiles, 42 daily balances each')
