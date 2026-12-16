# AutoRef · Beta v1.1

> ⚠️ 目前正赛 Bug 较多，请勿用于正赛。仅建议在有人值守的资格赛测试。
> Main-stage automation has known bugs. Use only for supervised qualifier tests.

AutoRef 是 Windows 上的 osu! 赛事裁判工具。使用裁判自己的 IRC 账号，管理赛事档案、图池、场次、选手到场和资格赛补图。支持中文与英文。

## 开始测试

1. 从 [Beta v1.1](https://github.com/KyomuDesu/osu-autoref/releases/tag/beta-v1.1) 下载 EXE，放入可写目录。需要 Windows 10/11 x64 和 Edge WebView2。升级前先备份同目录的 RefData7，再把新版放在旧版旁边。不要让两个实例同时控房。
2. 用游戏名和 IRC 密码登录。可在设置中添加 osu! OAuth Client ID 和 Client Secret 以核对 MP 历史。记住的登录凭据保存在 Windows 凭据管理器。
3. 创建赛事，加入 Qualifiers，按 Mod 每行粘贴一个谱面 ID。新建场次，检查时区、开赛时间、名单和自动加入设置。纯数字游戏名用 @970，数字 UID 用 #970。
4. 选手缺席时，点「缺员开赛」分别设置等待、暂时跳过或本场不再等待。选手归队后重新核验。仅本图强开会跳过 Ready，请谨慎操作。准备超时默认等待裁判。
5. 选手可输入 !timeout 或 !ref。人工接管会停止新的自动操作，已提交给 Bancho 的开赛倒计时仍可能继续。人工比赛后先核对 MP 或手动校准进度。补图按图合并，未到者排尾重试一次。

## 裁判共享

可直接交换单场 JSON，在相同阶段导入。也可由赛事负责人准备**独立的私有 GitHub 仓库**，仅邀请可信裁判。每台电脑安装 GitHub CLI 并执行 `gh auth login`。在赛事的「比赛」页点击「配置 GitHub」，填 owner/repo 并保存。每个仓库只对应一个赛事。绑定后才显示「更新」和「上传」。其他裁判从赛事库底部的「从 GitHub 导入赛事」首次下载，可单独开启启动时更新。直播执裁期间暂停共享。v1.0 的全局地址不会自动沿用。

同步文件 autoref.json 包含赛事规则、图池、赛程和名单，大小上限 950 KB。聊天、房间号链接、逐图成绩、凭据与诊断日志留在本机。不要把秘密写入赛事名或名单。更新前备份到 profiles-before-sync.json。双方都修改同一赛事时会停止同步，先备份再人工核对。删除本地赛事不会删除远端副本。同步不提供实时协同控房。

## 正赛校对（实验功能）

确认先手后，在人工接管下点击「校对进度」。逐行核实队伍、Protect、Ban、Pick 和胜方。顶部按已判胜的图重新计分。跳过的 Ban 或 Protect 需明确标为跳过。校对不会伪造个人分数。确认后仍是人工模式，核实预览再恢复自动。比赛中、开局倒计时中、出现重复选图或错误 TB 时不可覆盖记录。

[四套赛事规则与模拟范围](RULES.md)

## 开发

Windows x64 · Python 3.12，推荐使用独立虚拟环境。

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -q
python -m PyInstaller --noconfirm AutoRef.spec
.\dist\AutoRef-Beta-v1.1.exe --self-test
```

自测使用临时目录和模拟对局。请勿提交 RefData7 或真实比赛日志。后续修复使用 v1.1.x，功能更新使用 v1.2 等次版本号。
