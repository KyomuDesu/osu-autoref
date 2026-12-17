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
 return {filter:$('main .matchRows')?.dataset.filter,view:data.view,page:data.step,sid:data.sid,pane,rect:pane?.getBoundingClientRect(),selected:$('main .rulesNav .selected')?.getBoundingClientRect(),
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
function slideRules(before){
 const incoming=$('main .rulePane'),outgoing=before.pane
 const dir=step>Number(before.page)?1:-1
 const rect=incoming.getBoundingClientRect(),duration=245
 const opts={duration,easing:'cubic-bezier(.24,.72,.25,1)'}
 document.querySelectorAll('.rulePaneLeaving').forEach(el=>el.remove())
 const layer=document.createElement('div')
 layer.className='rulePaneLeaving'
 layer.inert=true
 layer.setAttribute('aria-hidden','true')
 Object.assign(layer.style,{left:rect.left+'px',top:rect.top+'px',width:rect.width+'px',height:Math.max(0,innerHeight-rect.top)+'px'})
 outgoing.getAnimations().forEach(a=>a.cancel())
 outgoing.querySelectorAll('[id]').forEach(n=>n.removeAttribute('id'))
 layer.append(outgoing);document.body.append(layer)
 setTimeout(()=>layer.remove(),195)
 outgoing.animate([{transform:'translateX(0)',opacity:1},{transform:'translateX('+(-dir*44)+'px)',opacity:0}],{duration:155,easing:'ease-out',fill:'forwards'}).finished.then(()=>layer.remove(),()=>layer.remove())
 incoming.animate([{transform:'translateX('+(dir*44)+'px)',opacity:.2},{transform:'translateX(0)',opacity:1}],opts)
 const tab=$('main .rulesNav .selected')
 if(tab&&before.selected){
  const to=tab.getBoundingClientRect()
  const marker=document.createElement('i')
  marker.setAttribute('aria-hidden','true')
  marker.style.cssText='position:absolute;inset:0;background:white;box-shadow:0 1px 4px #1738301c;border-radius:7px;z-index:-1;pointer-events:none;transform-origin:left'
  tab.style.isolation='isolate';tab.style.background='transparent';tab.style.boxShadow='none'
  tab.append(marker)
  marker.animate([{transform:'translateX('+(before.selected.left-to.left)+'px) scaleX('+before.selected.width/to.width+')'},{transform:'none'}],opts)
 }
}
