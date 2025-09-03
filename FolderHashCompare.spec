# -*- mode: python ; coding: utf-8 -*-
# 将ICO图标通过Base64编码嵌入主程序并实现标题栏/任务栏图标显示的方法可描述为： Base64图标资源内联法

block_cipher = None

# 排除不必要的库
excluded_modules = [
    'matplotlib', 'pandas', 'numpy', 'scipy', 'tkinter'
]

a = Analysis(
    ['folder_comparison.py'],
    pathex=['e:\\AI\\AI编程-哈希值文件夹集对比'],
    binaries=[],
    datas=[('app.ico', '.'), ('icon_rc.py', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    excludes=excluded_modules,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# 单文件打包配置
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='FolderHashCompare',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # 禁用UPX压缩以提高启动速度
    runtime_tmpdir=None,
    console=False,  # 无控制台窗口
    icon='app.ico',  # 使用app.ico作为图标
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    onefile=True,  # 单文件打包
)