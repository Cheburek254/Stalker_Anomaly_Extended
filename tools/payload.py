"""The archive and the local MO2 copy must use the same allowlist."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"

def files():
    scripts = sorted((MOD / "gamedata/scripts").glob("lz_*.script"))
    if not scripts:
        raise ValueError("Missing Lua scripts")
    items = scripts + [MOD / "gamedata/configs/text/rus/st_lz_finance.xml"]
    for path in items:
        if not path.is_file() or path.resolve() != path:
            raise ValueError(path)
    return items
