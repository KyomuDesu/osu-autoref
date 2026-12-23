// Navigation stays outside the changing article. Motion describes a state change,
// never the location of a different tab, page, or match.
const reduceMotion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
const softOut='cubic-bezier(.22,.64,.32,1)'
function playMotion(el,frames,duration=360,delay=0){
 if(!el||reduceMotion()||!el.animate)return
 el.animate(frames,{duration:duration*1.32,delay,easing:softOut,fill:'backwards'})
}
function popIn(el){playMotion(el,[{opacity:.14},{opacity:1}],330)}
function captureView(){
 let data=document.body.dataset
 const pane=$('main .rulePane')
 return {filter:$('main .matchRows')?.dataset.filter,view:data.view,page:data.step,sid:data.sid,pane,groups:[...document.querySelectorAll("article .segments")].map(group=>({key:group.textContent,rect:group.querySelector(".picked")?.getBoundingClientRect()})),selected:$('main .rulesNav .selected')?.getBoundingClientRect(),
  toggles:[...document.querySelectorAll('article .toggle')].map(e=>e.classList.contains('on')),
  pieces:[...document.querySelectorAll('.tracklist .placed')].map(e=>({name:e.textContent,rect:e.getBoundingClientRect()})),
  bar:$('.bar div')?.offsetWidth}
}
function animateView(before){
 const data=document.body.dataset
 data.sid=g?.sid||''
 if(reduceMotion())return
 const viewChanged=before.view!==screen,pageChanged=before.page!==data.step
 if(screen==='login'){
  if(viewChanged){
   playMotion($('.access .symbol'),[{opacity:0,transform:'translateY(10px)'},{opacity:1,transform:'none'}],700)
   playMotion($('.access h1'),[{opacity:0},{opacity:1}],620,75)
   playMotion($('.access form'),[{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'none'}],620,140)
   playMotion($('.access > .row'),[{opacity:0},{opacity:1}],460,255)
  }
  return
 }
 if(!viewChanged&&pageChanged&&before.pane&&$('main .rulePane')){
  slideRules(before)
  return
 }
 if(viewChanged||pageChanged){
  playMotion($('article'),[{opacity:.05},{opacity:1}],before.view==='login'?560:390)
  if(before.bar)playMotion($('.bar div'),[{width:before.bar+'px'},{width:$('.bar div')?.offsetWidth+'px'}],440)
  return
 }
 if(data.sid===before.sid)document.querySelectorAll('article .segments').forEach((group,i)=>{
  if(before.groups[i]?.key===group.textContent)slideMarker(group.querySelector('.picked'),before.groups[i].rect)
 })
 const list=$('main .matchRows')
 if(list&&before.filter!==list.dataset.filter){
  playMotion(list,[{opacity:.05},{opacity:1}],390)
  return
 }
 if(data.sid!==before.sid){
  const anchor=step===2?$('main article > .line'):$('main article > .stageTabs')
  if(anchor){
   for(let el=anchor.nextElementSibling;el;el=el.nextElementSibling){
    if(!el.matches('footer,.partTools'))playMotion(el,[{opacity:.05},{opacity:1}],390)
   }
  }else for(const el of document.querySelectorAll('article > .card,article > .setting,.tracklist'))popIn(el)
  return
 }
 document.querySelectorAll('article .toggle').forEach((el,i)=>{
  const wasOn=before.toggles[i],on=el.classList.contains('on')
  if(wasOn!==undefined&&wasOn!==on)
   playMotion(el.firstElementChild,[{transform:'translateX('+(wasOn?18:0)+'px)'},{transform:'translateX('+(on?18:0)+'px)'}],295)
 })
 // Only draft pieces reflow. Identical actions are matched in occurrence order.
 const old=before.pieces
 document.querySelectorAll('.tracklist .placed').forEach(el=>{
  let i=old.findIndex(v=>v.name===el.textContent)
  if(i===-1){popIn(el);return}
  const a=old.splice(i,1)[0].rect,b=el.getBoundingClientRect()
  if(a.x!==b.x||a.y!==b.y)
   playMotion(el,[{transform:'translate('+(a.x-b.x)+'px,'+(a.y-b.y)+'px)'},{transform:'none'}],355)
 })
}
document.addEventListener('toggle',e=>{
 if(e.target.tagName==='DETAILS'&&e.target.open)for(const el of [...e.target.children].slice(1))popIn(el)
},true)
function slideMarker(tab,from){
 if(!tab||!from)return
 const to=tab.getBoundingClientRect(),dx=from.left-to.left
 if(Math.abs(dx)<1||Math.abs(from.top-to.top)>4)return
 const marker=document.createElement('i')
 marker.setAttribute('aria-hidden','true')
 tab.classList.add('sliding')
 tab.append(marker)
 marker.animate([{transform:'translateX('+dx+'px)',width:from.width+'px'},{transform:'translateX(0)',width:to.width+'px'}],{duration:180,easing:'ease-out'})
}
function slideRules(before){
 slideMarker($('main .rulesNav .selected'),before.selected)
 const x=step>Number(before.page)?12:-12
 $('main .rulePane').animate([{transform:'translateX('+x+'px)'},{transform:'translateX(0)'}],{duration:170,easing:'ease-out'})
}
