"""Entry point using only the installed public research modules."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cryptogenesis.continuum import main

raise SystemExit(main())
