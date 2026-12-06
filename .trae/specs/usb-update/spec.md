# 主仓库 USB 升级与日志 - 需求规格

## Overview
- **Summary**: 将 6WB fork 的 USB 升级、日志导出和车机重启能力移植到 `release-2.0.0` 主仓库，并提供可重复生成的 U 盘升级包。
- **Purpose**: HUD-only 用户后续频繁修改时，无需每次连接电脑；升级必须保留 6WB 车型、传输类型、箭头/副本线宽、MOST/KOMBI 输出和触控板配置。
- **Target Users**: 使用 HUD-only 安装、可物理接触车机 USB 口的开发者和车主。

## Goals
- 在完整菜单和 HUD-only 菜单中提供 Copy logs to USB、Install update from USB、Restart head unit。
- 无 CarPlay 会话时可由 HMI 尝试启动；有会话时优先由 mm-ipod 以其权限启动。
- U 盘包可从 Release/本地构建直接得到，目录结构能被车端更新器识别。
- 升级复用现有事务安装器，失败回滚，成功后保留用户配置。
- 能识别并清理旧 6WB fork 留下的菜单、脚本、请求状态和升级副本，避免按钮看似可用但动作未注册。

## Non-Goals
- 不让 USB 升级支持需要电脑校验 HMI 的 full 安装。
- 不移植 fork 的全部 1.7 绘图重写、距离条或所有者诊断菜单。
- 不改变现有 6WB 自动传输切换、MOST/KOMBI 协议和箭头绘制语义。
- 不在本次进行实车 USB 热插拔、FAT 写权限或真实重启验证；这些列为交付后的实车验收。

## Background & Context
- 主仓库当前 `src/cpm.cpp` 没有 USB namespace，`plugin/usb.sh` 不存在；`release-2.0.0` 的 XML 中 151/155/156 是箭头描边子页/单选项，不能照搬 fork 的动作 ID。
- fork 使用 151/152、155/156、196/197，与主仓库描边菜单冲突；主仓库需要选择未使用的动作/模型/文本 ID，并同步两份 XML 和菜单检查器。
- fork 的 `usb.sh update` 强制 `--kind id6 --mode hud`；主仓库需保留当前车端检测到的 kind，或使用已安装信息，不能把 iDrive 5 HUD-only 错按 id6 安装。
- 主仓库 HUD-only 重装只保留白名单中的设置；`hud_car`、`hud_tx`、`hud_tx_found`、`hud_linewidth`、`hud_linewidth_2`、`hud_box_2` 等需要在升级时保留。
- 旧菜单按钮是否残留需以车端实际文件/HMI 缓存为准；仓库只能确认旧 fork 不会通过 `/fs/sda1/opt/cpa-own` 生成菜单。安装器应清理旧请求和失效副本，并在文档说明 HMI 重启/缓存刷新。

## Functional Requirements
- **FR-1**: 两个菜单显示 USB 操作，动作 ID 与现有所有页面不冲突；操作期间提供忙碌状态，成功后显示约 5 秒勾选。
- **FR-2**: 菜单写带时间戳的 `USB1 ...` 请求；mm-ipod 仅接受 10 秒内的新请求并通过 unlink 抢占，启动 `usb.sh copy|update|reboot`。
- **FR-3**: `usb.sh` 使用 `/dev/shmem` 单实例锁、结果文件和日志；从自身副本运行，避免升级替换正在执行的脚本。
- **FR-4**: `copy` 将 rghook、menu、usb、update 日志复制到可写 U 盘顶层；`reboot` 在其他任务结束前不打断安装。
- **FR-5**: `update` 仅接受 HUD-only，查找最高版本的 `CPA_own_v*` 目录，校验 `VERSION.txt`、`carplay-advanced.sh` 和 `plugin/`，复制到持久暂存目录后调用主安装器。
- **FR-6**: 升级命令使用 `install --payload <包>/plugin --mode hud --yes`，不强制 id6；保留或自动探测当前车型/布局，并保留本规格列出的配置。
- **FR-7**: 提供 `./build.sh usb-package` 或等价脚本，生成版本化目录和 zip；包含 VERSION.txt、安装器、plugin 及必要的顶层文件。
- **FR-8**: 安装/卸载/status 能识别 usb.sh；从旧 fork 升级时清理过期请求/结果和已知旧脚本副本，不删除用户 U 盘包或备份。

## Non-Functional Requirements
- **NFR-1**: QNX ksh/sh 兼容，不使用 Bash 专属语法、数组或 GNU 工具扩展。
- **NFR-2**: 升级失败必须返回非零/失败结果并保留日志；不得在安装运行中重启车机。
- **NFR-3**: 不引入新的 ARM `__aeabi_*` 未定义符号；现有 freestanding 构建通过。
- **NFR-4**: 新增脚本和动作有主机回归测试，正常菜单/安装器测试不回归。
- **NFR-5**: 文档明确 U 盘目录、支持范围、配置保留、日志位置和“残留按钮”的区分方法。

