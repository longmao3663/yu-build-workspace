# YU Player 统一构建工作区

本仓库是 YU Player 的跨平台构建工作区和后续正式版本发布入口。
它不是 mpv 或应用源码仓库，不重复存放八仓源码、私有依赖、编译产物或测试数据。
正式构建逻辑由独立的 mpv-winbuild 仓库维护，各组件文档与测试由对应源码仓库维护。

## 1. 工作区布局

```text
br_dev_dv/
├── README.md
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

仅根目录四个白名单文件纳入 Git 管理。其余目录及本地配置均忽略。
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

## 5. Windows x64 本地开发

若已安装 python.exe，不需要额外安装 py 启动器。初始化与源同步使用根目录 init_workspace.py；开发机可先复用已有的 UCRT64 工具链和临时依赖，不得拿旧 V8 SDK 充作同源码重建凭证。构建入口以 src/mpv-winbuild/build.py 实际支持的命令为准，先执行 python -B src/mpv-winbuild/build.py --help。Windows QA 与 Linux、历史签名包分开；不需要接电视，不执行物理 HDMI 切换。实际命令见下文，详细约束和验收记录见构建仓 [Windows QA 指南](https://github.com/longmao3663/mpv-winbuild/blob/br_dev_dv/hdr210/WINDOWS-WORKSPACE.md)。

Windows 初始化时 Git 只对本次同步禁用自动换行转换，避免 shell 脚本和 Makefile 在检出时变为 CRLF；不更改全局 Git 配置，也不会强行重置已有工作副本。

已有授权的 Windows 工具链和依赖后，从工作区根目录执行 PowerShell：

```powershell
$root = (Resolve-Path .).Path
$entry = "$root\src\mpv-winbuild\build.py"
$reuse = Read-Host '已有 Windows 依赖工作区的绝对路径'
$gcc = (Get-Command gcc.exe).Source
python -B $entry --root $root plan
python -B $entry --root $root build --reuse-root $reuse --gcc $gcc --jobs 8 --source-ffmpeg --msys-root C:/msys64
python -B $entry --root $root verify
$archive = Read-Host '与应用匹配的授权 SDK archive 路径'
$lock = Read-Host '对应的 QA SDK lock 路径'
python -B $entry --root $root app --native --sdk-archive $archive --sdk-lock $lock --pub-cache "$env:LOCALAPPDATA\Pub\Cache"
python -B $entry --root $root verify-app
```

请替换本机工具路径；使用应用正式 archive pin 时省略 --sdk-lock。
以上命令构建五个 native 源码模块（FFmpeg、libplacebo、HDR210、CB1、mpv）和 Flutter 应用；libbluray 仍复用已安装的 Windows 1.5.0 提供者，其他外部编译器/依赖也复用。Flutter 编译使用授权的锁定 SDK，--native 在独立运行目录替换并校验本次源码构建的引擎与实际 ABI，不是完整独立可重现发行版。

成功产物位于 out/windows-x64/qa/build/<id>/stage 和 out/windows-x64/qa/build/app-<id>/app-native；具体 EXE 在命令输出和 receipt.json 中。构建日志、收据、本机路径与二进制留在本地，不提交仓库；不打包、不启动物理显示输出。Windows FULL、自动 task create/list/clean、签名发布和实体 HDMI、蓝光/远程媒体与实际 UI 回归均未完成。
