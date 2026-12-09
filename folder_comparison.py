# -*- coding: utf-8 -*-
# 文件夹哈希校对工具（大改版）
# 核心思路：
#   左侧 = 旧文件（样本索引根）：用户已有的、确认过的图纸/文件集合
#   右侧 = 新文件（待校对）：客户发来的新一批文件
# 校对逻辑（按内容哈希，不看文件名）：
#   1. 内容相同 + 文件名相同  -> 完全相同（没改，只是重发）
#   2. 内容相同 + 文件名不同  -> 改名同内容（客户改了文件名/日期后缀，但图纸没动）
#   3. 哈希不在旧文件中      -> 真正的新文件/已修改（这才是要重点看的）
# 附加能力：
#   - 一键删除右侧与旧文件哈希相同的文件（优先移入回收站，可回滚）
#   - 导出 CSV 改名对比表：A2=旧文件名, B2=新文件名, C2=哈希值
#   - 导出完整对比报告 CSV
import sys
import os
import csv
import hashlib
import shutil
import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
                             QGridLayout, QListWidget, QPushButton, QFileDialog, QLabel,
                             QProgressBar, QMessageBox, QLineEdit, QFrame, QComboBox,
                             QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QIcon

# 安全删除：优先移入回收站（可从回收站还原）
try:
    from send2trash import send2trash
    HAS_SEND2TRASH = True
except ImportError:
    HAS_SEND2TRASH = False

HASH_ALGORITHMS = {
    'MD5': hashlib.md5,
    'SHA1': hashlib.sha1,
    'SHA256': hashlib.sha256,
}

# 结果分类
CAT_IDENTICAL = 'identical'   # 完全相同
CAT_RENAMED = 'renamed'       # 改名同内容
CAT_NEW = 'new'               # 真正的新文件/已修改
CATEGORY_LABELS = {
    CAT_IDENTICAL: '完全相同（未改动）',
    CAT_RENAMED: '改名同内容（文件名变了，内容没变）',
    CAT_NEW: '真正的新文件 / 已修改',
}


class HashCalculator(QThread):
    """后台线程：批量计算文件哈希"""
    progress_updated = pyqtSignal(int)
    hash_calculated = pyqtSignal(str, str)
    completed = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, file_paths, algo_name='SHA256'):
        super().__init__()
        self.file_paths = file_paths
        self.algo_name = algo_name
        self.hash_results = {}
        self.running = True

    def run(self):
        total = len(self.file_paths)
        hash_ctor = HASH_ALGORITHMS.get(self.algo_name, hashlib.sha256)
        for i, file_path in enumerate(self.file_paths):
            if not self.running:
                break
            try:
                file_hash = self.calculate_hash(file_path, hash_ctor)
                self.hash_results[file_path] = file_hash
                self.hash_calculated.emit(file_path, file_hash)
                self.progress_updated.emit(int((i + 1) / total * 100))
            except Exception as e:
                self.error_occurred.emit(f'{file_path}: {e}')
        self.completed.emit(self.hash_results)

    @staticmethod
    def calculate_hash(file_path, hash_ctor, block_size=65536):
        h = hash_ctor()
        with open(file_path, 'rb') as f:
            while chunk := f.read(block_size):
                h.update(chunk)
        return h.hexdigest()

    def stop(self):
        self.running = False


class FileListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QListWidget.ExtendedSelection)

    def add_item_with_subitems(self, path):
        """添加文件或整个文件夹（递归）"""
        if os.path.isdir(path):
            for root, dirs, files in os.walk(path):
                for file in files:
                    self.addItem(os.path.join(root, file))
        else:
            self.addItem(path)


class FolderComparisonApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.left_files = {}      # 旧文件 {路径: 哈希}
        self.right_files = {}     # 新文件 {路径: 哈希}
        self.results = []         # 当前结果（删除重复后会移除已删条目，用于表格展示）
        self.full_results = []    # 校对结果完整快照（删除后仍保留，用于导出 CSV）
        self.initUI()

    def initUI(self):
        self.setWindowTitle('文件夹哈希校对工具 v2 —— 分辨"真新文件"与"改名的旧文件"')
        self.setGeometry(80, 80, 1100, 860)
        self.setStyleSheet("background-color: #f0f0f0;")

        # 窗口图标（兼容 PyInstaller 打包）
        def resource_path(relative_path):
            if hasattr(sys, '_MEIPASS'):
                return os.path.join(sys._MEIPASS, relative_path)
            return os.path.join(os.path.abspath("."), relative_path)
        self.setWindowIcon(QIcon(resource_path("app.ico")))

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # ===== 顶部控制面板 =====
        main_layout.addWidget(self.create_control_panel())

        # ===== 左右文件面板 =====
        file_panel = QWidget()
        file_layout = QHBoxLayout(file_panel)

        left_panel = self.create_panel('旧文件（样本索引根）', '左侧')
        self.left_list = left_panel.findChild(FileListWidget)
        self.left_progress = left_panel.findChild(QProgressBar)

        right_panel = self.create_panel('新文件（待校对）', '右侧')
        self.right_list = right_panel.findChild(FileListWidget)
        self.right_progress = right_panel.findChild(QProgressBar)

        file_layout.addWidget(left_panel, 1)
        file_layout.addWidget(right_panel, 1)
        main_layout.addWidget(file_panel, 1)

        # ===== 结果统计 =====
        self.stats_label = QLabel('尚未校对。流程：添加旧文件样本 → 添加新文件 → 选择算法 → 开始校对')
        self.stats_label.setStyleSheet("font-size: 13px; color: #333; padding: 4px;")
        main_layout.addWidget(self.stats_label)

        # ===== 结果表格 =====
        self.result_table = QTableWidget()
        self.result_table.setColumnCount(5)
        self.result_table.setHorizontalHeaderLabels(
            ['新文件名', '匹配的旧文件名', '校对结论', '文件大小', '哈希值'])
        self.result_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.result_table.horizontalHeader().resizeSection(0, 300)
        self.result_table.horizontalHeader().resizeSection(1, 300)
        self.result_table.horizontalHeader().resizeSection(2, 90)
        self.result_table.horizontalHeader().resizeSection(3, 90)
        self.result_table.horizontalHeader().resizeSection(4, 280)
        self.result_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.result_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.result_table.setStyleSheet("background-color: white; border: 1px solid #ddd;")
        main_layout.addWidget(self.result_table, 2)

        self.statusBar().showMessage('就绪')

    # ---------- UI 构建 ----------

    # ---------- 统一按钮样式 ----------
    # 所有按钮共用同一套样式（字号/内边距/圆角），仅背景色按功能区分：
    #   绿=执行校对  蓝=导出/复制  青=报告  橙=删除  灰蓝=浏览/打开  红=清空
    def make_button(self, text, color, tooltip=''):
        btn = QPushButton(text)
        btn.setStyleSheet(f"""
            QPushButton {{
                font-size: 13px;
                padding: 8px 16px;
                background-color: {color};
                color: white;
                border: none;
                border-radius: 5px;
            }}
            QPushButton:hover {{
                background-color: {color}CC;
            }}
            QPushButton:pressed {{
                background-color: {color}99;
            }}
        """)
        if tooltip:
            btn.setToolTip(tooltip)
        return btn

    def create_panel(self, title, side):
        panel = QWidget()
        panel.setStyleSheet("background-color: white; border-radius: 5px; padding: 10px;")
        layout = QVBoxLayout(panel)

        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; font-size: 15px; color: #333;")
        layout.addWidget(title_label)

        file_list = FileListWidget()
        file_list.setStyleSheet("border: 1px solid #ddd; border-radius: 3px;")
        layout.addWidget(file_list)

        progress_bar = QProgressBar()
        progress_bar.setTextVisible(True)
        progress_bar.setStyleSheet("QProgressBar { border: 1px solid #ddd; border-radius: 3px; height: 1px; }")
        layout.addWidget(progress_bar)

        add_btn = self.make_button(f'添加{title.split("（")[0]}', '#4CAF50')
        add_btn.clicked.connect(lambda: self.add_files(side))
        clear_btn = self.make_button('清空列表', '#f44336')
        clear_btn.clicked.connect(self.make_clear_handler(side, file_list))

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(clear_btn)
        layout.addLayout(btn_layout)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        line.setStyleSheet("color: #ddd;")
        layout.addWidget(line)
        return panel

    def make_clear_handler(self, side, file_list):
        def handler():
            file_list.clear()
            if side == '左侧':
                self.left_files = {}
            else:
                self.right_files = {}
            self.statusBar().showMessage(f'{side}列表已清空')
        return handler

    def create_control_panel(self):
        panel = QWidget()
        layout = QGridLayout(panel)
        layout.setVerticalSpacing(6)

        # 第一行：算法选择 + 开始校对
        row1 = QHBoxLayout()
        row1.addWidget(QLabel('哈希算法:'))
        self.algo_combo = QComboBox()
        self.algo_combo.addItems(list(HASH_ALGORITHMS.keys()))
        self.algo_combo.setCurrentText('SHA256')
        row1.addWidget(self.algo_combo)

        compare_btn = self.make_button('开始校对', '#4CAF50')
        compare_btn.clicked.connect(self.start_comparison)
        row1.addWidget(compare_btn)
        row1.addStretch(1)

        # 第二行：CSV 导出 | 完整报告 | 删除重复（用户排定：删除在最右）
        row2 = QHBoxLayout()

        csv_btn = self.make_button(
            '导出 CSV（新旧文件名对比）', '#2196F3',
            '导出"文件名不同但内容相同"的记录：A2=旧文件名, B2=新文件名, C2=哈希值')
        csv_btn.clicked.connect(self.export_csv)
        row2.addWidget(csv_btn)

        report_btn = self.make_button(
            '导出完整报告 CSV', '#009688',
            '导出全部校对结果（含分类、新旧完整路径、哈希值）')
        report_btn.clicked.connect(self.export_full_report)
        row2.addWidget(report_btn)
        row2.addStretch(1)

        delete_btn = self.make_button(
            '删除新文件中重复', '#FF9800',
            '删除新文件组中与旧文件内容（哈希）相同的文件，移入回收站，旧文件不受影响')
        delete_btn.clicked.connect(self.delete_duplicates)
        row2.addWidget(delete_btn)

        # 第三行：目标文件夹 + 复制真正的新文件
        row3 = QHBoxLayout()
        row3.addWidget(QLabel('新文件移动到目标文件夹:'))
        self.target_path = QLineEdit()
        self.target_path.setStyleSheet("padding: 4px;")
        row3.addWidget(self.target_path, 1)
        browse_btn = self.make_button('浏览...', '#607D8B')
        browse_btn.clicked.connect(self.browse_target)
        row3.addWidget(browse_btn)

        copy_btn = self.make_button(
            '复制真正的新文件', '#2196F3',
            '只复制哈希与旧文件不同的文件到目标文件夹')
        copy_btn.clicked.connect(self.copy_new_files)
        row3.addWidget(copy_btn)

        open_btn = self.make_button('打开目标文件夹', '#607D8B')
        open_btn.clicked.connect(self.open_target_folder)
        row3.addWidget(open_btn)

        layout.addLayout(row1, 0, 0)
        layout.addLayout(row2, 1, 0)
        layout.addLayout(row3, 2, 0)
        return panel

    # ---------- 文件添加 ----------

    def add_files(self, side):
        file_list = self.left_list if side == '左侧' else self.right_list
        dir_path = QFileDialog.getExistingDirectory(
            self, f'选择{side}文件夹', os.path.expanduser('~'))
        if dir_path:
            file_list.add_item_with_subitems(dir_path)
            self.statusBar().showMessage(f'{side}已添加文件夹: {dir_path}')

    def browse_target(self):
        dir_path = QFileDialog.getExistingDirectory(self, '选择目标文件夹', os.path.expanduser('~'))
        if dir_path:
            self.target_path.setText(dir_path)

    def open_target_folder(self):
        target_dir = self.target_path.text()
        if target_dir and os.path.exists(target_dir):
            os.startfile(target_dir)
        else:
            QMessageBox.warning(self, '警告', '目标文件夹无效或未设置')

    # ---------- 校对流程 ----------

    def start_comparison(self):
        left_paths = [self.left_list.item(i).text() for i in range(self.left_list.count())]
        right_paths = [self.right_list.item(i).text() for i in range(self.right_list.count())]

        if not left_paths or not right_paths:
            QMessageBox.warning(self, '警告', '请确保左右两侧都添加了文件或文件夹')
            return

        # 去重（防止重复添加同一文件）
        left_paths = list(dict.fromkeys(left_paths))
        right_paths = list(dict.fromkeys(right_paths))

        algo = self.algo_combo.currentText()
        self.left_files = {}
        self.right_files = {}
        self.results = []
        self.result_table.setRowCount(0)
        self.statusBar().showMessage(f'正在计算哈希（{algo}），左侧 {len(left_paths)} 个 / 右侧 {len(right_paths)} 个文件...')

        self.left_calculator = HashCalculator(left_paths, algo)
        self.left_calculator.progress_updated.connect(self.left_progress.setValue)
        self.left_calculator.completed.connect(self.on_left_hash_completed)
        self.left_calculator.error_occurred.connect(
            lambda e: self.statusBar().showMessage(f'读取失败: {e}'))
        self.left_calculator.start()

        self.right_calculator = HashCalculator(right_paths, algo)
        self.right_calculator.progress_updated.connect(self.right_progress.setValue)
        self.right_calculator.completed.connect(self.on_right_hash_completed)
        self.right_calculator.error_occurred.connect(
            lambda e: self.statusBar().showMessage(f'读取失败: {e}'))
        self.right_calculator.start()

    def on_left_hash_completed(self, results):
        self.left_files = results
        self.try_compare()

    def on_right_hash_completed(self, results):
        self.right_files = results
        self.try_compare()

    def try_compare(self):
        """两侧哈希都算完才开始对比"""
        if self.left_calculator.isRunning() or self.right_calculator.isRunning():
            return
        if not self.left_files or not self.right_files:
            return
        self.compare_hashes()

    def compare_hashes(self):
        """核心校对逻辑：按哈希匹配，忽略文件名差异"""
        # 旧文件哈希索引: hash -> [旧路径列表]
        old_hash_map = {}
        for path, hash_val in self.left_files.items():
            old_hash_map.setdefault(hash_val, []).append(path)

        self.results = []
        for new_path, hash_val in self.right_files.items():
            if hash_val in old_hash_map:
                old_paths = old_hash_map[hash_val]
                new_name = os.path.basename(new_path)
                # 优先匹配同名旧文件，否则取第一个
                matched = next(
                    (op for op in old_paths if os.path.basename(op) == new_name),
                    old_paths[0])
                if os.path.basename(matched) == new_name:
                    category = CAT_IDENTICAL
                else:
                    category = CAT_RENAMED
                self.results.append({
                    'new_path': new_path, 'old_path': matched,
                    'hash': hash_val, 'category': category})
            else:
                self.results.append({
                    'new_path': new_path, 'old_path': '',
                    'hash': hash_val, 'category': CAT_NEW})

        # 排序：真正的新文件排最前，其次改名同内容，最后完全相同
        order = {CAT_NEW: 0, CAT_RENAMED: 1, CAT_IDENTICAL: 2}
        self.results.sort(key=lambda r: order[r['category']])
        # 保存完整快照：后续删除重复文件只影响 self.results（表格），
        # 导出 CSV 仍用 full_results，删完也能导出"改名同内容"对照表
        self.full_results = list(self.results)
        self.fill_result_table()

        n_new = sum(1 for r in self.results if r['category'] == CAT_NEW)
        n_renamed = sum(1 for r in self.results if r['category'] == CAT_RENAMED)
        n_identical = sum(1 for r in self.results if r['category'] == CAT_IDENTICAL)
        self.stats_label.setText(
            f'✅ 校对完成：共 {len(self.results)} 个新文件  |  '
            f'🔴 真正的新文件/已修改：{n_new}  |  '
            f'🟡 改名同内容（可删）：{n_renamed}  |  '
            f'🟢 完全相同（可删）：{n_identical}')
        self.statusBar().showMessage('校对完成')

    def fill_result_table(self):
        color_map = {
            CAT_NEW: '#FF5722',       # 红：真正的新文件
            CAT_RENAMED: '#F0A500',   # 黄：改名同内容
            CAT_IDENTICAL: '#4CAF50', # 绿：完全相同
        }
        self.result_table.setRowCount(len(self.results))
        for row, r in enumerate(self.results):
            new_name = os.path.basename(r['new_path'])
            old_name = os.path.basename(r['old_path']) if r['old_path'] else '—（无匹配）'
            try:
                size_text = f"{os.path.getsize(r['new_path']):,} B"
            except OSError:
                size_text = '—'

            cells = [new_name, old_name, CATEGORY_LABELS[r['category']],
                     size_text, r['hash']]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col in (0, 1):
                    item.setToolTip(r['new_path'] if col == 0 else r['old_path'])
                if col == 2:
                    item.setForeground(Qt.white)
                    from PyQt5.QtGui import QBrush, QColor
                    item.setBackground(QColor(color_map[r['category']]))
                self.result_table.setItem(row, col, item)

    # ---------- 删除重复文件 ----------

    def get_duplicate_paths(self):
        """新文件组中与旧文件哈希相同的文件（改名同内容 + 完全相同）"""
        return [r['new_path'] for r in self.results
                if r['category'] in (CAT_RENAMED, CAT_IDENTICAL)]

    def delete_duplicates(self):
        if not self.results:
            QMessageBox.warning(self, '提示', '请先点击"开始校对"完成校对')
            return

        dup_paths = self.get_duplicate_paths()
        if not dup_paths:
            QMessageBox.information(self, '提示', '新文件组中没有与旧文件内容相同的文件，无需删除')
            return

        # 删除前确认：列出受影响文件
        preview = '\n'.join(dup_paths[:15])
        more = f'\n... 等共 {len(dup_paths)} 个文件' if len(dup_paths) > 15 else ''
        method = '移入系统回收站（可在回收站还原）' if HAS_SEND2TRASH else '直接删除（未安装 send2trash，不可还原！）'
        reply = QMessageBox.question(
            self, '确认删除',
            f'⚠️ 即将删除新文件组中 {len(dup_paths)} 个与旧文件内容完全相同的文件：\n\n'
            f'{preview}{more}\n\n'
            f'删除方式：{method}\n\n'
            f'确定要继续吗？',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return

        success, failed = 0, []
        for path in dup_paths:
            try:
                if HAS_SEND2TRASH:
                    send2trash(path)
                else:
                    os.remove(path)
                success += 1
            except Exception as e:
                failed.append(f'{path}: {e}')

        # 从结果和列表中移除已删除项
        deleted_set = set(dup_paths)
        self.results = [r for r in self.results if r['new_path'] not in deleted_set]
        self.fill_result_table()
        for i in range(self.right_list.count() - 1, -1, -1):
            if self.right_list.item(i).text() in deleted_set:
                self.right_list.takeItem(i)

        msg = f'成功删除 {success} 个文件'
        if failed:
            msg += f'，失败 {len(failed)} 个：\n' + '\n'.join(failed[:5])
        QMessageBox.information(self, '删除完成', msg)
        self.statusBar().showMessage(msg)

    # ---------- CSV 导出 ----------

    def _default_csv_name(self, prefix):
        ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        return f'{prefix}_{ts}.csv'

    def export_csv(self):
        """导出改名对比表：A2=旧文件名, B2=新文件名, C2=哈希值（仅文件名不一致的）"""
        if not self.full_results:
            QMessageBox.warning(self, '提示', '请先点击"开始校对"完成校对')
            return

        # 用完整快照导出：删除重复文件不影响这里，删完照样能导
        renamed = [r for r in self.full_results if r['category'] == CAT_RENAMED]
        if not renamed:
            QMessageBox.information(self, '提示', '没有发现"文件名不同但内容相同"的文件')
            return

        default_name = self._default_csv_name('新旧文件名对比')
        path, _ = QFileDialog.getSaveFileName(
            self, '保存 CSV', os.path.join(os.path.expanduser('~'), default_name),
            'CSV 文件 (*.csv)')
        if not path:
            return

        # utf-8-sig：带 BOM，Excel 直接打开中文不乱码
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['旧文件名', '新文件名', '哈希值'])  # 第 1 行表头
            for r in renamed:  # 从第 2 行（A2/B2/C2）开始
                writer.writerow([
                    os.path.basename(r['old_path']),
                    os.path.basename(r['new_path']),
                    r['hash']])

        QMessageBox.information(
            self, '导出成功',
            f'已导出 {len(renamed)} 条"改名同内容"记录到：\n{path}\n\n'
            f'格式：A列=旧文件名，B列=新文件名，C列=哈希值')
        self.statusBar().showMessage(f'CSV 已导出: {path}')

    def export_full_report(self):
        """导出全部校对结果的完整报告（基于完整快照，删除后仍可导出）"""
        if not self.full_results:
            QMessageBox.warning(self, '提示', '请先点击"开始校对"完成校对')
            return

        default_name = self._default_csv_name('哈希校对完整报告')
        path, _ = QFileDialog.getSaveFileName(
            self, '保存完整报告', os.path.join(os.path.expanduser('~'), default_name),
            'CSV 文件 (*.csv)')
        if not path:
            return

        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['校对结论', '旧文件名', '新文件名',
                             '旧文件完整路径', '新文件完整路径', '哈希值'])
            for r in self.full_results:
                writer.writerow([
                    CATEGORY_LABELS[r['category']],
                    os.path.basename(r['old_path']) if r['old_path'] else '',
                    os.path.basename(r['new_path']),
                    r['old_path'], r['new_path'], r['hash']])

        QMessageBox.information(self, '导出成功', f'完整报告已导出到：\n{path}')
        self.statusBar().showMessage(f'完整报告已导出: {path}')

    # ---------- 复制真正的新文件 ----------

    def copy_new_files(self):
        """只复制哈希与旧文件不同的"真正新文件"到目标文件夹"""
        target_dir = self.target_path.text()
        if not target_dir or not os.path.exists(target_dir):
            QMessageBox.warning(self, '警告', '请选择有效的目标文件夹')
            return

        if not self.results:
            QMessageBox.warning(self, '提示', '请先点击"开始校对"完成校对')
            return

        new_paths = [r['new_path'] for r in self.results if r['category'] == CAT_NEW]
        if not new_paths:
            QMessageBox.information(self, '提示', '没有真正的新文件可复制（新文件组里的文件全部与旧文件内容相同）')
            return

        for file_path in new_paths:
            try:
                dest_path = os.path.join(target_dir, os.path.basename(file_path))
                shutil.copy2(file_path, dest_path)
            except Exception as e:
                QMessageBox.critical(self, '复制失败', f'无法复制 {file_path}: {e}')
                return

        QMessageBox.information(self, '完成', f'成功复制 {len(new_paths)} 个真正的新文件到目标文件夹')


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = FolderComparisonApp()
    window.show()
    sys.exit(app.exec_())
