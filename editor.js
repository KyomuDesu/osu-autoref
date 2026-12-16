let unlocked=false,editingGame=null,dragged=null
const txt=(zh,en)=>E(t(zh,en))
const pages=()=>[t('赛事信息','Tournament'),t('赛制与人数','Format'),t('阶段编排','Stages'),t('录入图池','Pools'),t('裁判规则','Rules'),t('计时与暂停','Timers'),t('掉线处理','Disconnects'),t('比赛日程','Matches'),t('安排比赛','Schedule'),t('核对开赛','Review'),t('谱面倍率','Map weights')]
function choice(obj,k,options,on=refresh){
 return '<div class="segments">'+Object.entries(options).map(([val,name])=>B(name,()=>{obj[k]=typeof obj[k]=='boolean'?val==='true':typeof obj[k]=='number'?+val:val;on()},String(obj[k])==val?'picked':'')).join('')+'</div>'
}
const line=(label,control,desc='')=>'<div class="setting"><div><strong>'+E(label)+'</strong><small>'+E(desc)+'</small></div>'+control+'</div>'
const slim=(obj,k,n='',type='number')=>field(obj,k,n,type)
const flag=(obj,k)=>'<button role="switch" aria-checked="'+!!obj[k]+'" class="toggle '+(obj[k]?'on':'')+'" onclick="handlers['+bind(()=>{obj[k]=!obj[k];refresh()})+']()"><span></span></button>' 
function navigate(i){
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
 step=i;screen='edit';draw()}
