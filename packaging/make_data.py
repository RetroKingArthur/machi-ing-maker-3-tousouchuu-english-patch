"""Write the two translation packages, the same for every system: dist/mm3t-english-data.zip (the
translation alone) and dist/mm3t-english-data-plus.zip (with the town information the patch adds).
They differ in one file, edition.txt, which tools/patch_iso.py reads.
  python3 packaging/make_data.py
Inside, under mm3t-english-data/: the tools the build runs, the translated texts (data/text/), the
font, menu icon and redrawn interface art (data/) and a README. The
per-system programs (packaging/launcher.py) look for this file next to themselves; it also
works from source: unpack it and run python3 tools/patch_iso.py your.iso inside."""
import glob, os, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
sys.path.insert(0, 'tools'); import patch_iso
files = ['tools/%s.py' % m for m in patch_iso.BUILD_TOOLS + ['tex_scan', 'eboot_decrypt', 'runner', 'patch_iso']]
files += ['requirements.txt', 'LICENSE']
files += sorted(f for f in glob.glob('data/**', recursive=True) if os.path.isfile(f) and '__pycache__' not in f)
os.makedirs('dist', exist_ok=True)
for edition, out in (('plain', 'dist/mm3t-english-data.zip'), ('plus', 'dist/mm3t-english-data-plus.zip')):
    assert edition in patch_iso.EDITIONS
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files: z.write(f, 'mm3t-english-data/' + f)
        z.write('packaging/README.txt', 'mm3t-english-data/README.txt')
        z.writestr('mm3t-english-data/edition.txt', edition + '\n')
    print('%s: %d files, %d bytes' % (out, len(files) + 2, os.path.getsize(out)))
