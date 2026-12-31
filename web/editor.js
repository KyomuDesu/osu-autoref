let unlocked=false,editingGame=null,dragged=null
const txt=(zh,en)=>E(t(zh,en))
const pages=()=>[t('赛事信息','Tournament'),t('上场人数与计分','Players & scoring'),t('阶段编排','Stages'),t('录入图池','Mappools'),t('裁判规则','Rules'),t('计时与暂停','Timers'),t('掉线处理','Disconnects'),t('比赛日程','Matches'),t('安排比赛','Schedule'),t('核对开赛','Review'),t('谱面倍率','Map multipliers')]
function choice(obj,k,options,on=refresh){
 return '<div class="segments">'+Object.entries(options).map(([val,name])=>B(name,()=>{obj[k]=typeof obj[k]=='boolean'?val==='true':typeof obj[k]=='number'?+val:val;on()},String(obj[k])==val?'picked':'')).join('')+'</div>'
}
const line=(label,control,desc='')=>'<div class="setting"><div><strong>'+E(label)+'</strong><small>'+E(desc)+'</small></div>'+control+'</div>'
const slim=(obj,k,n='',type='number')=>field(obj,k,n,type)
const flag=(obj,k)=>'<button role="switch" aria-checked="'+!!obj[k]+'" class="toggle '+(obj[k]?'on':'')+'" onclick="handlers['+bind(()=>{obj[k]=!obj[k];refresh()})+']()"><span></span></button>' 
function navigate(i){
 if(i!==step)clearExits()
 if(step===8&&i!==8&&i!==9&&editingGame){
  const saved=db.profiles.find(x=>x.id===p.id)?.games?.find(m=>m.id===editingGame.id)
  const index=p.games.indexOf(editingGame)
  if(index>=0){
   if(saved)p.games[index]=copy(saved)
   else p.games.splice(index,1)
  }
  p.current=''
  editingGame=null
  windowData.channel=''
 }
 if(screen==='edit'&&i>=4&&i<=6&&$('main .rulePane')&&!$('dialog').open){
  if(i===step)return
  const old=step,nav=$('.rulesNav'),from=markerRect(nav.querySelector('.selected'))
  const pane=$('.rulePane')
  const next=[rulesPage,timePage,dcPage][i-4]
  // Only the pane owns handlers registered after the initial render.
  handlers.length=ruleHandlerBase
  step=i
  document.body.dataset.step=i
  pane.innerHTML=next()
  nav.querySelectorAll('button').forEach((b,k)=>{
   b.querySelector('i')?.remove()
   b.className=k===i-4?'selected':'plain'
  })
  $('main').scrollTop=0
  labelToggles()
  if(!reduceMotion())slideRules({page:old,selected:from})
  return
 }
 step=i;screen='edit';draw()}
