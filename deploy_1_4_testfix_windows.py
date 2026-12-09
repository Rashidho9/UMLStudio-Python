from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import hashlib, shutil, subprocess, os, sys
import xml.etree.ElementTree as ET
root=Path(__file__).resolve().parent
os.chdir(root)
def digest(b): return hashlib.sha256(b).hexdigest()
oldzip=root/'UMLStudio-source-1.4.zip'
newzip=root/'UMLStudio-source-1.4.0-testfix1.zip'
assert digest(newzip.read_bytes())=='e8ce0f3be0ecee15092ff719f7347a09a4575d0878ce8adc7adc583ff415a6a3', 'Archiv-Pruefsumme stimmt nicht'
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
            if n == 'UMLStudio/Start_UMLStudio.bat':
                known = originals[n].decode('utf-8').replace('dist\\UMLStudio\\UMLStudio.exe','dist\\1.3.0\\UMLStudio\\UMLStudio.exe').encode('utf-8')
                if current == known and incoming == originals[n]: continue
            if digest(current)==digest(incoming): continue
            if n not in originals or digest(current)!=digest(originals[n]):
                raise RuntimeError('Lokal geaendert, nicht ueberschrieben: '+str(dest))
        planned.append((dest,incoming))
    backup=root/'.delivery-backups'/'vor-1.4-testfix1'
    for dest,data in planned:
        if dest.exists():
            target=backup/dest.relative_to(root); target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dest,target)
        dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(data)
print('Quellcode sicher aktualisiert:',len(planned),'Dateien',flush=True)
py=sys.executable
env=os.environ.copy(); env['QT_QPA_PLATFORM']='offscreen'
with (root/'docs/windows-tests-1.4.txt').open('w',encoding='utf-8') as out:
    result=subprocess.run([py,'-m','pytest','-v','--junitxml=docs/windows-tests-1.4.xml'],env=env,stdout=out,stderr=subprocess.STDOUT)
result.check_returncode()
suite=ET.parse(root/'docs/windows-tests-1.4.xml').getroot()
if suite.tag!='testsuite': suite=suite.find('testsuite')
print('Windows-Tests:',suite.attrib,flush=True)
dist=root/'dist'/'1.4.0'
if (dist/'UMLStudio').exists(): raise RuntimeError('Paketordner existiert bereits; kein Ueberschreiben')
with (root/'docs/windows-build-1.4.txt').open('w',encoding='utf-8') as out:
    subprocess.run([py,'-m','pip','install','--no-warn-script-location','-r','requirements-build.txt'],stdout=out,stderr=subprocess.STDOUT,check=True)
    subprocess.run([py,'-m','PyInstaller','--clean','--windowed','--onedir','--name','UMLStudio','--distpath',str(dist),'--workpath','build-1.4','--specpath','build-1.4','--add-data',str(root/'examples')+';examples','--add-data',str(root/'licenses')+';licenses','--add-data',str(root/'THIRD_PARTY_NOTICES.md')+';.',str(root/'run.py')],stdout=out,stderr=subprocess.STDOUT,check=True)
exe=dist/'UMLStudio'/'UMLStudio.exe'
assert exe.is_file()
smoke_env=os.environ.copy(); smoke_env.pop('QT_QPA_PLATFORM',None); smoke_env['UMLSTUDIO_QUIT_AFTER_MS']='3000'
with (root/'docs/windows-starttest-1.4.txt').open('w',encoding='utf-8') as out:
    for name in ('11_communication.umls','12_timing.umls','13_interaction_overview.umls'):
        for kind,args in (('Python',[py,str(root/'run.py')]),('EXE',[str(exe)])):
            res=subprocess.run(args+[str(root/'examples'/name)],env=smoke_env,stdout=out,stderr=subprocess.STDOUT,timeout=45)
            out.write(kind+' '+name+' EXIT='+str(res.returncode)+'\n');out.flush()
            res.check_returncode()
