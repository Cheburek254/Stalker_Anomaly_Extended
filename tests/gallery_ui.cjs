const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const page=fs.readFileSync(path.resolve(__dirname,'../build/gallery35.html'),'utf8')
let triangles=0
const noop=()=>{},point=(x,y)=>assert(Number.isFinite(x)&&Number.isFinite(y))
const ctx={beginPath:noop,moveTo:point,lineTo:point,stroke:noop,closePath:noop,fill:()=>triangles++,clearRect:()=>triangles=0}
const elements={}
function node(){return {getContext:()=>ctx,setAttribute:noop,setPointerCapture:noop,children:[],append(a){this.children.push(a)}}}
const document={getElementById:id=>(elements[id]??=node()),createElement:node}
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],{document})
assert.equal(elements.nav.children.length,230)
elements.group.value="Патроны";elements.group.onchange()
assert.equal(elements.nav.children.filter(el=>!el.hidden).length,84)
for(const btn of elements.nav.children){
 btn.onclick()
 assert(triangles>10)
 elements.canvas.onpointerdown({clientX:1,clientY:2})
 elements.canvas.onpointermove({clientX:90,clientY:15})
 elements.canvas.onpointerup()
 assert(triangles>10)
 elements.wire.checked=true
 elements.wire.onchange()
 assert(elements.counts.textContent.includes('.ogf'))
}
console.log('Gallery OK: all 230 shipped meshes, finite projection and rotation')