## Constraints
- **Technical**: QNX `/dev/shmem` 不支持子目录；HMI 与 mm-ipod 权限不同；`LD_PRELOAD` 必须在执行安装器前清除；菜单动作 ID 不可复用。
- **Business**: 用户明确要求集成到主仓库并兼容 6WB 识别；不得强制切换到 fork 的功能线。
- **Dependencies**: 现有安装器事务/回滚、`libcpreboot.so`、`librghook` 的 restart watch、HMI 文本数据库。

## Assumptions
- 车端已安装本仓库 HUD-only，`$PLUGIN/hud_only` 存在；USB 存储挂载于 `/mnt/umass*`。
- U 盘为 FAT32/可写，包解压后为单层或嵌套一层的 `CPA_own_v...` 目录。
- 没有 CarPlay 会话时 HMI 可能无权执行安装；此时明确提示连接 CarPlay，而不是误报成功。

## Acceptance Criteria

### AC-1: 菜单与动作无冲突
- **Type**: `rule`
- **Given**: 当前完整 XML、由其生成的 HUD XML 和 cpm 动作表。
- **When**: 运行菜单一致性检查及新增 USB 动作测试。
- **Then**: 两个菜单均有 copy/update/reboot，所有 action/model/text ID 唯一且处理器均注册，旧描边 151/155/156 不变。
- **Pass Condition**: 检查器与相关 unittest 全部通过。
- **Evidence**: `check_menu.py`、`tests/test_menu_car_type.py`、新增 USB 菜单测试。

### AC-2: 请求通道与脚本状态机
- **Type**: `rule`
- **Given**: 带时间戳的 USB 请求和模拟 spawn/unlink/file I/O。
- **When**: 请求新鲜、过期、已被其他读者删除或动作未知。
- **Then**: 仅新鲜有效请求被抢占一次；脚本以正确动作和 `mm-ipod` 身份启动，结果/日志文件符合约定。
- **Pass Condition**: `rg_usb_due` 与脚本锁/结果测试通过。
- **Evidence**: 新增 rghook USB 单元测试和 `tests/test_usb_sh.py`。

### AC-3: HUD-only U 盘升级成功与失败
- **Type**: `rule`
- **Given**: 临时 QNX 根目录、多个版本包、模拟安装器及 USB 挂载点。
- **When**: 执行 update，分别模拟成功、安装失败、非 HUD-only、无包和活跃安装锁。
- **Then**: 选择最高有效包；命令不包含强制 `--kind id6`；成功要求退出码 0 且输出 SUCCESS；失败保留日志并返回 fail；不支持场景不调用安装器。
- **Pass Condition**: 所有场景断言通过。
- **Evidence**: `tests/test_usb_sh.py`。

### AC-4: 6WB 与用户配置跨升级保留
- **Type**: `rule`
- **Given**: HUD-only settings 中存在 `hud_car=6wb_hud`、`hud_tx=4`、`hud_tx_found=4`、`hud_linewidth=2`、`hud_linewidth_2=1`、`cluster=both`、触控板配置及 learned maps。
- **When**: 不使用显式车型/传输参数重装。
- **Then**: 这些值在新 settings 中保持不变，后续 HUD 初始化读取相同配置；首次安装无文件时仍走自动探测。
- **Pass Condition**: 安装器回归测试逐项验证，原有 cluster 覆盖优先级不变。
- **Evidence**: `tests/test_installer.py` 新增用例。

### AC-5: 可重复生成 U 盘包
- **Type**: `rule`
- **Given**: 已执行 ARM 构建的工作树和版本号。
- **When**: 执行打包命令。
- **Then**: 生成 `dist/CPA_own_v<version>/` 和同名 zip，包含 VERSION.txt、carplay-advanced.sh、plugin 必需文件；zip 根目录有唯一版本文件夹。
- **Pass Condition**: 包结构断言及 `unzip -t` 通过。
- **Evidence**: 打包脚本输出、新增打包测试。

### AC-6: 旧 fork 残留处理
- **Type**: `rubric`
- **Dimension**: 升级/卸载的可恢复性与提示清晰度
- **Scale**: 1-5
- **Anchors**: 1 = 误删用户文件或新旧入口继续冲突；3 = 能清理部分状态但缺少说明；5 = 安全清理已知运行时残留，不碰备份/U 盘，并明确 HMI 缓存与实车确认方法。
- **Pass Threshold**: >= 4
- **Evidence**: 安装器差异、status/文档和模拟旧目录测试。

### AC-7: 构建与全量回归
- **Type**: `rule`
- **Given**: 当前主仓库。
- **When**: 构建全部 ARM 库并运行完整 unittest。
- **Then**: 构建成功，无新增 aeabi 未定义符号，全部测试通过（允许既有跳过）。
- **Pass Condition**: 构建和测试退出码为 0。
- **Evidence**: 构建日志、完整测试汇总、符号检查。

## Open Questions
- [ ] 实车 HMI 是否会在替换 XML/.so 后立即显示新按钮，或仍需重启 HMI/车机；按既有安装流程要求重启车机验证。
- [ ] 车上残留按钮究竟来自旧文件还是 HMI 缓存；需要用户下一次升级后提供 `/var/opt/hmi/data/rw/Plugins/CarPlayMenu` 文件列表和 status 输出确认。
