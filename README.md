<div align="center">

# 轻延

Windows 本地效率工具：剪贴板悬浮板、表格直贴、记忆窗格、迷你速记、待办提醒、截图与离线格式转换。

**[Cloudflare 当前正式安装版 v3.0.40（推荐）](https://clipmini-updates.amberlynnlester058.workers.dev/v3.0.40/setup.exe)**　 · 　[GitHub 安装版](https://github.com/YNZYF/clipmini/releases/download/v3.0.40/Qingyan-v3.0.40-Setup.exe)　 · 　[便携版](https://github.com/YNZYF/clipmini/releases/download/v3.0.40/Qingyan-v3.0.40-Windows-x64.zip)　 · 　[发布记录](https://github.com/YNZYF/clipmini/releases)　 · 　[反馈问题](https://github.com/YNZYF/clipmini/issues)

[安装校验值](https://github.com/YNZYF/clipmini/releases/download/v3.0.40/SHA256SUMS.txt)

![Windows 回归测试](https://github.com/YNZYF/clipmini/actions/workflows/qt-preview.yml/badge.svg?branch=main)

<!-- stable -->
**[v3.0.40](https://github.com/YNZYF/clipmini/releases/tag/v3.0.40)** · 新增本地离线格式转换第一期完整版，同时修复剪贴板悬浮板点击直贴表格单元格。

**当前完整正式版：v3.0.40（已发布）**。推荐使用上方 Cloudflare 按版本完整安装直链；便携版必须完整解压并保留引擎目录。

**旧单 EXE 自动更新通道：v3.0.38（兼容频道）**。右侧 GitHub Releases 的 Latest 标记及 Cloudflare 默认 `/download`、`/latest` 暂保留旧频道，避免旧更新器漏装 v3.0.40 的转换依赖。当前完整正式版请从上方 [v3.0.40 发布页](https://github.com/YNZYF/clipmini/releases/tag/v3.0.40) 获取，不要将旧版覆盖到新版。
<!-- /stable -->

</div>

![记忆窗格中的文字收藏、搜索和复制操作](docs/memory.png)

## 从一次复制开始

1. **贴回输入框**　把光标放在要输入的位置，按 **Alt + V**。点一条历史记录即可粘贴。要组合多段文字，在悬浮板里选择多条再拼接。
2. **留住常用内容**　点收藏，把文字或图片独立保存到「记忆窗格」。置顶只决定历史列表中的位置。未置顶的历史截图默认保留 7 天，记忆窗格中的副本由你手动删除。
3. **记下下一步**　按 **Ctrl + Alt + M**，在「今日记录」直接输入，切到「待办事项」设置提醒。再按一次收起小窗。

<img align="right" src="docs/mini.png" width="350" alt="迷你速记，序号标出每条记录的起点">

### 默认快捷键

| 按键 | 操作 |
| --- | --- |
| Alt + V | 剪贴板悬浮板 |
| Ctrl + Alt + M | 展开或收起迷你速记 |
| Ctrl + Alt + V | 唤醒轻延 |
| Ctrl + Alt + K | 快捷指令 |
| Ctrl + Alt + S | 截图（可在设置中修改） |
| Ctrl + Alt + X | 框选提字 |
| Ctrl + Alt + T | 划词翻译 |
| Ctrl + Alt + Y | 格式转换面板 |

迷你速记的序号和分隔线只在界面显示，复制时保留纯文字。

<br clear="both">

## 隐私与联网

安装向导在“旧版数据与备份”后提供三种模式，默认选择本机版。重新运行安装向导时以本次选择为准，软件内更新保留现有选择。安装后可随时在“设置 → 隐私与联网”切换，无需重装。

- **离线版** 关闭记录同步、在线 AI、在线翻译和更新检查。可以复制下载地址，在其他设备下载。
- **本机版** 不同步记录。允许检查更新和主动使用在线 AI。
- **同步版** 确认并配对后同步已有和后续的记录、标签、页面、待办。停止同步不会撤回已发送的内容。
- **API 设置** 点击应用后，启用加密保存的模型和密钥保存在当前 Windows 账户的 `%LOCALAPPDATA%\Qingyan\clipmini-ai.bin`。不会写入笔记同步内容。旧目录与旧备份可能仍保留独立的加密副本。
- **手动更新** 本版请通过上方 GitHub 正式安装包下载并升级。现有 Cloudflare 默认下载及自动更新渠道仍保留 v3.0.38；不使用旧单文件更新机制覆盖 v3.0.40。

## 安装、更新与数据

- **安装版**　在发布页选择带版本号的 `Qingyan-vX-Setup.exe`。若该版本只提供便携版，可直接使用便携版。安装向导默认使用 `%LOCALAPPDATA%\Programs\Qingyan`，无需管理员权限。也可点击“浏览”，选择本机可写的专用空文件夹，例如 `D:\Apps\Qingyan`。安装前请核对完整路径、快捷方式和开机启动选项。
- **便携版**　完整解压 ZIP 到独立的可写文件夹，保留同目录的 `conversion_deps` 与 `conversion_tools`，再运行 `clipmini.exe`。改用安装版前请从托盘退出，备份整个旧文件夹。默认“保留数据升级”会识别最近使用的目录、安装目录、开机启动项、常用快捷方式和安装包所在目录。找不到旧版时，请选择“自定义迁移”，指定含 `clipmini-v3.sqlite` 或 `clipmini.json` 的文件夹。请勿覆盖便携版程序。
- **备份与恢复**　安装器在 `%LOCALAPPDATA%\Qingyan\Backups` 下按时间保留独立副本，含私人记录和本机加密配置。若要恢复，请退出程序，选另一空目录安装，在“自定义迁移”选择相应备份子目录。全新安装不导入旧数据。软件内更新仅替换程序，不迁移目录。
- **卸载**　在 Windows“已安装的应用”中卸载轻延。软件会保留本地数据库、图片等个人文件。若要清除记录，请在确认已备份后自行处理原目录。
- **已有用户**　从托盘退出并备份整个旧软件目录，再使用完整 v3.0.40 安装包及“保留数据升级”流程。不要仅替换裸 EXE；旧自动更新渠道未升级。
- **从 2.x 迁移**　首次初始化 3.x 数据库时保留原目录的 `clipmini.json` 和 `clipmini-images`。新版数据不会写回旧 JSON。请勿用旧版覆盖新数据库。
- **隐私**　本地可用。配对后可同步记录、标签、待办基本信息及页面。剪贴板、记忆窗格和提醒时间留在本机。使用在线 AI 时，相关文字或图片会发送到你配置的服务商。反馈问题时请隐去密钥和私人内容。

## 项目导航

[更新日志](CHANGELOG.md) · [开发与发布](docs/releasing.md) · [交互验收](docs/interaction-checks.md) · [2.x 源码归档](https://github.com/YNZYF/clipmini/tree/archive/legacy-2.x)

当前桌面程序使用 PySide6 和 Qt Quick，入口为 `python -m clipmini_qt`。日常开发以 `main` 为准。`v3-qml` 保留给旧更新服务读取正式版清单。

## 本地格式转换（v3.0.40 正式版）

[功能、交互、许可证与逐阶段验收清单](docs/format-conversion.md)。[正式手动安装与便携包发布页](https://github.com/YNZYF/clipmini/releases/tag/v3.0.40)。
