# -*- coding: utf-8 -*-
"""本地截图归档工具 - GUI界面"""

import os
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QPushButton, QTextEdit, QFileDialog,
    QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QLineEdit,
    QMessageBox, QSplitter, QGroupBox, QProgressBar, QListWidgetItem,
    QInputDialog, QDialog, QDialogButtonBox, QApplication
)

from .classifier import Classifier
from .database import Database
from .file_manager import FileManager
from .search_engine import SearchEngine
from .ddl_extractor import extract_ddl
from .ddl_manager import DDLManager


class AnalysisThread(QThread):
    """后台分析线程，避免GUI卡死"""
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int, int)  # current, total
    finished_signal = pyqtSignal(int)       # total processed

    def __init__(self, folder_path, ocr, classifier, db, file_manager):
        super().__init__()
        self.folder_path = folder_path
        self.ocr = ocr
        self.classifier = classifier
        self.db = db
        self.file_manager = file_manager

    def run(self):
        files = os.listdir(self.folder_path)
        image_files = [
            f for f in files
            if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp"))
        ]
        total = len(image_files)
        count = 0

        for i, file in enumerate(image_files):
            image_path = os.path.join(self.folder_path, file)

            try:
                # ===== 去重检查：该文件是否已分析过 =====
                existing = self.db.get_by_file_path(image_path)
                if existing:
                    self.log_signal.emit(f"[跳过] {file} - 已分析过")
                    self.progress_signal.emit(i + 1, total)
                    continue

                self.log_signal.emit(f"[OCR识别] {file}")
                text = self.ocr.recognize(image_path)

                if not text.strip():
                    self.log_signal.emit(f"[跳过] {file} - 未识别到文字")
                    self.progress_signal.emit(i + 1, total)
                    continue

                category = self.classifier.classify(text)
                ddl = extract_ddl(text)
                filename = self.file_manager.generate_filename(text)
                new_path = self.file_manager.move_file(image_path, category, filename)

                self.db.insert_screenshot(
                    file_path=new_path,
                    file_name=filename,
                    category=category,
                    tags="",
                    summary=text[:100],
                    ddl=ddl,
                    ocr_text=text
                )

                self.log_signal.emit(
                    f"[完成] {filename} -> {category}"
                    + (f" (DDL: {ddl})" if ddl else "")
                )
                count += 1

            except Exception as e:
                self.log_signal.emit(f"[错误] {file}: {str(e)}")

            self.progress_signal.emit(i + 1, total)

        self.finished_signal.emit(count)


