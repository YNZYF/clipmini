# Lenny 轻记 3.0 开发预览

此分支保留 2.1 的入口和发布流程。Qt 版使用独立入口，建议先在单独目录试用。

在 Windows 上使用 Python 3.12，从仓库根目录运行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-qt.txt
.\.venv\Scripts\python.exe -m clipmini_qt --data-dir "$env:LOCALAPPDATA\LennyPreview"
```

## 数据与回退

- 首次启动前可把旧版 clipmini.json 和 clipmini-images 文件夹复制到上述目录。SQLite 数据库已初始化后，后续启动只打开 clipmini-v3.sqlite。主 JSON 损坏时尝试 .bak。保留原文件。
- 记录、待办、页面和本地偏好通过 SQLite 事务保存。当前实现将整个状态存为单个 JSON 字段，大量长文本的性能还需验证。
- 预览版默认不上传。已配对的 Windows 用户可在设置点「立即同步」，也可导入配对文件。启用后会与正式云端双向合并，之后启动自动同步。导入新配对会替换该 Windows 用户与 2.x 共享的配对。不要用测试数据连接正式账户。
- 仅同步记录、标签、待办基本字段和页面。剪贴板、图片、提醒时间与提前分钟仅保存在本地。未置顶图片默认保留 7 天，清理仅影响预览版图片目录。
- 退出预览版后可继续用原来的 2.x。预览版新增内容不会自动写回旧 JSON。回退应用不会撤销已经同步的云端变更。

## 操作

- 记录页直接编辑，清空也会保存。日期左右箭头可查历史，点击日期回到今天。撤回按页面和日期分开。
- 待办输入标题按回车即可添加。点「设提醒」可选今天、明天或填写日期，时间用 24 小时制。只填时间默认今天。提前量支持 0 至 43200 分钟。应用退出时不弹提醒，重新启动会检查漏掉的提醒。
- 主窗关闭切换到悬浮窗。失去焦点且鼠标离开后自动缩成右侧标签，悬停展开。关闭或切换时未确认的提醒表单会被丢弃。请先点「完成」保存。应用完整退出可用侧栏或系统托盘的「退出」。
- 日志为数据目录内 clipmini-v3.log，单份 512 KiB，最多保留 3 份轮转文件。包含操作类型、异常类型和函数行号。界面超过 6 秒无响应时尝试记录调用位置。

## 验证

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_qt_store test_qt_ui test_journal test_productivity test_updater
.\.venv\Scripts\python.exe -m clipmini_qt --smoke --data-dir "$env:TEMP\LennySmoke"
```

界面回归采用 Qt 离屏模式，不涵盖真实显示器缩放、系统托盘投递、真实云端和输入法。Qt 入口暂未接入正式自动更新、全局热键、报表、备份恢复和完整高级待办设置。请勿替换正式版 exe。
