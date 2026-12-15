# TonTo v1.0.3 中英文显示与字库

在「显示 → 语言」或 **Display → Lang** 选择中文或 English，按 MENU 保存。主界面、菜单和配套应用共用语言设置。升级时保留已保存的选择。

## 升级

1. 在 [TonTo 工作台](https://iittu.github.io/TonTo-uvk10pro/) 刷写主固件 `f4hwn.k10.bin`。
2. 正常开机后进入「安装 / 删除 App」，点击「安装所选 App 与字库」。不选 App 时只安装 `K10Font.app` 1.3。短波与调频应用可同时更新到 SW Radio 1.5 和 BroadcastFM 1.3。
3. 字库仍占用从零开始计数的槽 45（`0x1FC000–0x1FDFFF`）。使用 TonTo 随包的字库，勿写入 Olafi 的整套资源镜像。遇到槽位冲突时先核实已有内容。

## 显示规则

- 保留 F4 的双 VFO、分类菜单、按键和信道格式。中文正文用 Olafi 的 11×12 点阵，每字前进 12 列。紧凑行用 8×8 字格，每字前进 9 列。混排英文使用五列点阵，英文界面沿用 F4 字体。
- 双守「名称＋频率」中，中文名称、数字频率各占一行，两行间留一像素。菜单反色标签和末行提示只使用所在的 8 像素。信道名编辑器保留 F4 的逐字节光标，汉字对应两个光标格。
- K10Font 1.3 收录 321 个界面用字。其余 GB2312 信道名用原厂字库。保留 K10Font 1.1 的设备也可使用新的排版，安装 1.3 后才会换成新字形。两套字库均不可用时暂时显示英文。
- 手动验收时，反复切换语言，检查双守两行的中文及混合信道名、频率末位、菜单相邻三项、扫描表混合编辑、应用列表、短波、调频和 APRS 消息页。显示检查可按 EXIT 退出。

## 复现

按 [README](../README.md) 构建 K10-ZH 和三个配套 App。字形子集已随源码保存。重新提取时使用 [Olafi 的对应版本](https://github.com/iittu/uvk10pro-Olafi-firmware/tree/bec6d615b52b4073d5706dc8f48c2aab01b0cff2)，并在更新后重新构建。仿真依赖 Unicorn 2.1.4 和 pyelftools。

```sh
python3 tools/k10_zh_font.py /path/to/uvk10pro-Olafi-firmware
cmake --build --preset K10-ZH
python3 tests/k10_zh_ui.py build/K10-ZH /path/to/uvk10pro-Olafi-firmware --frames build/lcd
```

追加 `--legacy /path/to/unpacked-v1.0.2` 可测试旧字库升级。字形来源见 [NOTICE.txt](../App/ui/fonts/k10-zh/NOTICE.txt)，固件包内的 `verification.json` 记录主镜像及配套文件校验值。
