# 格式转换：轻延 3.x Windows x64

本模块基于 3.0.38 保留 Python/PySide6/QML 原有剪贴板、笔记、托盘、更新和资料库；转换操作脱离主界面进程，通过显式本机任务运行，不上传文件，不修改/删除源文件。失败或取消不发布临时结果。输出默认在源文件旁，同名可选择自动编号或询问后编号，禁止覆盖。设置、预设和转换历史保存在本机资料库，不进入只同步日志/待办的云端快照。

## 使用

- 资源管理器/桌面按住 Ctrl（可在设置选择 Alt、Shift 或组合），拖动普通文件后短暂停留。靠近光标侧边出现入口；拖进“拖入 · 选择目标格式”让 Windows OLE 交付真实 CF_HDROP，再选择环形扇区。普通拖拽不会被钩子改写；入口以外仍是系统原有复制/移动行为。拖回中心或 Esc 取消；滚轮或 Tab 翻页；质量扇区短暂停留显示二级预设。
- 主界面重做为 8 类 53 项格式与工具操作的能力目录；没有选择文件也可浏览与挑选目标，选择文件后明确显示共同支持与不可用原因。点击目标后可选择快速质量预设或完整参数，再显式开始转换。Ctrl+Alt+Y 打开并读入剪贴板的本机文件/图片。全部与各类别的显示独立于环形菜单中的隐藏设置。可选择将结果路径或图片写回；若期间系统剪贴板被其他程序改变，不覆盖新内容。
- 设置内「格式转换」控制触发键、输出位置、同名处理、命名模板、图像/PDF/音视频参数、预设及显示顺序。右键菜单默认关闭，仅当前用户注册，可关闭、卸载只删除本安装拥有的菜单。Windows 11 可能需要“显示更多选项”。
- 进度小窗显示任务结果、打开、目录、路径与取消操作。

## 第一阶段功能范围

图片 PNG/JPG/WebP/GIF/BMP/TIFF/ICO/AVIF 和 HEIC 输入，图片/安全 SVG 转 PNG/PDF。PDF 分页 PNG/JPG（页码/DPI）、合并、拆分、无损压缩。Markdown/TXT/HTML；CSV/XLSX/JSON/YAML/TOML/XML；MP3/WAV/FLAC/AAC/OGG/M4A；MP4/MKV/MOV/WebM/AVI、提取 MP3/AAC 与视频 GIF；ZIP/7Z/TAR 打包解压、RAR 解压。HEIC 与 RAR 不提供写入。图片透明度与动画、数据嵌套、文字排版、视频编码和音轨可能受目标格式限制，界面报告限制；不是字节级无损转换。本次参考 Filee 的独立格式路由、分页环和预设组织，独立增补 APNG/TGA/PPM/QOI、同格式图片优化、PSD（合成图层）/PCX/JP2/J2K 只读、TSV/JSONL、TAR.GZ 打包与 TAR.GZ/BZ2/XZ 解压、SRT/VTT/ASS/SSA 字幕互转。字幕格式样式与定位可能简化，时间轴及正文保留。Filee 的全部转换能力不等同于轻延已经接入的能力；电子书、字体、Office/HWP 转 PDF、OCR、CAD/3D 等需要额外引擎，暂不可用，不自动下载。PDF 压缩不承诺每个输入都变小；密码保护 PDF/压缩包、危险路径/链接拒绝，用户应先在本机处理。

## 依赖和许可证

Python 依赖锁定在 requirements-conversion-win.lock。新增 pysubs2 1.9.1（MIT，纯 Python wheel 48 KiB、未压缩文件约 151 KiB，随离线转换子进程依赖而非主程序加载；LICENSE 随 wheel 保留）。Pillow 已存在（MIT-CMU 等）；只读 libheif/libde265（LGPL 3.0+，无 GPL x265 编码器；不分发官方 Pillow-HEIF GPL 二进制 wheel），QtSvg/QPdfWriter 属现有 Qt LGPL；pypdfium2/PDFium（BSD/Apache 及附属许可）、pypdf（BSD 3-Clause）；Markdown、BeautifulSoup、markdownify、openpyxl、PyYAML、tomli-w、defusedxml 等 MIT/BSD/PSF 许可。媒体使用独立 FFmpeg LGPL 构建，仅本机协议；对应源代码、锁定版本、配置和许可证随引擎另附。7-Zip 采用官方 CLI，LGPL/BSD 和 unRAR 限制；不提供 RAR 压缩。默认保留相应第三方许可说明；如手工选择系统已有 FFmpeg，使用其实际许可与编码支持。

## 分期验收清单

第一期-1：真实 Explorer Ctrl 普通复制、OLE 文件进入环形菜单、中心/Esc取消、质量预设、混合格式、源图哈希、透明图/动画、HEIC/AVIF/SVG、原子无覆盖。
第一期-2：真实 PDF 逐页解码、合并/拆分/压缩、结构化数据往返、表格公式作为文本、危险 XML、真实媒体解码、归档打包解压和拒绝越界路径/链接。
第一期-3：设置持久化、格式拖排、当前用户右键/单实例、安装与便携、迁移、卸载清理、原软件全部回归、批量与大文件取消、内存和启动速度。真实办公软件账户、多屏不同 DPI、不同物理显卡仍需对应环境验证，不以虚拟机冒充。

## 伴随目录与更新

conversion_deps 与 conversion_tools 必须和程序在同一目录，首次调用转换子进程时才校验并加载。安装版由 Inno 一并部署；便携版请完整解压，不要只复制 EXE。首次公开升级到含伴随目录的版本应通过完整安装包交付，不能仅替换旧版本自动更新所使用的单个 EXE。v3.0.40 正式发布为完整安装版和便携 ZIP，主分支已同步；旧单 EXE 自动更新清单及 Cloudflare 下载渠道暂保持 v3.0.38。请通过 GitHub 发布页手动安装，不使用旧下载件覆盖。后续需要支持伴随目录的安全升级、完整校验与回滚机制。

## v3.0.41 体验候选

当前源码分支仅用于 Windows 体验验收；不创建公开 release 或 tag，不修改旧自动更新通道，不使用真实个人文件。Filee（MIT，https://github.com/KnifeLemon/Filee）仅作为操作流程和功能组织参考，未复制其源码、设计资产或引擎。
