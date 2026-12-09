from pathlib import Path
import os, subprocess, sys
root = Path(__file__).resolve().parent
os.chdir(root)
if (root / "dist/UMLStudio").exists(): raise SystemExit("Zielpaket existiert bereits; kein Ueberschreiben.")
with (root / "docs/windows-build.txt").open("w", encoding="utf-8") as out:
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-warn-script-location", "-r", "requirements-build.txt"], stdout=out, stderr=subprocess.STDOUT, check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--clean", "--windowed", "--onedir", "--name", "UMLStudio", "--add-data", "examples;examples", "--add-data", "licenses;licenses", "--add-data", "THIRD_PARTY_NOTICES.md;.", "run.py"], stdout=out, stderr=subprocess.STDOUT, check=True)
    env = os.environ.copy()
    env.pop("QT_QPA_PLATFORM", None)
    env["UMLSTUDIO_QUIT_AFTER_MS"] = "4000"
    result = subprocess.run([str(root / "dist/UMLStudio/UMLStudio.exe"), str(root / "examples/00_alle_diagrammtypen.umls")], env=env, stdout=out, stderr=subprocess.STDOUT, timeout=60)
    out.write("\nEXE_SMOKE_EXIT_CODE=" + str(result.returncode) + "\n")
    out.flush()
    result.check_returncode()
print("Windows-Paket gebaut und gestartet:", root / "dist/UMLStudio/UMLStudio.exe")
