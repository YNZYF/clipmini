# 开发与正式发布

## v3.0.40 起：完整包手动发布边界

格式转换第一次引入必须与应用同目录的 conversion_deps 和 conversion_tools。v3.0.40 正式 GitHub Release 提供完整安装 EXE、安装 ZIP、便携 ZIP、第三方开源引擎对应源码与 SHA-256 校验清单。旧单 EXE 更新器不能部署完整依赖，因此 release-channel.json 明确记录手动安装版本及旧自动更新版本；GitHub Latest、v3-qml、cloud/current.json 与线上 Cloudflare 继续指向 v3.0.38，不提供新的裸 clipmini.exe 或 update.json。

发布新版本前需要单独实现并验收安装包/文件树更新、清单完整校验、旧数据保护与失败回滚，然后再解除旧单文件发布门槛。不要直接运行下方旧单 EXE 发布工作流替代完整包发布。

## 从源码启动

在 Windows x64 上安装 Python 3.12，从仓库根目录执行以下命令。使用单独的测试目录，不要导入私人配对文件。格式转换开发还需要安装 requirements-conversion-win.lock 并按固定引擎构建脚本准备本机 conversion_tools。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r requirements-qt-win.lock
.\.venv\Scripts\python.exe -m clipmini_qt --data-dir "$env:TEMP\LennyDev"
```

| 位置 | 用途 |
| --- | --- |
| `clipmini_qt/`、`run_qt.py` | 桌面应用与打包入口，界面在 `qml/` 下 |
| `updater.py`、`cloud/` | 更新校验、云端服务与公开下载测试 |
| `scripts/release.py` | 检查版本、准备变更、生成分段下载清单 |
| `main` | 当前开发主线，推送与合并请求运行 Windows 回归 |
| `v3-qml` | 更新服务的备用清单来源，发布时同步，请勿单独开发 |
| [archive/legacy-2.x](https://github.com/YNZYF/clipmini/tree/archive/legacy-2.x) | 迁移前 2.1.0 完整快照，保留旧入口与文档 |

根目录仍保留兼容模块和旧入口。请用 Qt 入口开发，避免运行旧打包脚本。发布前可执行以下离线检查。

```sh
python scripts/release.py check
python -m unittest discover -s scripts -p test_release.py
```

## 历史流程：旧单 EXE 正式更新渠道（手动包边界后禁止直接使用）

1. 合并到 main，确认 Windows 回归通过。打开 [Publish Windows stable](https://github.com/YNZYF/clipmini/actions/workflows/release.yml)，点击 **Run workflow**，选择 main。
2. 填入高于当前版本的三段数字版本号和中文更新摘要。无需手改 VERSION 或先创建标签。
3. 默认仅演练。勾选 **正式发布并同步主分支** 才会写入仓库并公开发布。每次运行都会重新构建、检查与扫描。
4. 查看 verify 作业。它用上一版的版本号从 GitHub 和 Cloudflare 分别检测并下载新版，核对哈希，也检查新版不会重复提示。

正式流程将同一版本写入应用、首页、更新日志和清单。Windows 启动测试、断点续传测试与 ClamAV 扫描通过后，发布作业再次比对文件哈希，上传草稿，原子推送 main、v3-qml 和标签，再公开为 Latest。应用和清单附在 Release 中，仓库不存放 EXE。

Release 附件共四件：`Qingyan-vX-Windows-x64.exe`（便携版）、`Qingyan-vX-Setup.exe`（Inno Setup 安装向导，脚本在 `installer/qingyan.iss`，默认装到当前用户目录以保证自动更新可原地替换）、`clipmini.exe`（自动更新下载件，勿改名）和 `update.json`（更新清单）。普通 push/PR 的回归也会用占位 EXE 编译一遍安装脚本做语法验证，但不产出正式安装包。

**仅上述入口会同步。** 手工创建 Release、推标签或提交普通代码不会启动正式发布。需要允许 Actions 写入两个分支及标签。流程不会强推，也不会自动部署 Worker。

## 异常处理

- 版本不一致、主线已变化或镜像分叉时先核对提交，解决冲突后重新演练。
- 若草稿上传后推送失败，先核对远端两个分支、标签和草稿。确认没有发布且标签不存在后再清理该次草稿。
- 若推送成功但公开失败，核对标签指向、草稿附件和清单哈希，发布同一份草稿并设为 Latest。不要移动已有标签或重复打包覆盖。
- 若仅 verify 失败，先排查缓存和网络，重跑失败作业。已经公开的版本有错误时递增版本号发布修正。

### 安装向导验收

修改 `feat/installer` 的安装脚本后，Windows installer check 会核对 `cloud/current.json` 中的版本和 SHA-256，用对应正式版的原始 EXE 编译测试安装包。测试在临时 Windows 环境中运行，验证目录冲突、中文路径、开机启动、数据库保留和卸载。测试产物仅供验收，不会更改正式更新源。

发布前请手动走一遍中文向导，在不同缩放比例下检查说明文字、浏览目录、返回修改选项和完成页启动。确认托盘已退出后再测试升级。正式发布工作流会同时扫描便携程序与安装包。


## 每次发布后的首页与元数据同步（必验）

从当前 VERSION 推导正式发布标签。同步 README 首页完整安装链接、Cloudflare 按版本安装直链、便携 ZIP、CHANGELOG 当前条目、cloud/README.md 渠道状态、仓库右侧 About 描述和 Website（当前正式版标签链接）。不要仅修改文件时间或假装云端配置更新。

仓库 About 与发布页 Latest 属 GitHub 元数据，而非 README。仓库所有者应通过具有 Administration 写权限的 GitHub 管理界面更新 About；一般 CI 的 GITHUB_TOKEN 仅能读取该项，禁止在源码或公开日志写入凭据。当前规范描述见 [首页同步清单](releases/homepage-sync.md)。

发布后从与标签对应的源码运行 `python scripts/check_public_release.py --require-about --verify-download`。该检查验证版号、主线与标签关系、正式发布资产、GitHub Latest/旧清单兼容、Cloudflare 按标签完整安装包 SHA-256、About 与指向本版发布页的 Website。GitHub release/push/手动触发工作流会执行检查；由 GITHUB_TOKEN 发布的事件不会自动触发另一工作流，因此发布作业必须显式运行此验收命令。About 未更新时严禁把严格验收报告写成通过。

手动完整包频道与旧单 EXE 自动更新频道须分别列明。解除旧频道前，先验证完整包兼容更新器能从已安装 v3.0.38 完整安全升级、保留数据、校验全部伴随文件、失败回滚且不重复提示，再使新的兼容正式版本成为 GitHub Latest。不得修改旧标签、把旧 EXE 冒充新版本或仅改变 Latest 来绕过兼容检查。
