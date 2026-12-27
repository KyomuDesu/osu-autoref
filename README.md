# AutoRef 早期版本存档

这里保留了 AutoRef 第一次公开发布前的 16 个内部版本。从 Beta 7 开始，界面从 Tkinter 换成了 WebView2。想看最早的 AutoRef 长什么样，可以从 [Beta 1](./Beta1) 和 [Beta 7](./Beta7) 开始。

[下载全部源码](https://github.com/KyomuDesu/osu-autoref/archive/refs/heads/archive/early-betas.zip) · [当前版本](https://github.com/KyomuDesu/osu-autoref/tree/main)

| | | | |
|---|---|---|---|
| [Beta 1](./Beta1) | [Beta 2](./Beta2) | [Beta 3](./Beta3) | [Beta 4](./Beta4) |
| [Beta 5](./Beta5) | [Beta 6](./Beta6) | [Beta 7](./Beta7) | [Beta 8](./Beta8) |
| [Beta 9](./Beta9) | [Beta 10](./Beta10) | [Beta 11](./Beta11) | [Beta 12](./Beta12) |
| [Beta 13](./Beta13) | [Beta 14](./Beta14) | [Beta 15](./Beta15) | [Beta 16](./Beta16) |

## 这些源码是怎么找回来的

最早几版一直在同一个目录里改，直到 Beta 7 才开始逐版保存源码。Beta 1 到 Beta 5 按当时的修改记录还原，Beta 6 有留存的源码可以对照。

原以为 Beta 2 被覆盖了，后来发现当时的程序就叫 `AutoRef.exe`。还原的 7 个 Python 模块都能和它对上，重新打包后也跑通了离线演练。Beta 3 到 Beta 16 同样核对过当时的程序。只有 Beta 1 没找到原始 EXE，无法确认和当时交付的版本完全一致。

## 在 Windows 上运行

进入对应版本的文件夹后，按版本选择启动方式。

- Beta 1–6 使用 Tkinter，运行 `python app.py`。
- Beta 7–16 需要 WebView2 和 pywebview，安装后运行 `python studio.py`。

每个目录里的 `AutoRef.spec` 都已调整为相对路径，可以在该目录里用 `python -m PyInstaller AutoRef.spec` 打包。早期版本仅供回顾，请勿用于正式比赛。
