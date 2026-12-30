# 轻延 Cloudflare 下载与更新频道

| 项目 | 当前版本 | 正确入口 |
| --- | --- | --- |
| 当前完整正式版（手动升级） | **v3.0.49** | [Cloudflare 完整安装包](https://clipmini-updates.amberlynnlester058.workers.dev/v3.0.49/setup.exe) · [GitHub Release](https://github.com/YNZYF/clipmini/releases/tag/v3.0.49) · [完整便携 ZIP](https://github.com/YNZYF/clipmini/releases/download/v3.0.49/Qingyan-v3.0.49-Windows-x64.zip) |
| 旧单 EXE 自动更新频道 | v3.0.38 | [兼容频道清单](https://clipmini-updates.amberlynnlester058.workers.dev/latest) · [兼容频道默认安装包](https://clipmini-updates.amberlynnlester058.workers.dev/download) |

v3.0.49 的 GitHub 正式完整包与 Cloudflare 按版本代理必须对应同一份经扫描并验收的安装包，发布后的完整下载应为 **109,793,619 字节**，SHA-256 为 `dd96d4b3bc1191f088a3a563ee534a4fef4f77d8772b2422739f4231a0c2cb2e`。这是既有 Worker 的版本路由，不需要另行部署或上传 R2。现有 Worker 没有便携 ZIP 路由，使用 GitHub 便携包。

`current.json` 是兼容旧单 EXE 自动更新器的渠道清单，**不等同于当前完整正式版本号**。旧 v3.0.38 程序直接解析 GitHub Latest 的裸 EXE；在没有完整包兼容更新器之前，不能把 v3.0.49 错标为自动更新版。旧 Worker、旧标签、旧下载内容保持不变。

本次正式发布作业将从 Cloudflare 完整下载并验证上述字节数与 SHA-256，不部署新 Worker 或上传 R2；请以实际验收日志为准。

以后每次正式发布同步本页的当前完整版本、Cloudflare 按版本直链、GitHub 便携包、校验结果；通过 [首页同步清单](../docs/releases/homepage-sync.md) 的验收检查。
