# YU Player 统一构建工作区

本仓库是 YU Player 的跨平台构建工作区和后续正式版本发布入口。
它不是 mpv 或应用源码仓库，不重复存放八仓源码、私有依赖、编译产物或测试数据。
正式构建逻辑由独立的 mpv-winbuild 仓库维护，各组件文档与测试由对应源码仓库维护。

## 1. 工作区布局

```text
br_dev_dv/
├── README.md
├── AGENTS.md                # AI Agent 与跨阶段交接统一入口及约束
├── .gitignore
├── init_workspace.py        # 跨平台初始化和八仓同步入口
├── yuplayer-env.sh          # Linux 手动 Flutter 定向测试辅助环境
├── src/                     # 八个独立仓库，固定 br_dev_dv 基线
│   ├── ffmpeg/
│   ├── libbluray/            # 授权蓝光源码依赖（含 libudfread 子模块）
│   ├── libplacebo/
│   ├── cb1/
│   ├── hdr210-gpu/          # 授权私有依赖
│   ├── mpv/
│   ├── mpv-winbuild/        # 统一构建入口
│   └── yuplayer/            # 授权应用源码
├── deps/                    # 宿主工具链与离线依赖（本地准备）
│   ├── toolchains/
│   ├── pub-cache/
│   ├── offline-archives/
│   └── stock-abi-headers/
├── worktrees/               # 首次创建开发任务时生成，不预创建
├── out/
│   ├── linux-x64/{qa,full}/
│   └── windows-x64/{qa,full}/
├── logs/                    # 本地构建记录
└── qa/                      # 本地测试样本及证据
```

除 worktrees/ 外，上述目录由初始化脚本创建；正式构建器随后按需生成 `build/`、`prefix/`、
`stage/{embedded,native,standalone}/`、`app/`、`receipts/`、`tasks/`、
`tmp/` 和正式发布时的 `dist/`。不存在产物的空目录不代表构建成功。
不创建根级 `doc/`，组件文档在各源码仓库维护。

仅根目录五个白名单文件（`.gitignore`、`README.md`、`AGENTS.md`、`init_workspace.py`、`yuplayer-env.sh`）纳入 Git 管理。其余目录（含可选的本地独立文档仓库 `docs/`）及本地配置均忽略。
发布二进制只通过明确批准的 GitHub Release 发布，不提交到 Git 源码历史。

## 2. 初始化环境

前提：安装 Git 和 Python **3.10+**，配置合法的源码仓库访问权限；
公共源码可匿名访问，受限源码必须由开发者提供授权的仓库地址。
不要将密码、访问令牌、私钥或带凭证的 URL 写入工作区文件。

### Ubuntu（新空目录）

```bash
mkdir -p ~/code/yu-build
cd ~/code/yu-build
git clone --branch br_dev_dv https://github.com/longmao3663/yu-build-workspace.git br_dev_dv
cd br_dev_dv
python3 -B init_workspace.py --hdr210-repo "<AUTHORIZED-HDR210-REPO-URL>" --yuplayer-repo "<AUTHORIZED-YUPLAYER-REPO-URL>" --libbluray-repo "<AUTHORIZED-LIBBLURAY-REPO-URL>"
```

### Windows PowerShell（新空目录）

```powershell
New-Item -ItemType Directory -Force D:\code\yu-build | Out-Null
Set-Location D:\code\yu-build
git clone --branch br_dev_dv https://github.com/longmao3663/yu-build-workspace.git br_dev_dv
Set-Location br_dev_dv
python -B init_workspace.py --hdr210-repo "<AUTHORIZED-HDR210-REPO-URL>" --yuplayer-repo "<AUTHORIZED-YUPLAYER-REPO-URL>" --libbluray-repo "<AUTHORIZED-LIBBLURAY-REPO-URL>"
```

将三个占位符替换为开发者获授权的真实 Git SSH/HTTPS URL；也可以在终端配置
`YU_HDR210_REPO`、`YU_PLAYER_REPO`、`YU_LIBBLURAY_REPO` 三个环境变量。
脚本不依赖 mpv-winbuild 或任何已下载的源码，先创建八仓目录，再同步源码。

只创建空目录、不联网、不检出代码：

```bash
python3 -B init_workspace.py --layout-only
```

