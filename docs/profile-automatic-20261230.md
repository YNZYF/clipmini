# 自动按输入文件选择转盘、扩展办公与视频（源码验收阶段）

参考 [Filee 671d519 实际 ProfileSelector](https://github.com/KnifeLemon/Filee/blob/671d5198494758aca3a8f6aef5afd86541afb247/src/Filee.Core/Profiles/ToolbarProfile.cs)、[配置及真实预设](https://github.com/KnifeLemon/Filee/blob/671d5198494758aca3a8f6aef5afd86541afb247/src/Filee.Core/Presets/BuiltInData.cs) 和 [LibreOffice 路由](https://github.com/KnifeLemon/Filee/tree/671d5198494758aca3a8f6aef5afd86541afb247/src/Filee.Engines/Office)。独立使用轻延现有 Python/QML，不复制 Filee 代码或原引擎。Filee 先按所有扩展名同时满足的配置匹配，否则混合/兜底，扩展名声明与实际可执行路由分离。

旧轻延只粗分8种类型且高级工作台记住人工选择，未知办公类型只会打包、SVG 归图片、CSV/XLSX 归数据；保存布局全不兼容时曾直接关闭转盘。此轮真实 OLE 和工作台每次新拖拽都按本次实际本地文件重新匹配，不读取人工编辑页选中的类别，不把历史选择混入新拖拽；允许主动添加批次。同类混合输入只展示共同支持的操作，跨类用混合配置，不支持的文件仅打包，自动兼容兜底不覆盖用户已保存布局。用户可指定额外已知兼容扩展名映射，不能藉此声明不存在的解码能力。旧数据/图片自定义布局迁移到真实新子类别。

## 实际输入和输出范围

| 输入 | 可执行输出 | 引擎 / 说明 |
|---|---|---|
| PNG/JPEG/WebP/GIF/BMP/TIFF/ICO/AVIF/APNG/TGA/PPM/QOI，以及 HEIC/HEIF/PSD/PCX/JP2/J2K 输入 | 前述可写图像、PDF、同格式优化 | 既有 Pillow/Qt，本地 |
| PDF | 逐页 PNG/JPG、合并、拆分、压缩、TXT、可编辑 DOCX、EPUB、HWP/HWPX 正文重排、ODP/PPTX 逐页图片幻灯片 | PDFium/pypdf + 标准 OOXML/EPUB；韩文正文重排可选 rhwp，PPTX 逐页图片需 LibreOffice；无 OCR，不保证原版布局 |
| DOC/DOCX/ODT/RTF/DOCM | DOC、DOCX、ODT、RTF、PDF 版式、TXT | 可选已安装 LibreOffice；格式/字体或复杂对象可能变化，不保留宏；DOCX/ODT 内置正文导出 TXT、MD、HTML、DOCX 正文、EPUB |
| XLS/XLSX/XLSM/ODS/CSV/TSV | XLS、XLSX、ODS、PDF、CSV/TSV 首表，XLSX/CSV/TSV/XLSM 数据到 JSON/YAML/XML/TOML 等 | 本机 LibreOffice 版式；原 openpyxl 数据路由保持，公式作为文本；CSV/TSV 安全引用保护 |
| PPT/PPTX/PPTM/ODP | PPT、PPTX、ODP、PDF；PPTX/ODP 可直接输出正文 TXT/HTML/MD/DOCX/EPUB | 本机 LibreOffice 版式，动画可能简化 |
| HWP/HWPX | HWP/HWPX 双向、PDF，HWPX 正文导出 TXT/MD/HTML/DOCX/EPUB，HWP 通过验证的 HWPX 再导出 | 可选精确校验官方 rhwp 0.9.3；独立进程、禁网络字体，HWPX 内置安全正文解析 |
| TXT/MD/HTML | 互转、DOCX/EPUB 正文；DOC、DOCX、ODT、RTF、PDF | 可选 LibreOffice；HTML 去活动内容/外部资源 |
| EPUB/FB2 | TXT/MD/HTML/DOCX/EPUB 正文 | 正文重排；MOBI/AZW 识别但仅打包，不支持 DRM |
| MP4/MKV/MOV/WebM/AVI；WMV/FLV/MPEG/TS/MTS/3GP等输入 | 既有五类、GIF、MP3/AAC/WAV、720p/1080p/小体积；扩展引擎额外 WMV/FLV/MPG/TS/3GP、已有文本 SRT | FFmpeg LGPL 本地、扩展输出仅在经实际验证新引擎存在时出现；不放大，不自动转录 |
| 音频 MP3/WAV/FLAC/AAC/OGG/M4A 及 WMA/AIFF/Opus/AC3 等输入 | 原六类、128k MP3；扩展引擎 WMA/AIFF/AC3/Opus | FFmpeg |
| SVG/SVGZ | PNG/JPG/WebP/BMP/TIFF/ICO/AVIF/PDF | QtSvg 安全渲染，禁止外链，栅格目标丢失矢量 |
| ZIP/7Z/TAR/TGZ/TBZ2/TXZ/RAR、普通本地文件夹 | ZIP/7Z/TAR/TAR.GZ、可支持压缩包解压 | 文件夹递归只读，拒绝链接/设备/超限，不输出到源目录内部；RAR 仅解压 |
| CAD 图纸、刺绣等无对应引擎 | 仅安全打包 | 不假装支持 CAD/刺绣转换 |

## 本机可选引擎及安全

LibreOffice 从本机标准安装路径自动识别，也可在设置里手工选择；不自行安装、不执行文档宏。每个任务独立临时文件和用户配置，显式禁用宏、链接更新/外部引用对象，临时配置的 HTTP/HTTPS 代理固定本机无服务地址（不改变系统代理）；拒绝已识别的外部数据关系和外部公式。LibreOffice 仍是独立程序，对未经信任的恶意文档不承诺操作系统级隔离。用户没有 LibreOffice 时不会把版式转换显示为可执行，内置正文/数据操作仍可用。官网：https://www.libreoffice.org/download/download-libreoffice/ ，LibreOffice MPL-2.0 环境，不随本源码分发。

rhwp 0.9.3 官方独立 MIT CLI https://github.com/edwardkim/rhwp/releases/tag/v0.9.3 ，Windows x64 ZIP 32,511,003 字节，SHA-256 `07054649e84507c05bd412fac9c95a45b002b36c6403e2b5efdb53df30b9ae8c`；可执行文件 SHA-256 `2dbc20c86fdf8aa2f7b1309fa197eab79d226c55a30ba8f414955a06cb67c0e7`，运行前复核。独立临时缓存，明确 `RHWP_WEBFONT_OFFLINE=1`（[官方 CLI 说明](https://github.com/edwardkim/rhwp/blob/v0.9.3/mydocs/manual/cli_commands.md)），不下载字体；本机字体可能有差异。PDF → HWP/HWPX 不调用官方 PDF 引擎未具备的沙箱路线，而是 pypdf 已有文字层提取后通过 scaffold 创建新正文；不是版式还原。只执行固定白名单 CLI 子命令。

扩展 FFmpeg 仍用原锁定源码提交、同一 LGPL 2.1+ 配方、禁网络/GPL/nonfree、不新增常驻库；独立构建增加原生 mux/encode 项，产物和对应源码同时验收。旧包没有 capability marker 不会展示扩展输出。后续正式打包必须使用新实际通过验收的引擎及对应源码，不能复用旧二进制冒充支持。原阶段为授权独立源码验收；用户后续确认正式发布 v3.0.50，使用相同新引擎和对应源码，经完整安装器、真实Windows和来源/安全验收再同步 main 与正式标签；详见[正式版验收与安全说明](releases/v3.0.50-candidate.md)。


## 引擎构建来源（首轮实测）

[qy50 独立源验收运行 52731551473](https://github.com/YNZYF/clipmini/actions/runs/52731551473) 的 LGPL 扩展媒体构建已成功：25,805,381 字节完整运行目录，GitHub 工件 18231539465 (ZIP SHA-256 `1075fa24e0ceeb4d36ce02400c13452d4dbdbfc1da744c8cb033bf1b167211db`)；对应源码和精确配置工件 18231708983 (ZIP SHA-256 `6123140f799a67e2d345e3b8775706e4429558c1ac6e34c021e1238b38515c8b`)。后续最终源码验收下载完全相同的引擎、测试实际新旧输出，不重复构建。
首轮真实 Windows Office/rhwp 及 10 次连续 Explorer 跨类和三档 Qt 原 OLE 回归通过；全量离屏连续创建大量 Qt Engine 的测试出现 Windows 原生访问冲突，后续完善测试停止服务、清空QML引用和显式 deferred-delete 生命周期，重跑完整测试。随后正式源码 run 52733791042 完成 7/7，确切 v3.0.50 安装包验收 run 52765209206；以对应验收记录为准。
