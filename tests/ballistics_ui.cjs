// Execute just the local report logic without opening a browser or launching Anomaly.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const script=fs.readFileSync(__dirname+'/../build/ballistics.html','utf8').split('<script>')[1].split('</script>')[0]
class Element {
  constructor(){this.children=[];this.value='';this.style={}}
  add(option){if(!this.children.length)this.value=option.value;this.append(option)}
  append(item){this.children.push(item)}
  replaceChildren(){this.children=[]}
}
const controls={},document={getElementById(id){return controls[id]??=new Element()},createElement(){return new Element()}}
for(const [id,value] of Object.entries({mode:'monsters',speed:'100',cond:'100',fraction:'100',sort:'damage'}))document.getElementById(id).value=value
vm.runInNewContext(script,{document,Option:function(text,value){this.value=value}})
const c=controls
assert(c.lead.textContent.startsWith('HP'))
c.trace.checked=true;c.trace.onchange()
assert.deepEqual(c.rows.children.map(t=>t.children[0].textContent).sort(),['BT [Т]','T [Т]'])
c.gun.value='wpn_saiga12s';c.gun.onchange()
assert(!c.empty.hidden)
c.trace.checked=false;c.trace.onchange()
c.fraction.value=0;c.fraction.oninput()
assert(c.rows.children.some(t=>t.children[4].textContent==='0 / 8'&&t.children[2].textContent==='0'))
assert(!c.rows.children.some(t=>t.children[0].textContent.includes('Self')))
c.fraction.value=100
for(const button of c.guns.children)button.onclick()
for(const button of c.species.children)button.onclick()
for(const x of c.gun.children){
 c.gun.value=x.value;c.gun.onchange()
 assert(c.rows.children.length>0,x.value)
}
c.gun.value='wpn_ak74'
for(const mode of ['classes','suits','npc','monsters']){
 c.mode.value=mode;c.mode.onchange()
 for(const x of c.target.children){
  c.target.value=x.value;c.target.onchange()
  assert(!c.rows.children.some(r=>r.children.some(td=>/undefined|NaN|∞/.test(td.textContent))),x.value)
 }
}
c.mode.value='suits';c.mode.onchange()
c.target.value='helm_battle';c.target.onchange()
assert.equal(c.zone.value,'head')
c.cond.value=0;c.cond.oninput()
assert(c.lead.textContent.startsWith('HP'))
c.cond.value=100;c.cond.oninput()
assert(!c.lead.textContent.startsWith('HP'))
c.zone.value='chest';c.zone.onchange()
assert(c.lead.textContent.startsWith('HP'))
c.speed.value=50;c.speed.oninput()
assert(c.lead.textContent.endsWith('39'))
console.log('Report OK: all weapon lists, all target selectors, trace filter, wear, speed and pellets')
