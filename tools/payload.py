"""The archive and the local MO2 copy must use the same allowlist."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "mod"

def content(path):
    """Project files are text. Match .gitattributes even in a mixed working tree."""
    raw=path.read_bytes().replace(b'\r\n',b'\n')
    if b'\r' in raw or b'\x00' in raw:
        raise ValueError(f'Unexpected binary or bare CR in {path.name}')
    return raw.replace(b'\n',b'\r\n') if path.suffix=='.script' else raw


def files():
    scripts = sorted((MOD / "gamedata/scripts").glob("lz_*.script"))
    if not scripts:
        raise ValueError("Missing Lua scripts")
    cfg = MOD / "gamedata/configs"
    items = scripts + [cfg / "text/rus/st_lz_finance.xml", cfg / "text/rus/st_lz_arsenal.xml",
                       cfg / "mod_system_lz_arsenal.ltx",cfg / "mod_system_lz_protection.ltx",
                       cfg / "text/rus/st_lz_protection.xml",cfg / "text/rus/st_lz_grid.xml",
                       cfg / "mod_system_lz_clothes.ltx",cfg / "text/rus/st_lz_clothes.xml",
                       cfg / "text/rus/st_lz_home.xml"]
    for folder in ("trade", "settings"):
        items.extend(sorted((cfg / "items" / folder).glob("mod_*_lz_arsenal.ltx")))
    for path in items:
        if not path.is_file() or path.resolve() != path:
            raise ValueError(path)
    return items
