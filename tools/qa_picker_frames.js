;(async()=>{
 const report=[]
 const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))
 const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))
 await document.fonts.ready
 for(const dark of [true,false]){
  prefs.appearance=dark?'dark':'light'
  zh=dark
  applyAppearance()
  displayView(cases.findIndex(c=>c[2]==='time'))
  await wait(350)
  for(const type of ['date','time']){
   $('dialog input[type='+type+']').click()
   const box=$('.arPicker:popover-open')
   const nodes=[box,...box.querySelectorAll('button,strong,span,[role=listbox]')]
   const rect=el=>{const r=el.getBoundingClientRect();return [r.x,r.y,r.width,r.height]}
   const samples=[]
   const start=performance.now()
   do{
    samples.push([performance.now()-start,nodes.map(rect)])
    await frame()
   }while(performance.now()-start<430)
   const delta=([ms,boxes])=>Math.max(...boxes.flatMap((b,i)=>b.map((v,j)=>Math.abs(v-samples.at(-1)[1][i][j]))))
   const columns=[...box.querySelectorAll('[role=listbox]')]
   const widths=columns.map(list=>list.offsetWidth-list.clientWidth)
   if(columns.some(list=>list.scrollTop%34!==0||list.clientHeight!==170||list.offsetWidth-list.clientWidth!==6||getComputedStyle(list,'::-webkit-scrollbar-button').display!=='none'))
    throw Error('Unexpected scrollbar geometry: '+widths)
   report.push({type,dark,widths,frames:samples.length,maxDelta:Math.max(...samples.map(delta)),tail:Math.max(0,...samples.filter(s=>s[0]>=150).map(delta))})
   box.hidePopover()
   await wait(195)
  }
 }
 window.pickerReport=report
})().catch(e=>{window.pickerReport=[{error:String(e)}]})
