# 主仓库 USB 升级与日志 - 实施计划

## Task 1: 菜单动作与文本
- **Status**: `completed`
- **Priority**: high
- **Depends On**: None
- **Description**:
  - 在 `src/cpm.cpp` 增加独立 USB namespace，复用 fork 的请求/结果协议；选择未占用的 action/model/text ID。
  - 在 `plugin/CarPlayMenu.xml` 主菜单加入 Copy logs、Install update、Restart head unit；`build.sh` 的 HUD 裁剪保留这些行。
  - `src/texts.py` 增加英文、简体和繁体文案；同步 XML 注释与菜单检查器的 ID 规则。
- **Acceptance Criteria Addressed**: AC-1, AC-2
- **Test Requirements**:
  - `rule` TR-1.1: 两份 XML 的所有 ID 唯一、引用完整，cpm 注册的 USB 动作均存在。
  - `rule` TR-1.2: 模拟 mm-ipod 未响应时 HMI 启动脚本；成功/失败结果更新对应 model，忙碌期间不重复启动。
- **Notes**: 不改动现有描边 151/152/154–163；建议 USB 使用 170–175、196/197 中未占用项，最终以全量 ID 扫描为准。
- **Completion Evidence**: 完整/HUD `check_menu.py` 均输出 `OK: XML, texts.py and cpm.cpp agree`；最终使用 copy 180/181/184/40、update 182/183/185/41、reboot 196/197/198/42，XML view 201–203。`tests.test_cpm_usb` 7 项通过，覆盖真实 `namespace usb` 的 run/ok/fail 解析、请求 ID、成功 model、忙碌、mm-ipod 接管与 HMI 回退；描边 ID 保持不变。

## Task 2: rghook 请求通道
- **Status**: `completed`
- **Priority**: high
- **Depends On**: None
- **Description**:
  - 移植 `rg_usb_due()` 和 `usb_watch_step()`，接入现有 restart watch 线程。
  - 保持 10 秒时效、unlink 抢占、支持 copy/update/reboot；确认所有 librghook 变体均包含该逻辑。
- **Acceptance Criteria Addressed**: AC-2
- **Test Requirements**:
  - `rule` TR-2.1: 新鲜/过期/格式错误请求的解析和动作缓冲长度通过主机测试。
  - `rule` TR-2.2: 请求只被 unlink 成功者取走一次，spawn 参数包含正确脚本路径、动作和 `mm-ipod`。
- **Completion Evidence**: `tests.test_rghook_usb` 5 项通过，覆盖新鲜/过期/畸形/未知动作、缓冲长度、可选 reqid、unlink 抢占和 spawn 参数；四个 librghook 变体均由同一 `rg_usb_due` 源码构建。

## Task 3: QNX usb.sh 与安装器适配
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 2
- **Description**:
  - 基于 fork v1.7 精简移植 `plugin/usb.sh`，保留锁、日志、U盘查找、版本比较、copy/update/reboot。
  - update 不强制 `--kind id6`，调用主安装器的 payload/hud/yes 参数；支持测试用环境覆盖。
  - 将 usb.sh 加入 FILES/FILES_HUD、校验、权限和 status；清理过期请求/结果和旧 fork 的运行时副本。
- **Acceptance Criteria Addressed**: AC-3, AC-6
- **Test Requirements**:
  - `rule` TR-3.1: 无包、非 HUD-only、活跃安装锁、成功和失败路径符合 spec，且日志复制到 U 盘。
  - `rule` TR-3.2: `sh -n`/`ksh -n` 通过；安装器测试确认 full 与 HUD 文件清单都包含 usb.sh。
- **Completion Evidence**: `tests.test_usb_sh` 10 项通过，覆盖无包/非 HUD-only/安装锁/成功/失败、日志复制、版本选择、原子结果、reqid、自复制与锁归属。`sh -n`、`ksh -n` 对安装器和 usb.sh 通过（ksh 仅有既有风格/算术警告）；`FILES_FULL`、`FILES_HUD` 均包含 usb.sh，发布包包含该文件。