let ruleHandlerBase=0
function labelToggles(){
 document.querySelectorAll('.toggle').forEach(el=>el.setAttribute('aria-label',el.closest('.setting').querySelector('strong').textContent))
}
const grandFinal=s=>!s.q&&(s.gf||/^(gf|grand finals?)$/i.test(s.name.trim()))
function syncLineup(profile){
 const n=profile.size, o=profile.common.opt
 const capacity=Number(profile.ts)
 profile.ts=Math.min(16,Math.max(n,Number.isInteger(capacity)?capacity:n))
 // Only formats with four or more players offer a configurable FM minimum.
 o.fm_min=n<4?Math.min(n,2):Math.min(n,Math.max(2,Number.isInteger(o.fm_min)?o.fm_min:2))
}
function setupProfile(){
 initRounds(p)
 for(const s of p.stages){s.pool??='';s.factors??={};if(s.q&&(/\[FM\]/.test(s.pool)||s.lists?.FM?.trim()))s.qualFM=true}
 let base=p.stages.find(s=>!s.q)||p.stages[0]
 if(!p.common){
  let o={...db.opt,...base.opt,makeups:true,notify_dc:true,roll_seconds:45,auto_abort:true,combo_as_hr:true,ez_as_hd:true}
  if(!p.version&& !db.profiles.some(v=>v.id==p.id))Object.assign(o,{pick_limit:0,ban_limit:0,nm_limit:0,nm_ban:0,team_pick:true,team_ban:true,team_timeout:true,lock_replay:true,abort_count:1})
  if(!p.version&&!db.profiles.some(v=>v.id===p.id)){
   o.ban_seconds=120;o.pause_count=2
   o.qual_pause_count=1
   o.qual_pause_seconds=120
  }
  p.common={tbWeight:!p.version&&!db.profiles.some(v=>v.id===p.id),opt:o,ready:base.ready,draft:base.draft,order:base.order,reverse:base.reverse,protect:base.protect,pick:base.pick,ban:base.ban,roll_policy:'split',pattern:base.pattern||'ABBA',protectPattern:base.pattern||'ABBA'}
 }
 if(!p.games){
  p.games=[]
  for(let s of p.stages){
   if(s.q){for(let room of Object.keys(s.rosters))p.games.push(gameFrom(s,{room}))}
   else if(s.red||s.blue||s.scheduled)p.games.push(gameFrom(s))
  }
 }

 syncLineup(p)
 p.common.opt.qual_reminder??=2
 p.common.opt.auto_team_timeout??=false
 p.common.opt.qual_pause_count??=p.common.opt.pause_count??1
 p.common.opt.qual_pause_seconds??=p.common.opt.pause_seconds??120
 Object.assign(p.common.opt,{allow_skip:false,global_pick:false,grace:0,personal:false,tb_pause:false,makeups:true})
 if(p.version!==9){
  for(let s of p.stages){
   let group=''
   for(let line of s.pool.split('\n')){
    if(line.startsWith('['))group=line.slice(1,-1).toLowerCase()
    else if(/^\d+$/.test(line)&&!s.factors[line]){
     let factor=p.common.opt[group+'_ez']||s.ez
     if(factor)s.factors[line]=factor
    }
   }
   s.ez=''
  }
  p.common.opt.tb_ez=p.common.opt.fm_ez=''
 }

 p.version=9;p.mode=0;p.prefix=true;p.rules=[]
 for(let s of p.stages)s.name=s.name.replace(/^QF$/i,'Quarterfinals').replace(/^SF$/i,'Semifinals').replace(/^RO?(16|32|64|128)$/,'Round of $1')
 editingGame=null
}
function gameFrom(s,values={}){
 let m={id:cryptoId(),sid:s.sid,tz:p.tz,channel:''}
 for(let k of ['time','scheduled','full','date','penalties','room','red','blue','redName','blueName','rosters','mult'])m[k]=copy(s[k])
 return Object.assign(m,{walkins:true},nextSlot(),values)
}
function newGame(){
 const m=(p.sample&&p.games.find(x=>x.sid===g.sid))||gameFrom(stage(g.q),{sid:g.sid,room:g.room})
 if(!p.games.includes(m))p.games.push(m)
 chooseGame(m)
}
function chooseGame(m){
 p.current=m.id;editingGame=m;windowData.channel=m.channel||'';j=p.stages.findIndex(s=>s.sid==m.sid);navigate(8)
}
function currentGame(){return p.games.find(x=>x.id==p.current&&x.sid==g.sid)}
let previousPage='home';function goBack(){go(previousPage)}
function draw(keep=false){
 clearExits()
 let motion=captureView();let y=$('main').scrollTop
 // An open dialog still owns callbacks from the previous render.
 if(!$('dialog').open)handlers=[]
 if(p){initRounds(p);g=p.stages[j]}
 const language=zh?'zh':'en'
 if(document.documentElement.lang!==language){
  for(const entry of notices.values()){clearTimeout(entry.timer);entry.el.remove()}
  notices.clear()
  document.documentElement.lang=language
 }
 document.body.dataset.view=screen
 document.body.dataset.step=screen=='edit'?step:''
 applyAppearance()
 $('header').innerHTML=screen=='login'?'':row(B(arMark,()=>go('home'),'plain wordmark',true)+(screen==='live'?B(t('← 返回','← Back'),()=>endedDesk()||state.s?.phase==='done'?leaveDesk():go('home'),'plain small'):'')+(screen=='edit'?B(t('赛事库','Library'),()=>go('home'),'plain libraryLink'):'')+(screen=='edit'?'<span class="crumb">/</span><b class="currentName">'+E(p.short||p.name||t('新建赛事','New tournament'))+'</b>':''))+
 row((state.s&&(!endedDesk()||screen==='live'&&!state.s.closed)?(screen=='live'?'':B(t('返回比赛','Match desk'),()=>go('live'),'small'))+(state.s.closed||screen!=='live'?'': '<button class="danger"></button>' ):'')+(screen=='account'?B(t('返回','Back'),goBack,'small'):B('<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 6h16M4 12h16M4 18h16"/><g fill="var(--surface)"><circle cx="9" cy="6" r="2.1"/><circle cx="15" cy="12" r="2.1"/><circle cx="9" cy="18" r="2.1"/></g></svg>'+t('设置','Settings'),()=>{previousPage=screen;go('account')},'plain small',true)))
 let html=({login:loginScreen,account:settingsScreen,home:library,edit:edit,live:live}[screen])()
 renderTabs();drawRooms()
 $('main').innerHTML='<article>'+html+'</article>'
 $('main').scrollTop=keep?y:0
 if(screen==="home")bindProfileOrder()
 if(screen==="account")refreshUpdate()
 animateView(motion);if(screen=='live'){prev='';update()}
 if(screen=='login'){
  let pw=$('.access input[type=password]')
  const hint=()=>pw.placeholder=db.nick&&auth.nick==db.nick?'••••••••':''
  $('.access input').addEventListener('input',hint);hint()
  $(db.nick?'.sign':'.access input')?.focus()
 }
 ruleHandlerBase=handlers.length
 labelToggles()
 document.querySelectorAll('.stage-tab .delete').forEach(el=>{el.title=t('删除 ','Remove ')+el.previousElementSibling.textContent;el.setAttribute('aria-label',el.title)})
 if(screen=='edit'&&step==0)$('.identity').oninput=()=>$('#titlePreview').textContent=(p.short||p.name||'ZKC3')+': (Player A) vs (Player B)'
}
async function signIn(){
 let b=$('.sign');b.disabled=true;b.textContent=t('正在验证…','Verifying…')
 try{
  db.account=await api('login',auth);db.nick=auth.remember?db.account:'';auth.pw='';unlocked=true
  go(editing?'edit':'home')
  if(db.startup&&!Object.hasOwn(prefs,'autoUpdate'))startupDialogs()
 }finally{b.disabled=false;b.textContent=t('登录','Sign in')}
}
function loginScreen(){
 return '<div class="access"><div class="symbol">'+arMark+'</div><form onsubmit="event.preventDefault();run(signIn)">'+
 field(auth,'nick',t('游戏名','Username'))+field(auth,'pw',t('IRC 密码','IRC password'),'password')+
 field(auth,'remember',t('在此电脑上记住我','Remember me on this PC'),'check','',()=>{if(!auth.remember){auth.autoLogin=false;$('.access .check + .check input').checked=false}})+field(auth,'autoLogin',t('自动登录','Sign in automatically'),'check','',()=>{if(auth.autoLogin){auth.remember=true;$('.access .check input').checked=true}})+'<button type="submit" class="primary sign">'+t('登录','Sign in')+'</button></form>'+row(B(t('暂不登录','Skip for now'),()=>{unlocked=true;go(editing?'edit':'home')},'plain small')+B(zh?'English':'中文',()=>{zh=!zh;preference({lang:zh?'zh':'en'});draw()},'plain small'))+'</div>'
}
// Some WebView2 documents deny even access to the localStorage property.
let prefs={},previewTimer
function preference(values){Object.assign(prefs,values);return api('preferences',values).catch(e=>toast(e.message))}
let alertContext,alertBuffer,alertSource,alertRequest=0
async function playBonk(level,id){
 const ctx=alertContext??=new AudioContext()
 if(ctx.state!=='running')await ctx.resume()
 alertBuffer??=ctx.decodeAudioData(Uint8Array.from(atob(localBonk),c=>c.charCodeAt(0)).buffer)
 const clip=await alertBuffer
 if(id!==alertRequest)return
 let peak=0
 for(let ch=0;ch<clip.numberOfChannels;ch++){
  for(const v of clip.getChannelData(ch))peak=Math.max(peak,Math.abs(v))
 }
 if(!peak)throw Error('Silent alert')
 const gain=ctx.createGain()
 gain.gain.value=.96*Math.pow(level/100,.7)/peak
 alertSource?.stop()
 alertSource=ctx.createBufferSource()
 alertSource.buffer=clip
 alertSource.connect(gain).connect(ctx.destination)
 alertSource.start()
}
async function ring(){
 const volume=Math.min(100,Math.max(0,prefs.volume??50)),id=++alertRequest
 if(!volume){alertSource?.stop();return}
 if(localBonk){
  try{
   await Promise.race([playBonk(volume,id),new Promise((_,fail)=>setTimeout(()=>fail(Error('Audio unavailable')),700))])
   return
  }catch{if(id!==alertRequest)return;alertRequest++}
 }
 await api('ring',{volume}).catch(()=>{})
}
function previewVolume(v){prefs.volume=Number(v);clearTimeout(previewTimer);previewTimer=setTimeout(()=>{preference({volume:prefs.volume,sound:true});ring()},90)}
let updateTimer
function startupDialogs(){
 const d=$('dialog')
 if(state.s||d.open)return
 if(!Object.hasOwn(prefs,'autoUpdate')){
  if(!db.account)return
  d.innerHTML='<h2>'+t('自动更新','Automatic updates')+'</h2><p>'+t('更新前会自动备份当前程序和赛事数据。\n仅保留最近一次备份。','AutoRef backs up the app and tournament data before each update.\nOnly the latest backup is kept.')+'</p><label class="check"><input type="checkbox" checked>'+t('开启自动更新（推荐）','Enable automatic updates')+'</label><footer><button class="primary">'+t('确认','Confirm')+'</button></footer>'
  d.querySelector('button').onclick=()=>run(async()=>{
   const enabled=d.querySelector('input').checked
   prefs=await api('preferences',{autoUpdate:enabled,...(db.existingData?{}:{notesSeen:appVersion})})
   d.close()
   if(enabled)await api('app_update',{mode:'auto'})
   if(screen==='account')refresh()
   if(prefs.notesSeen!==appVersion)showReleaseNotes()
  })
  d.showModal()
 }else if(prefs.notesSeen!==appVersion)showReleaseNotes()
}
function releaseBody(text){
 return text.split(/\r?\n/).filter(line=>{
  const value=line.trim()
  return !/^#\s+/.test(value)
   && !/^Windows\s+x64\s*[·|•-]\s*(?:Pre-release|Release)$/i.test(value)
   && !/^\[使用说明\]\([^)]+\)\s*[·|•-]\s*\[反馈问题\]\([^)]+\)$/.test(value)
 }).join('\n').replace(/\[([^\]]+)\]\([^)]+\)/g,'$1').replace(/\*\*|\x60/g,'').trim()
}
function showReleaseNotes(){
 const d=$('dialog')
 if(d.open)return
 d.innerHTML='<h2>'+t('更新日志','Release notes')+' · v'+appVersion+'</h2><ul class="changeLog"></ul><footer><button class="plain">GitHub ↗</button><button class="primary" autofocus>'+t('关闭','Close')+'</button></footer>'
 const body=d.querySelector('.changeLog')
 for(const line of releaseBody(zh?releaseText.zh:releaseText.en).split(/\r?\n/)){
  if(!line.trim())continue
  const item=document.createElement('li')
  item.textContent=line.trim().replace(/^[-*] +/,'')
  body.append(item)
 }
 d.querySelector('.plain').onclick=()=>api('updates',{current:true})
 d.querySelector('.primary').onclick=()=>run(async()=>{prefs=await api('preferences',{notesSeen:appVersion});d.close()})
 d.showModal()
}
async function refreshUpdate(mode='status'){
 clearTimeout(updateTimer)
 const el=$('#versionCheck')
 if(!el)return
 const label=el.querySelector('small'),btn=el.querySelector('button')
 btn.disabled=true
 let info
 try{info=await api('app_update',{mode})}catch{info={state:'failed'}}
 if(!el.isConnected)return
 const v=info.version?'v'+info.version:''
 const labels={idle:'',current:t('已是最新版本','Up to date'),checking:t('正在检查…','Checking…'),downloading:t('正在下载 ','Downloading ')+v,ready:v+t(' 已就绪，退出后安装并重启',' ready. Install and restart on exit.'),available:t('发现新版 ','Available: ')+v,source:t('发现新版 ','Available: ')+v,failed:t('更新未完成，请检查网络或目录权限','Update failed. Check the network and folder permissions.')}
 label.textContent=labels[info.state]||labels.idle
 const pending=['checking','downloading'].includes(info.state)
 btn.disabled=pending||info.state==='ready'
 btn.textContent=info.state==='available'?t('下载更新','Download'):info.state==='source'?t('查看新版','View release'):info.state==='ready'?t('等待退出','On exit'):t('检查更新','Check for updates')
 btn.onclick=()=>info.state==='source'?api('updates'):refreshUpdate(info.state==='available'?'download':'check')
 if(pending)updateTimer=setTimeout(()=>refreshUpdate(),900)
}
function updateControls(){
 const enabled=prefs.autoUpdate!==false
 const toggle='<button class="toggle '+(enabled?'on':'')+'" role="switch" aria-label="'+t('自动更新','Automatic updates')+'" aria-checked="'+enabled+'" onclick="run(handlers['+bind(async()=>{
  const saved=await api('preferences',{autoUpdate:!enabled})
  prefs.autoUpdate=saved.autoUpdate
  await api('app_update',{mode:enabled?'disable':'auto'})
  draw(true)
 })+'])"><span></span></button>'
 return line(t('自动更新','Automatic updates'),toggle,t('启动时检查，退出时备份并安装，更新后自动重启。','Check on startup. Back up, install and restart on update.'))+
 '<div id="versionCheck" class="setting"><div><strong>AutoRef · Beta v'+appVersion+'</strong><small></small></div><button class="small" disabled>'+t('检查更新','Check for updates')+'</button></div>'
}
function settingsScreen(){
 const group=body=>'<div class="preferenceGroup">'+body+'</div>'
 return head('',t('设置','Settings'),'')+'<div class="preferences">'+
 group(
 line(t('裁判账号','Account'),db.account?B(t('退出并忘记密码','Sign out & forget'),async()=>{await api('logout');db.account=db.nick=auth.nick=auth.pw=auth.secret='';unlocked=false;go('login')},'small'):B(t('登录','Sign in'),()=>go('login'),'small'),db.account||t('离线模式','Offline'))+
 (state.s&&(!endedDesk()||screen==='live'&&!state.s.closed)?line(t('当前房间','Active room'),B(t('停止执裁','Stop refereeing'),()=>modal(t('停止执裁？','Stop refereeing?'),t('退出 IRC，保留房间和本地记录。','Leave IRC and keep the room open.'),leaveDesk),'small danger')):'')+
 apiForm(true))+
 group(
 appearanceRows()+
 line(t('界面语言','Interface language'),B(zh?'English':'中文',()=>{zh=!zh;preference({lang:zh?'zh':'en'});draw()},'small'))+
 line(t('裁判提示音','Referee alerts'),'<div class="audioControl"><input aria-label="'+t('裁判提示音','Referee alerts')+'" type="range" min="0" max="100" value="'+(prefs.volume??50)+'" oninput="previewVolume(this.value)"></div>'))+
 group(updateControls())+
 group(
 line(t('诊断与比赛记录','Match diagnostics'),B(t('导出日志','Export logs'),async()=>modal(t('文件已保存','Saved'),await api('export')),'small'),t('包含名单和房间聊天，请谨慎分享。','Includes rosters and room chat. Review before sharing.')))+'</div>'
}
function library(){
 let rooms=db.games.length?card(t('未结束的房间','Open rooms'),db.games.map(([key,ch,r])=>line(ch,row(B(t('归档','Archive'),()=>modal(t('归档本地记录？','Archive locally?'),ch,async()=>{await api('archive',{key});db.games=db.games.filter(a=>a[0]!==key);refresh()}),'plain small')+B(t('恢复','Resume'),()=>db.account?start('restore',key):go('login'),'small')),r)).join('')):''
 return (!auth.client&&!auth.hideApi?'<div class="qalert">'+t('建议配置 osu! OAuth，以便同步 MP 历史。','Set up osu! OAuth to sync match history.')+apiForm()+'</div>':'')+rooms+home()+B(t('从 GitHub 导入赛事','Import from GitHub'),()=>repoDialog(null),'plain small gap')
}
function isSaved(){return !!p&&db.profiles.some(x=>x.id===p.id)}
function stepBar(){
 if(step>=7||isSaved())return ''
 return '<div class="bar"><div style="width:'+(step+1)*100/7+'%"></div></div>'
}
function renderTabs(){
 const nav=$('nav.subnav')
 nav.hidden=screen!=='edit'||(!isSaved()&&step<7)
 if(nav.hidden)return
 const tabs=[[7,t('比赛','Matches')],[3,t('图池','Pools')],[2,t('阶段','Stages')],[4,t('赛事规则','Rules')],[0,t('基本信息','Profile')]]
 if(nav.lang!==document.documentElement.lang){
  nav.lang=document.documentElement.lang
  nav.innerHTML=tabs.map(([index,label])=>'<button type="button" data-tab="'+index+'">'+label+'</button>').join('')
  nav.onclick=e=>{
   const button=e.target.closest('button[data-tab]')
   if(!button||busy||Number(button.dataset.tab)===step)return
   const target=Number(button.dataset.tab)
   run(async()=>{await flushEdits();navigate(target)})
  }
 }
 const active=step===10?3:step>=7?7:step>=4?4:step===3?3:step===2?2:0
 for(const tab of nav.children){
  const selected=Number(tab.dataset.tab)===active
  tab.classList.toggle('here',selected)
  if(selected)tab.setAttribute('aria-current','page')
  else tab.removeAttribute('aria-current')
 }
}
function overview(){
 const names='<div class="identity">'+field(p,'name',t('赛事全名','Tournament name'))+field(p,'short',t('简称','Short name'))+'</div>'
 const language=
 line(t('房间播报','Room language'),choice(p,'lang',{en:'English',zh:'中文'}),'')
 const preview=
 '<div class="roomSample"><small>'+t('房名预览','Room preview')+'</small><b id="titlePreview">'+E(p.short||p.name||'ZKC3')+': (Player A) vs (Player B)</b></div>'
 if(!isSaved())return names+language+preview
 return '<div class="profileDetails" data-verification="delayed">'+section(t('赛事名称','Tournament'),names)+section(t('比赛房间','Lobby'),language+preview)+formatPage(true)+'</div>'+deleteButton(p)
}
function capacityField(profile,label){
 const update=bind((el,commit=false)=>{
  // A leading 1 can still become 10–16. Never persist an incomplete edit.
  if(!commit&&(el.value===''||el.value==='1'))return
  const n=el.valueAsNumber
  profile.ts=Number.isInteger(n)?Math.min(16,Math.max(profile.size,n)):profile.ts
  el.value=profile.ts
  updateStepCue(el)
  if(pendingEdit===profile)scheduleEdit()
 })
 return '<label class="field"><input type="number" class="teamCapacity" data-limit="'+stepLimit(profile.ts,profile.size,16)+'" aria-label="'+E(label)+'" min="'+profile.size+'" max="16" step="1" value="'+profile.ts+'" oninput="handlers['+update+'](this)" onchange="handlers['+update+'](this,true)" onblur="handlers['+update+'](this,true)"></label>'
}
function formatPage(grouped=false){
 const capacityLabel=t('队伍人数上限','Team Size')
 const roster=line(t('每队上场人数','Players per team'),choice(p,'size',Object.fromEntries(Array.from({length:8},(_,i)=>[i+1,i+1])),()=>{syncLineup(p);refresh()}))+
 (p.size>1?line(capacityLabel,capacityField(p,capacityLabel))+
 line(t('邀请','Invite'),choice(p,'invite',{all:t('全员','All'),captains:t('仅队长','Captains')})):'')+
 (p.size==1?line(t('对战模式','Team mode'),choice(p,'h2h',{false:'Team Vs',true:'Head-to-Head'})): '')
 const scoring=
 line(t('计分模式','Scoring'),choice(p,'score',{3:'ScoreV2',0:'Score'}),'osu!standard')+
 line('No Fail',choice(p,'nf',{true:t('强制','Required'),false:t('不强制','Optional')}))
 return grouped?section(t('上场阵容','Lineup'),roster)+section(t('计分规则','Scoring'),scoring):roster+scoring
}
function removeStage(i){
 if(p.stages.length==1)return toast(t('至少保留一个阶段','Keep at least one stage'))
 let s=p.stages[i]
 const games=p.games.filter(m=>m.sid===s.sid)
 if(games.some(gameInUse))return toast(t('请先断开该阶段的房间','Disconnect active rooms first'))
 const d=$('dialog')
 d.innerHTML='<h2>'+t('删除阶段？','Delete stage?')+'</h2><p>'+E(stageLabel(s))+' · '+games.length+t(' 场比赛',' matches')+'</p>'+purgeCheck()+'<footer>'+B(t('取消','Cancel'),()=>d.close())+B(t('删除阶段','Delete stage'),async()=>{
 const purge=$('#purgeRecords').checked,old=copy(p),index=j
 d.close()
 if(p.stages[i]!==s||p.stages.length<=1||games.some(gameInUse))return toast(t('阶段已变化，请重新确认','Stage changed. Please try again.'))
 p.stages.splice(i,1);p.games=p.games.filter(m=>m.sid!==s.sid)
 if(games.some(m=>m.id===p.current))p.current=''
 j=Math.max(0,Math.min(j-(i<j?1:0),p.stages.length-1));g=p.stages[j]
 try{if(isSaved())await save(true,purge?{profile:p.id,ids:games.filter(m=>db.profiles.find(x=>x.id===p.id)?.games?.some(y=>y.id===m.id)).map(m=>m.id)}:null)}
 catch(e){p=old;j=index;draw();throw e}
 draw()
 },'remove')+'</footer>'
 d.showModal()
}
function chip(k,i=-1){
 let text={ban:t('禁图','Ban'),protect:t('保图','Protect'),pick:t('选图','Pick')}[k]
 let add=i<0
 let click=bind(()=>{if(add)g.actions.push(k);else g.actions.splice(i,1);refresh()})
 return '<button class="piece '+(add?'source ':'placed ')+k+'" draggable="true" aria-label="'+text+(add?' +':' −')+'" ondragstart="dragStart(event,\''+k+'\','+i+')" ondragend="dragEnd()" data-at="'+i+'" onclick="handlers['+click+']()">'+(add?'＋ ':'')+text+'</button>'
}
function dragStart(e,k,i){dragged={k,i};e.dataTransfer.setData('text/plain',k);e.dataTransfer.effectAllowed=i<0?'copy':'move'}
function dragEnd(){dragged=null;document.querySelectorAll('.target').forEach(el=>el.classList.remove('target'))}
function dragOver(e){
 if(!dragged)return
 e.preventDefault()
 let el=e.target.closest('[data-at]')
 document.querySelectorAll('.target').forEach(x=>x.classList.remove('target'))
 if(el)el.classList.add('target')
}
function dropAt(e){
 e.preventDefault();if(!dragged)return
 let el=e.target.closest('[data-at]'),pos=el?Number(el.dataset.at)+(e.clientX>el.getBoundingClientRect().left+el.offsetWidth/2?1:0):g.actions.length
 let {k,i}=dragged
 if(i>=0){g.actions.splice(i,1);if(i<pos)pos--}
 g.actions.splice(pos,0,k);dragEnd();refresh()
}
function stageEditor(){
 let q=g.q,act=g.actions
 let bar=p.stages.map((s,i)=>'<span draggable="true" ondragstart="event.dataTransfer.setData(&quot;application/stage&quot;,'+i+')" ondragover="event.preventDefault()" ondrop="moveRound(event,'+i+')" class="stage-tab '+(i==j?'selected':'')+'">'+B(stageLabel(s),()=>changeStage(i),'plain')+B('×',()=>removeStage(i),'plain delete')+'</span>').join('')
 let add=()=>{let n=stage(false,'Round '+(p.stages.length+1));p.stages.push(n);changeStage(p.stages.length-1)}
 let out=row(bar+B('＋',add,'small'))+row(B(t('＋ 资格赛','＋ Qualifiers'),()=>{p.stages.unshift(stage(true));changeStage(0)},'plain small')+
 (!p.stages.some(s=>s.name==='Round of 32')?B('Round of 32 → Grand Finals',addElim,'plain small'):'')+
 '','stagePresets')
 out+='<div class="line"></div>'+row(field(g,'name',t('阶段名称','Stage name'))+field(g,'abbr',t('简称（选填）','Short name (optional)'))+(q?'':badge(t('正赛','Match'))+'<div class="grow"></div><b class="bo">BO'+(act.filter(a=>a=='pick').length*2+1)+'</b>'),'stageMetaRow')
 if(q)return out+line(t('资格赛 FM 图池','Qualifier FM'),'<button role="switch" aria-checked="'+!!g.qualFM+'" class="toggle '+(g.qualFM?'on':'')+'" onclick="handlers['+bind(()=>{if(g.qualFM&&(/\[FM\]/.test(g.pool)||g.lists?.FM?.trim()))return toast(t('请先清空 FM 图池','Clear FM maps first'));g.qualFM=!g.qualFM;if(g.lists)g.lists.FM??='';refresh()})+']()"><span></span></button>')+'<div class="qual-config">'+grid(field(g,'groups',t('房间组','Lobby groups'),'text','A4 = A1–A4 · C12 = C1–C12')+field(g,'extra',t('加赛房间','Extra lobbies'),'text','EX4 = EX1–EX4')+slim(g,'passes','Runs'),'gap')+'</div>'

 return out+row(['protect','ban','pick'].map(k=>chip(k)).join(''),'gap')+
 '<div class="tracklist" ondragover="dragOver(event)" ondrop="dropAt(event)">'+act.map(chip).join('')+'<b>TB</b></div>'+orders()
}
function moveRound(e,i){
 e.preventDefault()
 const k=e.dataTransfer.getData('application/stage')
 if(!k||!p.stages[+k])return
 p.stages.splice(i,0,p.stages.splice(+k,1)[0])
 j=p.stages.indexOf(g);refresh()
}
function addElim(){
 let list=p.stages.slice()
 let items=['Round of 32','Round of 16','Quarterfinals','Semifinals','Finals','Grand Finals'].map((name,i)=>{
  let n=list.findIndex(s=>name==='Grand Finals'?grandFinal(s):s.name==name)
  if(n>=0&&!(list[n].name=='Finals'&&!list[n].pool&&list[n].actions.join()==stage().actions.join()&&!p.games.some(m=>m.sid==list[n].sid)))return list.splice(n,1)[0]
  let s=n>=0?list.splice(n,1)[0]:stage(false,name)
  if(name==='Grand Finals'){s.gf=true;s.kind='knockout'}
  s.actions=[...Array(i<2?1:2).fill('ban'),...Array(i<2?4:i<4?5:6).fill('pick')]
  return s
 })
 p.stages=list.concat(items);initRounds(p);changeStage(list.length)
}
function apiForm(settings=false){
 return '<details class="pref" '+(!auth.client&&!auth.hideApi?'open':'')+'><summary>osu! API · OAuth</summary>'+(settings?'<div class="credentialFields">':'')+field(auth,'client','Client ID')+field(auth,'secret','Client secret','password')+row(field(auth,'rememberApi',t('保存到本机','Save on this PC'),'check')+field(auth,'hideApi',t('不再提示','Do not remind me'),'check')+B(t('保存','Save'),async()=>{
 if($('main :invalid'))return $('main :invalid').reportValidity()
 await api('api_credentials',{client:auth.client,secret:auth.secret,rememberApi:auth.rememberApi})
 await preference({rememberApi:auth.rememberApi,hideApi:auth.hideApi});refresh();toast(t('已保存','Saved'),'saved')
 },'small'))+(settings?'</div>':'')+'</details>'
}

