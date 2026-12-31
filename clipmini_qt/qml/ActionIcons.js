.pragma library

// One visual language, while keeping semantic labels as the source of truth.
var symbols={"+":"add","＋":"add","×":"close","‹":"back","›":"next","←":"back","→":"next","↑":"up","↓":"down","…":"more","⋯":"more","−":"minus","↗":"pin","↻":"refresh","⠿":"grip","⌄":"down","✕":"close","⏸":"pause","▶":"play","✓":"save"}
var explicit={clip:"clip",chat:"ai",check:"check",search:"search",history:"restore",report:"report",settings:"settings",note:"record",review:"review",idea:"idea",memo:"memo",convert:"convert"}
var exact={
 "新增":"add","添加":"add","新建":"add","更多":"more","工具":"more","系统":"window","详情":"open",
 "记录":"record","今日记录":"record","待办事项":"check","今时今日":"review","每日回顾":"review","灵机一动":"idea","备忘录":"memo","历史记录":"restore","记忆窗格":"clip","常用语":"clip",
 "日历":"calendar","周":"calendar","月":"calendar","今天":"calendar","明天":"calendar","月历":"calendar",
 "查找":"search","搜索":"search","快捷指令":"search","指令":"search","报表":"report","看板":"report","用量":"report",
 "AI":"ai","编辑":"edit","修改":"edit","返回":"back","刷新":"refresh","重置":"refresh","撤回":"restore","撤销":"restore",
 "复制":"copy","恢复":"restore","置顶":"pin","钉到桌面":"pin","删除":"remove","排序":"grip","向前":"up","向后":"down","向上移动":"up","向下移动":"down",
 "剪贴板":"clip","粘贴":"paste","转换":"convert","格式转换":"convert","全部格式":"convert","全部参数":"settings","设置":"settings","保存":"save","确定":"save",
 "确认":"save","应用":"save","完成":"save","关闭":"close","取消":"close","收起":"close","暂停":"pause","继续":"play",
 "截图":"image","图片":"image","附件":"attach","标签":"tag","收藏":"star","多选":"check","全选":"check",
 "打开":"open","预览":"open","选择":"select","插入":"add","选择文件":"open","文件夹":"open","选择目录":"open",
 "选区":"select","矩形":"rect","圆形":"ellipse","箭头":"arrow","画笔":"pen","马赛克":"mosaic","文字":"text","提字":"text",
 "重选":"select","标题":"text","加粗":"text","列表":"record","引用":"record","代码":"text","Aa":"text","深色":"moon","浅色":"sun"
}
var phrases=[
 ["确认删除",""],["永久删除","remove"],["取消","close"],["恢复副本","restore"],["恢复默认","refresh"],
 ["设提醒","clock"],["提醒","clock"],["番茄","clock"],["计时","clock"],["暂停","pause"],["继续","play"],
 ["复制","copy"],["粘贴","paste"],["转待办","convert"],["转记录","convert"],["转笔记","convert"],["转换","convert"],
 ["报告","report"],["报表","report"],["统计","report"],["用量","report"],
 ["星座","star"],["农历","calendar"],["黄历","calendar"],["AI","ai"],["问答","ai"],["模型","ai"],["翻译","ai"],["译中文","ai"],["译为中文","ai"],["西语","ai"],["提示词","ai"],["再加工","ai"],
 ["删除","remove"],["清空","remove"],["移除","remove"],["放弃","remove"],
 ["置顶","pin"],["钉到","pin"],["贴桌面","pin"],["贴签","pin"],["固定","pin"],
 ["恢复","restore"],["历史","restore"],["版本","restore"],["撤回","restore"],["撤销","restore"],
 ["保存","save"],["确认","save"],["完成","save"],["确定","save"],["应用","save"],
 ["刷新","refresh"],["重新检测","refresh"],["同步","refresh"],["重试","refresh"],["重置","refresh"],
 ["设置","settings"],["参数","settings"],["配置","settings"],["检测","refresh"],
 ["快捷指令","search"],["查找","search"],["搜索","search"],["检索","search"],["筛选","search"],
 ["添加附件","attach"],["附件","attach"],["标签","tag"],["收藏","star"],
 ["剪贴板","clip"],["图片","image"],["截图","image"],["提取文字","text"],["文字识别","text"],["图片识别","image"],["标注","edit"],
 ["编辑","edit"],["更改","edit"],["改名","edit"],["修改","edit"],["选择目录","open"],["打开","open"],["预览","open"],["查看","open"],
 ["选择文件","open"],["文件夹","open"],["目录","open"],["选择程序","open"],["官网","open"],["官方发布","open"],
 ["导出","download"],["下载","download"],["另存","download"],["导入","upload"],["上传","upload"],
 ["新增","add"],["添加","add"],["追加","add"],["创建","add"],["新建","add"],["插入","add"],["排序","grip"],["排列","grip"],
 ["返回","back"],["‹","back"],["›","next"],["更多","more"],["工具","more"],["操作","more"],["管理","more"],
 ["关闭","close"],["收起","close"],["退出","close"],["折叠","close"],["展开","down"],
 ["加密","lock"],["密码","lock"],["快捷键","key"],["键盘","key"],["空间","space"],["窗口","window"],["日历","calendar"],["日期","calendar"],
 ["多选","check"],["全选","check"],["选中","check"],["选择","select"],["清除","remove"]
]
function symbol(t){return !!symbols[String(t||"").trim()]}
function kindFor(t,g,destructive){
 t=String(t||"").trim()
 if(!t)return g&&explicit[g]||""
 // Never hide the explicit second destructive confirmation behind a trash icon.
 if(t==="确认删除")return ""
 if(destructive)return "remove"
 if(g&&explicit[g])return explicit[g]
 if(symbols[t])return symbols[t]
 if(exact[t])return exact[t]
 if(/^\d{4}-\d{2}-\d{2}/.test(t))return "calendar"
 if(/^[+＋]\s*/.test(t))return "add"
 for(var i=0;i<phrases.length;i++)if(t.indexOf(phrases[i][0])>=0)return phrases[i][1]
 // Numeric/time presets, theme swatches and format selectors are already
 // self-explanatory labels, not anonymous pictograms.
 return ""
}
function sectionKind(t){
 return ({"格式转换":"convert","记录排版":"layout","键盘快捷键":"key","主题与背景":"theme","浮标与透明度":"star",
 "窗口与停靠":"window","隐私与同步":"lock","剪贴板与提醒":"clip","AI 与翻译":"ai","备份与更新":"cloud",
 "高级设置":"settings","工作模式":"settings","桌面与贴签":"pin"})[t]||"settings"
}
