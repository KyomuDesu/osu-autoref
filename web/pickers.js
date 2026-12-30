// Use the existing input for validation, manual keyboard entry and form events.
;(()=>{
 // WebView draws the picker in a separate layer. Scroll its option group
 // instead so the popup uses the same scrollbar as an ordinary list.
 const selectSizes=new WeakMap()
 const popupObserver=new ResizeObserver(entries=>{
  for(const {target} of entries){
   if(target.tagName==='SELECT'&&target.offsetWidth)selectSizes.set(target,target.getBoundingClientRect().width)
  }
 })
 // The rules editor can replace the entire form during the change event.
 // Resolve the matching field after the handler, before the next paint.
 document.addEventListener('change',e=>{
  const old=e.target
  if(old.tagName!=='SELECT'||reduceMotion())return
  const root=old.closest('dialog,main')||document.body
  const index=[...root.querySelectorAll('select')].indexOf(old)
  const width=selectSizes.get(old)
  const row=old.closest('.setting .row')
  // Native selection changes the intrinsic width before change fires.
  // Measure siblings at the previous width, and let the width tween move
  // persistent siblings rather than also translating them a second time.
  const prior=old.style.width
  if(row&&width)old.style.width=width+'px'
  const before=row?captureParts(row,'.check'):null
  if(row&&width)old.style.width=prior
  requestAnimationFrame(()=>{
   const field=old.isConnected?old:root.querySelectorAll('select')[index]
   if(!field||field.value!==old.value||!field.offsetWidth||field.options.length!==old.options.length)return
   const after=field.closest('.setting .row')
   if(before&&after){
    before.root=after
    for(const list of before.items.values())for(const item of list)item.noTranslate=true
    animateParts(before)
   }
   const end=field.getBoundingClientRect().width
   if(width&&Math.abs(width-end)>1&&field.closest('.setting,.time-line')){
    playMotion(field,[{width:width+'px'},{width:end+'px'}],190)
   }
   playMotion(field,[{color:'transparent',backgroundColor:'var(--tint-bg)'},{color:getComputedStyle(field).color,backgroundColor:getComputedStyle(field).backgroundColor}],170)
  })
 },true)
 function prepareOptions(select){
  if(!select.options.length||select.multiple||select.size>1||
     !CSS.supports('appearance:base-select')||select.querySelector(':scope > .optionScroll'))return
  const index=select.selectedIndex
  const group=document.createElement('div')
  group.className='optionScroll'
  group.setAttribute('role','presentation')
  group.append(...select.children)
  select.append(group)
  select.selectedIndex=index
  popupObserver.observe(select)
 }
 function prepareGroup(node){
  if(node.matches('select'))prepareOptions(node)
  else node.querySelectorAll('select').forEach(prepareOptions)
 }
 new MutationObserver(changes=>{
  for(const change of changes){
   if(change.target.matches?.('select'))prepareOptions(change.target)
   for(const node of change.addedNodes)if(node.nodeType===1&&node.isConnected)prepareGroup(node)
  }
 }).observe(document.body,{childList:true,subtree:true})
 prepareGroup(document.body)
 const selector='input[type=date],input[type=time]'
 const pad=n=>String(n).padStart(2,'0')
 const iso=d=>String(d.getFullYear()).padStart(4,'0')+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())
 let active
 function open(input){
  if(input.disabled||input.readOnly||!input.isConnected)return
  if(active?.input===input&&active.box.matches(':popover-open'))return
  active?.close()
  const clock=input.type==='time'
  const box=document.createElement('div')
  box.className='arPicker '+(clock?'timePicker':'datePicker')
  box.popover='auto'
  box.setAttribute('role','dialog')
  box.setAttribute('aria-label',clock?t('选择时间','Choose time'):t('选择日期','Choose date'))
  const owner=input.closest('dialog')
  ;(owner||document.body).append(box)
  const close=()=>{if(box.matches(':popover-open'))box.hidePopover();else dispose()}
  active={input,box,close}
  const cancel=()=>{close();input.focus({preventScroll:true})}
  function commit(value){
   input.value=value
   cancel()
   for(const name of ['input','change'])input.dispatchEvent(new Event(name,{bubbles:true}))
  }
  function position(){
   if(!input.isConnected||!input.getClientRects().length){close();return}
   const r=input.getBoundingClientRect(),w=box.offsetWidth,h=box.offsetHeight
   box.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left))+'px'
   const up=r.bottom+h+8>innerHeight&&r.top>innerHeight-r.bottom
   box.style.top=Math.max(8,Math.min(innerHeight-h-8,up?r.top-h-6:r.bottom+6))+'px'
  }
  const outsideScroll=e=>{if(!box.contains(e.target))close()}
  const observer=new MutationObserver(()=>{if(!input.isConnected||owner&&!owner.open)close()})
  observer.observe(document.body,{childList:true,subtree:true})
  const controller=new AbortController()
  const signal=controller.signal
  owner?.addEventListener('close',()=>{if(!owner.open||!input.isConnected)close()},{signal})
  window.addEventListener('resize',position,{signal})
  document.addEventListener('scroll',outsideScroll,{capture:true,signal})
  document.addEventListener('focusin',e=>{if(!box.contains(e.target)&&e.target!==input)close()},{signal})
  box.addEventListener('beforetoggle',e=>{if(e.newState==='closed')dispose()})
  function dispose(){
   if(signal.aborted)return
   controller.abort();observer.disconnect()
   if(active?.box===box)active=null
   input.removeAttribute('aria-expanded')
   box.inert=true
   setTimeout(()=>box.remove(),180)
  }
  box.onkeydown=e=>{
   if(e.key==='Escape'){e.preventDefault();e.stopPropagation();cancel()}
  }
  let focus
  if(clock){
   const time=(input.value||'00:00').split(':').map(Number)
   const names=[t('时','Hour'),t('分','Minute')]
   box.innerHTML='<div class="timeLists">'+names.map((name,i)=>'<div><strong>'+name+'</strong><div role="listbox" aria-label="'+name+'">'+Array.from({length:i?60:24},(_,n)=>'<button type="button" role="option" tabindex="-1">'+pad(n)+'</button>').join('')+'</div></div>').join('')+'</div><div class="pickFoot"><button type="button">'+t('取消','Cancel')+'</button><button type="button" class="primary">'+t('确定','Apply')+'</button></div>'
   const lists=[...box.querySelectorAll('[role=listbox]')]
   const choose=(i,n,move)=>{
    time[i]=n
    const list=lists[i],item=list.children[n]
    for(const b of list.children){
     b.tabIndex=b===item?0:-1
     b.setAttribute('aria-selected',b===item)
    }
    if(move)item.focus({preventScroll:true})
    list.scrollTop=item.offsetTop-2*list.children[1].offsetTop
   }
   lists.forEach((list,i)=>{
    list.onclick=e=>{if(e.target.matches('button'))choose(i,+e.target.textContent,true)}
    list.onkeydown=e=>{
     const n=time[i],last=list.children.length-1
     const dest={ArrowDown:n+1,ArrowUp:n-1,Home:0,End:last,PageDown:n+5,PageUp:n-5}[e.key]
     if(dest!==undefined){e.preventDefault();choose(i,Math.max(0,Math.min(last,dest)),true)}
     if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();choose(1-i,time[1-i],true)}
     if(e.key==='Enter'){e.preventDefault();commit(time.map(pad).join(':'))}
    }
   })
   box.querySelector('.pickFoot button').onclick=cancel
   box.querySelector('.primary').onclick=()=>commit(time.map(pad).join(':'))
   focus=()=>{choose(1,time[1],false);choose(0,time[0],true)}
  }else{
   const today=iso(new Date())
   const date=v=>new Date(v+'T12:00:00')
   let cursor=date(input.value||today)
   const fmt=new Intl.DateTimeFormat(zh?'zh-CN':'en-US',{year:'numeric',month:'long'})
   box.innerHTML='<div class="pickMonth"><button type="button" aria-label="'+t('上个月','Previous month')+'">‹</button><strong aria-live="polite"></strong><button type="button" aria-label="'+t('下个月','Next month')+'">›</button></div><div class="pickDays"></div><div class="pickFoot"><button type="button">'+t('今天','Today')+'</button><button type="button">'+t('取消','Cancel')+'</button></div>'
   const days=box.querySelector('.pickDays')
   const locale=new Intl.Locale(navigator.language)
   const start=systemWeekStart??((locale.getWeekInfo?.()?.firstDay??locale.weekInfo?.firstDay??1)%7)
   const labels=zh?[...'日一二三四五六']:['Su','Mo','Tu','We','Th','Fr','Sa']
   const header=Array.from({length:7},(_,i)=>'<span>'+labels[(start+i)%7]+'</span>').join('')
   function draw(){
    const first=new Date(cursor.getFullYear(),cursor.getMonth(),1,12)
    const month=fmt.format(cursor),title=box.querySelector('strong')
    const changed=title.textContent&&title.textContent!==month
    title.textContent=month
    const day=new Date(first)
    day.setDate(1-(first.getDay()+7-start)%7)
    days.innerHTML=header+Array.from({length:42},()=>{
     const v=iso(day)
     const html='<button type="button" data-date="'+v+'" aria-label="'+v+'" tabindex="'+(v===iso(cursor)?0:-1)+'" aria-pressed="'+(v===input.value)+'" class="'+(day.getMonth()===first.getMonth()?'':'outside')+'" '+(v===today?'aria-current="date"':'')+'>'+day.getDate()+'</button>'
     day.setDate(day.getDate()+1)
     return html
    }).join('')
    if(changed)playMotion(days,[{opacity:.35},{opacity:1}],140)
   }
   focus=()=>days.querySelector('[tabindex="0"]')?.focus({preventScroll:true})
   function step(n){
    const d=cursor.getDate()
    cursor.setDate(1);cursor.setMonth(cursor.getMonth()+n)
    cursor.setDate(Math.min(d,new Date(cursor.getFullYear(),cursor.getMonth()+1,0).getDate()))
    draw()
   }
   box.querySelector('.pickMonth button').onclick=()=>step(-1)
   box.querySelector('.pickMonth button:last-child').onclick=()=>step(1)
   days.onclick=e=>{if(e.target.dataset.date)commit(e.target.dataset.date)}
   days.onkeydown=e=>{
    const delta={ArrowUp:-7,ArrowDown:7,ArrowLeft:-1,ArrowRight:1}[e.key]
    if(delta){e.preventDefault();cursor.setDate(cursor.getDate()+delta);draw();focus()}
    if(['PageUp','PageDown'].includes(e.key)){e.preventDefault();step(e.key==='PageUp'?-1:1);focus()}
   }
   box.querySelector('.pickFoot button').onclick=()=>commit(today)
   box.querySelector('.pickFoot button:last-child').onclick=cancel
   draw()
  }
  input.setAttribute('aria-expanded','true')
  box.showPopover()
  position()
  focus()
 }
 document.addEventListener('click',e=>{
  if(!e.target.matches(selector))return
  e.preventDefault()
  open(e.target)
 },true)
 document.addEventListener('keydown',e=>{
  if(e.target.matches(selector)&&(e.key==='F4'||e.key===' '||e.altKey&&e.key==='ArrowDown')){
   e.preventDefault();open(e.target)
  }
 },true)
})()
