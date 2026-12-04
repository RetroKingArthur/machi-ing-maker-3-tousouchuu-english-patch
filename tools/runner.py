"""Run one of the tools as a step of the build: run('tools/x_tool.py', 'apply', ...).
From source this starts a new Python on the script. In the packaged patcher (one program file
with Python inside, see packaging/) there is no separate Python, so the tool's module is run
inside the same process instead; the tools are all in the package as modules."""
import os, runpy, subprocess, sys

FROZEN = getattr(sys, 'frozen', False)

def run(*cmd, quiet=False):
    if not FROZEN:
        subprocess.run([sys.executable, *cmd], check=True, stdout=subprocess.DEVNULL if quiet else None); return
    old_argv, old_out = sys.argv, sys.stdout
    sys.argv = list(cmd)
    if quiet: sys.stdout = open(os.devnull, 'w')
    try: runpy.run_module(os.path.basename(cmd[0])[:-3], run_name='__main__')
    except SystemExit as e:
        if e.code not in (None, 0): raise RuntimeError('%s failed: %s' % (cmd[0], e.code))
    finally:
        if quiet: sys.stdout.close()
        sys.argv, sys.stdout = old_argv, old_out