class BatchRenameThread(QThread):
    """批量重命名后台线程"""
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int, int)   # current, total
    finished_signal = pyqtSignal(int, int)   # renamed, skipped

    def __init__(self, screenshots_dir, ocr, file_manager, db):
        super().__init__()
        self.screenshots_dir = screenshots_dir
        self.ocr = ocr
        self.file_manager = file_manager
        self.db = db

    def run(self):
        # 收集 screenshots/ 下所有图片（含子目录）
        image_files = []
        for root, _, files in os.walk(self.screenshots_dir):
            for f in files:
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp")):
                    image_files.append(os.path.join(root, f))

        total = len(image_files)
        renamed = 0
        skipped = 0

        for i, file_path in enumerate(image_files):
            original_name = os.path.splitext(os.path.basename(file_path))[0]
            self.log_signal.emit(f"[批量重命名] 分析: {original_name}")
            try:
                text = self.ocr.recognize(file_path)
                suggested = self.file_manager.generate_filename(text)
                # 加上"（根据系统识别自动命名）"标注
                new_name = suggested + "（根据系统识别自动命名）"
                new_path = self.file_manager.rename_file(file_path, new_name)
                if new_path and new_path != file_path:
                    final_name = os.path.splitext(os.path.basename(new_path))[0]
                    self.db.update_filename(file_path, final_name, new_path)
                    self.log_signal.emit(f"  ✓ {original_name} → {final_name}")
                    renamed += 1
                else:
                    skipped += 1
            except Exception as e:
                self.log_signal.emit(f"  ✗ {original_name}: {e}")
                skipped += 1

            self.progress_signal.emit(i + 1, total)

        self.finished_signal.emit(renamed, skipped)


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self, ocr):
        super().__init__()

        self.folder_path = ""
        self.ocr = ocr
        self.classifier = Classifier()
        self.db = Database()
        self.file_manager = FileManager()
        self.search_engine = SearchEngine()
        self.ddl_manager = DDLManager()
        self.analysis_thread = None
        self.batch_rename_thread = None

        # 当前预览的文件路径（用于重命名）
        self._current_file_path = None
        self._current_file_name = None

        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("本地截图归档工具")
        self.resize(1200, 800)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout()

        # ====== 顶部按钮区域 ======
        top_layout = QHBoxLayout()

        self.btn_select = QPushButton("📁 选择文件夹")
        self.btn_select.setMinimumHeight(40)
        self.btn_start = QPushButton("🚀 开始分析")
        self.btn_start.setMinimumHeight(40)
        self.btn_ddl = QPushButton("⏰ 查看DDL")
        self.btn_ddl.setMinimumHeight(40)
        self.btn_batch_rename = QPushButton("📝 一键批量重命名")
        self.btn_batch_rename.setMinimumHeight(40)
        self.btn_batch_rename.setToolTip("对 screenshots/ 目录下所有图片用OCR内容自动命名，格式：识别名称（根据系统识别自动命名）")
        self.btn_batch_rename.setStyleSheet(
            "QPushButton { background: #FF9800; color: white; border-radius: 4px; font-weight: bold; }"
            "QPushButton:hover { background: #F57C00; }"
            "QPushButton:disabled { background: #ccc; color: #888; }"
        )

        top_layout.addWidget(self.btn_select)
        top_layout.addWidget(self.btn_start)
        top_layout.addWidget(self.btn_ddl)
        top_layout.addWidget(self.btn_batch_rename)
        main_layout.addLayout(top_layout)

        # 路径标签
        self.path_label = QLabel("未选择文件夹")
        self.path_label.setStyleSheet("color: #666; font-style: italic;")
        main_layout.addWidget(self.path_label)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)

        # ====== 中间内容区域（分割布局）======
        splitter = QSplitter(Qt.Horizontal)

        # 左侧 - 日志
        left_group = QGroupBox("处理日志")
        left_layout = QVBoxLayout()
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumWidth(400)
        left_layout.addWidget(self.log_text)
        left_group.setLayout(left_layout)

        # 右侧 - 搜索/结果/预览
        right_widget = QWidget()
        right_layout = QVBoxLayout()

        # 搜索栏
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入关键词搜索截图...")
        self.search_input.returnPressed.connect(self.search)
        self.btn_search = QPushButton("🔍 搜索")
        search_layout.addWidget(self.search_input)
        search_layout.addWidget(self.btn_search)
        right_layout.addLayout(search_layout)

        # 搜索结果列表
        self.result_list = QListWidget()
        self.result_list.setMinimumHeight(180)
        right_layout.addWidget(self.result_list)

        # 重命名按钮行（在列表下方）
        rename_layout = QHBoxLayout()
        self.btn_rename = QPushButton("✏️ 智能重命名选中图片")
        self.btn_rename.setMinimumHeight(34)
        self.btn_rename.setEnabled(False)
        self.btn_rename.setToolTip("选中一张图片后，点此根据OCR内容自动生成推荐文件名，可手动修改后确认")
        self.btn_rename.setStyleSheet(
            "QPushButton { background: #2196F3; color: white; border-radius: 4px; }"
            "QPushButton:hover { background: #1976D2; }"
            "QPushButton:disabled { background: #ccc; color: #888; }"
        )
        rename_layout.addStretch()
        rename_layout.addWidget(self.btn_rename)
        right_layout.addLayout(rename_layout)

        # 图片预览
        preview_group = QGroupBox("图片预览")
        preview_layout = QVBoxLayout()
        self.image_label = QLabel("点击搜索结果预览图片")
        self.image_label.setFixedSize(450, 280)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet(
            "border: 2px dashed #ccc; border-radius: 5px; background: #f5f5f5;"
        )
        preview_layout.addWidget(self.image_label)
        preview_group.setLayout(preview_layout)
        right_layout.addWidget(preview_group)

        right_widget.setLayout(right_layout)

        splitter.addWidget(left_group)
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)

        main_layout.addWidget(splitter)
        central.setLayout(main_layout)

        # ====== 信号连接 ======
        self.btn_select.clicked.connect(self.select_folder)
        self.btn_start.clicked.connect(self.start_analysis)
        self.btn_search.clicked.connect(self.search)
        self.btn_ddl.clicked.connect(self.show_ddl)
        self.btn_batch_rename.clicked.connect(self.batch_rename_all)
        self.result_list.itemClicked.connect(self.on_item_clicked)
        self.btn_rename.clicked.connect(self.rename_selected)

        # 初始日志
        self.write_log("本地截图归档工具 已启动")
        self.write_log("请先选择截图文件夹，然后点击「开始分析」")

    def write_log(self, text):
        """输出日志"""
        self.log_text.append(text)
        self.log_text.verticalScrollBar().setValue(
            self.log_text.verticalScrollBar().maximum()
        )

    def select_folder(self):
        """选择截图文件夹"""
        folder = QFileDialog.getExistingDirectory(self, "选择截图文件夹")
        if folder:
            self.folder_path = folder
            self.path_label.setText(f"已选择: {folder}")
            self.path_label.setStyleSheet("color: #2196F3; font-weight: bold;")
            self.write_log(f"已选择文件夹: {folder}")

    def start_analysis(self):
        """开始分析截图"""
        if not self.folder_path:
            QMessageBox.warning(self, "提示", "请先选择截图文件夹！")
            return

        self.btn_start.setEnabled(False)
        self.btn_start.setText("分析中...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        self.write_log("=" * 50)
        self.write_log("开始分析截图...")
        self.write_log("（首次使用OCR引擎需要加载模型，请耐心等待）")

        self.analysis_thread = AnalysisThread(
            self.folder_path, self.ocr, self.classifier,
            self.db, self.file_manager
        )
        self.analysis_thread.log_signal.connect(self.write_log)
        self.analysis_thread.progress_signal.connect(self.update_progress)
        self.analysis_thread.finished_signal.connect(self.analysis_finished)
        self.analysis_thread.start()

    def update_progress(self, current, total):
        """更新进度条"""
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)

    def analysis_finished(self, count):
        """分析完成"""
        self.btn_start.setEnabled(True)
        self.btn_start.setText("🚀 开始分析")
        self.progress_bar.setVisible(False)
        self.write_log(f"分析完成！共处理 {count} 张截图")
        self.write_log("=" * 50)

    def search(self):
        """搜索截图"""
        keyword = self.search_input.text().strip()
        if not keyword:
            return

        self.result_list.clear()
        results = self.search_engine.search(keyword)

        if not results:
            self.result_list.addItem("未找到相关截图")
            self.write_log(f"搜索 '{keyword}' - 无结果")
            return

        for row in results:
            filename = row[0]
            category = row[1]
            summary = row[2] if len(row) > 2 else ""
            ddl = row[3] if len(row) > 3 else ""
            file_path = row[4] if len(row) > 4 else ""

            if file_path and not os.path.isabs(file_path):
                file_path = os.path.join(
                    os.path.dirname(os.path.abspath(__file__)), file_path
                )

            ddl_text = f"DDL: {ddl}" if ddl else "DDL: 无"
            display_text = (
                f"[{category}] {filename}\n"
                f"摘要: {summary[:60]}{'...' if len(summary) > 60 else ''}  │  {ddl_text}"
            )

            item = QListWidgetItem(display_text)
            item.setData(Qt.UserRole, file_path)
            item.setData(Qt.UserRole + 1, filename)      # 存文件名（不含扩展名）
            self.result_list.addItem(item)

        self.write_log(f"搜索 '{keyword}' - 找到 {len(results)} 条结果")

    def show_ddl(self):
        """显示所有DDL（自动去重）"""
        self.result_list.clear()
        tasks = self.ddl_manager.get_tasks()

        if not tasks:
            self.result_list.addItem("暂无DDL提醒")
            self.write_log("DDL提醒: 暂无")
            return

        # ===== 去重：按 (ddl日期, 摘要前30字) 分组，只保留第一条 =====
        seen = set()
        unique_tasks = []
        for task in tasks:
            ddl = task[1]
            summary = task[2] if len(task) > 2 else ""
            # 去重键：同一日期+相似内容视为重复
            dedup_key = (ddl, summary[:30] if summary else task[0][:20])
            if dedup_key not in seen:
                seen.add(dedup_key)
                unique_tasks.append(task)

        for task in unique_tasks:
            filename = task[0]
            ddl = task[1]
            summary = task[2] if len(task) > 2 else ""
            category = task[3] if len(task) > 3 else ""
            file_path = task[4] if len(task) > 4 else ""
            days = self.ddl_manager.get_remaining_days(ddl)

            if days is not None:
                if days < 0:
                    status = f"⛔ 已过期 {abs(days)} 天"
                elif days == 0:
                    status = "🔴 今天截止！"
                elif days <= 3:
                    status = f"🟠 剩余 {days} 天（紧急）"
                else:
                    status = f"🟢 剩余 {days} 天"
            else:
                status = "❓ 日期格式异常"

            # 用摘要作为描述（如果摘要比文件名更有信息量）
            description = summary[:50].strip() if summary and len(summary) > len(filename) else filename

            # 显示分类标签
            category_tag = f"[{category}] " if category else ""

            display_text = (
                f"📋 {category_tag}{description}\n"
                f"📅 截止日期: {ddl}  │  {status}"
            )
            item = QListWidgetItem(display_text)
            item.setData(Qt.UserRole, file_path)
            item.setData(Qt.UserRole + 1, filename)
            item.setToolTip(f"文件: {filename}\n分类: {category}\n摘要: {summary[:100] if summary else '无'}")
            self.result_list.addItem(item)

        self.write_log(f"DDL提醒: 共 {len(unique_tasks)} 项（原始 {len(tasks)} 条，去重 {len(tasks) - len(unique_tasks)} 条）")

    def find_image(self, filename):
        """在screenshots目录下查找图片文件"""
        root = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "screenshots"
        )
        for folder, _, files in os.walk(root):
            for file in files:
                if file.startswith(filename) or (filename and filename in file):
                    return os.path.join(folder, file)
        return None

    def on_item_clicked(self, item):
        """点击列表项：预览图片 + 激活重命名按钮"""
        file_path = item.data(Qt.UserRole)
        file_name = item.data(Qt.UserRole + 1) or ""

        self._current_file_path = file_path
        self._current_file_name = file_name

        # 激活重命名按钮
        self.btn_rename.setEnabled(bool(file_path and os.path.exists(file_path)))

        # 预览图片
        self.preview_image(item)

    def preview_image(self, item):
        """预览截图"""
        file_path = item.data(Qt.UserRole)
        if file_path and os.path.exists(file_path):
            self._display_image(file_path)
            return

        if file_path:
            abs_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), file_path
            )
            if os.path.exists(abs_path):
                self._display_image(abs_path)
                return

        # 回退：从文本解析文件名查找
        text = item.text()
        first_line = text.split("\n")[0]
        if "] " in first_line:
            filename = first_line.split("] ")[1]
        elif "📋 " in first_line:
            filename = first_line.replace("📋 ", "")
        else:
            filename = first_line

        image_path = self.find_image(filename)
        if image_path:
            self._display_image(image_path)
        else:
            self.image_label.setText("图片文件未找到")

    def _display_image(self, image_path):
        """在预览区域显示图片"""
        pixmap = QPixmap(image_path)
        if pixmap.isNull():
            self.image_label.setText("无法加载图片")
            return
        pixmap = pixmap.scaled(
            self.image_label.width(),
            self.image_label.height(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.image_label.setPixmap(pixmap)
        self.image_label.setStyleSheet("border: 2px solid #4CAF50; border-radius: 5px;")

    # ====== 批量重命名功能 ======

    def batch_rename_all(self):
        """一键批量重命名 screenshots/ 下所有图片"""
        screenshots_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "screenshots"
        )
        if not os.path.exists(screenshots_dir):
            QMessageBox.warning(self, "提示", "还没有截图归档，请先点「开始分析」！")
            return

        # 统计图片数量
        count = 0
        for root, _, files in os.walk(screenshots_dir):
            count += sum(1 for f in files if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp")))

        if count == 0:
            QMessageBox.information(self, "提示", "screenshots/ 目录下没有图片文件。")
            return

        reply = QMessageBox.question(
            self, "批量重命名确认",
            f"即将对 {count} 张图片进行智能重命名。\n"
            f"命名格式：识别名称（根据系统识别自动命名）\n\n"
            f"此操作不可撤销，确定继续？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        self.btn_batch_rename.setEnabled(False)
        self.btn_batch_rename.setText("重命名中...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.write_log("=" * 50)
        self.write_log(f"开始批量重命名（共 {count} 张图片）...")

        self.batch_rename_thread = BatchRenameThread(
            screenshots_dir, self.ocr, self.file_manager, self.db
        )
        self.batch_rename_thread.log_signal.connect(self.write_log)
        self.batch_rename_thread.progress_signal.connect(self.update_progress)
        self.batch_rename_thread.finished_signal.connect(self.batch_rename_finished)
        self.batch_rename_thread.start()

    def batch_rename_finished(self, renamed, skipped):
        """批量重命名完成"""
        self.btn_batch_rename.setEnabled(True)
        self.btn_batch_rename.setText("📝 一键批量重命名")
        self.progress_bar.setVisible(False)
        self.write_log(f"批量重命名完成！成功 {renamed} 张，跳过 {skipped} 张")
        self.write_log("=" * 50)
        QMessageBox.information(
            self, "批量重命名完成",
            f"成功重命名 {renamed} 张图片\n"
            f"跳过 {skipped} 张（无法识别或已是规范命名）"
        )



    def rename_selected(self):
        """对当前选中的图片进行智能重命名"""
        file_path = self._current_file_path
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "提示", "请先在列表中选中一张图片！")
            return

        # 用 OCR 重新识别该图片内容，生成推荐文件名
        self.write_log(f"[重命名] 正在分析图片内容...")
        try:
            text = self.ocr.recognize(file_path)
            suggested_name = self.file_manager.generate_filename(text)
        except Exception as e:
            suggested_name = os.path.splitext(os.path.basename(file_path))[0]
            self.write_log(f"[重命名] OCR分析失败，使用原文件名: {e}")

        # 弹出对话框，显示推荐名称，允许用户修改
        current_name = os.path.splitext(os.path.basename(file_path))[0]
        new_name, ok = QInputDialog.getText(
            self,
            "智能重命名",
            f"当前文件名：{current_name}\n\n"
            f"推荐文件名（可修改）：",
            text=suggested_name
        )

        if not ok or not new_name.strip():
            return

        new_name = new_name.strip()

        # 执行重命名
        new_path = self.file_manager.rename_file(file_path, new_name)
        if new_path:
            # 更新数据库中的记录
            self.db.update_filename(file_path, new_name, new_path)

            # 更新当前记录
            self._current_file_path = new_path
            self._current_file_name = new_name

            self.write_log(f"[重命名] {current_name} → {new_name} ✓")
            QMessageBox.information(
                self, "重命名成功",
                f"文件已重命名为：\n{new_name}"
            )
        else:
            QMessageBox.warning(self, "重命名失败", "文件重命名失败，请检查文件是否存在。")
