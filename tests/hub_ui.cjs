const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const root=path.resolve(__dirname,'../build')
const page=fs.readFileSync(path.join(root,'index.html'),'utf8')
for (const [,file] of page.matchAll(/href="([^"]+)"/g)) {
  assert(/^[\w.-]+$/.test(file))
  assert(fs.statSync(path.join(root,file)).isFile(),file)
}
function setup(localStorage){
  const element=()=>({children:[],append(...list){this.children.push(...list)}})
  const rows={}
  for (const [,id] of page.matchAll(/ id="(\w+)"/g)) rows[id]=element()
  const ctx={document:{getElementById:id=>rows[id],createElement:element},localStorage}
  vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+';this.exportText=report',ctx)
  assert.equal(rows.list.children.length,15)
  return [rows,ctx]
}
const db=new Map()
const store={setItem:(k,v)=>db.set(k,v),getItem:k=>db.get(k)}
const [ui,ctx]=setup(store)
for(const row of ui.list.children){
  row.children[0].checked=true
  row.children[0].onchange()
}
assert.equal(ui.progress.value,15)
ui.notes.value='Проверка 21-го дня'
ui.notes.oninput()
assert(ctx.exportText().endsWith(ui.notes.value))
assert.equal(setup(store)[0].progress.value,15)
assert.equal(setup(store)[0].notes.value,ui.notes.value)
assert.equal(setup({})[0].progress.value,0)
console.log('Hub UI OK: local links, 15 test steps, export, storage and offline fallback')
