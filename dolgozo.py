import json
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(sys.argv[0])))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from v2xreteg import beallitas
from sumofuttatas import egyfutas

kulcs = ('kiserlet', 'szituacio', 'konfiguracio', 'elterjedtseg', 'kesleltetes', 'tobbletvesztes', 'mag')

with open(sys.argv[1], encoding='utf-8') as f:
    feladatlista = f.read().splitlines()

for sor in feladatlista:
    reszek = sor.split()
    if len(reszek) != 7:
        continue
    param = (reszek[0], reszek[1], reszek[2], float(reszek[3]), float(reszek[4]), float(reszek[5]), int(reszek[6]))
    try:
        e = egyfutas(beallitas(szituacio=param[1], konfiguracio=param[2], elterjedtseg=param[3],
                               kesleltetes=param[4], tobbletvesztes=param[5]), param[6])
    except Exception as hiba:
        e = {'hiba': repr(hiba)}
    e.update(dict(zip(kulcs, param)))
    print(json.dumps(e, default=float), flush=True)
