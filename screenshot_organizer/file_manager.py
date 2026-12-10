# -*- coding: utf-8 -*-
"""文件管理模块 - 自动命名和归档"""

import os
import re
import shutil
from collections import Counter

# 常见专业词库（高优先级，出现即优先用于命名）
DOMAIN_KEYWORDS = {
    # 计算机/编程
    "数据结构", "算法", "操作系统", "计算机网络", "数据库", "软件工程",
    "编译原理", "计算机组成", "人工智能", "机器学习", "深度学习",
    "面向对象", "设计模式", "哈夫曼", "二叉树", "链表", "栈", "队列",
    "排序", "查找", "图论", "动态规划", "递归", "分治",
    # 数学
    "高等数学", "线性代数", "概率论", "微积分", "离散数学",
    # 通用学术
    "实验", "实验报告", "课程设计", "毕业设计", "论文", "答辩",
    "期末", "期中", "考试", "复习", "讲义", "课件",
    # 通知类
    "创新大赛", "比赛", "竞赛", "奖学金", "社会实践",
}

# 常见有意义的短语模式（用于从OCR文本中提取标题/主题）
MEANINGFUL_PATTERNS = [
    r"【[^】]{2,15}】",           # 【xxx】 标题
    r"\[[^\]]{2,15}\]",          # [xxx] 标签
    r"(?:\[?紧急|重要)?[通知]{1,2}[】\]?\s*[：:\s]*(.{2,20})",  # [紧急]通知：xxx
    r"(?:关于|关于开展)[^，。]{2,15}(?:的|工作)",     # 关于xxx的工作
    r"(.{2,10})(?:报告|作业|设计|实验)(?:提交|截止|提醒)?",  # xxx报告/作业
    r"(.{2,12})(?:课|课程|考试|作业)(?:要求|五|四|三|二|一)?",  # xxx课程/考试
    r"(?:请|麻烦|麻烦大家).{2,25}(?:前|之前|前提交)",    # 请xxx前...
    r"@所有人\s*(.{5,20})",        # @所有人 xxx
    r"(.{3,15})(?:报名|提交|截止|之前)",  # xxx报名/提交
]

# 停用词（无意义，不参与命名）
STOP_WORDS = {
    "的", "了", "是", "在", "和", "与", "或", "有", "个",
    "一", "不", "也", "都", "为", "以", "及", "等", "但",
    "就", "我", "你", "他", "她", "它", "们", "这", "那",
    "上", "下", "左", "右", "中", "大", "小", "多", "少",
    "可以", "可能", "需要", "没有", "已经", "非常", "比较",
    "所以", "因为", "如果", "那么", "然后", "接着",
    "今天", "明天", "昨天", "时间", "日期", "中午", "下午",
    # 乱码/无意义英文片段
    "ok", "re", "is", "in", "it", "at", "to", "of", "by",
}

# 常用中文三字词（用于质量判断）
_COMMON_TRIGRAMS = {"截止日期", "提交时间", "实验报告", "数据结构",
                    "操作系统", "社会实践", "课程设计", "毕业设计",
                    "期末考试", "期中考试", "创新大赛", "奖学金",
                    "仿真实验", "通信原理", "编程作业", "暑期实践"}

# 有意义的上下文关键词（用于判断文本是否像真实内容）
_MEANINGFUL_CONTEXT = {"通知", "报告", "作业", "实验", "课程", "考试",
                       "截止", "提交", "班会", "收集", "报名", "设计",
                       "编程", "仿真", "原理", "天气", "提醒", "安排",
                       "要求", "注意", "请各位", "项目", "实验报告",
                       "课程设计", "数据结构", "操作系统", "社会实践",
                       "通信原理", "编程作业", "仿真实验"}


