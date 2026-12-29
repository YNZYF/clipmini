# 轻延 v3.0.44 · 八个实效参考（原生独立实现）

本次并非只调整动画时长。目标是让参考组件的实际行为出现在日常使用入口中。轻延为 PySide6 / Qt Quick；未导入 React、浏览器或八库本身的代码、资源或运行时。各站点作品作为行为与视觉参照，不声称不同 UI/渲染器逐像素相同。

| 参考（官方演示） | 明确可见目标 | 轻延的真实入口与实现 | 验收 |
|---|---|---|---|
| [Liquid Glass React](https://github.com/rdev/liquid-glass-react) | 背景弯折、边缘色散、跟随光泽 | 主窗玻璃导航调用实际应用背景 ShaderEffectSource；分析圆角曲面、双边界折射、RGB偏移、光影；浮窗真实桌面折射仍需原隐私开关 | 合成带条纹壁纸对比强度、原生着色器与像素差；背景内容变化实际可见 |
| [Motion — Layout](https://motion.dev/docs/react-layout-animations) | 一个共享选中元素在旧位置和新位置间物理弹簧移动 | 主窗/速记导航共用动态玻璃胶囊，SpringAnimation 携带反向变化，不移动文字输入命中区域 | 点击实际模块后立即切页；记录胶囊中间位置、超调、回稳 |
| [NumberFlow](https://number-flow.barvian.me/) | 趋势正确的逐位连续滚轮、边沿淡出、快速调整不跳断 | 今日记录字数、Ctrl+滚轮缩放、转换百分比 | 90→100时 9→0 向上滚动，捕获实际分数位置，末态和辅助功能值准确 |
| [dnd kit — Sortable](https://dndkit.com/concepts/sortable/) | 被拖项脱离视觉层抬升、目标占位、相邻条目弹簧让位 | 主窗/速记导航直接拖拽，反馈与真实数据排序独立 | 按下、拖过多个槽位、让位中间位置、释放实际持久化，Escape取消 |
| [Animate UI Switch](https://animate-ui.com/docs/primitives/base/switch)、[Dropdown](https://animate-ui.com/docs/primitives/radix-ui/dropdown-menu) | 弹性拇指、滑动共享高亮、菜单进入逐行错开 | 实际设置开关跨中间变宽/压扁；下拉选择、右键更多菜单；视觉进场不推迟操作 | 点实际开关并确认真实设置，键盘下拉选择；录制中间形态 |
| [React Bits — Click Spark](https://reactbits.dev/animations/click-spark) | 真实按下点向外飞散短火花线 | 主按钮、真实复制反馈，短生命周期的 Canvas 仅在手势发生分配；主题色跟随，不挡输入 | 点击真实格式转换任务按钮，录制火花并验证输出与源文件 |
| [Magic UI — Shimmer Button](https://magicui.design/docs/components/shimmer-button) | 光束沿完整圆角周界运行 | 重点按钮 hover、主窗选中胶囊，圆角弧长参数化的移动反光 | 悬停实际开始转换按钮，逐帧采集且离开/结束不常驻 |
| [Bézier Easing](https://github.com/gre/bezier-easing) | 明确曲线控制速度，进场/离场与快速重定向 | 内容页可感知的透明度和标题入场、环形菜单光泽转移、迷你速记折叠 | 真环随多次指向重定向，记录角度变化；保留命中几何、键盘和原有拖入行为 |

维护：系统减少动态效果优先于 app 设置。在隐藏状态停止动画/按需释放临时绘制，桌面折射保存与上传行为不变，Qt 软件渲染自动回退；实际物理多屏和真实飞书现场仍需确认，不将模拟夹具等同真实办公数据。正式 v3.0.40 与旧版自动更新频道保持不变。所有验证仅用合成资料。

复验：重点按钮不预建 Loader，触发时分享同一个惰性 QML 工厂且完成即销毁实际特效；字数滚轮仅编辑时短暂创建，其他时刻用常驻静态文字。开关保留果冻形变与状态图标，不常驻多余渐变层。
