"""Fixed root-local stage endpoint, not a general shell."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pending_courier_io import guest_receive
if __name__=="__main__":guest_receive()
