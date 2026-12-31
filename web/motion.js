// Navigation stays outside the changing article. Motion describes a state change,
// never the location of a different tab, page, or match.
const reduceMotion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
const softOut='cubic-bezier(.22,.64,.32,1)'
function playMotion(el,frames,duration=300,delay=0){
 if(!el||reduceMotion()||!el.animate)return
 el.animate(frames,{duration:duration*1.15,delay,easing:softOut,fill:'backwards'})
}
function popIn(el){playMotion(el,[{opacity:.18},{opacity:1}],260)}
// Pair controls by meaning across synchronous redraws. Outgoing copies never
// own focus, handlers, IDs or layout, even when the user immediately clicks again.
// Exit copies live outside the original CSS hierarchy. Keep resolved geometry
// before the render detaches the source, including inherited grid tracks.
const exitNodes=':not(option,optgroup,.optionScroll,.optionScroll *)'
const exitProps=['display','gridTemplateColumns','gridTemplateRows','gap','alignItems','justifyItems','justifyContent','flexDirection','flexWrap','padding','fontSize','fontWeight','lineHeight','whiteSpace','boxSizing','width','height','minWidth','maxWidth','minHeight','maxHeight','borderWidth']
function exitLayout(el){
 if(!el.matches('.setting,.check,.orderGroup,.ruleBlock,.matchRow,.stage-tab,.qual-config,.reviewRow,.roomSample,footer,.qline,.qjobs'))return
 return [el,...el.querySelectorAll(exitNodes)].map(node=>{
  const css=getComputedStyle(node)
  return exitProps.map(key=>css[key])
 })
}
function captureParts(root,selector,key=el=>el.textContent.trim(),exiting=true){
 if(!root||reduceMotion())return null
 const items=new Map()
 for(const el of root.querySelectorAll(selector)){
  if(el.closest('[inert]'))continue
  const rect=el.getBoundingClientRect()
  if(!rect.width||!rect.height||rect.bottom<0||rect.top>innerHeight)continue
  const id=key(el)
  if(!items.has(id))items.set(id,[])
  items.get(id).push({el,rect,layout:exiting?exitLayout(el):null,signature:el.getAttribute("aria-label")||el.textContent})
 }
 return {root,selector,key,items}
}
// Fixed exit snapshots must not outlive their layout.
const exits=new Map()
function clearExits(root,selector){
 for(const [layer,source] of exits){
  if(root&&!(selector?source.root===root&&source.selector===selector:
      root.contains(source.root)||source.root.contains(root)))continue
  exits.delete(layer)
  layer.remove()
 }
}
window.addEventListener('resize',()=>clearExits())
document.addEventListener('scroll',e=>{
 if(e.target===document||e.target.matches?.('main,dialog,.reviewRows'))clearExits(e.target)
},true)
let exitStyles
function exitLayer(host,rect){
 if(!exitStyles){
  exitStyles=new CSSStyleSheet()
  const rules=Array.from(document.styleSheets[0].cssRules).filter(rule=>rule.type!==CSSRule.FONT_FACE_RULE)
  exitStyles.replaceSync(rules.map(rule=>rule.cssText).join('\n'))
 }
 const layer=document.createElement('div')
 layer.inert=true
 layer.setAttribute('aria-hidden','true')
 Object.assign(layer.style,{position:'fixed',pointerEvents:'none',margin:'0',left:rect.left+'px',top:rect.top+'px',width:rect.width+'px',height:rect.height+'px',overflow:'hidden',zIndex:5})
 const shadow=layer.attachShadow({mode:'closed'})
 shadow.adoptedStyleSheets=[exitStyles]
 const wrapper=document.createElement('div')
 wrapper.className='order-row'
 wrapper.style.display='contents'
 shadow.append(wrapper)
 host.append(layer)
 return {layer,wrapper}
}
function animateParts(previous){
 if(!previous||reduceMotion())return
 const {root,selector,key,items}=previous
 clearExits(root,selector)
 const current=captureParts(root,selector,key,false)
 if(!current)return
 for(const [id,entries] of current.items)for(const {el,rect} of entries){
  const from=items.get(id)?.shift()
  if(el.matches('.placed')||from?.noTranslate)continue
  if(!from){playMotion(el,[{opacity:0},{opacity:1}],185);continue}
  if(el.matches('.slot,.qline')&&from.signature!==(el.getAttribute("aria-label")||el.textContent))
   playMotion(el,[{opacity:.55},{opacity:1}],150)
  const dx=from.rect.left-rect.left,dy=from.rect.top-rect.top
  if((dx||dy)&&Math.abs(dy)<170&&Math.abs(dx)<400&&!el.matches('.reviewRow'))
   playMotion(el,[{translate:dx+'px '+dy+'px'},{translate:'0 0'}],185)
 }
 for(const entries of items.values())for(const {el,rect:r,layout} of entries){
  if(el.querySelector('input[type=password]')||!el.isConnected&&root.id==='stats'&&!root.childElementCount)continue
  const clip=root.matches('dialog')?root.querySelector('.reviewRows')?.getBoundingClientRect():null
  if(clip&&(r.top<clip.top||r.bottom>clip.bottom))continue
  const host=root.closest('dialog[open]')||document.body
  const ghost=el.cloneNode(true)
  if(layout)[ghost,...ghost.querySelectorAll(exitNodes)].forEach((node,i)=>{
   if(!layout[i])return
   exitProps.forEach((prop,k)=>{node.style[prop]=layout[i][k]})
   node.style.transition='none'
   node.style.animation='none'
  })
  ghost.hidden=false
  ghost.inert=true
  ghost.setAttribute('aria-hidden','true')
  for(const node of [ghost,...ghost.querySelectorAll('*')]){
   for(const name of node.getAttributeNames())if(name==='id'||name.startsWith('on')||name==='autofocus')node.removeAttribute(name)
  }
  ghost.querySelectorAll('select').forEach((field,i)=>field.selectedIndex=el.querySelectorAll('select')[i].selectedIndex)
  const {layer,wrapper}=exitLayer(host,r)
  if(!el.matches('.orderGroup'))wrapper.className=''
  Object.assign(ghost.style,{margin:'0',width:r.width+'px',height:r.height+'px'})
  wrapper.append(ghost)
  const anim=layer.animate([{opacity:.9},{opacity:0}],{duration:135,easing:'ease-out',fill:'forwards'})
  exits.set(layer,{root,selector})
  anim.onfinish=anim.oncancel=()=>{exits.delete(layer);layer.remove()}
 }
}
function knobPosition(el){
 const transform=getComputedStyle(el.firstElementChild).transform
 return transform==='none'?0:new DOMMatrixReadOnly(transform).m41
}
const toggleKey=el=>el.closest('.setting')?.querySelector('strong')?.textContent||el.getAttribute('aria-label')
const editorParts=()=>captureParts($('main'),'.placed,.orderGroup,article > footer,.setting,.ruleBlock:not(:has(.setting)),.matchRow,.stage-tab,.tournament,.qual-config,.roomSample',el=>el.className.split(' ')[0]+':'+(el.querySelector('strong,h3,h2,button')?.textContent||el.textContent))
function captureView(){
 let data=document.body.dataset
 const pane=$('main .rulePane')
 return {parts:screen==='edit'||screen==='home'||screen==='account'?editorParts():null,filter:$('main .matchRows')?.dataset.filter,view:data.view,page:data.step,sid:data.sid,pane,groups:[...document.querySelectorAll("article .segments")].map(group=>({key:group.textContent,rect:markerRect(group.querySelector('.picked'))})),selected:markerRect($('main .rulesNav .selected')),
  toggles:new Map([...document.querySelectorAll('article .toggle')].map(e=>[toggleKey(e),knobPosition(e)])),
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
 if(data.sid===before.sid)animateParts(before.parts)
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
 document.querySelectorAll('article .toggle').forEach(el=>{
  const from=before.toggles.get(toggleKey(el)),to=knobPosition(el)
  if(from!==undefined&&Math.abs(from-to)>.01)
   playMotion(el.firstElementChild,[{transform:'translateX('+from+'px)'},{transform:'translateX('+to+'px)'}],150)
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
 if(CSS.supports('selector(details::details-content)'))return
 if(e.target.tagName==='DETAILS'&&e.target.open)for(const el of [...e.target.children].slice(1))popIn(el)
},true)
function markerRect(tab){
 return (tab?.querySelector(':scope > i')||tab)?.getBoundingClientRect()
}
function slideMarker(tab,from){
 if(!tab||!from||reduceMotion())return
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
 if(!pane||reduceMotion())return
 pane.getAnimations().forEach(a=>a.cancel())
 const dx=step>Number(before.page)?10:-10
 pane.animate([{transform:'translateX('+dx+'px)'},{transform:'none'}],{duration:180,easing:softOut})
}
