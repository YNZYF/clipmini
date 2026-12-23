<div align="center">

# 轻延

在 Windows 上随手记、按时提醒，把刚复制的内容直接贴回光标处。

**[下载 Windows x64 正式版](https://github.com/YNZYF/clipmini/releases/download/v3.0.15/Qingyan-v3.0.15-Windows-x64.exe)**　 · 　[发布记录](https://github.com/YNZYF/clipmini/releases)　 · 　[反馈问题](https://github.com/YNZYF/clipmini/issues)

![Windows 回归测试](https://github.com/YNZYF/clipmini/actions/workflows/qt-preview.yml/badge.svg?branch=main)

<!-- stable -->
**[v3.0.15](https://github.com/YNZYF/clipmini/releases/tag/v3.0.15)** · 程序、任务栏和托盘统一采用白底冰川蓝图标。主窗在前台时，再按唤起快捷键可保存并收起到贴边图标。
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
| Ctrl + Alt + X | 框选提字 |
| Ctrl + Alt + T | 划词翻译 |

迷你速记的序号和分隔线只在界面显示，复制时保留纯文字。

<br clear="both">

## 安装、更新与数据

- **安装版**　在发布页选择带版本号的 `Qingyan-vX-Setup.exe`。若该版本只提供便携版，可直接使用便携版。安装向导默认使用 `%LOCALAPPDATA%\Programs\Qingyan`，无需管理员权限。也可点击“浏览”，选择本机可写的专用空文件夹，例如 `D:\Apps\Qingyan`。安装前请核对完整路径、快捷方式和开机启动选项。
- **便携版**　将 EXE 放进独立的可写文件夹运行。改用安装版前请从托盘退出，备份整个旧文件夹。新目录不会自动迁移历史记录，请勿直接覆盖便携版。
- **卸载**　在 Windows“已安装的应用”中卸载轻延。软件会保留本地数据库、图片等个人文件。若要清除记录，请在确认已备份后自行处理原目录。
- **已有用户**　在「设置」里检查更新，下载完成后点「立即更新」。手动升级前从托盘退出，备份整个软件目录，只替换可执行文件。
- **从 2.x 迁移**　首次初始化 3.x 数据库时保留原目录的 `clipmini.json` 和 `clipmini-images`。新版数据不会写回旧 JSON。请勿用旧版覆盖新数据库。
- **隐私**　本地可用。配对后可同步记录、标签、待办基本信息及页面。剪贴板、记忆窗格和提醒时间留在本机。使用在线 AI 时，相关文字或图片会发送到你配置的服务商。反馈问题时请隐去密钥和私人内容。

## 项目导航

[更新日志](CHANGELOG.md) · [开发与发布](docs/releasing.md) · [交互验收](docs/interaction-checks.md) · [2.x 源码归档](https://github.com/YNZYF/clipmini/tree/archive/legacy-2.x)

当前桌面程序使用 PySide6 和 Qt Quick，入口为 `python -m clipmini_qt`。日常开发以 `main` 为准。`v3-qml` 保留给旧更新服务读取正式版清单。
