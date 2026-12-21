"""Fixed root-local stage endpoint, not a general shell."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
if __name__=="__main__":
    from pinned_stock_bootstrap import attach_stock_baseline
    try: attach_stock_baseline()
    except Exception: sys.exit("HOLD: exact inactive native stock could not be loaded.")
from pending_courier_io import guest_receive
if __name__=="__main__":
    if sys.argv[1:]==["--verify-stock-only"]:
        from pinned_stock_bootstrap import verify_stock_only
        verify_stock_only()
        sys.exit(0)
    guest_receive()
