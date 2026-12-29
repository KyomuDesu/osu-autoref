const $=s=>document.querySelector(s),E=v=>String(v??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]))
let db,p,j=0,g,screen='login',step=0,zh=true,handlers=[],auth={nick:'',pw:'',remember:true,secret:'',client:''},state={},busy=false,channel='',prev='',editing=false,dialogAction
const t=(a,b)=>zh?a:b,copy=x=>JSON.parse(JSON.stringify(x)),opts=(...x)=>Object.fromEntries(x.map(i=>[i,i]))
const notices=new Map()
function toast(m,type='warning'){
 if(m&&$('dialog[open]')?.innerText.split('\n').some(line=>line.trim()===m))return
 const stack=$('#toast'),old=notices.get(type)
 if(old){
  old.next=m;clearTimeout(old.timer)
  if(!old.leaving)retire(old,145)
  return
 }
 if(!m)return
 const el=document.createElement('div'),entry={el,type}
 notices.set(type,entry)
 el.className='notification '+type.split('-')[0]
 const glyph=document.createElement('span')
 glyph.textContent=({saved:'✓',sync:'↻',copy:'✓',progress:'…',remove:'✓',room:'!'})[type.split('-')[0]]||'i'
 el.append(glyph,document.createTextNode(m));stack.append(el)
 if(!reduceMotion())el.animate([{transform:'translateX(105%)',opacity:0},{transform:'translateX(0)',opacity:1}],{duration:350,easing:'cubic-bezier(.16,.8,.24,1)'})
 entry.timer=setTimeout(()=>retire(entry,235),type==='saved'?2100:4200)
 function retire(item,ms){
  item.leaving=true
  const finish=()=>{
   if(notices.get(item.type)!==item)return
   const positions=new Map([...stack.children].map(n=>[n,n.getBoundingClientRect().top]))
   notices.delete(item.type);item.el.remove()
   if(item.next)toast(item.next,item.type)
   for(const node of stack.children){
    const dy=positions.get(node)-node.getBoundingClientRect().top
    if(dy&&!reduceMotion())node.animate([{translate:'0 '+dy+'px'},{translate:'0 0'}],{duration:230,easing:softOut})
   }
  }
  if(reduceMotion()){finish();return}
  setTimeout(finish,ms+35)
  item.el.animate([{transform:'translateX(0)',opacity:1},{transform:'translateX(105%)',opacity:0}],{duration:ms,easing:'ease-in',fill:'forwards'}).finished.then(finish,finish)
 }
}
function reviewMessage(reason,key){
 const parts=deskText(reason).split(' · ')
 if(key&&parts.length>1&&parts[0]===key)parts.shift()
 const last=parts.at(-1)
 if(last!=='本图暂不计分，请核对后校准进度。'&&last!=='Point withheld. Review the game and correct progress.')return parts.join(' · ')
 parts.pop()
 parts.push(t('本图暂不计分。请核对成绩后校准进度。','No point awarded yet.\nVerify scores and update match progress.'))
 return parts.join('\n')
}
function disconnectMessage(detail){
 const parts=detail.split(' · ')
 if(parts.length<5)return detail
 const message=parts.slice(4).join(' · ').replace(/，(?=未自动 abort)/,'。').replace(/([。.])\s*(?=未自动 abort|No automatic abort)/,'$1\n').replace('No automatic abort. Please decide whether to abort.','No automatic abort. Decide whether to stop play.')
 return parts.slice(0,4).join(' · ')+'\n'+message
}
function modal(title,body,fn){let d=$('dialog');dialogAction=fn;d.innerHTML='<h2>'+E(title)+'</h2><p>'+E(body)+'</p><footer><button onclick="this.closest(\'dialog\').close()">'+(fn?t('取消','Cancel'):t('关闭','Close'))+'</button>'+(fn?'<button class="primary" onclick="this.closest(\'dialog\').close();run(dialogAction)">'+t('确认','Confirm')+'</button>':'')+'</footer>';d.showModal()}
async function api(op,d={}){let r=await window.pywebview.api.dispatch(op,copy({...d,_desk:state?.key}));if(!r.ok)throw Error(deskText(r.error));return r.data}
async function run(fn){if(busy)return;busy=true;try{if(pendingEdit||writing)await flushEdits();await fn()}catch(e){ring();if(!$('dialog').open)modal(t('请检查','Check settings'),e.message);else toast(e.message)}finally{busy=false}}
function bind(fn){return handlers.push((...args)=>{
 const track=screen==='edit'&&p&&isSaved()&&!p.sample&&step!==7&&step!==9&&!$('dialog').open
 const before=track?JSON.stringify(p):null,active=p,k=step
 const result=fn(...args)
 if(track&&active===p&&step===k&&screen==='edit'&&before!==JSON.stringify(p))scheduleEdit()
 return result
})-1}
function B(text,fn,cls='',raw=false){return '<button class="'+cls+'" onclick="run(handlers['+bind(fn)+'])">'+(raw?text:E(text))+'</button>'}
function stepLimit(value,min,max){
 if(value===''||!Number.isFinite(+value))return ''
 return +value<=min?'min':+value>=max?'max':''
}
function updateStepCue(el){
 el.dataset.limit=stepLimit(el.value,+el.min,+el.max)
}
document.addEventListener('input',event=>{
 if(event.target.matches('.field input[type=number]'))updateStepCue(event.target)
})
function field(obj,k,title,type='text',hint='',after=null,wide=false){
 const decimal=type==='decimal'||['ez','ezhd'].includes(k)
 if(decimal)type='text'
 const numeric=type==='number',limit=({abort_count:99,percentage:100,passes:999,qual_pause_seconds:3600,pause_seconds:3600})[k]||86400
 const lower=['passes','swissCount','per_game','pause_seconds','qual_pause_seconds','ready','draft','clear','solo'].includes(k)?1:0
 let val=obj[k]??'',idx=bind(el=>{
 let msg=''
 if(decimal||numeric||k==='client'){
   if(decimal){
    const normalized=el.value.replace(/[^\d.]/g,'')
    if(!/^\d{0,4}(?:\.\d{0,6})?$/.test(normalized))el.value=obj[k]??''
    else el.value=normalized.replace(/^\./,'0.')
   }
   if(k==='client')el.value=el.value.replace(/\D/g,'')
   if(decimal&&(!el.value&&!/^\d+$/.test(k)||el.value&&(!/^\d+(\.\d+)?$/.test(el.value)||!(+el.value>0&&+el.value<10000))))msg=t('请输入大于 0 的倍率','Enter a positive multiplier')
   if(numeric&&(el.value===''||!Number.isInteger(+el.value)||+el.value<lower||+el.value>limit))msg=lower+' – '+limit
 }else if(k==='repo'&&el.value&&!/^[\w-]+\/[\w.-]+$/.test(el.value.trim()))msg='owner/repo'
 else if(k==='channel'&&el.value&&!/^(?:#?mp_|https:\/\/osu\.ppy\.sh\/(?:mp|community\/matches)\/)?\d+$/.test(el.value.trim()))msg='MP ID'
 else if(k==='mult'&&el.value.split(/\n/).some(l=>l.trim()&&(!/^.+\s*=\s*\d+(\.\d+)?\s*$/.test(l)||!(+l.split('=')[1]>0))))msg='Player = 1.1'
 else if(['groups','extra'].includes(k)&&el.value&&!/^[a-z0-9 ,，\s]+$/i.test(el.value))msg='A4 B4 C12'
 else if(['time','date'].includes(type)&&!el.value)msg=t('请填写日期和时间','Enter date and time')
 el.setCustomValidity(msg)
 if(msg){el.setAttribute('aria-invalid','true');return}
 el.removeAttribute('aria-invalid')
 obj[k]=type=='check'?el.checked:type=='number'||typeof obj[k]=='number'?Number(el.value):el.value
 if(screen==='edit'&&step===2&&obj===g&&(k==='name'||k==='abbr')){
  const tab=$('.stage-tab.selected button')
  if(tab)tab.textContent=stageLabel(g)
 }
 if(after){if(['number','text','area'].includes(type)){if(!el.matches(':focus'))setTimeout(()=>{if(!busy&&el.isConnected)after()},160);else after()}else after()}})
 let at=' on'+(after||type=='check'||typeof type=='object'?'change':'input')+'="handlers['+idx+'](this)"'
 if(type=='check')return '<label class="check"><input type="checkbox" '+(val?'checked':'')+at+'>'+E(title)+'</label>'
 let content=typeof type=='object'?'<select'+at+'>'+Object.entries(type).map(([v,n])=>'<option value="'+E(v)+'" '+(String(v)==String(val)?'selected':'')+'>'+E(n)+'</option>').join('')+'</select>':type=='area'?'<textarea rows="4"'+at+'>'+E(val)+'</textarea>':'<input '+(decimal?'inputmode="decimal" ':numeric?'data-limit="'+stepLimit(val,lower,limit)+'" min="'+lower+'" max="'+limit+'" step="1" ':'')+'autocomplete="off" type="'+type+'" value="'+E(val)+'"'+at+'>'
 return '<label class="field '+(wide?'wide':'')+'">'+E(title)+content+(hint?'<small>'+E(hint)+'</small>':'')+'</label>'
}
const row=(s,c='')=>'<div class="row wrap '+c+'">'+s+'</div>',grid=(s,c='')=>'<div class="grid '+c+'">'+s+'</div>',card=(h,s)=>'<div class="card">'+(h?'<h3>'+E(h)+'</h3>':'')+s+'</div>',note=s=>'<div class="note">'+E(s)+'</div>',head=(a,b,c)=>'<div class="eyebrow">'+E(a)+'</div><h1>'+E(b)+'</h1><p>'+E(c)+'</p>',badge=x=>'<span class="badge">'+E(x)+'</span>'
function icon(i){return '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="'+['M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z','M12 3v18M3 12h18','M4 18v-6m5 6V5m6 13V9m5 9V3','M4 10a8.5 8.5 0 1 1 1 7M4 4v6h6M12 7v6l4 2','M5 21v-2a7 5 0 0 1 14 0v2M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0','M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5'][i]+'"/></svg>'}
function stage(q=false,name=q?'Qualifiers':'Finals'){return {q,name,actions:q?[]:['ban','pick','pick','pick','pick'],pattern:'ABBA',opt:{...db.opt},pool:'',size:4,groups:'A4 B4 C12',extra:'EX4',room:'A1',rosters:{},passes:1,late:'ref',clear:60,solo:120,makeups:true,ready:120,draft:120,ez:'',factors:{},mult:'',order:'choice',reverse:false,protect:'pick',pick:'red',ban:'red',red:'',blue:'',redName:'',blueName:'',scheduled:false,full:true,...nextSlot(),penalties:[[5,'warn'],[10,'ref']]}}
function fresh(){return {id:cryptoId(),name:'',short:'',mode:0,score:3,h2h:false,size:1,ts:1,nf:true,lang:'en',prefix:true,format:'single',reset:false,invite:'all',rules:'',ez:'1.8',tz:db.tz,stages:[stage()]}}
function cryptoId(){return Date.now().toString(36)+Math.random().toString(36).slice(2)}
function sample(){let x=fresh(),a=x.stages[0];Object.assign(x,{name:'Orbit Cup',short:'OC',sample:true});Object.assign(a,{red:'murorachi',blue:'Harunari',actions:['protect','ban','ban',...Array(6).fill('pick')],pool:'[NM]\n101\n102\n103\n104\n105\n106\n[HD]\n107\n108\n109\n[HR]\n110\n111\n112\n[DT]\n113\n114\n115\n[FM]\n116\n117\n118\n[TB]\n119'});let q=stage(true);q.size=2;q.rosters.A1='Kyomu\nPlayer B';q.pool='[NM]\n101\n[HD]\n102';x.stages.unshift(q);openP(x,1,1)}
function openP(x,k=0,i=0){allStages=true;p=copy(x);setupProfile();windowData.channel='';j=i;step=k;screen='edit';editing=true;draw()}
function endedDesk(){return !!(state.s?.closed||(!state.online&&state.s?.error))}
function go(s){screen=s;draw()}
async function save(quiet=false,purge=null){const invalid=$("main :invalid");if(invalid){if(!quiet)invalid.reportValidity();throw Error(invalid.validationMessage)}syncLineup(p);initRounds(p);for(let s of p.stages)if(s.pool=='!invalid')throw Error(s.name+t(' 的图池有误',' has invalid IDs'));if(!p.name.trim())throw Error(t('先填赛事名称','Enter a tournament name'));let list=db.profiles.slice(),index=list.findIndex(x=>x.id===p.id);if(index<0){list.unshift(copy(p));profilePage=0}else list[index]=copy(p);if(!purge&&JSON.stringify(db.profiles.find(x=>x.id===p.id))===JSON.stringify(p))return;await api('save',{profiles:list,purge});db.profiles=list;if(!quiet)toast(t('已保存','Saved'),'saved')}
async function boot(){db=await api('boot');prefs=await api('preferences');zh=prefs.lang?prefs.lang==='zh':/^zh/i.test(navigator.language);Object.assign(auth,await api('api_credentials'));auth.rememberApi=prefs.rememberApi!==false;auth.hideApi=!!prefs.hideApi;if(prefs.sound===false)prefs.volume=0;auth.nick=db.account||db.nick;auth.autoLogin=!!(db.nick&&prefs.autoLogin);state=db.state;if(state.s&&!endedDesk())screen='live';else if(!unlocked&&!db.account)screen='login';draw();if(screen==='login'&&!window.autoTried&&auth.autoLogin&&db.nick&&!db.account){window.autoTried=true;await signIn()}if(!window.checkedRepos&&!state.s){window.checkedRepos=true;await run(pullOnLaunch)}}
function deletionSettings(){
 let profiles=db.profiles.filter(x=>!x.sample)
 if(!profiles.length)return ''
 return '<details class="delete-area"><summary>'+t('删除赛事','Delete tournament')+'</summary>'+
 profiles.map(x=>line(x.name,deleteButton(x),x.short)).join('')+'</details>'
}
function purgeCheck(){return '<label class="check purge"><input type="checkbox" id="purgeRecords">'+t('同时永久删除关联的比赛记录和日志','Permanently delete match records and logs')+'</label>'}
function deleteButton(profile){
 return B(t('删除赛事','Delete tournament'),()=>{
  let dialog=$('dialog')
  let original=db.profiles.find(item=>item.id===profile.id)
  if(!original)return
  dialog.innerHTML='<h2>'+t('删除赛事？','Delete tournament?')+'</h2><p><b>'+E(original.name)+'</b></p><p>'+
   t('删除赛事设置、图池和场次安排。','Deletes the profile, pools and schedule.')+
   '</p>'+purgeCheck()+'<label class="field">'+t('输入赛事全名以确认','Type the full tournament name to confirm')+'<input id="delete-name" autocomplete="off" spellcheck="false" autofocus></label><footer><button onclick="this.closest(\'dialog\').close()">'+t('取消','Cancel')+'</button><button id="delete-confirm" disabled class="remove">'+t('删除赛事','Delete tournament')+'</button></footer>'
  const input=$('#delete-name'),confirm=$('#delete-confirm')
  input.oninput=()=>confirm.disabled=!input.value||input.value!==original.name
  confirm.onclick=()=>run(async()=>{
   if(!input.value||input.value!==original.name)return
   dialog.close()
   db.profiles=await api('delete_profile',{id:original.id,name:input.value,purge:$("#purgeRecords").checked})
   if(p?.id===original.id){
    p=g=editingGame=null;editing=false;step=j=0;windowData.channel=''
   }
   if(endedDesk())state={}
   go(state.s?'live':'home')
   toast(t('已删除 ','Deleted ')+original.name,'remove')
  })
  dialog.showModal()
 },'delete-profile small')
}
let profilePage=0
function bindProfileOrder(){
 const list=$('.profileList')
 if(!list)return
 const original=[...list.children], profiles=db.profiles.filter(x=>!x.sample)
 const size=5,last=Math.max(0,Math.ceil(original.length/size)-1)
 const pager=$('.profilePager')
 function showPage(page){
  profilePage=Math.min(last,Math.max(0,page))
  ;[...list.children].forEach((node,i)=>node.hidden=Math.floor(i/size)!==profilePage)
  pager.hidden=!last
  pager.querySelector('span').textContent=(profilePage+1)+' / '+(last+1)
  pager.firstElementChild.disabled=!profilePage
  pager.lastElementChild.disabled=profilePage===last
 }
 showPage(profilePage)
 pager.onclick=e=>{
  if(!e.target.matches('button')||list.onpointermove)return
  showPage(profilePage+(e.target===pager.firstElementChild?-1:1))
  popIn(list)
 }
 if(original.length<2)return
 let startPage
 const main=$('main')
 const saveOrder=()=>run(async()=>{
  const sorted=[...list.children].map(el=>profiles[original.indexOf(el)])
  let i=0
  const next=db.profiles.map(x=>x.sample?x:sorted[i++])
  if(next.every((x,j)=>x===db.profiles[j]))return
  try{await api('save',{profiles:next});db.profiles=next;original.splice(0,original.length,...list.children);profiles.splice(0,profiles.length,...sorted)}
  catch(e){list.replaceChildren(...original);showPage(startPage);throw e}
 })
 const move=(item,target,after)=>{
  const tops=original.map(el=>el.offsetTop)
  list.insertBefore(item,after?target.nextSibling:target)
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)return
  original.forEach((el,i)=>{
   const dy=tops[i]-el.offsetTop
   if(dy&&el!==item)el.animate([{transform:'translateY('+dy+'px)'},{transform:'none'}],{duration:170,easing:'ease-out'})
  })
 }
 list.onpointerdown=e=>{
  const grip=e.target.closest('.grip')
  if(!grip||e.button!==0||!e.isPrimary||busy||list.onpointermove)return
  const item=grip.closest('.tournament'),offset=e.clientY-item.getBoundingClientRect().top
  list.setPointerCapture(e.pointerId)
  item.classList.add('sorting')
  startPage=profilePage
  let y=e.clientY, frame,edge=0,until=0
  function update(){
   const bounds=main.getBoundingClientRect()
   const speed=y<bounds.top+32?-9:y>bounds.bottom-32?9:0
   if(speed)main.scrollTop+=speed
   const center=y-offset+item.offsetHeight/2
   const box=list.getBoundingClientRect()
   const dir=y<box.top&&profilePage>0?-1:y>box.bottom&&profilePage<last?1:0
   if(dir!==edge){edge=dir;until=performance.now()+550}
   if(dir&&performance.now()>until){
    const index=dir>0?(profilePage+1)*size:profilePage*size-1
    const target=list.children[index]
    list.insertBefore(item,dir>0?target.nextSibling:target)
    showPage(profilePage+dir)
    until=performance.now()+750
   }
   const others=[...list.children].filter(el=>el!==item&&!el.hidden)
   const pos=list.getBoundingClientRect().top
   const next=others.find(el=>center<pos+el.offsetTop+el.offsetHeight/2)
   if(others.length&&next!==(item.nextElementSibling?.hidden?null:item.nextElementSibling)&&(next||item.nextElementSibling))move(item,next||others.at(-1),!next)
   item.style.transform='translateY('+(y-offset-pos-item.offsetTop)+'px)'
   frame=requestAnimationFrame(update)
  }
  list.onpointermove=ev=>{y=ev.clientY}
  function finish(commit){
   cancelAnimationFrame(frame)
   list.onpointermove=list.onpointerup=list.onlostpointercapture=list.onpointercancel=null
   document.removeEventListener('keydown',cancel,true)
   if(list.hasPointerCapture(e.pointerId))list.releasePointerCapture(e.pointerId)
   item.classList.remove('sorting')
   item.style.transform=''
   if(commit&&list.isConnected&&!busy)saveOrder()
   else {list.replaceChildren(...original);showPage(startPage)}
  }
  function cancel(ev){if(ev.key==='Escape')finish(false)}
  document.addEventListener('keydown',cancel,true)
  list.onpointerup=()=>finish(true)
  list.onpointercancel=list.onlostpointercapture=()=>finish(false)
  update()
 }
}
function home(){
 let create=B(t('＋  创建赛事档案','＋  Create tournament'),()=>openP(fresh()),'primary')
 if(!db.profiles.some(x=>!x.sample)&&!db.games.length)return `<div class="first">
  <svg aria-hidden="true" viewBox="0 0 230 120" width="230" height="120" fill="none" style="color:light-dark(color-mix(in srgb,var(--accent) 78%,white),#fff)">
   <path d="M51 80 Q130 88 179 36" stroke="currentColor" stroke-width="54" stroke-linecap="round"/>
   <path d="M51 80 Q130 88 179 36" stroke="light-dark(color-mix(in srgb,var(--accent) 14%,white),#242331)" stroke-width="49" stroke-linecap="round"/>
   <circle cx="51" cy="80" r="35" stroke="light-dark(color-mix(in srgb,var(--accent) 85%,white),var(--tone))" stroke-width="1.75"/>
   <path d="M160.79 18.15A25.5 25.5 0 1 0 197.9 53.12" stroke="currentColor" stroke-width="2.5"/>
   <circle cx="51" cy="80" r="25.75" fill="var(--accent)" stroke="currentColor" stroke-width="2.5"/>
   <path d="M47 76 L52 71 V89" stroke="var(--on-accent)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
   <path d="M-12 0 0 -12V-5H11V5H0V12Z" transform="translate(179 36) rotate(-45)" fill="light-dark(var(--accent),#fff)"/>
  </svg>${create}</div>`
 return '<div class="between"><h1>'+t('赛事','Tournaments')+'</h1>'+row('<div class="profilePager"><button class="plain small" aria-label="'+t('上一页','Previous page')+'">‹</button><span></span><button class="plain small" aria-label="'+t('下一页','Next page')+'">›</button></div>'+create)+'</div>'+'<div class="profileList">'+db.profiles.filter(x=>!x.sample).map(x=>'<div class="tournament">'+row('<span class="grip" title="'+t('拖动排序','Drag to reorder')+'"><svg width="13" height="13" viewBox="0 0 18 18" aria-hidden="true"><path d="M3 5h12M3 9h12M3 13h12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg></span><div class="avatar">'+E((x.short||x.name).slice(0,4))+'</div><div><h2>'+E(x.name)+'</h2><small>'+x.size+'v'+x.size+' · '+E(x.stages.map(stageLabel).join(' / '))+'</small></div>')+row(B(t('编辑','Edit'),()=>openP(x),'plain small')+B(t('进入 →','Open →'),()=>openP(x,7),'small'))+'</div>').join('')+'</div>'
}
function changeStage(k){j=k;windowData.channel='';draw(true)}
function refresh(){draw(true)}
const windowData={channel:''}
async function start(op,key){
 if(endedDesk()){await api('disconnect');state={}}
 stashRoom()
 if(op!='restore'&&!p.sample)await save(true)

 toast(t('正在准备…','Preparing…'),'progress')
 state=await api(op,{p,j,auth:op=='demo'?{}:auth,channel:op=="live"?currentGame()?.channel:"",key})
 windowData.channel='';toast('','progress');go('live')
}
async function switchControl(key,on){
 if(!on)return run(()=>act('manual',{on:false,auth}))
 // An unrelated pending save or room query must never swallow a local stop.
 try{
  const next=await api('manual',{on:true})
  if(state.key===key&&next.key===key){state=next;update()}
 }catch(e){toast(e.message)}
}
async function act(op,d={}){state=await api(op,d);if(screen!='live')go('live');else update()}
let forceCloseKey=null
function manualTools(){
 const send=(m,confirm=false)=>B('!mp '+m,()=>{
  const issue=()=>act('send',{m:'!mp '+m})
  if(m==='close'&&state.q){
   const key=state.key
   const d=$('dialog')
   modal(t('关闭房间？','Close room?'),t('关闭后无法恢复比赛。','Closing the room will end this match.'),async()=>{
    try{await issue()}catch(e){forceCloseKey=key;throw e}
   })
   if(forceCloseKey===key)d.querySelector('footer').insertAdjacentHTML('beforeend',B(t('强制关闭','Force close'),async()=>{d.close();await act('force_close',{key});forceCloseKey=null},'danger'))
   return
  }
  if(confirm)modal(t('关闭房间？','Close room?'),state.s.channel+'\n'+state.room.slice(9),issue)
  else return issue()
 },m==='close'||m==='abort'?'small danger':'small')
 const group=(label,body)=>'<div class="commandGroup"><strong>'+label+'</strong>'+row(body)+'</div>'
 const maps=['starting','playing','aborting'].includes(state.s.phase)||['playing','starting'].includes(state.s.room_view?.status)?'':B(t('切图','Set map'),manualMap,'small')
 return group(t('比赛','Match'),maps+send('start 5')+send('abort'))+
 group(t('计时','Timer'),send('timer 120')+send('timer 90'))+
 group(t('房间','Room'),send('close',true))
}
async function leaveDesk(){
 await api('disconnect')
 state={};screen=editing&&p?'edit':'home';step=7;await boot();await loadRooms()
}
async function sendRoomText(){
 const input=$('#command'),m=input.value
 if(!m.trim())return
 if(!state.s.manual&&!/^!(?:unpause|mp +(?:settings|listrefs))$/i.test(m.trim())&&/^[!/]/.test(m.trim())){
  toast(t('控房指令请先人工接管','Take over before sending commands'))
  return
 }
 if(m.trim().toLowerCase()==='!unpause'&&!state.canUnpause){
  toast(t('当前没有可提前结束的选手暂停，或正在等待计时确认。','No active player timeout or waiting for timer confirmation.'))
  return
 }
 await act('send',{m})
 if(input.value===m)input.value=''
}
function chatKey(e){
 if(e.key!=='Enter'||e.isComposing||e.keyCode===229||e.repeat)return
 e.preventDefault()
 run(sendRoomText)
}
function roomQueries(){
 return '<div id="roomQueries" hidden>'+
  B('!mp settings',()=>act('send',{m:'!mp settings'}),'small')+
  B('!unpause',()=>act('send',{m:'!unpause'}),'small primary endTimeout')+'</div>'
}
function live(){return '<div class="between">'+row('<span id="connBadge" class="connBadge'+(state.demo?' demo':!state.online?' offline':'')+'">'+E(state.demo?t('离线演练','Rehearsal'):'Bancho IRC')+'</span><b id="roomname">'+E(state.room.slice(9))+'</b><span id="roomNumber"></span>')+'<div class="chatbar"><div id="amend"></div>'+roomQueries()+B('!mp close',()=>modal(t('关闭房间？','Close room?'),state.s.channel,()=>act('close')),'small danger closeMatch')+'<button class="plain small" id="copyMP" hidden onclick="copyMP()">'+t("复制 MP 链接","Copy MP link")+'</button>'+(state.s.phase==='lobby'||state.s.before==='lobby'&&state.s.phase==='paused'?B(t("改时间","Reschedule"),changeTime,"small"):"")+B(t('返回','Back'),leaveDesk,'small leaveDesk')+'</div></div><button id="rejoin" hidden class="primary" onclick="run(()=>act(\'rejoin\'))">'+t('重试原房','Rejoin room')+'</button><div id="stats"><div class="boardTop"></div><div class="liveNotices"><div id="checkIssue" role="alert" hidden></div><div id="timeoutQueue" hidden></div><div class="boardMessages"></div></div><div class="boardBottom"></div></div><div id="actions" class="row wrap"></div><div id="tools"></div><div id="manual" class="row"><input aria-label="IRC" autocomplete="off" onkeydown="chatKey(event)" id="command" class="grow">'+B(t('发送','Send'),sendRoomText,'primary')+'</div><div class="logs" role="log" aria-live="off"></div>'}
const readAborts=new Set()
let alerted='',lastLog='',lastControl=''
function showRoster(){
 const d=$('dialog'),s=state.s
 async function change(op,data){
  try{
   await act(op,data)
   showRoster()
  }catch(e){$('#roster-error').textContent=e.message}
 }
 const roster=state.roster.map(v=>{
  const missing=s.queue.filter(job=>job.uid===v.uid).map(job=>job.key)
  const status=[v.checking?t('核对身份中','Checking identity'):v.here?t('在场','Here'):t('未在场','Away'),typeof v.uid==='number'?'UID #'+v.uid:'',missing.length?t('待补 ','Make-ups: ')+missing.join(' · '):''].filter(Boolean).join(' · ')
  return line(v.name,B(t('移除','Remove'),()=>{
   d.close()
   modal(t('移除 ','Remove ')+v.name+'?',t('保留已有成绩，取消其待补图。不会踢出房间。','The player stays in the lobby and keeps their scores.\nPending make-ups will be cancelled.'),async()=>{
    await act('roster',{action:'remove',value:v.key})
    showRoster()
   })
  },'plain small delete-game'),status)
 }).join('')
 const add={who:''}
 d.innerHTML='<div class="roster-box"><h2>'+t('本场名单','Lobby roster')+'</h2>'+
 (s.makeup?'':line(t('允许临时加入','Allow walk-ins'),B(s.walkins?t('已开启','On'):t('已关闭','Off'),()=>change('walkins',{on:!s.walkins}),s.walkins?'active small':'small'))) +
 '<div class="roster-scroll">'+roster+'</div>'+
 row(field(add,'who',t('游戏名或 UID','Username or UID'),'text')+B(t('添加并邀请','Add & invite'),()=>change('roster',{action:'add',value:add.who}),'small primary'),'roster-new')+'<small>'+E(numericHint())+'</small>'+
 '<div id="roster-error" role="alert"></div><footer>'+B(t('完成','Done'),()=>d.close())+'</footer></div>'
 if(!d.open)d.showModal()
}
function alignDialog(){
 const d=$('dialog'),s=state.s,from=s.results.length,N=state.order.length,max=N*state.passes
 const map=i=>'Run '+(1+Math.floor(i/N))+' · '+state.order[i%N]
 const values=Array.from({length:max-from+1},(_,j)=>j+from)
 d.innerHTML='<h2>'+t('校准资格赛进度','Sync qualifier progress')+'</h2><label class="field">'+t('房间最后打完的图','Last completed map')+
 '<select id="align-count">'+values.map(i=>'<option value="'+i+'">'+(i?E(map(i-1)):t('还未开打','None'))+'</option>').join('')+'</select></label><div id="missed"></div><p id="next-map"></p><footer>'+
 B(t('取消','Cancel'),()=>d.close())+
 B(t('确认进度','Confirm'),async()=>{
  const count=+sel.value
  const missed=Array.from(d.querySelectorAll('fieldset')).map(el=>Array.from(el.querySelectorAll('input:checked')).map(x=>x.value))
  d.close()
  await act('align',{from,count,missed})
  toast(t('已校准，确认后可恢复自动','Synced · Resume when ready'))
 },'primary confirm-align')+'</footer>'
 const sel=$('#align-count')
 sel.onchange=()=>{
  const n=+sel.value
  $('#next-map').textContent=n===max?t('常规图已全部完成','All regular maps complete'):t('恢复后下一张：','Next on resume: ')+map(n)
  $('#missed').innerHTML=n===from?'':'<p>'+t('仅勾选需要补图的选手。\n漏记的成绩仍可在原房间记录中查看。','Select only players who need a make-up.\nCheck MP history for missing scores.')+'</p><div class="roster-scroll">'+
   values.filter(i=>i<n).map(i=>'<fieldset><legend>'+E(map(i))+'</legend>'+state.roster.map(v=>'<label class="check"><input type="checkbox" value="'+E(v.key)+'">'+E(v.name)+'</label>').join('')+'</fieldset>').join('')+'</div>'
 }
 sel.onchange()
 d.showModal()
}
function teamTimeoutDialog(){
 const d=$('dialog'), options=state.teamTimeout, room=state.key, manual=!!state.s.manual
 if(!options)return
 const choose=team=>{
  const name=state.labels[team], seconds=options.seconds
  d.close()
  modal(t('确认使用暂停？','Use team timeout?'),name+' · '+seconds+t(' 秒','s')+'\n'+
   t('本场剩余次数','Timeouts left')+' '+options[team].remaining+' → '+(options[team].remaining-1)+
   (manual?t('\n继续人工接管。','\nManual control stays on.'):t('\n暂停结束后将重新检查开赛条件。','\nAutoRef will recheck the lineup after the timeout.')),
   ()=>act('team_timeout',{team,options,room,manual}))
 }
 d.innerHTML='<h2>'+t('代队伍申请暂停','Use team timeout')+'</h2><div class="teamTimeoutList">'+['red','blue'].map(team=>{
  const info=options[team]
  const reason=!info.remaining?t('次数用尽','None left'):t('本图已达上限','Map limit reached')
  return '<div><strong class="'+team+'">'+E(state.labels[team])+'</strong><span>'+t('剩余 ','Left ')+info.remaining+'</span>'+
   (info.allowed?B(options.seconds+t(' 秒','s'),()=>choose(team),'small'):'<small>'+reason+'</small>')+'</div>'
 }).join('')+'</div><footer>'+B(t('取消','Cancel'),()=>d.close())+'</footer>'
 d.showModal()
}
function teamTimeoutButton(){
 return B(t('代队伍暂停','Team timeout'),teamTimeoutDialog,'small')
}
function qualControls(){
 const s=state.s
 if(!state.q||s.phase==='done')return ''
 const phase=s.call&&s.phase==='paused'?s.before:s.phase
 let html=B(t('管理名单','Roster')+' · '+(s.slots||[]).length+' / '+state.capacity,showRoster,'small roster-button')
 if(!s.makeup&&s.manual&&!['starting','playing'].includes(s.room_view?.status)&&!['starting','playing'].includes(s.phase))
  html+=B(t('校准进度','Sync progress'),alignDialog,'small sync-progress')
 if(!s.makeup&&!s.manual&&['lobby','ready'].includes(phase))
  html+=state.checking?badge(t('正在核对名单','Checking roster')):B(t('缺员开赛','Start short-handed'),absenceDialog,'small short-start')
 return html
}
function decisionLabel(a){
 return ['ban','protect','pick'].includes(a.kind)?a.detail:({
  score:t('结算','Result')+' '+a.detail,transfer:t('超时转交','Turn passed after timeout'),
  choice:t('顺序决定','Order selection'),roll:t('掷点','Roll'),late:t('迟到判定','Late ruling'),timeout:t('暂停','Timeout')
 })[a.kind]
}
async function requestUndo(){
 if(!state.s.manual)await act('manual',{on:true})
 let list=state.undo||[]
 if(!list.length)return toast(t('当前没有可撤销的操作','No action to undo'))
 let d=$('dialog')
 d.innerHTML='<h2>'+t('撤销操作','Undo action')+'</h2><select id="undo-choice" aria-label="Undo">'+list.map((a,i)=>'<option value="'+i+'">'+E(decisionLabel(a))+'</option>').join('')+'</select><p id="undo-note"></p><footer>'+
 B(t('取消','Cancel'),()=>d.close())+B(t('确认撤销','Confirm undo'),async()=>{
   const id=list[+sel.value].id
   d.close()
   await act('undo',{id})
   toast(t('已撤销，仍由裁判接管','Undone · Manual control'))
 },'primary confirm-undo')+'</footer>'
 const sel=$('#undo-choice')
 sel.onchange=()=>{
  const i=+sel.value
  $('#undo-note').textContent=(i?t('同时撤销之后的 '+i+' 步。','Also undoes the following '+i+' actions. '):'')+
  (list[i].kind==='score'&&list[i].detail?t('恢复自动后将重新准备这张图。','Resuming will reload this map. '):'')+
  t('撤销结果将发到房间。','The undo will be announced in the lobby.')
 }
 sel.onchange()
 d.showModal()
}
let activeClock=null
function paintClock(){
 if(!activeClock||screen!=='live'||activeClock.key!==state.key)return
 const node=$('#stats .clock')
 if(!node)return
 const seconds=Math.max(0,Math.ceil((activeClock.end-performance.now())/1000))
 const text=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
 if(node.textContent!==text)node.textContent=text
}
setInterval(paintClock,100)
document.addEventListener('visibilitychange',paintClock)
function roomSeats(slots,size){
 const n=Math.max(1,Math.min(8,Number(size)||4))
 const preparing=state.s.phase==='ready'&& !['playing','starting','finished'].includes(state.s.room_view?.status)
 const byNumber=new Map(slots.map(v=>[Number(v.slot),v]))
 const last=Math.max(n*2,...slots.map(v=>Number(v.slot)||0))
 function cell(i){
  const v=byNumber.get(i),num='<small class="slotNum">'+i+'</small>'
  if(!v)return '<div class="slot vacant">'+num+'<span>—</span></div>'
  const side=v.team==='red'?'red':v.team==='blue'?'blue':''
  const color=side==='red'?t('红','Red'):side==='blue'?t('蓝','Blue'):''
  const score=v.score==null?'':v.score.toLocaleString()
  const label=[i,color,v.name,score||(preparing?(v.ready?t('已准备','Ready'):t('未准备','Not ready')):'')].filter(Boolean).join(' · ')
  return '<div class="slot seat '+side+'" title="'+E(label)+'" aria-label="'+E(label)+'">'+num+'<span>'+E(v.name)+'</span>'+(score?'<small class="seatScore">'+E(score)+'</small>':preparing?(v.ready?'<b class="slotReady">✓</b>':'<b class="slotPending" aria-hidden="true">'+t('未准备','Not ready')+'</b>'):'')+'</div>'
 }
 const cols=n===1?1:2
 const group=(start,count,c=cols)=>'<div class="slotGroup" style="--cols:'+c+'">'+Array.from({length:count},(_,i)=>cell(start+i)).join('')+'</div>'
 let html='<div class="seatGrid">'+group(1,n)+group(n+1,n)+'</div>'
 for(let start=n*2+1;start<=last;start+=8)html+=group(start,Math.min(8,17-start),4)
 return '<div class="seating">'+html+'</div>'
}
const modClass=code=>{const m=String(code||'').slice(0,2).toUpperCase();return ['NM','HD','HR','DT','FM','TB'].includes(m)?'mod-'+m:''}
// Keep adjacent pools together without reordering custom runs.
function mapGroups(codes,progress){
 const sets=[]
 codes.forEach((code,k)=>{
  const mod=modClass(code)
  if(sets.at(-1)?.mod!==mod)sets.push({mod,items:[]})
  const status=progress?.(k)||''
  const attr=status==='now'?' aria-current="step"':status==='played'?' aria-label="'+E(code+t(' 已完成',' completed'))+'"':''
  sets.at(-1).items.push('<span class="map '+mod+' '+status+'"'+attr+'>'+E(code)+'</span>')
 })
 return sets.map(set=>'<span class="mapSet">'+set.items.join('')+'</span>').join('')
}
function update(){
 if(!state.s||screen!='live')return
 let {s,labels,left,online,demo,logs}=state
 let room=s.room_view||{}
 const conn=$('#connBadge')
 if(conn){
  conn.className='connBadge'+(demo?' demo':!online?' offline':'')
  conn.textContent=demo?t('离线演练','Rehearsal'):!online?t('未连接','Offline'):'Bancho IRC'
 }
 const issue=$('#checkIssue')
 const canCheck=online&&!state.q&&s.phase==='ready'&&!s.manual&&!s.call&&!s.closed&&!s.closing&&!s.readonly
 const late=canCheck&&s.ready_issue
 const details=canCheck?deskText(s.check_error):''
 const signature=JSON.stringify([state.key,zh,late,details,state.teamTimeout,state.rechecking])
 if(issue.dataset.detail!==signature){
  issue.dataset.detail=signature
  issue.hidden=!late&&!details
  let parts=[]
  if(late){
   const tag=state.key+'|'+s.attempt+'|'+s.key+'|'+JSON.stringify(s.counts)
   if(issue.dataset.rang!==tag){issue.dataset.rang=tag;ring()}
   for(const side of ['red','blue'])if(late[side])parts.push(labels[side]+' '+String(late[side]).replace(/^(\d+)\/(\d+)$/,'$1 / $2'))
   const kinds={unknown:t('名单外','Not on roster'),colour:t('队色错误','Wrong team colour'),slot:t('站位错误','Wrong slot'),missing:t('缺图','Missing map'),unready:t('未准备','Not ready')}
   for(const [k,name] of Object.entries(kinds))if(late[k])parts.push(name+' · '+late[k].join(', '))
   if(late.incomplete)parts.push(t('未收到完整的房间信息','Incomplete lobby response'))
  }
  if(details)parts.push(details)
  if(late&&!parts.length)parts.push(t('请核对阵容与 Mod','Check the lineup and mods'))
  const check=state.rechecking?'<button class="small" disabled>'+t('核对中…','Checking…')+'</button>':B(t('重新核对','Recheck'),()=>act('recheck'),'small primary')
  issue.innerHTML=issue.hidden?'':'<div>'+(late?'<b>'+t('准备时间已到','Ready time expired')+'</b>':'')+'<span>'+E(parts.join(' / '))+'</span></div>'+check+(state.teamTimeout?teamTimeoutButton():'')+B(t('人工接管','Take over'),()=>act('manual',{on:true,auth}),'small')
 }
 $('#rejoin').hidden=!!(online||demo||s.closed||!s.error||!s.channel||s.storage)
 const available=online&&!s.closed&&!s.closing
 const roomStatus=({waiting:t('等待准备','Waiting'),ready:t('已准备','Ready'),starting:t('开赛倒计时','Starting'),playing:t('比赛中','Playing'),finished:t('本图结束','Map finished'),aborted:t('本图已中止','Aborted'),closed:t('房间已关闭','Room closed')})[room.status]
 const phase=({lobby:t('等候入场','Waiting for players'),roll:t('掷点','Roll'),choice:t('决定顺序','Order selection'),draft:t('禁选','Draft'),ready:t('准备','Preparing'),starting:t('即将开始','Starting'),playing:t('比赛中','Playing'),settle:t('等待结算','Waiting for scores'),paused:t('已暂停','Paused'),review:t('待裁判核实','Referee review'),aborting:t('正在中止','Aborting'),done:t('比赛结束','Match complete')})[s.phase]||s.phase
 const status=s.closed?t('房间已关闭','Room closed'):s.closing?t('正在确认关房','Confirming closure'):!online?t('未连接','Offline'):roomStatus||phase
 const shown=room.name||state.room.slice(9)
 if($('#roomname').textContent!==shown)$('#roomname').textContent=shown
 $('#roomname').title=shown
 const channel=s.channel||''
 if($('#roomNumber').textContent!==channel)$('#roomNumber').textContent=channel
 if(available&&state.clockNow){
  const end=room.until>state.clockNow?room.until:s.deadline
  left=Math.ceil(Math.max(0,(end||0)-state.clockNow))
  activeClock={key:state.key,end:performance.now()+Math.max(0,(end||0)-state.clockNow)*1000}
 }
 const queueText=(s.extra_time||[]).map(([team,sec],i)=>labels[team]+' · '+(i===0&&s.break_pending?t('正在确认','Confirming'):t('待执行','Queued'))+' '+sec+'s')
 const breaksText=[s.extra_active?labels[s.extra_active]+t(' · 暂停中',' · Timeout'):'',...queueText,deskText(s.break_issue)?.replace(/^([^/]+) \/ [A-Za-z].*$/,'$1')].filter(Boolean).join(' / ')
 const breaksBox=$('#timeoutQueue')
 if(breaksBox&&breaksBox.dataset.msg!==breaksText){
  breaksBox.dataset.msg=breaksText;breaksBox.hidden=!breaksText
  breaksBox.innerHTML='<span>'+E(breaksText)+'</span>'+(s.break_issue?B(t('已执行','Served'),()=>act('break_resolve',{decision:'served'}),'small')+B(t('重新排队','Requeue'),()=>act('break_resolve',{decision:'retry'}),'small'):'')
 }
 if(!available)left=0
 const phaseTone=!online||s.phase==='aborting'?'phase-danger':s.phase==='playing'||room.status==='playing'?'phase-play':['draft','roll','choice'].includes(s.phase)?'phase-draft':['paused','review'].includes(s.phase)?'phase-warn':['ready','starting'].includes(s.phase)?'phase-active':''
 const alertMsg=s.closed?'':deskText(s.error||s.call||room.failure||s.reason||'')
 const mapCode=room.map?(room.code||'Map'):(s.key&&s.phase!='draft'?s.key:'')
 const mapBadge=mapCode?'<span title="'+E(room.map||'')+'" class="hudPill mapPill '+modClass(mapCode)+'"><strong>'+E(mapCode)+'</strong>'+(room.map&& !room.code?'<em>'+E(room.map)+'</em>':'')+'</span>':''
 const metaPills=[
  '<span class="hudPill '+phaseTone+'">'+E(status)+'</span>',
  available&&roomStatus&&roomStatus!==phase?'<span class="hudPill muted">'+E(t('流程 · ','Flow · ')+phase)+'</span>':'',
  s.manual?'<span class="hudPill manualPill">'+E(t('人工接管','Manual'))+'</span>':'',
  s.phase==='draft'&&!s.manual&&!roomStatus?'':mapBadge,
  room.host?'<span class="hudPill muted hostLabel" title="'+E(room.host)+'">'+E('Host · '+room.host)+'</span>':''
 ].join('')
 const clock=left?'<b class="clock">'+Math.floor(left/60)+':'+String(left%60).padStart(2,'0')+'</b>':''
 const teamSide=team=>'<div class="teamSide '+team+'"><i class="teamDot" aria-hidden="true"></i><span title="'+E(labels[team])+'">'+E(labels[team])+'</span></div>'
 let top='',messages='',bottom=''
 if(!state.q){
  const score='<div class="score">'+teamSide('red')+'<div class="scoreCenter"><b>'+s.wins.red+' – '+s.wins.blue+'</b></div>'+teamSide('blue')+'</div>'
  const time='<div class="matchTime">'+(state.bo?'<span>BO'+state.bo+'</span>':'')+clock+'</div>'
  top='<div class="matchSummary"><div class="hudMeta">'+metaPills+'</div>'+score+time+'</div>'
  messages=alertMsg?'<div class="hudAlert" role="alert">'+E(alertMsg)+'</div>':''
 }
 if(available&&(s.phase=='draft'||s.manual&&s.before=='draft'&&s.phase=='paused')){
  const actText=({pick:'Pick',ban:'Ban',protect:'Protect'})[s.action]
  const pool=mapGroups(state.legal)
  top+='<div class="note draftPanel"><b class="turnTag '+E(s.turn||'')+'">'+E(labels[s.turn])+' · '+E(actText)+'</b><div class="steps mapGroups">'+pool+'</div></div>'
 }
 if(!state.q&&available&&['roll','choice'].includes(s.phase)){
  top+='<div class="steps rollStrip">'+['red','blue'].map(team=>'<span class="seat '+team+'">'+E(labels[team])+' · Roll '+E(s.rolls?.[team]??'—')+'</span>').join('')+'</div>'
 }
 let slots=(s.slots||[]).slice().sort((a,b)=>a.slot-b.slot)
 if(!state.q&&available&&slots.length)bottom=roomSeats(slots,state.minimum)
 if(state.q)({top,messages,bottom}=qualifierBoard(phase,left,slots))
 // The live clock also ticks between server snapshots. Compare the board independently.
 const frame=JSON.stringify([top.replace(/<b class="clock">[0-9:]+<\/b>/,'<b class="clock"></b>'),messages,bottom])
 if(prev!==frame){
  const board=prev?captureParts($('#stats'),'.slot,.qalert,.qline,.qjobs,.turnTag',el=>el.classList[0]+':'+(el.querySelector('.slotNum,strong')?.textContent||el.textContent)):null
  const old=$('#stats .score b')?.textContent, turn=$('#stats .turnTag')?.textContent
  $('#stats .boardTop').innerHTML=top
  const notices=$('#stats .boardMessages')
  if(notices.dataset.content!==messages){
   notices.innerHTML=messages
   notices.dataset.content=messages
  }
  $('#stats .boardBottom').innerHTML=bottom
  animateParts(board)
  if(old&&old!==$('#stats .score b')?.textContent)popIn($('#stats .score b'))
  if(turn!==$('#stats .turnTag')?.textContent)playMotion($('#stats .turnTag'),[{opacity:.45},{opacity:1}],140)
  prev=frame
 }else if(left){
  const node=$('#stats .clock'),value=Math.floor(left/60)+':'+String(left%60).padStart(2,'0')
  if(node&&node.textContent!==value)node.textContent=value
 }
 let k=JSON.stringify([state.key,!!s.readonly,!!s.resume_requested,issue.hidden,state.teamTimeout,state.protectForm,s.resume_requested,s.step,s.turn,s.action,s.ref_order,room.status,!!(auth.client&&auth.secret),s.phase,s.manual,s.call,s.paused_by,online,s.closing,s.closed,s.key,zh,state.undo?.[0]?.id,s.before,state.checking,state.roster?.length,s.makeup?.uid,s.slots?.length,s.storage,s.readonly,state.scan?.state,s.conflict,s.needs_sync,state.missing?.length,s.aborted])
 if(k!=lastControl||!$('#actions').innerHTML){
 const controls=captureParts($('main'),'#actions button,#tools button,#amend button,#roomQueries button,.closeMatch,.leaveDesk')
 const previousProtect=$('#actions .protectPanel')?.pending
 lastControl=k
 let cmd=(a,b,x,c='small')=>B(t(a,b),()=>act(x),c)
 const latest=state.undo?.[0]
 const undoButton=latest?B('↶ '+t('撤销 ','Undo ')+decisionLabel(latest),requestUndo,'small undo-action'):''
 $('#actions').innerHTML=s.phase==='done'&&!s.manual?'':state.q?row(qualifierActions(available,undoButton),'gap'):available?row(qualControls()+undoButton+(demo&&!s.manual&&!s.call&&s.phase!='done'?cmd('下一步 →','Step →','step','primary')+(s.phase=='starting'?cmd('模拟掉线','Simulate DC','dc'):''):'')+(!s.manual?(s.call?cmd('处理完成，继续比赛','Resolved · Continue','release','primary small'):s.phase=='paused'?(s.paused_by=='tech'?cmd('结束技术暂停','End technical pause','tech','primary'):cmd('裁判恢复','Continue','release')):['lobby','draft','choice','roll','ready','settle'].includes(s.phase)?cmd('技术暂停','Technical pause','tech'):'')+cmd('补邀缺席选手','Invite absent players','reinvite')+(s.phase=='lobby'?cmd('核对开赛','Begin','begin'):'')+(s.phase=='review'?cmd('重打','Replay','replay')+(state.q?cmd('批准补图','Make-up','makeup'):''):''):''),'gap'):''
 if(available&&state.teamTimeout&&issue.hidden)$('#actions').insertAdjacentHTML('beforeend',teamTimeoutButton())
 if(available&&s.ref_order&&s.phase==='choice'&&!s.manual){
 const v={pick:'red',ban:'blue'}
 $('#actions').innerHTML=row(field(v,'pick','First Pick',labels)+field(v,'ban','First Ban',labels)+B(t('确认先手','Confirm order'),()=>act('order_entry',v),'primary'),'refOrder')
 }
 if(available&&state.protectForm){
  const f=state.protectForm,key=JSON.stringify([state.key,f.step,f.ready])
  const saved=!!f.entries.red
  const formKey=JSON.stringify([state.key,s.channel,f.step,f.tokens,f.legal,f.entries])
  const pending=previousProtect?.key===formKey?previousProtect:null
  const sides=['red','blue'],entries=pending?.entries||Object.fromEntries(sides.map(side=>[side,[...(f.entries[side]||[])]]))
  const count=side=>f.tokens.filter(([team,skip])=>team===side&&!skip).length
  let active=pending?.active||(count('red')?'red':'blue')
  const panel=document.createElement('div')
  panel.className='protectPanel'
  panel.innerHTML='<div class="protectPanelHead"><div class="protectPanelLeft"><strong>Protect</strong>'+sides.map(side=>
   '<button type="button" class="pcTeam '+side+'" data-inline-team="'+side+'"><span>'+E(labels[side])+'</span><b></b></button>'
  ).join('')+'<span class="protectStatus">'+E(f.ready?t('BP 顺序已确定','BP order confirmed'):t('待 BP 顺序确定后公布','Publish once BP order is set'))+'</span></div><button type="button" class="primary small" id="inlineProtectSubmit">'+E(saved?t('更新 Protect','Update Protect'):t('确认 Protect','Confirm Protect'))+'</button></div><div class="protectMapStrip">'+f.legal.map(code=>'<button type="button" class="pmChip '+modClass(code)+'" data-inline-map="'+E(code)+'">'+E(code)+'</button>').join('')+'</div>'
  $('#actions').append(panel)
  const submit=panel.querySelector('#inlineProtectSubmit')
  const syncInline=()=>{
   panel.pending={key:formKey,entries,active}
   for(const side of sides){
    const btn=panel.querySelector('[data-inline-team="'+side+'"]'),list=entries[side],n=count(side)
    btn.querySelector('b').textContent=n?list.join(' · ')||(n===1?'—':'0 / '+n):'Skip'
    btn.setAttribute('aria-pressed',String(side===active))
    btn.disabled=!n
    btn.onclick=()=>{active=side;syncInline()}
   }
   const list=entries[active],other=active==='red'?'blue':'red',n=count(active)
   for(const b of panel.querySelectorAll('[data-inline-map]')){
    const code=b.dataset.inlineMap,selected=list.includes(code)
    b.dataset.owner=sides.find(side=>entries[side].includes(code))||''
    b.setAttribute('aria-pressed',String(selected))
    b.disabled=!n||!f.legal.includes(code)||entries[other].includes(code)||(!selected&&n>1&&list.length>=n)
    b.onclick=()=>{
     if(selected)list.splice(list.indexOf(code),1)
     else{
      if(n===1)list.splice(0,1,code)
      else list.push(code)
      if(list.length===n&&entries[other].length<count(other))active=other
     }
     syncInline()
    }
   }
   submit.disabled=sides.some(side=>entries[side].length!==count(side))
  }
  submit.onclick=()=>run(async()=>{
   if(!panel.isConnected||state.protectForm?.step!==f.step)return
   submit.disabled=true
   try{await act('protect_entry',{step:f.step,entries})}finally{if(panel.isConnected)syncInline()}
  })
  syncInline()
  if(!saved&&!protectAlerts.has(key)){
   protectAlerts.add(key);ring()
   toast(f.ready?t('BP 顺序已确定，请确认双方 Protect','Order set. Confirm both Protects.'):t('请录入双方 Protect','Enter both teams’ Protects'),'protect')
  }
 }
 if($('dialog').open&&$('dialog').classList.contains('protectWindow'))refreshProtect?.()
 $('#amend').innerHTML=s.manual&&!state.q&&!s.readonly&&!s.closed?B(t('校对进度','Review progress'),reviewMatch,'primary small'):''
 $('#roomQueries').hidden=!available||!!s.readonly
 $('#roomQueries .endTimeout').hidden=!state.canUnpause
 $('#tools').innerHTML=available&&s.manual&&!s.readonly?manualTools():''
 $('#manual').style.display=available&&!s.readonly?'flex':'none'
 $('#command').placeholder=s.manual?t('发送聊天或 !mp 指令','Chat or !mp command'):t('以裁判身份发送聊天消息','Chat as referee')
 $('#amend').hidden=!available
 $('.closeMatch').hidden=!available||s.phase!=='done'||!!s.readonly
 $('.leaveDesk').hidden=!endedDesk()&&s.phase!=='done'
 animateParts(controls)
 }
 const takeOver=$('header .danger')
 if(takeOver){
  const blocked=s.readonly||s.closing||s.storage||!online
  takeOver.hidden=!!s.closed
  takeOver.disabled=!!(s.manual&&blocked&&!s.resume_requested)
  takeOver.classList.toggle('isManual',!!s.manual)
  takeOver.textContent=takeOver.disabled?t('人工模式','Manual mode'):s.resume_requested?t('正在同步 · 取消','Syncing · Cancel'):s.manual?t('恢复自动','Resume auto-ref'):t('人工接管','Take over')
  takeOver.onclick=()=>switchControl(state.key,!s.manual)

 }
 drawChat(logs,s)
 if(s.closed){
  if(alerted!==state.key+'closed'){
   alerted=state.key+'closed'
   if($('dialog').open)$('dialog').close()
   toast(t('房间已关闭','Room closed'),'room-'+state.key)
  }
  return
 }
 if(available&&!$('dialog').open){
  if(state.finishAlert){
   const [at,map,detail]=state.finishAlert,id=JSON.stringify([state.key,'finish',at,map])
   if(!readAborts.has(id)){
    readAborts.add(id)
    ring();modal(map+t(' · 未收到结束回执',' · Missing match finish'),deskText(detail).replace('未收到完整房间信息，请检查 IRC 连接和 MP 记录。','房间信息不完整。\n请检查 IRC 连接和 MP 记录。'));return
   }
  }
  const requests=(state.abortRequests||[]).filter(([at,name])=>state.clockNow-at<45&&!readAborts.has(JSON.stringify([state.key,at,name])))
  if(requests.length){
   requests.forEach(([at,name])=>readAborts.add(JSON.stringify([state.key,at,name])))
   ring();modal(t('玩家请求 !mp abort','Player requested !mp abort'),requests.map(([,name,map])=>[name,map].filter(Boolean).join(' · ')).join('\n'));return
  }
 }
 if((s.phase!=='done'||!available||s.manual)&&$('dialog').dataset.done==='yes'){$('dialog').close();delete $('dialog').dataset.done}
 if(state.q){
  alertQualifier()
  if(s.phase!=='done')return
 }
 const reason=!state.q&&!s.resume_requested&&(!s.unbound_play||s.unbound_play.requested)&&(s.handoff_error||((s.phase==='review'||s.pending_review_change)&&s.reason))
 if(reason&&available){
  const key=state.key+'|'+s.attempt+'|'+reason
  if(alerted!==key&&!$('dialog').open){
   alerted=key;ring()
   const canReview=!state.q&&!s.readonly&&!s.closed
   modal(t('需要核对','Review needed')+' · '+(s.key||s.channel||''),reviewMessage(reason,s.key)+(s.check_error?'\n'+deskText(s.check_error):''),canReview?async()=>{if(!state.s.manual)await act('manual',{on:true,auth});reviewMatch()}:null)
  }
  return
 }
 let alertKey=state.key+(s.call||s.phase)
 if(alerted!==alertKey&&!$('dialog').open){
  alerted=alertKey
  if(s.phase==='done'&&available&&!s.manual){
   const d=$('dialog')
   d.dataset.done='yes'
   d.addEventListener('close',()=>delete d.dataset.done,{once:true})
   const winner=state.q?'':labels[s.winner||(s.wins.red>s.wins.blue?'red':'blue')]
   let summary=state.q?t('资格赛已结束。','Qualifiers complete.'):s.tb_show?t('表演赛已结束。','TB Show complete.'):winner+t(' 获胜',' wins')+' · '+s.wins.red+' – '+s.wins.blue
   if(s.close_at)summary+='\n'+(s.show_offer?t('双方均输入 !tb 即可开始 TB Show。\n否则，倒计时结束后房间将自动关闭。','Both teams can type !tb to start a TB Show.\nOtherwise, the room closes when time runs out.'):t('倒计时结束后自动关房。','The room closes when the timer ends.'))
   d.innerHTML='<h2>'+t('比赛结束','Match complete')+'</h2><p>'+E(summary)+'</p><footer>'+B(t('确认','OK'),()=>d.close(),'primary')+'</footer>'
   d.showModal()
  }else if(s.call){
   ring()
   const dc=s.dc_detail===s.call
   modal(dc?t('玩家掉线','Player Disconnected'):t('需要裁判','Referee requested'),dc?disconnectMessage(deskText(s.call)):deskText(s.call))
   if(available&&state.teamTimeout&&!dc){
    const footer=$('dialog footer')
    footer.classList.add('teamTimeoutActions')
    footer.insertAdjacentHTML('beforeend',B(t('代队伍暂停','Team timeout'),teamTimeoutDialog,'primary'))
   }
  }
 }
}
window.addEventListener('pywebviewready',async()=>{await run(boot);setInterval(pollRooms,400);if(db?.startup)startupDialogs()})


function mpLink(){
 const m=/^#mp_(\d+)$/i.exec(state.s?.channel)
 return m?'https://osu.ppy.sh/mp/'+m[1]:''
}
async function copyMP(){
 const url=mpLink()
 if(!url)return
 try{await navigator.clipboard.writeText(url)}
 catch{
  const box=document.createElement('textarea')
  box.value=url;box.style.cssText='position:fixed;left:-9999px'
  document.body.append(box);box.select()
  let ok=false
  try{ok=document.execCommand('copy')}finally{box.remove()}
  if(!ok)return modal(t('MP 链接','MP link'),url)
 }
 toast(t('已复制 MP 链接','MP link copied'),'copy')
}
function linkedText(text){
 let html='',offset=0
 for(const match of text.matchAll(/https?:\/\/[^\s<>"‘’“”，。！？、）]+/ig)){
  let url=match[0].replace(/[.,;!?\]}]+$/g,'')
  while(url.endsWith(')')&&url.split(')').length>url.split('(').length)url=url.slice(0,-1)
  try{let u=new URL(url);if(u.username||u.password||url.includes('\\'))continue}catch{continue}
  html+=E(text.slice(offset,match.index))+'<a href="'+E(url)+'">'+E(url)+'</a>'
  offset=match.index+url.length
 }
 return html+E(text.slice(offset))
}
function drawChat(logs,s){

 const box=$('.logs'),refs=new Set(state.refs||[])
 $('#copyMP').hidden=!mpLink()
 box.onclick=e=>{
  const a=e.target.closest('a')
  if(!a)return
  e.preventDefault()
  api('link',{url:a.getAttribute('href')}).then(ok=>{if(!ok)toast(t('无法打开链接','Cannot open link'))}).catch(err=>toast(err.message))
 }
 box.onauxclick=e=>e.preventDefault()
 const sig=JSON.stringify([logs,state.refs,state.refname,zh])
 if(sig===lastLog&&box.childElementCount)return
 lastLog=sig
 const follow=box.scrollHeight-box.scrollTop-box.clientHeight<48
 const rows=logs.map(([tm,n,m])=>{
  const key=n.trim().toLowerCase().replaceAll(' ','_')
  const role=key==='banchobot'?'server':n==='→'?'auto':n==='↗'||refs.has(key)?'ref':n.startsWith('@')||n==='•'||n==='!'?'system':'player'
  const name=n==='→'?'AutoRef':n==='↗'?state.refname||t('我','Me'):n
  return '<div class="chat-'+role+'"><time>'+E(tm)+'</time><b>'+E(name)+(role==='ref'?'<small>'+t('裁判','REF')+'</small>':'')+'</b><span>'+linkedText(role==='system'?deskText(m):m)+'</span></div>'
 })
 const top=box.scrollTop
 if(box.lastChild&&rows.length&&box.lastChild.dataset.tm!==logs.at(-1)[0]&&box.children.length===120&&rows.length===120){
  const anchor=Array.from(box.children).find(el=>el.offsetTop>=box.scrollTop+box.offsetTop)
  if(anchor&&!follow)box._anchor=[anchor.outerHTML,anchor.offsetTop-top]
 }
 const freshChat=follow&&box.childElementCount>0&&box.lastChild.dataset.tm!==logs.at(-1)?.[0]
 const template=document.createElement('template')
 template.innerHTML=rows.join('')
 Array.from(template.content.children).forEach((el,i)=>{
  el.dataset.tm=logs[i][0]
  const old=box.children[i]
  if(!old)box.append(el)
  else if(!old.isEqualNode(el))old.replaceWith(el)
 })
 while(box.children.length>rows.length)box.lastChild.remove()
 if(freshChat)playMotion(box.lastElementChild,[{opacity:.25},{opacity:1}],120)
 if(follow)box.scrollTop=box.scrollHeight
 else if(box._anchor){
  const anchor=Array.from(box.children).find(el=>el.outerHTML===box._anchor[0])
  if(anchor)box.scrollTop=anchor.offsetTop-box._anchor[1]
 }
 box._anchor=null
}
function nextSlot(){
 const d=new Date()
 d.setMinutes(d.getMinutes()<30?30:60,0,0)
 const stamp=new Date(+d-d.getTimezoneOffset()*60000).toISOString()
 return {date:stamp.slice(0,10),time:stamp.slice(11,16),tz:db.tz}
}
function changeTime(){
 const v=nextSlot(),d=$('dialog')
 d.innerHTML='<h2>'+t('调整开赛时间','Reschedule')+'</h2>'+row(field(v,'date',t('日期','Date'),'date')+field(v,'time',t('时间','Time'),'time')+field(v,'tz',t('时区','Time zone'),opts(...db.zones)),'reschedule')+'<footer>'+B(t('取消','Cancel'),()=>d.close())+B(t('确认','Confirm'),async()=>{await act('reschedule',v);d.close()},'primary')+'</footer>'
 d.showModal()
}
function absenceDialog(){
 const d=$('dialog'), absent=state.roster.filter(v=>!v.here&&!v.checking), choices={}
 const rows=absent.map(v=>{
   choices[v.key]=v.skip||0
   const options={0:t('等待','Wait'),1:t('仅本图','This map'),2:t('从本图起 2 张','2 maps'),3:t('从本图起 3 张','3 maps'),'-1':t('本场不再等待','Rest of match')}
   return line(v.name,field(choices,v.key,'',options))
 }).join('')
 d.innerHTML='<h2>'+t('缺员开赛','Start short-handed')+'</h2>'+rows+
 (rows?'<p>'+t('选手到场后恢复正常核验。其余选手仍需 Ready。','All players in the room must be ready.\nThis includes anyone who rejoins.')+'</p>':'')+
 '<footer>'+B(t('取消','Cancel'),()=>d.close())+
 B(t('仅本图强开','Force start this map'),()=>{d.close();modal(t('强制开始？','Force start?'),t('本图跳过缺席和 Ready 检查。','Bypass attendance and Ready for this map.'),()=>act('short_start'))},'danger')+
 (rows?B(t('确认','Confirm'),async()=>{d.close();await act('absence',{choices})},'primary'):'')+'</footer>'
 d.showModal()
}
function reviewMatch(pending={}){
 const deskKey=state.key
 const active=()=>['starting','playing','aborting'].includes(state.s.phase)||['starting','playing'].includes(state.s.room_view?.status)
 const {s,draft,reviewVersion,labels,pool}=state,d=$('dialog'),first={...s.first}
 const other=x=>x==='red'?'blue':x==='blue'?'red':''
 const missing=['pick','ban'].filter(k=>!other(first[k]))
 for(const k of missing)if(other(pending[k]))first[k]=pending[k]
 const leadFor=token=>token==='TB'?first.pick:token.endsWith('A')?first[token.slice(0,-1)]:other(first[token.slice(0,-1)])
 let n=0,seq=0,valid=false
 const rows=[...draft,'TB'].map((token,i)=>{
   const tb=token==='TB',kind=tb?'pick':token.slice(0,-1),entry=s.log[i]
   const result=kind==='pick'?s.results[n++]:null
   let code=tb?(result||s.key==='TB'?'TB':''):entry?(entry[2]||'-'):''
   let winner=result?.winner||''
   if(!winner&&result?.totals&&result.totals.red!==result.totals.blue)winner=result.totals.red>result.totals.blue?'red':'blue'
   return [code,winner,entry?.[0]||(tb?first.pick:token.endsWith('A')?first[kind]:other(first[kind]))]
 })
 const options=(vals,sel)=>Object.entries(vals).map(([id,name])=>'<option value="'+E(id)+'" '+(sel===id?'selected':'')+'>'+E(name)+'</option>').join('')
 const sides={red:labels.red,blue:labels.blue}
 const choose=t('请选择队伍','Select team')
 const orderFields=missing.map(k=>'<label class="field" style="flex:1;min-width:0">'+(k==='pick'?t('Pick 先手','First Pick'):t('Ban 先手','First Ban'))+'<select data-lead="'+k+'">'+options({'':choose,...sides},first[k]||'')+'</select></label>').join('')
 const maps=opts(...pool.filter(k=>k!=='TB'))
 const timed=s.extra_active||s.extra_time?.length
 d.classList.add('reviewSheet')
 d.addEventListener('close',()=>d.classList.remove('reviewSheet'),{once:true})
 d.innerHTML='<h2>'+t('校对进度','Review progress')+' · BO'+state.bo+'</h2>'+(orderFields?'<div class="row" style="margin:14px 0">'+orderFields+'</div>':'')+'<div id="liveWins"></div><div class="reviewRows">'+
 [...draft,'TB'].map((token,i)=>{
 const [code,winner,team]=rows[i],tb=token==='TB',kind=tb?'pick':token.slice(0,-1)
 const scored=kind==='pick'
 const start=!i||scored!==draft[i-1].startsWith('pick')
 const header=start?'<div class="reviewHead"><span>'+t('操作','Action')+'</span><span>'+t('队伍','Team')+'</span><span>'+t('谱面','Map')+'</span>'+(scored?'<span>'+t('胜方','Winner')+'</span>':'')+'</div>':''
 const action='<b class="'+kind+'">'+(tb?'TB':kind)+'</b>'
 const side='<select aria-label="'+t('操作队伍','Team')+'" data-col="2">'+options(team?sides:{'':'—',...sides},team||'')+'</select>'
 const map='<select aria-label="'+t('谱面','Map')+'" data-col="0">'+options({'':'—',...(tb?{TB:'TB'}:maps),...(scored?{}:{'-':t('跳过','Skip')})},code)+'</select>'
 const result=scored?'<select class="winnerField" aria-label="'+t('胜方','Winner')+'" data-col="1">'+options({'':t('未决','Pending'),...sides},winner)+'</select>':''
 return (start?(i?'</section>':'')+'<section class="reviewGroup'+(scored?' scored':'')+'">'+header:'')+'<div class="reviewRow" data-index="'+i+'">'+action+side+map+result+'</div>'
 }).join('')+'</section></div>'+(timed?'<label class="check"><input id="cancelExtra" type="checkbox">'+t('若进度发生变化，取消剩余暂停','Cancel remaining timeouts if progress changes')+'</label>':'')+
 '<p id="planNext"></p><footer>'+B(t('取消','Cancel'),()=>d.close())+'<button class="primary" id="acceptReview" disabled>'+t('确认校对','Apply')+'</button></footer>'
 d.querySelector('footer').insertAdjacentHTML('beforebegin','<label class="check"><input type="checkbox" id="publishChanges">'+t('确认后在房间公布修改结果','Announce changes in the room')+'</label>')
 const payload=()=>({rows,first,publish:!!$('#publishChanges')?.checked,revision:reviewVersion,cancelTime:!!$('#cancelExtra')?.checked})
 const btn=$('#acceptReview'),next=$('#planNext')
 if(active()){
  d.querySelector('.reviewRows').hidden=true
  d.querySelectorAll('.check').forEach(el=>el.style.display='none')
  next.textContent=t('本局结束后可载入最新成绩，已选先手会保留。','Reload after the map ends. Your order selections will be kept.')
  btn.textContent=t('载入最新进度','Reload progress')
  btn.disabled=false
  btn.onclick=()=>{
   if(state.key!==deskKey||!state.s?.manual||state.s.closed){d.close();return}
   if(active()){next.textContent=t('本局尚未结束。','Match still active.');return}
   const chosen=Object.fromEntries([...d.querySelectorAll('[data-lead]')].map(el=>[el.dataset.lead,el.value]))
   d.close()
   setTimeout(()=>{if(!d.open&&state.key===deskKey&&state.s?.manual)reviewMatch(chosen)},0)
  }
  d.showModal()
  return
 }
 async function preview(){
  const id=++seq
  const previousRows=d.open?captureParts(d,'.reviewRow',el=>el.dataset.index):null
  valid=false;btn.disabled=true
  const waiting=missing.some(k=>!other(first[k]))
  d.querySelector('.reviewRows').hidden=waiting
  if(previousRows&&waiting)animateParts(previousRows)
  if(waiting){next.textContent=t('请选择先手队伍','Select the first team');return}
  if(missing.length)d.querySelectorAll('.reviewRow').forEach((node,i)=>{
    const token=draft[i]||'TB',kind=token==='TB'?'pick':token.slice(0,-1)
    if(!missing.includes(kind))return
    const team=node.querySelector('[data-col="2"]')
    team.disabled=true
    team.value=rows[i][2]=leadFor(token)
  })
  const used=new Set(),protectedMaps=new Set(),wins={red:0,blue:0},history={},goal=Math.floor(state.bo/2)+1
 const limits=state.limits||{}
 let complete=true
 d.querySelectorAll('.reviewRow').forEach((node,i)=>{
  const tb=i===draft.length,kind=tb?'pick':draft[i].slice(0,-1),r=rows[i],side=r[2]
  const field=node.querySelector('[data-col="0"]'),winner=node.querySelector('[data-col="1"]')
  const over=Math.max(wins.red,wins.blue)>=goal,atTB=wins.red===goal-1&&wins.blue===goal-1
  node.hidden=over||(tb&&(!complete||!atTB))
  if(node.hidden){r[0]=r[1]='';field.value='';if(winner)winner.value='';return}
  const previous=history[side+kind]??=[]
  const remaining=pool.filter(k=>k!=='TB'&&!used.has(k))
  const legal=remaining.filter(k=>{
   if(kind!=='pick'&&protectedMaps.has(k))return false
   const group=k.slice(0,2)
   if(kind==='protect')return true
   const n=kind==='ban'?(group==='NM'?limits.nm_ban:limits.ban_limit):(group==='NM'?limits.nm_limit:limits.pick_limit)
   if(kind==='ban'&&limits.protect_group&&remaining.filter(v=>v.startsWith(group)).length===1)return false
   return !n||(kind==='ban'?previous.filter(v=>v===group).length<n:previous.length<n||previous.slice(-n).some(v=>v!==group))
  })
  if(tb){r[0]='TB';field.disabled=true;node.querySelector('[data-col="2"]').disabled=true}
  else if(r[0]&&r[0]!=='-'&&!legal.includes(r[0]))r[0]=r[1]=''
  field.innerHTML=options(tb?{TB:'TB'}:{'':'—',...opts(...legal),...(kind==='pick'?{}:{'-':t('跳过','Skip')})},r[0])
  if(r[0]&&r[0]!=='-'){
   (kind==='protect'?protectedMaps:used).add(r[0]);previous.push(r[0].slice(0,2))
  }
  if(winner){
   if(!r[0])r[1]=''
   winner.disabled=!r[0];winner.value=r[1]
   if(complete&&r[1])wins[r[1]]++
  }
  if(!r[0]||(winner&&!r[1]))complete=false
 })
 if(previousRows)animateParts(previousRows)
 const count=k=>wins[k]
  $('#liveWins').textContent=labels.red+'  '+count('red')+' – '+count('blue')+'  '+labels.blue

  try{
   const a=await api('review_preview',payload())
   if(id!==seq||!d.open||!next.isConnected)return
   const [kind,val,team]=a.target
   let action=kind==='done'?labels[val]+t(' 获胜，结束比赛',' wins · End match'):kind==='draft'?labels[team]+' · '+val:val+' · Ready'
   if(a.same&&a.active)action=t('继续暂停','Continue timeout')+' · '+labels[a.active]+' → '+action
   if(a.same&&a.left)action+=' · '+Math.ceil(a.left)+'s'
   if(a.queued.length)action+=' · '+t('排队暂停 ','Queued ')+a.queued.map(([k,v])=>labels[k]+' '+v+'s').join(' / ')
   next.textContent=t('恢复自动后将执行 ','On resume · ')+action
   valid=true;btn.disabled=false
  }catch(e){if(id===seq&&next.isConnected)next.textContent=e.message}
 }
 d.onchange=e=>{
   if(e.target.dataset.lead)first[e.target.dataset.lead]=e.target.value
   const index=Array.from(d.querySelectorAll('.reviewRow')).indexOf(e.target.closest('.reviewRow'))
   if(index>=0){
    let col=+e.target.dataset.col
    rows[index][col]=e.target.value
    if(col===0){rows[index][1]='';const w=e.target.closest('.reviewRow').querySelector('[data-col="1"]');if(w)w.value=''}
   }
   preview()
 }
 d.addEventListener('close',()=>d.onchange=null,{once:true})
 btn.onclick=()=>run(async()=>{if(!valid)return;await act('review_apply',payload());d.close();toast(t('已校对，仍为人工接管','Progress saved · Manual control'))})
 preview();d.showModal()
}
let roomList=[],roomSignature='',polling=false
const roomDrafts=new Map(),roomAlerts=new Map()
function stashRoom(){
 if(screen==='live'&&state.key&&$('#command'))roomDrafts.set(state.key,$('#command').value)
}
async function switchRoom(key){
 stashRoom()
 const x=await window.pywebview.api.dispatch('state',{_desk:key}).then(r=>{if(!r.ok)throw Error(deskText(r.error));return r.data})
 if(!x.s)return
 state=x;lastControl=lastLog='';alerted=''
 go('live')
 $('#command').value=roomDrafts.get(key)||''
 drawRooms()
}
function drawRooms(){
 const bar=$('#roomTabs')
 if(!bar)return
 const sig=JSON.stringify([roomList,screen,state.key,zh])
 if(sig===roomSignature)return
 roomSignature=sig
 bar.hidden=!roomList.length||screen==='login'
 bar.replaceChildren()
 for(const item of roomList){
 const b=document.createElement('button')
 b.className=(screen==='live'&&state.key===item.key?'current ':'')+(item.error?'attention':'')
 b.textContent=(item.error?'! ':item.closed?'✓ ':item.manual?'Ⅱ ':'')+(item.q?item.name.replace(/^(.*?): .*\(Lobby (.+)\)$/,'$1 · $2'):item.name.split(': ').at(-1))
 b.title=item.name+' · '+(item.channel||'')+' · '+(deskText(item.error)||item.phase)
 b.setAttribute('aria-label',b.title)
 b.setAttribute('aria-pressed',String(screen==='live'&&state.key===item.key))
 b.onclick=()=>run(()=>switchRoom(item.key))
 bar.append(b)
 }
 const plus=document.createElement('button')
 plus.textContent='＋';plus.title=t('打开其他比赛','Open another match')
 plus.onclick=()=>run(()=>{stashRoom();go('home')})
 bar.append(plus)
}
async function loadRooms(){
 const next=await api('rooms')
 if(!Array.isArray(next))return
 roomList=next
 for(const a of next){
 if(a.error&&roomAlerts.get(a.key)!==a.error&&(screen!=='live'||state.key!==a.key)){
 ring();toast(a.name+' · '+deskText(a.error),'room-'+a.key)
 }
 roomAlerts.set(a.key,a.error)
 }
 drawRooms()
}
async function pollRooms(){
 if(busy||polling||!db)return
 polling=true
 try{
 await loadRooms()
 if(busy||!state.s||state.s.closed)return
 const current=state.key,x=await api('state')
 if(!busy&&x.s&&state.key===current&&current===x.key){
 state=x
 if(screen==='live')update()
 else if(x.s.closed){draw(true);toast(t('房间已关闭','Room closed'),'room-'+state.key)}
 }
 }catch(e){if(state.s)toast(e.message)}finally{polling=false}
}
function manualMap(){
 const box=$('dialog')
 const rows=['NM','HD','HR','DT','FM','TB'].map(k=>{
  const list=state.pool.filter(code=>code.startsWith(k))
  return list.length?'<div class="mapPickerRow">'+list.map(code=>B(code,async()=>{box.close();await act('manual_map',{code})},'small mapPickerBtn mod-'+k)).join('')+'</div>':''
 }).filter(Boolean).join('')
 box.innerHTML='<h2>'+t('切图','Set map')+'</h2><div class="mapPickerGrid">'+rows+'</div><footer>'+B(t('取消','Cancel'),()=>box.close())+'</footer>'
 box.showModal()
}
const protectAlerts=new Set()
let refreshProtect=null
function chooseProtect(){
 const d=$('dialog'),desk=state.key,f=state.protectForm
 if(!f||d.open)return
 const sides=['red','blue'],entries=Object.fromEntries(sides.map(k=>[k,[...(f.entries[k]||[])]]))
 const count=k=>f.tokens.filter(([team,skip])=>team===k&&!skip).length
 let active=count('red')?'red':'blue'
 d.classList.add('protectWindow')
 d.addEventListener('close',()=>{if(d.open&&d.querySelector('#submitProtect'))return;d.classList.remove('protectWindow');refreshProtect=null},{once:true})
 d.innerHTML='<header><h2>Protect</h2><span id="pcStatus"></span></header><div class="pcSides">'+sides.map(k=>
  '<button class="pcTeam '+k+'" data-team="'+k+'"><strong>'+E(state.labels[k])+'</strong><b></b></button>'
 ).join('')+'</div><div class="pcMaps">'+f.legal.map(code=>'<button data-map="'+E(code)+'">'+E(code)+'</button>').join('')+'</div><footer><button class="plain" id="backProtect">'+t('取消','Cancel')+'</button><button id="submitProtect" class="primary">'+t('确认 Protect','Confirm Protect')+'</button></footer>'
 const submit=$('#submitProtect')
 refreshProtect=()=>{
  if(!d.contains(submit))return
  let current=state.protectForm
  if(state.key!==desk||!current||current.step!==f.step||JSON.stringify(current.tokens)!==JSON.stringify(f.tokens)){d.close();return}
  $('#pcStatus').textContent=current.ready?t('BP 顺序已确定','BP order confirmed'):t('待 BP 顺序确定后公布','Publish once BP order is set')
  for(const k of sides){
   const section=d.querySelector('[data-team="'+k+'"]'),list=entries[k],n=count(k)
   section.querySelector('b').textContent=n?list.join(' · ')||(n===1?'—':'0 / '+n):'Skip'
   section.setAttribute('aria-pressed',String(k===active))
   section.disabled=!n
   section.onclick=()=>{active=k;refreshProtect()}
  }
  const list=entries[active],other=active==='red'?'blue':'red',n=count(active)
  for(const b of d.querySelectorAll('[data-map]')){
   const code=b.dataset.map,selected=list.includes(code)
   b.dataset.owner=sides.find(k=>entries[k].includes(code))||''
   b.setAttribute('aria-pressed',String(selected))
   b.disabled=!current.legal.includes(code)||entries[other].includes(code)||(!selected&&n>1&&list.length>=n)
   b.onclick=()=>{
    if(selected)list.splice(list.indexOf(code),1)
    else{
     if(n===1)list.splice(0,1,code)
     else list.push(code)
     if(list.length===n&&entries[other].length<count(other))active=other
    }
    refreshProtect()
   }
  }
  submit.disabled=sides.some(k=>entries[k].length!==count(k))
 }
 $('#backProtect').onclick=()=>d.close()
 submit.onclick=()=>run(async()=>{
  if(desk!==state.key||state.protectForm?.step!==f.step)return d.close()
  submit.disabled=true
  try{await act('protect_entry',{step:f.step,entries});d.close()}finally{if(d.open)refreshProtect?.()}
 })
 refreshProtect()
 d.showModal()
}

