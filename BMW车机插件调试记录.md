# BMW F35 车机插件调试记录

> 记录时间：2026-12-01（同日代码核对 + 夜间实测后更新，**换机前完整快照**）；2026-12-02 换机后更新（tx 根因确诊与 2.0.0 移植见 4.12，高德复测判读见 4.10）
> 环境：BMW F35 330Li（NBT Evo，市场名 ID6 / 镜像命名 ID5_1803，见 4.0）+ Windows 11 离线机 + WSL Ubuntu + ENET；12-02 起为新机（Windows 11 + WSL2 Ubuntu-22.04），仓库路径 `~/git/nbtevo-carplay-advanced`
> 涉及仓库：ypat999 fork（本工作仓库，含 `release-2.0.0` 与 `third_party` 子模块）、st1ng 上游、PirouetteFlip 6wb、iDriveDeck

---

## 1. 车辆与车机信息

| 项目 | 值 |
|---|---|
| 车型 | 华晨宝马 330Li 运动曜夜版（F35） |
| VIN | `LBV8W5103JMK27235` |
| 主机 | NBT Evo；市场/UI 口径为 "ID6"，**镜像内部命名 ID5**（判定见 4.0） |
| 媒体版本 | TB/MB `006.017.006` |
| HMI | `NBTevo_ID5_1803_Release ID5_1803-510-1749MA Build 71` |
| 仪表 | **6WB 全液晶** |
| HUD | 有（风挡 HUD，F 系 MOST HUDTerminal 路径） |
| 屏幕 | 大屏（安装器检测为 1280×480 一档，全屏布局按实际选择） |
| CarPlay | 修车店刷写 + coding 开通全屏；来源是 1803 镜像原生能力，**与插件无关** |
| ECU | 原厂高功 B48，**未刷 tune**，DME 无锁 |
| 车机 IP | `169.254.199.99`（脚本默认，可连）；`169.254.56.118`（Bavarian 客户端发现） |
| 诊断网关 | `169.254.21.3` |
| 电脑 ENET 地址 | `169.254.105.186/16`（WSL eth0，mtu 9000） |
| WSL 其他网卡 | `eth2 172.20.10.4`（手机热点）、`loopback0`（Hyper-V，无地址） |

已知 `mm-ipod` 构建：
`ID5_1703-490-1650ZD_Build_139`、`ID5_1803-510-1749MA_Build_71`、`ID5_1903-490-1837J_Build_41`。

### 1.1 车机当前状态（2026-12-01 晚，换机前）

| 项 | 值 |
|---|---|
| 已装版本 | **PirouetteFlip 6wb fork v1.5.6**（`install --hud` 安装，非 2.0.0） |
| 车型开关 | `/var/opt/hmi/data/rw/carplaymenu/hud_car` = `6wb_hud` |
| 其余开关 | `hud_guidance`（开）、`cluster` = `most`、`debug_log`（**已删除**，下次 CarPlay 连接生效） |
| 验证结果 | 苹果地图全链路正常：`route_state 0→3→6`、`0x5202` 动作、`40 calls sent / 40 answered / refused 0`、风挡副本 `copies 1` |
| 未验证 | 风挡副本箭头是否切头、HUD 中文路名是否显示（下次上车看） |

### 1.2 进展补记（2026-12-02，换机后）

- **1.5.0 无箭头根因确诊**：本车 HUDTerminal 的画图调用只认 DSI 传输类型 **4**（tx 0 一律被 `code 41` 拒绝，与 MINI F56 issue #41 同类；BMW 原厂导航自身就用 4）。1.5.0 / 原 2.0.0 固定 tx 0 → 全部被拒 → 无箭头；6wb fork（v1.5.6，含上游 1.5.2/1.5.3 的 tx 自动机制）因此能画。详见 4.12。
- **tx 自动机制已移植进 release-2.0.0**（src/hud.h、src/probe.cpp、tools/hud_probe.sh、安装器 `--hud-tx`），语法验证通过，**未构建、未装车**（WSL 无 clang）。
- **高德/百度症状确认**：原厂导航 ✓、苹果地图 ✓、高德 ✗、百度 ✗（均无任何显示）——与 4.9 debug_log 结论一致；链路本身已通（苹果能画即证 tx/几何/双终端正常），问题收窄到 4.11 的"订阅声明不到位"假设，复测判读见 4.10。

---

## 2. 仓库与用途

| 仓库 | 远端 | 本地路径 | 分支/版本 | 用途 |
|---|---|---|---|---|
| **nbtevo-carplay-advanced（本工作仓库）** | `https://github.com/ypat999/nbtevo-carplay-advanced` | `~/git/nbtevo-carplay-advanced`（换机后） | `release-2.0.0`（HEAD `3d92b85`，另有未提交的 tx 移植改动，见 4.12） | 个人 fork，日常开发/试验 |
| 6WB 构建（子模块） | `https://github.com/PirouetteFlip/bmw-evo-id6-carplay-advanced-6wb` | `third_party/bmw-evo-id6-carplay-advanced-6wb`（gitlink `a595e17`，v1.5-1-ga595e17） | `main` | **现车安装的版本**，6WB + 风挡 HUD 修复 |
| EntryNav2 HUD（子模块） | `https://github.com/cerary/entrynav2-carplay-hud` | `third_party/entrynav2-carplay-hud`（gitlink `c021a94`） | `main` | EntryNav2 平台同类实现，协议/渲染参考（见 4.11） |
| 上游 | `https://github.com/st1ng/nbtevo-carplay-advanced` | 未单独 clone（已 fetch 分支） | `main` 1.5.0 / `release-2.0.0` | 原作者的更新来源 |
| iDriveDeck（inotbarnacle） | — | 旧 Windows 机 `\\192.168.1.50\misc\software\BMWCoding\iDriveDeck` | — | My Vehicle 下的仪表 App 套件（BoostDeck/ShiftDeck/WarmDeck/LaunchDeck/故障码等） |
| 离线清单 | — | `\\192.168.1.50\misc\software\BMWCoding\iDriveDeck_离线安装清单.md` | — | iDriveDeck 离线安装步骤 |
| PR #13 离线快照 | — | `third_party/reference/`（**未跟踪**，3.7M `.mhtml`） | — | FreZZZeR 的 hud_box/hud_hide 讨论存档 |

关键文档（本仓库内）：

- `README.md` 支持表（build 哈希白名单）
- `AGENTS.md`：MOST HUDTerminal / 6WB / hud-probe 说明
- `docs/upstream/CHANGELOG-1.5.0.md`、`docs/upstream/README-1.5.0.md`
- `tools/hud_probe.sh`、`tools/hud_sim.sh`、`tools/hud_c05.py`（2.0.0 新增）
- 旧 Windows 机的共享路径 `\\192.168.1.50\misc\software\BMWCoding\...` 仍然可用（换机后如需旧资料再访问）

### 2.1 仓库结构与工作流（2026-12-02 更新）

```
~/git/nbtevo-carplay-advanced/      ← ypat999 fork，当前分支 release-2.0.0（换机后直接在 ~/git 下，旧机 ~/git/carplay/ 层级不再使用）
├── src/                          ← hud.h / rghook.c / cpm.cpp / kombi.h / altscreen.h(2.0.0)
├── tools/                        ← hud_probe.sh / hud_sim.sh / hud_c05.py(2.0.0) / hu_discover.py
├── tests/                        ← pytest：test_hud_*.py、test_altscreen.py 等
├── BACKUP-27235/                 ← 装机备份（未跟踪；换机后由 BACKUP/ 改名）
├── BMW车机插件调试记录.md         ← 本文档
├── .gitmodules                   ← 子模块定义
└── third_party/
    ├── bmw-evo-id6-carplay-advanced-6wb/   ← 子模块（现车安装版本，内含 BACKUP/ 23M）
    ├── entrynav2-carplay-hud/              ← 子模块（EntryNav2 同类实现，见 4.11）
    └── reference/                          ← PR #13 mhtml + issue #32 html 离线快照（未跟踪）
```

分支与提交：

| 分支 | 提交 | 说明 |
|---|---|---|
| `release-2.0.0` | `3d92b85 init`（换机后重建历史，线性含 `e809ba2` 子模块注册 → `ae64267` merge） | **当前工作分支**，含 2.0.0 全部内容（见 4.8）+ 未提交的 tx 移植（见 4.12） |
| `main` | `3d92b85`（与 release-2.0.0 同点位；领先 origin/main 10 个提交，未推送） | 远端 origin/main 仍在上游 1.5.0 附近 |
| 子模块 | `a595e17`（6wb，车上构建）/ `c021a94`（entrynav2） | PirouetteFlip `main` v1.5.6 即车上正在跑的构建 |

工作流备忘：

```bash
# 新电脑恢复（含子模块）
git clone --recurse-submodules https://github.com/ypat999/nbtevo-carplay-advanced
cd nbtevo-carplay-advanced
git submodule update --init --recursive

# 同步上游
git remote add upstream https://github.com/st1ng/nbtevo-carplay-advanced
git fetch upstream

# 编译（见 build.sh）
sh build.sh

# 装车（HUD-only，务必先 Enable SSH）
sh carplay-advanced.sh install --hud --host root@169.254.199.99

# 卸载（用装它的那个仓库执行）
sh carplay-advanced.sh uninstall --host root@169.254.199.99
```

