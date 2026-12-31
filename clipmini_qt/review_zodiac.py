"""Original offline astrology-themed reflection prompts, for entertainment only.

The approximate common tropical date boundaries are a convention, not an
ephemeris, a birth-chart calculation, or a scientific prediction. No identity,
birth date, network request, scoring or medical/financial advice is involved.
"""
from datetime import date
from hashlib import sha256

# Ordered by conventional calendar boundary (MMDD). Capricorn wraps the year.
SIGNS = (
    (120,"水瓶座","♒","1/20–2/18",("换个视角","留一点空白","连接新想法"),("试着换一种顺序安排手边的小事。","写下三个不必立刻完成的小点子。","给一个熟悉的习惯增加一点新鲜感。")),
    (219,"双鱼座","♓","2/19–3/20",("安静的灵感","温柔地记录","给想象留白"),("记录今天的一小段感受。","找一件让你放松的小事，慢一点完成。","用一句话留住今天最喜欢的瞬间。")),
    (321,"白羊座","♈","3/21–4/19",("小小开端","勇气与节奏","清爽地开始"),("把想做的事拆成一个能马上动手的小步骤。","动手之前先写一句明确的目标。","挑一件简单的小事开始，不必追求完美。")),
    (420,"金牛座","♉","4/20–5/20",("专注眼前","稳定的节奏","整理与质感"),("整理手边的空间或一段文字。","给原本熟悉的日常留出一点余裕。","把今天完成的一件小事好好记下来。")),
    (521,"双子座","♊","5/21–6/20",("好奇心散步","把想法连线","轻松表达"),("把两个不相关的小想法写在一起。","用一句话总结刚刚学到的新东西。","试着把复杂的一件事说得更简单。")),
    (621,"巨蟹座","♋","6/21–7/22",("留住温暖","照顾自己的节奏","熟悉的角落"),("记录今天让你觉得踏实的一件事。","给自己的清单留出一个小小的休息格。","挑一张喜欢的照片，写下一句记忆。")),
    (723,"狮子座","♌","7/23–8/22",("让小事发光","坦率表达","创作一刻"),("为自己的一个小进展写一句鼓励。","用喜欢的颜色装饰今天的记录。","完成一件能让自己满意的轻松创作。")),
    (823,"处女座","♍","8/23–9/22",("井然的片刻","细节与留白","轻量整理"),("删去清单里一个已经不必要的重复步骤。","给零散的笔记加一个清楚的小标题。","留意今天一处做得刚刚好的细节。")),
    (923,"天秤座","♎","9/23–10/22",("轻盈的平衡","和谐的配色","给选择空间"),("为一天的安排留一处没有任务的空白。","在两个普通选项间写下各自的小优点。","整理好一块你喜欢的视觉空间。")),
    (1023,"天蝎座","♏","10/23–11/21",("深入一层","静静觉察","不急着定论"),("写下一个值得慢慢想清楚的问题。","把散乱的想法聚成一个主题。","给一段未完的记录补上自己的感受。")),
    (1122,"射手座","♐","11/22–12/21",("探索一小步","新的风景","保持好奇"),("记下一个想了解但不必今天完成的话题。","换一个角度观察熟悉的环境。","尝试一件轻松的新体验并留下记录。")),
    (1222,"摩羯座","♑","12/22–1/19",("小步积累","清晰的框架","稳稳推进"),("给一项正在做的事情标记一个小里程碑。","把下一步写得具体而轻松。","回顾一个已经完成的细小进展。")),
)
SIGN_NAMES = tuple(row[1] for row in SIGNS)
REFLECTIONS=("今天想记住的一个细节是什么？","有什么事可以做得更简单？","给自己留一句怎样的提醒？","什么小瞬间让日常有趣起来？","今天哪个小进展值得记录？","如果给今天起个标题，会是什么？")

def read_zodiac(day, selected=""):
    d=date.fromisoformat(day) if isinstance(day,str) else day
    k=d.month*100+d.day
    season=next((row for row in reversed(SIGNS) if k>=row[0]),SIGNS[-1])
    sign=next((row for row in SIGNS if row[1]==selected),season)
    # Deterministic and offline: changing dates/signs changes the combination;
    # revisiting the same day doesn't roll a new pseudo-prediction.
    h=sha256(f"{d.isoformat()}|{sign[1]}|qingyan-reflection-v1".encode()).digest()
    j=h[0]%len(sign[4]);m=h[1]%len(sign[5])
    return {"day":d.isoformat(),"season":season[1],"season_range":season[3],
            "sign":sign[1],"symbol":sign[2],"range":sign[3],"title":sign[4][j],
            "text":sign[5][m],"prompt":REFLECTIONS[h[2]%len(REFLECTIONS)],
            "selected":sign[1] if selected in SIGN_NAMES else "",
            "choices":["日期对应星座",*SIGN_NAMES],
            "disclaimer":"原创星座主题随笔，仅供娱乐与自我反思，不是科学预测。"}