## Task 4: 6WB 配置保留与旧版迁移
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 3
- **Description**:
  - 扩大 HUD-only 升级白名单，覆盖 `hud_*`、`hud_tx*`、`hud_linewidth*`、`hud_box*`、learned maps、`cluster`、触控板和菜单开关；避免恢复 debug/hudcmd 等临时请求。
  - 首次安装、显式 `--hud-tx`、`--cluster` 的既有优先级不变。
  - 从旧 fork 升级时不删除用户备份；仅清理已知 `/dev/shmem/carplaymenu-usb.*` 过期状态和不再使用的自复制脚本。
- **Acceptance Criteria Addressed**: AC-4, AC-6
- **Test Requirements**:
  - `rule` TR-4.1: 完整 6WB/线宽/地图配置在 HUD-only 重装后逐字节保留；临时命令文件不恢复。
  - `rubric` TR-4.2: 旧版迁移安全性与提示清晰度；scale 1-5；anchors 1=误删、3=部分清理、5=只清理安全状态且说明缓存；threshold >=4；证据为代码与测试。
- **Completion Evidence**: `test_hud_update_leaves_no_empty_file_and_keeps_the_hud_settings` 在 sh/ksh 下逐项验证 `hud_car=6wb_hud`、`hud_tx=4`、`hud_tx_found=4`、`hud_linewidth=2`、`hud_linewidth_2=1`、`hud_box_2`、learned handles、`kombi_*`、触控板 ini/ours 和 `cluster=both`；`hud_guidance`、`hudcmd`、fullscreen 不恢复且旧文件只留在备份。`test_usb_style_hud_update_keeps_idrive6_without_kind` 和 `test_manual_qnx_install_inherits_id6_before_default_mode` 通过；`test_explicit_status_mode_wins_over_hud_marker` 验证显式 `--mode/--full/--hud` 优先。TR-4.2 自评 5/5：只清理已知请求/结果/死亡锁和确认的旧副本，不碰备份、日志、U盘包；`test_usb_state_survives_installer_relink_but_not_boot` 证明安装 relink 不删除活动脚本，只有 `CPM_AT_BOOT=1` 才清理；README 说明缓存和实车确认方法。

## Task 5: U 盘发布包与文档
- **Status**: `completed`
- **Priority**: medium
- **Depends On**: Task 3, Task 4
- **Description**:
  - 增加可从 `VERSION.txt`/参数读取版本的打包入口，生成 `CPA_own_v<version>` 目录和 zip；包含安装器、VERSION.txt、plugin 必需文件。
  - README/AGENTS 写明 U 盘布局、USB 菜单、HUD-only 限制、配置保留、日志和残留按钮排查。
- **Acceptance Criteria Addressed**: AC-5, AC-6
- **Test Requirements**:
  - `rule` TR-5.1: 打包结果含更新器要求的文件，zip 只有一个顶层版本目录，解压后可被 usb.sh 发现。
  - `rule` TR-5.2: 文档命令与实际打包脚本一致。
- **Completion Evidence**: `tests.test_usb_package` 通过；`./build.sh usb-package` 实际完成构建并生成 `dist/CPA_own_v2.1.0/` 与 zip。包根只有一个版本目录，含 VERSION.txt、安装器和完整 plugin 文件，zip CRC 已检查；README/AGENTS 均使用实际的一条构建打包命令。

## Task 6: 构建、全量测试和独立审查
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 1–5
- **Description**:
  - 重新生成菜单文本、HUD XML 和全部 ARM .so；运行菜单检查、安装器、USB、rghook、HUD/KOMBI 与完整测试。
  - 审查并发锁、升级中替换库、QNX 兼容性和配置保留；修复发现的问题。
