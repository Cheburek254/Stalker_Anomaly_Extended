"""Copy only project scripts to the Living Zone mod of a portable instance."""
import argparse
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

def deploy(mo):
    mo = mo.resolve(strict=True)
    if not all((mo / file).is_file() for file in ("portable.txt", "ModOrganizer.exe")):
        raise ValueError("Expected portable MO2 directory")
    source = Path(__file__).resolve().parents[1] / "mod/gamedata/scripts"
    target = mo / "mods/Living Zone/gamedata/scripts"
    if target.resolve() != target:
        raise ValueError("Unexpected redirection of mod folder")
    files = sorted(source.glob("lz_*.script"))
    if not files:
        raise ValueError("No scripts")
    target.mkdir(parents=True, exist_ok=True)
    for file in files:
        data = file.read_bytes()
        dest = target / file.name
        if dest.exists() and dest.read_bytes() == data:
            continue
        with NamedTemporaryFile(dir=target, delete=False) as t:
            t.write(data)
        os.replace(t.name, dest)
    for file in files:
        if file.read_bytes() != (target / file.name).read_bytes():
            raise OSError(file.name)
    print("Verified", len(files), "scripts in", target)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mo2", type=Path)
    deploy(parser.parse_args().mo2)
