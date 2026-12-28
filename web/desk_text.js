// Translate only diagnostics, never player chat, identifiers or match state.
const deskEnglish=new Map([
 ['资格赛超时','Qualifier timed out.'],
 ['补图清场超时','Time is up. Other players are still in the room.'],
 ['补图选手未按时准备','Make-up players were not ready in time.'],
 ['准备超时，请核对阵容与 Mod','Ready time expired. Check the lineup and mods.'],
 ['游戏名对应的 UID 发生变化，请核对名单','The UID for this name changed. Check the roster.'],
 ['同一玩家同时以游戏名和 UID 报名，请核对名单','This player is listed by both name and UID. Check the roster.'],
 ['缺少成绩，需人工确认是否补图','Missing scores. Decide whether to schedule make-ups.'],
 ['需要空位换位','A free slot is needed to switch seats.'],
 ['换位未生效，请检查房间','Slot change failed. Check the room.'],
 ['请核对外部开局成绩','External start. Verify scores.'],
 ['双方均未到齐，请裁判核实','Both teams are short of players. Check attendance.'],
 ['资格赛有替补或非名单成员，请确认缺席名单','Substitutes or unlisted players are present. Confirm who is absent.'],
 ['全员缺席','No players attended.'],
 ['未收到完整房间信息，请检查 IRC 连接和 MP 记录。','Room details are incomplete.\nCheck the IRC connection and MP history.'],
 ['房间谱面与本局不符，请核对 MP 记录。','Map mismatch. Check MP history.'],
 ['补图图号不匹配','Wrong make-up map.'],
 ['补图成绩冲突','Conflicting make-up scores.'],
 ['仅可处理等待中的补图','Only pending make-ups can be changed.'],
 ['补图时有其他选手入房','Other players joined during a make-up.'],
 ['补图未收到有效成绩','No valid make-up scores received.'],
 ['补图记录不一致','Make-up records do not match.'],
 ['补图倒计时期间有人入房','A player joined during the make-up countdown.'],
 ['请填已有的数字房间 ID、#mp_房间号或 osu! 比赛链接','Enter a match ID, #mp_ channel or osu! match link.'],
 ['IRC 消息格式错误','Invalid IRC message.'],
 ['未收到房号。若房间已创建，请用「接管已建房」，不要重复建房。','No room ID received. If the room exists, join it instead of creating another.'],
 ['服务器无响应','Server not responding.'],
 ['连接已关闭','Connection closed.'],
 ['登录成功','Signed in.'],
 ['已发建房指令，等待 BanchoBot 返回房号','Waiting for BanchoBot to return the room ID.'],
 ['建房队列已暂停，请核对 MP','Room creation paused. Check MP history.'],
 ['IRC 连接超时','IRC connection timed out.'],
 ['请等待比赛结束','Wait for the match to finish.'],
 ['请先核对成绩','Verify scores first.'],
 ['请先处理裁判请求','Resolve the referee request first.'],
 ['请核对进度','Check match progress.'],
 ['请先同步进度','Sync progress first.'],
 ['无有效成绩，请重赛','No valid scores. Replay the map.'],
 ['MP 房号不符','MP room ID mismatch.'],
 ['MP 记录不完整','Incomplete MP history.'],
 ['MP 记录变化，请重查','MP history changed. Scan again.'],
 ['MP 分页不完整','Some MP history pages are missing.'],
 ['MP 记录过长，请人工核实','MP history is too long. Check manually.'],
 ['MP 局记录冲突','Conflicting MP game records.'],
 ['选手身份变化，请核实 UID','Player identity changed. Check the UID.'],
 ['存在进行中或无成绩的局，请核实 MP','A map is in progress or missing scores. Check MP history.'],
 ['MP 中有图池外谱面，请人工校准','MP contains a map outside the pool. Adjust progress manually.'],
 ['MP Mod 与图池不符','MP mods do not match the pool.'],
 ['MP 选手记录重复','Duplicate player in MP history.'],
 ['MP 含名单外选手，请核实名单','MP contains unlisted players. Check the roster.'],
 ['MP 分数缺失','Missing MP scores.'],
 ['FM Mod 记录缺失，请裁判核对','Missing FreeMod data. Check the mods.'],
 ['FM Mod 冲突，请裁判核对','Conflicting FreeMod data. Check the mods.'],
 ['MP 图序不符，可能有重赛，请校准','Map order differs. Check for replays and adjust progress.'],
 ['补图归属不明确，请核实 Run','Check which run the make-up belongs to.'],
 ['MP 记录落后于本地，已保留本地进度','MP history is behind. Local progress was kept.'],
 ['本地与 MP 成绩冲突，已保留原记录','MP scores conflict with local scores. Original records were kept.'],
 ['比赛进行中，暂不可覆盖进度','Cannot replace progress during play.'],
 ['每组写一个字母前缀和数量，例如 A4 B8 C12','Enter a prefix and count for each group, e.g. A4 B8 C12.'],
 ['房间数量必须大于 0','Room count must be positive.'],
 ['请填写至少一个房号，支持字母、数字、短横线和下划线','Enter at least one room ID using letters, digits, hyphens or underscores.'],
 ['房号有重复，请检查追加的房间','Duplicate room ID. Check the extra rooms.'],
 ['UID 应为正整数。纯数字游戏名请加 @ 前缀。','Use a positive UID. Prefix numeric names with @.'],
 ['名单中有重复选手。大小写、空格与下划线不区分。','Duplicate player. Names ignore case and treat spaces and underscores alike.'],
 ['TB 只能有一张','Only one TB is allowed.'],
 ['检查房名或图池','Check the room name and pool.'],
 ['公告或房名过长或含换行','The announcement or room name is too long or contains a line break.'],
 ['rules 仅填文字','Use plain text for rules.'],
 ['size 应为 1 至 16','Size must be between 1 and 16.'],
 ['参赛名单无效或人数不足','Invalid roster or too few players.'],
 ['资格赛分组或轮数错误','Check qualifier groups and runs.'],
 ['检查队伍和邀请设置','Check team and invitation settings.'],
 ['order 无效','Invalid action order.'],
 ['需要奇数 BO 和 TB','Choose an odd best-of and add a TB.'],
 ['需要 BO-1 次 pick，另备足 ban 和 TB','Schedule BO minus one picks and enough maps for bans and TB.'],
 ['计时应为 0 至 3600 秒','Timers must be between 0 and 3600 seconds.'],
 ['倍率应为正数','Multipliers must be positive.'],
 ['请选择 UTC 时区','Select a UTC offset.'],
 ['日期格式为年-月-日，时间请按 24 小时制填写，例如 17:00','Use YYYY-MM-DD and 24-hour time, e.g. 17:00.'],
 ['检查暂停秒数、次数和掉线比例','Check timeout duration, uses and disconnect percentage.'],
 ['Ban / Protect 不计分','Ban and Protect do not award points.']
])

