# Lenny 轻记更新日志

<!-- releases -->
## [v3.0.50](https://github.com/YNZYF/clipmini/releases/tag/v3.0.50) · 完整手动安装版

- 每次真实 OLE 拖放自动匹配输入文件的转盘；19 类配置、92 项操作，具备相应可选引擎时共 64 种不同输出文件格式。不支持的格式不伪装为转换能力。
- 扩展 DOC/DOCX/ODT/RTF、XLS/XLSX/ODS/CSV/TSV、PPT/PPTX/ODP、HWP/HWPX、PDF、文本、电子书和视频；新增 WMV/FLV/MPG/TS/3GP、WMA/AIFF/AC3/Opus、内嵌文本字幕、720p/1080p/小体积预设。
- 原生文本/data 与图片处理保持离线；版式办公/HWP 完整互转依赖用户自主安装的可信本机 LibreOffice／官方 rhwp（不预装，不自动下载）。PDF 正文和逐页图不是保真可编辑原版。CAD、刺绣仅打包，PDF 表格识别/OCR 未接入。
- 确切安装器构建与 Windows 同包验收 15/15，通过 .49→.50 实装升级、三档实际拖拽、实际办公有/无引擎、媒体新输出及 Chrome/Edge/Calc 验证；来源核验未知0、本地 ClamAV 4635 文件0检出。 [完整验收与安全说明](docs/releases/v3.0.50-candidate.md)；未签名、旧单 EXE 自动更新保持 v3.0.38。

## [v3.0.49](https://github.com/YNZYF/clipmini/releases/tag/v3.0.49) · 完整手动安装版

- 重新学习 Filee 原生拖放与环形工具栏；统一实际窗口鼠标、扇区绘制及选择几何，修复高缩放与边缘错位、重复拖拽时进度遮挡原文件。
- 首页简化为拖入或选择文件后直接环形转换，近期结果一步打开；保留 53 项操作、三栏自定义、正背翻页、外圈预设、按源目录保存和普通文件复制。
- 独立 Windows 12/12 全绿，三个缩放值共 60 项真实 Explorer 拖放场景及 60 项离线引擎输出通过，实际 v3.0.48 至 v3.0.49 迁移保留旧资料；确切安装包来源及安全验收见[本版验收与安全说明](docs/releases/v3.0.49-candidate.md)；未签名、真实飞书和物理双屏混 DPI 尚未验证。
- GitHub 与 Cloudflare 版本化完整包；旧单 EXE 自动更新保持 v3.0.38。

## [v3.0.48](https://github.com/YNZYF/clipmini/releases/tag/v3.0.48) · 完整手动安装版

- 原生 Unicode 剪贴板写入，短暂锁占用有限重试；精确目标焦点和剪贴板序列校验，禁止误贴或隐式覆盖外部新复制。
- 全局大数据列表、全文搜索、SQLite 持久保存、后台备份、截图预览、同步合并及转换完成落盘优化。
- 迷你速记铅字印面及极端长文排版优化，主窗机械翻牌、动物浮标分组、既有动效、操作逻辑和数据兼容保持。
- Windows 独立源码 10/10、确切安装包验收及本地 ClamAV 检查通过；真实飞书在线表格未实测，旧版 360 告警仍无官方结论，本版未签名。详见[验收与安全说明](docs/releases/v3.0.48-candidate.md)。
- GitHub 正式完整包与 Cloudflare 版本化下载同步；旧单 EXE 自动更新保留 v3.0.38，不把 v3.0.48 错标成兼容旧更新器的 Latest。

## [v3.0.45](docs/unified-controls.md) · 体验候选，未正式发布

- 主窗与迷你速记各内容条目统一六点按钮：单击展开、长按排序、左滑仅在按钮上触发，右键保留；操作条与内容实际等宽。
- 低频工具统一文字入口、删除移入对应操作条，保留复制、打开、编辑、桌面拖放及直接粘贴。
- 保留八种原生参考动效，将火花及周界光泽改为原生 GPU 解析着色、仅保持可见动画，并减少列表拖动与主题过渡的多余计算。

## [v3.0.44](docs/motion-references.md) · 体验候选，未正式发布

- 八项明确演示：真实应用底图可见折射、共享弹簧滑动胶囊、连续进位数字轮、抬升与让位、果冻开关及菜单、点击散射、周界流光、环形光泽路径。
- 不增加网页或动效运行时；保留原数据与功能、减少动效和安全设置。

