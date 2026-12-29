window.cases=[]
window.currentIndex=0
window.viewMode=''
const previewAlert=ring
ring=()=>{if(screen==="account")return previewAlert()}
api=async(op,d)=>{
 if(op==='preferences')return {...prefs,...d}
 if(op==='release_notes')return zh?window.demoNotes:window.demoEnglishNotes
 if(op==='app_update')return {enabled:false}
 if(op==='review_preview'){
  const wins={red:0,blue:0}
  for(const [i,[map,win,team]] of d.rows.entries()){
   const action=state.draft[i]?.slice(0,-1)||'TB'
   if(!map)return {target:['draft',action[0].toUpperCase()+action.slice(1),team],queued:[]}
   if(action!=='pick'&&action!=='TB')continue
   if(!win)return {target:['ready',map,team],queued:[]}
   if(++wins[win]>state.bo/2)return {target:['done',win],queued:[]}
  }
  return {target:['ready','TB'],queued:[]}
 }
 if(['preferences','save','ring'].includes(op))return {};throw Error('离线预览')}
window.setupViews=mode=>{
 viewMode=mode
 window.fixture=copy(p);fixture.common.perMap=true;fixture.common.opt.allow_ez=true
 const englishTitles=[
  'Library','Login','Automatic updates','Release notes','Empty library','Settings','GitHub import',
  ...['Tournament','Format','Stages','Mappool','Rules','Timers','Disconnects'].map(v=>'New · '+v),
  ...['Tournament','Stages','Mappool','Rules','Timers','Disconnects','Matches','Map multipliers'].map(v=>'Edit · '+v),
  'GitHub sync','Qualifier pool','Qualifiers · Matches','Qualifiers · Schedule','Qualifiers · Review','Match · Matches','Match · Schedule','Match · Review',
  'Delete tournament','Delete match','Credentials','Validation','Import rules','Export rules','Import pool','Export pool','Import match','Export match','GitHub pull','GitHub push',
  ...['Lobby','Roll','Order','Referee order','Manual Protect','Both Protects','Protect','Ban','Pick','Ready','Check failed','Countdown','16 players','Scoring','TB','Timeout queue','Timer error','Technical pause','Manual control','Manual play','Set map','Review progress','Undo','Referee request','Player disconnected','Abort request','Aborting','Missing finish','Score review','Close room','Reconnect','Match complete','Closed'].map(v=>'Match · '+v),
  ...['Lobby','Reschedule','Roster','Start short-handed','Force start','Ready','Countdown','16 players','Scoring','Paused','Clear room','Make-up ready','Late make-up','Referee request','Score conflict','Manual control','Set map','Sync progress','Scan MP','Manual play','Missing finish','Read-only','Reconnect','Save failed','Close room','Complete','Closed'].map(v=>'Qualifiers · '+v),
  'Select stage','Delete stage','Version mismatch','Compatibility risk'
 ]
 const quals=[
 ['等候入场','lobby'],['改时间','lobby','time'],['管理名单','lobby','roster'],['缺员开赛','ready','absent'],['强制开始','ready','force'],
 ['准备','ready'],['倒计时','starting'],['16 人比赛中','playing'],['等待结算','settle'],['暂停','paused'],
 ['补图清场','ready','clear'],['补图准备','ready','makeup'],['补图未到','ready','waive'],['请求裁判','ready','ref'],
 ['成绩冲突','review','conflict'],['人工接管','ready','manual'],['手动切图','ready','map'],['校准进度','ready','align'],
 ['MP 扫描','ready','scan'],['手动比赛中','playing','manual'],['未收到结束回执','playing','finish'],['房间只读','ready','readonly'],['重新连接','playing','offline'],['保存失败','ready','storage'],['关房确认','ready','close'],['比赛结束','done'],['已关闭','done','closed']]
 const finals=[
 ['等候入场','lobby'],['Roll','roll'],['决定顺序','choice'],['裁判指定顺序','choice','order'],['裁判录入 Protect','choice','protect'],['双方 Protect','draft','entry'],['Protect','draft','public'],['Ban','draft'],['Pick','draft','pick'],['切图准备','ready'],['检查未通过','ready','check'],['开图倒计时','starting'],['16 人对局','playing'],['等待结算','settle'],['TB','ready','tb'],['暂停排队','ready','timeout'],['计时异常','ready','issue'],['技术暂停','paused'],['人工接管','ready','manual'],['人工比赛中','playing','manual'],['手动切图','ready','map'],['校对进度','ready','review'],['撤销上一步','draft','undo'],['裁判请求','ready','ref'],['玩家掉线','playing','dc'],['请求 abort','playing','abort'],['中止本局','aborting'],['未收到结束回执','playing','finish'],['成绩存疑','review'],['手动关房','ready','close'],['重连','playing','offline'],['比赛结束','done'],['已关闭','done','closed']]
 cases=[
 ['赛事库','page','home'],['登录','page','login'],['首次更新设置','page','startup'],['更新日志','page','notes'],['空赛事库','page','empty'],['设置','page','account'],['GitHub 导入','page','repo'],
 ...pages().slice(0,7).map((title,n)=>['新建 · '+title,'page','w'+n]),
 ...[0,2,3,4,5,6,7,10].map(n=>['赛事 · '+pages()[n],'page',n]),
 ['GitHub 同步','page','sync'],['资格赛图池','page','qp'],
 ...['资格赛','正赛'].flatMap((v,k)=>[7,8,9].map(n=>[v+' · '+pages()[n],'page','g'+k+n])),
 ['删除赛事','page','del'],['删除场次','page','delgame'],['账号凭据','page','api'],['验证提示','page','invalid'],
 ...['规则导入','规则导出','图池导入','图池导出','比赛导入','比赛导出','GitHub 拉取','GitHub 上传'].map((v,i)=>[v,'page','x'+i]),
 ...finals.map(([v,...a])=>['正赛 · '+v,...a]),...quals.map(([v,...a])=>['资格赛 · '+v,...a])]
 if(['all','dialogs','audit'].includes(mode)){
  cases.push(['选择阶段','page','choose'],['删除阶段','page','remove'],['版本不一致','page','legacy'],['兼容风险','page','risk'])
 }
 cases.forEach((c,i)=>c.en=englishTitles[i])
 if(mode==='dialogs'){
  const modalPages=[3,4,7,23,31,32,34,35,36,37,38,39,40,41,42,48,63,64,65,66,67,68,70,71,72,74,77,78,79,80,88,89,90,92,93,96,98,100,101,103,104,105,106]
  cases=modalPages.map(i=>cases[i-1])
  cases.push(Object.assign(['资格赛 · 勾选补图','ready','missed'],{en:'Qualifiers · Select make-ups'}))
 }
 if(['all','dialogs','audit'].includes(mode)){
  for(const [extra,title,en] of [['teamAlert','准备超时','Ready time expired'],['teamOptions','代队伍暂停','Team timeout'],['teamConfirm','确认使用暂停','Confirm timeout']])
   if(mode!=='dialogs'||extra!=='teamAlert')cases.push(Object.assign(['正赛 · '+title,'paused',extra],{en:'Match · '+en}))
 }
 if(mode==='all'){
  cases.push(Object.assign(['资格赛 · 勾选补图','ready','missed'],{en:'Qualifiers · Select make-ups'}))
  cases.push(Object.assign(['正赛 · 4v4 混站','ready','mixed'],{en:'Match · Mixed slots (4v4)'}))
 }
 // Keep the preview toolbar clickable above the simulated modal layer.
 const style=document.createElement('style')
 style.textContent='#fixtureNav{position:relative;z-index:10002;border-bottom:1px solid var(--line)}#fixtureNav button,#fixtureNav select{min-height:30px;height:30px;padding-block:2px;font-size:12.5px}body:has(dialog[open])::before{content:"";position:fixed;inset:42px 0 0;background:#0b0e1866;backdrop-filter:blur(3px);z-index:10000}dialog[open]{position:fixed;inset:42px 0 0;margin:auto;max-height:calc(100vh - 58px);overflow:auto;z-index:10001}'
 document.head.append(style)
 HTMLDialogElement.prototype.showModal=HTMLDialogElement.prototype.show
 const nav=document.createElement('div')
 nav.id='fixtureNav'
 nav.style.cssText='display:flex;align-items:center;justify-content:center;gap:8px;background:var(--surface-2);padding:5px 10px;flex:none;flex-wrap:wrap'
 nav.innerHTML='<span style="font-size:12px;color:var(--muted);font-weight:600"></span><button class="small">‹</button><select style="padding:2px 10px;width:270px">'+cases.map(([k],i)=>'<option value="'+i+'">'+(i+1)+' / '+cases.length+'　'+k+'</option>').join('')+'</select><button class="small">›</button><button class="small">中 / EN</button>'
 document.querySelector('body>section').prepend(nav)
 const btn=nav.querySelectorAll('button')
 btn[0].onclick=()=>displayView(currentIndex-1);btn[1].onclick=()=>displayView(currentIndex+1)
 btn[2].onclick=()=>{zh=!zh;displayView(currentIndex)}
 nav.querySelector('select').onchange=e=>displayView(+e.target.value)
 const modeButton=document.createElement('button'),sizeButton=document.createElement('button')
 modeButton.className=sizeButton.className='small'
 modeButton.onclick=()=>{prefs.appearance=document.documentElement.dataset.theme==='dark'?'light':'dark';applyAppearance()}
 sizeButton.onclick=()=>{prefs.textSize=({normal:'large',large:'small',small:'normal'})[prefs.textSize||'normal'];applyAppearance()}
 nav.append(modeButton,sizeButton)
 window.refreshPreviewControls=()=>{
  modeButton.textContent=document.documentElement.dataset.theme==='dark'?t('浅色','Light'):t('深色','Dark')
  sizeButton.textContent='Aa '+({normal:15,large:17,small:14})[prefs.textSize||'normal']
 }
 refreshPreviewControls()
 nav.append(Object.assign(document.createElement('small'),{textContent:'Alt + ← / →'}))
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!document.querySelector(':popover-open,select:open')&&$('dialog').open)$('dialog').close();if(e.altKey&&['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();displayView(currentIndex+(e.key==='ArrowRight'?1:-1))}},true)
}
window.displayView=i=>{
 currentIndex=(i+cases.length)%cases.length
 $('#fixtureNav span').textContent=t('离线预览','Offline preview')
 const selector=$('#fixtureNav select')
 if(selector.lang!==(zh?'zh':'en')){
  selector.lang=zh?'zh':'en'
  cases.forEach((c,i)=>selector.options[i].textContent=(i+1)+' / '+cases.length+'　'+t(c[0],c.en))
 }
 selector.value=currentIndex
 const [title,phase,extra]=cases[currentIndex]
 $('main').inert=false
 if($('dialog').open)$('dialog').close()
 if(viewMode!=='forms'){
  const old=$('dialog')
  const fresh=document.createElement('dialog')
  fresh.id=old.id
  old.replaceWith(fresh)
 }
 if(viewMode==='forms'){navigate(phase);return}
 state={};roomList=[];db.account='Kyomu';auth.hideApi=true;db.games=[]
 db.profiles=[copy(fixture),...['LDC','TEST','WC','5WC','OWC','XYZ'].map((short,i)=>({...copy(fixture),id:'cup'+i,short,name:short+' Open'}))]
 prefs.links={}
 if(phase==='page'){
  if(typeof extra==='string'&&extra.startsWith('x')){
   const n=Number(extra[1]),out=!!(n%2)
   openP(fixture,n<2?4:n<4?3:7,1)
   if(n<4)transferPart(n<2?'rules':'pool',out)
   else if(n<6)exchangeGame(out?p.games.find(x=>x.sid===g.sid)||gameFrom(g):undefined)
   else {prefs.links[p.id]={repo:'sample/test'};draw();syncOptions(out)}
   return
  }
  if(extra==='choose'){openP(fixture,7);$('.scheduleActions button').click();return}
  if(extra==='remove'){openP(fixture,2);removeStage(1);return}
  if(extra==='legacy'||extra==='risk'){openP(fixture,7);void compatible('old');if(extra==='risk')$('#declineUpdate').click();return}
  if(extra==='del'){openP(fixture);$('.delete-profile').click();return}
  if(extra==='delgame'){openP(fixture,7,1);removeGame(p.games.find(x=>x.sid===g.sid)||gameFrom(g),'Northern Lights vs Summer Rain');return}
  if(extra==='api'){go('account');$('.preferences details').open=true;return}
  if(extra==='invalid'){openP(fresh());$('article footer button.primary').click();return}
  if(extra==='empty')db.profiles=[]
  if(extra==='login')db.account=''
  if(['login','account','home'].includes(extra)){go(extra);return}
  if(['repo','empty','startup','notes'].includes(extra)){
   go('home')
   if(extra==='repo')repoDialog(null)
   if(extra==='startup'){delete prefs.autoUpdate;startupDialogs()}
   if(extra==='notes')showReleaseNotes()
   return
  }
  if(extra==='sync'){openP(fixture,7);repoDialog(p);return}
  if(extra==='qp'){openP(fixture,3,0);return}
  if(typeof extra==='number'){openP(fixture,extra,1);return}
  if(extra.startsWith('w')){openP({...copy(fixture),id:'new'},+extra[1],1);return}
  openP(fixture,7,+extra[1])
  if(+extra[2]>7){newGame();if(+extra[2]===9)navigate(9)}
  return
 }
 p=copy(fixture);j=title.startsWith('资格赛')?0:1;g=p.stages[j]
 const q=title.startsWith('资格赛')||viewMode==='q' ||viewMode==='fix'&&currentIndex>=4,names=['murorachi','Harunari','Player With Space','Rain','Neon','Orchid','Luna','Hazel','Ember','Mira','Haru','Nova','Kite','Maple','Natsuki','Freya']
 const pool=['NM1','NM2','NM3','NM4','NM5','NM6','HD1','HD2','HD3','HR1','HR2','HR3','DT1','DT2','DT3','FM1','FM2','FM3','TB']
 const channel=q?'#mp_1000001':'#mp_1000002',room=q?'OC: (Qualifiers) vs (Lobby C12)':'OC: (Northern Lights) vs (Summer Rain)'
 const manual=['manual','map','align','review','close','undo','scan'].includes(extra)
 const absent=q&&(['absent','force','roster'].includes(extra)||phase==='lobby')?2:0
 const slots=names.slice(0,16-absent).map((name,i)=>({name,uid:i+1,slot:i+1,team:q?null:i<8?'red':'blue',ready:i%4!==0,score:phase==='settle'||phase==='playing'&&i<6?810000+i*1200:undefined}))
 if(extra==='mixed'){
  slots.splice(8)
  slots.forEach((v,i)=>{v.team=i<4?'red':'blue';v.ready=true})
  slots[2].team='blue'
  slots[5].team='red'
 }
 const key=extra==='tb'?'TB':'HD1'
 const s={phase,channel,key,manual,closed:extra==='closed',readonly:extra==='readonly',storage:extra==='storage',slots,first:{ban:'red',pick:'blue',protect:'red'},wins:{red:3,blue:2},before:'ready',paused_by:'tech',log:[],step:0,turn:'red',action:extra==='pick'?'pick':['entry','public'].includes(extra)?'protect':'ban',rolls:{red:82,blue:54},scores:{},counts:{},incident:[],queue:[],results:[],protected:[],used:[],lineup:{},room_view:{name:room,status:['playing','starting'].includes(phase)?phase:'',map:'12345',code:key,mods:'NF HD'},deadline:0}
 if(q&&phase==='lobby')s.room_view={name:room}
 if(q&&phase!=='lobby')s.results=pool.slice(0,phase==='done'?18:6).map(key=>({key}))
 for(const v of slots){s.lineup[v.name]={...v,display:v.name};if(v.score&&v.uid!==16)s.scores[v.name]=v.score}
 const labels={red:'Northern Lights',blue:'Summer Rain'}
 const logs=[['19:30:01','BanchoBot','Changed beatmap to https://osu.ppy.sh/b/12345'],['19:30:04','Referee','[AutoRef] HD1 | Ready up'],['19:30:06','murorachi','ready'],['19:30:09','Harunari','glhf'],['19:30:12','BanchoBot','All players are ready']]
 state={bo:13,key:'offline-'+viewMode+i,q,s,online:extra!=='offline',demo:false,labels,pool,order:pool.slice(0,-1),passes:1,draft:['banA','banB',...Array(6).fill(['pickA','pickB']).flat()],legal:pool.slice(0,-1),limits:{},minimum:extra==='mixed'?4:8,capacity:16,missing:names.slice(16-absent),roster:names.map((name,i)=>({name,here:i<16-absent,uid:i+1,key:String(i+1)})),room:'!mp make '+room,logs,refs:['referee'],refname:'Referee',clockNow:100,left:phase==='starting'?5:90,undo:[],scan:{}}
 if(q){
  if(phase==='lobby')logs.length=0
  if(phase==='ready')logs.pop()
  if(['clear','makeup','waive'].includes(extra))logs[1][2]='[AutoRef] NM1 | Ready up'
  if(['ready','starting'].includes(phase))s.deadline=state.clockNow+state.left
 }
 if(!q&&phase==='draft'&&extra!=='entry'&&extra!=='undo'){
  const action=s.action[0].toUpperCase()+s.action.slice(1)
  s.deadline=state.clockNow+90
  logs.splice(0,logs.length,
   ['19:29:56','Referee','[AutoRef] Northern Lights | 3 - 2 | Summer Rain // BO13'],
   ['19:29:57','Referee','[AutoRef] '+t('可用图池：','Available maps: ')+state.legal.join(',').toLowerCase()],
   ['19:29:58','Referee','[AutoRef] '+t('等待 Northern Lights 的 '+action+'…',"Waiting for Northern Lights’ "+action+'…')],
   ['19:29:59','Referee','!mp timer 90'],
   ['19:30:00','BanchoBot','Countdown started (1 minute and 30 seconds)'])
 }
 if(extra==='order')s.ref_order=true
 if(extra==='review'){s.log=[['red','ban','NM1'],['blue','ban','NM2'],['blue','pick','HD1']];s.results=[{winner:'red'}]}
 if(extra==='entry'||extra==='protect')state.protectForm={step:0,tokens:[['red',false],['blue',false]],legal:state.legal,ready:extra==='entry',entries:{}}
 if(extra==='tb')s.wins={red:6,blue:6}
 if(extra==='timeout'||extra==='issue'){s.extra_active='red';s.extra_time=[['blue',120]];if(extra==='issue')s.break_issue='暂停计时未确认，请核对房间 / Timeout timer unconfirmed'}
 if(extra==='undo')state.undo=[{id:1,kind:'ban',detail:'Northern Lights · Ban · NM4'}]
 if(extra==='check')s.check_error='Harunari | Please enable NF.'
 if(extra?.startsWith('team')){
  state.teamTimeout={key,seconds:120,attempt:1,red:{remaining:1,allowed:true},blue:{remaining:0,allowed:false}}
  s.phase='ready';s.ready_issue={unready:['murorachi','Harunari']}
  s.paused_by='ref'
 }
 if(extra==='ref')s.call='Harunari · !ref'
 if(extra==='dc')s.dc_detail=s.call='Northern Lights · murorachi · HD1 · 35s · 已超过前 30 秒，未自动 abort，请裁判决定是否中止本局。'
 if(extra==='finish')state.finishAlert=[100,'HD1','未收到完整房间信息，请检查 IRC 连接和 MP 记录。']
 if(extra==='abort')state.abortRequests=[[99,'Harunari','HD1']]
 if(extra==='offline')s.error='IRC disconnected'
 if(extra==='conflict')s.conflict=['Harunari',540250,542000]
 if(phase==='review')s.reason='HD1 · 出分相隔 12 秒 · 本图暂不计分，请核对后校准进度。'
 if(phase==='done'&&!s.closed)Object.assign(s,{close_at:160,deadline:160,show_offer:!q})
 if(phase==='done'&&!q)s.wins={red:7,blue:4}
 if(extra==='scan')state.scan={state:'ready',count:6,pending:1,detail:['NM2 · Harunari']}
 if(['waive','makeup','clear'].includes(extra)){
  s.results=pool.slice(0,-1).map(key=>({key}));s.queue=[{uid:1,name:names[0],index:0,key:'NM1'},{uid:2,name:names[1],index:0,key:'NM1'},{uid:3,name:names[2],index:9,key:'HR1'}]
  s.makeup=s.queue[0];s.makeup_stage=extra==='clear'?'clear':'play';s.key='NM1';s.room_view.code='NM1';s.room_view.mods='NF'
  if(extra!=='clear')s.slots=slots.slice(0,2)
  if(extra==='waive')s.call='补图选手未按时准备'
 }
 roomList=[{key:state.key,q,name:room,channel,phase},{key:'other',q:!q,name:q?'OC: (North) vs (South)':'OC: (Qualifiers) vs (Lobby A2)',channel:'#mp_1000003'}]
 notified='';alerted='';lastControl='';readAborts.clear()
 screen='live';draw()
 if(extra==='close')Array.from(document.querySelectorAll('#tools button')).find(b=>b.textContent==='!mp close')?.click()
 const open={roster:showRoster,absent:absenceDialog,force:()=>{absenceDialog();$('dialog .danger').click()},time:changeTime,map:manualMap,align:alignDialog,review:reviewMatch,entry:chooseProtect,undo:requestUndo}
 if(open[extra])open[extra]()
 if(extra==='teamAlert'&&($('dialog').open||$('#checkIssue').hidden))throw Error('Ready banner missing')
 if(extra==='teamOptions'||extra==='teamConfirm')teamTimeoutDialog()
 if(extra==='teamConfirm')$('dialog .teamTimeoutList button').click()
 if(extra==='missed'){
  state.s.manual=true
  alignDialog()
  const sel=$('#align-count')
  sel.selectedIndex=Math.min(2,sel.options.length-1)
  sel.onchange()
 }
}
window.measureDesk=()=>{
 document.getAnimations().forEach(a=>{if(a.effect.getTiming().iterations===1)a.finish()})
 const bad=[]
 for(const group of document.querySelectorAll('.segments,.rulesNav')){
  if(!group.offsetWidth)continue
  const buttons=[...group.querySelectorAll('button')]
  if(buttons.some(b=>b.offsetTop!==buttons[0].offsetTop||b.scrollWidth>b.clientWidth+1||b.offsetHeight>38))
   bad.push(['split options',group.innerText])
 }
 for(const bar of document.querySelectorAll('#stats .note:not(.draftPanel),#stats .qalert,.hudAlert,#checkIssue,#timeoutQueue')){
  if(!bar.offsetHeight)continue
  const rect=bar.getBoundingClientRect()
  if(!bar.closest('.liveNotices')||rect.top<$('#stats .boardTop').getBoundingClientRect().bottom-1||rect.bottom>$('#stats .boardBottom').getBoundingClientRect().top+1)bad.push(['banner',bar.className||bar.id])
 }
 for(const el of document.querySelectorAll('.qstrip,#stats')){
 if(el.scrollWidth>el.clientWidth+1)bad.push(['x',el.className||el.id,el.scrollWidth-el.clientWidth])
 if(innerHeight>780&&el.scrollHeight>el.clientHeight+1)bad.push(['y',el.id,el.scrollHeight-el.clientHeight])
 }
 for(const el of document.querySelectorAll('.qhead .hudPill'))if(el.offsetHeight>34)bad.push('badge')
 if(document.querySelector('.qstrip')){
  const maps=[...document.querySelectorAll('.qstrip .map')]
  if(maps.some((el,i)=>el.textContent!==state.order[i]||!el.classList.contains(modClass(state.order[i])))||maps.length!==state.order.length)bad.push('qualifier pool')
  if(new Set(maps.map(el=>getComputedStyle(el).color)).size!==new Set(state.order.map(modClass)).size)bad.push('mod colors')
 }
 const order=[...document.querySelectorAll('.refOrder select,.refOrder button')].map(el=>el.getBoundingClientRect().bottom)
 if(order.length&&Math.max(...order)-Math.min(...order)>1)bad.push(order)
 if($('dialog[open] .teamTimeoutActions')){
  const [close,charge]=$('dialog .teamTimeoutActions').children
  if(close.offsetWidth!==charge.offsetWidth||close.offsetHeight!==charge.offsetHeight)bad.push('timeout-button-size')
 }
 if($('.roster-box')&&Math.abs($('.roster-box').offsetWidth-$('dialog').clientWidth+60)>2)bad.push('roster')
 if($('#align-count')?.offsetWidth>170)bad.push('align')
 for(const el of document.querySelectorAll('main,article,header,button,.setting,.commandGroup,.time-line,.row,.score,.reviewRow,dialog,.segments,#tools,#manual,#stats,.logs,.qhead,.qline')){
  if(!el.offsetWidth)continue
  if(el.scrollWidth>el.clientWidth+2&&getComputedStyle(el).overflowX!=='auto')bad.push([el.className||el.id||el.tagName,el.scrollWidth-el.clientWidth])
  if(el.tagName==='BUTTON'&&el.scrollHeight>el.clientHeight+2)bad.push(['height',el.innerText])
 }
 if(viewMode==='forms'){
  for(const input of document.querySelectorAll('.measured input')){
   const r=input.getBoundingClientRect(),unit=input.nextElementSibling.getBoundingClientRect()
   if(unit.left<r.right||Math.abs((r.y+r.height/2)-(unit.y+unit.height/2))>1)bad.push('unit')
  }
 }
 if(viewMode!=='forms'&&$('#stats')?.offsetHeight<62)bad.push(['stats',$('#stats').offsetHeight])
 if(viewMode!=='forms'&&$('#manual')?.offsetWidth&&$('#manual').getBoundingClientRect().bottom>innerHeight+1)bad.push(['below',Math.round($('#manual').getBoundingClientRect().bottom-innerHeight)])
 if($('main').scrollWidth>$('main').clientWidth+2)bad.push('main')
 return bad.length?bad:null
}

window.untranslated=()=>{
 const strings=[]
 const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT)
 let node
 while(node=walk.nextNode()){
  const parent=node.parentElement
  if(parent.closest('#fixtureNav button,script,style,.logs,dialog:not([open])')||!parent.getClientRects().length)continue
  strings.push(node.textContent.trim())
 }
 for(const el of document.querySelectorAll('[placeholder],[title],[aria-label],select option')){
  if(el.closest('dialog:not([open])'))continue
  strings.push(el.placeholder,el.title,el.getAttribute('aria-label'),el.tagName==='OPTION'?el.textContent:'')
 }
 return [...new Set(strings.filter(v=>v&&v!=='中文'&&/\p{Script=Han}/u.test(v)))]
}
