"""Copy only project files to the Living Zone mod of a portable instance."""
import argparse
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from payload import MOD, files as payload, content

def deploy(mo):
    mo = mo.resolve(strict=True)
    if not all((mo / file).is_file() for file in ("portable.txt", "ModOrganizer.exe")):
        raise ValueError("Expected portable MO2 directory")
    target = mo / "mods/Living Zone"
    files = payload()
    paths = [(file, target / file.relative_to(MOD)) for file in files]
    if any(dest.resolve() != dest for _,dest in paths):
        raise ValueError("Unexpected redirection of mod folder")
    for file,dest in paths:
        dest.parent.mkdir(parents=True, exist_ok=True)
        data = content(file)
        if dest.exists() and dest.read_bytes() == data:
            continue
        with NamedTemporaryFile(dir=dest.parent, delete=False) as t:
            t.write(data)
        os.replace(t.name, dest)
    for file,dest in paths:
        if content(file) != dest.read_bytes():
            raise OSError(file.name)
    print("Verified", len(files), "files in", target)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mo2", type=Path)
    deploy(parser.parse_args().mo2)