- **Acceptance Criteria Addressed**: AC-1–7
- **Test Requirements**:
  - `rule` TR-6.1: ARM 构建成功且无新增 aeabi UND；完整 unittest 退出码 0。
  - `rule` TR-6.2: 独立审查覆盖每个 AC，所有 actionable finding 关闭。
- **Completion Evidence**: 最终 `./build.sh usb-package` 成功；六个 ARM 库无未定义 `__aeabi_*`；完整 unittest 最终 **546 项通过、28 项跳过**，`git diff --check`、两份菜单检查、sh/ksh 语法通过；zip CRC 和 SHA-256 与当前工作树一致。Review R4 为 **pass**，AC-1..7 独立证据齐全，AC-6 5/5，actionable none，R1/R2/R3 所有问题 I-1..I-8 均关闭。实车 QNX/FAT32/HMI 验证按 spec 为交付后验收，未声称已完成。

## Issue I-1: 显式模式被 HUD marker 覆盖
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 3
- **Discovered By**: 实施收尾复核（Review Cycle 2 候选）
- **Description**: `--mode full|hud` 只设置 MODE，QNX status 随后可能因 hud_only 自动改为 hud；`--full/--hud` 也未同步本次 MODE。
- **Acceptance Criteria Addressed**: AC-3, AC-4
- **Test Requirements**:
  - `rule` TR-I-1.1: 显式 `--mode full`、`--full`、`--hud` 在 QNX status 中优先；sh/ksh 回归通过。
- **Completion Evidence**: 参数解析同步 MODE/MODE_REQ；`test_explicit_status_mode_wins_over_hud_marker` 两种 shell 通过。

## Issue I-2: 手动 QNX 安装在默认模式后才继承 idrive6
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 4
- **Discovered By**: 实施收尾复核
- **Description**: 旧 idrive6 标记继承发生在 `default_mode()` 之后，直接车端安装可能先按 id5/full 检查 HMI hash。
- **Acceptance Criteria Addressed**: AC-4
- **Test Requirements**:
  - `rule` TR-I-2.1: 从已有 id6 HUD 安装执行无 kind/mode/hmi 的直接 QNX 更新，成功且保留 marker/hud_only。
- **Completion Evidence**: 继承前移到默认模式计算之前；`test_manual_qnx_install_inherits_id6_before_default_mode` 两种 shell 通过。

## Issue I-3: HMI 结果解析与 mm-ipod 接管竞争
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 1, Task 2
- **Discovered By**: 实施收尾复核
- **Description**: `result()` 只跳过状态首字符，导致 `run/ok/fail` 后的 action 比较必然失败；HMI 无条件回退还可能在 mm-ipod 已取走请求但尚未写 run 时启动第二份脚本。
- **Acceptance Criteria Addressed**: AC-1, AC-2
- **Test Requirements**:
  - `rule` TR-I-3.1: 真实 namespace 解析 run/ok/fail、action、reqid；已接管但无结果时不 spawn，成功 unlink 时才 HMI 回退。
- **Completion Evidence**: 状态字段按空白完整跳过；仅 HMI unlink 成功才本地 spawn；`tests.test_cpm_usb` 7 项通过。

## Issue I-4: 安装 relink 删除活动 USB 自复制脚本
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 3
- **Discovered By**: 实施收尾复核
- **Description**: 安装器提交后运行新 boot.sh，原无条件清理 `/dev/shmem/carplaymenu-usb-*.sh` 可能删除正在执行 update 的脚本；未持锁退出 trap 也可能删除他人锁。
- **Acceptance Criteria Addressed**: AC-3, AC-6
- **Test Requirements**:
  - `rule` TR-I-4.1: 非开机 relink 保留活动 request/result/self-copy/lock；开机只清理死亡锁和过期状态；非持锁 trap 不删锁。
- **Completion Evidence**: start_screen 钩子传 `CPM_AT_BOOT=1`，只有该路径清理；锁 trap 要求 `locked=1` 且 PID 仍是自己；`test_usb_state_survives_installer_relink_but_not_boot` 通过，usb.sh 锁场景由 `test_usb_sh` 覆盖。

