# Native Windows/Linux single-file build. See README.md for build commands.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH)
pygame_data, pygame_binaries, pygame_imports = collect_all('pygame')
a = Analysis(
    [str(root / 'main.py')],
    pathex=[str(root)],
    binaries=pygame_binaries,
    datas=pygame_data + [
        (str(root / 'stargate_sg1_adress_glyphs.ttf'), '.'),
        (str(root / 'BankGothic Bold.ttf'), '.'),
        *[(str(root / name), '.') for name in ('atlantis-glyphs.ttf', 'atlantis-glyphs-readme.txt')
          if (root / name).is_file()],
        # Custom videos remain external: avoid bundling multi-gigabyte footage.
        *[(str(path), 'media/' + path.name) for path in (root / 'media').iterdir()
          if path.is_dir() and path.name not in ('video', 'videos')],
    ],
    hiddenimports=pygame_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='StargateDialer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