Windows 使用 `py -3 -B` 替代 `python3 -B`。
也可单独下载本仓库根目录的 `init_workspace.py`，使用 `--root <工作区绝对路径>`
指定要初始化的位置（默认使用脚本所在目录）。不需要预先下载构建仓库。

### 已有标准工作区日常同步

停止正在执行的构建、确认根仓库干净后：

```bash
git pull --ff-only
python3 -B init_workspace.py
```

已有私有源码 checkout 沿用本地 origin。若已有旧布局的工作区，先迁移成
标准目录结构再初始化；不得覆盖非空旧目录。

### 初始化执行规则

1. 创建统一目录结构；不创建 worktrees（由 task create 按需生成）、构建产物、doc 目录或模拟完成凭证。
2. 八仓固定拉取远端最新 `br_dev_dv`。检查所有已有仓库的 origin、分支、
   工作树和隐藏索引；先获取源版本，现有仓仅允许 fast-forward。
   遇到未提交改动、错误分支、未推送的本地提交或分叉立即停止；不自动 reset、
   stash、删除或覆盖已有代码。
3. 初始化 Git 子模块，补齐并核对 mpv wrap 锁定的 CivetWeb 和 Meson wrapper。
4. 对照公开 QA/FULL 锁及应用副本、四个公开引擎 HEAD/tree、子模块、
   CivetWeb、授权 HDR210 私有锁及 libbluray 源码和 libudfread 子模块锁；不擅自改锁、混用版本或把已有产物标为新版本。
5. 返回 **0**：初始化及已有版本锁检查通过；**1**：操作受阻，检查提示并修复后重跑；
   **2**：已同步源码但版本锁不一致，需协调更新集成锁后再构建。跨仓同步不是单一
   Git 事务，网络失败可能留下已完成的安全步骤，修复后可重复执行。

工具不安装系统包、不下载工具链、不编译、不打包、不改变硬件输出。

### deps 依赖管理

`deps/` 是本地缓存，不是源代码。实际工具链和二进制不提交 Git；各子仓维护
有许可证的依赖来源、精确版本、SHA256、获取及恢复方式。基线源版本及 ABI 锁在
mpv-winbuild 中管理；授权应用与私有 SDK 对应的锁留在其所属私有仓库。
现有 Windows 依赖锁与恢复脚本在 mpv-winbuild 的 `hdr210/` 内，
不能视为已完成 P3 双平台同源重建。Linux 当前本机可构建，但新机工具链完整
自动 provisioning 仍需完善，初始化成功不代表所有依赖准备完毕。

### libbluray 源码依赖

`src/libbluray` 固定使用授权仓库的 `br_dev_dv`，由初始化工具同步并检验
应用仓库 `scripts/linux/libbluray-source.lock.json` 中的源码版本及 libudfread
子模块。当前这是受版本锁管理的源码依赖，不表示播放器已链接该版本。
新源码的 Linux SONAME 为 libbluray.so.4，现有 Linux 依赖为 libbluray.so.2；
Windows 旧依赖为 libbluray 1.5.0（libbluray-4.dll）。后续切换构建提供者时
须同时调整构建、运行时闭包及测试，不能直接覆盖旧二进制。

需要保留的 `deps` 内容包括：Flutter/Clang/GCC/Vulkan 与宿主编译工具、
Dart pub cache、可根据许可证获取的离线源码归档及 Stock ABI 测试头文件。
按版本与内容校验管理，不能把编译产物或私人 SDK 混入公开根仓。
如未来需要共享工具链压缩包，使用独立授权 Release 或依赖制品库，
只在 Git 提交可公开的下载清单和校验值。
Ubuntu 初始化使用与构建器相同的构建锁；Windows 初始化相互排他，
新的 Windows QA 统一入口亦使用此锁；旧 Windows 构建器尚未接入，执行前必须停掉旧构建。

## 3. 构建及开发任务

