# PyInstaller recipe for the per-system program: Python and Pillow with packaging/launcher.py.
# It holds nothing of the patch; that is dist/mm3t-english-data.zip (packaging/make_data.py).
#   pip install pyinstaller pillow
#   pyinstaller --noconfirm --distpath dist --workpath build/pyinstaller packaging/patcher.spec
# The tools are not inside, so the packager cannot see what they import: the list is read from
# their source here. A later data package that imports a module not in this list needs a new
# program as well.
import ast, glob, os
ROOT = os.path.dirname(SPECPATH)
local = {os.path.basename(f)[:-3] for f in glob.glob(os.path.join(ROOT, 'tools', '*.py'))}
needed = set()
for f in glob.glob(os.path.join(ROOT, 'tools', '*.py')):
    for node in ast.walk(ast.parse(open(f, encoding='utf-8').read())):
        if isinstance(node, ast.Import): needed |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module: needed |= {node.module} | {node.module + '.' + a.name for a in node.names}
needed = sorted(m for m in needed if m.split('.')[0] not in local and m.split('.')[0] != 'numpy' and not m.startswith('PIL.') or m in ('PIL.Image', 'PIL.ImageDraw', 'PIL.ImageFont', 'PIL.ImageFilter'))
a = Analysis([os.path.join(ROOT, 'packaging', 'launcher.py')], hiddenimports=needed + ['PIL.Image', 'PIL.ImageDraw', 'PIL.ImageFont', 'PIL.ImageFilter', 'PIL.PngImagePlugin'],
             excludes=['numpy', 'tkinter'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='mm3t-english-patcher', console=True, upx=False)
