(async()=>{
 const errors=[]
 let count=0
 const check=(test,msg)=>{count++;if(!test)errors.push(msg)}
 const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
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
