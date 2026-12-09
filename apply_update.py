from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import hashlib, shutil
root = Path(__file__).resolve().parent
old_zip = root.parent / "UMLStudio.zip"
new_zip = root / "UMLStudio-source-1.1.zip"
def digest(data): return hashlib.sha256(data).hexdigest()
with ZipFile(old_zip) as old, ZipFile(new_zip) as new:
    originals = {n: old.read(n) for n in old.namelist() if not n.endswith("/")}
    planned = []
    for n in new.namelist():
        if n.endswith("/"): continue
        parts = PurePosixPath(n).parts
        if parts[0] != "UMLStudio" or ".." in parts: raise RuntimeError("Unsafe archive entry")
        dest = root.joinpath(*parts[1:])
        incoming = new.read(n)
        if dest.exists():
            current = dest.read_bytes()
            if digest(current) == digest(incoming): continue
            if n not in originals or digest(current) != digest(originals[n]):
                raise RuntimeError("Datei wurde seit der Lieferung geaendert; kein Ueberschreiben: " + str(dest))
        planned.append((dest, incoming))
    backup = root / ".delivery-backups" / "vor-1.1"
    for dest, data in planned:
        if dest.exists():
            target = backup / dest.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dest, target)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    print("Aktualisierte Dateien:", len(planned))
    print("Benutzerdateien und Python-Laufzeit bleiben unveraendert.")
