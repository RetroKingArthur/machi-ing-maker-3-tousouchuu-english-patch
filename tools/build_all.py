"""Run the whole build in order and refresh the PPSSPP game folder.
  python3 tools/build_all.py [dlg_tool options, e.g. --width 36 --lines 3]
1. dialogue (dlg_tool.py build, from the original files)   2. system strings + dialog settings (sys_tool.py)
3. interface strings + lookup patch (ui_tool.py)           4. every PNG in data/textures/ (tex_tool.py import)
5. English title in PARAM.SFO (sfo_tool.py)                6. copy into game_patched/ if it exists"""
import glob, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import runner
CUSTOM_FONT = True     # embed and load our own font (data/font/spec.json); needs LATIN_FONT, since it has no fullwidth characters
LATIN_FONT = True      # False keeps the PSP's Japanese font (and the fullwidth colon, wide space and mission symbols)
EBOOT = 'ULJS00242_EBOOT.BIN'; ARC = 'extracted/PSP_GAME/USRDIR/archive1.arc'; OUT = 'build'
def run(*cmd):
    print('>', ' '.join(cmd), flush=True); runner.run(*cmd)
run('tools/dlg_tool.py', 'build', EBOOT, ARC, 'data/text/dialogue.json', OUT, *sys.argv[1:])
run('tools/sys_tool.py', 'apply', OUT + '/archive1.arc', OUT + '/BOOT.BIN', 'data/text/sysmsg.json')
run('tools/ui_tool.py', 'apply', OUT + '/archive1.arc', OUT + '/BOOT.BIN', 'data/text/ui.json')
run('tools/nam_tool.py', 'apply', OUT + '/archive1.arc', OUT + '/BOOT.BIN', 'data/text/names.json')
run('tools/bld_tool.py', 'apply', OUT + '/archive1.arc', 'data/text/buildings.json')
run('tools/ovl_tool.py', 'apply', OUT + '/archive1.arc', 'data/text/overlay.json', OUT + '/BOOT.BIN')
run('tools/itm_tool.py', 'apply', OUT + '/archive1.arc', 'data/text/items.json')
run('tools/msn_tool.py', 'apply', OUT + '/archive1.arc', 'data/text/missions.json', *(['--ascii'] if LATIN_FONT else []))
run('tools/make_save_icons.py', 'apply', OUT + '/archive1.arc')        # data/icon/save0-3.png
run('tools/pad_tool.py', 'apply', OUT + '/BOOT.BIN')
run('tools/lay_tool.py', 'apply', OUT + '/BOOT.BIN')
if CUSTOM_FONT: run('tools/pgf_tool.py', 'build', 'data/font/spec.json', OUT + '/custom.pgf')
run('tools/font_tool.py', 'apply', OUT + '/BOOT.BIN', *(['--latin'] if LATIN_FONT else []), *(['--custom', OUT + '/custom.pgf'] if CUSTOM_FONT else []))
if CUSTOM_FONT: run('tools/code_tool.py', 'apply', OUT + '/BOOT.BIN')      # lives in the spare tail of the font area
for png in sorted(glob.glob('data/textures/*.png')):
    run('tools/tex_tool.py', 'import', OUT + '/archive1.arc', os.path.basename(png)[:-4], png)
run('tools/sfo_tool.py', 'set', 'extracted/PSP_GAME/PARAM.SFO', OUT + '/PARAM.SFO', 'TITLE', 'City Maker 3 \u00d7 On the Run')     # as on the title logo
if os.path.isdir('game_patched/PSP_GAME'):
    shutil.copy(OUT + '/PARAM.SFO', 'game_patched/PSP_GAME/PARAM.SFO')
    shutil.copy(OUT + '/archive1.arc', 'game_patched/PSP_GAME/USRDIR/archive1.arc')
    for n in ('EBOOT.BIN', 'BOOT.BIN'): shutil.copy(OUT + '/BOOT.BIN', 'game_patched/PSP_GAME/SYSDIR/' + n)
    print('game_patched/ updated')
