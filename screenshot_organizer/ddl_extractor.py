# -*- coding: utf-8 -*-
"""DDL日期提取模块"""

import re
from datetime import datetime


# 提交/截止相关关键词（宽泛，用于上下文判断）
_DDL_CONTEXT_KEYWORDS = [
    "截止", "ddl", "deadline", "提交", "提交时间", "截止时间",
    "到期", "最晚", "due", "before", "by", "前提交", "前统一",
    "之前提交", "之前上交", "之前发", "前发给", "前上交",
    "请于", "请在", "上交", "发送", "发给", "交作业", "交报告",
    "收集", "收表", "报名截止", "注册截止", "报告截止",
    # 新增：更宽松的上下文词
    "前",  # "12:00前"、"之前"
    "私发",  # "私发给我"
    "压缩包",  # "以压缩包形式"
    "统一",  # "统一提交"
    "收集表",  # "收集表中"
    "不候",  # "过期不候"
    "接收",  # "接收程序"
    "务必",  # "务必在截止日期前"
]

# 高置信度关键词：出现即认为有DDL
_HIGH_CONF_KEYWORDS = [
    "截止", "ddl", "deadline", "截止时间", "提交截止", "报名截止",
]


def _has_ddl_context(text, window=80):
    """检查文本是否有DDL上下文（在日期前后window字符内有关键词）"""
    text_lower = text.lower()
    # 高置信度关键词
    if any(kw in text_lower for kw in _HIGH_CONF_KEYWORDS):
        return True
    # 普通关键词
    if any(kw in text_lower for kw in _DDL_CONTEXT_KEYWORDS):
        return True
    return False


def _normalize_date(year, month, day):
    """校验并格式化日期，返回 YYYY-MM-DD 或 None"""
    try:
        m, d = int(month), int(day)
        y = int(year)
        if 1 <= m <= 12 and 1 <= d <= 31 and 2020 <= y <= 2035:
            return f"{y}-{m:02d}-{d:02d}"
    except Exception:
        pass
    return None


def extract_ddl(text):
    """
    从OCR文本中提取截止日期。
    支持格式（按优先级排列）：
        1. 完整年月日：2026-06-20 / 2026/06/20 / 2026年6月20日
        2. 数字点格式：6.22日前 / 6.20 / 6月20号
        3. 无年份：6月20日 / 6/20 / 6.20
        4. 有时间词辅助：7月6日18:00之前提交
    Args:
        text: OCR识别出的文本
    Returns:
        提取到的日期字符串(统一格式 YYYY-MM-DD)，未找到返回空字符串
    """
    if not text:
        return ""

    current_year = datetime.now().year
    text_lower = text.lower()

    # ===== 优先级1：带年份的完整日期 =====
    full_patterns = [
        r"(\d{4})[年\-/\.](\d{1,2})[月\-/\.](\d{1,2})[日号]?",
    ]
    for pattern in full_patterns:
        m = re.search(pattern, text)
        if m:
            result = _normalize_date(m.group(1), m.group(2), m.group(3))
            if result:
                return result

    # ===== 是否有DDL上下文 =====
    has_context = _has_ddl_context(text)

    # ===== 优先级2：无年份日期（需要上下文） =====
    # 2a. X月X日 / X月X号（含括号注释如"（本周六）"）
    pattern_month_day = r"(\d{1,2})\s*月\s*(\d{1,2})\s*[日号](?:[（(][^）)]*[）)])?"
    for m in re.finditer(pattern_month_day, text):
        month, day = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12 and 1 <= day <= 31:
            # 检查前后80字符内是否有DDL相关词
            start = max(0, m.start() - 80)
            end = min(len(text), m.end() + 80)
            window_text = text[start:end].lower()
            if has_context or any(kw in window_text for kw in _DDL_CONTEXT_KEYWORDS):
                return f"{current_year}-{month:02d}-{day:02d}"

    # 2b. M.D日 / M.DD / M.DD日（如 6.22日前，6.20）
    # 格式："数字.数字日" 或 "数字.数字" 后跟非数字
    pattern_dot = r"(\d{1,2})\.(\d{1,2})[日号前]?"
    for m in re.finditer(pattern_dot, text):
        month, day = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12 and 1 <= day <= 31:
            start = max(0, m.start() - 80)
            end = min(len(text), m.end() + 80)
            window_text = text[start:end].lower()
            if has_context or any(kw in window_text for kw in _DDL_CONTEXT_KEYWORDS):
                return f"{current_year}-{month:02d}-{day:02d}"

    # 2c. X/X 格式（如 6/20）—— 不匹配年份如 2026/6/20（已在优先级1处理）
    pattern_slash = r"(?<!\d)(\d{1,2})/(\d{1,2})(?!\d)"
    for m in re.finditer(pattern_slash, text):
        month, day = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12 and 1 <= day <= 31:
            start = max(0, m.start() - 80)
            end = min(len(text), m.end() + 80)
            window_text = text[start:end].lower()
            if has_context or any(kw in window_text for kw in _DDL_CONTEXT_KEYWORDS):
                return f"{current_year}-{month:02d}-{day:02d}"

    # 2d. 时间格式 "X月X日[时间词]HH:MM之前/前/截止"
    # 匹配如: 6月20日中午12:00前, 7月6日18:00之前提交
    pattern_time = r"(\d{1,2})\s*月\s*(\d{1,2})\s*[日号]?\s*(?:上午|下午|中午|凌晨|晚上|晚)?\s*\d{1,2}:\d{2}\s*(?:之前|前|以前|截止|前提交|前统一|前上交)"
    for m in re.finditer(pattern_time, text):
        month, day = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{current_year}-{month:02d}-{day:02d}"

    # 2e. "截止时间为/截止日期/X月X日" 或 "日期：X月X日" 等显式标记
    pattern_explicit = r"(?:截止时间|截止日期|日期|时间)[为：:\s]*(\d{1,2})\s*[年\-/\.]?\s*(\d{1,2})?\s*[月\-/\.]\s*(\d{1,2})\s*[日号]?"
    m = re.search(pattern_explicit, text)
    if m:
        if m.group(2) and m.group(3):  # X年X月X日 或 X-X月X日
            year = current_year if not m.group(1) or int(m.group(1)) < 100 else int(m.group(1))
            month = m.group(2)
            day = m.group(3)
        elif m.group(3):  # X月X日 (无年份，有"截止时间"前缀)
            month = m.group(1)
            day = m.group(3)
            year = current_year
        else:
            m = None
        if m:
            result = _normalize_date(year, month, day)
            if result:
                return result

    return ""