## Issue I-5: Review R2 发布物陈旧
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Issue I-3, Task 5
- **Discovered By**: Review R2 F1
- **Description**: 最后一次 cpm.cpp 修复后未重新链接两个菜单 .so，旧二进制仍有结果解析和重复回退问题，dist 也不是最新。
- **Acceptance Criteria Addressed**: AC-1, AC-5, AC-7
- **Test Requirements**:
  - `rule` TR-I-5.1: 最终 ARM 构建成功；dist zip 内安装器和全部 plugin 文件与当前工作树 SHA-256 一致。
- **Completion Evidence**: `./build.sh usb-package` 成功，两个菜单库和四个 rghook 库重新生成；`test_built_dist_zip_matches_current_installer_and_plugins` 通过；zip CRC 无错误，六个库均无未定义 `__aeabi_*`。

## Issue I-6: 卸载删除活动 USB 副本
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Issue I-4
- **Discovered By**: Review R2 F2
- **Description**: uninstall 的清理仍无条件删除所有 `carplaymenu-usb-*.sh`、request/result，可能中断正在运行的 copy/update；死亡 lock 也未清理。
- **Acceptance Criteria Addressed**: AC-3, AC-6
- **Test Requirements**:
  - `rule` TR-I-6.1: 活动 lock/PID 存在时保留整个 USB 状态集；无活动任务时清理 request/result/tmp/lock/self-copy；sh/ksh 通过。
- **Completion Evidence**: 卸载先用 `usb_pid_alive()` 检查锁和自复制 PID，空 PID 保守视为启动中；活动时跳过清理并提示，无活动时连死亡 lock 一起删除。`test_uninstall_preserves_live_usb_self_copy_and_result`、`test_uninstall_without_live_usb_task_clears_transients` 在 sh/ksh 下通过（测试用 `USB_PID_CHECK` 替身，不影响生产 `kill -0`）。

## Issue I-7: id6 full 的无参数 status 误判
- **Status**: `completed`
- **Priority**: medium
- **Depends On**: Issue I-1
- **Discovered By**: Review R2 F3
- **Description**: 直接在车端执行无 `--mode` 的 status 时，id6 默认 hud 会覆盖已安装 full；full 模式还无条件打印 hud_only marker 缺失提示。
- **Acceptance Criteria Addressed**: AC-6
- **Test Requirements**:
  - `rule` TR-I-7.1: id6 full 安装后无参数 status 检查 full 文件且无错误提示；显式 `--hud` 仍报告 marker 缺失。
- **Completion Evidence**: QNX status 在无 MODE_REQ 时按 hud_only/插件目录对称推断 hud/full；marker 提示仅 HUD 模式打印。`test_id6_full_status_without_args_inspects_installed_mode` 两种 shell 通过。

## Issue I-8: reboot 未等待外部安装锁
- **Status**: `completed`
- **Priority**: high
- **Depends On**: Task 3
- **Discovered By**: Review R3 F1
- **Description**: reboot 只受 USB 自身互斥锁保护，SSH/其他安装器持有 `$IL` 时仍可能 appreset，中断安装事务；空 PID 锁也可能被绕过。
- **Acceptance Criteria Addressed**: AC-3, NFR-2
- **Test Requirements**:
  - `rule` TR-I-8.1: 活跃安装锁在超时内阻止并最终拒绝 reboot，不调用 OnOff/appreset；空/非法 PID 直接拒绝；锁消失后等待路径可继续；sh/ksh 通过。
- **Completion Evidence**: 抽出 `install_lock_state()` 供 update/reboot 共用；`reboot_install_clear()` 默认等待最多 90 秒，并在解析重启工具后、appreset 前再次检查。`test_reboot_refuses_active_or_starting_install_lock`、`test_reboot_waits_for_install_to_finish` 在 sh/ksh 下通过；`tests.test_usb_sh` 共 24 项通过，原有 update 锁语义不变。
