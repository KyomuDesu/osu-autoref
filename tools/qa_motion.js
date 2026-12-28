window.auditDone=false
window.auditCount=0
window.auditJumps=[]
;(async()=>{
 const original=api
 const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))
 api=async(op,data)=>{
  if(['review_preview','release_notes'].includes(op))await wait(490)
  return original(op,data)
 }
 const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))
 const snapshot=()=>Array.from(document.querySelectorAll('dialog[open],dialog[open] :is(h2,footer,button,.reviewRow b),.rulesNav button,.selectionMarker,.bar div,.segments button,.toggle span,.placed,.qhead,.matchTime,.scoreCenter,.slot,article > h1,.access form,.access .check,.access .check input,.matchRows'),el=>{
  const b=el.getBoundingClientRect()
  return [b.x,b.y,b.width,b.height]
 })
 async function check(name,late=false){
  await frame()
  const animations=document.getAnimations().filter(a=>a.effect?.getTiming().iterations===1)
  await Promise.allSettled(animations.map(a=>a.finished))
  await frame()
  const a=snapshot()
  await wait(late?400:55)
  const b=snapshot()
  const n=a.findIndex((r,i)=>r.some((v,k)=>Math.abs(v-b[i]?.[k])>.5))
  if(n>=0||a.length!==b.length)auditJumps.push([name,n,a[n],b[n]])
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
  await check(cases[i][0],!!document.querySelector('.reviewSheet,.changeLog'))
 }
 if(viewMode==='all'){
  displayView(17)
  for(const step of [5,6,4,5,4]){navigate(step);await check('rule '+step)}
  for(const selector of ['.toggle','.segments button:not(.picked)']){
   document.querySelector('article '+selector)?.click()
   await check(selector)
  }
 }
 auditDone=true
})().catch(e=>{err.push(String(e));auditDone=true})
