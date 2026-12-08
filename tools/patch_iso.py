#!/usr/bin/env python3
"""Build the English disc image from your own copy of the game. This is the one command to run.

  python3 tools/patch_iso.py ORIGINAL.iso [--out ENGLISH.iso] [--plain | --plus]

There are two editions. "Plus" is the translation with the town information the patch adds
(the second bubble on buildings, the extra Town Info figures, opening hours and so on). "Plain"
is the translation alone, the game as it was made. From source the default is plus; a data
package says which it is in its file edition.txt (packaging/make_data.py makes one of each).

All it needs is ORIGINAL.iso, your own dump of the game (ULJS00242). The result is written next
to it as ORIGINAL-patched.iso. From source this needs Python 3.10+ and Pillow
(pip install -r requirements.txt). The packaged patcher (packaging/: a small program per
system with Python inside, plus one data package with these tools and the translation) runs
this same script: drop the ISO on the program, or start it and give the path when asked. It
needs nothing installed and leaves nothing behind but the new image.

What it does:
  - checks the image against the SHA-1 of the dump the patch was made for;
  - takes the files the tools need out of the image into extracted/;
  - decrypts the game's executable (tools/eboot_decrypt.py; the one on the disc is encrypted)
    and checks the result;
  - runs tools/build_all.py (text, font, added code, textures) into build/;
  - writes the patched image, without the firmware update the disc carries and without the
    padding between its files (about 40 MB instead of 147), and prints its SHA-1.

The result has a decrypted executable, so a real PSP needs custom firmware to run it; PPSSPP
runs it as it is."""
import argparse, hashlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import iso_tool, eboot_decrypt, runner

FROZEN = runner.FROZEN                           # the packaged patcher
if FROZEN:
    import warnings; warnings.simplefilter('ignore')     # library notices mean nothing to the person running it
# Where the translation data is and where the working files (extracted/, build/) go: the top of
# the repository, or, in the packaged patcher, the temporary copy its launcher made (removed at the end).
ROOT = os.environ.get('MM3T_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD_TOOLS = ['dlg_tool', 'sys_tool', 'ui_tool', 'nam_tool', 'bld_tool', 'ovl_tool', 'itm_tool', 'msn_tool', 'make_save_icons', 'pad_tool',
               'lay_tool', 'pgf_tool', 'font_tool', 'code_tool', 'tex_tool', 'sfo_tool', 'iso_tool', 'build_all']

ISO_SHA1 = 'cddb8a7dfba97462f7526a7c79b41ffba41337ff'       # the dump the patch was made for
EBOOT_SHA1 = '873bb9cb706d1e8628b401f96ad9372a6a8be006'     # the decrypted executable (the same file PPSSPP's dump option writes)
EBOOT_NAME = 'ULJS00242_EBOOT.BIN'
EXTRACT = ['PSP_GAME/USRDIR/archive1.arc', 'PSP_GAME/PARAM.SFO', 'PSP_GAME/ICON0.PNG', 'PSP_GAME/ICON1.PMF', 'PSP_GAME/SYSDIR/EBOOT.BIN']
REPLACE = ['PSP_GAME/USRDIR/archive1.arc=build/archive1.arc', 'PSP_GAME/SYSDIR/EBOOT.BIN=build/BOOT.BIN',
           'PSP_GAME/SYSDIR/BOOT.BIN=build/BOOT.BIN', 'PSP_GAME/PARAM.SFO=build/PARAM.SFO',
           'PSP_GAME/ICON0.PNG=data/icon/ICON0.PNG', 'PSP_GAME/ICON1.PMF=data/icon/ICON1.PMF']     # the PSP menu's icon and clip
EDITIONS = {'plain': 'translation only', 'plus': 'translation and added town information'}
DROP = ['PSP_GAME/SYSDIR/UPDATE']                      # the firmware update the disc carries (29 MB): nothing uses it
def sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''): h.update(chunk)
    return h.hexdigest()

