"""Run both public-contract and interactive tests against the same WUI archive."""
from pathlib import Path
import subprocess
import sys
import tempfile

from build import HERE, build

wui, library = map(Path, sys.argv[1:])
with tempfile.TemporaryDirectory() as tmp:
    for opt in ('0', '2'):
        for app in ('image_demo', 'menu_demo', 'combo_demo', 'contract', 'counter', 'form', 'settings', 'list_demo', 'callback_form'):
            print(f'LUI {app} O{opt}', flush=True)
            exe = Path(tmp)/app
            build(wui, library, exe, opt, HERE/(app+'.liza'), smoke=app != 'contract')
            subprocess.run([exe], cwd=HERE.parents[1], check=True, timeout=15)
