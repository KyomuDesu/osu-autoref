(async()=>{
 const errors=[]
 let count=0
 const check=(test,msg)=>{count++;if(!test)errors.push(msg)}
 const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
 displayView(17);navigate(4)
 await pause(350)
 const knob=()=>[...document.querySelectorAll('.setting')].find(n=>['允许 EZ','Allow EZ'].includes(n.querySelector('strong')?.textContent)).querySelector('.toggle span')
 knob().scrollIntoView({block:'center'})
 const x=()=>knob().getBoundingClientRect().left-knob().parentNode.getBoundingClientRect().left
 for(let i=0;i<3;i++){
  knob().parentNode.click()
  await pause(35)
  const at=x()
  knob().parentNode.click()
  check(Math.abs(x()-at)<1,['toggle jump',at,x()])
  await pause(240)
 }
 displayView(cases.findIndex(c=>c[2]==='review'))
 await pause(320)
 const d=$('dialog')
 d.close();reviewMatch()
 await pause(320)
 check(d.open&&d.querySelector('.reviewRows')?.getClientRects().length,'lost review layout')
 const winner=d.querySelector('.winnerField:not(:disabled)')
 const original=$('#liveWins').textContent
 winner.value=winner.value==='red'?'blue':'red'
 winner.dispatchEvent(new Event('change',{bubbles:true}))
 check($('#liveWins').textContent!==original,'lost review changes')
 d.close()
 await pause(300)
 toast('A','saved')
 await pause(420)
 const notice=notices.get('saved').el,top=notice.getBoundingClientRect().top
 toast('B','sync')
 check(Math.abs(top-notice.getBoundingClientRect().top)<1,'stacked notification jumped')
 await pause(340)
 for(zh of [true,false])for(const extra of ['roll','choice','order','protect']){
  displayView(cases.findIndex(c=>c[2]===extra||c[1]===extra))
  await pause(320)
  const rect=sel=>$(sel).getBoundingClientRect()
  const above=rect('.rollStrip .seat').top-rect('.matchSummary .score').bottom
  const below=rect('.seating').top-rect('.rollStrip .seat:last-child').bottom
  check(above>=8&&Math.abs(above-below)<1,[zh,extra,above,below])
 }
 displayView(cases.findIndex(c=>c[2]==='pick'))
 await pause(400)
 state.canUnpause=false;update()
 state.canUnpause=true;update()
 check(!$('#roomQueries .endTimeout').hidden,'missing unpause')
 state.canUnpause=false;update()
 check($('#roomQueries .endTimeout').hidden,'unpause not retired')
 for(const op of ['state','send']){
  state.s.manual=false;update()
  const before=copy(state)
  let complete
  api=async name=>{
   if(name==='rooms')return null
   if(name==='manual')return {...before,s:{...before.s,manual:true}}
   if(name===op)return new Promise(resolve=>complete=()=>resolve(before))
   throw Error(name)
  }
  const pending=op==='state'?pollRooms():act(op)
  await pause(20)
  if(!complete)throw Error('no pending '+op)
  await switchControl(state.key,true)
  check(state.s.manual,'takeover '+op)
  complete();await pending
  check(state.s.manual,'stale '+op+' reverted takeover')
 }
 window.exitReport={count,errors:[...errors,...window.err]}
})().catch(e=>window.exitReport={errors:[String(e),e.stack]})
