"""Separate TEST fixture for the desktop preservation build. No release pin changes."""
import runpy
import sys
from pathlib import Path
from unittest.mock import patch

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import reader_trial

candidate = 'd20fabff18f8f7df7f62c4cb28b83172cdf22bdd6187268d9aa69f5a6bd83ab1  worker.js'
desktop = '86e3e42c4cd8fc6607fa0b4156820ceb1f53f8372aacaca7df199d469b34435a  worker.js'
if __name__ == '__main__':
    assert reader_trial.HASHES.count(candidate) == 1
    with patch.object(reader_trial, 'HASHES', reader_trial.HASHES.replace(candidate, desktop)):
        runpy.run_path(str(here / 'shared_browser.py'), run_name='__main__')
