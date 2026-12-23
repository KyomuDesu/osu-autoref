# AutoRef · beta v1.3.2

### DISCLAMER: THIS IS BASICALLY VIBE CODED AND UNEXPECTED BUGS MIGHT OCCUR.

[下载 Windows x64 版](https://github.com/KyomuDesu/osu-autoref/releases/download/beta-v1.3.2/AutoRef-Beta-v1.3.2.exe) · [版本说明](https://github.com/KyomuDesu/osu-autoref/releases/tag/beta-v1.3.2) · [Kyomu's Desktop 文章](https://kyomu.me/articles/9/)

> beta v1.3.2 · Windows x64 · Pre-release。支持资格赛和正赛。建议赛前用实际规则演练一场，因为还在 beta 阶段，比赛期间目前还需要裁判值守。

AutoRef 是 Windows 上的 osu! 赛事可视化自动裁判工具。使用裁判自己的 IRC 账号，管理赛事档案、图池、场次、选手到场、资格赛补图和正赛 Ban / Pick 与计分。支持中文与英文。

## v1.3.2 使用说明

- 图池页每列默认显示 6 行，TB 单独输入。开启单图倍率后，在已保存赛事的图池页右上方点「自定义单图倍率」。
- 赛事库每页显示 5 个赛事。拖动左侧三横杠调整顺序，拖到列表上方或下方停留片刻即可跨页。编辑赛事后保留原位置。
- 赛事规则 → 裁判规则 → 先手与权限 → 允许 TB Show，默认关闭。开启后，正赛正常结束时两队各有一名队员在 60 秒内输入 `!tb` 即可开始 Freemod 表演赛。表演赛不限制个人 Mod，允许 Autopilot、Relax 和游戏支持的任意组合，不强制 NF，不计入正式比分。正式 TB 和 FM 的限制不变。
- 正赛结束或资格赛补图完成并核对后，房间将在 60 秒后自动关闭。点弹窗的「确认」只收起提示。提前关房可点复制 MP 链接左边的 `!mp close`。倒计时期间点「人工接管」取消本次自动关房。
- 人工接管期间，裁判可以在聊天框输入 `!unpause`。仅对已核实的选手暂停发送取消计时指令，不会结束系统准备计时，操作后仍由裁判控房。
- 使用裁判录入 Protect 时，两队可以任意顺序填报。双方提交且先手确定后才公布结果。
- 首次启动时可选择是否自动更新，默认勾选。之后可在设置中更改。更新后优先显示 GitHub 对应版本的发布说明，离线时显示内置说明。新版下载并校验后，在没有进行中房间的情况下正常退出程序以安装，更新前会备份本地数据和旧程序，只保留最近一次成功更新前的备份。安装完成后会按新版版本号命名并自动重启。

## 首次使用与资格赛

1. 将 AutoRef-Beta-v1.3.2.exe 放入可写目录。需要 Windows 10/11 x64 和 Edge WebView2。升级前先备份同目录的 RefData（旧版为 RefData7），再把新版放在旧版旁边。首次迁移会复制并校验旧数据，下一次启动复核通过才会尝试将旧目录移至回收站。不要让两个实例同时控房。
2. 需要使用游戏名和 IRC 密码登录。具体的 IRC 密码怎么看在[这里](https://osu.ppy.sh/home/account/edit)，打开后翻到最底下就是自己的 IRC 用户名和密码。同时也建议在设置中添加 osu! OAuth Client ID 和 Client Secret 以核对 MP 历史。
3. 创建赛事，加入 Qualifiers，按 Mod 每行粘贴一个谱面 ID。新建场次，检查时区、开赛时间、名单和自动加入设置。
4. 选手缺席时，点「缺员开赛」分别设置等待、暂时跳过或本场不再等待。选手归队后重新核验。准备超时默认等待裁判。后续可能会添加可选到时间强制开始的规则，不过目前 beta 版本还是没有那么强硬，辛苦裁判手动核对下具体情况。
5. 选手可输入 `!timeout` 或 `!ref`。暂停申请人或房间裁判可用 `!unpause` 提前结束当前暂停。支持打完后自动补图。

## 裁判共享

可直接交换单场 JSON，在相同阶段导入。也可由赛事负责人准备**独立的私有 GitHub 仓库** ，需要自行邀请 Collaborators。

每台电脑安装 GitHub CLI 并执行 `gh auth login`。在赛事的「比赛」页点击「配置 GitHub」，填 owner/repo 并保存。每个仓库只对应一个赛事。其他裁判从赛事库底部的「从 GitHub 导入赛事」首次下载，可单独开启启动时更新。

同步文件 autoref.json 仅包含赛事规则、图池、赛程和名单，大小上限 950 KB。聊天、房间号链接、逐图成绩、凭据与诊断日志会留在本机。

同步不提供实时协同控房。

## 多房与同步

从房间标签栏点「＋」打开另一场。资格赛最多同时管理 4 间，正赛最多 5 间。

由于 osu! 官方会限制非 bot 账户的建房名额，而且我不认为比赛会达到同时有 5 场比赛但是全比赛只有 1 个人工裁判这么草台班子的事情发生，所以达到 4 间后请接入已有房间。

首次同步请全选。之后可按赛事单独同步场次、图池或规则。阶段不同的两个档案不能直接局部同步。

## 正赛

1. 在「阶段」选好 BO 和 Protect、Ban、Pick 顺序。到「图池」分组粘贴谱面 ID。每场比赛单独填写开赛时间、时区和名单。队长默认为各队第一行的玩家。
2. 核对开赛后，按房间提示 Roll 并决定顺序。轮到本队时发送 `ban HD1`、`pick NM2` 或直接发图号。
3. `!timeout` 申请暂停，当前倒计时结束后按队列执行。申请人或房间裁判可用 `!unpause` 提前结束当前暂停，输入 `!ref` 请求人工处理。
4. 点「人工接管」后，可手动切图或开赛。软件继续监听房间回执。恢复自动前核对当前谱面、比分和暂停队列，请在必要时校对进度。

## 正赛校对

确认先手后，在人工接管下点击「校对进度」。逐行核实队伍、Protect、Ban、Pick 和胜方。顶部按已判胜的图重新计分。

[四套赛事规则与模拟范围](RULES.md)

## 反馈与贡献

遇到问题请提交 [Issue](https://github.com/KyomuDesu/osu-autoref/issues)，附版本、比赛阶段、复现步骤、预期和实际结果。分享日志前请删掉密码、Token、私人聊天和未公开成绩。欢迎通过 [Pull Request](https://github.com/KyomuDesu/osu-autoref/pulls) 提交新功能或修复，并附上测试方法。

如果你的比赛规则比较小众，我其实没有什么很好的办法能覆盖到所有的规则，如果需要自定义一些奇奇怪怪的功能，建议 Fork 一下这个 repo，按需求自己修改源码。

## 开发

Windows x64 · Python 3.12，推荐使用独立虚拟环境。

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -q
python -m PyInstaller --noconfirm AutoRef.spec
.\dist\AutoRef-Beta-v1.3.2.exe --self-test
```
