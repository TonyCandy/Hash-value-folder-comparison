# 代码实现左侧旧文件和右侧新文件的哈希值对比，如果有新文件就可以复制导出到目标文件夹。
# 该代码使用PyQt5实现了一个图形界面应用程序，用于比较两个文件夹中的文件哈希值，并允许用户复制新文件到指定的目标文件夹。
import sys
import os
import hashlib
import shutil
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, 
                            QListWidget, QPushButton, QFileDialog, QLabel, QProgressBar, 
                            QMessageBox, QLineEdit, QFrame)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QDragEnterEvent, QDropEvent, QIcon

import base64


class HashCalculator(QThread):
    progress_updated = pyqtSignal(int)
    hash_calculated = pyqtSignal(str, str)
    completed = pyqtSignal(dict)

    def __init__(self, file_paths):
        super().__init__()
        self.file_paths = file_paths
        self.hash_results = {}
        self.running = True

    def run(self):
        total = len(self.file_paths)
        for i, file_path in enumerate(self.file_paths):
            if not self.running: break
            try:
                file_hash = self.calculate_hash(file_path)
                self.hash_results[file_path] = file_hash
                self.hash_calculated.emit(file_path, file_hash)
                self.progress_updated.emit(int((i+1)/total * 100))
            except Exception as e:
                print(f"Error calculating hash for {file_path}: {e}")
        self.completed.emit(self.hash_results)

    def calculate_hash(self, file_path, block_size=65536):
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            while chunk := f.read(block_size):
                sha256.update(chunk)
        return sha256.hexdigest()

    def stop(self):
        self.running = False

class FileListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QListWidget.ExtendedSelection)

    def add_item_with_subitems(self, path):
        if os.path.isdir(path):
            for root, dirs, files in os.walk(path):
                for file in files:
                    file_path = os.path.join(root, file)
                    self.addItem(file_path)
        else:
            self.addItem(path)

class FolderComparisonApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.left_files = {}
        self.right_files = {}
        self.initUI()

    def initUI(self):
        self.setWindowTitle('文件夹哈希对比工具')
        self.setGeometry(100, 100, 900, 700)
        self.setStyleSheet("background-color: #f0f0f0;")
        
        # 设置窗口图标
        import sys
        import os
        from PyQt5.QtGui import QIcon
        
        # 获取资源文件路径
        def resource_path(relative_path):
            if hasattr(sys, '_MEIPASS'):
                return os.path.join(sys._MEIPASS, relative_path)
            return os.path.join(os.path.abspath("."), relative_path)
        
        # 直接加载ico文件
        icon_path = resource_path("app.ico")
        self.setWindowIcon(QIcon(icon_path))

        # 创建中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # 顶部控制面板
        control_panel = self.create_control_panel()
        main_layout.addWidget(control_panel)

        # 底部文件面板
        file_panel = QWidget()
        file_layout = QHBoxLayout(file_panel)

        # 左侧面板 - 已有文件
        left_panel = self.create_panel('已有文件', '左侧')
        self.left_list = left_panel.findChild(FileListWidget)
        self.left_progress = left_panel.findChild(QProgressBar)

        # 右侧面板 - 新文件
        right_panel = self.create_panel('新文件', '右侧')
        self.right_list = right_panel.findChild(FileListWidget)
        self.right_progress = right_panel.findChild(QProgressBar)

        file_layout.addWidget(left_panel, 1)
        file_layout.addWidget(right_panel, 1)
        main_layout.addWidget(file_panel, 1)

        # 状态栏
        self.statusBar().showMessage('就绪')

    def create_panel(self, title, side):
        panel = QWidget()
        panel.setStyleSheet("background-color: white; border-radius: 5px; padding: 10px;")
        layout = QVBoxLayout(panel)

        # 标题
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-weight: bold; font-size: 16px; color: #333;")
        layout.addWidget(title_label)

        # 文件列表
        file_list = FileListWidget()
        file_list.setStyleSheet("border: 1px solid #ddd; border-radius: 3px;")
        layout.addWidget(file_list)

        # 进度条
        progress_bar = QProgressBar()
        progress_bar.setTextVisible(True)
        progress_bar.setStyleSheet("QProgressBar { border: 1px solid #ddd; border-radius: 3px; height: 1px;  }")
        layout.addWidget(progress_bar)

        # 添加按钮
        add_btn = QPushButton(f'添加{title}')
        add_btn.setStyleSheet("padding: 10px; background-color: #4CAF50; color: white;")
        add_btn.clicked.connect(lambda: self.add_files(side))
        clear_btn = QPushButton('清空列表')
        clear_btn.setStyleSheet("padding: 10px; background-color: #f44336; color: white;")
        clear_btn.clicked.connect(lambda: file_list.clear())

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(clear_btn)
        layout.addLayout(btn_layout)

        # 添加分割线
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        line.setStyleSheet("color: #ddd;")
        layout.addWidget(line)

        return panel

    def create_control_panel(self):
        panel = QWidget()
        layout = QHBoxLayout(panel)
        layout.setAlignment(Qt.AlignCenter)

        # 对比按钮
        compare_btn = QPushButton('开始对比')
        compare_btn.setStyleSheet("font-size: 16px; padding: 10px; background-color: #4CAF50; color: white; border-radius: 5px;")
        compare_btn.clicked.connect(self.start_comparison)
        layout.addWidget(compare_btn)

        # 目标文件夹选择
        target_layout = QHBoxLayout()
        target_label = QLabel('目标文件夹:')
        self.target_path = QLineEdit()
        self.target_path.setStyleSheet("padding: 5px;")
        browse_btn = QPushButton('浏览...')
        browse_btn.setStyleSheet("padding: 10px;")
        browse_btn.clicked.connect(self.browse_target)

        target_layout.addWidget(target_label)
        target_layout.addWidget(self.target_path)
        target_layout.addWidget(browse_btn)

        # 复制按钮
        copy_btn = QPushButton('复制新文件')
        copy_btn.setStyleSheet("font-size: 16px; padding: 10px; background-color: #2196F3; color: white; border-radius: 5px;")
        copy_btn.clicked.connect(self.copy_new_files)
        target_layout.addWidget(copy_btn)

        # 打开目标文件夹按钮
        open_btn = QPushButton('打开目标文件夹')
        open_btn.setStyleSheet("padding: 10px;")
        open_btn.clicked.connect(self.open_target_folder)
        target_layout.addWidget(open_btn)

        layout.addLayout(target_layout)

        return panel

    def add_files(self, side):
        file_list = self.left_list if side == '左侧' else self.right_list
        dir_path = QFileDialog.getExistingDirectory(self, f'选择{side}文件夹', os.path.expanduser('~'))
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

    def start_comparison(self):
        # 获取左右两侧的文件路径
        left_paths = [self.left_list.item(i).text() for i in range(self.left_list.count())]
        right_paths = [self.right_list.item(i).text() for i in range(self.right_list.count())]

        if not left_paths or not right_paths:
            QMessageBox.warning(self, '警告', '请确保左右两侧都添加了文件或文件夹')
            return

        # 计算左侧哈希
        self.left_calculator = HashCalculator(left_paths)
        self.left_calculator.progress_updated.connect(self.left_progress.setValue)
        self.left_calculator.completed.connect(self.on_left_hash_completed)
        self.left_calculator.start()

        # 计算右侧哈希
        self.right_calculator = HashCalculator(right_paths)
        self.right_calculator.progress_updated.connect(self.right_progress.setValue)
        self.right_calculator.completed.connect(self.on_right_hash_completed)
        self.right_calculator.start()

    def on_left_hash_completed(self, results):
        self.left_files = results
        self.check_comparison_ready()

    def on_right_hash_completed(self, results):
        self.right_files = results
        self.check_comparison_ready()

    def check_comparison_ready(self):
        if self.left_files and self.right_files:
            self.find_new_files()
            self.statusBar().showMessage('哈希计算完成，已找到新文件')

    def find_new_files(self):
        # 使用哈希值作为判断依据，忽略文件路径差异
        left_hash_set = set(self.left_files.values())
        self.new_files = []

        for path, hash_val in self.right_files.items():
            if hash_val not in left_hash_set:
                self.new_files.append(path)

        QMessageBox.information(self, '对比结果', f'找到 {len(self.new_files)} 个新文件或修改过的文件')

    def copy_new_files(self):
        target_dir = self.target_path.text()
        if not target_dir or not os.path.exists(target_dir):
            QMessageBox.warning(self, '警告', '请选择有效的目标文件夹')
            return

        if not hasattr(self, 'new_files') or not self.new_files:
            QMessageBox.information(self, '提示', '没有找到新文件可复制')
            return

        for file_path in self.new_files:
            try:
                dest_path = os.path.join(target_dir, os.path.basename(file_path))
                shutil.copy2(file_path, dest_path)
            except Exception as e:
                QMessageBox.critical(self, '复制失败', f'无法复制 {file_path}: {str(e)}')
                return

        QMessageBox.information(self, '完成', f'成功复制 {len(self.new_files)} 个文件到目标文件夹')

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = FolderComparisonApp()
    window.show()
    sys.exit(app.exec_())