**重要**：`release-2.0.0` 是开发分支（`VERSION` 仍写 1.5.0，含 `alt_screen` 试验开关），**不要直接装车**；装车继续用 `third_party/` 里的 6wb 构建。

---

## 3. 已完成的操作

### 3.1 CarPlay HUD-only 安装（2026-12-01，成功）

命令（WSL，仓库根目录）：

```bash
cd ~/git/carplay/nbtevo-carplay-advanced
sh carplay-advanced.sh install --hud --host root@169.254.199.99
```

安装结果：

| 项目 | 值 |
|---|---|
| 模式 | HUD-only（`--mode hud`），**未打 HMI 补丁** |
| 识别 | iDrive 5，`ID5_1803-510-1749MA Build 71` |
| 仪表路径 | 无 Ethernet KOMBI → **MOST HUDTerminal**（`librghook-most.so`） |
| 插件目录 | `/var/opt/hmi/data/rw/Plugins/CarPlayMenu`（11 个文件） |
| 设置目录 | `/var/opt/hmi/data/rw/carplaymenu` |
| 改动 | `/opt/conn/bin/carplay/mm-ipod` 加 wrapper（mm-ipod + librghook preload）；`hud_guidance` 打开；`/bin/start_screen.sh` 加启动 hook |
| 电脑备份 | `BACKUP/20261201-144327-install-before`（6 文件+manifest）、`BACKUP/originals` |
| 电脑备份 2 | `BACKUP/20261201-064340-6008943-install`（含 installer-output.log） |
| 车机备份 | `/var/opt/carplay-advanced-backups/20261201-064340-6008943-install` |
| 其余 | 连接方式为一次登录复用；`X11 forwarding request failed` 属无害警告 |

重启说明：`OnOffDSICommander appreset` 因 `libsys_dsi_servicebroker.cpp-ne.so.4` 加载失败未生效，安装器自动改用 `libcpreboot.so`（`sysmgr_reboot`）重启成功。

### 3.2 iDriveDeck 菜单

此前已成功安装过一次 ID6Apps 菜单（`My Vehicle` 可进入）。重启后临时 SSH 失效属正常现象。

### 3.3 安装器版本结论

| 版本 | CarPlay 选项 | 说明 |
|---|---|---|
| 0.7.18 | 有（`Install / Uninstall / CarPlay Advanced HUD`） | 内置 HUD 安装，需联网下载 st1ng v1.3.0 |
| 0.7.19 | **无**（改为 `Install full-screen apps` 等） | 同时移除 HUD Gauges；新增 EntryNav2、被清空目录恢复 |

判断运行版本的特征：
- 页面出现 `Head unit（NBT Evo / EntryNav2）` 和 “EntryNav2 uses the head unit's existing SSH access” → 0.7.19
- 页面 Operation 含 `CarPlay Advanced HUD` → 0.7.18

### 3.4 换装 6wb fork（2026-12-01，成功）

1. 旧仓库 `uninstall`（`INSTALLER 1.3.0`，同一安装路径必须卸干净）
2. `bmw-evo-id6-carplay-advanced-6wb`（v1.5.6）执行 `install --hud`
3. 写开关 `hud_car=6wb_hud`（替代 `hud_layout` + `hud_inst` 组合）
4. 重连 CarPlay + 苹果地图导航 → 仪表箭头、距离、风挡副本全部出现
5. 日志验证：`layout 6WB`、`40 calls sent, 40 answered, refused 0`、`copies 1`

### 3.5 换机前的仓库操作（2026-12-01 晚）

- 本地目录整体替换为 fork `ypat999/nbtevo-carplay-advanced`；
- 拉取上游 `release-2.0.0` 分支并建本地分支，工作区切到 `release-2.0.0`；
- 原 `~/git/carplay/bmw-evo-id6-carplay-advanced-6wb` **移动**进 `third_party/`，注册为 git submodule（`git submodule absorbgitdirs`，`.git` 收进 `.git/modules/third_party/...`），`BACKUP/` 保留；
- 旧目录保留为 `nbtevo-carplay-advanced.bak-20261201`（27M，可删）。

---

## 4. 当前问题与排查方案

### 4.0 ID5 / ID6 判定结论（已结案）

安装器报 "iDrive 5"，与"我的车是 ID6"并不矛盾——**两个 "ID6" 指的不是同一件事**：

