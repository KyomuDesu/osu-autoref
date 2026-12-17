# AutoRef · beta v1.2.1

### DISCLAMER: THIS IS BASICALLY VIBE CODED AND UNEXPECTED BUGS MIGHT OCCUR.

[下载 Windows x64 版](https://github.com/KyomuDesu/osu-autoref/releases/download/beta-v1.2.1/AutoRef-Beta-v1.2.1.exe) · [版本说明](https://github.com/KyomuDesu/osu-autoref/releases/tag/beta-v1.2.1)

> beta v1.2.1 · Windows x64 · Pre-release。支持资格赛和正赛。建议赛前用实际规则演练一场，因为还在 beta 阶段，比赛期间目前还需要裁判值守。

AutoRef 是 Windows 上的 osu! 赛事裁判工具。使用裁判自己的 IRC 账号，管理赛事档案、图池、场次、选手到场、资格赛补图和正赛 Ban / Pick 与计分。支持中文与英文。

## 首次使用与资格赛

1. 将 AutoRef-Beta-v1.2.1.exe 放入可写目录。需要 Windows 10/11 x64 和 Edge WebView2。升级前先备份同目录的 RefData7，再把新版放在旧版旁边。不要让两个实例同时控房。
2. 用游戏名和 IRC 密码登录。可在设置中添加 osu! OAuth Client ID 和 Client Secret 以核对 MP 历史。记住的登录凭据保存在 Windows 凭据管理器。
3. 创建赛事，加入 Qualifiers，按 Mod 每行粘贴一个谱面 ID。新建场次，检查时区、开赛时间、名单和自动加入设置。纯数字游戏名用 @123，数字 UID 用 #123。
4. 选手缺席时，点「缺员开赛」分别设置等待、暂时跳过或本场不再等待。选手归队后重新核验。仅本图强开会跳过 Ready，请谨慎操作。准备超时默认等待裁判。
5. 选手可输入 `!timeout` 或 `!ref`。暂停申请人或房间裁判可用 `!unpause` 提前结束当前暂停，已用次数不退还。人工接管会停止新的自动操作，已提交给 Bancho 的开赛倒计时仍可能继续。人工比赛后先核对 MP 或手动校准进度。补图按图合并，未到者排尾重试一次。

## 裁判共享

可直接交换单场 JSON，在相同阶段导入。也可由赛事负责人准备**独立的私有 GitHub 仓库**，仅邀请可信裁判。每台电脑安装 GitHub CLI 并执行 `gh auth login`。在赛事的「比赛」页点击「配置 GitHub」，填 owner/repo 并保存。每个仓库只对应一个赛事。绑定后才显示「更新」和「上传」。其他裁判从赛事库底部的「从 GitHub 导入赛事」首次下载，可单独开启启动时更新。直播执裁期间暂停共享。v1.0 的全局地址不会自动沿用。

同步文件 autoref.json 包含赛事规则、图池、赛程和名单，大小上限 950 KB。聊天、房间号链接、逐图成绩、凭据与诊断日志留在本机。不要把秘密写入赛事名或名单。更新前备份到 profiles-before-sync.json。双方都修改同一赛事时会停止同步，先备份再人工核对。删除本地赛事不会删除远端副本。同步不提供实时协同控房。

## 多房与同步

从房间标签栏点「＋」打开另一场。资格赛最多同时管理 4 间，正赛最多 5 间。共用同一账号的建房名额，达到 4 间后请接入已有房间。标签变红时先核对房名，再接管该房间。人工切图会依次发出谱面、Mod 和计时指令。

首次同步请全选。之后可按赛事单独同步场次、图池或规则。阶段不同的两个档案不能直接局部同步。遇到版本提示，优先更新两个客户端并备份数据。

## 正赛

1. 在「阶段」选好 BO 和 Protect、Ban、Pick 顺序。到「图池」分组粘贴谱面 ID，TB 只填一张。每场比赛单独填写开赛时间、时区和名单。队长排在各队第一位。1v1 使用游戏名，团体赛填两队队名。
2. 核对开赛后，按房间提示 Roll 并决定顺序。轮到本队时发送 `ban HD1`、`pick NM2` 或直接发图号。私下 Protect 由裁判录入，双方确认后公布一组结果。
3. 新赛事默认允许队员代 Pick、代 Ban 和申请暂停，重赛核对原阵容。同队连续 Pick 同一 Mod、累计 Ban 同一 Mod 默认均不限，赛事规则中可分别设为最多 1、2 或 3 次。房间开放 16 个位置，上场人数仍按赛制核对。
4. `!timeout` 申请暂停，当前倒计时结束后按队列执行。没有倒计时时直接开始。申请人或房间裁判可用 `!unpause` 提前结束当前暂停，不退还次数，后续暂停照常排队。输入 `!ref` 请求人工处理。聊天中的 `abort` 只提醒裁判。
5. 在掉线规则中设置自动 abort 时间窗口和每队每场次数。默认每队一次，Bancho 确认中止后才计数。超过窗口或用尽次数时，由裁判判断。裁判提示音音量调到 0 即静音。
6. 点「人工接管」后，可手动切图或开赛。软件继续监听房间回执。恢复自动前核对当前谱面、比分和暂停队列，必要时校对进度。

## 正赛校对

确认先手后，在人工接管下点击「校对进度」。逐行核实队伍、Protect、Ban、Pick 和胜方。顶部按已判胜的图重新计分。跳过的 Ban 或 Protect 需明确标为跳过。校对不会伪造个人分数。确认后仍是人工模式，核实预览再恢复自动。比赛中、开局倒计时中、出现重复选图或错误 TB 时不可覆盖记录。

[四套赛事规则与模拟范围](RULES.md)

## 反馈与贡献

遇到问题请提交 [Issue](https://github.com/KyomuDesu/osu-autoref/issues)，附版本、比赛阶段、复现步骤、预期和实际结果。分享日志前请删掉密码、Token、私人聊天和未公开成绩。欢迎通过 [Pull Request](https://github.com/KyomuDesu/osu-autoref/pulls) 提交新功能或修复，并附上测试方法。

## 开发

Windows x64 · Python 3.12，推荐使用独立虚拟环境。

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -q
python -m PyInstaller --noconfirm AutoRef.spec
.\dist\AutoRef-Beta-v1.2.1.exe --self-test
```

### v1.2.1 结算核对

正赛结算会显示双方总分和实际倍率。收到结束回执后，程序会短暂等待离房消息。若出分相隔至少 10 秒，或选手在本局中掉线，程序会尝试用 OAuth 核对 MP 中的谱面、开局时间、UID 和原始分数。离房异常、成绩不符或无法核实时，本图暂不计分。裁判可在人工接管后校准进度。

若迟迟没有结束回执，程序最多自动核对两次房间。提示仅在裁判端显示。请结合 MP 和选手反馈判断，不要仅凭超时认定掉线。

[中英文文案对照](./translations.csv)
