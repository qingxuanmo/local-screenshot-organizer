# -*- coding: utf-8 -*-
"""分类器模块 - 基于词库的自动分类"""

CATEGORY_RULES = {
    "Study": [
        "实验", "课程", "作业", "考试", "老师", "课件", "ppt",
        "学习", "课本", "教材", "笔记", "复习", "预习", "学期",
        "板书", "讲义", "习题", "教学", "授课", "专业"
    ],
    "Code": [
        "python", "java", "c语言", "class", "def", "for", "while",
        "import", "function", "return", "print", "int ", "void",
        "代码", "编程", "算法", "调试", "bug", "debug", "error",
        "github", "git", "sql", "html", "css", "javascript"
    ],
    "Notice": [
        "截止", "提交", "通知", "ddl", "会议", "提醒", "紧急",
        "重要", "注意", "务必", "deadline", "公告", "要求",
        "材料", "报名", "申请", "提交时间", "截止时间", "截止日期",
        "比赛", "活动", "参赛", "评审", "答辩"
    ],
    "Chat": [
        "微信", "聊天", "消息", "群聊", "好友", "语音", "视频通话",
        "朋友圈", "发送", "回复", "转发", "@所有人", "收到", "好的"
    ]
}

# 提升通知判断权重的高权重词（出现即+3分）
NOTICE_HIGH_WEIGHT = [
    "截止", "ddl", "deadline", "截止时间", "截止日期",
    "务必", "紧急", "@所有人", "提交时间"
]


class Classifier:
    """截图内容自动分类器 - 评分制：匹配关键词最多的类别胜出"""

    # 同分时的优先级：Notice最重要（截止日期紧急），Other最低
    PRIORITY = {"Notice": 4, "Code": 3, "Study": 2, "Chat": 1}

    def classify(self, text):
        """
        根据OCR文本内容进行自动分类
        使用评分机制：统计每个类别匹配的关键词数量，
        匹配数最多的类别优先级最高；同分时按PRIORITY优先级决定

        特殊规则：
        - 如果文本同时含有Chat关键词+Notice高权重词，
          则Notice得分额外+3，使得聊天截图里的通知被正确归入Notice

        Args:
            text: OCR识别出的文本
        Returns:
            分类名称 (Study/Code/Notice/Chat/Other)
        """
        text_lower = text.lower()

        # 统计每个类别的匹配得分
        scores = {}
        for category, keywords in CATEGORY_RULES.items():
            score = 0
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    score += 1
            if score > 0:
                scores[category] = score

        # 特殊规则：聊天截图里含高权重通知词时，提升 Notice 得分
        notice_boost = sum(
            3 for kw in NOTICE_HIGH_WEIGHT if kw.lower() in text_lower
        )
        if notice_boost > 0:
            scores["Notice"] = scores.get("Notice", 0) + notice_boost

        if not scores:
            return "Other"

        # 返回得分最高的类别；同分时按优先级
        max_score = max(scores.values())
        candidates = [cat for cat, s in scores.items() if s == max_score]
        if len(candidates) == 1:
            return candidates[0]
        # 同分时按PRIORITY优先级选择
        candidates.sort(key=lambda c: self.PRIORITY.get(c, 0), reverse=True)
        return candidates[0]