launcher=root/'Start_UMLStudio.bat'
with ZipFile(newzip) as z: expected=z.read('UMLStudio/Start_UMLStudio.bat')
expected_previous=expected.decode('utf-8').replace('dist\\UMLStudio\\UMLStudio.exe','dist\\1.3.0\\UMLStudio\\UMLStudio.exe').encode('utf-8')
if launcher.read_bytes() not in (expected,expected_previous): raise RuntimeError('Startdatei wurde inzwischen geaendert; unveraendert gelassen')
shutil.copy2(launcher,backup/'Start_UMLStudio.bat')
text=expected.decode('utf-8')
text=text.replace('dist\\UMLStudio\\UMLStudio.exe','dist\\1.4.0\\UMLStudio\\UMLStudio.exe')
launcher.write_text(text,encoding='utf-8',newline='')
res=subprocess.run(['cmd.exe','/d','/c','Start_UMLStudio.bat','examples/13_interaction_overview.umls'],env=smoke_env,capture_output=True,text=True,timeout=20)
res.check_returncode()
passed=int(suite.get('tests'))-int(suite.get('skipped','0'))
report=f'''# Windows-Pruefung UMLStudio 1.4.0

- {passed} Tests bestanden, {suite.get('skipped','0')} uebersprungen, keine Fehler.
- Der uebersprungene Test betrifft den optionalen QtPdf-Hintergrundimport.
- Quellcode und Windows-EXE jeweils mit Kommunikations-, Timing- und Interaktionsuebersichtsbeispiel nativ gestartet: alle Rueckgabecodes 0.
- Start_UMLStudio.bat erfolgreich auf die neue Version umgestellt und ausgefuehrt.
- Vorherige EXE-Versionen bleiben unveraendert; neue EXE: dist/1.4.0/UMLStudio/UMLStudio.exe.
- Benutzereigene Projekte und laufende Fenster wurden nicht geschlossen oder ueberschrieben.

## Benutzung
Neues Diagramm -> Interaktionsuebersichtsdiagramm.
Beispiel: examples/13_interaction_overview.umls (mit verknuepften Detaildiagrammen).
PyCharm: run.py starten, Projektinterpreter python/python.exe.

## Grenzen
Timing nutzt eine lineare Zeitachse. Numerische Dauerschranken werden geprueft, freie Ausdruecke nicht berechnet; keine Echtzeitsimulation.
Ref- und Inline-Knoten verweisen auf Sequenz-, Kommunikations- oder Timingdiagramme desselben Projekts. Inline-Inhalte werden im Zieldiagramm bearbeitet. Keine Simulation oder vollstaendige Beweispruefung des Kontrollflusses.
Die gesamte manuelle Checkliste wurde nicht separat von einem Menschen abgenommen.
'''
(root/'docs/WINDOWS_ABSCHLUSSPRUEFUNG_1.4.md').write_text(report,encoding='utf-8')
(root/'START_HIER_1.4.txt').write_text('UMLStudio 1.4.0\n\nStart: Start_UMLStudio.bat\nEXE: dist\\1.4.0\\UMLStudio\\UMLStudio.exe\nPyCharm: run.py mit python\\python.exe starten.\nBeispiel: examples\\13_interaction_overview.umls\nPruefung: docs\\WINDOWS_ABSCHLUSSPRUEFUNG_1.4.md\n',encoding='utf-8')
print(report,flush=True)
testbericht=root/'docs/TESTBERICHT.md'
with ZipFile(newzip) as z: expected_report=z.read('UMLStudio/docs/TESTBERICHT.md')
if testbericht.read_bytes()==expected_report:
    note='\n\n## Verifizierter Windows-Nachtest\n\n'+str(passed)+' Tests bestanden, '+suite.get('skipped','0')+' optionaler QtPdf-Test uebersprungen, keine Fehler. Windows-EXE gebaut; Quellcode und EXE mit allen drei neuen Diagrammbeispielen nativ gestartet. Details: WINDOWS_ABSCHLUSSPRUEFUNG_1.4.md.\n'
    testbericht.write_text(note+expected_report.decode('utf-8'),encoding='utf-8')
print('DEPLOYMENT_1.4_ERFOLGREICH',flush=True)
