# 通透 TonTo v1.0.4 · Quansheng UV-K10 Pro

[中文](#中文) · [English](#english) · [v1.0.4 source / 版本源码](https://github.com/iittu/TonTo-uvk10pro/tree/v1.0.4)

**[下载 v1.0.4 固件包 / Download firmware ZIP](https://github.com/iittu/TonTo-uvk10pro/releases/download/v1.0.4/TonTo-v1.0.4-UV-K10-Pro.zip)** · [SHA-256 校验文件 / Checksums](https://github.com/iittu/TonTo-uvk10pro/releases/download/v1.0.4/SHA256SUMS.txt) · [中英双语发布说明 / Release notes](https://github.com/iittu/TonTo-uvk10pro/releases/tag/v1.0.4)

**[在线选择 App、下载与刷写 / Configure, download and flash](https://iittu.github.io/TonTo-uvk10pro/)** · [K10 App 适配目录 / Porting notes](docs/k10-apps.md)

## 中文

**[更新 Pager TX 1.2](https://iittu.github.io/TonTo-uvk10pro/?apps=pager_tx#apps)**　已运行 TonTo v1.0.4 的手台正常开机，连接 USB，点击「安装所选 App 与字库」。原槽升级，无需卸载或重刷主固件。发中文给 ADVISOR 时选「BP机」。没有拼音候选字时按 `1` 切换为「K5」或「配对」。发给 BB Pager RX 请选择「配对」。

**[更新 BB Pager RX 1.1](https://iittu.github.io/TonTo-uvk10pro/?apps=pager_rx#apps)**　已运行 TonTo v1.0.4 的手台正常开机，连接 USB，点击「安装所选 App 与字库」。保留原传呼号和铃声设置，无需卸载、重刷主固件或更新 Pager TX。收到 K5 的中文传呼后，若仍显示为英文或符号，按 `1` 切换当前消息的中英文显示。

**[安装收发两款 App](https://iittu.github.io/TonTo-uvk10pro/?apps=pager#apps)**　包含 Pager TX 1.2 和 BB Pager RX 1.1。旧版主固件请先备份配置和校准数据，再通过[工作台](https://iittu.github.io/TonTo-uvk10pro/)升级到 TonTo v1.0.4。 [按键及频率范围](docs/pager.md)

短按 PTT 预览并核对实际发射频率。若显示「有授权按MENU」，仅在已获授权时按 MENU，看到「按PTT单发」再按 PTT。预览 10 秒内有效，退出、超时或本次发送完成后需重新确认。

已通过 ARM 模拟收发、频段边界和模拟串口安装读回测试。尚未验证实机射频性能及第三方传呼机互通。

**通透（TonTo）** 是面向**带 GPS 和独立短波天线口的泉盛 UV-K10 Pro** 的社区固件。它以 **F4HWN Fusion v7.0.0** 为基础，沿用 f0c 的 K10 板级移植，将 F4 的双 VFO、分类菜单和 App 界面适配到 K10 的实体键盘、GPS、Si4732 收音芯片和 RGB 背光。TonTo 独立计版。开机版本栏和 SystemInfo 显示 TonTo 的版本，串口握手沿用 F4HWN v7.0.0 以兼容已有工具。

**从旧版升级**　先刷写 v1.0.4 主固件，再正常开机，在[工作台的「安装 / 删除 App」](https://iittu.github.io/TonTo-uvk10pro/#apps)点击「安装所选 App 与字库」。不勾选 App 即可只更新 K10Font 1.3。使用短波或调频广播的用户可一起更新 SW Radio 1.5 和 BroadcastFM 1.3。

![通透 v1.0.3 中文界面，展示双守名称和频率、语言菜单、主屏、应用列表、系统信息、短波、调频广播与 APRS](docs/screenshots/ui-zh.png)

图中是固件实际绘制的 128 × 64 LCD 帧，在 ARM 仿真中采集并等比放大。频率、电量和位置均为演示输入。

### K10 Pro 上可以做什么

| 功能 | 操作与表现 |
| --- | --- |
| 中英文切换 | 在「显示 → 语言」或 **Display → Lang** 选择并按 MENU 保存。首次刷机默认中文，开机可使用原厂字库，安装 K10Font 后优先使用配套字库。升级时保留已保存的语言选择。中文沿用 Olafi 的 11×12 字形和 8 像素小字行。双守时信道名与频率分行，英文界面保留 F4 的原始标签、字体和菜单排版。 |
| 面板操作 | A/B 切换活动行，V/M 切换频率与信道，Band 切换频段。调数值时左减右加，浏览列表时左上一项、右下一项。信道库为空时，V/M 可引导保存首个信道。长按 6 到达门槛即打开 Apps。 |
| 短波与调频广播 | **SW Radio** 支持 AM、LSB、USB、FM。短按 3 Mod 切解调，MENU 选择带宽或步进，左右键调值。优化后的 Si4732 冷加载在一台样机上约 1.27 秒，LSB 与 USB 之间切换复用已加载的补丁。安装 **SW Radio** 后，主屏按 **0** 直接进入 FM，按 **3 Mod** 依次切换 AM 短波、LSB、USB 和 FM。 |
| GPS 与内置 APRS | 按 GPS 快捷键后，状态栏依次用沙漏、放大镜、准星表示启动、搜星和已定位。GPSpos 显示定位状态、坐标、UTC、海拔和卫星数。主屏按 2 Msg 进入 APRS，可接收 Bell 202 / AX.25 包，发送位置或文字。位置可选实时 GPS 或手动坐标。首次手动编辑预填上海参考点，按 MENU 才保存。 |
| 定时位置报告 | APRS 中按 5 循环选择关闭、1、5、10 或 30 分钟。退出到主屏后继续计时，绑定启用时的发射频率，信道忙时等待。接收解码在 APRS 前台运行。 |
| 背光与蓝牙写频 | **Display → RGB** 提供七种待机背光颜色。GPS/BLE 分类提供 BLE 和 BTprog 写频开关，支持兼容客户端读取、编辑和回读信道。 |
| 系统信息与备份 | **SystemInfo** 显示版本、提交号和系统状态。随仓库提供的只读 USB 工具可将原厂开放的 511 个片外 Flash 扇区读两遍，逐扇区校验，再独立读取 4 KiB 校准区。 |

升级后首次启动会把原厂 1–999 号中的可转换信道导入同号的空 F4 槽。按 **V/M** 查看。已有 F4 信道优先，原厂区保留。打开 **GPS/BLE → BLE** 即可用兼容客户端写频，**BTprog** 开机默认开启，可在菜单关闭。写后重新读取并在手台重选信道。使用泉盛官方安卓 App 时，在 App 内连接 `UV-K10Pro-F4HWN`，再选择「读频」。[信道兼容范围](docs/k10-panel.md)

网页默认勾选 0 个 App。未选择 App 时，整包包含主固件和中文字库。网页的「刷写主固件」使用 DFU 模式。正常开机后，从「安装 / 删除 App」安装中文字库和所选 App，或读取设备列表并删除 App。安装和删除都校验整个槽位。组合可保存为通透工作台读取的整包 BIN，也可下载 ZIP 或提交 GitHub Issue 重新编译。刷写前可从「备份与校准」只读导出本机校准和 511 扇区镜像。

### 后续规划

- 网页通过蓝牙连接手台并安装 App。
- 探索奥维地图联动。K10 Pro 通过蓝牙连接手机或车机，将收到的 APRS 位置报告交给奥维地图，按呼号标注队友并更新位置。先验证目标平台可用的地图接入方式。

### 首次安装

1. 在原厂固件正常开机时，用 USB 数据线连接手台。安装 Python 的 `pyserial`，运行 `python3 tools/k10_backup.py --list` 查看端口，再运行 `python3 tools/k10_backup.py --port <端口>`。保存并核对两遍镜像、独立校准文件和校验清单。备份范围是原厂串口开放的片外区域，MCU Bootloader 和片内应用需单独考虑。[备份与恢复流程](docs/operations.md)
2. 按下方命令构建 **K10-ZH** 双语版。关机，按住 PTT 开机进入 K10 DFU，用支持 UV-K10 Pro 原始应用镜像的上传工具写入下表的主固件。
3. 正常重启，用支持 F4 App 槽位的安装工具先装字库，再装同版 SystemInfo 和 SW Radio。表中槽号从 0 起算；若安装工具从 1 编号，请按表中物理地址核对。覆盖前先检查槽位内容。
4. 打开 SystemInfo 查看版本，在 Display 切一次语言，然后依次打开短波和调频广播。APRS 已内置，主屏短按 2 即可进入。[完整键位说明](docs/k10-panel.md) · [双语界面验收](docs/k10-zh.md)

**验证范围。** v1.0.3 的中英文切换、双守信道名、菜单和配套应用通过 ARM 仿真，尚未在实机复验。开发样机完成了短波与 FM 广播接收，并与运行 F4 v7 的 UV-K1 在 438.800 MHz 完成无亚音双向语音测试。v1.0.0 的双语构建已在样机写入，三个 App 和字库槽位逐字节回读通过，原厂校准与同机备份一致。APRS 编解码、手动位置和后台定时逻辑通过软件回环或 ARM 仿真。v1.0.2 的蓝牙握手修复已在 REDMI K90（Android 16、泉盛官方 App 1.2.0）上验证连接与读频，读频完成后 App 打开了信道列表。官方安卓 App 写频、APRS 空口收发和射频仪表指标仍待实机验收。

## English

**[Install Pager TX 1.2](https://iittu.github.io/TonTo-uvk10pro/?apps=pager_tx#apps)** on TonTo v1.0.4. In Chinese mode, press `1` outside Pinyin composition to cycle through BP (standalone pager), K5 and PAIR (BB Pager RX). [Update BB Pager RX to 1.1](https://iittu.github.io/TonTo-uvk10pro/?apps=pager_rx#apps) in place to receive Chinese and mixed text from K5 senders. Press `1` to switch decoding for the current message. Press PTT to review the TX frequency. Where authorized, confirm the extended frequency with MENU and press PTT again within ten seconds. Confirmation expires after one attempt. Tested in emulation only.

**TonTo (通透)** is community firmware for the **Quansheng UV-K10 Pro with GPS and a dedicated shortwave antenna connector**. It combines **F4HWN Fusion v7.0.0** and f0c’s K10 board port with support for the K10 keypad, GNSS receiver, Si4732 receiver and RGB backlight. TonTo has its own version number on the startup screen and in SystemInfo. The serial handshake retains the F4HWN v7.0.0 identity for compatibility with existing tools.

**Upgrading**　Flash the v1.0.4 main image, boot normally, then use [App management](https://iittu.github.io/TonTo-uvk10pro/#apps) to install K10Font 1.3. An empty app selection updates only the font. If installed, update SW Radio to 1.5 and BroadcastFM to 1.3 in the same step.

![TonTo v1.0.3 showing the F4 home screen, channel names, language, launcher, SystemInfo, shortwave, broadcast FM and APRS](docs/screenshots/ui-en.png)

These are 128 × 64 LCD frames rendered by the firmware in ARM emulation and enlarged with nearest-neighbor scaling. Frequencies, battery readings and coordinates use demonstration inputs.

### What works on the K10 Pro

| Feature | How to use it |
| --- | --- |
| English and Simplified Chinese | Select **Display → Lang** and press MENU. Fresh installs use Simplified Chinese with the factory glyphs at boot and prefer K10Font once installed. Upgrades retain the saved language setting. Chinese uses Olafi’s 11×12 glyphs and compact eight-pixel rows. Names and frequencies have separate rows in dual watch. English uses the original F4 labels, fonts and menu layout. |
| K10 keypad | A/B selects the active VFO, V/M switches between frequency and memory, and Band selects the band. Left decreases a value or selects the previous list item. Right increases it or selects the next item. V/M offers to save the first channel when memory is empty. Hold 6 to open Apps as soon as the hold threshold is reached. |
| Shortwave and broadcast FM | **SW Radio** supports AM, LSB, USB and FM. Press 3 Mod to change demodulation, MENU to select bandwidth or tuning step, and the arrows to adjust. One test unit took about 1.27 seconds for the optimized Si4732 cold start. LSB and USB share the loaded patch. With **SW Radio** installed, press **0** for FM, then **3 Mod** for shortwave AM, LSB, USB and back to FM. |
| GPS and resident APRS | The status bar shows an hourglass at power-on, a magnifying glass while searching for satellites and a crosshair for a current fix. GPSpos shows fix status, coordinates, UTC, altitude and satellite count. Press 2 Msg for the Bell 202 / AX.25 receiver, position reports and text messages. Choose a live GPS fix or enter coordinates manually. The editor initially suggests a Shanghai reference point and saves it only when confirmed. |
| Periodic position reports | In APRS, press 5 to select Off, 1, 5, 10 or 30 minutes. The timer continues on the home screen, stays bound to the transmit frequency selected when armed, and waits on a busy channel. Packet reception runs while the APRS screen is open. |
| Backlight and Bluetooth programming | **Display → RGB** offers seven idle backlight colors. The GPS/BLE menu provides BLE and BTprog switches for reading, editing and verifying channels with a compatible client. |
| Diagnostics and backup | **SystemInfo** shows the firmware version, commit and system information. The read-only USB backup tool reads all 511 sectors exposed by stock firmware twice, compares each sector, then reads the 4 KiB factory calibration sector separately. |

On the first boot of this update, supported stock channels 1–999 are copied into empty F4 slots of the same number. Press **V/M** to view them. Existing F4 channels take priority. Enable **BLE** for Bluetooth channel writes. **BTprog** starts on and can be turned off in the radio menu. In the official Quansheng Android app, connect to `UV-K10Pro-F4HWN` and select Read Channels.

The web workbench starts with zero apps selected. The default bundle contains the main firmware and Chinese font pack. Use the firmware button with the radio in DFU mode. Boot normally to install the Chinese font and selected apps, or to list and delete installed apps. The tool verifies each installed or erased slot. Save the selection as a TonTo installation BIN or a ZIP, or request a fresh build via GitHub. The backup workspace can read factory calibration and the 511-sector external Flash window before flashing.

### Planned features

- Install apps from the browser over Bluetooth.
- Explore sending received APRS positions over Bluetooth to Ovi Maps on a phone or vehicle head unit, with a map marker updated for each teammate’s callsign.

### First installation

1. Boot stock firmware normally and connect a USB data cable. Install the Python package `pyserial`. Run `python3 tools/k10_backup.py --list`, then `python3 tools/k10_backup.py --port <port>`. Keep both external-flash images, the calibration copy and the verification manifest. The stock serial window excludes the internal MCU application and bootloader.
2. Build **K10-ZH** using the commands below. Power off, hold PTT and power on to enter K10 DFU. Use a UV-K10 Pro uploader that accepts a raw K10 application image to write the main firmware.
3. Reboot normally. Use an installer that supports the F4 app-slot protocol to install the matching font pack first, then SystemInfo and SW Radio. The table uses **zero-based** slots. Check the physical address if the installer numbers them from one, and inspect a slot before overwriting it.
4. Check the version in SystemInfo, switch languages in Display, and press 0 followed by 3 Mod to test FM and shortwave. APRS ships in the main firmware and opens with a short press of 2 on the home screen.

**Verification scope.** Language switching, dual-watch channel names, menus and companion apps passed ARM emulation for v1.0.3. Hardware validation of this release is pending. A development unit received shortwave and FM broadcasts and exchanged two-way voice at 438.800 MHz without subtones with an F4 v7 UV-K1. The v1.0.0 bilingual build was installed on the K10. All three app slots and the font slot passed byte-for-byte readback, and factory calibration matched the original backup. Software loopback and ARM emulation covered APRS frames, manual coordinates and the background timer. The v1.0.2 Bluetooth handshake fix was verified on a REDMI K90 running Android 16 and the official Quansheng app 1.2.0. The app connected, completed a channel read and opened the channel list. Channel writes in the official Android app, over-the-air APRS and instrumented RF measurements still need hardware acceptance.

## 构建与文件 / Build and files

工具 / Requirements: Arm GNU Toolchain **13.3.Rel1** (`arm-none-eabi-gcc` on PATH), CMake ≥ 3.22, Ninja, Python 3, Bash. 从仓库根目录执行 / Run from the repository root:

```bash
git clone https://github.com/iittu/TonTo-uvk10pro.git
cd TonTo-uvk10pro
cmake --preset K10-ZH
cmake --build --preset K10-ZH
(
    set -e
    mkdir -p build/K10-ZH/apps
    for app in sysinfo siradio fm; do
        (cd "App/apps/$app" && APP_LANG=zh_CN APP_EXTRA_CFLAGS=-DAPP_K10 bash build.sh)
        cp "App/apps/$app/"*.app build/K10-ZH/apps/
    done
    python3 tools/check_k10_build.py --build-dir build/K10-ZH
)
```

| `build/K10-ZH/` 下的产物 / Output | 写入位置 / Destination |
| --- | --- |
| `f4hwn.k10.bin` | MCU application at `0x08002000`, 120 KiB window |
| `K10Font.app` | External flash slot 45, `0x1FC000` |
| `apps/SystemInfo.app` | Slot 0, `0x1A2000` |
| `apps/SWRadio.app` | Slot 1, `0x1A4000` |
| `apps/BroadcastFM.app` | Optional slot 2, `0x1A6000` |

## 来源与许可 / Credits and licenses

- F4HWN Fusion v7.0.0 · [Armel / F4HWN and contributors](https://github.com/armel/uv-k1-k5v3-firmware-custom)
- K10 board support · [f0c/uv-k10-pro-firmware-custom](https://github.com/f0c/uv-k10-pro-firmware-custom/tree/f59b10e779f6aad19c3cb7d667d45f738c432c0c)
- LCD glyphs · [Olafi](https://github.com/iittu/uvk10pro-Olafi-firmware/tree/bec6d615b52b4073d5706dc8f48c2aab01b0cff2/App/ui/fonts/losehu) · [losehu](https://github.com/losehu/uv-k5-firmware-custom/tree/49222a9f431a006dfaaaa665b839e4953b1a1882) · [Font credits including legacy K10Font 1.1](App/ui/fonts/k10-zh/NOTICE.txt)
- APRS modem · [guanzi008/uv-k10pro-firmware](https://github.com/guanzi008/uv-k10pro-firmware) · [MIT license](App/app/k10_aprs.LICENSE)
- 主固件采用 Apache-2.0，各组件保留各自许可。The main firmware is Apache-2.0 licensed. Bundled components retain their respective licenses. [LICENSE](LICENSE) · [NOTICE](NOTICE)
- [板级架构与 Flash 地址图 / Board architecture and flash map](docs/architecture.md) · [操作流程 / Operations](docs/operations.md)
