// Navigation stays outside the changing article. Motion describes a state change,
// never the location of a different tab, page, or match.
const reduceMotion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
const softOut='cubic-bezier(.22,.64,.32,1)'
function playMotion(el,frames,duration=300,delay=0){
 if(!el||reduceMotion()||!el.animate)return
 el.animate(frames,{duration:duration*1.15,delay,easing:softOut,fill:'backwards'})
}
function popIn(el){playMotion(el,[{opacity:.18},{opacity:1}],260)}
function captureView(){
 let data=document.body.dataset
 const pane=$('main .rulePane')
 return {filter:$('main .matchRows')?.dataset.filter,view:data.view,page:data.step,sid:data.sid,pane,groups:[...document.querySelectorAll("article .segments")].map(group=>({key:group.textContent,rect:markerRect(group.querySelector('.picked'))})),selected:markerRect($('main .rulesNav .selected')),
  toggles:[...document.querySelectorAll('article .toggle')].map(e=>e.classList.contains('on')),
  pieces:[...document.querySelectorAll('.tracklist .placed')].map(e=>({name:e.textContent,rect:e.getBoundingClientRect()})),
  bar:$('.bar div')?.getBoundingClientRect().width}
}
function animateView(before){
 const data=document.body.dataset
 data.sid=g?.sid||''
 if(reduceMotion())return
 const viewChanged=before.view!==screen,pageChanged=before.page!==data.step
 if(screen==='login'){
  if(viewChanged){
   playMotion($('.access .symbol'),[{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'none'}],520)
   $('.access form').classList.add('revealLogin')
   playMotion($('.access > .row'),[{opacity:0},{opacity:1}],360,180)
  }
  return
 }
 if(!viewChanged&&pageChanged&&before.pane&&$('main .rulePane')){
  slideRules(before)
  return
 }
 if(viewChanged||pageChanged){
  playMotion($('article'),[{opacity:.08},{opacity:1}],before.view==='login'?420:280)
  if(before.bar)playMotion($('.bar div'),[{width:before.bar+'px'},{width:$('.bar div')?.getBoundingClientRect().width+'px'}],320)
  return
 }
 if(data.sid===before.sid)document.querySelectorAll('article .segments').forEach((group,i)=>{
  if(before.groups[i]?.key===group.textContent)slideMarker(group.querySelector('.picked'),before.groups[i].rect)
 })
 const list=$('main .matchRows')
 if(list&&before.filter!==list.dataset.filter){
  playMotion(list,[{opacity:.08},{opacity:1}],280)
  return
 }
 if(data.sid!==before.sid){
  const anchor=step===2?$('main article > .line'):$('main article > .stageTabs')
  if(anchor){
   for(let el=anchor.nextElementSibling;el;el=el.nextElementSibling){
    if(!el.matches('footer,.partTools'))playMotion(el,[{opacity:.08},{opacity:1}],280)
   }
  }else for(const el of document.querySelectorAll('article > .card,article > .setting,.tracklist'))popIn(el)
  return
 }
 document.querySelectorAll('article .toggle').forEach((el,i)=>{
  const wasOn=before.toggles[i],on=el.classList.contains('on')
  if(wasOn!==undefined&&wasOn!==on)
   playMotion(el.firstElementChild,[{transform:'translateX('+(wasOn?20:0)+'px)'},{transform:'translateX('+(on?20:0)+'px)'}],150)
 })
 // Only draft pieces reflow. Identical actions are matched in occurrence order.
 const old=before.pieces
 document.querySelectorAll('.tracklist .placed').forEach(el=>{
  let i=old.findIndex(v=>v.name===el.textContent)
  if(i===-1){popIn(el);return}
  const a=old.splice(i,1)[0].rect,b=el.getBoundingClientRect()
  if(a.x!==b.x||a.y!==b.y)
   playMotion(el,[{transform:'translate('+(a.x-b.x)+'px,'+(a.y-b.y)+'px)'},{transform:'none'}],280)
 })
}
document.addEventListener('toggle',e=>{
 if(e.target.tagName==='DETAILS'&&e.target.open)for(const el of [...e.target.children].slice(1))popIn(el)
},true)
function markerRect(tab){
 return (tab?.querySelector(':scope > i')||tab)?.getBoundingClientRect()
}
function slideMarker(tab,from){
 if(!tab||!from)return
 tab.querySelector(':scope > i')?.remove()
 tab.classList.remove('sliding')
 const to=tab.getBoundingClientRect(),dx=from.left-to.left
 if(Math.abs(dx)<1||Math.abs(from.top-to.top)>4)return
 const marker=document.createElement('i')
 marker.className='selectionMarker'
 marker.setAttribute('aria-hidden','true')
 tab.classList.add('sliding')
 tab.append(marker)
 const anim=marker.animate([{transform:'translateX('+dx+'px)',width:from.width+'px'},{transform:'translateX(0)',width:marker.getBoundingClientRect().width+'px'}],{duration:200,easing:'cubic-bezier(.22,.64,.32,1)'})
 const cleanup=()=>{if(marker.parentNode===tab)tab.classList.remove('sliding')}
 anim.onfinish=cleanup
 anim.oncancel=cleanup
}
function slideRules(before){
 slideMarker($('main .rulesNav .selected'),before.selected)
 const pane=$('main .rulePane')
 pane.getAnimations().forEach(a=>a.cancel())
 const dx=step>Number(before.page)?10:-10
 pane.animate([{transform:'translateX('+dx+'px)'},{transform:'none'}],{duration:180,easing:softOut})
}
