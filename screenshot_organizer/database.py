# -*- coding: utf-8 -*-
"""SQLite数据库模块"""

import sqlite3
import os


class Database:
    """截图信息数据库管理"""

    def __init__(self, db_name=None):
        if db_name is None:
            # 数据库文件放在项目根目录
            db_name = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "index.sqlite3"
            )
        self.db_name = db_name
        self.create_tables()

    def create_tables(self):
        """创建数据表"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS screenshots(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_path TEXT,
            file_name TEXT,
            category TEXT,
            tags TEXT,
            summary TEXT,
            ddl TEXT,
            ocr_text TEXT,
            create_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        conn.commit()
        conn.close()

    def insert_screenshot(self, file_path, file_name, category, tags, summary, ddl, ocr_text):
        """插入一条截图记录"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO screenshots(file_path, file_name, category, tags, summary, ddl, ocr_text)
        VALUES(?,?,?,?,?,?,?)
        """, (file_path, file_name, category, tags, summary, ddl, ocr_text))
        conn.commit()
        conn.close()

    def search(self, keyword):
        """按关键词搜索截图"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
        SELECT file_name, category, summary, ddl, file_path
        FROM screenshots
        WHERE file_name LIKE ? OR summary LIKE ? OR ocr_text LIKE ?
        """, (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"))
        rows = cursor.fetchall()
        conn.close()
        return rows

    def update_filename(self, old_path, new_name, new_path):
        """重命名后更新数据库中的文件名和路径"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("""
        UPDATE screenshots SET file_name=?, file_path=?
        WHERE file_path=?
        """, (new_name, new_path, old_path))
        conn.commit()
        conn.close()

    def get_all_screenshots(self):
        """获取所有截图记录"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT file_name, category, summary, ddl, file_path FROM screenshots")
        rows = cursor.fetchall()
        conn.close()
        return rows

    def get_by_file_path(self, file_path):
        """根据文件路径查询是否已存在（用于去重）"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM screenshots WHERE file_path=?", (file_path,))
        row = cursor.fetchone()
        conn.close()
        return row is not None

    def delete_duplicates(self):
        """删除数据库中的重复记录（保留最早的）"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        # 找出重复的 file_path，只保留 id 最小的
        cursor.execute("""
            DELETE FROM screenshots
            WHERE id NOT IN (
                SELECT MIN(id) FROM screenshots GROUP BY file_path
            )
        """)
        deleted = cursor.rowcount
        conn.commit()
        conn.close()
        return deleted