## [v3.0.43](docs/motion-system.md) · 体验候选，未正式发布

- 统一曲线与视觉反馈，迷你速记原位展开、反向与点击保持稳定，不改变输入和鼠标命中区域。
- 拖拽排序稳定让位，环形菜单预设支持直接拖动扇区排序及键盘调整；缩放和转换进度数字滚动。
- 原生液态玻璃边缘高光、折射采样、环形菜单视觉更新；限量物理像素缓冲及系统减少动效。
- 不引入网页运行时或新的第三方动效依赖；完整保留旧数据、转换引擎和剪贴板逻辑。

## [v3.0.42](https://github.com/YNZYF/clipmini/releases/tag/v3.0.42)

- 卡片左滑仅由独立操作把手触发，正文可正常选择文本；右键打开相同主题操作区，保留排序和安全删除。
- 主窗各内容版块、迷你速记与独立页面支持 Ctrl+滚轮独立缩放，比例本机持久化；普通滚轮仍滚动。
- 延续 v3.0.41 完整转换重做及网页表格标准粘贴修复。

## [v3.0.41](docs/format-conversion.md) · 体验候选，未正式发布

- 与主界面统一的格式能力目录、类别、参数及任务中心，未选文件时也可浏览全部 53 项操作。
- 新增同格式图片优化、APNG/TGA/PPM/QOI、TSV/JSONL、TAR.GZ 与字幕互转；保留原先一期全部功能。
- 参考 Filee 真实交互独立实现直接透明 OLE 探测、正背面、扇区外圈预设、原地进度与剪贴板点击环。
- 导航使用同款图标及排序，设置触发键文案动态同步；三栏正/背面可视布局、可增删替换扇区、自定义分组/直接预设及实时实环预览。环形快速输出默认每个源目录，与工作台设置独立。隐藏设置不限制工作台，保留右键、兼容性说明和无覆盖处理。

## [v3.0.40](https://github.com/YNZYF/clipmini/releases/tag/v3.0.40)

- 新增本地离线格式转换第一期完整版，同时修复剪贴板悬浮板点击直贴表格单元格。
- 支持资源管理器环形拖拽、右键菜单、转换面板、剪贴板联动、预设与批量取消。
- 支持图片、PDF、文本、数据、音视频、压缩包转换，HEIC 只读、RAR 仅解压。
- 本版须完整安装或完整解压，不采用旧单 EXE 自动更新。

## [v3.0.38](https://github.com/YNZYF/clipmini/releases/tag/v3.0.38)

- 主窗和迷你速记支持自由排布与拖动排序，卡片位置分别保存在本机。拖动待办右侧六点即可调整顺序，左滑或右键可将待办贴到桌面。

## [v3.0.37](https://github.com/YNZYF/clipmini/releases/tag/v3.0.37)

- 轻延 v3.0.37 支持拖动调整主窗和速记导航顺序，优化左滑操作与剪贴板布局，新增番茄专注循环、每日目标和七日统计。

## [v3.0.36](https://github.com/YNZYF/clipmini/releases/tag/v3.0.36)

- 今日记录与迷你速记支持长按正文拖动排序，待办、剪贴板及笔记卡片同步跟随和让位动效，移除排序手柄。

## [v3.0.35](https://github.com/YNZYF/clipmini/releases/tag/v3.0.35)

- 今日记录和迷你速记支持整行左滑，拖动排序时整条记录跟随鼠标，相邻记录平滑让位。

## [v3.0.34](https://github.com/YNZYF/clipmini/releases/tag/v3.0.34)

- 今日记录、待办、剪贴板和笔记卡片支持左滑操作与拖动排序，主窗与迷你速记共用操作方式。

## [v3.0.33](https://github.com/YNZYF/clipmini/releases/tag/v3.0.33)

- 今日记录和迷你速记可独立调整记录间距与记录内行距，分别显示或隐藏序号、分隔线，支持实时预览。

## [v3.0.32](https://github.com/YNZYF/clipmini/releases/tag/v3.0.32)

- 设置改为折叠分类，优化窄窗和迷你速记的记录间距、序号与导航，保留独立字号和行距预览。

## [v3.0.31](https://github.com/YNZYF/clipmini/releases/tag/v3.0.31)

