const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const html=fs.readFileSync(__dirname+'/../build/wardrobe.html','utf8')
const script=html.split('<script>')[1].split('</script>')[0]
class Element{
 constructor(){this.style={};this.children=[];this.value='';this.classList={toggle(){},add(){},remove(){}}}
 add(opt){this.children.push(opt)}
 append(node){if(node.id)nodes[node.id]=node;this.children.push(node)}
 setAttribute(){}
}
const nodes={},document={getElementById(id){return nodes[id]??=new Element()},createElement(){return new Element()},
 querySelector(){return null},querySelectorAll(){return []},addEventListener(){}}
const context=vm.createContext({document,Option:function(t,v){this.value=v}})
vm.runInContext(script,context)
assert.equal(nodes.suit.children.length,161)
assert.equal(['jacket','trousers','feet','hands'].reduce((n,k)=>n+nodes[k].children.length-1,0),39)
nodes.jacket.value='contract';nodes.jacket.onchange()
assert(nodes.jacketDetail.textContent.includes('Душман'))
nodes.jacket.value='courier';nodes.jacket.onchange()
assert(nodes.cost.textContent.includes('11 яч.'))
function suit(v){nodes.suit.value=v;nodes.suit.onchange()}
vm.runInContext("selected=items.find(i=>i.icon==='pistol');rot=false;place({to:'upper',x:0,y:0})",context)
suit('scientific_outfit')
assert.equal(nodes.suit.value,'army_outfit')
context.reset()
suit('scientific_outfit')
assert(nodes.feet.disabled && nodes.trousers.disabled && nodes.cost.textContent.includes('6 яч.'))
suit('novice_outfit')
assert(nodes.jacket.disabled && !nodes.hands.disabled)
suit('army_outfit')
assert(!nodes.jacket.disabled)
for(const name of ['jacket','trousers','feet','hands']){
 for(const opt of nodes[name].children){
  nodes[name].value=opt.value;nodes[name].onchange()
  assert(!/undefined|NaN/.test(nodes.cost.textContent))
 }
}
for(const opt of nodes.suit.children){
 suit(opt.value)
 assert(!/undefined|NaN/.test(nodes.cost.textContent))
}
console.log('Wardrobe OK: 161 outfits, 39 garments, vendors, occupied pockets and swaps')
