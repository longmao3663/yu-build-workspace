# AGENTS.md — YU Player Core 统一开发与交接入口

本文件是 YU Player 跨平台工作区（`<workspace-root>`）面向所有 AI Agent（总控协调会话与各阶段执行/验证会话）的**统一入口与行为约束**。新接手任何任务前，请按本文件顺序阅读权威文档并严格遵守仓库、分支、构建与验收规范。

---

## 1. 快速接手必读顺序（Handoff Checklist）

接手工作时请按以下顺序建立上下文：

1. **工作区与构建铁律**：[README.md](README.md)（目录布局、初始化、8 仓基线、Worktree 任务隔离、Linux/Windows 构建命令）
2. **总体进展与双平台状态总表（第一页）**：[docs/PLAYER-CORE-IMPLEMENTATION-zh.md](docs/PLAYER-CORE-IMPLEMENTATION-zh.md#progress)（查看当前所处阶段、跨平台/Windows/Linux 三线状态与全部阶段页链接）
3. **总控台账与已对齐决策（A1–A7）**：[docs/player-core-execution/COORDINATOR-TRACKER.md](docs/player-core-execution/COORDINATOR-TRACKER.md)
4. **架构总览与 53 项核心决策**：[docs/PLAYER-CORE-ARCHITECTURE-zh.md](docs/PLAYER-CORE-ARCHITECTURE-zh.md)
5. **当前阶段对应详细设计与冻结契约**：`docs/player-core-design/01~06` 与 `docs/player-core-execution/` 下最新契约及上一阶段门禁报告（如 `P0-GATE-SUMMARY.md`、`P1-contract-v1.md`）

---

## 2. 协作模式与硬性规则约束

### 2.1 总控与分阶段执行职责分离
- **总控会话（Coordinator）**：仅负责需求对齐、任务分发、进展跟踪（维护 `docs/PLAYER-CORE-IMPLEMENTATION-zh.md` 第一页总表与 `COORDINATOR-TRACKER.md`）、门禁评审与复杂决策；**不在总控会话中直接执行开发与验证**。
- **阶段执行会话（Phase Agent）**：每一阶段的开发与验证必须通过**独立创建的顶层会话**完成；按复杂度分配模型与思考强度，**优先使用 Helium 高思考（`gemini-helium-high`）**，高风险算法/并发显示事务阶段按需升配超高思考模型（如 `gemini-4-neon-xhigh`）。
- **严格阶段门禁**：每阶段完成后须产出 `docs/player-core-execution/P<N>-GATE-SUMMARY.md` 并把实测收据落于 `qa/<task>/`，经总控复核与用户放行门禁后，方可创建下一阶段 worktree 与顶层会话。

### 2.2 架构权威裁定与产品边界
- **唯一准绳**：以 **`1.0 决策版`**（`PLAYER-CORE-ARCHITECTURE-zh.md`、`PLAYER-CORE-IMPLEMENTATION-zh.md`、`docs/player-core-design/01~06` 及 53 项决策）为准。早期总体方案（`PLAYER-CORE-整体UI与视频架构方案.md`）或外部参考资料（`mpv-Yaozhi-*.html`、`YU-Player-P7-POC-Seek-参考实现.md`）与其冲突时，一律服从 `1.0 决策版`：
  - 4K 控件布局、绘制与输入焦点路由归 **Worker 内 C++ UI 线程**，Flutter 仅同步业务数据/偏好并确认应用待办动作（`ack-action`）；
  - 实施顺序严格按 **`P0 → P1 → P2 → P3 → P4A–D → P5A–C → P6A–B → P7`** 推进。
- **双平台执行策略（决策 A1）**：
  - 首期产品主交付目标为 **Windows x64**；
  - 在 Ubuntu Linux 宿主机上优先完成跨平台核心代码（C/C++/Dart、协议、`mpv`/`FFmpeg`/`CB1`/`libbluray` 公共核心与 Linux/Dart 真机自动化验收），同步编写 Windows 专有原生代码（Win32/Named Pipe/HWND/Job/DirectWrite+Direct2D/D3D11/WASAPI/NVAPI/Guardian），Windows 端 MSVC/UCRT64 编译、离屏 QA 与双拓扑硬件实机验收在 Windows 主机补齐；
  - 首期保留 Linux、SMB、Emby、飞牛、直播及媒体库整体布局的既有能力，禁止破坏既有 Linux 构建与运行路径。

### 2.3 诚实验证与安全红线
- **禁止伪造或混用收据**：不得复用不匹配源码提交的历史通过结论（如 W2 的 `mpv-winbuild 97fbd14` 不得冒充当前 `85e6ef4`；陈旧的 `out/linux-x64` 产物不得冒充新编译结果）。未在 Windows 主机实测或缺少硬件/样片的项必须诚实标为 `待Windows编译/实机` 或 `未执行`。
- **物理显示保护**：QA 构建与未获正式签名/现场资格的候选版本**严禁调用任何真实改屏 API（DXGI/NVAPI/ChangeDisplaySettings）**；P1 阶段 Guardian 仅允许模拟端点。恢复状态未知（`RecoveryPending`）时必须阻止重入，严禁循环 SET。
- **公开/私有与脱敏边界**：严禁将私有仓地址、凭据、私钥、未授权二进制或包含完整本机路径/用户名的未脱敏日志写入公开仓或公开交付物。

---

## 3. 文档归口索引（统一位于 `docs/`）

**所有架构设计、实施计划、跨仓契约、阶段门禁报告与总进展跟踪文档均统一存放于 `docs/` 目录**（遵循 `README.md`，严禁在根目录创建 `doc/` 目录）。

### 3.1 核心主文档（1.0 决策版）
- **实施计划与第一页总进展表**：[docs/PLAYER-CORE-IMPLEMENTATION-zh.md](docs/PLAYER-CORE-IMPLEMENTATION-zh.md)（第一页 `0. 总体进展与双平台状态跟踪表` 实时跟踪全部 14 子阶段、阶段页与双平台进展）
- **总体架构与 53 项决策**：[docs/PLAYER-CORE-ARCHITECTURE-zh.md](docs/PLAYER-CORE-ARCHITECTURE-zh.md)

### 3.2 六份详细设计文档（`docs/player-core-design/`）
| 编号 | 文档 | 覆盖范围 |
|---|---|---|
| 01 | [01-播放器进程与会话架构.md](docs/player-core-design/01-播放器进程与会话架构.md) | 进程模型、Named Pipe/IPC、四域快照、Job、HWND、生命周期 |
| 02 | [02-统一4K原生UI架构.md](docs/player-core-design/02-统一4K原生UI架构.md) | C++ 控件模型、窄 C ABI、DirectWrite/Direct2D、4K 缩放、焦点与无障碍 |
| 03 | [03-视频及Dolby-Vision核心架构.md](docs/player-core-design/03-视频及Dolby-Vision核心架构.md) | DV Core、帧身份、AU/PTS/POC 配对、RPU、映射路由与混合解码 |
| 04 | [04-蓝光原盘与导航架构.md](docs/player-core-design/04-蓝光原盘与导航架构.md) | HDMV、BD-J、内置 Java、动态流组、PlayItem 时钟与正片续播 |
| 05 | [05-TV-led合成与显示输出架构.md](docs/player-core-design/05-TV-led合成与显示输出架构.md) | 刷新率协调、源域合成、单次 Present、暂停重绘、Guardian 接管与恢复 |
| 06 | [06-音视频同步与测试验收架构.md](docs/player-core-design/06-音视频同步与测试验收架构.md) | WASAPI 直通与 PCM、单一时钟、量化指标、独立画质参考与 R01–R15 |

### 3.3 执行台账、冻结契约与阶段门禁页（`docs/player-core-execution/`）
- **总控台账**：[docs/player-core-execution/COORDINATOR-TRACKER.md](docs/player-core-execution/COORDINATOR-TRACKER.md)（A1–A7 决策、模型分配与顶层会话 ID）
- **P0 基线与门禁（已放行）**：
  - [P0-GATE-SUMMARY.md](docs/player-core-execution/P0-GATE-SUMMARY.md)
  - [P0-01-baseline-freeze.md](docs/player-core-execution/P0-01-baseline-freeze.md)（九仓锁与基线测试）
  - [P0-02-fixtures-and-r01-r15.md](docs/player-core-execution/P0-02-fixtures-and-r01-r15.md)（103 样片索引与 R01–R15 缺件）
  - [P0-03-legacy-inventory.md](docs/player-core-execution/P0-03-legacy-inventory.md)（8 播放入口、全量设置、10 项旧缺陷与旧路径边界）
  - [P0-04-metrics-and-faults.md](docs/player-core-execution/P0-04-metrics-and-faults.md)（统计口径与 FI-01~FI-14 故障注入矩阵）
  - [P1-contract-v1.md](docs/player-core-execution/P1-contract-v1.md)（P1 跨仓协议、Worker 清单与 Guardian 冻结契约）
- **P1 ~ P7 阶段门禁页与 Windows 交接手册**：已全部落盘于 `docs/player-core-execution/`（`P1`–`P7-GATE-SUMMARY.md`、`P1-P3-CODE-REVIEW-OPUS.md`、`FIX-P1P3-BATCH1/2-GATE-SUMMARY.md` 及 [WINDOWS-HANDOFF-AND-ACCEPTANCE-GUIDE.md](docs/player-core-execution/WINDOWS-HANDOFF-AND-ACCEPTANCE-GUIDE.md)），并与第一页总表同步。

### 3.4 参考与背景资料（非最终准绳）
- 早期方案综述：[docs/PLAYER-CORE-整体UI与视频架构方案.md](docs/PLAYER-CORE-整体UI与视频架构方案.md)
- 算法与移植参考：[docs/YU-Player-P7-POC-Seek-参考实现.md](docs/YU-Player-P7-POC-Seek-参考实现.md)、[docs/mpv-Yaozhi-杜比视界实现源码深度分析及移植建议.html](docs/mpv-Yaozhi-杜比视界实现源码深度分析及移植建议.html)
- 历史架构与构建优化：[docs/DV-ARCHITECTURE-SPEC.md](docs/DV-ARCHITECTURE-SPEC.md)、[docs/BUILD-ARCHITECTURE-OPTIMIZATION-zh.md](docs/BUILD-ARCHITECTURE-OPTIMIZATION-zh.md)

---

## 4. 仓库、分支与 Worktree 规范（严格遵守 `README.md`）

1. **根目录白名单（严禁破坏）**：
   - 根仓 Git 仅管理 `.gitignore`、`README.md`、`AGENTS.md`、`init_workspace.py`、`yuplayer-env.sh` 五个文件；`docs/`（独立私有文档仓库）、`qa/`、`worktrees/`、`out/`、`deps/`、`logs/` 均保持根仓忽略。未经明确要求，不得随意修改 `.gitignore` 或把本地文件/二进制提交进根仓。
2. **八仓基线只读铁律**：
   - `src/` 下八个独立仓（`ffmpeg`、`libbluray`、`libplacebo`、`cb1`、`hdr210-gpu`、`mpv`、`mpv-winbuild`、`yuplayer`）始终保持 `br_dev_dv` 分支且工作树 **`CLEAN`**。
   - **严禁直接在 `src/<repo>` 内修改代码或提交开发改动**。
3. **强制隔离 Worktree 与任务分支**：
   - 仅为当前阶段实际需要修改的仓库创建独立任务工作树，其余仓复用锁定基线：
     ```bash
     # 示例（仅列改动仓，分支默认 feat/<task-name>，禁止使用 br_dev_dv/main/master）
     python3 -B src/mpv-winbuild/build.py task create <task-name> --repos mpv,yuplayer,mpv-winbuild
     python3 -B src/mpv-winbuild/build.py task list
     ```
   - 工作树位于 `worktrees/<task-name>/<repo>`，构建产物隔离在 `out/<platform>/<profile>/tasks/<task-name>/`。
   - 改动经完整提交、验收并合入基线前，**严禁执行 `task clean`、强制 `reset --hard`、覆盖或丢弃未合并提交**。
4. **基线同步与锁校验**：
   - 日常同步与自测方式严格按 [README.md](README.md#2-初始化环境) 执行 `python3 -B init_workspace.py` 与 `python3 -B init_workspace.py --self-test`；遇到锁不匹配（返回码 `2`）或脏树/分叉（返回码 `1`）立即停止排查，不得擅自篡改锁文件。

---

## 5. 双平台构建与验证说明（严格遵守 `README.md`）

统一构建入口为 `src/mpv-winbuild/build.py`（若任务修改了 `mpv-winbuild`，**必须改用该任务 worktree 内的 `worktrees/<task>/mpv-winbuild/build.py`**，切勿调用基线旧脚本）。

### 5.1 Linux x64（当前宿主机：跨平台核心构建、真机 IPC 验证与旧路径冒烟）
```bash
# 1. 基线或任务规划 / 构建 / 验证（按需加 --task <name> 与 --profile qa|full）
python3 -B src/mpv-winbuild/build.py plan --profile qa --hdr210-src src/hdr210-gpu
python3 -B src/mpv-winbuild/build.py build --task <task> --profile qa --hdr210-src src/hdr210-gpu
python3 -B src/mpv-winbuild/build.py verify --task <task> --profile qa

# 2. mpv-winbuild 构建与合同 Python 单测
python3 -B -m unittest discover -s <mpv-winbuild-dir> -p 'test_*.py'

# 3. yuplayer 隔离环境 Flutter / Dart 定向测试（注意不要替代带收据的统一构建）
(
  source ./yuplayer-env.sh
  cd <yuplayer-dir>
  flutter test --no-pub --concurrency=2
)
```
> **注意**：`out/linux-x64/{qa,full}` 基线目录在 P0 核验时已发现相对当前 `mpv`/`hdr210-gpu` HEAD 为陈旧构建；所有阶段真机集成测试必须基于当前 task worktree 新编二进制执行。

### 5.2 Windows x64（首期主交付平台：须在 Windows 11 x64 主机执行）
在 Windows 工作区根目录使用 PowerShell，完整前置条件与参数规则见 [README.md §5](README.md#5-windows-x64-开发构建) 及 [实施计划 §4](docs/PLAYER-CORE-IMPLEMENTATION-zh.md#build)：
```powershell
$root = (Resolve-Path .).Path
$entry = "$root\worktrees\<task>\mpv-winbuild\build.py" # 无修改时用 src\mpv-winbuild\build.py
python -B $entry --root $root deps-verify
python -B $entry --root $root plan --profile qa --task <task>
python -B $entry --root $root qa-cycle --profile qa --task <task> `
  --pub-cache $pubCache --nvapi-sdk $nvapi `
  --fixture-root $fixtures --fel-fixture $fel --jobs 2 --basic
```
- 默认并发不超过 `2`；日常增量加 `--incremental`，强制重配加 `--incremental --reconfigure`；
- QA 档产出的辅助程序**禁止实体 HDMI 输出**，绝不能通过移除 QA 标记冒充正式 FULL 版本；
- 正式发布资格必须经独立 `windows_release.py check` 七类证据校验。

---

## 6. 进展跟踪与阶段交接规范

1. **实时进展入口**：以 [docs/PLAYER-CORE-IMPLEMENTATION-zh.md](docs/PLAYER-CORE-IMPLEMENTATION-zh.md#progress) 第一页 `0. 总体进展与双平台状态跟踪表` 为总视图，同步维护 [docs/player-core-execution/COORDINATOR-TRACKER.md](docs/player-core-execution/COORDINATOR-TRACKER.md)。
2. **阶段结束交接必做清单（每个 Phase Agent 结束前自查）**：
   - 核验根仓与 `src/*` 八个基线仓 `git status` 全部 `CLEAN`；
   - 核验 `worktrees/<task>/*` 改动完整、测试日志与 JSON 收据归档至 `qa/<task>/`；
   - 在 `docs/player-core-execution/` 落盘 `P<N>-GATE-SUMMARY.md`（写清各仓变更、跨平台/Linux 实测结果、Windows 待编译/待实机项、已知问题与下一阶段前置结论）；
   - 由总控会话完成门禁复核、刷新 `docs/PLAYER-CORE-IMPLEMENTATION-zh.md` 第一页总表并向用户申请放行，再创建下一阶段顶层会话。
