function initRounds(profile){
 for(const s of profile.stages){
  s.sid||=cryptoId()
  s.kind=s.q?'qual':'match'
  s.fixtures??=[]
 }
}
function stageLabel(stage){return stage?.abbr?.trim()||stage?.name||'—'}
let allStages=true
