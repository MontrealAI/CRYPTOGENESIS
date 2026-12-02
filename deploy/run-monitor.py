"""Isolated service entry point for the observer-only runtime."""

import sys

sys.path.insert(0, "/opt/cryptogenesis-source-monitor")
from cryptogenesis.source_monitor import main

raise SystemExit(main())
