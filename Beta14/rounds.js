// Competition stages and pairings. Room automation uses the same per-match engine.
const kinds=()=>({swiss:t('瑞士轮','Swiss'),group:t('小组赛','Groups'),knockout:t('淘汰赛','Knockout'),final:t('决赛','Finals')})
function initRounds(profile){
 profile.swissCount??=2
 for(let s of profile.stages){
  s.sid||=cryptoId()
  s.kind??=s.q?'qual':/^swiss/i.test(s.name)?'swiss':/^group/i.test(s.name)?'group':/^final/i.test(s.name)?'final':'knockout'
  s.entries??=''
  s.fixtures??=[]
 }
}
function roundTemplate(){
 let swiss=p.format=='swiss'
 if(!Number.isInteger(p.swissCount)||p.swissCount<1||p.swissCount>20)throw Error(t('瑞士轮数应为 1–20','Choose 1–20 Swiss rounds'))
 let spec=swiss?Array.from({length:p.swissCount},(_,i)=>['swiss','Swiss'+(i+1)]):[['group','Groups']]
 spec.push(['knockout','Knockout'],['final','Finals'])
 let list=p.stages.slice()
 let next=spec.map(([kind,name])=>{
  let i=list.findIndex(s=>!s.q&&s.name.toLowerCase()==name.toLowerCase())
  let item=i==-1?stage(false,name):list.splice(i,1)[0]
  return {...item,kind}
 })
 p.stages=[...list.filter(s=>s.q),...next.slice(0,-2),...list.filter(s=>!s.q),...next.slice(-2)]
 initRounds(p)
 changeStage(p.stages.findIndex(s=>s.kind==p.format))
}
function templateControl(){
 if(!['swiss','group'].includes(p.format))return ''
 let swiss=p.format=='swiss'
 let preview=swiss?Array.from({length:Math.min(20,Math.max(0,p.swissCount))},(_,i)=>'Swiss'+(i+1)):['Groups']
 return card(t('阶段模板','Stage template'),row((swiss?field(p,'swissCount',t('瑞士轮数','Swiss rounds'),'number','',refresh):'')+B(t('生成阶段','Build stages'),()=>{step=2;roundTemplate()},'primary'))+
 '<div class="steps">'+[...preview,'Knockout','Finals'].map(n=>badge(n)).join(' → ')+'</div>'+
 '<small class="gap">'+t('同名阶段复用原有设置，其他阶段保留。每轮可独立设置图池、BO 和倍率。','Matching stages keep their rules. Other stages are retained. Pools, BO and multipliers are independent.')+'</small>')
}
function parseTeams(text,grouped,size){
 const names=new Set(),players=new Set(),list=[]
 const key=s=>s.toLowerCase().replaceAll(' ','_')
 for(let line of text.split(/\r?\n/).map(x=>x.trim()).filter(Boolean)){
  let group=''
  if(grouped){
   let i=line.indexOf('|')
   if(i<1)throw Error(t('每行以组名和 | 开头','Start each line with Group |'))
   group=line.slice(0,i).trim().toUpperCase()
   line=line.slice(i+1).trim()
  }
  let [name,roster,...extra]=line.split('=').map(x=>x.trim())
  roster??=size==1?name:''
  let ids=roster.split(/[,，]/).map(x=>x.trim()).filter(Boolean)
  if(!name||extra.length||ids.length<size||names.has(key(name)))throw Error(t('队名重复或名单不完整：','Duplicate name or incomplete roster: ')+name)
  for(let id of ids){
   let k=key(id.replace(/^#(?=\d)/,''))
   if(players.has(k))throw Error(t('重复选手：','Duplicate player: ')+id)
   players.add(k)
  }
  names.add(key(name))
  list.push({name,group,roster:ids.join('\n')})
 }
 if(list.length<2)throw Error(t('至少输入两名选手或两队','Enter at least two entrants'))
 return list
}
function tableFor(people,fixtures){
 const byName=new Map(people.map((x,seed)=>[x.name,{...x,seed,w:0,l:0,diff:0,bye:0,played:new Set()}]))
 for(let m of fixtures){
  let a=byName.get(m.a),b=byName.get(m.b)
  if(!a||m.b&&!b)throw Error(t('名单已变化，请先核对前轮','Roster changed. Check earlier rounds.'))
  if(!m.b){a.bye++;a.w++;continue}
  a.played.add(m.b);b.played.add(m.a)
  if(!m.score)continue
  let diff=m.score[0]-m.score[1]
  a.diff+=diff;b.diff-=diff
  if(diff>0){a.w++;b.l++}else{b.w++;a.l++}
 }
 return [...byName.values()].sort((a,b)=>a.group.localeCompare(b.group)||b.w-a.w||b.diff-a.diff||a.seed-b.seed)
}
function pair(a,b,round=1){
 return {id:cryptoId(),a:a.name,b:b?.name||'',group:a.group,round,red:a.roster,blue:b?.roster||'',score:null}
}
function scheduleGroups(people){
 let matches=[]
 for(let name of new Set(people.map(x=>x.group))){
  let block=people.filter(x=>x.group==name)
  if(block.length<2)throw Error(name+t(' 组人数不足',' needs at least two entrants'))
  if(block.length%2)block.push(null)
  for(let r=1;r<block.length;r++){
   for(let i=0;i<block.length/2;i++){
    let a=block[i],b=block[block.length-1-i]
    if(a&&b)matches.push(r%2?pair(a,b,r):pair(b,a,r))
   }
   block.splice(1,0,block.pop())
  }
 }
 return matches.sort((a,b)=>a.round-b.round||a.group.localeCompare(b.group))
}
function scheduleSwiss(people,prior){
 let ranking=tableFor(people,prior),out=[]
 if(ranking.length%2){
  let min=Math.min(...ranking.map(x=>x.bye))
  let i=ranking.findLastIndex(x=>x.bye==min)
  out.push(pair(ranking.splice(i,1)[0],null))
 }
 // Prefer equal records, backtrack to avoid rematches. Limit search on large fields.
 let budget=5000
 function solve(pool){
  if(!pool.length)return []
  if(--budget<0)return null
  let [a,...rest]=pool
  for(let b of rest){
   if(a.played.has(b.name))continue
   let tail=solve(rest.filter(x=>x!==b))
   if(tail)return [pair(a,b),...tail]
   if(budget<0)return null
  }
  return null
 }
 let matches=solve(ranking)
 if(!matches)throw Error(t('没找到不重复的配对。请按赛事规则手动安排对阵。','No repeat-free draw found. Enter the fixture manually.'))
 return matches.concat(out)
}
function historyFor(s){
 return p.stages.slice(0,p.stages.indexOf(s)).filter(x=>x.kind=='swiss')
}
function roundMatches(s){
 return s.fixtures.map(m=>{
  let result=db.results?.find(r=>r.profile==p.id&&(r.stage==s.sid||r.stage==m.sourceStage)&&r.id==m.id)
  return result?{...m,score:result.score,live:true}:m
 })
}
function drawRound(){
 let prev=g.kind=='swiss'?historyFor(g):[]
 if(prev.some(x=>!x.fixtures.length||roundMatches(x).some(m=>m.b&&!m.score)))throw Error(t('请先完成前面的瑞士轮，或补录缺少的比分。','Complete earlier Swiss rounds or enter missing results first.'))
 let text=prev.length?prev[0].entries:g.entries
 let entrants=parseTeams(text,g.kind=='group',p.size)
 if(entrants.some(x=>x.roster.split('\n').length>p.ts))throw Error(t('有人数超过 TS 的队伍','A roster exceeds team size'))
 let fixtures=g.kind=='group'?scheduleGroups(entrants):scheduleSwiss(entrants,prev.flatMap(roundMatches))
 g.entries=text;g.fixtures=fixtures;g.active=''
 refresh()
}
function loadFixture(m){newGame(m)}
function enterResult(m){
 let n=1+g.actions.filter(x=>x=='pick').length
 let data={l:m.score?.[0]??0,r:m.score?.[1]??0}
 let d=$('dialog')
 d.innerHTML='<h2>'+E(m.a)+' vs '+E(m.b)+'</h2><p>'+t('抢','First to ')+n+'</p>'+grid(field(data,'l',m.a,'number')+field(data,'r',m.b,'number'))+'<footer>'+B(t('取消','Cancel'),()=>d.close())+B(t('记录比分','Save score'),async()=>{
  if(![data.l,data.r].every(Number.isInteger)||Math.max(data.l,data.r)!=n||Math.min(data.l,data.r)<0||data.l==data.r){d.querySelector('p').textContent=t('请输入有效的完赛比分，抢','Invalid final score. First to ')+n;return}
  d.close();m.score=[data.l,data.r];await save();refresh()
 },'primary')+'</footer>'
 d.showModal()
}
function pairPanel(){
 if(!['swiss','group'].includes(g.kind))return ''
 let group=g.kind=='group',prev=group?[]:historyFor(g),matches=roundMatches(g)
 let locks=!group&&p.stages.slice(j+1).some(s=>s.kind=='swiss'&&s.fixtures?.length)
 let help=group?t('组名 | 选手，组内单循环。','Group | entrant. Single round-robin per group.'):t('按胜场、净胜图、报名顺序排名。尽量同分配对，避免重复对手。轮空算一胜，不加净胜图。','Rank by wins, map differential, then entry order. Prefer equal records and avoid repeats. A bye counts as one win, no map differential.')
 let title=kinds()[g.kind]+' · '+g.name
 if(!matches.length){
  let hint=(group?'A | ':'')+(p.size==1?'KYOMU':t('红茶队 = 队长, 队员2, …','Tea = Captain, Player 2, …'))
  return card(title,(prev.length?'':field(g,'entries',t('每行一队，按种子顺序填写','One entrant per line, in seed order'),'area',hint))+row(B(t('生成对阵','Generate fixtures'),async()=>{drawRound();await save()},'primary'),'gap'))
 }
 let counts=tableFor(parseTeams(g.entries,group,p.size),[...prev.flatMap(roundMatches),...matches])
 let missing=matches.filter(m=>m.b&&!m.score).length
 let html='<details class="gap"><summary>'+t('查看排名','Standings')+'</summary><div class="table"><table><tr><th>'+t('组别','Group')+'</th><th>'+t('选手 / 队伍','Entrant')+'</th><th>W – L</th><th>±</th></tr>'+counts.map(v=>'<tr><td>'+E(v.group||'—')+'</td><td>'+E(v.name)+'</td><td>'+v.w+' – '+v.l+'</td><td>'+v.diff+'</td></tr>').join('')+'</table></div></details>'
 html+='<div class="table"><table>'+matches.map(m=>'<tr><td>'+E(group?m.group+' · R'+m.round:'')+'</td><td>'+E(m.a)+'</td><td>'+E(!m.b?t('轮空','Bye'):m.score?.join(' – ')||'vs')+'</td><td>'+E(m.b)+'</td><td>'+row((m.b&&!m.score?B(t('执裁','Referee'),()=>loadFixture(m),'primary small'):'')+(m.b&&!m.live&&!locks?B(m.score?t('改分','Edit'):t('录入比分','Result'),()=>enterResult(m),'small'):''))+'</td></tr>').join('')+'</table></div>'
 const scheduled=p.games.filter(v=>v.sid===g.sid&&v.active&&matches.some(m=>m.id===v.active))
 if(!locks&&!matches.some(m=>m.score)&&!scheduled.some(gameInUse))html+=B(t('清空配对重新编排','Reset draw'),()=>modal(t('清空本轮配对？','Clear fixtures?'),g.name+(scheduled.length?t(' · 同时解除已安排场次与配对的关联，保留日程。',' · Scheduled matches will be unlinked and kept.') :''),async()=>{
  const old=copy(p)
  for(const m of scheduled)delete m.active
  g.fixtures=[];g.active=''
  try{await save()}catch(e){p=old;refresh();throw e}
  refresh()
 }),'small')
 return card(title+'　·　'+missing+t(' 场待赛',' pending'),html)
}

