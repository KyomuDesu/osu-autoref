function stageTabs(){
 return row(p.stages.map((s,i)=>B(stageLabel(s),()=>changeStage(i),j==i?'small active':'small plain')).join(''),'stageTabs')
}
function orders(){
 const groups=[]
 if(g.actions.filter(k=>k==='ban').length>=2)groups.push(['Ban','pattern'])
 if(p.common.protect!=='private'&&g.actions.filter(k=>k==='protect').length>=2)groups.push(['Protect','protectPattern'])
 if(!groups.length)return ''
 return '<div class="order-row">'+groups.map(([name,key])=>row('<strong>'+name+'</strong>'+choice(p.common,key,opts('ABAB','ABBA')),'orderGroup')).join('')+'</div>'
}
const section=(title,body)=>'<section class="ruleBlock"><h3>'+E(title)+'</h3><div>'+body+'</div></section>'
function rulesPage(){
 let c=p.common,o=c.opt
 c.sameEZ??=true;c.perMap??=p.stages.some(s=>Object.keys(s.factors||{}).length>0);c.ezhd??=p.ez
 let policies={paired:t('高点选先 Pick 后 Ban 或先 Ban 后 Pick','Winner picks first or bans first'),ref:t('Roll 后裁判录入','Referee decides after the roll'),split:t('高点定 Pick 顺序，低点定 Ban 顺序','High roll: Pick order · Low: Ban order'),reverse:t('高点定 Ban 顺序，低点定 Pick 顺序','High roll: Ban order · Low: Pick order'),choose:t('高点任选一项，另一项归对方','Winner chooses which order to set'),both:t('高点决定两项','Winner sets both orders'),direct:t('高点先选，低点先禁','Higher roll picks first, lower bans first'),fixed:t('固定先手','Fixed')}
 let state={policy:c.order=='fixed'?'fixed':c.order=='high'?'direct':c.reverse?'reverse':c.roll_policy}
 let html=line(t('!roll 胜方决定权','!roll win condition'),field(state,'policy','',policies,'',()=>{
  let k=state.policy;c.order=k=='fixed'?'fixed':k=='direct'?'high':'choice';c.roll_policy=['both','choose','ref','paired'].includes(k)?k:'split';c.reverse=k=='reverse';refresh()
 }),'')
 if(p.size>1){
 html+=line(t('允许队员代 Pick','Members can pick'),flag(o,'team_pick'))
 html+=line(t('允许队员代 Ban','Members can ban'),flag(o,'team_ban'))
 html+=line(t('重赛核对原阵容','Keep the same lineup for replays'),flag(o,'lock_replay'))
 }
 html+=line(t('允许 TB Show','Allow TB Show'),flag(o,'allow_tb_show'))
 const access=html
 html=line(t('允许 EZ','Allow EZ'),flag(o,'allow_ez'))
 if(o.allow_ez){
 html+=line(t('TB 启用 EZ 倍率','TB multipliers for EZ'),flag(c,'tbWeight'))
 html+=line(t('单图倍率','Per-map multipliers'),flag(c,'perMap'))+line(t('EZ 与 EZHD 共用倍率','Same multiplier for EZ and EZHD'),flag(c,'sameEZ'))
 html+=line(t('默认倍率','Default multipliers'),row(slim(p,'ez','EZ','text')+(c.sameEZ?'':slim(c,'ezhd','EZHD','text'))))
 }
 const weights=html;html=''
 let sides={red:t('红方','Red'),blue:t('蓝方','Blue')}
 if(c.order=='fixed')for(let k of ['pick','ban'])html+=line(k=='pick'?t('先选','First Pick'):t('先禁','First Ban'),choice(c,k,sides))
 html+=line(t('保图先手','First Protect'),choice(c,'protect',{pick:t('跟 Pick','Same as Pick'),ban:t('跟 Ban','Same as Ban'),...sides,private:t('裁判录入','Manual')}))
 for(let [k,n,name] of [['pick_limit','nm_limit',t('同 Mod 连续 Pick 上限','Consecutive picks per mod')],['ban_limit','nm_ban',t('同 Mod 累计 Ban 上限','Total bans per mod')]]){
  let v={limit:o[k],except:o[n]===0},act=k==='pick_limit'?'Pick':'Ban'
  html+=line(name,row(field(v,'limit','',{1:t(`最多 1 次（禁止 Double ${act}）`,`Up to 1 (No Double ${act})`),2:t(`最多 2 次（禁止 Triple ${act}）`,`Up to 2 (No Triple ${act})`),3:t('最多 3 次','Up to 3'),0:t('不限','Unlimited')},'',()=>{o[k]=v.limit;if(!v.except)o[n]=v.limit;refresh()})+(o[k]?field(v,'except',t('NM 例外','Exclude NM'),'check','',()=>{o[n]=v.except?0:o[k];refresh()}):'')),k=='pick_limit'?'':'')
 }
 if(o.protect_group)html+=line(t('旧规则 · 禁止 Ban 掉每组最后一张图','Legacy · Keep one map per mod'),flag(o,'protect_group'))
 const draft=html;html=''
 if(p.stages.some(s=>!s.q)){
  let quota=p.size<4?badge(['','1 Mod','HD + HR','HD + HR · ≤ 1 NM'][p.size]):choice(o,'fm_min',Object.fromEntries(Array.from({length:p.size-1},(_,i)=>[i+2,(i+2)+' Mod'+(o.ezhd_two?'':' · ≤ '+(p.size-i-2)+' NM')])))
  html+=line('FreeMod · '+p.size+'v'+p.size,quota,p.size>=4?t('每队至少 1 HD 和 1 HR','Each side needs 1 HD and 1 HR'):'')
  if(p.size>1&&o.allow_ez)html+=line(t('EZHD 计两个 Mod，但不能代替 HD','EZHD counts as two Mods but cannot replace HD'),flag(o,'ezhd_two'))
  if(p.size>1)html+=(o.allow_ez?line(o.ezhd_two?t('EZ 可代替 HD','EZ as HD'):t('EZ / EZHD 可代替 HD','EZ / EZHD as HD'),flag(o,'ez_as_hd')):'')+line(t('HDHR 计入 HR','HDHR as HR'),flag(o,'combo_as_hr'))
 }
 return (!isSaved()?ruleFiles():'')+(p.stages.some(v=>!v.q)?section(t('先手与权限','Draft rules'),access)+section(t('禁选限制','Draft limits'),draft):'')+section(t('EZ 倍率','EZ multipliers'),weights)+(html?section(p.size===1?t('FM 要求','FM requirements'):t('FM 阵容','FM lineup'),html):'')
}
let poolReturn=0
function poolPage(details){
 let o=p.common.opt
 const weighted=hasWeightedMaps
 let out=details?row(p.stages.map((v,i)=>weighted(v)?B(stageLabel(v),()=>changeStage(i),i===j?'small active':'plain small'):'').join(''),'stageTabs'):stageTabs()
 if(details){
  let rows=[],num={},key=''
  for(let l of g.pool.split('\n')){
   if(l.startsWith('['))key=l.slice(1,-1)
   else if(/^\d+$/.test(l)){
    num[key]=(num[key]||0)+1
    let id=key+(key=='TB'?'':num[key])
    if(key!=='FM'&&!(key==='TB'&&p.common.tbWeight))continue
    g.hdFactors??={}
    const split=p.common.sameEZ===false
    rows.push(line(id,row(weightField(g.factors,l,split?'EZ':'EZ / EZHD',p.ez)+(split?weightField(g.hdFactors,l,'EZHD',p.common.ezhd||p.ez):'')),l))
   }
  }
  return out+rows.join('')
 }
 p.common.perMap??=p.stages.some(s=>Object.keys(s.factors||{}).length>0)
 const customize=o.allow_ez&&p.common.perMap
 function configure(){
  const target=weighted(g)?j:p.stages.findIndex(weighted)
  if(target<0)throw Error(t('请先添加 FM 谱面，或开启 TB 倍率并添加 TB。','Add an FM map or enable TB multipliers and add a TB.'))
  poolReturn=j;j=target;navigate(10)
 }
 const button=customize?B(t('自定义单图倍率','Customize map multipliers'),configure,'small mapWeightButton'):''
 return out+exchangeBar('pool',button)+poolEditor()
}
function measured(obj,key,unit){
 return slim(obj,key).replace('class="field ','class="field measured ').replace('</label>','<span>'+E(unit)+'</span></label>')
}
function timePage(){
 let c=p.common,o=c.opt
 let exp={timeout:t('自动使用超时方的暂停','Use the acting team’s timeout'),random:t('自动随机抽取可用图','Choose a random eligible map'),transfer:t('移交对方，再超时找裁判','Pass the turn once, then call a referee'),ref:t('呼叫裁判','Call a referee')}
 let draft='<div class="time-line labels"><span></span><span>'+t('时限（秒）','Limit (s)')+'</span><span>'+t('超时后','On expiry')+'</span></div>'
 for(let k of ['ban','pick','protect'])draft+='<div class="time-line"><strong>'+k[0].toUpperCase()+k.slice(1)+'</strong>'+(k=='pick'?slim(c,'draft'):slim(o,k+'_seconds'))+field(o,k+'_expire','',k=='pick'?exp:{skip:t('放弃本次机会','Skip this turn'),...exp})+'</div>'
 let ready=line(t('准备时间（秒）','Ready time (s)'),row(slim(c,'ready',t('普通图','Regular'))+slim(o,'tb_seconds','TB')))
 const expiry={mode:o.force?'force':o.auto_team_timeout?'timeout':'ref'}
 ready+=line(t('准备超时','Ready timeout'),choice(expiry,'mode',{ref:t('呼叫裁判','Call referee'),timeout:t('使用未准备方的暂停','Use team timeout'),force:t('阵容齐全时强开','Start with full lineup')},()=>{
  o.force=expiry.mode==='force'
  o.auto_team_timeout=expiry.mode==='timeout'
  refresh()
 }),expiry.mode==='timeout'?t('按报名名单判断人数、队色和站位。仅一方未准备时扣一次，双方有误或无法判定时呼叫裁判。','Use one timeout if only one side is unready. Otherwise, call a referee.'):'' )
 const count=t('每场次数','Per match'),perMap=t('每图次数','Per map'),length=t('时长（秒）','Duration (s)')
 const number=(key,label)=>slim(o,key).replace('<input ','<input aria-label="'+E(label)+'" ')
 const qual=t('资格赛 · 每人','Qualifiers · Player'),match=p.size===1?t('正赛 · 每人','Match · Player'):t('正赛 · 每队','Match · Team')
 let out='<div class="timeoutTable"><span></span><span>'+count+'</span><span>'+perMap+'</span><span>'+length+'</span>'+
 '<strong>'+qual+'</strong>'+number('qual_pause_count',qual+' '+count)+'<div class="sharedCap">'+number('per_game',t('两种赛制共用每图次数','Per map, both formats'))+'</div>'+number('qual_pause_seconds',qual+' '+length)+
 '<strong>'+match+'</strong>'+number('pause_count',match+' '+count)+number('pause_seconds',match+' '+length)+'</div>'
 if(p.size>1)out+=line(t('允许队员申请暂停','Members can call timeouts'),flag(o,'team_timeout'))
 out+=line(t('TB 禁用暂停','No timeouts on TB'),flag(o,'no_tb_timeout'))
 const reminders=line(t('资格赛提醒间隔（张）','Qualifier interval (maps)'),slim(o,'qual_reminder'),t('只计常规图，设为 0 可关闭提醒。','Regular maps only. Set to 0 to disable.'))+line(t('正赛提醒间隔（秒）','Reminder interval (s)'),slim(o,'reminder'),t('提醒选手使用 !timeout、!unpause 和 !ref。设为 0 可关闭提醒。','Remind players about !timeout, !unpause and !ref. Set 0 to disable.'))
 return '<div class="timerSections">'+section('Ban / Pick',draft)+section(t('开图准备','Ready up'),ready)+section(t('比赛暂停','Timeouts'),out)+section(t('指令提醒','Reminders'),reminders)+'</div>'
}
function dcPage(){
 let o=p.common.opt,selection={mode:!o.auto_abort?'off':o.percentage?(o.abort_seconds?'both':'ratio'):'time'}
 let v=selection.mode
 o.abort_count??=1
 return line(t('掉线时执行 !mp abort','Auto-abort on disconnect'),choice(selection,'mode',{time:t('秒数','Time'),ratio:t('掉血时长占比','% of hit length'),both:t('取较早者','Whichever comes first'),off:t('仅提醒','Notify referee only')},()=>{let k=selection.mode;o.auto_abort=k!='off';o.percentage=['ratio','both'].includes(k)?15:0;o.abort_seconds=k=='ratio'?0:30;refresh()}))+
 (v!='off'?line(t('从开图算起','From map start'),row((v!='ratio'?measured(o,'abort_seconds',t('秒','sec')):'')+(v!='time'?measured(o,'percentage','%'):'')),o.percentage?t('按掉血时间计算需要 OAuth','OAuth required for hit length'):''):'')+
 (v!='off'?line(p.size===1?t('每人每场自动 abort 次数','Auto-aborts per player, per match'):t('每队每场自动 abort 次数','Auto-aborts per team, per match'),measured(o,'abort_count',t('次','max'))):'')
}
function gameTitle(m){
 if(p.stages.find(v=>v.sid===m.sid)?.q)return 'Lobby '+m.room
 let names=['red','blue'].map(k=>p.size>1?m[k+'Name']:m[k].split(/[\n,，]/)[0])
 return names.every(Boolean)?names.map(n=>'('+n.trim()+')').join(' vs '):t('待定对阵','Unassigned')
}
function roomFor(m){return roomList.find(a=>!a.closed&&a.ref?.profile===p.id&&a.ref.id===m.id)}
function gameInUse(m){return !!roomFor(m)}
function removeGame(m,label){
 if(gameInUse(m))return toast(t('请先断开这场比赛','Disconnect this match first'))
 const d=$('dialog')
 const detail=purgeCheck()
 const when=m.scheduled?' · '+m.date+' '+m.time+' '+m.tz:''
 d.innerHTML='<h2>'+t('删除场次？','Delete match?')+'</h2><b>'+E(stageLabel(p.stages.find(v=>v.sid===m.sid))+' · '+label+when)+'</b>'+detail+'<footer>'+
 B(t('取消','Cancel'),()=>d.close(),'cancel-game')+
 B(t('删除场次','Delete match'),async()=>{
  d.close()
  if(!p.games.includes(m)||gameInUse(m))return
  const old=p.games,current=p.current
  p.games=old.filter(v=>v!==m).map(v=>v.resetOf===m.id?{...v,resetOf:null}:v)
  if(current===m.id)p.current=''
  try{await save(true,$("#purgeRecords").checked?{profile:p.id,ids:[m.id]}:null)}catch(e){p.games=old;p.current=current;throw e}
  if(editingGame===m){editingGame=null;windowData.channel=''}
  refresh()
  toast(t('场次已删除','Match removed'),'remove')
 },'remove confirm-game')+'</footer>'
 d.showModal()
 d.querySelector('.cancel-game').focus()
}
function matchList(){
 const d=$('dialog')
 function onStage(action){
  if(!allStages||p.stages.length===1)return action()
  d.innerHTML='<h2>'+t('选择阶段','Select stage')+'</h2>'+row(p.stages.map((s,i)=>B(stageLabel(s),()=>{d.close();j=i;g=s;return action()},'small')).join(''))+'<footer>'+B(t('取消','Cancel'),()=>d.close())+'</footer>'
  d.showModal()
 }
 const tabs=B(t('全部','All'),()=>{allStages=true;refresh()},allStages?'small active':'plain small')+p.stages.map((s,i)=>B(stageLabel(s),()=>{allStages=false;changeStage(i)},!allStages&&i===j?'small active':'plain small')).join('')
 let html='<div class="scheduleHead"><h1>'+E(p.name)+'</h1>'+repoBar()+'</div>'+row(tabs,'stageTabs')+row(B(t('＋ 新建比赛','＋ New match'),()=>onStage(newGame),'primary')+B(t('导入场次 JSON','Import match JSON'),()=>onStage(()=>exchangeGame()),'small'),'scheduleActions')+'<div class="matchRows" data-filter="'+E(allStages?'all':g.sid)+'">'
 for(const s of p.stages){
 if(!allStages&&g!==s)continue
 const list=p.games.filter(m=>m.sid===s.sid)
 if(!list.length)continue
 html+='<div class="scheduleGroup">'+(allStages?'<h3 class="matchStage">'+E(stageLabel(s))+'<span>'+list.length+'</span></h3>':'')
 html+=list.map((m,i)=>{
 const result=db.played?.find(v=>v.id===m.id&&v.profile===p.id),room=roomFor(m)
 let actions=room?B(t('返回','Return'),()=>switchRoom(room.key),'small'):result?badge(s.q?t('结束','Done'):result.wins.red+' – '+result.wins.blue):B(t('进入','Open'),()=>chooseGame(m),'small')
 const label=String(i+1).padStart(2,'0')+'　'+gameTitle(m)
 return line(label,row(B('JSON',()=>exchangeGame(m,s),'plain small matchJson')+'<span class="matchOutcome">'+actions+'</span>'+(room?'':B(t('删除','Delete'),()=>removeGame(m,label),'plain small delete-game')),'matchTools'),m.scheduled?m.date+' '+m.time+' '+m.tz:t('未指定开赛时间','Unscheduled'))
 }).join('')+'</div>'
 }
 return html+'</div>'
}
function gamePage(m){
 let F=(k,l,type='text',fn=null)=>field(m,k,l,type,'',fn)
 let out=line(t('开赛时间','Start'),choice(m,'scheduled',{false:t('到齐开始','When everyone arrives'),true:t('指定时间','Scheduled')}))
 if(m.scheduled){
  out+=row(F('date',t('日期','Date'),'date')+F('time',t('时间','Time'),'time')+F('tz',t('时区','Time zone'),opts(...db.zones)),'gap')
  if(!g.q&&p.size>1)out+=line(t('到场要求','Check-in'),choice(m,'full',{true:t('上场人数和队长','Lineup & captains'),false:t('仅队长','Captains')}))
  for(let [i,pair] of m.penalties.entries())out+=line(t('迟到（分钟）','Late (min)'),row(slim(pair,0)+field(pair,1,'',{warn:t('提醒','Warn'),ref:t('找裁判','Review'),...(g.q?{absent:t('记缺席','Absent')}:{ban:t('扣一次 Ban','Lose Ban'),protect:t('扣一次 Protect','Lose Protect'),both:t('Ban 和 Protect 各扣一次','Lose Ban and Protect'),ff:t('判负','Forfeit')})})+B('×',()=>{m.penalties.splice(i,1);refresh()},'plain')))
  out+=B(t('＋ 添加处罚','＋ Add penalty'),()=>{m.penalties.push([(m.penalties.at(-1)?.[0]||0)+5,'warn']);refresh()},'small gap')
 }
 if(g.q){
  let rooms=[]
  for(let v of g.groups.toUpperCase().matchAll(/([A-Z]+)[:：=]?(\d{1,3})/g))for(let i=1;i<=+v[2];i++)rooms.push(v[1]+i)
  for(let token of g.extra.toUpperCase().split(/[,，\s]+/).filter(Boolean)){
   let match=token.match(/^([A-Z]{1,6})[:：=]?(\d{1,3})$/)
   if(match){for(let i=1;i<=+match[2];i++)rooms.push(match[1]+i)}
   else rooms.push(token)
  }
  if(!rooms.includes(m.room))m.room=rooms[0]||''
  out+=line('Lobby',F('room','',opts(...rooms),refresh))+field(m.rosters,m.room,t('名单','Roster'),'area',numericHint())+line(t('允许临时加入','Allow walk-ins'),flag(m,'walkins'))
 }else{
  if(p.size===1){
   out+=note(t('纯数字游戏名写 @970，UID 写 #970。','Use @970 for a numeric username and #970 for a UID.'))+grid(['red','blue'].map(k=>'<div class="team '+k+'">'+F(k,k==='red'?t('红方选手','Red player'):t('蓝方选手','Blue player'),/[\n\r]/.test(m[k])?'area':'text')+'</div>').join(''),'gap')
  }else out+=note(t('每行一人，首行为队长。纯数字游戏名写 @970，UID 写 #970。','One per line, captain first. Numeric names use @970 and UIDs use #970.'))+grid(['red','blue'].map(k=>'<div class="team '+k+'"><b>'+(k==='red'?t('红方','Red'):t('蓝方','Blue'))+'</b>'+(p.size>1?F(k+'Name',t('队名','Team name')):'')+F(k,t('名单 · 队长在首行','Roster · captain first'),'area')+'</div>').join(''),'gap')
 }
 return out+'<details class="pref"><summary>'+t('个人倍率与已有房号','Player multipliers & existing room')+'</summary>'+F('mult',t('个人倍率 · 例如 Kyomu = 1.1','Player multiplier · e.g. Kyomu = 1.1'),'area')+F('channel',t('已有房号 · 留空新建','Room ID · leave blank to create a room'))+'</details>'
}
function numericHint(){
 return t('每行一人。纯数字游戏名写 @970，数字 UID 写 #970。','One per line. Numeric name: @970. UID: #970.')
}
function numericReview(m){
 const parts=(m.rosters[m.room]||'').split(/[,，\r\n]+/).flatMap(line=>{
  const v=line.trim()
  return /^(?:[@#]?\d+\s+)*[@#]?\d+$/.test(v)?v.split(/\s+/):[v]
 }).filter(Boolean)
 const bare=parts.filter(v=>/^\d+$/.test(v))
 if(!bare.length)return ''
 function mark(i,prefix){
  m.rosters[m.room]=parts.map((v,k)=>/^\d+$/.test(v)&&(i===k||i<0)?prefix+v:v).join('\n')
  refresh()
 }
 return note(numericHint())+parts.map((v,i)=>/^\d+$/.test(v)?line(v,row(
  B(t('游戏名 @','Name @')+v,()=>mark(i,'@'),'small')+B('UID #'+v,()=>mark(i,'#'),'small'))):'').join('')+
  (bare.length>1?B(t('剩余数字全部按 UID 处理','Treat remaining numbers as UIDs'),()=>mark(-1,'#'),'small gap'):'')
}
function reviewPage(m){
 let name=gameTitle(m)
 const review=g.q?numericReview(m):''
 if(review)return review
 return '<div class="score">'+E((p.short||p.name)+': '+name)+'</div>'+line(t('开始','Start'),E(m.scheduled?m.date+' '+m.time+' '+m.tz:t('到齐后','When everyone arrives')))+line(stageLabel(g),badge(g.q?'Qualifiers':'BO'+(1+2*g.actions.filter(k=>k=='pick').length)))+'<pre>'+E(g.q?m.rosters[m.room]:m.red+'\n—\n'+m.blue)+'</pre>'+
 row(B(t('检查配置 / API','Validate'),async()=>modal(t('检查通过','Validated'),(await api('verify',{p,j,auth})).map((line,i)=>i?deskText(line):line).join('\n')))+(p.sample?'':db.account?B(t('连接房间','Go live'),()=>modal(t('确认邀请？','Confirm invitations'),(m.channel||((p.short||p.name)+': '+name))+'\n\n'+(g.q?m.rosters[m.room]:[m.red,m.blue].map(r=>p.invite=='captains'?r.split(/[\n,，]/)[0]:r).join('\n')),()=>start('live')),'primary'):B(t('登录后开赛','Sign in to start'),()=>go('login'),'primary')),'gap')
}
function edit(){
 let m=currentGame()
 if((step==8||step==9)&&!m)step=7
 let title=[t('赛事信息','Tournament'),t('上场人数与计分','Players & scoring'),t('安排每一轮','Plan the stages'),t('导入图池','Add beatmaps'),t('裁判规则','Referee rules'),t('计时与暂停','Timers'),t('掉线处理','Disconnects'),p.name,t('安排比赛','Schedule a match'),t('准备开赛','Ready to start'),stageLabel(g)+' · EZ'][step]
 let sub=step==8||step==9?stageLabel(g):''
 let body=[overview,formatPage,stageEditor,()=>poolPage(false),rulesPage,timePage,dcPage,matchList,()=>gamePage(m),()=>reviewPage(m),()=>poolPage(true)][step]()
 if(step===7)return body
 if(isSaved()&&step<=3)return head('',title,'')+body
 if(isSaved()&&step>=4&&step<=6){
  const tabs=[4,5,6].map(i=>B(titleForRule(i),()=>navigate(i),step===i?'selected':'plain')).join('')
  return '<div class="rulesHeader"><div class="rulesNav">'+tabs+'</div>'+ruleFiles()+'</div><div class="rulePane" data-verification="delayed">'+body+'</div>'
 }
 let back=()=>{if(step===10)j=poolReturn;if(step==0)go('home');else navigate(step==10?3:step-1)}
 let next=async()=>{
  if($('main :invalid'))return $('main :invalid').reportValidity()
  if(step==0&&!p.name.trim())throw Error(t('请填写赛事全名','Enter a name'))
  if(step==1){
   if(!Number.isInteger(p.size)||!Number.isInteger(p.ts)||p.size<1||p.size>8||p.ts<p.size||p.ts>16)throw Error('1 ≤ N ≤ 8, TS ≥ N')

  }
  if(step==3&&p.stages.some(s=>s.pool=='!invalid'))throw Error(t('先修正图池中的 ID','Fix the invalid map IDs first'))
  if(step==6||step==8||step==10&&isSaved())await save(true)
  if(step===10)j=poolReturn
  navigate(step==10?3:step+1)
 }
 return stepBar()+head(step<7&&!db.profiles.some(x=>x.id==p.id)?'0'+(step+1)+' / 07':'',title,sub)+body+
 (step==7?'':'<footer>'+B(step==8?t('返回比赛','Back to matches'):t('← 返回','← Back'),back,'plain')+(step==9?'':B(step==6?t('保存并安排比赛','Save & schedule'):step==10?t('完成','Done'):step==8?t('核对开赛','Review'):t('下一步 →','Next →'),next,'primary'))+'</footer>')
}
function exchangeGame(m,stageInfo=g){
 const el=$('dialog'),v={text:m?JSON.stringify({schema:1,version:appVersion,stage:stageInfo.name,qualifier:stageInfo.q,match:m},null,2):''}
 el.innerHTML='<h2>'+t('场次 JSON','Match JSON')+'</h2>'+field(v,'text','','area')+'<footer>'+B(t('关闭','Close'),()=>el.close())+B(m?t('复制','Copy'):t('导入','Import'),async()=>{
 const box=el.querySelector('textarea')
 if(m){box.select();document.execCommand('copy');return}
 const data=JSON.parse(box.value)
 if(data.schema!==1||data.qualifier!==g.q||!data.match||data.stage!==g.name)throw Error(t('请选择相同阶段','Select the matching stage'))
 el.close();if(!await compatible(data.version))return
 const item=gameFrom(stage(g.q),{sid:g.sid})
 for(const k of [...Object.keys(item),'walkins'])if(!['id','sid','channel'].includes(k)&&Object.hasOwn(data.match,k)){
 const val=data.match[k]
 if(val===null||typeof val!==(k==='walkins'?'boolean':typeof item[k])||Array.isArray(val)!==Array.isArray(item[k]))throw Error(k)
 item[k]=val
 }
 item.channel=''
 el.close();p.games.push(item);chooseGame(item);await save(true)
 },'primary')+'</footer>'
 el.showModal()
}
function titleForRule(i){return [t('裁判规则','Rules'),t('计时与暂停','Timers'),t('掉线处理','Disconnects')][i-4]}
function ruleFiles(){
 return '<div class="ruleFiles">'+B(t('导入规则 JSON','Import rules JSON'),()=>transferPart('rules',false),'small primary')+B(t('导出规则 JSON','Export rules JSON'),()=>transferPart('rules',true),'small')+'</div>'
}
let pendingEdit=null,editTimer,writing=null
function scheduleEdit(){
 if(screen!=='edit'||!isSaved()||p.sample||step===9)return
 pendingEdit=p
 clearTimeout(editTimer)
 editTimer=setTimeout(()=>flushEdits().catch(e=>toast(t('未保存 · ','Not saved · ')+e.message)),350)
}
async function flushEdits(){
 clearTimeout(editTimer)
 if(writing)await writing
 if(!pendingEdit||pendingEdit!==p||!isSaved())return
 const current=pendingEdit
 pendingEdit=null
 if($('main .teamCapacity:invalid')){pendingEdit=current;return}
 writing=save(!$('main [data-verification="delayed"]'))
 try{await writing}catch(e){pendingEdit=current;throw e}finally{writing=null}
}
for(const event of ['change','input','paste','drop'])document.addEventListener(event,e=>{
 if(e.target.closest('main')&&!e.target.matches('.teamCapacity'))scheduleEdit()
},true)
window.addEventListener('blur',()=>{if(pendingEdit)flushEdits().catch(e=>toast(e.message))})
function weightField(obj,k,mod,base){
 const title=t('自定义','Custom')+' '+mod
 const label=v=>(v||t('默认 ','Default ')+base)+' ×'
 const idx=bind(el=>{el.nextElementSibling.textContent=label(el.value)})
 return field(obj,k,title,'decimal',label(obj[k])).replace('(this)"','(this);handlers['+idx+'](this)"')
}
function exchangeBar(kind,extra=''){
 const title=kind==='pool'?t('图池','Mappool'):t('规则','Rules')
 return row(B(t('导入','Import ')+title+' JSON',()=>transferPart(kind,false),'small')+B(t('导出','Export ')+title+' JSON',()=>transferPart(kind,true),'plain small')+extra,'partTools')
}
function transferPart(kind,out){
 const isPool=kind==='pool',d=$('dialog')
 const obj=isPool?{pool:g.pool,qualFM:!!g.qualFM,factors:g.factors,hdFactors:g.hdFactors,q:g.q,stage:g.name}:{common:p.common,ez:p.ez,nf:p.nf,score:p.score}
 const v={json:out?JSON.stringify({kind,version:appVersion,data:obj}):''}
 d.innerHTML='<h2>'+(isPool?t('图池 JSON','Mappool JSON'):t('规则 JSON','Rules JSON'))+'</h2>'+field(v,'json','','area')+'<footer>'+B(t('关闭','Close'),()=>d.close())+B(out?t('复制','Copy'):t('导入','Import'),async()=>{
 const box=d.querySelector('textarea')
 if(out){box.select();document.execCommand('copy');return}
 const file=JSON.parse(box.value,(k,v)=>['__proto__','constructor','prototype'].includes(k)?undefined:v)
 const data=file.data
 if(file.kind!==kind||!data)throw Error('Invalid JSON type')
 const current=copy(p),index=j
 if(isPool){
 if(data.q!==g.q||typeof data.pool!=='string'||!data.pool.trim())throw Error(t('图池类型不一致','Mappool type mismatch'))
 const previous=g.qualFM
 try{g.qualFM=!!data.qualFM;poolText(parsePool(data.pool,g.q),g.q)}finally{g.qualFM=previous}
 for(const weights of [data.factors,data.hdFactors])for(const value of Object.values(weights||{}))if(value&&!(+value>0&&+value<10000))throw Error('Invalid multiplier')
 Object.assign(current.stages[index],{pool:data.pool,qualFM:!!data.qualFM,factors:data.factors||{},hdFactors:data.hdFactors||{}})
 delete current.stages[index].lists
 }else{
 if(!data.common?.opt||!(+data.ez>0)||![0,3].includes(data.score))throw Error('Invalid rules')
 const mergeKnown=(dst,src)=>Object.fromEntries(Object.entries(dst).map(([k,v])=>[k,Object.hasOwn(src,k)?src[k]:v]))
 current.common={...mergeKnown(p.common,data.common),opt:mergeKnown(p.common.opt,data.common.opt)}
 current.ez=data.ez;current.nf=!!data.nf;current.score=data.score
 }
 d.close()
 if(!await compatible(file.version))return
 modal(t('确认替换？','Replace?'),isPool?data.stage+' → '+g.name:t('本赛事的裁判规则、计时和倍率将更新。','This will replace the referee rules, timers and multipliers.'),async()=>{
 const saved=isSaved();openP(current,step,index);if(saved)await save(!$('main [data-verification="delayed"]'))
 })
 },'primary')+'</footer>'
 d.showModal()
}


