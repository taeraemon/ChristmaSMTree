"""스크립트가 네 폴더에 나뉘어 있어서, 서로 import할 수 있게 모두 sys.path에 넣는다."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = [ROOT / d for d in ("02_Hardware/Electrical/scripts", "02_Hardware/Mechanical/scripts", "01_Documents/src/scripts", "03_Software/tools")]
sys.path += [str(d) for d in SCRIPTS if str(d) not in sys.path]