def selftest():
    """Check that the program is complete: every tool loads and the translation data is there."""
    import importlib.util, glob
    from PIL import Image, ImageDraw, ImageFont
    missing = [m for m in BUILD_TOOLS if importlib.util.find_spec(m) is None]
    missing += [f for f in ('data/text/dialogue.json', 'data/text/ui.json', 'data/text/sysmsg.json', 'data/text/names.json', 'data/text/buildings.json', 'data/text/items.json', 'data/text/missions.json',
                            'data/text/overlay.json', 'data/font/spec.json', 'data/icon/ICON0.PNG', 'data/icon/ICON1.PMF') if not os.path.isfile(f)]
    if not glob.glob('data/textures/*.png'): missing.append('data/textures/*.png')
    ImageFont.truetype('data/font/MPLUSRounded1c-Medium.ttf', 18)
    if missing: sys.exit('SELF-TEST FAILED, missing: ' + ', '.join(missing))
    print('self-test passed: %d tools, data present' % len(BUILD_TOOLS))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('iso', nargs='?', help='your original disc image')
    ap.add_argument('--out', help='where to write the English image (default: next to the original, NAME-patched.iso)')
    ap.add_argument('--plain', action='store_true', help='the translation alone, without the added town information')
    ap.add_argument('--plus', action='store_true', help='the translation with the added town information (the default from source)')
    ap.add_argument('--force', action='store_true', help='go on even if the image is not the known dump')
    ap.add_argument('--selftest', action='store_true', help='check that the program is complete, then stop')
    a = ap.parse_args()
    asked = False
    if not a.iso and not a.selftest:
        if not FROZEN: ap.error('give the path of your original disc image')
        print('English patch for Machi-ing Maker 3 x Tousouchuu (PSP, ULJS00242)\n')
        a.iso = input('Drag your original ISO file onto this window and press Enter:\n> ').strip().strip('"\'').replace('\\ ', ' '); asked = True
    iso = os.path.abspath(a.iso) if a.iso else None
    out = os.path.abspath(a.out) if a.out else iso and os.path.splitext(iso)[0] + '-patched.iso'
    os.chdir(ROOT)                                  # the tools use paths from the repository's top
    if a.selftest: return selftest()
    edition = 'plain' if a.plain else 'plus' if a.plus else open('edition.txt').read().strip() if os.path.isfile('edition.txt') else 'plus'
    if edition not in EDITIONS: sys.exit('ERROR: edition.txt says %r; it must be plain or plus' % edition)
    os.environ['MM3T_EXTRAS'] = '1' if edition == 'plus' else '0'     # read by the tools (dlg_tool, ui_tool, lay_tool, code_tool)
    print('edition: %s (%s)' % (edition, EDITIONS[edition]))
    if not os.path.isfile(iso): sys.exit('ERROR: %s not found' % iso)
    got = sha1(iso)
    if got == ISO_SHA1: print('disc image: %s, SHA-1 matches' % iso)
    elif a.force: print('WARNING: the disc image has SHA-1 %s, not %s; going on because of --force' % (got, ISO_SHA1))
    else: sys.exit('ERROR: %s has SHA-1 %s; the patch was made for %s.\nIs this the original, unpatched game? Use --force to try anyway (the tools patch fixed addresses, so a different version will probably not work).' % (iso, got, ISO_SHA1))
    with open(iso, 'rb') as f:
        for path in EXTRACT:
            _, lba, size = iso_tool.find(f, path); f.seek(lba * iso_tool.SEC); data = f.read(size)
            dest = os.path.join('extracted', path); os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, 'wb').write(data); print('extracted %-34s %10d bytes' % (path, size))
    try: plain = eboot_decrypt.decrypt(open('extracted/PSP_GAME/SYSDIR/EBOOT.BIN', 'rb').read())
    except ValueError as e: sys.exit('ERROR: could not decrypt the executable: %s' % e)
    got = hashlib.sha1(plain).hexdigest()
    if got != EBOOT_SHA1 and not a.force: sys.exit('ERROR: the decrypted executable has SHA-1 %s; the patch was made for %s.' % (got, EBOOT_SHA1))
    open(EBOOT_NAME, 'wb').write(plain); print('decrypted the executable -> %s (%d bytes, SHA-1 %s)' % (EBOOT_NAME, len(plain), 'matches' if got == EBOOT_SHA1 else got))
    os.makedirs('build', exist_ok=True)
    print('building the English files (about a minute)...', flush=True)
    runner.run('tools/build_all.py', quiet=FROZEN)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    runner.run('tools/iso_tool.py', 'build', iso, out, *REPLACE, *(x for path in DROP for x in ('--drop', path)), quiet=FROZEN)
    print('\nDone: %s\n  %d bytes, SHA-1 %s' % (out, os.path.getsize(out), sha1(out)))
    return asked

if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        try: stream.reconfigure(errors='replace')       # a console that cannot show a character must not stop the build
        except Exception: pass
    # started by a double click or by dropping a file on it: keep the window open at the end
    wait = FROZEN and len(sys.argv) < 3 and not any(x.startswith('--') for x in sys.argv[1:]) and sys.stdin is not None and sys.stdin.isatty()
    def pause():
        try: input('\nPress Enter to close.')
        except EOFError: pass
    try: main()
    except SystemExit as e:
        if e.code not in (None, 0): print(e.code if isinstance(e.code, str) else 'stopped (%s)' % e.code)
        if wait: pause()
        sys.exit(0 if e.code in (None, 0) else 1)
    except Exception as e:
        if not FROZEN: raise
        print('ERROR: %s' % e)
        if wait: pause()
        sys.exit(1)
    if wait: pause()
