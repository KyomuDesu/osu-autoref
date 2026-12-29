window.auditDone=false
window.auditCount=0
window.frameCount=0
window.buttonChecks=0
window.auditJumps=[]
;(async()=>{
 const original=api
 const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))
 api=async(op,data)=>{
  if(['review_preview','release_notes'].includes(op))await wait(490)
  return original(op,data)
 }
 const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))
 const targets='dialog[open],dialog[open] :is(h2,footer,button,select,input,.reviewRow b),.arPicker:popover-open,.arPicker:popover-open *,button,input,select,textarea,.bar div,.toggle span,.placed,.qhead,.matchTime,.scoreCenter,.slot,article > h1,.access form,.access .check,.matchRows,.rulePane,.orderGroup'
 const box=el=>{
  const b=el.getBoundingClientRect()
  return [b.x,b.y,b.width,b.height]
 }
 async function check(name,late=false){
  await frame()
  const nodes=[...document.querySelectorAll(targets)].filter(el=>el.getClientRects().length&&!el.closest('[inert],#fixtureNav'))
  const details=$('.preferences details')
  const following=nodes.map(el=>details&&!!(details.compareDocumentPosition(el)&Node.DOCUMENT_POSITION_FOLLOWING)&&!details.contains(el))
  const first=nodes.map(box)
  const originalHeight=details?.getBoundingClientRect().height
  let lastHeight=originalHeight,lastTime=performance.now(),direction=0
  const moving=new Set()
  let doneAt=0
  const initial=performance.now()
  const logged=new Set()
  while(true){
   const now=performance.now()
   const animations=document.getAnimations().filter(a=>a.effect?.getTiming().iterations===1&&a.playState==='running')
   for(const a of animations){
    if(a.effect.getKeyframes().some(k=>k.transform||k.translate||k.width||k.scale))moving.add(a.effect.target)
   }
   if(animations.length)doneAt=0
   else if(!doneAt)doneAt=now
   const height=details?.getBoundingClientRect().height
   // A smooth disclosure moves following groups by exactly its own height delta.
   // Check that motion separately for discontinuities, reversal or late reflow.
   if(details&&height!==lastHeight){
    const delta=height-lastHeight
    if((direction&&Math.sign(delta)!==direction)||Math.abs(delta)>Math.max(20,3*(now-lastTime))||now-initial>300)
     auditJumps.push([name,'disclosure',Math.round(now-initial),lastHeight,height])
    direction=Math.sign(delta)
    lastHeight=height
   }
   lastTime=now
   frameCount++
   for(let i=0;i<nodes.length;i++){
    const el=nodes[i]
    if(!el.isConnected||logged.has(el)||el.closest('dialog:not([open]),[inert]'))continue
    const rect=box(el)
    if(following[i])rect[1]-=height-originalHeight
    if(rect.some((v,k)=>Math.abs(v-first[i][k])>.15)){
     if(!doneAt&&[...moving].some(m=>m===el||m?.contains?.(el))){first[i]=rect;continue}
     if(doneAt===now&&[...moving].some(m=>m===el||m?.contains?.(el))&&rect.every((v,k)=>Math.abs(v-first[i][k])<1)){first[i]=rect;continue}
     if(!logged.size)auditJumps.push([name,el.tagName+'.'+el.className,Math.round(now-initial),first[i],rect])
     logged.add(el)
    }
   }
   if(doneAt&&now-doneAt>70&&(!details||now-initial>370)&&(!late||now-initial>650))break
   if(now-initial>2500)throw Error('Animation timeout '+name)
   await frame()
  }
  auditCount++
 }
 await document.fonts.ready
 for(let i=0;i<cases.length;i++){
  displayView(i)
  if(cases[i][2]==='login'){
   const boxes=[...document.querySelectorAll('.access .check input')]
   const rects=()=>boxes.map(b=>b.getBoundingClientRect().top)
   const start=rects()
   await check('login fade')
   if(boxes[1].checked)boxes[1].click()
   boxes[1].click()
   if(!boxes[0].checked)throw Error('remember not set')
   boxes[0].click()
   if(boxes[1].checked||boxes.some((b,j)=>!b.isConnected||rects()[j]!==start[j]))throw Error('login checkbox moved')
  }
  for(const b of document.querySelectorAll('button:enabled')){
   if(!b.getClientRects().length||b.closest('#fixtureNav,[inert]'))continue
   const css=getComputedStyle(b)
   if(!reduceMotion()&&!css.transitionDuration.split(',').some(x=>parseFloat(x)>0))
    throw Error('Button without feedback: '+cases[i][0]+' '+b.className)
   buttonChecks++
  }
  await check(cases[i][0],!!document.querySelector('.reviewSheet,.changeLog'))
 }
 if(viewMode==='all'){
  displayView(cases.findIndex(c=>c[2]==='account'))
  await check('account')
  for(let i=0;i<2;i++){
   $('.preferences summary').click()
   await check('credentials '+i)
  }
  displayView(cases.findIndex(c=>c[2]==='time'))
  await check('schedule')
  for(const type of ['date','time']){
   $('dialog input[type='+type+']').click()
   await check('open '+type)
   const popup=$('.arPicker:popover-open')
   if(!popup)throw Error('Missing '+type)
   if(type==='date')popup.querySelector('.pickMonth button:last-child').click()
   else popup.querySelector('[role=option]').click()
   await check('change '+type)
   popup.querySelector('.pickFoot button:not(.primary):last-child,.timeLists + .pickFoot button:first-child').click()
   await check('dismiss '+type)
  }
  displayView(15)
  for(const lang of [true,false]){
   zh=lang
   g.actions=['ban','pick','pick']
   refresh()
   for(const [selector,expected] of [['.source.ban','Ban'],['.source.protect','Ban'],['.source.protect','Ban,Protect'],['.placed.ban','Protect'],['.placed.protect','']]){
    $(selector).click()
    const groups=[...document.querySelectorAll('.orderGroup strong')].map(e=>e.textContent).join()
    if(groups!==expected)throw Error('order: '+groups)
    await check('orders '+expected)
    if(document.querySelector('body > [inert]'))throw Error('exit did not finish')
   }
   for(let n=0;n<5;n++){$('.source.ban').click();$('.placed.ban').click()}
   await check('rapid order changes')
   if($('.orderGroup'))throw Error('stale order')
  }
  zh=true
  displayView(cases.findIndex(c=>c[2]==='review'))
  await check('winner labels',true)
  const picks=[...document.querySelectorAll('.reviewRow .pick')].map(b=>b.parentElement)
  if($('.reviewRow .ban').parentElement.querySelector('.winnerField')||picks.some(row=>!row.querySelector('.winnerField')))throw Error('winner labels')
  function set(el,v){el.value=v;el.dispatchEvent(new Event('change',{bubbles:true}))}
  for(let i=1;i<7;i++){
   const map=picks[i].querySelector('[data-col="0"]')
   set(map,map.options[1].value)
   set(picks[i].querySelector('[data-col="1"]'),'red')
  }
  if(!picks[7].hidden)throw Error('winner cutoff')
  await check('match over',true)
  set(picks[6].querySelector('[data-col="1"]'),'')
  if(picks[7].hidden)throw Error('winner reset')
  await check('restore results',true)
  $('dialog').close()
  await check('close')
  displayView(17)
  for(const step of [5,6,4,5,4]){navigate(step);await check('rule '+step)}
  for(const selector of ['.toggle','.segments button:not(.picked)']){
   document.querySelector('article '+selector)?.click()
   await check(selector)
  }
 }
 auditDone=true
})().catch(e=>{err.push(String(e));auditDone=true})