class FileManager:
    """文件命名与归档管理"""

    def __init__(self, base_folder=None):
        if base_folder is None:
            self.base_folder = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "screenshots"
            )
        else:
            self.base_folder = base_folder
        self.create_folders()

    def create_folders(self):
        """创建分类文件夹"""
        categories = ["Study", "Code", "Notice", "Chat", "Other"]
        for category in categories:
            path = os.path.join(self.base_folder, category)
            os.makedirs(path, exist_ok=True)

    def safe_filename(self, name):
        """移除文件名中的非法字符"""
        invalid = '\\/:*?"<>|'
        for char in invalid:
            name = name.replace(char, "_")
        # 去除首尾空格和点
        name = name.strip(" .")
        if not name:
            name = "未命名截图"
        return name

    def _tokenize(self, text):
        """简单分词：提取中文词（2-8字）和英文单词"""
        tokens = []
        cn_words = re.findall(r"[\u4e00-\u9fff]{2,8}", text)
        tokens.extend(cn_words)
        en_words = re.findall(r"[a-zA-Z]{3,}", text)
        tokens.extend([w.lower() for w in en_words])
        return tokens

    def _looks_meaningful(self, text):
        """
        判断一段中文文本是否像是有意义的内容（而非OCR乱码）
        检查策略：
        1. 是否包含专业词库中的词汇
        2. 是否包含常用三字词
        3. 是否包含有意义的上下文关键词
        4. 短字符串(<=4字)必须在已知词库中才通过
        """
        if not text or len(text) < 2:
            return False

        # 包含专业词 -> 有意义
        for kw in DOMAIN_KEYWORDS:
            if kw in text:
                return True

        # 包含常用三字词 -> 有意义
        for kw in _COMMON_TRIGRAMS:
            if kw in text:
                return True

        # 包含有意义的上下文关键词 -> 有意义
        for cw in _MEANINGFUL_CONTEXT:
            if cw in text:
                return True

        # 短字符串(2-4字)：必须包含已知词或常见结构
        if len(text) <= 4:
            result = any(kw in text for kw in DOMAIN_KEYWORDS | _COMMON_TRIGRAMS)
            return result

        # 较长字符串：默认有意义（已通过前面的检查）
        return True

    def _extract_meaningful_phrase(self, text):
        """从OCR文本中提取最有信息量的短句/短语"""
        if not text:
            return ""


        lines = [l.strip() for l in text.split("\n") if l.strip()]

        # 策略A: 匹配有意义的短语模式（通知标题、作业名等）
        for pattern in MEANINGFUL_PATTERNS:
            m = re.search(pattern, text)
            if m:
                phrase = (m.group(1) if m.lastindex else m.group(0)).strip()
                if self._looks_meaningful(phrase) and 2 <= len(phrase) <= 18:
                    return self.safe_filename(phrase)


        # 策略B: 找包含关键词的短行（4-25字，按信息量排序取最佳）
        keyword_lines = []
        for line in lines:
            line = line.strip()
            if 4 <= len(line) <= 25 and re.search(r"[\u4e00-\u9fff]", line):
                if self._looks_meaningful(line):
                    score = sum(len(kw) for kw in DOMAIN_KEYWORDS if kw in line)
                    score += sum(len(kw) for kw in _COMMON_TRIGRAMS if kw in line)
                    keyword_lines.append((score, line))

        if keyword_lines:
            keyword_lines.sort(key=lambda x: -x[0])
            best_line = keyword_lines[0][1]
            # 行太长则在标点处截断
            if len(best_line) > 18:
                for sep in ["，", "。", ":", "："]:
                    if sep in best_line[:18]:
                        best_line = best_line[:best_line.index(sep)]
                        break
                else:
                    best_line = best_line[:18]
            return self.safe_filename(best_line)


        # 策略C: 专业词匹配 + 上下文行
        for kw in DOMAIN_KEYWORDS:
            if kw in text:
                for line in lines:
                    if kw in line and 2 <= len(line.strip()) <= 20:
                        return self.safe_filename(line.strip())
                return self.safe_filename(kw)

        return ""

    def generate_filename(self, text):
        """
        根据OCR文本生成有意义的文件名。
        新算法（按质量从高到低）：
        1. 提取有意义的短语/标题（通知标题、作业名称等）
        2. 专业词库匹配 + 上下文行
        3. 高频词组合（仅当通过质量检查时）
        4. 第一行有效内容（需通过质量检查）
        5. 兜底：未命名截图
        """

        if not text or not text.strip():
            return "未命名截图"

        # --- 策略1：提取有意义短语 ---
        phrase = self._extract_meaningful_phrase(text)
        if phrase and phrase != "未命名截图":
            return phrase

        # --- 策略2：高频词组合（带质量过滤）---
        tokens = self._tokenize(text)
        tokens = [t for t in tokens if t not in STOP_WORDS and len(t) >= 2]

        if tokens:
            counter = Counter(tokens)
            top_words = [word for word, _ in counter.most_common(3)]
            cn_top = [w for w in top_words if re.search(r"[\u4e00-\u9fff]", w)]

            if cn_top:
                candidate = "".join(cn_top[:2])
                if self._looks_meaningful(candidate) and len(candidate) >= 2:
                    result = self.safe_filename(candidate[:20])
                    return result


        # --- 策略3：第一行有效内容（必须通过质量检查）---
        lines = text.split("\n")
        for i, line in enumerate(lines):
            line = line.strip()
            if 2 <= len(line) <= 20 and re.search(r"[\u4e00-\u9fff]", line):
                meaningful = self._looks_meaningful(line)
                if meaningful:
                    result = self.safe_filename(line[:18])
                    return result

        return "未命名截图"

    def rename_file(self, old_path, new_name):
        """
        重命名文件（保留扩展名）
        Args:
            old_path: 原文件路径
            new_name: 新文件名（不含扩展名）
        Returns:
            新文件路径，失败返回 None
        """
        if not os.path.exists(old_path):
            return None
        ext = os.path.splitext(old_path)[1]
        new_name = self.safe_filename(new_name)
        new_path = os.path.join(os.path.dirname(old_path), new_name + ext)
        # 防止重名
        if os.path.exists(new_path) and new_path != old_path:
            counter = 1
            while os.path.exists(new_path):
                new_path = os.path.join(
                    os.path.dirname(old_path),
                    f"{new_name}_{counter}{ext}"
                )
                counter += 1
        os.rename(old_path, new_path)
        return new_path

    def move_file(self, original_path, category, filename):
        """
        将文件复制到对应的分类目录
        Returns:
            新文件路径
        """
        ext = os.path.splitext(original_path)[1]
        if not ext:
            ext = ".png"
        new_filename = filename + ext

        target_dir = os.path.join(self.base_folder, category)
        os.makedirs(target_dir, exist_ok=True)

        target_path = os.path.join(target_dir, new_filename)

        # 如果目标文件已存在，添加序号
        if os.path.exists(target_path):
            base_name = filename
            counter = 1
            while os.path.exists(target_path):
                new_filename = f"{base_name}_{counter}{ext}"
                target_path = os.path.join(target_dir, new_filename)
                counter += 1

        shutil.copy2(original_path, target_path)
        return target_path