function repoDialog(profile){
 const d=$('dialog'),v={repo:'',auto:false,...prefs.links?.[profile?.id]}
 d.classList.add('repoDialog')
 d.addEventListener('close',()=>d.classList.remove('repoDialog'),{once:true})
 d.innerHTML='<div class="repoLabel">GitHub</div><h2>'+E(profile?.name||t('导入赛事','Import tournament'))+'</h2>'+
 field(v,'repo',t('私有仓库','Private repository'),'text',t('格式为 owner/repo。先用 gh auth login 登录。','Use owner/repo. Sign in with gh auth login.'))+
 (profile?field(v,'auto',t('启动时更新此赛事','Refresh this tournament on launch'),'check'):'')+
 '<footer>'+B(t('取消','Cancel'),()=>d.close())+B(profile?t('保存','Save'):t('导入','Import'),async()=>{
 if(d.querySelector(':invalid'))return d.querySelector(':invalid').reportValidity()
 if(profile)prefs.links=await api('bind_repo',{profile:profile.id,...v})
 else{
 d.close()
 const bank=await guardedSync({repo:v.repo})
 if(!bank)return
 db.profiles=bank
 prefs=await api('preferences')
 }
 d.close();refresh()
 },'primary')+'</footer>'
 d.showModal()
}
function repoBar(){
 if(!isSaved()||p.sample)return ''
 const link=prefs.links?.[p.id]
 if(!link)return B(t('配置 GitHub','Connect GitHub'),()=>repoDialog(p),'small')
 return row(B('GitHub / '+link.repo,()=>repoDialog(p),'plain small')+B(t('↻ 更新','↻ Update'),()=>syncOptions(false),'small')+B(t('上传','Upload'),()=>syncOptions(true),'small'),'repoBar')
}
const appVersion='2.1.4'
function compatible(version){
 if(version===appVersion)return true
 return new Promise(resolve=>{
 const box=$('dialog')
 const back=()=>{box.close();api('updates');resolve(false)}
 box.oncancel=()=>resolve(false)
 box.addEventListener('close',()=>box.oncancel=null,{once:true})
 const show=last=>{
 box.innerHTML='<h2>'+t('版本不一致','Version mismatch')+'</h2><p>AutoRef '+appVersion+' · '+E(version||'legacy')+'</p><p>'+E(last?t('继续同步可能导致设置丢失或判罚错误。\n如选择继续，请自行承担兼容性风险。','Syncing may change rules or erase settings.\nContinue at your own risk.'):t('请双方都更新到最新版本后再同步。','Update both copies of AutoRef before syncing.'))+'</p><footer><button id="declineUpdate">'+(last?t('确认继续','Continue anyway'):t('暂不更新','Skip update'))+'</button><button class="primary" id="goUpdate">'+t('返回并更新','Back to update')+'</button></footer>'
 $('#declineUpdate').onclick=()=>{if(!last)return show(true);box.close();resolve(true)}
 $('#goUpdate').onclick=back
 }
 show(false);box.showModal()
 })
}
async function guardedSync(args){
 try{return await api('sync',args)}catch(e){
 if(!e.message.startsWith('VERSION|'))throw e
 const version=e.message.slice(8)
 if(await compatible(version))return await api('sync',{...args,accept:version})
 }
}
function syncOptions(upload){
 const d=$('dialog'),link=prefs.links[p.id],v={},id=p.id
 const list=[['games',t('比赛场次与名单','Matches and rosters')],['pools',t('图池与单图倍率','Mappools and map multipliers')],['rules',t('赛事规则与计时','Rules and timers')]]
 d.innerHTML='<h2>'+E((upload?t('上传至 ','Upload to '):t('更新自 ','Update from '))+link.repo)+'</h2>'+list.map(([k,title])=>{v[k]=!link.parts||link.parts.includes(k);return '<div class="syncOption">'+field(v,k,title,'check')+'</div>'}).join('')+'<footer>'+B(t('取消','Cancel'),()=>d.close())+B(upload?t('确认上传','Upload'):t('确认更新','Update'),async()=>{
 const parts=Object.keys(v).filter(k=>v[k]);if(!parts.length)return toast(t('请选择内容','Select content'))
 d.close();await syncEvent(id,upload,false,parts)},'primary')+'</footer>'
 d.showModal()
}
async function syncEvent(profile,upload=false,auto=false,parts=null){
 const link=prefs.links?.[profile]
 if(!link)return
 if(!auto)await save(true)
 const bank=await guardedSync({profile,upload,repo:link.repo,parts:parts||link.parts})
 if(!bank)return
 db.profiles=bank
 if(parts)link.parts=parts
 if(!auto){openP(db.profiles.find(x=>x.id===profile),7);toast(upload?t('已上传','Uploaded'):t('已更新','Updated'),'sync')}
 else if(screen==='home')refresh()
}
async function pullOnLaunch(){
 for(const [id,v] of Object.entries(prefs.links||{}))if(v.auto&&db.profiles.some(x=>x.id===id)){
 try{await syncEvent(id,false,true)}catch(e){toast(v.repo+' · '+e.message)}
 }
}



