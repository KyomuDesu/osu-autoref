;(async()=>{
 const errors=[],snapshots=new WeakMap(),capture=captureParts,exit=exitLayer
 const pause=ms=>new Promise(r=>setTimeout(r,ms))
 let count=0,frames=0
 const controls=el=>[...el.querySelectorAll('input,select,button,strong,.turnTag,.slotNum')]
 captureParts=(...args)=>{
  const snapshot=capture(...args)
  if(snapshot)for(const list of snapshot.items.values())for(const item of list)
   snapshots.set(item.rect,controls(item.el).map(n=>n.getBoundingClientRect()))
  return snapshot
 }
 exitLayer=(host,rect)=>{
  const layer=exit(host,rect),boxes=snapshots.get(rect)
  const id=++count
  const inspect=()=>{
   if(!layer.layer.isConnected)return
   frames++
   controls(layer.wrapper).forEach((node,i)=>{
    const a=boxes[i],b=node.getBoundingClientRect()
    if(!a?.width)return
    const delta=Math.max(...['x','y','width','height'].map(k=>Math.abs(a[k]-b[k])))
    if(delta>1&&!errors.some(e=>e[0]===id&&e[1]===i))errors.push([id,i,node.tagName,layer.wrapper.innerText.slice(0,12),Math.round(a.x),Math.round(b.x),delta])
   })
   requestAnimationFrame(inspect)
  }
  requestAnimationFrame(inspect)
  return layer
 }
 for(const lang of [true,false]){
  zh=lang
  displayView(17)
  navigate(4)
  await pause(400)
  const ez=()=>[...document.querySelectorAll('.setting')].find(n=>['允许 EZ','Allow EZ'].includes(n.querySelector('strong')?.textContent)).querySelector('button')
  ez().scrollIntoView({block:'center'})
  ez().click()
  await pause(350)
  ez().click()
  await pause(350)
  const limit=()=>[...document.querySelectorAll('.setting select')].find(s=>s.textContent.includes('Double Pick'))
  limit().scrollIntoView({block:'center'})
  for(const value of ['1','3','0']){
   const el=limit()
   el.value=value
   el.dispatchEvent(new Event('change',{bubbles:true}))
   await pause(330)
  }
  navigate(5)
  await pause(380)
  for(const value of ['timeout','ref']){
   const el=$('.time-line select')
   el.value=value;el.dispatchEvent(new Event('change',{bubbles:true}))
   await pause(320)
  }
  navigate(6)
  await pause(350)
  $('.rulePane .segments button:last-of-type').click()
  await pause(350)
  displayView(15)
  g.actions=['ban','ban','protect','pick','pick']
  refresh()
  await pause(380)
  $('.placed.ban').click()
  await pause(350)
 }
 displayView(cases.findIndex(c=>c[2]==='review'))
 await pause(600)
 const picks=[...document.querySelectorAll('.reviewRow .pick')].map(b=>b.parentElement)
 $('.reviewRows').scrollTop=200
 for(let i=1;i<7;i++){
  const map=picks[i].querySelector('[data-col="0"]')
  map.value=map.options[1].value;map.dispatchEvent(new Event('change',{bubbles:true}))
  const win=picks[i].querySelector('[data-col="1"]')
  win.value='red';win.dispatchEvent(new Event('change',{bubbles:true}))
 }
 await pause(350)
 $('dialog').close()
 displayView(cases.findIndex(c=>c[2]==='pick'))
 await pause(350)
 state.s.phase='ready';state.s.slots.pop();state.s.manual=true;update()
 await pause(350)
 displayView(cases.findIndex(c=>c[0]==='资格赛 · 准备'))
 await pause(350)
 state.s.slots.forEach(s=>s.ready=true);state.s.manual=true;update()
 await pause(350)
 window.exitReport={count,frames,errors}
})().catch(e=>window.exitReport={errors:[String(e)]})
