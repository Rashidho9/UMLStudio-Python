# Drittanbieter-Komponenten (Third-Party Notices)

UMLStudio selbst enthält keinen fremden Quellcode. Zur Laufzeit wird folgende
Bibliothek benötigt (wird per `pip` installiert, nicht im Quellcode-Paket enthalten):

| Paket | Version (getestet) | Lizenz laut Paket-Metadaten | Herkunft |
|---|---|---|---|
| PySide6-Essentials (Qt for Python, enthält Qt 6) | 6.12.0 (Py 3.12/3.13), 6.11.3 (Py 3.11) | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` | https://pyside.org |
| shiboken6 (Abhängigkeit von PySide6) | 6.12.0 / 6.11.3 | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` | https://pyside.org |
| PySide6-Addons (nur optional, für PDF-Hintergründe) | 6.12.0 / 6.11.3 | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` | https://pyside.org |
| pytest (nur Entwicklung/Tests) | 9.2.0 | MIT | https://pytest.org |

Die Lizenzangaben wurden aus den installierten Paket-Metadaten (`METADATA`, Feld
`License`) gelesen. Die Pakete liefern selbst keine Lizenzdateien in `dist-info` mit;
die Standardtexte der GNU-Lizenzen liegen deshalb im Ordner `licenses/`
(`LGPL-3.0.txt`, `GPL-3.0.txt`, `GPL-2.0.txt`).

**Hinweis zur Weitergabe:** UMLStudio nutzt PySide6 unter der LGPLv3. Bei Weitergabe
eines Programmpakets (z. B. mit PyInstaller gebaute EXE) müssen die LGPL-Pflichten
erfüllt werden: Lizenztext beilegen, Hinweis auf Qt/PySide6, die Qt-Bibliotheken
als austauschbare DLLs mitliefern (PyInstaller-Ordnermodus `--onedir`, nicht `--onefile`)
und auf den Quellcode von Qt/PySide6 verweisen (https://code.qt.io). Diese Hinweise
ersetzen keine Rechtsberatung.
