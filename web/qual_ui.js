let notified='',lastRing=0
function qLabel(i){
 const n=state.order.length
 return (state.passes>1?'R'+(1+Math.floor(i/n))+' · ':'')+state.order[i%n]
}
function qualifierBoard(phase,left,slots){
 const {s,order,passes,missing}=state
 const n=s.results.length,total=order.length*passes
 const title=s.closed?t('房间已关闭','Closed'):s.makeup?t('补图','Make-up')+' · '+qLabel(s.makeup.index):n===total?t('常规图已完成','Pool complete'):qLabel(n)
 const current=s.makeup?s.makeup.index:n
 const live=s.room_view||{}
 const label=s.manual?t('人工接管','Manual'):!state.online?t('未连接','Offline'):s.call?t('等待裁判','Referee needed'):s.phase=='settle'?t('核对成绩','Verifying scores'):phase
 const time=left?'<b class="clock">'+Math.floor(left/60)+':'+String(left%60).padStart(2,'0')+'</b>':''
 const code=s.closed||current>=total?'':order[current%order.length]
 const tone=!state.online?'phase-danger':s.closed?'muted':s.call||s.manual||s.phase==='paused'?'phase-warn':s.phase==='playing'?'phase-play':'phase-draft'
 const head='<div class="qhead"><div class="hudMeta"><span class="hudPill '+tone+'">'+E(label)+'</span></div><strong class="map '+modClass(code)+'">'+E(title)+'</strong><div class="matchTime"><span>'+n+' / '+total+'</span>'+time+'</div></div>'
 const offset=Math.min(passes-1,Math.floor(current/order.length))*order.length
 const pending=new Set(s.queue.map(job=>job.index))
 const strip=mapGroups(order,k=>offset+k===current&&code?'now':pending.has(offset+k)?'pending':offset+k<n?'played':'')
 const qMod=modClass(live.code)
 const meta=live.map&&code&&live.code!==code?'<div class="qmeta"><span>'+E(t('房间谱面','Room map'))+'</span><span class="hudPill mapPill '+qMod+'"><strong>'+E(live.code||live.map)+'</strong></span>'+(!live.code&&live.mods&&live.mods!=='—'?'<span>'+E(live.mods)+'</span>':'')+'</div>':''
 const top='<div class="qcard">'+head+'<div class="qstrip steps mapGroups">'+strip+'</div>'+meta+'</div>'
 let messages=''
 const blocked=s.error||s.call||live.failure||s.reason||s.block||''
 if(blocked&&!s.closed)messages+='<div role="alert" class="qalert">'+E(deskText(blocked))+(s.requests?.length>1?' · '+E(s.requests.slice(1).map(deskText).join(' / ')):'')+'</div>'
 if(s.pm_failure)messages+='<div class="qalert">'+E(t('私聊未送达 · ','PM failed · ')+s.pm_failure)+'</div>'
 if(s.closed)return {top,messages,bottom:''}
 if(s.scanError)messages+='<div class="qalert">'+E(deskText(s.scanError))+'</div>'
 if(s.manual&&!s.makeup&&['starting','playing'].includes(live.status)){
  messages+=note(t('本局进行中，结束后可校准进度。','Progress can be adjusted after this map finishes.'))
 }else if(s.manual&&!state.demo&&!s.makeup&&!(auth.client&&auth.secret)){
  messages+=note(t('未配置 OAuth，无法扫描 MP。可直接点「校准进度」。','MP scans need OAuth. Use Sync progress without OAuth.'))
 }else if(s.needs_sync||s.manual&&state.scan?.state){
  const scan=state.scan||{}
  const info=scan.state==='busy'?t('正在读取 MP 历史…','Reading MP history…'):scan.state==='ready'?t('MP 已完成 '+scan.count+' 张，待补 '+scan.pending+' 项','MP · '+scan.count+' completed · '+scan.pending+' pending'):deskText(scan.error)||t('请核对断线期间的进度','Check room progress')
  messages+='<div class="qalert">'+E(info)+'</div>'
 }
 let bottom=''
 const rowText=(label,values,cl='')=>values.length?'<div class="qline '+cl+'"><b>'+E(label)+'</b><div>'+values.map(v=>'<span>'+E(v)+'</span>').join('')+'</div></div>':''
 const playing=['playing','settle'].includes(s.phase)||live.status==='playing'||(s.manual&&live.status==='finished')
 const hasScore=v=>v.score!=null||Object.hasOwn(s.scores||{},v.name.trim().replaceAll(' ','_').toLowerCase())
 let rosterRows=''
 rosterRows+=rowText(t('未到场','Absent'),missing,'away')
 rosterRows+=rowText(t('核对身份','Checking'),slots.filter(v=>v.uid==null).map(v=>v.name))
 const known=slots.filter(v=>v.uid!=null)
 if(playing){
  if(s.phase!=='settle')rosterRows+=rowText(t('在场','In room'),known.filter(v=>!hasScore(v)).map(v=>v.name))
  rosterRows+=rowText(t('已完成','Finished'),known.filter(hasScore).map(v=>v.name),'here')
  if(s.phase==='settle')rosterRows+=rowText(t('缺成绩','Missing score'),Object.entries(s.lineup||{}).filter(([k])=>!Object.hasOwn(s.scores||{},k)).map(([k,v])=>v.display||k),'away')
 }else{
  rosterRows+=rowText(t('未准备','Not ready'),known.filter(v=>!v.ready).map(v=>v.name+(v.missing?' · No Map':'')))
  rosterRows+=rowText(t('已准备','Ready'),known.filter(v=>v.ready).map(v=>v.name),'here')
 }
 if(rosterRows)bottom+='<div class="qroster">'+rosterRows+'</div>'
 if(s.queue.length){
  const groups=new Map()
  for(const job of s.queue){if(!groups.has(job.index))groups.set(job.index,[]);groups.get(job.index).push(job.name+(job.later?t(' · 稍后',' · Later'):''))}
  bottom+='<div class="qjobs"><strong>'+t('补图安排','Make-ups')+'</strong>'+Array.from(groups,([i,names])=>rowText(qLabel(i),names)).join('')+'</div>'
 }
 return {top,messages,bottom}
}
function qualifierActions(available,undo){
 const {s,scan}=state
 const action=(label,key,cls='small')=>B(label,()=>act(key),cls)
 if(s.storage)return action(t('重试保存','Retry save'),'retry_save','primary small')
 if(!available)return ''
 if(s.readonly)return B(t('尝试接管','Claim room'),()=>act('claim',{auth}),'small')
 let buttons=qualControls()+undo

 if(s.manual){
  if(!state.demo&&auth.client&&auth.secret)buttons+=B(t('扫描 MP','Scan MP'),()=>act('rescan',{auth}),'small')
  if(scan?.state==='ready')buttons+=B(t('核对并采用','Review MP'),()=>modal(t('采用 MP 进度？','Use MP results?'),scan.detail.join(' / ')+'  · '+scan.pending+t(' 项待补',' pending'),()=>act('apply_scan')),'small primary')
  return buttons
 }
 if(s.phase==='done')return ''
 if(s.conflict){
  const [name,l,r]=s.conflict
  return buttons+[l,r].map((n,i)=>B(t('采用 ','Use ')+name+' · '+n,()=>act('resolve_score',{second:i===1}),'small')).join('')
 }
 if(s.call){
  if(s.makeup&&s.phase==='ready')buttons+=B(t('确认弃补','Waive'),()=>modal(t('确认放弃本次补图？','Waive these make-ups?'),s.queue.filter(j=>j.index===s.makeup.index&&!j.later&&!s.slots?.some(v=>v.uid===j.uid&&v.ready)).map(j=>j.name).join(', '),()=>act('waive')),'small')
  if(s.phase==='review'){
   if(s.key&&!s.needs_sync)buttons+=action(t('重赛','Replay'),'replay')
   if(!s.aborted&&!s.makeup&&Object.keys(s.scores||{}).length)buttons+=action(t('保留成绩并补图','Keep scores and queue make-ups'),'makeup')
  }else if(!s.needs_sync)buttons+=action(s.makeup?t('延长等待','Extend wait'):t('处理完成，继续比赛','Resolved · Continue'),'release','primary small')
  return buttons
 }
 if(state.demo)buttons+=action(t('下一步 →','Step →'),'step','small primary')
 if(['lobby','ready','paused'].includes(s.phase))buttons+=action(s.phase==='paused'?t('结束暂停','End timeout'):t('技术暂停','Technical pause'),s.phase==='paused'?'release':'tech')
 if(state.missing.length&&!s.makeup)buttons+=action(t('补邀缺席者','Reinvite absent players'),'reinvite')
 return buttons
}
function alertQualifier(){
 const s=state.s
 const reason=s.error||s.call||s.room_view?.failure||s.reason
 if(!reason||s.closed){notified='';return}
 const token=state.key+reason+(s.call_time||'')
 const first=token!==notified
 if(!first&&Date.now()-lastRing<60000)return
 if(first&&$('dialog').open)return
 notified=token
 lastRing=Date.now()
 ring()
 if(first){
  const d=$('dialog')
  d.innerHTML='<h2>'+t('需要裁判','Referee needed')+'</h2><p>'+E([s.channel,s.key].filter(Boolean).join(' · '))+'</p><p>'+E(reviewMessage(reason,s.key))+'</p><footer>'+
   B(t('查看现场','View room'),()=>d.close())+
   (state.online&&!s.manual?B(t('人工接管','Take over'),()=>{d.close();return act('manual',{on:true,auth})},'primary'):'')+'</footer>'
  d.showModal()
 }else toast(deskText(reason))
}