function dcText(text){
 const m=text.match(/^(.+ · \d+(?:\.\d+)?s · )(.*?)(?:未自动 abort，请裁判决定是否中止本局。|No automatic abort\. Please decide whether to abort\.)$/)
 if(!m)return text
 let reason=m[2].trim().replace(/，$/,'。')
 if(zh){
  reason=reason.replace(/^Auto-abort limit reached \((\d+\/\d+), (.+)\)\.$/,'$2自动 abort 次数已用尽（$1）。')
   .replace(/^Outside the (.+)\.$/,'已超过$1。').replace('Timing unverified.','无法核实掉线时间。')
   .replace(/first ([\d.]+)s/,'前 $1 秒').replace(/first ([\d.]+)% of hit length/,'掉血时长的前 $1%')
   .replace(' or ',' 或 ').replace(' (whichever comes first)','（取较早者）')
  reason=reason.replace(/自动 abort 次数已用尽（(\d+)\/(\d+)）。$/,'，自动 abort 次数已用尽（$1 / $2）。')
  return m[1]+reason+'未自动 abort，请裁判决定是否中止本局。'
 }
 reason=reason.replace(/前 ([\d.]+) 秒/,'first $1s').replace(/掉血时长的前 ([\d.]+)%/,'first $1% of hit length')
  .replace(' 或 ',' or ').replace('（取较早者）',' (whichever comes first)')
  .replace(/^已超过(.+)。$/,'Outside the $1.').replace('无法核实掉线时间。','Timing unverified.')
  .replace(/^(.+)自动 abort 次数已用尽（(\d+\/\d+)）。$/,'Auto-abort limit reached ($2, $1).')
 reason=reason.replace(/^Auto-abort limit reached \((\d+)\/(\d+),/,'Auto-abort limit reached ($1 / $2,')
 return m[1]+reason+' No automatic abort. Please decide whether to abort.'
}
function deskText(value){
 if(typeof value!=='string'||!value)return value
 if(value.endsWith('请裁判决定是否中止本局。')||value.endsWith('Please decide whether to abort.'))return dcText(value)
 // Limit display spacing to generated requirements, leaving team names and chat intact.
 value=value.replace(/(其中须有 |\d+ Mod · )(HD(?:\/EZ)?)((?: 和 | \+ ))(HR(?:\/HDHR)?)(?=，请更换 Mod。|\. Please change mods\.)/g,
  part=>part.replaceAll('/',' / '))
 if(zh||!/\p{Script=Han}/u.test(value))return value
 if(deskEnglish.has(value))return deskEnglish.get(value)
 if(value.includes('\n'))return value.split('\n').map(deskText).join('\n')
 return value
  .replace(/^第 (\d+) 行谱面重复或不符合规则 \/ Invalid map$/,'Row $1: duplicate or ineligible map.')
  .replace(/^游戏名 @(.+) 的 UID 是 #(\d+)，与名单 #(\d+) 不符，请核对名单 \/ Check numeric name$/,'@$1 has UID #$2. The roster lists #$3. Check the roster.')
  .replace(/^已与房间断开，无法接收 !ref。请重连或用其他客户端接管。 \/ Disconnected · /,'Disconnected. Reconnect to receive !ref requests. ')
  .replace(/^IRC 连接中断 \/ /,'IRC disconnected: ')
  .replace(/(^| · )([^/\n]*[\u3400-\u9fff][^/\n]*?) \/ (?=[A-Za-z@#0-9])/g,'$1')
  .replace(/^未按时到齐：/,'Late arrivals: ').replace(/^正在进入 /,'Joining ').replace(/^正在核实房间 /,'Checking room ')
  .replace(/^未能确认入房 (.+)，请核对裁判权限，再用「接管已建房」$/,'Could not confirm entry to $1. Check referee access and rejoin the existing room.')
  .replace(/^登录或入房失败 /,'Login or join failed: ').replace(/^建房成功 /,'Room created: ')
  .replace(/^建房回执名称不符，请手动核对 /,'Room name mismatch. Check ').replace(/^房间不存在 /,'Room not found: ')
  .replace(/^房间已满 /,'Room full: ').replace(/^入房或发言被拒 /,'Cannot join or send messages: ')
  .replace(/^房号或房名不符，请核对 MP /,'Wrong room ID or name. Check MP ').replace(/^未确认入房，请重试原房 /,'Join unconfirmed. Retry ')
  .replace(/^图池分组、ID 或重复项错误 /,'Invalid pool group, ID or duplicate: ')
  .replace(/^个人倍率中的玩家不在名单：/,'Player not on roster: ').replace(/^个人倍率重复：/,'Duplicate multiplier: ')
  .replace(/^请检查游戏名或 UID：(.+)。每行一人，或用逗号分隔。$/,'Check name or UID: $1. Use one per line or separate with commas.')
  .replace(/^请检查 /,'Check: ').replaceAll('未找到用户','Player not found').replaceAll('和其他名单项是同一玩家','Duplicate player')
  .replaceAll('请使用当前游戏名','Use the current username').replaceAll('未找到或模式不匹配','Missing map or wrong mode')
  .replace(/出分相隔 (\d+) 秒/,'Scores arrived $1s apart').replace(' 离房',' left')
  .replace('未能核实 MP 成绩','MP scores unverified').replace('MP 分数一致，需核实掉线','MP scores match, check disconnect')
  .replace('MP 与 IRC 成绩不符','MP and IRC scores differ').replace('本图暂不计分，请核对后校准进度。','Point withheld. Review the game and correct progress.')
  .replace('两次核对均未在房，可能掉线','Absent twice, possible disconnect').replace('不在房间','Not in room')
  .replace('仍显示 Playing，请确认客户端状态','Still playing. Check client status').replace('未收到成绩','Missing score')
  .replace('成绩已收齐，可能漏收结束回执。','All scores received. The finish message may be missing.').replace('请核对 MP 记录。','Check MP history.')
  .replaceAll(' / 实际 ',' / actual ').replaceAll('未确认','unknown').replaceAll(' 不允许使用',' not allowed')
}