- **市场/UI 口径**：TB-006.017.006、瓷砖 UI、全屏 CarPlay，国内称 "ID6"。但镜像内部命名仍是 `NBTevo_ID5_xxxx`。铁证：6wb fork 作者实车明确是 "BMW F33 LCI, NBT EVO iDrive 6"（其 README），而支持表里的 build 全叫 `ID5_1803`、`ID5_1903`。
- **插件口径**：`is_id6()` 只检测 HmiMain3D 二进制里有没有编译进 variant `0x9c71`（CARPLAY_FULLSCREEN）的原生旋钮倾斜处理序列（[carplay-advanced.sh:780-788](file:///home/ywj/git/carplay/nbtevo-carplay-advanced/carplay-advanced.sh#L780-L788)）。本车二进制没有该序列 → 判 id5。

三条独立证据一致，判定无误读：version.txt 自报 `ID5_1803`；HmiMain3D SHA-256 精确命中已知 stock `ID5_1803-510-1749MA_Build_71` 条目（说明修车店未改 HMI 本体）；0x9c71 签名缺失。

**实际影响**：KIND 只决定默认安装模式和 full 模式补丁集；HUD 导航（librghook 注入 mm-ipod）在两种判定下完全相同。全屏已原生开通，**不需要 full 模式**，换装时坚持 `--hud`。

### 4.1 排查顺序

1. **数据层**：确认 CarPlay 已连、导航处于引导中、原厂导航未同时导航。
   ```bash
   ls -l /var/iap/pps/routeguidance   # 转弯时应持续更新
   ```
2. **插件层**：看 `hud_guidance` 开关与日志。
   ```bash
   tail -n 200 /var/iap/rghook.log
   ```
   关注：`HUD: MOST`、`registry: HUDTerminal 82/xx`、`cluster layout ...`、`fkt 210 op 9/f`（文字被拒）、`no street from the iPhone`。
3. **终端/句柄层**：跑 probe（约 40 秒，包含测试图与人工视觉确认）。
   ```bash
   sh carplay-advanced.sh hud-probe --host root@169.254.199.99
   ```
   输出保存为 `BACKUP/hud-probe-<时间>.txt`。
4. **布局层**：按 probe 结果选 6WA / 6WB / 82/02。
5. **冲突层**：原厂导航绘制会压制 CarPlay 绘制（停 5 秒后恢复）。

### 4.2 6WB 专用参数（代码核对后已修正）

**实测结论（2026-12-01 hud-probe）：旧版（1.3.0）自动检测失败，`hud_layout` 必须手写。** `detectLayout` 规则是 "0x1F 有尺寸**且 handle 5 无尺寸**才判 6WB"（[hud.h:1435-1466](file:///home/ywj/git/carplay/nbtevo-carplay-advanced/src/hud.h#L1435-L1466)），而本车 HUDTerminal 两套句柄**都应答**（0x1F/0x20 = 221×158 与 0x05-0x08 = 126×126），于是落到 6WA 分支，用 6WA profile 画在错误句柄上——这就是"无箭头"的直接原因。probe 同时确认：82/00、82/02 都在注册表（device 0101）。

**装 fork 后**：用单一开关 `hud_car=6wb_hud` 取代下面的手工组合（`hud_car` 同时设定布局、82/00 绘制与 82/02 副本、副本框映射、线宽缩放）。

旧版等价的手工写法（仅在没有 fork 时使用）：

```bash
echo 6wb > hud_layout          # 本车必写（自动检测规则不覆盖双应答终端）
echo "0 2" > hud_inst          # 82/00 绘制 + 82/02 收副本（风挡 HUD）
echo "21 22" > hud_hide        # 隐藏 6WB 自带距离条，避免遮挡箭头（纯手动）
```

生效方式：HUD-only 模式下绘制在 mm-ipod 里，**断开重连 CarPlay 即可**，不必整机重启（菜单项才需要重启）。验证用 `tools/hud_sim.sh` 写假路线。6WB 模式下箭头位置走平面自带映射 + (−4,+20) 偏移，**不需要手工画框**。

> ⚠️ **`hud_box` 在 6WB 下无效**：`start()` 先读 `hud_box`，但 worker 里 `detectLayout() → use6wb()` 会把 `g_boxMode` 强制回 `kBox6wa`，`polygon()` 只在非 6wa 模式套用 `g_box`（[hud.h:1415-1417](file:///home/ywj/git/carplay/nbtevo-carplay-advanced/src/hud.h#L1415-L1417)、[hud.h:909-913](file:///home/ywj/git/carplay/nbtevo-carplay-advanced/src/hud.h#L909-L913)）。PR #13 的手写画框是旧版做法，新版会自动 askMirrorSize 适配。
>
> ⚠️ **`hud_layout=6wb` 不替换句柄**：若之前存有 kept map（日志出现 "the set-up's handles"），需删 kept map 再试（[hud.h:1418-1427](file:///home/ywj/git/carplay/nbtevo-carplay-advanced/src/hud.h#L1418-L1427)）。

重启使设置生效（注意：`restart` 是**整机车机重启**，不是只重启 HMI，重启后临时 SSH 需重新 Enable）：

```bash
sh carplay-advanced.sh restart --host root@169.254.199.99
```

### 4.3 6WB 技术参数

| 项 | 值 |
|---|---|
| 区域句柄 | `0x17` |
| 路名/距离/单位 | `0x1A / 0x1B / 0x1C` |
| 双缓冲平面 | `0x1F / 0x20`，**221×158** |
| 文字编码 | 基础编码 ISO-8859-15（01，无汉字）；6wb fork / 1.5.x 有 `hud_text_enc auto`：**UTF-16BE → UTF-8 → Latin 逐级回退**，中文有机会显示（待实车确认） |
| 绘制风格 | 描边（type 2 闭合轮廓，线宽 6；副本按框缩放 ≈3） |
| 弯箭头字形 | 6WB 字体缺 U+21AA 等弯箭头，显示 '?'；需用平直箭头 U+2190-2197（6wb fork 实测结论） |
| 距离条 | 原厂条在 `0x15/0x16`（F30 6WB 实车验证），插件只隐藏、不绘制；`hud_hide "21 22"` |
| 已知实车案例 | F30/F31 6WB + NBT Evo ID5（PR #13）；F30 6WB + MOST HUD（issue #32）；本车 F35 |

### 4.4 开关文件一览

`/var/opt/hmi/data/rw/carplaymenu/`

| 开关 | 取值/含义 |
|---|---|
| `hud_guidance` | 总开关 |
| `hud_car` | `6wb_hud`（fork：6WB + HUD 一体）、`6wa`、`mini_hud` 等 |
| `hud_layout` | `6wa` / `6wb`（旧版手工） |
| `hud_inst` | `"0 2"`：0=82/00 绘制，2=82/02 副本 |
| `hud_box` / `hud_box_6wa` | 6WA 手绘画框（6WB 下无效） |
| `hud_hide` | 每次绘制时隐藏的句柄，如 `"21 22"` |
| `hud_text_handles` | 自定义 `<street> <distance> <unit>` 句柄 |
| `hud_text_enc` | `auto`（默认）/ `utf16` / `utf8` / `latin` |
| `hud_comma` / `hud_colour_day` / `hud_colour` / `hud_mono` / `hud_convex` | 显示细节 |
| `hud_fill` / `hud_blink` | 试验：箭头内部按距离填充 / 临近路口闪烁 |
| `hud_debug` | 插件级 HUD 调试日志（5 秒轮询生效） |
| `debug_log` | CarPlay 级（rghook）：记录 0x52xx 与控制消息 ID（**需重连 CarPlay**） |
| `cluster` | `most` / `kombi` / `both` |
| `alt_screen`（仅 2.0.0） | `"[宽] [高] [extendedFeatures 0/1] [main type 0/1]"`，CarPlay 第二屏探针 |
| `hud_tx` | `0` / `4`：固定 DSI 发送类型并禁用自动；**不写 = 自动**（本车必留空，见 4.12）（2.0.0 移植后） |
| `hud_tx_found` | tx 自动机制的持久化文件：证实 4 写 "4"、证实 0 删除；系统维护，勿手改（2.0.0 移植后） |

测试工具：

- `tools/hud_probe.sh`：句柄/尺寸/颜色/框测试；`TX=0|4 ksh hud_probe.sh sizes` 指定 DSI 发送类型（缺省用插件当前值：hud_tx / hud_tx_found / 0）
- `tools/hud_sim.sh`：写假路线到 `/var/iap/pps/routeguidance`，分离"显示问题"与"数据问题"
- `tools/hud_c05.py`（2.0.0）：把任意 PNG 以 `ImageAddBitmap (0xC05)` 推到 82/00 或 82/02 的句柄（可画进度条/封面）
- `tools/hu_discover.py`（2.0.0）：发现车机/网络
- 测试通道：`/dev/shmem/carplaymenu-hudcmd`

### 4.5 相关人物与项目（含网址）

6WB 直接相关：

| 人/项目 | 关系 | 网址 |
|---|---|---|
| FreZZZeR | PR #13：F30/F31 6WB 实车调通（`hud_box 35 15 85 65`、`hud_hide 21 22`）；后来 PR #39 抑制原厂距离条 | https://github.com/FreZZZeR |
| JayJay3071 | 老 NBT + 6WB 经 HUDTerminal 画图，6WB 句柄映射来源 | https://github.com/JayJay3071/nbt-android-auto |
| **tangshijiao** | 6WB 适配主力；**私有版本有柱状距离条 + 车道箭头**（未公开） | https://github.com/tangshijiao |
| **jskmsn-sketch** | issue #32 作者，F30 6WB + MOST HUD 整合包（中文/82-02 校准/200m 闪烁） | https://github.com/jskmsn-sketch |
| Sir-Gordon | 6WB 车主，提交日志/句柄表 | https://github.com/Sir-Gordon |
| ghackt | 1.2.x 多项修复（二次 `--hud` 安装、安装后重启等） | https://github.com/ghackt |
| niz93 | MINI F5x + 6WB 研究分支（MOST/DSI TXControl） | https://github.com/niz93/nbtevo-carplay-advanced-f5x-6wb-only |

其他 MOST 仪表（可对照调试思路）：

| 人/项目 | 车型 | 网址 |
|---|---|---|
| cfrogjump | F25 X3（文字句柄不同，催生 `hud_text_handles`） | https://github.com/cfrogjump |
| mrmilankd | F31 | https://github.com/mrmilankd |
| judirado-byte | F32 | https://github.com/judirado-byte |
| Barlows | F20 | https://github.com/Barlows |
| itstheodor | F36 | https://github.com/itstheodor |
| ONSS12 | 日志/句柄贡献 | https://github.com/ONSS12 |
| mrcodingvienna | F30 330e ID5 + 6WA | https://github.com/mrcodingvienna/NBT-Evo-HUD-CarPlay |

独立实现（不同协议/平台，技术参考）：

| 项目 | 平台 | 特点 |
|---|---|---|
| ftojke/BMW-iDrive6-CarPlay-HUD（61★） | G30 ID6，KOMBI SOME/IP | Apple/Google Maps，PolyForm 非商业许可 |
| cerary/entrynav2-carplay-hud（11★） | EntryNav2，MOST 82/00，纯 C；**已收进 `third_party/` 子模块** | iAP2 0x5201/2/4、UTF-16BE 中文、0x021D/0x021E 矢量渲染、车道（详见 4.11） |
| JustAnotherPU/waze-hud（28★） | iDrive 7 | Waze |
| huddiedev/bmw-carplay-hud（13★） | NBT Evo | Windows 向导，Google Maps |
| bigfu-99/bmw-hud-nav | iDrive 7 (MGU) | **高德**，自绘矢量路网，mgu-store 安装 |
| lyle0999/OP-CarPlay、fw867/hypercar、DiPlay | 安卓车机 | 高德/百度仪表投屏（不同体系） |

上游/参考项目：

- NBT-AAD（6WA 句柄、MOST 客户端实现来源）：https://github.com/Sq00ky/Supra-iDrive6-Android-Auto
- luka-dev/mib2q-carplay-rgi：https://github.com/luka-dev/mib2q-carplay-rgi
- f-io/LIVI：https://github.com/f-io/LIVI
- Yalozo/nbt-aad-usb-tools（安装器预检查参考）：https://github.com/Yalozo/nbt-aad-usb-tools
- Wayglass（商业同类，支持 NBT Evo/G 系，有"300m 填充条"）：https://wayglass.info/

相关 Issue：

- F25 文字句柄问题 #9：https://github.com/st1ng/nbtevo-carplay-advanced/issues/9
- F31 小数点显示（`hud_comma`）#12：https://github.com/st1ng/nbtevo-carplay-advanced/issues/12
- **F30 6WB + MOST HUD 整合包 #32**：https://github.com/st1ng/nbtevo-carplay-advanced/issues/32

### 4.6 与 6wb fork 的对比及换装建议（代码级核对，已完成换装）

`bmw-evo-id6-carplay-advanced-6wb`（PirouetteFlip，基于 ghackt/st1ng 1.5.0，v1.5.6）针对"6WB + 风挡 HUD"的修复：

| 问题 | 原版（1.3.0 时代） | 6wb fork | 对本车影响 |
|---|---|---|---|
| 82/02 风挡副本切头 | 副本只换句柄、坐标原样发 → 箭头被裁 | 向 82/02 发 `ImageGetSize` 问尺寸，箭头点线性映射进副本框（默认 (35,4)-(85,67)） | **已修复**，本车风挡副本正常 |
| 副本线宽 | 两终端固定 6px | 线宽随框缩放 ≈3（F33/F32 实车） | 副本不再糊 |
| 车型开关 | 需拼 `hud_layout` + `hud_inst` | `hud_car 6wb_hud` 一个开关 | **已在用** |
| 中文路名 | ISO-8859-15 必不显示 | `hud_text_enc auto`：UTF-16 → UTF-8 回退 | 待实车确认 |
| 箭头绘制 | 依赖 CarPlay 平面 | 自绘 54 种箭头 + 8 车道，环岛从文字推断 | 锦上添花 |

注意事项：

- fork 作者只在 **F33 LCI + iDrive 6 + Naver 地图** 实测；本车（ID5_1803）属首批验证，苹果地图已跑通。
- 环岛文字关键词是韩语硬编码（회전교차로），中文描述不命中，仅退化为普通箭头，无害。
- 回退 = 回旧仓库 `install --hud`；先另存 `BACKUP/` 与车机 `/var/opt/carplay-advanced-backups/`。

### 4.7 upstream issue #32（F30 6WB + MOST HUD 整合包）要点

作者 **jskmsn-sketch**，2026-11-23，实车 F30 + 6WB + OEM MOST HUD，固件 `NBTevo_ID5_2003_Release ID5_2003-490-1936A Build 1`，基于 `v1.3.2-6wb`。

修复清单（原文摘要）：

1. 6WB + HUD 黑屏：安装时写 `hud_profile=6wb`、`hud_layout=6wb`、`hud_inst="0 2"`，同时驱动 82/00 与 82/02；
2. 中文路名 + 居中大箭头：解锁 221×158 画布、**强制 UTF-16BE（编码字节写 0）**、隐藏冗余原厂条；
3. 82/02 坐标校准：只对转发到 HUD 的 `0x21D` 多边形包做独立变换，不影响仪表；
4. 200m 临近闪烁（`hud_blink`）、`rghook.c` 槽位扩容防覆盖；
5. 简体中文菜单（编译进 .so，不在 `CarPlayMenu_ALL_Texts.zip` 里）。

**已测 App（作者自述）：Apple Maps、Google Maps、高德地图。**

**重要安装提示**：首次装完先**用原厂宝马导航发起一次引导再取消**，用于初始化/注册仪表与 HUD 的导航显示通道。

评论区的关键补充（**tangshijiao**）：

- 高德会上发转向/路名/距离，但**不下发车道数据**（0x5204），"只有大箭头" —— 是地图 App 侧问题，不是插件；
- **柱状距离条 + 车道箭头只存在于他的私有构建**，未公开，自评"都是残次品"（公交/可变车道画不全）；
- 公开 ZIP 里的距离条只是 `hud_hide 0x15/0x16`（隐藏原厂条），并没有画条。

公开 ZIP：`nbtevo-carplay-F30-6WB-HUD-Release.zip`（1.0MB，含完整源码 + 预编译 .so）
https://github.com/user-attachments/files/35262157/nbtevo-carplay-F30-6WB-HUD-Release.zip

> ⚠️ 该 ZIP 锁定 `ID5_2003` 构建哈希，**不要直接在本车跑 install.sh**（本车 ID5_1803）；要用就移植源码。本机曾下载到 `/tmp/f30pkg/`（重启后可能已清空，可重新下载）。

### 4.8 upstream `release-2.0.0` 分支（已 fetch，本地建了同名分支）

比 1.5.0 多 8 个提交（`git log HEAD..release-2.0.0`）：

| 提交 | 内容 | 价值 |
|---|---|---|
| `3821d14` | **CarPlay alternate-screen 探针**（`src/altscreen.h`，368 行，试验开关 `alt_screen`） | 向 iPhone 声明第二块屏（流类型 111，仪表盘地图），记录 iPhone 是否来要；**只探测、不接流**。这是"高德官方仪表投屏"那条路 |
| `a42e74b` | **HUD 测试通道 v2 + `ImageAddBitmap (0xC05)` 位图** | 任意 RGBA 位图、游程压缩、分段发送；配套 `tools/hud_c05.py`（编码/推送/循环） |
| `d413377` | `hud_tx` 开关（DSI 发送类型 0/4） | 调 6WB 显示兼容性 |
| `81f993d` / `924531d` | **PR #39（FreZZZeR）：抑制紧凑 HUD 速度区上的原厂距离条** | 距离条处理 |
| `1b7fc84` | `hud_reports` 增加 `ID5_2007-510-2013A Build 26` | 又一台实车验证 |
| `5f12202` | kombi：`spawn()` 继承结构体字对齐、拒绝超长回包 | 稳定性 |

`VERSION` 仍为 1.5.0，属开发中分支；差异：`src/hud.h` +210、`src/altscreen.h` 新增 368、`tools/hud_c05.py` 新增 513、`tools/hu_discover.py` 新增 88，另加 5 个 pytest。

**结论**：适合做实验基线，不适合日常装车。

### 4.9 百度 / 高德 结论（截至 2026-12-01 晚）

| App | 是否发引导数据 | HUD 能力 | 结论 |
|---|---|---|---|
| 苹果地图 | ✅ iAP2 0x5201/0x5202/0x5204 完整 | 箭头、距离、路名、车道、中文（UTF-16） | **日常方案**；大陆数据源即高德 |
| 高德 | ⚠️ 他车实测有转向/路名/距离；本车实测仅 App 名公告 | 有箭头；**无车道**（App 不下发 0x5204） | 需按 4.10 复测；即使成功也无车道 |
| 百度 | ❌ 仅系统 UI 流（中控底部 Next Maneuver 横幅） | 插件拿不到 | 无解（除非逆向 CarPlay 模板协议） |

本车 debug_log 实测（2 轮，含行驶）：

```
百度：RG 0x5201 19="百度地图" 20=00      ← 只有 App 名
高德：RG 0x5201 19="高德地图" 20=00      ← 只有 App 名
苹果：1=06 2=03 4="凤凰山庄56号" 10=... 11="25"→"50" + 0x5202 动作 + 0x5204 车道 6 组
```

同时中控出现系统渲染的 Next Maneuver 横幅（百度图标 + 右转箭头 + "1.2公里 进入 岱锦路"），证明百度把指引交给了 CarPlay 框架的 **UI 流**，而不是仪表协议。

### 4.10 高德复测步骤（零成本，下次上车先做）

1. 高德**设为静音**（与百度横幅同一触发条件）；
2. **从车机 CarPlay 界面**（iDrive 旋钮）启动高德导航，不要手机端点"开始"；
3. 首次安装后先**用原厂导航发起一次引导再取消**（issue #32 的初始化提示）；
4. 打开 `debug_log`、断开重连 CarPlay，跑 2 分钟（最好过 2–3 个真实转弯）；
5. 取日志：

```bash
# 车机
cat /var/iap/rghook.log | grep "RG "
```

症状基线（2026-12-02 确认）：原厂导航 ✓、苹果地图 ✓、高德 ✗、百度 ✗（均无任何显示），与 4.9 debug_log 一致——链路本身通（苹果能画即证 tx/几何/双终端正常），问题在 App 侧数据；百度按 4.9 结论走 UI 流、无解，复测不必再花时间。

判读（决策树）：

| 日志结果 | 结论 | 下一步 |
|---|---|---|
| 出现 `0x5202`（动作）与 `0x5201` 路名/距离 | **高德可用**（预计无 0x5204 车道） | 收工 |
| 仍只有 `19="高德地图" 20=00`，且 grep 到 `0x5200` | 声明/订阅已在位（6wb 版自带 `patch_ident`/`inject_start`），高德仍声明 `SupportsRGD=0` 不发 → App 侧 | 4.11 剩余实验①：收到 `SupportsRGD=0` 的 `0x5201` 时补发 `0x5200` |
| 仍只有 App 名，无 `0x5200` | `inject_start` 触发条件（0x1D02+0xAA05）未满足，或 `log_mid` 只记前 400 条错过窗口 | 查触发时机；兜底同样走 4.11 实验①（主动补发） |

### 4.11 entrynav2-carplay-hud（cerary）对比分析（2026-12-01，已收进 third_party/ 子模块）

EntryNav2（MINI F56 JCW 实车验证，TI Jacinto6 + eglibc 2.15）上的同类实现：CarPlay 进程 `LD_PRELOAD` shim 抓 iAP2 → 独立 `hud_bridge` 守护进程 → 原厂 `libvmostclient` 画 MOST `0x82/00` 光学 HUD。纯 C，PolyForm Noncommercial 1.0.0 许可（个人学习/自车可用，禁商用；搬运代码再分发需保留其版权声明）。

**不可移植**：二进制、hook 符号（`libNmeSDK`）、闭源 `libvmostclient.so.1.6.0`、systemd 部署均限 EntryNav2；本车 NBT Evo 走 mm-ipod + librghook。能复用的是协议知识与渲染思路。

**可借鉴（按价值排序）**：

1. **读数据机制：总仓库已全部实现且更完整——2026-12-02 核对，此前"订阅声明不到位"假设作废**。机制对照：entrynav2 shim 改写外发 `0x1D01` ↔ 本仓库 `patch_ident`（`src/rghook.c:281`，param 6 加 `0x5200/0x5203`、param 7 加 `0x5201/0x5202/0x5204`）；`0x001E` 组件声明 ↔ `rg_component`（`src/rghook.c:265`）；0x1D02 后延迟 500ms ×3 发 `0x5200` ↔ `inject_start`（`src/rghook.c:912`；车上 6wb 版在 `third_party/bmw-evo-id6-carplay-advanced-6wb/src/rghook.c:1138`，触发条件 0x1D02+0xAA05，见 6wb `AGENTS.md:431-434`）；hud_bridge 解析 ↔ `on_rg_locked`（`src/rghook.c:744`，128 maneuver 槽 + 48 车道组，已解析 0x5202 岔路角度 `jtype/nang/exit_angle`）。**高德真相**：4.9 抓包里 param 19 = `0x0013 SourceName`、param 20 = `0x0014 SourceSupportsRGD`——高德主动声明"不支持 RGD"，按 iAP2 语义此后不会发 0x5202/路名/距离；能收到 0x5201 即证明订阅链路是活的，责任在 App 侧（与 tangshijiao 结论一致）。**剩余 accessory 侧实验**：① 收到 `SupportsRGD=0` 的 `0x5201` 时**补发 `0x5200`**（entrynav2 为会话后延迟 500ms ×3 重试，entrynav2 `src/carplay_shim.c:167-177`；本仓库只在会话建立时发一次）；② 能力声明值对齐 entrynav2（字符串 64/64/64/128、maneuver 容量 10，本仓库为 0x100/6，`src/rghook.c:271-277`）。均半天级改动，一次上车可证真伪（2026-12-02 已实现为 `rg_exp` 1/2/4/64 与自动抓包，见 4.13，直接上车）。
2. **中文编码独立印证**：`0x00 + UTF-16BE + 0x0000` 结尾、纯 ASCII 才用 `0x01`（与 issue #32 的"编码字节写 0"一致）；另可抄 `sanitize_street_text()`：过滤非 BMP Emoji、截断 24 字、空路名增量不覆盖缓存。
3. **0x021E 硬件圆弧**：`ImageAddCircle (0x021E)`（1=full / 2=fill / 3=arc，0.1° 精度、3 点钟逆时针）用于箭头圆角、环岛、S 弯、终点圆标；0x021D 多边形本车已被 6wb fork 验证，**0x021E 在 NBT Evo 未验证**，值得用 hud-probe 试一次。柱状距离条也可用多边形矩形按距离缩放实现，不必走 0xC05 位图。
4. **原厂让权机制（对应 4.1 冲突层）**：监听 `0x0200/0x0204/0x0205 (IsVisible)` 主动检测原厂抢占并让权；HUD Error 后暂停 5 秒；静止画面 12 秒保活；重算路 2.5 秒防抖——比"原厂绘制压制、停 5 秒恢复"的被动体验更有章法。
5. **工程实践**：FNV-1a 分级差分渲染（倒计时只刷 Distance 文本、不重绘图形画布）、trylock 环形队列保证不阻塞 CarPlay 接收线程、主机端单元测试（与本仓库 pytest 习惯一致）。

源码位置：`third_party/entrynav2-carplay-hud/`（重点 `src/carplay_shim.c`、`src/hud_render.c`、`src/hud_bridge.c`、`include/iap2_rgd.h`、`include/vmost_api.h`）。

### 4.12 tx（DSI 传输类型）根因确诊与 2.0.0 移植（2026-12-02）

**症状**：主仓库 1.5.0 / 原 2.0.0 装车无箭头（hud-probe 也不画）；6wb fork 一切正常。

**根因（12-02 夜装车后修正）**：~~画图 HUDTerminal 调用（send 末参数）的 DSI 传输类型（tx），本车终端只认 4~~ **不成立**。2.0.0+tx 装车实测首图摘要 `transmission type 0, 40 calls sent, 40 answered, refused 0 (code 41: 0)`——本车 6WB 终端 tx 0 完全可用，与 12-02 上午 BACKUP-27235 日志分析一致。1.5.0/旧 2.0.0 无箭头的真实原因在别处（更可能是旧版 6WB layout/句柄处理），tx 自动机制装上无害且路径正确（首图即 tx 0，无需切换，`hud_tx_found` 按设计不写）。保留移植代码：issue #41/#45 的车确实需要它。

**fork 的自动机制**（移植来源 `third_party/bmw-evo-id6-carplay-advanced-6wb/src/hud.h`）：

- `txRule`：tx 0 被拒 code 41 ≥3 次且无 ResultAck → 切另一类型（每会话最多 2 次，0→4→0）；
- `txSilence`：首图 3 秒完全沉默且有 ≥4 个回环 echo → 从 0 试一次 4（issue #45）；
- `txKeep`：证实 4 → 写 `hud_tx_found` 持久化，下次启动直接用；证实 0 → 删除该文件；
- C04 尺寸检测两种 tx 各问一轮、不计数；AudioMaster 音量手势恒 tx 0；测试通道批次用另一类型时暂停计数 10 秒（`g_txAside`）；
- `hud_tx` 开关写 `0`/`4` 则固定并禁用自动；否则读 `hud_tx_found`（证实过的值）。

**移植范围（已完成，工作区未提交）**：

| 文件 | 改动 |
|---|---|
| `src/hud.h` | 状态变量与接收计数（code 41 / ResultAck / 回环 echo）、txRule/txSilence/txKeep/txSwitch、measureBox 被拒自动重问、readTx（hud_tx 语义合并 + hud_tx_found）、call/runCmds 接 g_tx、首图摘要加 transmission type |
| `src/probe.cpp` | `clearMost()` 加 `hud::readTx()`（清旧会话箭头时用对 tx） |
| `tools/hud_probe.sh` | `TX=0|4` 环境变量（向测试通道写 `tx` 行） |
| `carplay-advanced.sh` | `--hud-tx 0|4|auto`；probe 改 tx 0/4 双批次 + 分组统计（各类型应答/拒答/41 计数，检测到"0 全拒 41、4 正常"时提示 `--hud-tx 4`）；status 显示 hud_tx_found |

**验证状态**：安装器 `bash -n` ✓；cpm/probe/rghud `gcc -fsyntax-only` ✓。2026-12-02 晚本机已装 `clang 14.0.0 + lld 14.0.0 + zsh 5.8.1`，`zsh build.sh` **全量构建通过**，`plugin/` 产出完整套件（`libCarPlayMenu*.so`、`librghook{,,-most,-both,-kombi}.so`、`libcpprobe` 等），产物含 4.13 的抓包/实验代码；**2.0.0+tx 尚未装车验证**。另：本机 Trae 环境注入的 `LD_LIBRARY_PATH` 指向旧 libstdc++，会让系统 clang 报 GLIBCXX 缺失，构建时需 `env -u LD_LIBRARY_PATH`（用户自己的 shell 无此问题）。

### 4.13 高德 RGD 取证工具（2026-12-02，已完成，待上车）

目标只有一件事：**确认高德会不会下发 iAP2 引导数据**（0x5201 路名/机动、0x5202 动作、0x5204 车道），暂时不管渲染。取证通道不变：mm-ipod 内的 `librghook`（read/write hook）→ 解码 0x52xx；与 entrynav2 的 Cinemo 符号 hook + vMOST 方案无关。

**新增能力（`src/rghook.c`，6wb fork 同文件已同步但未提交——子模块指向上游，无法推送）**：

| 开关 | 作用 |
|---|---|
| `rg_capture`（文件开关） | 把 `0x1D01`（原始/补丁后）、`0x1D02/0x1D03/0xAA05/0xAA06`、`0x5200/0x5203`、全部 `0x5201/0x5202/0x5204` 以完整 hex + 毫秒时间戳写 `/dev/shmem/rgd-capture.log`（上限 4MB，仅 RAM） |
| `rg_exp`（数字开关，2 秒热读） | 1=收到 `SupportsRGD=0` 后补发 0x5200（2 秒一次，20 次）；2=声明对齐 entrynav2（64/64/64/128、机动 10、64/8）；4=声明不支持车道（lane storage 0）；8=不等 AA05，0x1D02 后即发 0x5200；16=supports=1 也补发（苹果对照组）；64=组件名改 "HUD" |
| `NOTE SRC` | 每条 0x5201 输出 `"App名" supports=N maneuvers=累计 lanes=累计 listed=参数13机动数 state=N`，脚本可直接判读 |
| PPS 新字段 | `source_supports_rgd`、`rgd_maneuver_packets`、`rgd_lane_packets`、`maneuver_list_length` |

**工具链（`tools/amap/`）**：

| 文件 | 用途 |
|---|---|
| `build.sh` | 交叉编译 ARMv7/QNX 的 `librghook{,-most,-both,-kombi}.so`；优先用系统 `clang + ld.lld`（与项目 build.sh 一致），`ZIG=/path/to/zig` 可强制用 zig。注意 zig 需 `-mfloat-abi=softfp`（`soft` 会触发后端崩溃），clang 用 `soft`；产物均为 `ELF32 ARM EABI5`、`NEEDED libc.so.3`，导入符号与旧版一致 |
| `deploy.sh HOST [plain|most|restore]` | 备份并替换 `/net/hu-omap/var/opt/hmi/data/rw/Plugins/CarPlayMenu/librghook.so`；默认 `plain`（不画 HUD，最小风险），`most` 保留现有渲染 |
| `probe.sh` | 车机端：`plan/on [exp]/off/exp N/mark/status/report/collect`，自动识别 jacinto→omap 路径与 `/var` 或 `/fs/sda1` 开关目录 |
| `decode.py` | 电脑端解析 capture：App 汇总、时间线、`IDPATCH` 组件值、`OUTRG` 请求、`--raw` 全 TLV（路名/距离/机动类型/角度/车道），并给结论 |
| `tests/test_rghook_amap.py` | 主机仿真验证抓包、补发、三种声明变体；与原有链路测试合计 9 个全过 |

**上车流程**（详见脚本 `plan`）：

```bash
tools/amap/build.sh                              # 已产出，可跳过
tools/amap/deploy.sh <车机IP> plain              # 备份原库；测试后 restore
tools/amap/deploy.sh <车机IP> probe              # 只更新 probe.sh（不动已装的好库，A/B 测试用这个）
# iDrive 断开/重连 CarPlay
ssh root@<IP> /var/amap/probe.sh on 0
ssh root@<IP> /var/amap/probe.sh mark "高德-导航开始"
# 按 exp 0→1→2→4→8→16→64 逐步测，每步 mark；2/4/64 需重连
ssh root@<IP> /var/amap/probe.sh report
ssh root@<IP> /var/amap/probe.sh collect
scp -r root@<IP>:/var/amap/collect-1 . && python3 tools/amap/decode.py collect-1/rgd-capture.log --raw
```

**判读**：任一步 `maneuvers>0` / `lanes>0` / `listed>0` → 数据通道成立，可直接接渲染；全部步骤都是 `supports=0` 且三者恒 0 → 高德 App 侧明确不发 RGD，与 entrynav2 README 结论一致，车机侧不再投入。`listed` 是新验证点：若高德口头声明 0 但 0x5201 参数 13 仍带机动列表，数据其实在链路里。

**已知限制**：`plain` 变体测试期间风挡不画箭头（不影响 CarPlay 与数据）；`rg_exp` 声明类实验只在新建连接时写入 0x1D01，必须重连；脚本不自动重启 CarPlay（走 iDrive）。

### 4.14 双手机 A/B：iOS 版本假设（2026-12-02，环境已就绪，待执行）

**背景**：issue #32 作者（F30 6WB，固件 ID5_2003）称高德会上发转向/路名/距离（仅缺车道），而我们 12-02 实测高德 `supports=0` 恒零。变量候选：iOS 版本、高德版本、固件、其 v1.3.2-6wb 分支。已排除“初始化步骤”（用户装完已用原厂导航发起过一次）。当前测试机：iPhone 13 mini / iOS 15.4.1 / 高德 17.3.1。

**关键事实（已核实）**：Apple 把两种能力分开：

| 能力 | 形态 | 最低 iOS |
|---|---|---|
| Instrument Cluster Display（`CPTemplateApplicationInstrumentClusterScene`） | App 自己往仪表画地图 | 15.4 |
| Share Upcoming Maneuvers with Vehicle（`CPNavigationSession` 的 maneuver / `currentLaneGuidance` 等元数据） | 把转向/车道元数据交给车辆，由车辆自己的仪表/HUD 显示 | **17.4** |

来源：Apple CarPlay 文档（`currentLaneGuidance` 标注 iOS 17.4+）、MacRumors 2024-02-20（iOS 17.4 Beta Adds CarPlay Option to Show Upcoming Maneuvers in Instrument Cluster）。**结论**：iOS 15.4.1 上高德 `supports=0` 不能证明高德没实现，可能只是系统 API 不到 17.4 而不执行；苹果地图能发是因为它是系统应用、不受第三方 API 门槛限制。

**判断**：iOS 15.4.1 是 CarPlay 备用屏（type 111，`CPSupportsInstrumentClusterNavigationScene`）功能的起始版本，且 15.4.1 已是四年前系统，新 App 在旧系统降级兼容是常见做法——iOS 版本是当前最值得验证的变量。

**已准备的运行环境**：

| 项 | 状态 |
|---|---|
| 车机 | 已装 2.0.0（HUD 模式，含 `rg_capture`/`rg_exp`），SSH 自启（`SYS_DEBUG=true`） |
| `tools/amap/probe.sh` | 已修：`mark` 不再依赖 QNX `date +%s`（改用计数器 `M<n> MARK`）；`collect` 默认 `/var/amap/collect-<n>`（车机无 `/tmp`）；`plan` 增加双手机 A/B 流程 |
| `tools/amap/deploy.sh` | 新增 `probe` 模式：只上传 `probe.sh`，**不覆盖**车上已装的好库 |
| `tools/amap/decode.py` | 已验证：对 run1 抓包判读正确（苹果 SUCCESS / 高德 APP-SIDE），并打印 `MARK` 行 |
| `alt_screen` 探针 | **HUD 模式不可用**：`libcppinch.so` 只在 `--full` 安装集里（`FILES_FULL`），HUD-only 未装；要用需手工部署库 + Connectivity wrapper（见 `src/cpm.cpp` 的 `kConnectivityShadow`），风险与收益不成正比，暂不做 |

**执行流程**（约 5 分钟/台）：

```bash
# 0. 电脑接 ENET：出现新网卡后配地址（示例）
ip -4 addr; sudo ip addr add 169.254.105.186/16 dev <新网卡>; sudo ip link set <新网卡> up
ping -c 1 169.254.199.99
# 1. 只更新脚本，不动已装插件
tools/amap/deploy.sh 169.254.199.99 probe
# 2. 车机端开抓包（exp 0 基线）
ssh root@169.254.199.99 /var/amap/probe.sh on 0
ssh root@169.254.199.99 /var/amap/probe.sh mark "phoneA iPhone13mini iOS15.4.1 高德17.3.1"
# 3. 车机屏上启动高德导航，保持 60 s；再跑一次苹果地图作对照
ssh root@169.254.199.99 /var/amap/probe.sh mark "A amap done"
ssh root@169.254.199.99 /var/amap/probe.sh report
# 4. 断开 CarPlay，换借来的手机（先在 iDrive「移动设备」里完成蓝牙/Wi-Fi 配对并打开 CarPlay；手机上装好高德、登录、允许定位），重复 2-3，mark 用 phoneB
# 5. 收包回电脑判读，最后关开关
ssh root@169.254.199.99 /var/amap/probe.sh collect
scp -r root@169.254.199.99:/var/amap/collect-1 .
python3 tools/amap/decode.py collect-1/rgd-capture.log
ssh root@169.254.199.99 /var/amap/probe.sh off
```

**判读标准**：

- 新手机（≥ iOS 17.4）的高德 `supports=1` 且 `maneuvers>0` → **iOS 版本假设成立**，问题闭环在系统侧；
- 新手机仍是 `supports=0` → 排除 iOS；此时看 `collect` 回来的 `rghook.log`（`probe.sh on` 已开 `debug_log`，会记录两个方向前 400 个消息 ID）里是否出现新的消息类型——若转弯期间只有 0x52xx 且都为空，说明高德确实没发；若出现未知 ID，再考虑“不是 0x5201 通道”的假设；
- 两台手机的苹果地图都应是 `supports=1 maneuvers>0`（链路对照，必须成立）。

**2026-12-02 上车实测结果（exp 0/1/2/4/64 + 苹果对照，run1）**：

| exp | 改动 | 高德反应 |
|---|---|---|
| 0 | 基线 | `supports=0`，maneuvers/lanes/listed 恒 0 |
| 1 | 补发 0x5200（`NOTE RESEND` 确认发出） | 仍 `supports=0`，无数据 |
| 2 | 声明对齐 entrynav2（64/64/64/64、机动 10、64/8） | `supports=0` |
| 4 | 声明 `max_lanes=0` | `supports=0` |
| 64 | 组件名 "HUD" | `supports=0` |
| 苹果对照（exp 0） | 同一连接、同一抓包链 | **`supports=1 maneuvers=6 lanes=6 listed=2`**，`decode.py` 判 SUCCESS |

结论钉死：订阅在发、0x5200 重复注入无效、声明容量/车道/组件名怎么改高德都不理会，而同一链路苹果数据全通——**高德 App 侧不通过 iAP2 下发 Route Guidance，车机侧无解**（百度同理，抓包中同样 `supports=0`）。车机侧此线关闭；想要高德/百度引导只能走它们的手机端 HUD，或等 App 支持声明 `SupportsRGD=1` 的 CarPlay 导航 API。

车机已恢复：原 `librghook.so`（278780 B）从 `.amap-bak` 还原，`debug_log`/`rg_capture`/`rg_exp` 开关已删除。抓包留档 `tools/amap/run1/rgd-capture{,2..6}.log`（已 gitignore）。另外两个现场坑已修进脚本：`deploy.sh` 路径应为 `/var/opt/hmi/data/rw/...`（经 `rw → ID5` 符号链接，非文档旧写的 `/fs/sda1` 路径作为首选）；`/tmp` 在车机上不可用（`Function not implemented`），探针工作目录改 `/var/amap`。

---

**装车验证步骤**（换装前先 uninstall 6wb fork——同一安装路径不能混装，见 10.3）：

1. `sh build.sh`（需 clang 环境）→ `install --hud`；
2. 连 iPhone 发起导航，预期日志：tx 0 被拒 41 ×3 → 自动切 4 → 画图 → `hud_tx_found` 落盘为 4，之后启动直接用 4；
3. 或安装时 `--hud-tx 4` 直接强制；`status` 看 `hud_tx_found`，`hud-probe` 看 tx 0/4 分组统计。

---

## 5. SSH / 网络调试记录

| 现象 | 结论/处理 |
|---|---|
| 重启后 SSH 关闭 | 正常：Bavarian SSH 为临时 SSH，重启失效 |
| `Test-NetConnection 169.254.56.118 -Port 6801` 成功、22 失败 | 车机在线，SSH 未开启 |
| Bavarian 报 `10054 远程主机强迫关闭连接` | 该工具**需要外网**；离线机需同时连手机热点 |
| 169.254 路由不走 ENET | `New-NetRoute -DestinationPrefix 169.254.0.0/16 -InterfaceAlias "以太网"`（管理员） |
| WSL 无法访问车机 | WSL2 用镜像网络（`networkingMode=mirrored`）或 usbipd；WSL1 也可 |
| WSL 内 `ping` 通、ssh 通 | 检测以 ssh 为准，部分车机禁 ICMP |
| `169.254.199.99` 与 `169.254.56.118` 均可 ping | 脚本默认用 199.99；Bavarian 发现 56.118，两者均可用 |

WSL 运行环境：Ubuntu（`ywj@DESKTOP-4LS1SSN`），eth0 `169.254.105.186/16`，eth2 为热点。

### 5.1 SSH 登录与开机自启（2026-12-02，已配置，待重启验证）

登录信息（用户确认写入）：

| 项 | 值 |
|---|---|
| 地址 | `169.254.199.99`（备选 `169.254.56.118`） |
| 用户 | `root` |
| 密码 | `ts&SK412` |

老客户端连不上时加参数（车机是 OpenSSH 5.2，只提供 ssh-rsa 主机密钥）：

```bash
ssh -o HostKeyAlgorithms=+ssh-rsa root@169.254.199.99
```

**车上实际情况（只读诊断所得）**：

- SSH 由 jacinto 与 omap 两个节点各自的 inetd 提供：`/bin/inetd /etc/inetd.conf`，其中 `ssh stream tcp nowait root /bin/sshd sshd -i`；`/bin/sshd` 为 OpenSSH 5.2。
- `/etc` 只读（`dr-xr-xr-x`），`/bin/sshd`、`/etc/ssh/ssh_host_rsa_key`、`/etc/inetd.conf`、`/etc/shadow` 均为出厂文件，改不了也不该改。
- jacinto 的 `/etc/starter.cfg` 里 inetd 是无条件进程（`<VariantCode>-1`），但实际重启后是否可达仍取决于调试状态（网络/调试开关），所以不能只依赖它。
- 插件启动脚本在 omap：`/fs/sda1/opt/hmi/data/ID5/carplaymenu/mm-ipod`（`/opt/hmi/ID5/data` 即指向它的符号链接）；mm-ipod 进程本身运行在 **omap**，SSH 目标 `169.254.199.99` 落在 **jacinto**。
- `/opt/sys/bin/sysetshellevo` 在 omap 上存在，可作为方案 A 的后备（`setk SYS_DEBUG=true; store`），但会永久打开调试标志，暂未使用。

**方案 B（已写入车上，但不作为主方案）**：在 `mm-ipod` 启动脚本的 `exec` 之前加了一行幂等钩子：

```sh
on -f hu-jacinto /bin/sh -c 'pidin ar | grep -q /bin/inetd || exec /bin/inetd /etc/inetd.conf' >/dev/null 2>&1 &
```

实测重启后不生效：CarPlay 插件只在**手机连接/进入 CarPlay 后**才拉起 `mm-ipod`，不连手机时钩子没有机会执行（重启后 `pidin ar` 里没有 mm-ipod，inetd 也未起）。留着无害，但不足以解决问题。

**采用的方案 A（主方案，已写入）**：用 syset 把 `SYS_DEBUG` 持久化为 true。jacinto 上的 `sysetshellevo` 缺 `libsys_colibry.cpp-ne.so.7`，要用 omap 的库：

```sh
ssh ... 'cat > /tmp/sy.cmds && LD_LIBRARY_PATH=/net/hu-omap/opt/sys/lib /opt/sys/bin/sysetshellevo < /tmp/sy.cmds'
# /tmp/sy.cmds:
#   setk SYS_DEBUG=true
#   store
#   getk SYS_DEBUG
#   exit
```

结果：`#SET RESULT: OK`，`PENDING CHANGE_ID=0x05`，`LAST STORED CHANGE_ID=0x05`，`SYS_DEBUG=true`。回滚命令同法：`setk SYS_DEBUG=false` + `store`。

已做的操作与回滚：

1. 原脚本备份为同目录 `mm-ipod.amap-bak`（`/fs/sda1` 与 `/var/opt/hmi/data/rw/carplaymenu/` 各一份，HMI 会同步）；
2. 新脚本通过 `ssh 'cat > /net/hu-omap/fs/sda1/.../mm-ipod'` 写入（qnet 跨节点写），`chmod 755`，已回读核对；
3. 回滚：`on -f hu-omap /bin/cp /fs/sda1/opt/hmi/data/ID5/carplaymenu/mm-ipod.amap-bak /fs/sda1/opt/hmi/data/ID5/carplaymenu/mm-ipod`；
4. 插件重装会覆盖 `mm-ipod`，需重新加这一行（脚本不在仓库里，属车机侧改动）。

**待验证**：再次重启车机后，不运行 Bavarian，直接 `ssh -o HostKeyAlgorithms=+ssh-rsa root@169.254.199.99`。若仍不通，检查 jacinto `starter` 是否在启动时读取了持久化标志（`pidin ar | grep /bin/inetd`），再考虑在 starter 之前更早的启动点拉起 inetd。

---

## 6. 回退方法

```bash
sh carplay-advanced.sh uninstall --host root@169.254.199.99
```

- 回退前需重新 Enable SSH（重启后临时 SSH 已关闭）。
- 恢复内容：`/bin/start_screen.sh`、`/opt/conn/bin/carplay/mm-ipod`、CarPlayMenu 插件目录。
- 备份位置见 3.1；**电脑侧备份务必另存**，车机 `/var` 可能被刷机/恢复出厂清空。
- 安全模式：连续 3 次启动失败不应用补丁。

iDriveDeck 卸载：安装器 Operation 选 `Uninstall`；ECU 相关设置不会自动还原（本车未刷 tune，无此风险）。

---

## 7. iDriveDeck 结论与注意事项

| 项 | 结论 |
|---|---|
| 可装 | BoostDeck、ShiftDeck、WarmDeck、LaunchDeck、Engine Fault Codes、BEAMer、Road Jet |
| 不装 | HybridDeck（PHEV 专用，本车无高压电池）、HUD Gauges（已退役，与 CarPlay HUD 抢通道）、所有 tuning suite（未刷 tune） |
| 离线 | 安装器载荷内嵌，本地网页走 127.0.0.1；**只有 CarPlay HUD 选项需要外网** |
| 与 CarPlay 共存 | HUD 走 CarPlay 的 HUD-only 即可；不要装 carplay 完整版（会打 HMI 补丁） |
| v0.7.19 改进 | 可恢复被 iDrive 重置清空的管理目录；BoostDeck/WarmDeck 支持 DCT 油温；LaunchDeck 记录读取修复 |

---

## 8. 相关背景（不影响插件）

- **Tune**：B48 无开源方案；可选 BM3（约 $595）、MG Flasher（促销 $239.20），本车无锁可省台架解锁费。未刷 tune 时所有调校功能不可用。
- **排气**：无 tune 时无法用插件控制阀门；便宜方案为外挂阀门控制器（¥300–1000）或 coding；回火必须刷 tune。
- **地图更新**：CN.rar 解压后 `CN` 目录放 U 盘根目录，FAT32 + MBR；此前更新未要 FSC，判断已刷终身 FSC；先记录当前导航版本再更新。

---

## 9. 待办

已完成：

- [x] 换装 6wb fork（v1.5.6，`install --hud` + `hud_car=6wb_hud`；苹果地图箭头实车显示）
- [x] `hud-probe`：82/00、82/02 均在（device 0101）；旧版自动检测判 6WA（双句柄应答）→ 见 4.2
- [x] 关闭 debug_log（`rm .../carplaymenu/debug_log`）
- [x] 本地仓库换成 fork，切到 `release-2.0.0`，6wb 收进 `third_party/` 子模块
- [x] 文档整理并推送到 fork（本文）
- [x] tx 根因确诊（本车只认 tx 4）+ fork 自动机制移植进 release-2.0.0（12-02，见 4.12；未构建未装车）
- [x] 高德 RGD 取证工具与上车包（12-02，见 4.13）：`rg_capture`/`rg_exp` 抓包与实验开关、zig 交叉编译产物、`probe.sh`/`decode.py`/`deploy.sh`，主机仿真 9 项测试全过
- [x] 打通 ARMv7 交叉编译：本机已装 clang 14 + ld.lld 14 + zsh，`zsh build.sh` 全量构建通过（`plugin/` 完整套件，含探针代码）；zig 作为备用工具链（`tools/amap/build.sh`）
- [x] **上车完成 4.13 实验（12-02，见 4.13 实测表）**：exp 0/1/2/4/64 全部 `supports=0`，苹果对照组 SUCCESS——高德 App 侧不发 RGD，此线关闭；车机已 restore，抓包留档 `tools/amap/run1/`
- [x] SSH 开机自启（12-02，见 5.1）：`SYS_DEBUG=true` 已 store（`CHANGE_ID=0x05`），重启实测免 Bavarian 直连成功；`mm-ipod` 钩子（方案 B）保留兜底

未完成 / 下一步：

- [x] **2.0.0+tx 装车验证（12-02 夜，成功）**：uninstall --keep-config → `install --hud --restart-hmi`，开关保留，苹果导航 HUD/风挡副本/仪表/中文路名全部正常；首图摘要 `transmission type 0, 40/40 answered, refused 0`——tx 0 本车可用，4.12“只认 4”诊断修正
- [x] 风挡 HUD 副本箭头切头（装 2.0.0 后确认正常）
- [x] HUD 中文路名（装 2.0.0 后确认显示）
- [ ] 用 hud-probe 验证 NBT Evo 是否支持 `0x021E` 硬件圆弧（见 4.11）
- [ ] `alt_screen` 探针实验：checkout `release-2.0.0` → 编译安装 → `echo "640 480 1 1" > alt_screen` → 高德导航 → 看 `/dev/shmem/cppinch.log` 里 iPhone 是否来要流 111
- [ ] C05 位图试画进度条：`python3 tools/hud_c05.py pattern bands 221x20 -o /tmp/batch && python3 tools/hud_c05.py push /tmp/batch --host root@169.254.199.99 --inst 2`
- [ ] 想拿柱状距离条 + 车道：去 issue #32 里 @tangshijiao 索取私有构建
- [ ] 如仍不显示：取 `rghook.log` 与 `hud-probe` 输出，提交 fork 项目 Issue（注明 ID5_1803 build）
- [ ] 需要再装 iDriveDeck 菜单时，先重新 Enable SSH，一次装完再重启
- [ ] 备份目录（`BACKUP/`、车机 `/var/opt/carplay-advanced-backups/`）另存到移动硬盘

---

## 10. 换机交接（新电脑恢复清单）

### 10.1 代码

```bash
# 1) 克隆（必须带子模块）
git clone --recurse-submodules https://github.com/ypat999/nbtevo-carplay-advanced
cd nbtevo-carplay-advanced

# 2) 确认分支与子模块
git branch -vv                 # 期望：* release-2.0.0 3d92b85
git submodule status           # 期望：a595e17... third_party/bmw-evo-id6-carplay-advanced-6wb
                               #       c021a94... third_party/entrynav2-carplay-hud

# 3) 加 upstream（可选）
git remote add upstream https://github.com/st1ng/nbtevo-carplay-advanced
git fetch upstream
```

### 10.2 环境

| 项 | 要求 |
|---|---|
| 系统 | Windows 11 + WSL2 Ubuntu（或原生 Linux） |
| 网络 | ENET 网线；WSL 用镜像网络；Bavarian 需外网（可连手机热点） |
| 常用命令 | `git`、`python3`、`ssh`、`sshpass`（脚本非免密时）、`curl` |
| 编译 | `zsh build.sh`（已装 clang 14 + ld.lld 14 + zsh 5.8，本机 WSL 构建通过；Trae 环境需 `env -u LD_LIBRARY_PATH` 绕开其注入的旧 libstdc++）；备用 zig 0.13：`tools/amap/build.sh`。产物在 `plugin/` 与 `out/` |
| 车机 | `169.254.199.99`；重启后需 Bavarian 重新 Enable SSH |

### 10.3 车机侧现状（不要重复装）

- 车上已装**主仓库 2.0.0+tx**（HUD 模式，2026-12-02 夜装），开关 `hud_car=6wb_hud`、`cluster=most`、`menu_v2`、`remap_touchpad`；
- 6wb fork 已卸载（备份 `BACKUP/20261202-084848` 与车机 `/var/opt/carplay-advanced-backups/`）；如要换回 fork：`third_party/...-6wb` 的 install --hud（同一安装路径，勿与主仓库混装）；
- 卸载命令见第 6 节。

### 10.4 未随仓库推送的内容

| 内容 | 位置 | 说明 |
|---|---|---|
| 装机备份 `BACKUP-27235/` | 本仓库根（换机后由 BACKUP/ 改名；子模块内另有 `BACKUP/`） | **未跟踪**，不在 git 里；重要，建议拷移动硬盘 |
| PR #13 + issue #32 离线快照 | `third_party/reference/`（mhtml + html，约 4.3M） | 未跟踪；原文见上游 PR #13 / issue #32 |
| tx 移植改动 | 工作区 4 个文件（src/hud.h、src/probe.cpp、tools/hud_probe.sh、carplay-advanced.sh） | **未提交**；推送前先 commit（见 4.12） |
| issue #32 整合包 | 曾下载到 `/tmp/f30pkg/` | 重启即失；可重新下载（见 4.7） |
| iDriveDeck 与离线清单 | 旧 Windows 机 `\\192.168.1.50\misc\software\BMWCoding\` | 换机后仍可从旧机/共享访问 |

---

## 11. 时间线（2026-12-01 – 12-02）

| 时间 | 事件 |
|---|---|
| 上午 | 安装 HUD-only（1.3.0），发现无箭头；`hud-probe` 判 6WA（双句柄应答），82/00+82/02 均在线 |
| 午后 | 换装 6wb fork v1.5.6，写 `hud_car=6wb_hud`，苹果地图箭头出现 |
| 17:00 前后 | 百度横幅照片；debug_log 实测三种 App 的 0x52xx 差异 |
| 19:00 前后 | 夜间行驶复测：苹果完整、百度/高德仅 App 名；确认数据走 UI 流 |
| 20:30 | GitHub 深度调研：找到 issue #32、release-2.0.0、7 个独立实现 |
| 21:00 | 下载并解包 issue #32 的 ZIP，核对源码（强制 UTF-16BE、82/02 校准、hud_blink） |
| 21:30 | 本地仓库换成 fork，切 `release-2.0.0`，6wb 移入 `third_party/` 子模块 |
| 22:00 | 本文档完善并推送，准备换机 |
| 22:00 后 | 添加 cerary/entrynav2-carplay-hud 为子模块（`c021a94`），完成对比分析（见 4.11）；`core.filemode=false` 修复 Windows 侧假 mode diff |
| 12-02 | 换机后继续：确诊 1.5.0 无箭头根因 = tx 0 被 code 41 拒（本车只认 tx 4，issue #41 同类）；完成 fork tx 自动机制 → release-2.0.0 移植（见 4.12，语法验证通过、未构建装车）；reference/ 补 issue #32 存档；高德/百度症状确认（原厂✓ 苹果✓ 高德✗ 百度✗），复测判读补进 4.10 |
| 12-02 下午 | 分析 12-02 09:02–09:30 车机日志（BACKUP-27235）：6wb 1.5.6 用 tx 0 画图全答、无 code 41，与 4.12“只认 4”结论不吻合，需上车复核；日志噪音 86% 来自 `hud_log_other=1` |
| 12-02 傍晚 | 完成 4.13 高德 RGD 取证套件：rghook 抓包/实验开关、zig ARMv7 构建、probe/decode/deploy 脚本、9 项主机测试；产物待上车 |
| 12-02 晚 | 本机装 clang 14 + ld.lld 14 + zsh，`zsh build.sh` 全量构建通过（plugin/ 完整套件，含 4.13 探针）；默认改用正规工具链，zig 仅备用 |
| 12-02 夜 | SSH 自启搞定：先试方案 B（mm-ipod 钩子，重启后插件未拉起不生效），改方案 A `SYS_DEBUG=true` store 成功，重启免 Bavarian 直连验证通过（见 5.1）；部署探针库（plain），上车跑完 exp 0/1/2/4/64：高德全部 `supports=0`；苹果对照组 SUCCESS（maneuvers=6 lanes=6）——高德 App 侧不发 RGD 定案，车机已 restore，抓包留档 run1（见 4.13 实测表） |
| 12-02 深夜 | 装 2.0.0+tx：uninstall 6wb fork（保留开关）→ `install --hud --restart-hmi` → 苹果导航 HUD/风挡副本/仪表/中文路名全正常；首图 `tx 0, 40/40 answered, refused 0`，4.12“本车只认 tx 4”诊断修正（tx 0 可用，auto 未切换） |