- 设置新增记录排版，今日记录与迷你速记可分别调整字号和行距，支持实时预览、自动保存和独立恢复默认值。

## [v3.0.30](https://github.com/YNZYF/clipmini/releases/tag/v3.0.30)

- 备忘录拖图时实时重排正文，支持多图环绕。今日记录增加行距，迷你速记改用分段导航，精简侧栏底部工具。

## [v3.0.29](https://github.com/YNZYF/clipmini/releases/tag/v3.0.29)

- 备忘录支持逐行双侧绕图，统一主窗和迷你待办卡片，新增两条不透明度滑杆，精简常用工具栏并同步迷你速记背景动效。

## [v3.0.28](https://github.com/YNZYF/clipmini/releases/tag/v3.0.28)

- 备忘录支持图片自由拖动、文字环绕与叠放，新增彩色卡片首页和独立编辑页。灵机一动可选卡片颜色，迷你速记加入备忘录，日程改为竖向时间线，优化按钮样式。

## [v3.0.27](https://github.com/YNZYF/clipmini/releases/tag/v3.0.27)

- 备忘录可直接粘贴图片、拖动调整大小和位置。灵机一动新增多彩小卡片，可直接删除或拖入备忘录。

## [v3.0.26](https://github.com/YNZYF/clipmini/releases/tag/v3.0.26)

- 灵机一动改为卡片视图，快捷键直接收集选区，支持图片缩略图和双击打开文件。备忘录支持所见即所得编辑，修复输入和关闭问题。

## [v3.0.25](https://github.com/YNZYF/clipmini/releases/tag/v3.0.25)

- 新增灵机一动和备忘录，工作报表移入今日记录，主题增至五套。选中内容按 Ctrl+Alt+I 收集，可自定义快捷键。灵感和备忘录仅存本机，文件保留原路径。

## [v3.0.24](https://github.com/YNZYF/clipmini/releases/tag/v3.0.24)

- 优化桌面分区、文字贴签并恢复柔和静态壁纸。桌面分区显示原生图标，双击打开，拖拽排序，三档透明度。贴签关闭保留内容，独立删除与二次确认。恢复 v3.0.22 壁纸表现。

## [v3.0.23](https://github.com/YNZYF/clipmini/releases/tag/v3.0.23)

- 新增桌面分区、贴签编辑收藏、截图原位输入、可拖动工具栏、提取文字和 AI 识图。优化待办、回顾、搜索与静态壁纸，关闭主窗收回贴边浮标。

## [v3.0.22](https://github.com/YNZYF/clipmini/releases/tag/v3.0.22)

- 截图快捷键支持自定义，桌面贴签全面优化，新增贴签搜索、分类、单独隐藏与一键收纳。快捷键冲突检测与失败回滚；文字、图片和待办贴签适配深浅主题；保留20个贴签上限、原有数据与设置。

## [v3.0.21](https://github.com/YNZYF/clipmini/releases/tag/v3.0.21)

- 新增截图（Ctrl+Alt+S）、框选、画笔、箭头、马赛克、文字标注及复制保存；剪贴板、截图、待办可钉在桌面，最多20个，支持待办联动、置顶、缩放、重启恢复及本机迁移。

## [v3.0.20](https://github.com/YNZYF/clipmini/releases/tag/v3.0.20)

- 贴边浮标新增 75%–200% 大小调节，支持实时预览、自动保存与恢复默认大小。九款动态浮标及经典文字均可缩放，保留表情动效，并适配四个贴边方向。

## [v3.0.19](https://github.com/YNZYF/clipmini/releases/tag/v3.0.19)

- 修复通过快捷键或点击浮标打开迷你速记时窗口可能立即收起的问题。新增熊猫、青蛙、企鹅、小幽灵和蜜桃，九款贴边浮标支持眨眼和悬停回弹，可在设置中切换形象或开启减少动效。

## [v3.0.18](https://github.com/YNZYF/clipmini/releases/tag/v3.0.18)

- 迷你速记新增微笑云、小橘猫、桃桃兔和眨眼星四款贴边浮标，可在设置中预览和切换。安装向导支持选择离线版、本机版和同步版，默认本机版。

## [v3.0.17](https://github.com/YNZYF/clipmini/releases/tag/v3.0.17)

