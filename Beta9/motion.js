// Animation uses the previous rendered positions. No transition delays engine actions.
const reduceMotion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
const softOut='cubic-bezier(.2,.78,.2,1)'
function playMotion(el,frames,duration=185,easing=softOut){
 if(!el||reduceMotion()||!el.animate)return
 el.animate(frames,{duration,easing,fill:'none'})
}
function popIn(el){
 playMotion(el,[{opacity:0,transform:'translateY(5px)'},{opacity:1,transform:'none'}],165)
}
function visibleNodes(){
 let keys=new Map(),nodes=new Map()
 for(let el of document.querySelectorAll('article .setting,article .stage-tab,article .tracklist button,article .segments .picked,article .toggle,article .stageTabs button,article .time-line,article .tournament,article .subnav .here,article .bar div')){
  let k=el.classList.contains('picked')?'segment':el.classList.contains('toggle')?'toggle':el.classList.contains('here')?'current':el.closest('.bar')?'progress':el.classList.contains('setting')?'setting'+el.querySelector('strong').textContent:el.classList.contains('piece')?'action'+el.textContent:el.textContent
  let i=keys.get(k)||0
  keys.set(k,i+1)
  nodes.set(k+'#'+i,el)
 }
 return nodes
}
function captureView(){
 if(reduceMotion())return null
 let rects=new Map()
 visibleNodes().forEach((el,key)=>{
  const r=el.getBoundingClientRect()
  rects.set(key,{x:r.left,y:r.top,width:r.width,on:el.classList.contains('on')})
 })
 let data=document.body.dataset
 return {view:data.view,page:data.step,sid:data.sid,rects}
}
function animateView(before){
 let data=document.body.dataset
 data.sid=g?.sid||''
 if(!before||reduceMotion())return
 let moved=before.view!==screen||before.page!==data.step
 if(moved){
  let dir=before.view===screen&&Number(before.page)>step?-1:1
  playMotion($('article'),[{opacity:.3,transform:'translate('+dir*12+'px,5px)'},{opacity:1,transform:'none'}],205)
 }else if(before.sid!==data.sid){
  for(let el of document.querySelectorAll('article > .card,article > .pool-edit,.tracklist,article > .setting'))popIn(el)
 }
 let after=visibleNodes()
 after.forEach((el,key)=>{
  let old=before.rects.get(key)
  if(!old){if(!moved)popIn(el);return}
  let r=el.getBoundingClientRect()
  if(key.startsWith('progress')){
   playMotion(el,[{width:old.width+'px'},{width:r.width+'px'}],260)
   return
  }
  if(moved&&!key.startsWith('current'))return
  if(key.startsWith('toggle')&&old.on!==el.classList.contains('on')){
   playMotion(el.firstElementChild,[{transform:'translateX('+(old.on?18:0)+'px)'},{transform:'translateX('+(old.on?0:18)+'px)'}])
   return
  }
  let dx=old.x-r.left,dy=old.y-r.top
  if(Math.abs(dx)+Math.abs(dy)<1||Math.abs(dy)>260)return
  let chip=key.startsWith('action')
  playMotion(el,[{transform:'translate('+dx+'px,'+dy+'px) scale('+(chip?.94:1)+')'},{transform:'none'}],chip?265:180,chip?'cubic-bezier(.24,1.4,.35,1)':softOut)
 })
}
document.addEventListener('toggle',e=>{
 if(e.target.tagName=='DETAILS'&&e.target.open)for(let el of [...e.target.children].slice(1))popIn(el)
},true)
document.addEventListener('pointerdown',e=>{
 let b=e.target.closest('button:not(:disabled)')
 if(b&&!b.draggable)playMotion(b,[{scale:'1'},{scale:'.96'},{scale:'1'}],170)
})

