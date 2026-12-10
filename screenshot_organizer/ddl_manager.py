# -*- coding: utf-8 -*-
"""DDL提醒管理模块"""

import sqlite3
from datetime import datetime
import os


class DDLManager:
    """DDL截止日期提醒"""

    def __init__(self, db_name=None):
        if db_name is None:
            db_name = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "index.sqlite3"
            )
        self.db_name = db_name

    def get_tasks(self):
        """获取所有有DDL的截图记录（含摘要和分类信息）"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
        SELECT file_name, ddl, summary, category, file_path
        FROM screenshots
        WHERE ddl IS NOT NULL AND ddl != ''
        ORDER BY ddl ASC
        """)
        rows = cursor.fetchall()
        conn.close()
        return rows

    def get_remaining_days(self, ddl):
        """
        计算距离DDL还有多少天
        Args:
            ddl: 截止日期字符串 (YYYY-MM-DD)
        Returns:
            剩余天数（负数表示已过期），解析失败返回None
        """
        try:
            target = datetime.strptime(ddl, "%Y-%m-%d")
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            return (target - today).days
        except (ValueError, TypeError):
            return None

    def get_upcoming_ddls(self, days=7):
        """
        获取最近N天内到期的DDL
        Args:
            days: 天数阈值
        Returns:
            即将到期的DDL列表
        """
        tasks = self.get_tasks()
        upcoming = []
        for filename, ddl in tasks:
            remaining = self.get_remaining_days(ddl)
            if remaining is not None and 0 <= remaining <= days:
                upcoming.append((filename, ddl, remaining))
        return upcoming
