# 正赛规则与测试范围

程序以赛事保存的配置为准。以下规则用作测试参考。请勿将选择赛制理解为启用了某个世界杯的全套规则。

| 参考 | 本版覆盖的场景 | 后续可增加的功能 |
| --- | --- | --- |
| [OWC 2026](https://osu.ppy.sh/wiki/en/Tournaments/OWC/2026) | 分阶段 BO、ABBA、先后手、延迟请求与掉线窗口 | 追加暂停前征求双方同意、首犯警告计数、直播证据登记 |
| [3WC 2026](https://osu.ppy.sh/wiki/en/Tournaments/3WC/2026) | 3v3、高点自选顺序、FM 单图倍率、TB 默认不加权 | 多人超额上场时预览最低三人成绩并由裁判确认，检查 NF 异常 |
| [4WC 2026](https://docs.google.com/document/d/1ad9X6wSWcFDVbkxqtzCurfls12XE06NHFTOzopZWI70/edit) | 先 Pick 后 Ban 的联动选项、队员代 Pick、TB 禁暂停、重赛阵容检查 | 单队补图配额、迟到自动失去 Roll 权、仅替换掉线选手 |
| [5WC 2026](https://docs.google.com/document/d/1VBMH-IER9ZwhnShS3OnHFIa3o4ZBBx6_n0MSg5c381s/edit) | Protect、EZHD 双 Mod 计数、独立倍率、TB 倍率开关 | 双方私发完成后统一公布、延误累犯处罚预览、争议证据归档 |

## 复现

运行 `python -m unittest discover -q`。test_v11.py 选取阶段的 BO、Ban 和 Protect 数量、部分先手与 Mod 设置模拟双方交替得分至 TB。OWC、4WC、5WC 各七场，3WC 六场。Reset 按额外一场处理。模拟使用通用测试图池，未复刻官方地图和赛程。其他用例独立测试超时、手动恢复、冲突成绩、重复选图、提前获胜和校对期间的外部开赛。

本版不会自动采信截图、处罚迟到争议、按第三方规则强踢或按最低分自行判胜。不同赛事关于强开秒数、掉线证据和处罚的规定并不一致。需要判断时由裁判核实 MP、名单和 IRC 记录。
