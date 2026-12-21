import sys
from pathlib import Path

# Let the tests import models, memo and tools from the project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
