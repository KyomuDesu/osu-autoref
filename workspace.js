function stageTabs(){
 return row(p.stages.map((s,i)=>B(s.name,()=>changeStage(i),j==i?'small active':'small plain')).join(''),'stageTabs')
}
function orders(){
 let c=p.common
 return '<div class="order-row">'+(c.protect==='private'?['Ban']:['Ban','Protect']).map((name,i)=>row('<strong>'+name+'</strong>'+choice(c,i?'protectPattern':'pattern',opts('ABAB','ABBA')))).join('')+'</div>'
}
function rulesPage(){
 let c=p.common,o=c.opt
 c.sameEZ??=true;c.perMap??=p.stages.some(s=>Object.keys(s.factors||{}).length>0);c.ezhd??=p.ez
 let policies={paired:t('高点选先 Pick 后 Ban 或先 Ban 后 Pick','Winner chooses first Pick or first Ban'),ref:t('Roll 后裁判录入','Referee after rolls'),split:t('高点定 Pick 顺序，低点定 Ban 顺序','High decides Pick'),reverse:t('高点定 Ban 顺序，低点定 Pick 顺序','High decides Ban'),choose:t('高点任选一项，另一项归对方','Winner chooses one right'),both:t('高点决定两项','Winner decides both'),direct:t('高点先选，低点先禁','High picks, low bans'),fixed:t('固定先手','Fixed')}
 let state={policy:c.order=='fixed'?'fixed':c.order=='high'?'direct':c.reverse?'reverse':c.roll_policy}
 let html=line(t('Roll 决定权','Roll priority'),field(state,'policy','',policies,'',()=>{
  let k=state.policy;c.order=k=='fixed'?'fixed':k=='direct'?'high':'choice';c.roll_policy=['both','choose','ref','paired'].includes(k)?k:'split';c.reverse=k=='reverse';refresh()
 }),'')
 html+=line(t('允许队员代 Pick','Allow team members to pick'),flag(o,'team_pick'))
 html+=line(t('重赛核对原阵容','Check replay roster'),flag(o,'lock_replay'))
 html+=line(t('允许 EZ','Allow EZ'),flag(o,'allow_ez'))
 if(o.allow_ez){
 html+=line(t('TB 启用 EZ 倍率','Use EZ multipliers on TB'),flag(c,'tbWeight'))
 html+=line(t('单图倍率','Per-map multipliers'),flag(c,'perMap'))+line(t('EZ 与 EZHD 共用倍率','Same EZ and EZHD multiplier'),flag(c,'sameEZ'))
 html+=line(t('默认倍率','Default multipliers'),row(slim(p,'ez','EZ','text')+(c.sameEZ?'':slim(c,'ezhd','EZHD','text'))))
 }
 let sides={red:t('红方','Red'),blue:t('蓝方','Blue')}
 if(c.order=='fixed')for(let k of ['pick','ban'])html+=line(k=='pick'?t('先选','First pick'):t('先禁','First ban'),choice(c,k,sides))
 html+=line(t('保图先手','First protect'),choice(c,'protect',{pick:t('跟 Pick','Follow Pick'),ban:t('跟 Ban','Follow Ban'),...sides,private:t('裁判录入','Referee entry')}))
 for(let [k,n,name] of [['pick_limit','nm_limit','Double Pick'],['ban_limit','nm_ban','Double Ban']]){
  let v={limit:o[k],except:o[n]===0}
  html+=line(name,row(field(v,'limit','',{1:t('不允许','Disallow'),2:t('最多 2 次','Up to 2'),3:t('最多 3 次','Up to 3'),0:t('不限','Unlimited')},'',()=>{o[k]=v.limit;if(!v.except)o[n]=v.limit;refresh()})+(o[k]?field(v,'except',t('NM 例外','Exclude NM'),'check','',()=>{o[n]=v.except?0:o[k];refresh()}):'')),k=='pick_limit'?'':'')
 }
 if(o.protect_group)html+=line(t('旧规则 · 禁止 Ban 掉每组最后一张图','Legacy · Keep one map per mod'),flag(o,'protect_group'))
 if(p.stages.some(s=>!s.q)){
  o.fm_min=Math.max(Math.min(p.size,2),Math.min(p.size,o.fm_min||2))
  let quota=p.size<4?badge(['','1 Mod','HD + HR','HD + HR · ≤ 1 NM'][p.size]):choice(o,'fm_min',Object.fromEntries(Array.from({length:p.size-1},(_,i)=>[i+2,(i+2)+' Mod'+(o.ezhd_two?'':' · ≤ '+(p.size-i-2)+' NM')])))
  html+=line('FreeMod · '+p.size+'v'+p.size,quota,p.size>=4?t('每队至少 1 HD 和 1 HR','At least 1 HD and 1 HR per side'):'')
  if(p.size>1&&o.allow_ez)html+=line(t('EZHD 计两个 Mod，不代替 HD','EZHD counts twice, not as HD'),flag(o,'ezhd_two'))
  if(p.size>1)html+=(o.allow_ez?line(o.ezhd_two?t('EZ 可代替 HD','EZ as HD'):t('EZ / EZHD 可代替 HD','EZ / EZHD as HD'),flag(o,'ez_as_hd')):'')+line(t('HDHR 计入 HR','HDHR as HR'),flag(o,'combo_as_hr'))
 }
 return html
}
function poolPage(details){
 let o=p.common.opt
 const weighted=s=>/\[FM\]\s*\d/.test(s.pool)||p.common.tbWeight&&!s.q&&/\[TB\]\s*\d/.test(s.pool)
 let out=details?row(p.stages.map((v,i)=>weighted(v)?B(v.name,()=>changeStage(i),i===j?'small active':'plain small'):'').join(''),'stageTabs'):stageTabs()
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
    rows.push(line(id,row(weightField(g.factors,l,split?'EZ':'EZ/EZHD',p.ez)+(split?weightField(g.hdFactors,l,'EZHD',p.common.ezhd||p.ez):'')),l))
   }
  }
  return out+rows.join('')
 }
 out+=poolEditor()
 if(weighted(g)){
  let saved=db.profiles.some(x=>x.id===p.id)
  if(o.allow_ez&&p.common.perMap&&saved&&g.pool&&g.pool!='!invalid')out+=line(t('单图倍率','Map multipliers'),B(t('查看谱面列表 →','View maps →'),()=>navigate(10),'small'))
 }
 return out
}
function timePage(){
 let c=p.common,o=c.opt
 let exp={random:t('自动随机抽取可用图','Auto-draw an available map'),transfer:t('移交对方，再超时找裁判','Transfer once, then referee'),ref:t('呼叫裁判','Call referee')}
 let out='<div class="time-line labels"><span></span><span>'+t('时限（秒）','Limit (s)')+'</span><span>'+t('超时后','On expiry')+'</span></div>'
 for(let k of ['ban','pick','protect'])out+='<div class="time-line"><strong>'+k[0].toUpperCase()+k.slice(1)+'</strong>'+(k=='pick'?slim(c,'draft'):slim(o,k+'_seconds'))+field(o,k+'_expire','',k=='pick'?exp:{skip:t('放弃本次机会','Skip this turn'),...exp})+'</div>'
 out+=line(t('准备时间（秒）','Ready time (s)'),row(slim(c,'ready',t('普通图','Regular'))+slim(o,'tb_seconds','TB')))
 out+=line(t('准备超时','Ready timeout'),choice(o,'force',{false:t('呼叫裁判','Call referee'),true:t('阵容齐全时强开','Force with valid lineup')}))
 out+=line(t('资格赛 !timeout','Qualifier !timeout'),row(slim(o,'qual_pause_count',t('每人每场','Per player'))+slim(o,'qual_pause_seconds',t('秒','Seconds'))),t('每完成两张常规图，在下一张准备时提醒。','Reminder after every two regular maps, before the next.'))
 out+=line(t('正赛 !timeout','Match !timeout'),row(slim(o,'pause_count',t('每队每场','Per side'))+slim(o,'per_game',t('每队每图次数','Per team per map'))+slim(o,'pause_seconds',t('秒','Seconds'))))
 out+=line(t('允许队员申请暂停','Team members may request timeout'),flag(o,'team_timeout'))
 out+=line(t('TB 禁用暂停','Disable timeout on TB'),flag(o,'no_tb_timeout'))
 out+=line(t('正赛提醒间隔（秒）','Match reminder interval (s)'),slim(o,'reminder'),t('提示 !timeout 和 !ref，填 0 关闭。','Remind players about !timeout and !ref. Set 0 to disable.'))
 return out
}
function dcPage(){
 let o=p.common.opt,selection={mode:!o.auto_abort?'off':o.percentage?(o.abort_seconds?'both':'ratio'):'time'}
 let v=selection.mode
 return line(t('掉线时执行 !mp abort','Disconnect · !mp abort'),choice(selection,'mode',{time:t('秒数','Time'),ratio:t('掉血时长占比','Hit length'),both:t('取较早者','Earlier'),off:t('仅提醒','Notify')},()=>{let k=selection.mode;o.auto_abort=k!='off';o.percentage=['ratio','both'].includes(k)?15:0;o.abort_seconds=k=='ratio'?0:30;refresh()}))+
 (v!='off'?line(t('从开图算起','From map start'),row((v!='ratio'?slim(o,'abort_seconds',t('秒','Seconds')):'')+(v!='time'?slim(o,'percentage','%'):'')),o.percentage?t('按掉血时间计算需要 OAuth','OAuth required for hit length'):''):'')+
 ''
}
function gameTitle(m){
 if(g.q)return 'Lobby '+m.room
 let names=['red','blue'].map(k=>p.size>1?m[k+'Name']:m[k].split(/[\n,，]/)[0])
 return names.every(Boolean)?names.map(n=>'('+n.trim()+')').join(' vs '):t('待定对阵','Unassigned')
}
function makeReset(m){
 const next=gameFrom(stage(),{sid:g.sid,isReset:true,resetOf:m.id})
 for(const k of ['red','blue','redName','blueName','mult','tz'])next[k]=m[k]
 p.games.push(next)
 chooseGame(next)
}
function gameInUse(m){
 return !endedDesk()&&state.game_ref?.profile===p.id&&state.game_ref.id===m.id
}
function removeGame(m,label){
 if(gameInUse(m))return toast(t('请先断开这场比赛','Disconnect this match first'))
 const d=$('dialog')
 const detail=m.active?t('只删除日程，保留配对和比分。','The pairing and score will be kept.'):t('只删除这场日程，保留比赛记录和日志。','Match records and logs will be kept.')
 const when=m.scheduled?' · '+m.date+' '+m.time+' '+m.tz:''
 d.innerHTML='<h2>'+t('删除场次？','Delete match?')+'</h2><b>'+E(g.name+' · '+label+when)+'</b><p>'+detail+'</p><footer>'+
 B(t('取消','Cancel'),()=>d.close(),'cancel-game')+
 B(t('删除场次','Delete match'),async()=>{
  d.close()
  if(!p.games.includes(m)||gameInUse(m))return
  const old=p.games,current=p.current
  p.games=old.filter(v=>v!==m).map(v=>v.resetOf===m.id?{...v,resetOf:null}:v)
  if(current===m.id)p.current=''
  try{await save()}catch(e){p.games=old;p.current=current;throw e}
  if(editingGame===m){editingGame=null;windowData.channel=''}
  refresh()
  toast(t('场次已删除','Match removed'))
 },'remove confirm-game')+'</footer>'
 d.showModal()
 d.querySelector('.cancel-game').focus()
}
function matchList(){
 let list=p.games.filter(x=>x.sid==g.sid)
 let cap=/^(?:RO|Round of )(16|32|64|128)$/.exec(g.name)
 let out=repoBar()+stageTabs()+pairPanel()+row(B(t('＋ 新建比赛','＋ New match'),()=>newGame(),'primary')+B(t('导入场次','Import match'),()=>exchangeGame(),'small')+(cap&&!list.length?B(t('创建 ','Create ')+(+cap[1]/2)+t(' 个场次',' fixtures'),async()=>{for(let i=0;i<+cap[1]/2;i++)p.games.push(gameFrom(stage(),{sid:g.sid}));await save();refresh()}):''),'gap')
 const fixtures=new Map(roundMatches(g).map(v=>[v.id,v]))
 return out+list.map((m,i)=>{
  let result=db.played?.find(v=>v.id==m.id&&v.profile==p.id)
  const score=fixtures.get(m.active)?.score
  let actions=gameInUse(m)?B(t('返回比赛','Match desk'),()=>go('live'),'small'):score?badge(score.join(' – ')):result?badge(g.q?t('结束','Done'):result.wins.red+' – '+result.wins.blue):B(t('安排 / 开赛 →','Open →'),()=>chooseGame(m),'small')
  if(g.resetEnabled&&!m.isReset&&!list.some(v=>v.isReset)&&m.red&&m.blue)
   actions=row(B('＋ Reset',()=>makeReset(m),'plain small')+actions)
  actions=row(B(t('导出 JSON','Export JSON'),()=>exchangeGame(m),'plain small')+actions)
  const label=(m.isReset?'Reset':String(i+1).padStart(2,'0'))+'　'+gameTitle(m)
  if(!gameInUse(m))actions=row(actions+B(t('删除','Delete'),()=>removeGame(m,label),'plain small delete-game'))
  return line(label,actions,m.scheduled?m.date+' '+m.time+' '+m.tz:t('未指定开赛时间','Unscheduled'))
 }).join('')
}
function gamePage(m){
 let F=(k,l,type='text',fn=null)=>field(m,k,l,type,'',fn)
 let out=line(t('开赛时间','Start'),choice(m,'scheduled',{false:t('到齐开始','On arrival'),true:t('指定时间','Scheduled')}))
 if(m.scheduled){
  out+=row(F('date',t('日期','Date'),'date')+F('time',t('时间','Time'),'time')+F('tz',t('时区','Zone'),opts(...db.zones)),'gap')
  if(!g.q)out+=line(t('到场要求','Check-in'),choice(m,'full',{true:t('上场人数和队长','Lineup & captains'),false:t('仅队长','Captains')}))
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
  out+=grid(['red','blue'].map(k=>'<div class="team '+k+'"><b>'+t(k=='red'?'红方':'蓝方',k=='red'?'Red':'Blue')+'</b>'+(Object.keys(p.bank||{}).length?rosterSelect(k,p.bank,''):'')+(p.size>1?F(k+'Name',t('队名','Name')):'')+F(k,t('名单 · 队长在首行','Roster · captain first'),'area')+'</div>').join(''),'gap')
 }
 return out+'<details class="pref"><summary>'+t('个人倍率与已有房号','Player multipliers & existing room')+'</summary>'+F('mult',t('个人倍率 · 例如 Kyomu = 1.1','Player = 1.1'),'area')+F('channel',t('已有房号 · 留空新建','Room ID · blank creates one'))+'</details>'
}
function numericHint(){
 return t('每行一人。纯数字游戏名写 @970，数字 UID 写 #970。','One per line. Use @970 for a numeric username and #970 for a UID.')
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
 return '<div class="score">'+E((p.short||p.name)+': '+name)+'</div>'+line(t('开始','Start'),E(m.scheduled?m.date+' '+m.time+' '+m.tz:t('到齐后','On arrival')))+line(g.name,badge(g.q?'Qualifiers':'BO'+(1+2*g.actions.filter(k=>k=='pick').length)))+'<pre>'+E(g.q?m.rosters[m.room]:m.red+'\n—\n'+m.blue)+'</pre>'+
 row(B(t('检查配置 / API','Validate'),async()=>modal(t('检查通过','Validated'),(await api('verify',{p,j,auth})).join('\n')))+(p.sample?'':db.account?B(t('连接房间','Go live'),()=>modal(t('确认邀请？','Confirm invitations'),(m.channel||((p.short||p.name)+': '+name))+'\n\n'+(g.q?m.rosters[m.room]:[m.red,m.blue].map(r=>p.invite=='captains'?r.split(/[\n,，]/)[0]:r).join('\n')),()=>start('live')),'primary'):B(t('登录后开赛','Sign in to start'),()=>go('login'),'primary')),'gap')
}
function edit(){
 let m=currentGame()
 if((step==8||step==9)&&!m)step=7
 let title=[t('赛事信息','Tournament'),t('赛制与人数','Format'),t('安排每一轮','Plan the stages'),t('导入图池','Add beatmaps'),t('裁判规则','Referee rules'),t('计时与暂停','Timers'),t('掉线处理','Disconnects'),p.name,t('安排比赛','Schedule a match'),t('准备开赛','Ready to start'),g.name+' · EZ'][step]
 let sub=step==8||step==9?g.name+(m?.isReset?' · Reset':''):''
 let body=[overview,formatPage,stageEditor,()=>poolPage(false),rulesPage,timePage,dcPage,matchList,()=>gamePage(m),()=>reviewPage(m),()=>poolPage(true)][step]()
 if(isSaved()&&step<=3)return head('',title,'')+body
 if(isSaved()&&step>=4&&step<=6){
  const tabs=[4,5,6].map(i=>B(titleForRule(i),async()=>{await save();navigate(i)},step===i?'active small':'plain small')).join('')
  return row(tabs,'gap')+body
 }
 let back=()=>{if(step==0)go('home');else navigate(step==10?3:step-1)}
 let next=async()=>{
  if($('main :invalid'))return $('main :invalid').reportValidity()
  if(step==0&&!p.name.trim())throw Error(t('请填写赛事全名','Enter a name'))
  if(step==1){
   if(!Number.isInteger(p.size)||!Number.isInteger(p.ts)||p.size<1||p.size>8||p.ts<p.size)throw Error('1 ≤ N ≤ 8, TS ≥ N')
   if(['swiss','group'].includes(p.format)&&!p.stages.some(s=>s.kind==p.format)){step=2;roundTemplate();return}
  }
  if(step==3&&p.stages.some(s=>s.pool=='!invalid'))throw Error(t('先修正图池中的 ID','Fix the invalid map IDs first'))
  if(step==6||step==8||step==10)await save()
  navigate(step==10?3:step+1)
 }
 return stepBar()+head(step<7&&!db.profiles.some(x=>x.id==p.id)?'0'+(step+1)+' / 07':'',title,sub)+body+
 (step==7?'':'<footer>'+B(step==8?t('取消','Cancel'):t('← 返回','← Back'),back,'plain')+(step==9?'':B(step==6?t('保存并安排比赛','Save & schedule'):step==10?t('保存倍率','Save weights'):step==8?t('保存并核对','Save & review'):t('下一步 →','Next →'),next,'primary'))+'</footer>')
}
function exchangeGame(m){
 const el=$('dialog'),v={text:m?JSON.stringify({schema:1,stage:g.name,qualifier:g.q,match:m},null,2):''}
 el.innerHTML='<h2>'+t('场次 JSON','Match JSON')+'</h2>'+field(v,'text','','area')+'<footer>'+B(t('关闭','Close'),()=>el.close())+B(m?t('复制','Copy'):t('导入','Import'),async()=>{
 const box=el.querySelector('textarea')
 if(m){box.select();document.execCommand('copy');return}
 const data=JSON.parse(box.value)
 if(data.schema!==1||data.qualifier!==g.q||!data.match||data.stage!==g.name)throw Error(t('请选择相同阶段','Select the matching stage'))
 const item=gameFrom(stage(g.q),{sid:g.sid})
 for(const k of [...Object.keys(item),'walkins'])if(!['id','sid','channel'].includes(k)&&Object.hasOwn(data.match,k)){
 const val=data.match[k]
 if(val===null||typeof val!==(k==='walkins'?'boolean':typeof item[k])||Array.isArray(val)!==Array.isArray(item[k]))throw Error(k)
 item[k]=val
 }
 item.channel=''
 el.close();p.games.push(item);chooseGame(item);await save()
 },'primary')+'</footer>'
 el.showModal()
}
function titleForRule(i){return [t('裁判规则','Rules'),t('计时与暂停','Timers'),t('掉线处理','Disconnects')][i-4]}
let ruleSave
function persistRules(){
 if(screen!=='edit'||!isSaved()||step<4||step>6)return
 const profile=p
 clearTimeout(ruleSave)
 ruleSave=setTimeout(()=>{if(p===profile)save(true).catch(e=>toast(e.message))},180)
}
document.addEventListener('change',persistRules)
document.addEventListener('click',e=>{if(e.target.closest('main button'))persistRules()},true)
function weightField(obj,k,mod,base){
 const title=t('自定义','Custom ')+mod
 const label=v=>(v||t('默认 ','Default ')+base)+' ×'
 const idx=bind(el=>{el.nextElementSibling.textContent=label(el.value)})
 return field(obj,k,title,'decimal',label(obj[k])).replace('(this)"','(this);handlers['+idx+'](this)"')
}


