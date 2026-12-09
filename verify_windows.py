from pathlib import Path
import os, sys, subprocess, json
root = Path(__file__).resolve().parent
os.chdir(root)
subprocess.run([sys.executable, str(root / "apply_update.py")], check=True)
env = os.environ.copy()
env["QT_QPA_PLATFORM"] = "offscreen"
with (root / "docs/windows-tests.txt").open("w", encoding="utf-8") as out:
    tests = subprocess.run([sys.executable, "-m", "pytest", "-v", "--junitxml=docs/windows-tests.xml"], env=env, stdout=out, stderr=subprocess.STDOUT)
print((root / "docs/windows-tests.txt").read_text(encoding="utf-8"))
print("PYTEST_EXIT_CODE", tests.returncode)
if tests.returncode: raise SystemExit(tests.returncode)
env.pop("QT_QPA_PLATFORM", None)
env["UMLSTUDIO_QUIT_AFTER_MS"] = "3500"
with (root / "docs/windows-starttest.txt").open("w", encoding="utf-8") as out:
    smoke = subprocess.run([sys.executable, "run.py", "examples/00_alle_diagrammtypen.umls"], env=env, stdout=out, stderr=subprocess.STDOUT, timeout=40)
print("WINDOWS_NATIVE_START_EXIT_CODE", smoke.returncode)
print((root / "docs/windows-starttest.txt").read_text(encoding="utf-8"))
raise SystemExit(smoke.returncode)
