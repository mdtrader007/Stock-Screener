import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

from modules.scanner_core import get_scanner_data

df = get_scanner_data()

print(df)