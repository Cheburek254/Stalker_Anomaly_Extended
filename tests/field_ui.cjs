const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const source=file=>fs.readFileSync(path.resolve(__dirname,'../docs',file+'.html'),'utf8').split('<script>')[1].split('</script>')[0]
class Element{
 constructor(tag){this.tag=tag;this.children=[];this.dataset={};this.value=''}
 append(...children){this.children.push(...children)}
 add(option){if(!this.children.length)this.value=option.value;this.append(option)}
 get firstChild(){return this.children[0]}
 get lastChild(){return this.children.at(-1)}
 setAttribute(name,val){this[name]=val}
 scrollIntoView(){}
 querySelectorAll(list){return this.children.flatMap(e=>list.split(',').includes(e.tag)?[e]:e.querySelectorAll(list))}
}
function create(file,localStorage){
 const byId={}
 const document={createElement:tag=>new Element(tag),getElementById:id=>(byId[id]??=new Element(id))}
 const ctx={document,localStorage,Option:class extends Element{constructor(label,value){super('option');this.value=value}}}
 vm.runInNewContext(source(file),ctx)
 return [byId,ctx]
}
const [ui]=create('pda')
ui.net.onclick()
assert(ui.act.disabled)
ui.act.onclick()
ui.net.onclick()
assert.match(ui.view.innerHTML,/34 600/)
ui.act.onclick()
assert(ui.act.disabled)
assert.match(ui.view.innerHTML,/24 600/)
ui.arms.onclick()
assert(ui.act.disabled)
ui.place.onclick()
ui.act.onclick()
assert.match(ui.view.innerHTML,/Крепление свободно/)
ui.home.onclick()
ui.act.onclick()
assert.match(ui.view.innerHTML,/17 из 24/)
ui.net.onclick()
assert(ui.act.disabled)
const storage=new Map()
const store={setItem:(k,v)=>storage.set(k,v),getItem:k=>storage.get(k)}
const [form,ctx]=create('playtest',store)
form.more.onclick()
form.journal.lastChild.querySelectorAll('input')[0].value='Квитанция № 41'
form.journal.oninput()
assert(ctx.report().includes('Квитанция № 41'))
const [,again]=create('playtest',store)
assert.equal(again.report(),ctx.report())
const [noStore]=create('playtest')
noStore.journal.oninput()
assert.match(noStore.status.textContent,/отключено/)
console.log('Field UI OK: offline banking, bench, storage, multiple cards, persistence and export')
