# USB 集成审查记录

## Review Cycle 1
- **Reviewer**: 独立 general-purpose agent（只读）
- **Result**: fail
- **Findings**:
  1. P1: USB 无 `--kind` 升级丢失 `idrive6`。
  2. P1: 安装锁 PID 尚未写入时可能被 USB 当作死锁删除。
  3. P2: 自复制发生在 USB 锁之前，可能覆盖正在执行的共享脚本。
  4. P2: result 无 action/generation，reboot 可能误读 update 结果。
  5. P2: 旧 USB 运行时状态清理不完整。
  6. P2（基线）: HUD status 检查源文件名而非安装后的改名文件。

## Remediation
- `KIND_REQ` 记录显式 `--kind`；QNX 未显式指定且存在 `$SETTINGS/idrive6` 时沿用 id6。新增按 USB 真实参数执行的安装器测试。
- USB 安装锁 PID 为空时等待重读，仍为空则失败，不删除目录。
- usb.sh 每次运行使用 `/dev/shmem/carplaymenu-usb-$$.sh`，退出时删除；持锁成功后才设置 `locked`，退出只清理自己持有的锁。
- 请求增加十进制 generation ID；结果采用 `state action id text` 和临时文件原子替换；cpm 只接受匹配本动作/ID 的终态。
- boot 与 uninstall 清理已知 request/result/self-copy；不删除备份、日志或 U 盘包。
- status 在 HUD 模式将 `CarPlayMenu-hud.xml` / `libCarPlayMenu-hud.so` 映射为安装后的 `CarPlayMenu.xml` / `libCarPlayMenu.so`；QNX 直接运行且存在 `hud_only` 时自动选择 HUD。
- 修复 status 中 QNX 不支持的 `${item/-hud/}` 替换。

## Review Cycle 2
- **Reviewer**: 第二个全新独立 general-purpose agent（只读）
- **Result**: fail
- **Independent Evidence**: AC-1/3/4/5/7 pass；完整 unittest 535 项通过、28 跳过；/tmp 副本 ARM 构建成功，6 个库无新增 `__aeabi_*` UND。
- **Findings**:
  1. P1 actionable: cpm.cpp 最后修复后未重建两个菜单 .so，现有二进制仍是旧 result 解析/回退；dist 同样陈旧。
  2. P2 actionable: uninstall 无条件删除活动 USB 自复制、request/result；死亡 lock 未纳入清理。
  3. P3 actionable: id6 full 直接 QNX status 无参数时按默认 HUD 检查；full 下 marker 提示误报。
  4. Advisory: 空 PID 锁在进程启动早期崩溃后会保守阻塞 copy/update；不视为本轮阻断项。
- **Remediation**:
  - I-5：执行最终 `./build.sh usb-package`，新增 zip 与当前工作树 SHA-256 一致性测试；六个 ARM 库重新检查。
  - I-6：uninstall 检查 lock/self-copy PID，活动时保留整个状态集；无活动时清理包括死亡 lock 在内的已知文件，新增 sh/ksh 回归。
  - I-7：status 按安装目录/marker 推断实际模式，marker 缺失提示仅 HUD 打印，新增 sh/ksh 回归。
  - 另补齐 I-1..I-4 的参数优先级、id6 继承、真实 HMI 状态机和开机/relink 清理证据；配置测试显式覆盖 hudcmd 不恢复。

## Review Cycle 3
- **Reviewer**: 第三个全新独立 general-purpose agent（只读）
- **Result**: fail
- **Independent Evidence**: AC-1/2/4/5/7 pass，AC-6 4/5；cpm/rghook 12 项、安装/配置/status/卸载 14 项、打包 2 项通过；/tmp 重建二进制与现产物一致，无 aeabi UND；完整 542 通过、28 跳过。
- **Findings**:
  1. P2 actionable: reboot 绕过 update 的外部安装锁检查，SSH/其他安装器运行时仍可能 appreset，违反 NFR-2。
  2. Advisory: HMI 对 update 只轮询 180 秒，超时后停止等待但脚本可能继续；是否延长需按实车耗时决定。
- **Remediation**:
  - I-8：共用安装锁状态检查，reboot 最多等待 90 秒并在 appreset 前复查；活跃/空 PID 锁拒绝重启。新增活跃、空 PID、等待后继续三类 sh/ksh 回归；`test_usb_sh` 24 项通过。

## Review Cycle 4
- **Reviewer**: 第四个全新独立 general-purpose agent（只读）
- **Result**: pass
- **Independent Evidence**: 实际运行 USB/HMI/rghook/打包专项 38 项、全量 unittest、菜单及 sh/ksh 语法检查、ARM 临时重建、符号扫描和 dist 比较；未修改源码或 dist。
- **Checkpoint Results**:
  - CP-R1（AC-1/2，rule）：pass；菜单 ID/注册无冲突，真实 HMI 解析/回退和 rghook 抢占测试通过。
  - CP-R2（AC-3/4，rule）：pass；usb.sh sh/ksh 24 项、配置保留、id6/mode/status 优先级通过；R3 F1 已关闭。
  - CP-R3（AC-5 rule、AC-6 rubric）：pass；包结构/CRC/SHA-256 一致，AC-6 评分 **5/5**，活动 USB 状态保护和旧菜单残留说明完整。
  - CP-R4（AC-7，rule）：pass；最终全量 **546 passed、28 skipped**，临时 ARM 重建与现产物一致，无新增 `__aeabi_*` UND。
- **Findings**: actionable none。Advisory：等待替身可进一步断言实际轮询次数；HMI update 180 秒等待上限可按实车耗时再评估。二者不阻塞验收。
- **Conclusion**: 所有 AC/TR 有独立证据，I-1..I-8 全部关闭，Spec 完成。实车 QNX/FAT32/HMI 为已知 Non-Goal，不构成阻断。

## Final Status
- **Result**: pass
- **Date**: 2026-12-06
- **Note**: 未 commit、未 push；最终 dist 为 `dist/CPA_own_v2.1.0.zip`（被 .gitignore 排除）。