- 按 Windows 账户加密保存 API 配置。新增离线版、本机版和同步版，升级后默认本机版，需确认才恢复同步。设置支持 Cloudflare 手动下载，主窗按钮移至右上角。

## [v3.0.16](https://github.com/YNZYF/clipmini/releases/tag/v3.0.16)

- 安装向导默认保留数据升级，支持旧版识别、自定义迁移、自动备份和失败回滚。安装版请下载 Setup.exe，软件内更新保留现有目录。

## [v3.0.15](https://github.com/YNZYF/clipmini/releases/tag/v3.0.15)

- 程序、任务栏和托盘统一采用白底冰川蓝图标。主窗在前台时，再按唤起快捷键可保存并收起到贴边图标。

## [v3.0.14](https://github.com/YNZYF/clipmini/releases/tag/v3.0.14)

- 产品更名为轻延，下载文件名包含版本号。Alt+V 剪贴板采用紧凑布局，迷你速记支持弹性开合和连续按键反向过渡。

## [v3.0.13](https://github.com/YNZYF/clipmini/releases/tag/v3.0.13)

- 剪贴板历史记录改用紧凑按钮和收藏星标，置顶操作保持对齐。
- 长链接分行显示域名与路径，复制时保留完整内容。

## [v3.0.12](https://github.com/YNZYF/clipmini/releases/tag/v3.0.12)

- 优化主窗、迷你速记与剪贴板的圆角抗锯齿，去掉悬浮窗内侧的矩形白边和贴边图标的矩形底层。
- 调整提醒、快捷指令、截图工具栏和独立窗口的边缘。玻璃底色改为单层半透明绘制，保留可选的真实桌面折射。

## [v3.0.11](https://github.com/YNZYF/clipmini/releases/tag/v3.0.11)

- 新增八种动态背景和剪贴板表格兼容模式，改进快捷键唤起后的直接粘贴。
- 在表格中单击单元格，按 Alt+V，首次点亮「表格」后点选文字。该模式会记住选择，使用 Shift+Insert 单次粘贴。
- 在设置的主窗背景中选择磁流体尖峰、雨打玻璃、星尘漩涡、沙丘流纹、熔岩灯、油膜虹彩、深海荧光或蜂蜜琥珀。支持强弱调节和失焦暂停。

## [v3.0.10](https://github.com/YNZYF/clipmini/releases/tag/v3.0.10)

- 新增青花与敦煌双主题、动态液态背景，优化迷你速记拖动与切页反馈，改进在线表格一键粘贴和悬浮窗圆角。

## [v3.0.9](https://github.com/YNZYF/clipmini/releases/tag/v3.0.9)

- 修正悬浮窗圆角外的矩形底色，优化迷你速记拖动与松手定位，移除页面切换位移并加快按钮反馈。

## [v3.0.8](https://github.com/YNZYF/clipmini/releases/tag/v3.0.8)

- 优化迷你速记快捷键开合，移开鼠标可立即收起或自定义延时，为主窗口、迷你速记、剪贴板悬浮窗及独立页面增加原生圆角。

## [v3.0.7](https://github.com/YNZYF/clipmini/releases/tag/v3.0.7)

- 加入灵动岛式悬浮窗、待办完成动画、快捷指令渐入、剪贴板反馈与拼接拖拽排序，优化液态开关和 Windows 玻璃效果。

## [v3.0.6](https://github.com/YNZYF/clipmini/releases/tag/v3.0.6)

- 全局按钮增加底色，剪贴板操作按用途分色，修复迷你速记菜单仅显示长条的问题。

## [v3.0.5](https://github.com/YNZYF/clipmini/releases/tag/v3.0.5)

- 新增独立剪贴板悬浮板，支持快捷唤醒、点击粘贴、多条拼接和置顶。
- 记忆窗格分别收藏文字和图片，独立于历史清理规则。
- 悬浮板与迷你速记可调整大小。记录增加行侧标记，复制时不携带界面装饰。
- 支持自定义背景和动态液态背景。

## [v3.0.4](https://github.com/YNZYF/clipmini/releases/tag/v3.0.4)

- 自动更新支持分段下载、逐段校验和断点续传。

[浏览更早的正式版](https://github.com/YNZYF/clipmini/releases) · [查看 2.x 源码](https://github.com/YNZYF/clipmini/tree/archive/legacy-2.x)
