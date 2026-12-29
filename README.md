# <img src="./assets/AutoRef.svg" width="64" align="absmiddle" alt=""> AutoRef · beta v2.1.1

**中文** | [English](./README.en.md)

### DISCLAIMER: THIS IS BASICALLY VIBE CODED AND UNEXPECTED BUGS MIGHT OCCUR.

AutoRef 是一款运行在 Windows 上的 osu! 自动裁判工具。你可以用自己的 IRC 账号执裁资格赛和正赛。

[下载 Windows x64 版](https://github.com/KyomuDesu/osu-autoref/releases/download/beta-v2.1.1/AutoRef-Beta-v2.1.1.exe) · [版本说明](https://github.com/KyomuDesu/osu-autoref/releases/tag/beta-v2.1.1) · [Kyomu's Desktop 文章](https://kyomu.me/articles/9/)

目前仍是 beta 阶段，比赛期间请安排裁判值守。

在右上角的「设置」里可以调整字号、主题色和深浅模式。

## 第一次开赛

双击启动 exe。

1. **登录裁判账号。** 在 [osu! 账号设置](https://osu.ppy.sh/home/account/edit) 页面底部找到 IRC 用户名和密码，登录 AutoRef。
2. **创建赛事档案。** 按向导填写赛事名称、队伍人数和比赛规则。
3. **导入图池。** 在「图池」里选好阶段，把谱面 ID 粘贴到对应的 Mod 栏，每行一个。
4. **安排场次。** 在「比赛」里新建一场比赛，选好阶段，填写开赛时间、时区和名单。核对信息后就可以创建房间，邀请选手入场。

如果同时裁好几场，点房间标签栏的「＋」就能打开另一场。AutoRef 最多能同时管理 4 个资格赛房间或 5 个正赛房间。

由于 osu! 官方会限制非 bot 账户的建房名额，而且我不认为比赛会达到同时有 5 场比赛但是全比赛只有 1 个人工裁判这么草台班子的事情发生，所以达到 4 间后请接入已有房间。

## 比赛中

**资格赛有人没来怎么办？** 准备时间到了仍然缺人，AutoRef 会等裁判决定。点「缺员开赛」后，可以让迟到的选手先跳过几张图，也可以把确定不来的选手标为本场不再等待。

**正赛怎么报图？** 轮到本队时，直接发 `NM4` 就行。也可以把动作放在图号前后，比如 `pick nm4`、`nm4 ban` 或 `prot nm4`。简写 `p` 在 Pick 和公开 Protect 回合都能用，Ban 回合用 `b`。请把报图单独发一条。比如 `pck nm4` 仍然算 Pick，但「选 NM4 吧」会被当作聊天。如果动作和当前回合不符，AutoRef 会提醒你重新报图。

**准备时间到了，只有一队没准备好怎么办？** 在「计时与暂停」里把「准备超时」设为「使用未准备方的暂停」，AutoRef 会按报名名单判断该扣哪一队的次数。比如蓝队选手站在红队，扣的是蓝队的暂停。如果两队都没准备好，或者没法确定该扣哪队，裁判可以在比赛页的提示条里点「代队伍暂停」，查看剩余次数后再决定。选手超时后才准备好也没关系，全员 Ready 后会自动核对并开赛。

**中途接手正赛怎么补进度？** 点「人工接管」后打开「校对进度」。如果没有记录先手，先选好由谁开始 Pick 和 Ban，再按实际比赛补齐记录。正在打图时可以先选先手，等这张图打完再点「载入最新进度」。

**什么时候需要人工接管？** 如果需要手动切图、开赛或处理争议，点「人工接管」就能暂停自动操作。AutoRef 会继续记录房间里的变化。处理完后，如果面板上的进度和实际比赛一致，直接点「恢复自动」即可。正赛里如果有一张图判错了，可以先到「校对进度」改正那一局的胜方，比分会随之更新。

| 房间指令 | 用法 |
| --- | --- |
| `!timeout` | 选手申请暂停。 |
| `!unpause` | 申请人或房间裁判提前结束当前暂停。 |
| `!ref` | 选手请求裁判介入。 |
| `!tb` | 如果赛事开启了 TB Show，正赛结束后 60 秒内双方各有一名队员发送这条指令即可进入 TB Show。             |

## 多位裁判怎么共享赛事？

只交接一场比赛时，把这场比赛导出为 JSON 发给接手的裁判，对方在同一阶段导入即可。如果几位裁判要一起负责整届赛事，可以通过 GitHub 共享赛程、名单、图池和规则。

**赛事负责人**为这届赛事创建一个私有 GitHub repo，邀请其他裁判加入。在 AutoRef 的「比赛」页点击「配置 GitHub」，填入 `owner/repo`，保存后首次上传时选中全部内容。

**其他裁判**在赛事库底部点击「从 GitHub 导入赛事」，填入同一个 repo。之后图池或赛程有变动，在「比赛」页点「更新」就能拿到最新安排。

每位使用同步功能的裁判都需要在自己的电脑上安装 GitHub CLI，并运行一次 `gh auth login` 登录。

## 反馈与贡献

如果遇到问题，欢迎到 [Issues](https://github.com/KyomuDesu/osu-autoref/issues) 告诉我你用的是哪个版本、当时正在做什么，以及程序出现了什么异常。

如果你的比赛规则比较小众，我其实没有什么很好的办法能覆盖到所有的规则，如果需要自定义一些奇奇怪怪的功能，建议 Fork 一下这个 repo，按需求自己修改源码。

同时也欢迎 [Pull Request](https://github.com/KyomuDesu/osu-autoref/pulls)。

## 开发

Windows x64 · Python 3.12，推荐使用独立虚拟环境。

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -q
python -m PyInstaller --noconfirm AutoRef.spec
.\dist\AutoRef-Beta-v2.1.1.exe --self-test
```

比赛逻辑在 [autoref/match](autoref/match)，裁判端在 [autoref/desk](autoref/desk)，界面在 [web](web)。在项目根目录运行 `python studio.py` 启动程序，或用 `python -m tools.qa_views` 离线预览各个页面。
