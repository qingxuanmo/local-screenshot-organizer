# -*- coding: utf-8 -*-
"""搜索引擎模块"""

from .database import Database


class SearchEngine:
    """截图搜索功能"""

    def __init__(self, db_name=None):
        self.db = Database(db_name)

    def search(self, keyword):
        """
        搜索关键词
        Args:
            keyword: 搜索关键词
        Returns:
            匹配的截图记录列表
        """
        return self.db.search(keyword)
