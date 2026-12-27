const columnsFor=q=>q?['NM','HD','HR','DT']:['NM','HD','HR','DT','FM','TB']
function mapId(raw){
 const text=raw.trim()
 if(!text)return ''
 const m=text.match(/^(?:https?:\/\/osu\.ppy\.sh\/(?:(?:beatmaps|b)\/|beatmapsets\/\d+#(?:osu|taiko|fruits|mania)\/))?([1-9]\d{0,11})(?:[?&].*)?$/i)
 if(!m)throw Error(t('无法识别谱面 ID：','Invalid beatmap ID: ')+text.slice(0,50))
 return m[1]
}
function parsePool(raw,q){
 const cols=columnsFor(q),matrix=[[]]
 let col=-1
 for(let l of raw.split(/\r?\n/)){
  l=l.split('#')[0].trim()
  if(!l)continue
  if(l.startsWith('[')){
   col=cols.indexOf(l.slice(1,-1).toUpperCase())
   if(col<0)throw Error(t('不支持该分组 ','Invalid group ')+l)
  }else{
   if(col<0)throw Error(t('缺少分组','Missing group'))
   let r=matrix.findIndex(line=>!line[col])
   if(r<0)r=matrix.push([])-1
   matrix[r][col]=mapId(l)
  }
 }
 return matrix
}
function poolText(matrix,q){
 let ids=new Set(),chunks=[]
 for(let [c,k] of columnsFor(q).entries()){
  let maps=matrix.map(r=>mapId(r[c]||'')).filter(Boolean)
  if(k=='TB'&&maps.length>1)throw Error(t('TB 只能有一张','Only one TB allowed'))
  for(let id of maps){
   if(ids.has(id))throw Error(t('谱面 ID 重复：','Duplicate beatmap ID: ')+id)
   ids.add(id)
  }
  if(maps.length)chunks.push('['+k+']',...maps)
 }
 return chunks.join('\n')
}
function pasteBlock(matrix,q,text,r=0,c=0){
 let out=copy(matrix),cols=columnsFor(q)
 let rows=text.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').replace(/\n+$/,'').split('\n').map(s=>s.split(/[\t,，]/).map(v=>v.trim()))
 const header=rows[0].map(x=>x.toUpperCase().replace(/[\[\]]/g,'').replace(/^NO ?MOD$/,'NM'))
 let indices=header.map(k=>cols.indexOf(k))
 let named=indices.some(i=>i>=0)
 if(named){
  if(indices.some((v,i)=>v<0&&header[i])||new Set(indices.filter(v=>v>=0)).size!=indices.filter(v=>v>=0).length)throw Error(t('请检查列名或重复列','Check column names and duplicates'))
  rows.shift()
 }
 if(rows.length+r>500)throw Error(t('一次最多 500 行','Maximum 500 rows'))
 for(let [i,line] of rows.entries()){
  for(let [x,value] of line.entries()){
   let dest=named?indices[x]:x+c
   if(!(dest>=0&&dest<cols.length)||cols[dest]=='TB'&&r+i>0){
    if(value)throw Error(t('超出图池范围或 TB 多于一张','Outside pool or multiple TB maps'))
    continue
   }
   while(out.length<=r+i)out.push([])
   out[r+i][dest]=mapId(value)
  }
 }
 poolText(out,q)
 return out
}
function idLines(raw){
 return raw.split(/\r?\n/).map(s=>s.trim().replace(/^\|\s*|\s*\|$/g,'').replace(/^\*\*|\*\*$/g,'')).filter(s=>s&&!/^:?-{3,}:?$/.test(s))
}
function readLists(lists,q){
 let matrix=[]
 for(let k of columnsFor(q)){
  let ids=idLines(lists[k]||'')
  if(k=='TB'&&ids.length>1)throw Error(t('TB 只能有一张','Only one TB allowed'))
  for(let [i,id] of ids.entries()){
   matrix[i]??=[]
   matrix[i][columnsFor(q).indexOf(k)]=mapId(id)
  }
 }
 return poolText(matrix,q)
}
function listValues(matrix,q){
 return Object.fromEntries(columnsFor(q).map((k,c)=>[k,matrix.map(r=>r[c]).filter(Boolean).join('\n')]))
}
function poolEditor(){
 const mods=columnsFor(g.q)
 if(!g.lists){
  try{g.lists=listValues(parsePool(g.pool,g.q),g.q)}
  catch(e){return card(t('旧图池格式异常','Invalid legacy pool'),note(e.message)+field(g,'pool','TXT','area','',refresh))}
 }
 let selected="NM"
 function replace(matrix){
  g.pool=poolText(matrix,g.q)
  g.lists=listValues(matrix,g.q)
  refresh()
 }
 function change(el){
  selected=el.dataset.mod
  g.lists[selected]=el.value
  $('#modCount'+selected).textContent=idLines(el.value).length
  try{
   g.pool=readLists(g.lists,g.q)
   $('#poolStatus').textContent=poolStatus()
   $('#poolStatus').className='chip'
   el.removeAttribute('aria-invalid')
  }catch(e){
   g.pool='!invalid'
   $('#poolStatus').textContent=e.message
   $('#poolStatus').className='chip ban'
   el.setAttribute('aria-invalid','true')
  }
 }
 function onPaste(ev){
  selected=ev.target.dataset.mod
  let single=selected=="TB"
  const raw=ev.clipboardData.getData('text/plain')
  ev.preventDefault()
  try{
   if(raw.includes('\t')&&raw.split(/\r?\n/).some(l=>l.trim().includes('\t'))){
    if(single)throw Error(t('TB 只接受一个 ID','Paste one TB ID'))
    let m=pasteBlock([[]],g.q,raw,0,mods.indexOf(selected))
    modal(t('用多列内容替换本轮图池？','Replace the stage pool from multiple columns?'),poolText(m,g.q),()=>replace(m))
    return
   }
   let values=idLines(raw).map(mapId)
   if(single&&values.length!==1)throw Error(t('TB 只接受一个 ID','Paste one TB ID'))
   let el=ev.target
   let a=el.selectionStart,b=el.selectionEnd
   let before=el.value.slice(0,a),after=el.value.slice(b)
   let chunk=values.join('\n')
   if(single)el.value=chunk
   else{
    if(before&&!before.endsWith('\n'))chunk='\n'+chunk
    if(after&&!after.startsWith('\n'))chunk+='\n'
    el.setRangeText(chunk,a,b,'end')
   }
   change(el)
  }catch(e){modal(t('未粘贴','Paste cancelled'),e.message)}
 }
 let file=bind(async el=>{
  try{
   if(!el.files[0])return
   let text=await el.files[0].text()
   if(!/^\s*\[[A-Z]{2}\]\s*$/im.test(text)&&!/[,\t，]/.test(text)){
    let lists={...g.lists,[selected]:idLines(text).join('\n')}
    let m=parsePool(readLists(lists,g.q),g.q)
    modal(t('导入到 '+selected+'？','Import into '+selected+'?'),lists[selected],()=>replace(m))
    return
   }
   let m=/^\s*\[[A-Z]{2}\]\s*$/im.test(text)?parsePool(text,g.q):pasteBlock([[]],g.q,text)
   poolText(m,g.q)
   if(g.pool)modal(t('替换本阶段图池？','Replace this stage pool?'),g.name,()=>replace(m))
   else replace(m)
  }catch(e){modal(t('导入失败','Import failed'),e.message)}
  finally{el.value=''}
 })
 function box(k){
  let single=k=="TB"
  const attrs=' id="mapList'+k+'" data-mod="'+k+'" aria-label="'+k+'" inputmode="numeric" autocomplete="off" spellcheck="false" oninput="handlers['+bind(change)+'](this)" onpaste="handlers['+bind(onPaste)+'](event)"'
  const input=single?'<input '+attrs+' value="'+E(g.lists[k])+'">':'<textarea rows="4" '+attrs+'>'+E(g.lists[k])+'</textarea>'
  return '<label class="pool-box"><span><strong>'+k+'</strong><small id="modCount'+k+'">'+idLines(g.lists[k]).length+'</small></span>'+input+'</label>'
 }
 return card('','<div class="between"><span id="poolStatus" class="chip">'+E(poolStatus())+'</span><label class="import">'+t('导入文件','Import file')+'<input type="file" accept=".txt,.csv,.tsv" onchange="handlers['+file+'](this)"></label></div>'+
 '<div class="pool-edit">'+mods.map(box).join('')+'</div>')
}
function poolStatus(){
 let count=g.pool.split('\n').filter(x=>/^\d+$/.test(x)).length
 let need=g.q?1:2*g.actions.filter(k=>k!='protect').length+1
 return g.pool=='!invalid'?t('请修正 ID','Check IDs'):count+t(' 张 · 至少 ',' maps · min ')+need
}

