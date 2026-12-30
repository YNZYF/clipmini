# 环形转换体验修复（v3.0.48 后续源码验收，不发布）

参考 [Filee 的确切公开源码 671d519](https://github.com/KnifeLemon/Filee/tree/671d5198494758aca3a8f6aef5afd86541afb247)，项目 MIT；轻延仍使用原 PySide6/QML 架构和自己的主题、转换引擎，未复制其 C# 实现或设计资产。

## 实际读到的交互机制

- [README 和真实中文演示、首页、配置截图](https://github.com/KnifeLemon/Filee/tree/671d5198494758aca3a8f6aef5afd86541afb247/docs/media)：首页以拖入文件和最近结果为主，详细预设/引擎设置另置；每个输入类型独立配置、正背面翻转、拖入目标即转、释放后就地进度。
- [RadialWindow](https://github.com/KnifeLemon/Filee/blob/671d5198494758aca3a8f6aef5afd86541afb247/src/Filee.App/Views/RadialWindow.axaml.cs)：真实 OLE DragOver 和 Drop 针对同一个实际 Donut 控件取相对坐标，再调用相同 HitTest，绝不返回 MOVE。
- [DonutGeometry 与测试](https://github.com/KnifeLemon/Filee/blob/671d5198494758aca3a8f6aef5afd86541afb247/src/Filee.App/Controls/DonutGeometry.cs)：12点起顺时针等分，同一数学半径/角度用于显示和命中；扇区数量变化、完整圆周和跨 0° 的外圈都做测试。
- [DonutMenu.Groups](https://github.com/KnifeLemon/Filee/blob/671d5198494758aca3a8f6aef5afd86541afb247/src/Filee.App/Controls/DonutMenu.Groups.cs)：短停留或明确向外移动展开；跨邻居外半环和间隙时保留已开分组，回中心/远离才收起；释放时只执行有效目标。
- [RadialController](https://github.com/KnifeLemon/Filee/blob/671d5198494758aca3a8f6aef5afd86541afb247/src/Filee.App/Services/RadialController.cs) 的 PlaceAndShow：选实际光标屏幕，按其缩放和工作区夹取窗口，避免激活破坏 Explorer 正在进行的拖放。

## 轻延原来为何错位、难用

旧配置图固定6或8个扇区，实际只显示可执行项的个数（2项时真实角度相隔180°，配置的第二项却在45°或60°）。外圈移动到邻扇区直接回收/打开别的组；描画与 hit 采用不同半径和边界，导致空隙也能选。旧初始拖拽窗口仅夹位置、未先选择对应 Qt 屏幕；QML OLE 局部位置与全局鼠标位置的混用和不同阈值可能使高缩放或边缘事件不一致。后两点需用真实 Windows OLE 验证，不把推断当现场确认。

本轮用轻延自己的统一几何 JS 模块，角度/半径/标签中心/页面、实际外圈/预览及点击拖放命中共享；分隔与间隙不能误选，边缘刚打开不自动发起转换，用户移动后才选择；外圈卡在真实选择路线中，释放不临时展开尚不可见的分组。原生 OLE 查询真实光标并通过 Qt 窗口的 mapFromGlobal 转为逻辑坐标，屏幕绑定在窗口显示前，保留普通 Explorer Ctrl 拖复制、松修饰键或Esc取消。预设数量增加时外圈实际变宽而非挤在固定小角度。

默认高频格式前置；自定义位置/已有 order、pinned、预设、组全部保留。首页默认“拖入 → 环形选择 → 生成”加最近结果，保留“全部格式 53”高级工作台及既有独立设置/参数。实际配置按槽位数量布置，明确点选添加/替换及拖动排序，避免空槽角度和实际菜单不一致。所有源目录/冲突/保护与本机离线转换约束不变。

验收只在隔离分支用合成数据：真实 Explorer OLE、Windows 原生窗口物理边界，多 Qt 缩放100/125/150、方向选择、外圈/翻页/取消、复制与多文件；混合屏幕负坐标等逻辑模拟不冒充真实双屏硬件验收。保留全回归。未制作、推送安装包或自动更新。
