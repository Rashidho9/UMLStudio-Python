from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import hashlib, shutil, subprocess, os, sys
import xml.etree.ElementTree as ET
root=Path(__file__).resolve().parent
os.chdir(root)
def digest(b): return hashlib.sha256(b).hexdigest()
oldzip=root/'UMLStudio-source-1.1.zip'
newzip=root/'UMLStudio-source-1.3.zip'
assert digest(newzip.read_bytes())=='1856e9f35eeca796fe51e1f83fe743aa6760072ada124181318297f583a3220a', 'Archiv-Pruefsumme stimmt nicht'
with ZipFile(oldzip) as old, ZipFile(newzip) as new:
    originals={n:old.read(n) for n in old.namelist() if not n.endswith('/')}
    planned=[]
    for n in new.namelist():
        if n.endswith('/'): continue
        parts=PurePosixPath(n).parts
        if parts[0]!='UMLStudio' or '..' in parts: raise RuntimeError('Unsicherer Archivpfad')
        dest=root.joinpath(*parts[1:]); incoming=new.read(n)
        if dest.exists():
            current=dest.read_bytes()
            if digest(current)==digest(incoming): continue
            if n not in originals or digest(current)!=digest(originals[n]):
                raise RuntimeError('Lokal geaendert, nicht ueberschrieben: '+str(dest))
        planned.append((dest,incoming))
    backup=root/'.delivery-backups'/'vor-1.3'
    for dest,data in planned:
        if dest.exists():
            target=backup/dest.relative_to(root); target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dest,target)
        dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(data)
print('Quellcode sicher aktualisiert:',len(planned),'Dateien',flush=True)
py=sys.executable
env=os.environ.copy(); env['QT_QPA_PLATFORM']='offscreen'
with (root/'docs/windows-tests-1.3.txt').open('w',encoding='utf-8') as out:
    result=subprocess.run([py,'-m','pytest','-v','--junitxml=docs/windows-tests-1.3.xml'],env=env,stdout=out,stderr=subprocess.STDOUT)
result.check_returncode()
suite=ET.parse(root/'docs/windows-tests-1.3.xml').getroot()
if suite.tag!='testsuite': suite=suite.find('testsuite')
print('Windows-Tests:',suite.attrib,flush=True)
dist=root/'dist'/'1.3.0'
if (dist/'UMLStudio').exists(): raise RuntimeError('Paketordner existiert bereits; kein Ueberschreiben')
with (root/'docs/windows-build-1.3.txt').open('w',encoding='utf-8') as out:
    subprocess.run([py,'-m','pip','install','--no-warn-script-location','-r','requirements-build.txt'],stdout=out,stderr=subprocess.STDOUT,check=True)
    subprocess.run([py,'-m','PyInstaller','--clean','--windowed','--onedir','--name','UMLStudio','--distpath',str(dist),'--workpath','build-1.3','--specpath','build-1.3','--add-data',str(root/'examples')+';examples','--add-data',str(root/'licenses')+';licenses','--add-data',str(root/'THIRD_PARTY_NOTICES.md')+';.',str(root/'run.py')],stdout=out,stderr=subprocess.STDOUT,check=True)
exe=dist/'UMLStudio'/'UMLStudio.exe'
assert exe.is_file()
smoke_env=os.environ.copy(); smoke_env.pop('QT_QPA_PLATFORM',None); smoke_env['UMLSTUDIO_QUIT_AFTER_MS']='3000'
with (root/'docs/windows-starttest-1.3.txt').open('w',encoding='utf-8') as out:
    for name in ('11_communication.umls','12_timing.umls'):
        for kind,args in (('Python',[py,str(root/'run.py')]),('EXE',[str(exe)])):
            res=subprocess.run(args+[str(root/'examples'/name)],env=smoke_env,stdout=out,stderr=subprocess.STDOUT,timeout=45)
            out.write(kind+' '+name+' EXIT='+str(res.returncode)+'\n');out.flush()
            res.check_returncode()
launcher=root/'Start_UMLStudio.bat'
with ZipFile(newzip) as z: expected=z.read('UMLStudio/Start_UMLStudio.bat')
if launcher.read_bytes()!=expected: raise RuntimeError('Startdatei wurde inzwischen geaendert; unveraendert gelassen')
shutil.copy2(launcher,backup/'Start_UMLStudio.bat')
text=expected.decode('utf-8')
text=text.replace('dist\\UMLStudio\\UMLStudio.exe','dist\\1.3.0\\UMLStudio\\UMLStudio.exe')
launcher.write_text(text,encoding='utf-8',newline='')
res=subprocess.run(['cmd.exe','/d','/c','Start_UMLStudio.bat','examples/12_timing.umls'],env=smoke_env,capture_output=True,text=True,timeout=20)
res.check_returncode()
passed=int(suite.get('tests'))-int(suite.get('skipped','0'))
report=f'''# Windows-Pruefung UMLStudio 1.3.0

- {passed} Tests bestanden, {suite.get('skipped','0')} uebersprungen, keine Fehler.
- Der uebersprungene Test betrifft den optionalen QtPdf-Hintergrundimport.
- Quellcode und Windows-EXE jeweils mit Kommunikations- und Timingbeispiel nativ gestartet: alle Rueckgabecodes 0.
- Start_UMLStudio.bat erfolgreich auf die neue Version umgestellt und ausgefuehrt.
- Alte EXE bleibt unveraendert in dist/UMLStudio; neue EXE: dist/1.3.0/UMLStudio/UMLStudio.exe.
- Benutzereigene Projekte und laufende Fenster wurden nicht geschlossen oder ueberschrieben.

## Benutzung
Neues Diagramm -> Kommunikationsdiagramm oder Timingdiagramm.
Beispiele: examples/11_communication.umls und examples/12_timing.umls.
PyCharm: run.py starten, Projektinterpreter python/python.exe.

## Grenzen
Timing nutzt eine lineare Zeitachse. Numerische Dauerschranken werden geprueft, freie Ausdruecke nicht berechnet; keine Echtzeitsimulation.
Nachrichtennummern sind manuell bearbeitbar, keine automatische Umnummerierung oder Konvertierung zum Sequenzdiagramm.
Die gesamte manuelle Checkliste wurde nicht separat von einem Menschen abgenommen.
'''
(root/'docs/WINDOWS_ABSCHLUSSPRUEFUNG_1.3.md').write_text(report,encoding='utf-8')
(root/'START_HIER_1.3.txt').write_text('UMLStudio 1.3.0\n\nStart: Start_UMLStudio.bat\nEXE: dist\\1.3.0\\UMLStudio\\UMLStudio.exe\nPyCharm: run.py mit python\\python.exe starten.\nBeispiele: examples\\11_communication.umls und examples\\12_timing.umls\nPruefung: docs\\WINDOWS_ABSCHLUSSPRUEFUNG_1.3.md\n',encoding='utf-8')
print(report,flush=True)
print('DEPLOYMENT_1.3_ERFOLGREICH',flush=True)
