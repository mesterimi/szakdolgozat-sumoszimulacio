import csv
import json
import os
import queue
import subprocess
import sys
import threading
import time

os.chdir(os.path.dirname(os.path.abspath(sys.argv[0])))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from halozatepites import halozatepites

futasok = int(sys.argv[1]) if len(sys.argv) > 1 else 100
parhuzamos = max(1, int(sys.argv[2])) if len(sys.argv) > 2 else 4
kimenet = os.path.join('eredmenyek', 'osszes-futas.csv')
kulcs = ('kiserlet', 'szituacio', 'konfiguracio', 'elterjedtseg', 'kesleltetes', 'tobbletvesztes', 'mag')
mezok = ['tutkozesnevleges', 'ttudomas', 'tveszely', 'ttcfelismereskor', 'utkozott', 'utkozesisebkmh',
         'elonytudomas', 'figyelmeztetesiido', 'cambajtpers', 'cpmbajtpers', 'camuzenetpers', 'cpmuzenetpers',
         'celv2x', 'tevesriasztas'] + list(kulcs) + ['hiba']


def feladatok():
    magok = range(1000, 1000 + futasok)
    for szit in ('s1', 's2'):
        for elterj in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
            for konf in 'abcd':
                if konf == 'a' and elterj > 0:
                    continue
                for m in magok:
                    yield ('elterjedtseg', szit, konf, elterj, 0.05, 0.0, m)
        for kesl in (0.05, 0.2, 0.5, 0.75, 1.0):
            for konf in 'cd':
                for m in magok:
                    yield ('kesleltetes', szit, konf, 0.5, kesl, 0.0, m)
        for vesztes in (0.0, 0.3, 0.5, 0.7, 0.9):
            for konf in 'cd':
                for m in magok:
                    yield ('vesztes', szit, konf, 0.5, 0.05, vesztes, m)


def markesz():
    kesz = set()
    if not os.path.exists(kimenet):
        return kesz
    with open(kimenet, encoding='utf-8') as f:
        for sor in csv.DictReader(f):
            if not sor.get('hiba'):
                kesz.add((sor['kiserlet'], sor['szituacio'], sor['konfiguracio'], float(sor['elterjedtseg']),
                          float(sor['kesleltetes']), float(sor['tobbletvesztes']), int(sor['mag'])))
    return kesz


def olvaso(proc, sorok):
    for sor in proc.stdout:
        sorok.put(sor)
    sorok.put(None)


if not os.path.isdir('eredmenyek'):
    os.makedirs('eredmenyek')
for szit in ('s1', 's2'):
    halozatepites(szit)
kesz = markesz()
lista = [f for f in feladatok() if f not in kesz]
print(str(len(lista)) + ' futás van hátra (' + str(len(kesz)) + ' már kész), ' + str(parhuzamos) +
      ' párhuzamos SUMO-példánnyal', flush=True)
if not lista:
    sys.exit(0)

sorok = queue.Queue()
folyamatok = []
feladatfajlok = []
for i in range(parhuzamos):
    resz = lista[i::parhuzamos]
    if not resz:
        continue
    feladatfajl = os.path.join('eredmenyek', 'feladatok' + str(i + 1) + '.txt')
    with open(feladatfajl, 'w', encoding='utf-8') as f:
        f.write(''.join(' '.join(str(x) for x in feladat) + '\n' for feladat in resz))
    feladatfajlok.append(feladatfajl)
    proc = subprocess.Popen([sys.executable, 'dolgozo.py', feladatfajl], stdout=subprocess.PIPE,
                            stdin=subprocess.DEVNULL, text=True, encoding='utf-8', bufsize=1)
    threading.Thread(target=olvaso, args=(proc, sorok), daemon=True).start()
    folyamatok.append(proc)

ujfajl = not os.path.exists(kimenet)
hibak = 0
kesz = 0
vegzett = 0
utolsokiiras = 0.0
with open(kimenet, 'a', newline='', encoding='utf-8') as f:
    iro = csv.DictWriter(f, fieldnames=mezok)
    if ujfajl:
        iro.writeheader()
    while vegzett < len(folyamatok):
        sor = sorok.get()
        if sor is None:
            vegzett += 1
            continue
        try:
            e = json.loads(sor)
        except ValueError:
            continue
        if e.get('hiba'):
            hibak += 1
            if hibak <= 3:
                print('HIBA egy futásban: ' + e['hiba'], flush=True)
        iro.writerow({k: e.get(k) for k in mezok})
        kesz += 1
        if time.time() - utolsokiiras > 1.0 or kesz == len(lista):
            f.flush()
            utolsokiiras = time.time()
            print(str(kesz) + ' / ' + str(len(lista)) + ' kész', flush=True)

for proc in folyamatok:
    proc.wait()
for feladatfajl in feladatfajlok:
    try:
        os.remove(feladatfajl)
    except OSError:
        pass
if kesz < len(lista):
    print('Figyelem: ' + str(len(lista) - kesz) + ' futás nem készült el; újraindításkor folytatja.', flush=True)
print('kész' + (' (' + str(hibak) + ' hibás futással, ezeket újraindításkor újra megpróbálja)' if hibak else ''),
      flush=True)
