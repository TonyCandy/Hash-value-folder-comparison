# Folder Hash Compare

一个用于比较文件夹哈希值的工具，帮助用户快速找出两个文件夹之间的差异文件。

## 功能特点
- 计算文件夹内所有文件的哈希值
- 对比两个文件夹的哈希值差异
- 生成差异报告
- 支持多种哈希算法
- 可导出对比结果

## 安装方法

### 从源码运行
1. 克隆本仓库
```bash
git clone https://github.com/yourusername/folder-hash-compare.git
cd folder-hash-compare
```

2. 安装依赖
```bash
pip install -r requirements.txt
```

3. 运行程序
```bash
python folder_comparison.py
```

### 直接使用可执行文件
从`dist`目录下载`FolderHashCompare.exe`直接运行，无需安装Python环境。

## 使用方法
1. 选择要比较的两个文件夹
2. 选择哈希算法（默认MD5）
3. 点击"开始比较"按钮
4. 查看结果报告

## 项目结构
- `folder_comparison.py`: 主程序文件
- `requirements.txt`: 依赖包列表
- `icon.py`, `icon_rc.py`: 图标相关文件
- `build/`, `dist/`: 打包相关文件

## 许可证
[MIT](LICENSE)