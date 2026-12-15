import sys
from pathlib import Path

# Import the providers package on its own (it has no Home Assistant imports).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components" / "radiation_monitor"))
