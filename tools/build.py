#!/usr/bin/env python3
"""Baut HolidayOpsAutoCollect_<version>.wotmod.

Ablauf:
  1. Tests (tests/test_mod.py) - abbrechen bei Fehlern
  2. Alle modsrc/*.py mit Python 2.7 kompilieren (py -2)
  3. .wotmod packen (ZIP_STORED, wie von WG verlangt): meta.xml + res/scripts/client/...
  4. Optional nach <WoT>/mods/<Version>/ kopieren (--install)

Aufruf (Windows):
  py -3 tools\\build.py             # testen + bauen nach build\\
  py -3 tools\\build.py --install   # zusaetzlich ins Spiel + Aslain Custom_mods kopieren
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODSRC = os.path.join(ROOT, 'modsrc')
BUILD = os.path.join(ROOT, 'build')
NAME = 'HolidayOpsAutoCollect'
WOT_PATH = os.environ.get('WOTPATH', r'J:\Wargaming\World_of_Tanks_EU')


def version():
    with open(os.path.join(ROOT, 'meta.xml')) as f:
        return re.search(r'<version>\s*([^<\s]+)\s*</version>', f.read()).group(1)


# Fruehere Einzel-Mods, die in diesem Mod aufgegangen sind: werden beim
# Installieren entfernt, sonst wuerden z.B. zwei Mods die Kamera beschleunigen.
OBSOLETE = ('HolidayOpsFastTransitions',)


def run_tests():
    # jede Testdatei im eigenen Prozess (unterschiedliche Spiel-Attrappen)
    for path in sorted(glob.glob(os.path.join(ROOT, 'tests', 'test_*.py'))):
        rc = subprocess.call([sys.executable, '-B', path])
        if rc:
            sys.exit('Tests fehlgeschlagen (%s) - Build abgebrochen.' % os.path.basename(path))


def sources():
    for base, _dirs, names in os.walk(MODSRC):
        for name in sorted(names):
            if name.endswith('.py'):
                yield os.path.join(base, name)


def compile_py27(tmp):
    """Kompiliert in ein Temp-Verzeichnis, damit modsrc sauber bleibt."""
    script = (
        'import py_compile, sys\n'
        'for src, dst in zip(sys.argv[1::2], sys.argv[2::2]):\n'
        '    py_compile.compile(src, dst, doraise=True)\n'
    )
    args, out = [], []
    for src in sources():
        rel = os.path.relpath(src, MODSRC)[:-3] + '.pyc'
        dst = os.path.join(tmp, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        args += [src, dst]
        out.append((rel.replace(os.sep, '/'), dst))
    subprocess.check_call(['py', '-2', '-c', script] + args)
    return out


def pack(compiled):
    os.makedirs(BUILD, exist_ok=True)
    target = os.path.join(BUILD, '%s_%s.wotmod' % (NAME, version()))
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_STORED) as z:
        z.write(os.path.join(ROOT, 'meta.xml'), 'meta.xml')
        for rel, path in compiled:
            z.write(path, 'res/scripts/client/' + rel)
    print('Gebaut: %s (%d Bytes)' % (target, os.path.getsize(target)))
    return target


def install(wotmod):
    dirs = [d for d in glob.glob(os.path.join(WOT_PATH, 'mods', '*.*.*.*')) if os.path.isdir(d)]
    if not dirs:
        sys.exit('Kein mods/<Version>-Ordner unter %s gefunden.' % WOT_PATH)
    target_dir = max(dirs, key=lambda d: [int(x) for x in os.path.basename(d).split('.')])
    # Erst alte Versionen entfernen. Laeuft WoT, sind sie gesperrt: dann
    # nichts kopieren, sonst laegen zwei Versionen nebeneinander. Aufgegangene
    # Einzel-Mods verschwinden aus allen mods/<Version>-Ordnern.
    old_files = glob.glob(os.path.join(target_dir, NAME + '_*.wotmod'))
    for name in OBSOLETE:
        for folder in dirs:
            old_files += glob.glob(os.path.join(folder, name + '_*.wotmod'))
    for old in old_files:
        try:
            os.remove(old)
        except OSError:
            sys.exit('%s ist gesperrt - World of Tanks laeuft noch. Spiel schliessen und '
                     '"py -3 tools\\build.py --install" erneut ausfuehren.' % os.path.basename(old))
        if not os.path.basename(old).startswith(NAME + '_'):
            print('Entfernt (jetzt Teil dieses Mods): %s' % old)
    shutil.copy2(wotmod, target_dir)
    print('Installiert: %s' % os.path.join(target_dir, os.path.basename(wotmod)))
    # Aslain-Modpack installiert Custom_mods bei jedem Durchlauf mit.
    custom = os.path.join(WOT_PATH, 'Aslain_Modpack', 'Custom_mods', 'mods', 'version')
    if os.path.isdir(custom):
        for old in glob.glob(os.path.join(custom, NAME + '_*.wotmod')):
            os.remove(old)
        for name in OBSOLETE:
            for old in glob.glob(os.path.join(custom, name + '_*.wotmod')):
                os.remove(old)
                print('Entfernt (jetzt Teil dieses Mods): %s' % old)
        shutil.copy2(wotmod, custom)
        print('Fuer Aslain hinterlegt: %s' % os.path.join(custom, os.path.basename(wotmod)))


def main():
    run_tests()
    tmp = tempfile.mkdtemp()
    try:
        wotmod = pack(compile_py27(tmp))
    finally:
        shutil.rmtree(tmp)
    if '--install' in sys.argv:
        install(wotmod)


if __name__ == '__main__':
    main()
