# Folder Hash Compare —— 文件夹哈希校对工具 v2

针对「客户更新图纸却不告诉你改了哪、只改了文件名里的日期后缀」这一痛点的哈希校对工具。

核心能力：**按内容哈希（而非文件名）判断谁是真正的新文件**——文件名随便改，内容没变一眼就能看穿。

## 功能特点

- **旧文件（样本索引根）**：导入你手上已有的、确认过的文件集合作为比对基准
- **新文件（待校对）**：导入客户发来的新一批文件
- **哈希校对**：支持 MD5 / SHA1 / SHA256，自动把新文件分成三类：
  - 🔴 **真正的新文件 / 已修改**：哈希不在旧文件中 → 这才是需要重点看的
  - 🟡 **改名同内容**：文件名变了（比如加了日期后缀）但内容一模一样
  - 🟢 **完全相同**：文件名和内容都没变，纯粹重发
- **快捷删除重复**：一键删除新文件组中与旧文件哈希相同的文件（优先移入回收站，可还原；删除前列出完整清单需确认）
- **导出 CSV（新旧文件名对比）**：只导出「文件名不一致但内容相同」的记录，格式为第 1 行表头，A2=旧文件名、B2=新文件名、C2=哈希值（utf-8-sig 编码，Excel 直接打开不乱码）
- **导出完整报告 CSV**：全部校对结果（含分类、新旧完整路径、哈希值）
- **复制真正的新文件**：把哈希与旧文件不同的文件单独复制到目标文件夹（保留 v1 功能，但只复制真正的新文件）

## 典型场景

客户发来一批"新图纸"，文件名全带新日期后缀，但没人告诉你到底改了哪几张：

1. 旧图纸文件夹 → 添加为「旧文件（样本索引根）」
2. 客户新文件夹 → 添加为「新文件（待校对）」
3. 点「开始校对」→ 红色行就是真正改过/新增的图纸
4. 黄色/绿色行（改名同内容、完全相同）→ 点「删除重复文件」清理
5. 需要给客户回执时 → 点「导出 CSV」拿到新旧文件名对照表

## 安装方法

### 从源码运行
```bash
git clone https://github.com/TonyCandy/Hash-value-folder-comparison.git
cd Hash-value-folder-comparison
pip install -r requirements.txt
python folder_comparison.py
```

### 直接使用可执行文件
从 `dist` 目录下载 `FolderHashCompare.exe` 直接运行，无需安装 Python 环境。

## 使用方法
1. 左侧添加「旧文件（样本索引根）」
2. 右侧添加「新文件（待校对）」
3. 选择哈希算法（默认 SHA256，推荐；MD5 速度更快）
4. 点击「开始校对」
5. 根据颜色分类查看结果，执行删除 / 导出 CSV / 复制新文件

## 安全说明
- 删除操作**优先移入系统回收站**（依赖 `send2trash`），可随时还原
- 删除前会弹出完整文件清单要求二次确认
- 本工具除明确执行的删除/复制外，不做任何文件改动

## 类似项目（GitHub）
- [LenKiMo/dircompare](https://github.com/LenKiMo/dircompare/) —— 双文件夹内容比对（SHA-1/SHA-256），文件名不同也能配对，CLI/网页/GUI 全形态，只读不删
- [haotianfei/DupFinder](https://github.com/haotianfei/DupFinder) —— 按大小+哈希查重的 CLI，支持"异名重复"审批闭环、移入回收目录、一键回滚
- [cumulus13/dfind](https://github.com/cumulus13/dfind) —— 两文件夹间 SHA256 查重命令行工具
- [ChangWencai/findSameFile](https://github.com/ChangWencai/findSameFile) —— PyQt6 重复文件查找器，回收站安全删除、CSV/JSON/HTML 报告、缓存加速

## 项目结构
- `folder_comparison.py`: 主程序文件
- `requirements.txt`: 依赖包列表
- `icon.py`, `icon_rc.py`: 图标相关文件
- `build/`, `dist/`: 打包相关文件

## 许可证
[MIT](LICENSE)
