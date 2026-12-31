# 每次发布后同步 GitHub 首页

## 仓库公开元数据（About）

- Description：轻延（Qingyan）— Windows 本地效率工具：剪贴板悬浮板与表格直贴、记忆窗格、迷你速记、待办提醒、月历回顾、截图和离线格式转换。
- Website：https://github.com/YNZYF/clipmini/releases/tag/v<VERSION>（填写真实当前正式完整版本的标签链接，例如 v3.0.40；不要把仍指向旧兼容频道的 GitHub Latest 当作新完整版本）。
- 维护入口：仓库首页 About 旁的齿轮，或具有 Administration 写权限的 GitHub 管理工具。普通发布工作流 GITHUB_TOKEN 不具备仓库管理写权限。使用已授权的管理会话更新；不要将个人令牌写入仓库/公开日志。

## 每次发布必须核验

1. VERSION、README 当前正式版、CHANGELOG、GitHub 标签和正式发布页版本对应。
2. README 首屏包含当前 GitHub 安装版、Cloudflare 按版本完整安装版及完整便携 ZIP 直链；`cloud/README.md` 明确当前正式版本、实际 Cloudflare 校验结果和旧兼容频道状态。
3. 仓库 About 描述反映当前名称及核心功能，Website 直接打开该版本正式发布页。
4. Release 非草稿、非预发布、完整安装和便携/对应源码资产完整且可校验；严禁用旧版裸 EXE 冒充新版本。
5. 手动完整包频道与旧单 EXE 更新频道分离时，GitHub Latest 与 Cloudflare `/latest` 均保持有效兼容旧版，不能为了显示新标签而使旧版本检查更新失败。具备完整包兼容自动更新能力、旧版升级及失败回滚通过实测后，再切换 GitHub Latest 和 Cloudflare 默认更新。
6. 运行 `python scripts/check_public_release.py --require-about --verify-download` 作为正式发布的结束门槛。脚本会校验公开页面实际元数据和完整安装包下载 SHA-256。GitHub Actions Release 事件及手动任务自动调用；使用 GITHUB_TOKEN 发布时还必须由发布工作流明确调用。

当前手动完整包版本（v3.0.51）的下载与验收记录在 [本版安全说明](v3.0.51-candidate.md) 及发布作业中，右栏 Latest 暂保持 v3.0.38 兼容频道。发布后核验不通过时不要报告“已同步”；应修复对应项或如实说明缺少管理权限、兼容升级机制等阻塞。