统一入口：`src/mpv-winbuild/build.py`。环境准备和引擎版本规范见
[mpv-winbuild 构建文档](https://github.com/longmao3663/mpv-winbuild/tree/br_dev_dv)
及其 [双平台基线测试与问题台账](https://github.com/longmao3663/mpv-winbuild/blob/br_dev_dv/hdr210/BASELINE-TESTS-AND-ISSUES-zh.md)。
授权应用和私有引擎的工具链、SDK 与锁文件由各自仓库管理。
目前 Ubuntu 统一构建可用；Windows QA 入口已经实现并完成本地源码构建与离屏验收，FULL、任务生命周期及实体输出仍待完善。
初始化成功不等于当前平台可以直接编译或运行，也不意味着真实 HDMI 验证通过。

Linux 在工具链及授权依赖就绪后，从根目录使用：

```bash
python3 -B src/mpv-winbuild/build.py plan --profile qa --hdr210-src src/hdr210-gpu
python3 -B src/mpv-winbuild/build.py build --profile qa --hdr210-src src/hdr210-gpu
python3 -B src/mpv-winbuild/build.py verify --profile qa

python3 -B src/mpv-winbuild/build.py build --profile full --hdr210-src src/hdr210-gpu
python3 -B src/mpv-winbuild/build.py verify --profile full
```

- **QA**：裁剪依赖、快速开发回归，不可正式发布。
- **FULL**：全量媒体支持，日常验证直接运行目录，不重复打包。
- **任务隔离**：仅在需要修改的仓库创建 worktree，其他仓复用锁定基线。
- **构建凭证**：记录真实源码、工具链、依赖、产物身份；不得用旧产物冒充最新源码。
- **公开/私有边界**：公开引擎锁与授权私有 SDK 锁分离。禁止将私有仓地址、
  凭据、源码、未授权二进制、调试信息提交到本公开仓库或公开发布包。

### 开发示例（Linux）

```bash
# 仅对需要修改的应用仓库创建任务；不要在 src/ 基线目录开发
python3 -B src/mpv-winbuild/build.py task create ui-opt --repos yuplayer
python3 -B src/mpv-winbuild/build.py build --task ui-opt --profile full --ui-only
python3 -B src/mpv-winbuild/build.py verify --task ui-opt --profile full

python3 -B src/mpv-winbuild/build.py task list
# 各仓已干净提交、验收并合入基线后，安全清理任务
python3 -B src/mpv-winbuild/build.py task clean ui-opt
```

Linux 常用运行目录：`out/linux-x64/full/app/fly_narwhal`；
独立 mpv：`out/linux-x64/full/stage/standalone/run-mpv.sh`。
任务版运行目录为 `out/linux-x64/<profile>/tasks/<task>/app/`。
不将工作区内的二进制产物直接提交 Git。

### 手动 Flutter 定向测试（Linux）

正式构建无需 source 辅助脚本。已有匹配 SDK 和工具链时，可在隔离子 Shell 中：

```bash
(
  source ./yuplayer-env.sh
  cd src/yuplayer
  flutter test --no-pub --concurrency=2
)
```

该脚本只做环境配置，手工 Flutter 构建不能代替带收据的统一构建。

### 正式发布（Linux）

仅允许干净、已合入、锁定版本并验收通过的 FULL 基线：

```bash
python3 -B src/mpv-winbuild/build.py publish --profile full --targets app,standalone --hdr210-src src/hdr210-gpu
```

上述命令只生成本地发布包，是否上传 GitHub Release 需另行确认版本、平台、
签名、校验和、依赖许可证与发布范围；任务产物和 QA 档不允许正式发布。
不在本仓存放私有构建依赖或历史产物。

## 4. 初始化工具自身测试

```bash
python3 -B init_workspace.py --self-test
```

离线测试使用临时 Git 仓库，不下载真实私有源码，不修改实际工作区。
覆盖目录、路径隔离、锁、Git 仓库首次检出和重复同步、真实本地子模块、
CivetWeb、错误来源、脏目录、隐藏索引、分叉及版本锁不匹配等情况。

## 5. Windows x64 开发构建

此节对应新构建器和 YU Player 的配套分支。若本机 `build.py --help` 尚无 `deps-import`、`deps-verify`，不要混用新旧命令；先取得配套提交。开发版给运行目录，不创建发行压缩包。

新 Windows 工作区保持与 Linux 相同的 `src/`、`deps/`、`out/` 和按需创建的 `worktrees/`。宿主须有 UCRT64/MSYS2、Python、Meson/Ninja、CMake、Visual Studio 及 Flutter；`deps/toolchains/windows-x64/` 存本机预置工具与第三方前缀，不提交 Git。迁移只做一次：从旧依赖目录而非旧工作区根导入；导入脚本只复制必需的五组依赖、校验 SHA，并修正 pkg-config 路径，不复制旧对象文件、源码仓或 V8 SDK 作为新生成物。

```powershell
$root = (Resolve-Path .).Path
$entry = "$root\src\mpv-winbuild\build.py"
python -B $entry --root $root deps-import --from-deps <原依赖目录>
python -B $entry --root $root deps-verify
python -B $entry --root $root plan
python -B $entry --root $root build --jobs 0
python -B $entry --root $root verify
python -B $entry --root $root app --native --pub-cache "$env:LOCALAPPDATA\Pub\Cache"
python -B $entry --root $root verify-app
```

工作树开发时，以上 plan/build/verify/app/verify-app 都传同一 `--task <name>`，构建入口也切换到该任务实际选中的 mpv-winbuild 源码。任务的 checkout、编译树和运行目录与基线隔离。编译结束的 `Application (...)` 行给出可执行文件，收据写入对应任务 `out/windows-x64/qa/.../`。不把本机路径、依赖包或运行日志提交到公共仓。

正常 QA 路线从本次源码生成 libbluray/libudfread、libplacebo、FFmpeg、HDR210、CB1、mpv、同源 ffprobe 及 SDK；Flutter 直接校验并使用这个 SDK，不能事后覆盖旧 SDK 的 DLL 来充当同源验收。QA 不等于正式 FULL 发布；未签名、未验证的 TV-led helper 不用于真机，蓝光文件读取、离屏解码与电视物理出图分别记结果。迁移未通过独立全流程验收、重要历史未可恢复归档时，不得删除旧根。

构建参考和已验证的范围见 mpv-winbuild 中 `hdr210/WINDOWS-WORKSPACE.md`、`hdr210/WINDOWS-WORKSPACE-TASKS.md`；发行、物理测试和问题跟踪由相应子仓维护。


### 5.1 Windows 同源 QA 与增量编译

使用已包含 Windows 统一入口的源码分支及对应八个仓库版本。当前 task
的 mpv-winbuild 有修改时，调用该 task 的 `build.py`，不要调用基线的旧脚本。
初始化的公开根仓库不下载厂商签名凭据，不提交 SDK、测试样片或二进制。

```powershell
# 在统一工程根目录执行；填入本地已校验的 NVAPI SDK 与合成测试样片路径
python -B <selected-mpv-winbuild>/build.py --root . qa-cycle --task <task> --pub-cache <pub-cache> --nvapi-sdk <verified-nvapi-sdk> --fixture-root <synthetic-fixtures> --fel-fixture <synthetic-six-frame-fel> --jobs 2
# 日常增量：同一命令增加 --incremental；强制重新配置：--incremental --reconfigure
```

统一 QA 会检查选定源码和依赖身份，再按依赖关系构建 native SDK、离屏 TV-led
辅助程序和 Flutter，执行 SDK/应用/ABI 合同及适用的 Windows 离屏基线。
日常只要求基础功能时可添加 `--basic`，只执行真实 SDK/ABI/同源 helper、
短合成片源和应用运行合同，不执行完整的平台回归矩阵。Windows Flutter
在 `out/windows-x64/qa/a/<任务关联ID>` 的实际短路径编译，避免深层
插件头文件超过 MSVC 的路径限制；task 的 `app-latest.json` 保留明确关联，
运行路径以验收输出为准。

如一个当前新工作区的源码 native job 已经通过，且其 FFmpeg/libplacebo/libbluray
源码、工具、配置及依赖身份完全一致，可以显式增加
`--reuse-current-producers <通过的当前native-job>` 和
`--current-producer-receipt-sha256 <经过独立核对的SHA256>`。
导入产物须完整校验并重定位到本次 job，不称为重新编译，不支持旧 V8 SDK。

正常开发只输出运行目录。不使用旧 V8 对象覆盖新程序，不生成正式包，不自动切换
物理电视。测试用的辅助程序属于明确禁止实体 HDMI 写入的离屏版本；
正式签名、实际电视恢复、独立升级回退和正式 FULL 发布另行验收。

默认并发不超过2，内存不足时进一步降低；不同大组件顺序执行，支持的高内存链接
与 Flutter native build 串行。任务专属缓存以实际源码、编译工具、参数和依赖字节为准；
详细约束与正式发布要求见 mpv-winbuild 下的
`hdr210/WINDOWS-WORKSPACE.md`、`hdr210/WINDOWS-P5-ACCEPTANCE.md`
及 `hdr210/WINDOWS-FULL-RELEASE.md`。
