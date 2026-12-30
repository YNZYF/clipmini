# 轻延 Cloudflare 下载与更新频道

| 项目 | 当前版本 | 正确入口 |
| --- | --- | --- |
| 当前完整正式版（手动升级） | **v3.0.50** | [Cloudflare 完整安装包](https://clipmini-updates.amberlynnlester058.workers.dev/v3.0.50/setup.exe) · [GitHub Release](https://github.com/YNZYF/clipmini/releases/tag/v3.0.50) · [完整便携 ZIP](https://github.com/YNZYF/clipmini/releases/download/v3.0.50/Qingyan-v3.0.50-Windows-x64.zip) |
| 旧单 EXE 自动更新频道 | v3.0.38 | [兼容频道清单](https://clipmini-updates.amberlynnlester058.workers.dev/latest) · [兼容频道默认安装包](https://clipmini-updates.amberlynnlester058.workers.dev/download) |

v3.0.50 的 GitHub 正式完整包与 Cloudflare 按版本代理必须对应同一份经扫描并验收的安装包，确切安装器 **109,906,818 字节**，SHA-256 为 `cc8ab64c33a3194d62cd399b6da73a86de9c5f06e188ca8765070ce5c9292cbd`。这是既有 Worker 的版本路由，不需要另行部署或上传 R2。现有 Worker 没有便携 ZIP 路由，使用 GitHub 便携包。

`current.json` 是兼容旧单 EXE 自动更新器的渠道清单，**不等同于当前完整正式版本号**。旧 v3.0.38 程序直接解析 GitHub Latest 的裸 EXE；在没有完整包兼容更新器之前，不能把 v3.0.50 错标为自动更新版。旧 Worker、旧标签、旧下载内容保持不变。

本次正式发布作业将从 Cloudflare 完整下载并验证确切候选字节数与 SHA-256，不部署新 Worker 或上传 R2；请以实际验收日志为准。

以后每次正式发布同步本页的当前完整版本、Cloudflare 按版本直链、GitHub 便携包、校验结果；通过 [首页同步清单](../docs/releases/homepage-sync.md) 的验收检查。
