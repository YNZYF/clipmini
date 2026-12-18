# Lennycopy · clipmini 1.1.0

Windows 悬浮工作台。当天记事、跨天待办和本地剪贴板各有独立页面。可离线使用，云同步需自行配对。

[下载 Windows 版本](https://github.com/YNZYF/clipmini/releases/latest/download/clipmini.exe)　·　[版本记录](https://github.com/YNZYF/clipmini/releases)

## 升级与找回昨天的记录

1. 右键系统托盘图标选择退出。点窗口右上角的 × 只会隐藏窗口。
2. 备份整个旧目录，保留里面的 `clipmini.json`、`clipmini.json.bak` 和 `clipmini-images`。把新版 exe 放回旧目录替换旧 exe，在可写目录运行。
3. 打开「今日记录」，用日期下拉框选择历史日期，或点左右箭头逐日查看。「今天」返回当日。历史页支持补记、编辑、筛选和生成那一天的日报。
4. 数据跟随 exe 目录。换目录时复制完整目录。旧文件和备份都没有的内容，首次开启同步无法凭空恢复。

## 操作

- **今日记录**　回车保存，Shift + 回车换行，粘贴多行自动拆分。双击编辑，Esc 取消。日期按电脑本地时间切换。日报使用所选日全部记录，按时间排序，省略时间和编号，保留标签。复制、保存均采用弹窗中修改后的文字。
- **撤回**　记录与待办各自保留本次运行最近 30 步。支持新增、修改、删除、标签和完成状态。按钮只作用于当前页面。输入框里的 Ctrl+Z 优先撤回打字，空输入框没有可撤回的输入时交给页面。Delete 删除所选，记录右键可单删。切换日期后撤回会回到原日期。
- **待办事项**　日期可留空或填写 YYYY-MM-DD。未完成项持续保留，「今天」包含逾期事项。勾选、空格或按钮完成及重开，双击文字改名或改期。选中已完成项点「记入日报」可复制到今天的记录，撤回这次复制请在记录页操作。
- **剪贴板**　双击或回车复制，Ctrl 多选后按点击顺序拼接，支持置顶、标签和截图。非置顶历史上限 200。剪贴板和截图不随云端同步。
- **窗口**　Ctrl+Alt+V 呼出或隐藏。离开窗口后自动贴边，悬停或点击展开。侧栏「设置与同步」可改快捷键、置顶、开机自启和退出。

## 加密同步

打开「设置与同步 → 导入配对文件」，核对服务地址后确认。首次同步合并本机所有日期的记录、标签、待办及其状态。换电脑用同一份文件即可。文件包含访问凭据及解密密钥，请单独妥善备份，勿上传 Git、粘贴到剪贴板或转发。丢失解密密钥后，服务端无法解密历史快照。

- 本机数据文件仍是明文。配对凭据由 Windows DPAPI 保护，存于当前用户的 LocalAppData/Lennycopy。断开同步会移除本机配对凭据，两端已有数据仍保留。
- 每次修改先原子写入本地，保留上次有效备份。云端使用独立随机密钥 AES-256-GCM 加密压缩后的记录与待办。更改后短暂延迟合并上传，空闲时约 90 秒检查一次。断网会重试。退出前请等右下角显示已同步，未上传修改会在下次运行时继续。
- 以条目 ID 和上一次同步指纹做三方合并。不同内容同时编辑保留两份，编辑与删除冲突保留编辑。删除也会同步。服务端保留最近 20 个加密快照供管理员恢复。单份明文上限 32 MiB，压缩加密后 Base64 上限 180 万字符，超限时仅保存在本机。

### 自建 Cloudflare 服务

在自己的 Cloudflare 账户新建 D1 和 Worker，绑定 D1 为 `DB`，部署 [cloud/worker.mjs](cloud/worker.mjs)。运行 `python cloud/pair.py https://你的服务.你的子域.workers.dev/v1/notes`，将终端输出的校验值设为 Worker 变量 `KEY_HASH`。仅首次建库时生成一份配对文件，所有设备导入同一份。切勿用新解密密钥配对旧数据库。首次鉴权自动建表。服务不依赖公开仓库中的任何私人凭据。

## 开发与测试

Python 3.11+，Windows。原生 Tk、Win32 托盘和热键，云端加密使用 cryptography。

```powershell
python -m pip install -r requirements.txt pillow pyinstaller
python clipmini.py
python test_clipmini.py
python -m unittest -v test_journal test_desktop
node --test cloud/test.mjs
pyinstaller --onefile --windowed --name clipmini --icon=icon.ico --add-data "icon.ico;." clipmini.py
```

Worker 测试使用 Node 24 内置 SQLite。Windows 测试隔离临时目录和系统剪贴板。发布包不包含用户的配对文件。
