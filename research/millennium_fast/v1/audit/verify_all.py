"""Run the independent research checks, in read-only mode, with no third-party packages.
The separate native experiments have their own verification entry points.
"""
import subprocess,sys
from pathlib import Path
folder=Path(__file__).resolve().parent
for script in ['baseline','tables','admission','contracts','policy','capital','successor_check','check']:
    print('Checking / Vérification',script,flush=True)
    subprocess.run([sys.executable,'-IBu',script+'.py'],check=True,cwd=folder)
print('PASS · Scoped numerical checks / Contrôles numériques délimités')