const grandFinal=s=>!s.q&&(s.gf||/^(gf|grand finals?)$/i.test(s.name.trim()))
const isOldReset=(profile,s)=>profile.format==='double'&&!s.q&&s.name==='Reset'&&profile.stages.filter(grandFinal).length===1
function mergeReset(){
 const gf=p.stages.find(grandFinal),old=p.stages.filter(s=>isOldReset(p,s))
 if(!gf||!old.length)return
 gf.gf=true
 p.reset=true
 for(const s of old){
  // Keep original data for old results and non-identical pools.
  ;(gf.resetArchive??=[]).push(s)
  if(!gf.pool.trim()&&s.pool.trim()){gf.pool=s.pool;gf.factors=copy(s.factors)}
  for(const game of p.games)if(game.sid===s.sid)Object.assign(game,{sid:gf.sid,isReset:true})
  gf.fixtures.push(...s.fixtures.map(m=>({...m,isReset:true,sourceStage:s.sid})))
 }
 p.stages=p.stages.filter(s=>!old.includes(s))
}
function setupProfile(){
 initRounds(p)
 let base=p.stages.find(s=>!s.q)||p.stages[0]
 if(!p.common){
  let o={...db.opt,...base.opt,makeups:true,notify_dc:true,roll_seconds:45,auto_abort:true,combo_as_hr:true,ez_as_hd:true}
  if(!p.version&& !db.profiles.some(v=>v.id==p.id))Object.assign(o,{pick_limit:1,ban_limit:1,nm_limit:0,nm_ban:0})
  if(!p.version&&!db.profiles.some(v=>v.id===p.id)){
   o.ban_seconds=120;o.pause_count=2
   o.qual_pause_count=1
   o.qual_pause_seconds=120
  }
  p.common={opt:o,ready:base.ready,draft:base.draft,order:base.order,reverse:base.reverse,protect:base.protect,pick:base.pick,ban:base.ban,roll_policy:'split',pattern:base.pattern||'ABBA',protectPattern:base.pattern||'ABBA'}
 }
 if(!p.games){
  p.games=[]
  for(let s of p.stages){
   if(s.q){for(let room of Object.keys(s.rosters))p.games.push(gameFrom(s,{room}))}
   else if(s.red||s.blue||s.scheduled)p.games.push(gameFrom(s))
  }
 }
 mergeReset()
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
 if(p.reset){const gf=p.stages.find(grandFinal);if(gf&&!p.stages.some(s=>s.resetEnabled))gf.resetEnabled=true;p.reset=false}
 p.version=9;p.mode=0;p.prefix=true;p.rules=[]
 for(let s of p.stages)s.name=s.name.replace(/^QF$/i,'Quarterfinals').replace(/^SF$/i,'Semifinals').replace(/^RO?(16|32|64|128)$/,'Round of $1')
 editingGame=null
}
function gameFrom(s,values={}){
 let m={id:cryptoId(),sid:s.sid,tz:p.tz,channel:''}
 for(let k of ['time','scheduled','full','date','penalties','room','red','blue','redName','blueName','rosters','mult'])m[k]=copy(s[k])
 return Object.assign(m,{walkins:true},nextSlot(),values)
}
function newGame(fixture=null){
 let m=fixture&&p.games.find(x=>x.active===fixture.id&&x.sid==g.sid)
 if(!m){
  m=gameFrom(stage(g.q),{sid:g.sid,room:g.room})
  if(fixture)Object.assign(m,{isReset:!!fixture.isReset,active:fixture.id,red:fixture.red,blue:fixture.blue,redName:fixture.a,blueName:fixture.b})
  if(p.sample)m=p.games.find(x=>x.sid==g.sid)||m
  if(!p.games.includes(m))p.games.push(m)
 }
 chooseGame(m)
}
function chooseGame(m){
 p.current=m.id;editingGame=m;windowData.channel=m.channel||'';j=p.stages.findIndex(s=>s.sid==m.sid);navigate(8)
}
function currentGame(){return p.games.find(x=>x.id==p.current&&x.sid==g.sid)}
let previousPage='home';function goBack(){go(previousPage)}
function draw(keep=false){
 let motion=captureView();let y=$('main').scrollTop
 handlers=[]
 if(p){g=p.stages[j];initRounds(p)}
 document.documentElement.lang=zh?'zh':'en'
 document.body.dataset.view=screen
 document.body.dataset.step=screen=='edit'?step:''
 let brand='<svg viewBox="0 0 32 32" width="29" height="29"><circle cx="16" cy="16" r="14" stroke="#18b99c" stroke-width="3" fill="none"/><path d="M2 17h8l4-8 5 14 4-9h7" stroke="#087763" stroke-width="3" fill="none"/></svg> AutoRef'
 $('header').innerHTML=screen=='login'?'':row(B(brand,()=>go('home'),'plain wordmark',true)+(screen=='edit'?B(t('赛事库','Library'),()=>go('home'),'plain small'):'')+(screen=='edit'?'<span class="crumb">/</span><b>'+E(p.short||p.name||t('新建赛事','New tournament'))+'</b>':''))+
 row((screen==='live'?B(t('← 返回','← Back'),()=>endedDesk()||state.s?.phase==='done'?leaveDesk():go('home'),'small'):'')+(state.s&&!endedDesk()?(screen=='live'?'':B(t('返回比赛','Match desk'),()=>go('live'),'small'))+(state.s.closed?'':B(state.s.manual?t('恢复自动','Automate'):t('人工接管','Take over'),()=>act('manual',{auth}),'danger')):'')+(screen=='edit'?B(t('保存','Save'),save,'plain small'):'')+(screen=='account'?B(t('返回','Back'),goBack,'small'):B('<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 6h16M4 12h16M4 18h16"/><g fill="white"><circle cx="9" cy="6" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="9" cy="18" r="2"/></g></svg>'+t('设置','Settings'),()=>{previousPage=screen;go('account')},'plain small',true)))
 let html=({login:loginScreen,account:settingsScreen,home:library,edit:edit,live:live}[screen])()
 renderTabs()
 $('main').innerHTML='<article>'+html+'</article>'
 $('main').scrollTop=keep?y:0
 animateView(motion);if(screen=='live'){prev='';update()}
 if(screen=='login'){
  let pw=$('.access input[type=password]')
  const hint=()=>pw.placeholder=db.nick&&auth.nick==db.nick?'••••••••':''
  $('.access input').addEventListener('input',hint);hint()
  $(db.nick?'.sign':'.access input')?.focus()
 }
 document.querySelectorAll('.toggle').forEach(el=>el.setAttribute('aria-label',el.closest('.setting').querySelector('strong').textContent))
 document.querySelectorAll('.stage-tab .delete').forEach(el=>{el.title=t('删除 ','Remove ')+el.previousElementSibling.textContent;el.setAttribute('aria-label',el.title)})
 if(screen=='edit'&&step==0)$('.identity').oninput=()=>$('#titlePreview').textContent=(p.short||p.name||'ZKC3')+': (Player A) vs (Player B)'
}
async function signIn(){
 let b=$('.sign');b.disabled=true;b.textContent=t('正在验证…','Verifying…')
 try{
  db.account=await api('login',auth);db.nick=auth.remember?db.account:'';auth.pw='';unlocked=true
  go(editing?'edit':'home')
 }finally{b.disabled=false;b.textContent=t('登录','Sign in')}
}
function loginScreen(){
 return '<div class="access"><div class="symbol">A</div><h1>AutoRef</h1><form onsubmit="event.preventDefault();run(signIn)">'+
 field(auth,'nick',t('游戏名','Username'))+field(auth,'pw',t('IRC 密码','IRC password'),'password')+
 field(auth,'remember',t('在此电脑上记住我','Remember me on this PC'),'check')+'<button type="submit" class="primary sign">'+t('登录','Sign in')+'</button></form>'+row(B(t('暂不登录','Skip for now'),()=>{unlocked=true;go(editing?'edit':'home')},'plain small')+B(zh?'English':'中文',()=>{zh=!zh;preference({lang:zh?'zh':'en'});draw()},'plain small'))+'</div>'
}
// Some WebView2 documents deny even access to the localStorage property.
let prefs={},soundEnabled=true,previewTimer
function preference(values){Object.assign(prefs,values);return api('preferences',values).catch(e=>toast(e.message))}
function ring(){if(soundEnabled)api('ring',{volume:prefs.volume??45}).catch(()=>{})}
function previewVolume(v){prefs.volume=Number(v);clearTimeout(previewTimer);previewTimer=setTimeout(()=>{preference({volume:prefs.volume});ring()},90)}
function toggleSound(){soundEnabled=!soundEnabled;preference({sound:soundEnabled});ring();refresh()}
function settingsScreen(){
 return head('AutoRef   /   Beta v1.1',t('设置','Settings'),'')+
 line(t('裁判账号','Account'),db.account?B(t('退出并忘记密码','Sign out & forget'),async()=>{await api('logout');db.account=db.nick=auth.nick=auth.pw=auth.secret='';unlocked=false;go('login')},'small'):B(t('登录','Sign in'),()=>go('login'),'small'),db.account||t('离线模式','Offline'))+
 line(t('界面语言','Interface language'),B(zh?'English':'中文',()=>{zh=!zh;preference({lang:zh?'zh':'en'});draw()},'small'))+
 apiForm()+
 (state.s&&!endedDesk()?line(t('当前房间','Active room'),B(t('停止执裁','Stop refereeing'),()=>modal(t('停止执裁？','Stop refereeing?'),t('退出 IRC，保留房间和本地记录。','Leave IRC and keep the room open.'),leaveDesk),'small danger')):'')+
 line(t('裁判提示音','Referee alerts'),'<button role="switch" aria-label="'+t('裁判提示音','Referee alerts')+'" aria-checked="'+soundEnabled+'" class="toggle '+(soundEnabled?'on':'')+'" onclick="toggleSound()"><span></span></button>'+'<input aria-label="Volume" type="range" min="0" max="100" value="'+(prefs.volume??45)+'" oninput="previewVolume(this.value)">')+
 line(t('诊断与比赛记录','Match diagnostics'),B(t('导出日志','Export logs'),async()=>modal(t('文件已保存','Saved'),await api('export')),'small'),t('包含名单和房间聊天，请谨慎分享。','Includes rosters and room chat.'))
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
   if(step===8&&editingGame){
    const saved=db.profiles.find(x=>x.id===p.id)?.games?.find(m=>m.id===editingGame.id)
    if(JSON.stringify(saved)!==JSON.stringify(editingGame))
     return modal(t('放弃未保存的场次修改？','Discard unsaved match changes?'),gameTitle(editingGame),()=>navigate(target))
   }
   navigate(target)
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
 return '<div class="identity">'+field(p,'name',t('赛事全名','Tournament name'))+field(p,'short',t('简称','Short name'))+'</div>'+
 line(t('房间播报','Room language'),choice(p,'lang',{en:'English',zh:'中文'}),'')+
 '<div class="roomSample"><small>'+t('房名预览','Room preview')+'</small><b id="titlePreview">'+E(p.short||p.name||'ZKC3')+': (Player A) vs (Player B)</b></div>'+(isSaved()?'<hr>'+deleteButton(p):'')
}
function formatPage(){
 return line(t('赛制','Format'),choice(p,'format',{single:t('单败','Single'),double:t('双败','Double'),swiss:t('瑞士轮','Swiss'),group:t('小组赛','Groups')}))+
 line(t('每队上场人数','Players per side'),choice(p,'size',Object.fromEntries(Array.from({length:8},(_,i)=>[i+1,i+1])),()=>{p.ts=Math.max(p.size,p.ts);refresh()}))+
 line(t('名单容量','Team capacity'),slim(p,'ts'),'')+
 line(t('邀请','Invite'),choice(p,'invite',{all:t('全员','Everyone'),captains:t('队长','Captains')}))+
 (p.size==1?line(t('对战模式','Team mode'),choice(p,'h2h',{false:'Team VS',true:'Head to Head'})): '')+
 line(t('计分模式','Scoring'),choice(p,'score',{3:'ScoreV2',0:'Score'}),'osu!standard')+
 line('No Fail',choice(p,'nf',{true:t('强制','Required'),false:t('不强制','Optional')}))+

 (p.format=='swiss'?line(t('瑞士轮数','Swiss rounds'),slim(p,'swissCount'),t('之后进入 Knockout 和 Finals','Followed by Knockout and Finals')):'')
}
function removeStage(i){
 if(p.stages.length==1)return toast(t('至少保留一个阶段','Keep at least one stage'))
 let s=p.stages[i]
 if(p.games.some(m=>m.sid==s.sid)||s.fixtures.length)return toast(t('已有场次，保留该阶段以免丢失记录','Stage has matches and cannot be removed'))
 p.stages.splice(i,1);changeStage(Math.min(j,p.stages.length-1))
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
 let bar=p.stages.map((s,i)=>'<span draggable="true" ondragstart="event.dataTransfer.setData(&quot;application/stage&quot;,'+i+')" ondragover="event.preventDefault()" ondrop="moveRound(event,'+i+')" class="stage-tab '+(i==j?'selected':'')+'">'+B(s.name||'—',()=>changeStage(i),'plain')+B('×',()=>removeStage(i),'plain delete')+'</span>').join('')
 let add=()=>{let n=stage(false,'Round '+(p.stages.length+1));p.stages.push(n);changeStage(p.stages.length-1)}
 let out=row(bar+B('＋',add,'small'))+row(B(t('＋ 资格赛','＋ Qualifiers'),()=>{p.stages.unshift(stage(true));changeStage(0)},'plain small')+
 (!['swiss','group'].includes(p.format)&&!p.stages.some(s=>s.name==='Round of 32')?B('Round of 32 → Grand Finals',addElim,'plain small'):'')+
 '','gap')
 out+='<div class="line"></div>'+row(field(g,'name',t('阶段名称','Stage'),'text','',refresh)+(q?'':field(g,'kind',t('类型','Type'),kinds(),'',refresh)+'<div class="grow"></div><b class="bo">BO'+(act.filter(a=>a=='pick').length*2+1)+'</b>'))
 if(q)return out+line(t('资格赛 FM 图池','Qualifier FM'),'<button role="switch" aria-checked="'+!!g.qualFM+'" class="toggle '+(g.qualFM?'on':'')+'" onclick="handlers['+bind(()=>{if(g.qualFM&&(/\[FM\]/.test(g.pool)||g.lists?.FM?.trim()))return toast(t('请先清空 FM 图池','Clear FM maps first'));g.qualFM=!g.qualFM;refresh()})+']()"><span></span></button>')+'<div class="qual-config">'+grid(field(g,'groups',t('房间组','Lobby groups'),'text','A4 = A1–A4　·　C12 = C1–C12')+field(g,'extra',t('加赛房间','Extra lobbies'),'text','EX4 = EX1–EX4')+slim(g,'passes','Runs'),'gap')+'</div>'
 const owner=p.stages.find(s=>s.resetEnabled)
 out+=line('Bracket reset',owner&&owner!==g?'<button disabled>'+E(owner.name)+'</button>':flag(g,'resetEnabled'))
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
function apiForm(){
 return '<details class="pref" '+(!auth.client&&!auth.hideApi?'open':'')+'><summary>osu! API · OAuth</summary>'+field(auth,'client','Client ID')+field(auth,'secret','Client secret','password')+row(field(auth,'rememberApi',t('保存到本机','Save on this PC'),'check')+field(auth,'hideApi',t('不再提示','Do not remind me'),'check')+B(t('保存','Save'),async()=>{
 if($('main :invalid'))return $('main :invalid').reportValidity()
 await api('api_credentials',{client:auth.client,secret:auth.secret,rememberApi:auth.rememberApi})
 await preference({rememberApi:auth.rememberApi,hideApi:auth.hideApi});refresh();toast(t('已保存','Saved'))
 },'small'))+'</details>'
}

function repoDialog(profile){
 const d=$('dialog'),v={repo:'',auto:false,...prefs.links?.[profile?.id]}
 d.innerHTML='<h2>GitHub · '+E(profile?.name||t('导入赛事','Import tournament'))+'</h2>'+
 field(v,'repo',t('私有仓库','Private repository'),'text','owner/repo · gh auth login')+
 (profile?field(v,'auto',t('启动时更新此赛事','Refresh this tournament on launch'),'check'):'')+
 '<footer>'+B(t('取消','Cancel'),()=>d.close())+B(profile?t('保存','Save'):t('导入','Import'),async()=>{
 if(d.querySelector(':invalid'))return d.querySelector(':invalid').reportValidity()
 if(profile)prefs.links=await api('bind_repo',{profile:profile.id,...v})
 else{
 db.profiles=await api('sync',{repo:v.repo})
 prefs=await api('preferences')
 }
 d.close();refresh()
 },'primary')+'</footer>'
 d.showModal()
}
function repoBar(){
 if(!isSaved()||p.sample)return ''
 const link=prefs.links?.[p.id]
 if(!link)return B(t('配置 GitHub','Connect GitHub'),()=>repoDialog(p),'plain small')
 return row(B(t('↻ 更新','↻ Update'),()=>syncEvent(p.id),'small')+
 B(t('上传','Upload'),()=>modal(p.name,t('上传规则、图池、赛程和名单至 ','Upload rules, maps, schedule and rosters to ')+link.repo+'?',()=>syncEvent(p.id,true)),'small')+
 B('GitHub / '+link.repo,()=>repoDialog(p),'plain small'),'gap')
}
async function syncEvent(profile,upload=false,auto=false){
 const link=prefs.links?.[profile]
 if(!link)return
 if(!auto)await save(true)
 db.profiles=await api('sync',{profile,upload,repo:link.repo})
 if(!auto){
 openP(db.profiles.find(x=>x.id===profile),7)
 toast(upload?t('已上传','Uploaded'):t('已更新','Updated'))
 }else if(screen==='home')refresh()
}
async function pullOnLaunch(){
 for(const [id,v] of Object.entries(prefs.links||{}))if(v.auto&&db.profiles.some(x=>x.id===id)){
 try{await syncEvent(id,false,true)}catch(e){toast(v.repo+' · '+e.message)}
 }
}



