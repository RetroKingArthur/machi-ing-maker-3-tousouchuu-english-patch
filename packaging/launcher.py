"""The program in the per-system downloads: Python and Pillow, and nothing of the patch itself.
The patch (the tools and the translation data) is the separate package mm3t-english-data.zip,
the same for every system. This finds that package next to the program (as the zip or
unpacked), copies it to a temporary folder, runs its tools/patch_iso.py there and removes the
folder at the end. A new translation therefore needs only a new data package."""
import glob, os, runpy, shutil, sys, tempfile, zipfile

NAME = 'mm3t-english-data'

def find():
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
    for base in dict.fromkeys((here, os.getcwd())):
        d = os.path.join(base, NAME)
        if os.path.isfile(os.path.join(d, 'tools', 'patch_iso.py')): return d
        z = sorted(glob.glob(os.path.join(base, NAME + '*.zip')))
        if z: return z[-1]
    return None

def stop(msg):
    print(msg)
    if len(sys.argv) < 3 and sys.stdin is not None and sys.stdin.isatty():
        try: input('\nPress Enter to close.')
        except EOFError: pass
    sys.exit(1)

if __name__ == '__main__':
    src = find()
    if not src:
        stop('The translation package was not found.\nDownload %s.zip and put it in the same folder as this program (no need to unpack it).' % NAME)
    work = tempfile.mkdtemp(prefix='mm3t-')
    try:
        if os.path.isdir(src): shutil.copytree(src, os.path.join(work, NAME))
        else:
            try:
                with zipfile.ZipFile(src) as z: z.extractall(work)
            except zipfile.BadZipFile: stop('%s is damaged; download it again.' % src)
        root = os.path.join(work, NAME)
        if not os.path.isfile(os.path.join(root, 'tools', 'patch_iso.py')): stop('%s is not the translation package.' % src)
        os.environ['MM3T_ROOT'] = root; sys.path.insert(0, os.path.join(root, 'tools'))
        sys.argv[0] = os.path.join(root, 'tools', 'patch_iso.py')
        runpy.run_module('patch_iso', run_name='__main__')
    finally:
        os.chdir(tempfile.gettempdir()); shutil.rmtree(work, ignore_errors=True)
