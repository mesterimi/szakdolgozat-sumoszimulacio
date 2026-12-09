import csv
import math
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(sys.argv[0])))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

import logging
import matplotlib
matplotlib.use('Agg')
logging.getLogger('matplotlib').setLevel(logging.ERROR)
import matplotlib.pyplot as plt

plt.rc('font', family=['Arial', 'Liberation Sans', 'DejaVu Sans'], size=10)
plt.rc('axes', edgecolor='#888888', labelcolor='#222222', titlesize=10.5, axisbelow=True)
plt.rc('axes.spines', top=False, right=False)
plt.rc('xtick', color='#444444')
plt.rc('ytick', color='#444444')

abrak = 'abrak'
if not os.path.isdir(abrak):
    os.makedirs(abrak)
szin = {'a': '#2a78d6', 'b': '#eb6834', 'c': '#1baf7a', 'd': '#eda100'}
jelolo = {'a': 'o', 'b': 's', 'c': '^', 'd': 'D'}
vonalstilus = {'a': '-', 'b': '--', 'c': '-', 'd': '-'}
nev = {'a': 'A: saját szenzorok', 'b': 'B: + CAM', 'c': 'C: + CPM (járművek)', 'd': 'D: + CPM (RSU is)'}
szitnev = {'s1': 'S1: takart gyalogos', 's2': 'S2: beláthatatlan kereszteződés'}


def szam(ertek):
    try:
        return float(ertek)
    except (TypeError, ValueError):
        return None


def igaz(ertek):
    return str(ertek).strip().lower() == 'true'


sorok = {}
hibas = 0
with open(os.path.join('eredmenyek', 'osszes-futas.csv'), encoding='utf-8') as f:
    for s in csv.DictReader(f):
        if s.get('hiba'):
            hibas += 1
            continue
        kulcs = (s['kiserlet'], s['szituacio'], s['konfiguracio'], float(s['elterjedtseg']),
                 float(s['kesleltetes']), float(s['tobbletvesztes']), int(s['mag']))
        figy = szam(s['figyelmeztetesiido'])
        sorok[kulcs] = dict(kiserlet=s['kiserlet'], szituacio=s['szituacio'], konfiguracio=s['konfiguracio'],
                            elterjedtseg=float(s['elterjedtseg']), kesleltetes=float(s['kesleltetes']),
                            tobbletvesztes=float(s['tobbletvesztes']), utkozott=igaz(s['utkozott']),
                            figyido=figy if figy is not None else 0.0, utkozesiseb=szam(s['utkozesisebkmh']) or 0.0,
                            tevesriasztas=igaz(s['tevesriasztas']), cambajt=szam(s['cambajtpers']) or 0.0,
                            cpmbajt=szam(s['cpmbajtpers']) or 0.0, ttc=szam(s['ttcfelismereskor']),
                            elony=szam(s['elonytudomas']))
if hibas:
    print('Figyelem: ' + str(hibas) + ' hibás futás kimarad az összesítésből.')
adat = list(sorok.values())

elterjedtsegek = sorted({r['elterjedtseg'] for r in adat if r['kiserlet'] == 'elterjedtseg'})
for r in [r for r in adat if r['kiserlet'] == 'elterjedtseg' and r['konfiguracio'] == 'a']:
    for p in elterjedtsegek:
        if p > 0:
            masolat = dict(r)
            masolat['elterjedtseg'] = p
            adat.append(masolat)


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    nevezo = 1 + z * z / n
    kozep = (p + z * z / (2 * n)) / nevezo
    fel = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / nevezo
    return kozep - fel, kozep + fel


def atlag(lista):
    lista = [x for x in lista if x is not None]
    return sum(lista) / len(lista) if lista else float('nan')


def osszesit(kiserlet, valtozo):
    csoportok = {}
    for r in adat:
        if r['kiserlet'] == kiserlet:
            csoportok.setdefault((r['szituacio'], r['konfiguracio'], r[valtozo]), []).append(r)
    eredmeny = []
    for (szit, konf, x), lista in sorted(csoportok.items()):
        n = len(lista)
        k = sum(r['utkozott'] for r in lista)
        also, felso = wilson(k, n)
        eredmeny.append(dict(szituacio=szit, konfiguracio=konf, x=x, n=n, utkozesiarany=k / n, kialso=also,
                             kifelso=felso, figyido=atlag([r['figyido'] for r in lista]),
                             utkozesiseb=atlag([r['utkozesiseb'] for r in lista]),
                             tevesriasztas=atlag([float(r['tevesriasztas']) for r in lista]),
                             cambajt=atlag([r['cambajt'] for r in lista]), cpmbajt=atlag([r['cpmbajt'] for r in lista]),
                             ttc=atlag([r['ttc'] for r in lista])))
    return eredmeny


def kiir(lista, fajlnev, valtozo):
    oszlopok = ['szituacio', 'konfiguracio', valtozo, 'n', 'utkozesiarany', 'kialso', 'kifelso', 'figyido',
                'utkozesiseb', 'tevesriasztas', 'cambajt', 'cpmbajt', 'ttc']
    with open(os.path.join('eredmenyek', fajlnev), 'w', newline='', encoding='utf-8') as f:
        iro = csv.writer(f)
        iro.writerow(oszlopok)
        for r in lista:
            iro.writerow([r['x'] if o == valtozo else r[o] for o in oszlopok])


elterj = osszesit('elterjedtseg', 'elterjedtseg')
kesl = osszesit('kesleltetes', 'kesleltetes')
veszt = osszesit('vesztes', 'tobbletvesztes')
kiir(elterj, 'osszesites-elterjedtseg.csv', 'elterjedtseg')
kiir(kesl, 'osszesites-kesleltetes.csv', 'kesleltetes')
kiir(veszt, 'osszesites-vesztes.csv', 'tobbletvesztes')


def sorozat(lista, szit, konf):
    return [r for r in lista if r['szituacio'] == szit and r['konfiguracio'] == konf]


def ketpanel(lista, ertek, yfelirat, xfelirat, fajlnev, konfigok='abcd', szazalek=False, yhatar=None,
             xszorzo=1, sav=False, referencia=None):
    abra, tengelyek = plt.subplots(1, 2, figsize=(10, 4.2), dpi=200, sharey=True, layout='constrained')
    vonalak = []
    cimkek = []
    for ax, szit in zip(tengelyek, ('s1', 's2')):
        xmax = 0
        for k in konfigok:
            q = sorozat(lista, szit, k)
            if not q:
                continue
            x = [r['x'] * xszorzo for r in q]
            y = [r[ertek] * (100 if szazalek else 1) for r in q]
            xmax = max(xmax, max(x))
            v = ax.plot(x, y, color=szin[k], ls=vonalstilus[k], lw=2, marker=jelolo[k], ms=5.5, label=nev[k],
                        markeredgecolor='white', markeredgewidth=0.8, zorder=3)
            if ax is tengelyek[0]:
                vonalak += v
                cimkek.append(nev[k])
            if sav:
                also = [r['kialso'] * 100 for r in q]
                felso = [r['kifelso'] * 100 for r in q]
                ax.fill(x + x[::-1], also + felso[::-1], color=szin[k], alpha=0.12, lw=0, zorder=2)
        if referencia:
            ax.axhline(referencia[0], color='#666666', ls=':', lw=1.3, zorder=1)
            ax.text(xmax, referencia[0] + 0.07, referencia[1], ha='right', va='bottom', fontsize=8, color='#555555')
        ax.set(title=szitnev[szit], xlabel=xfelirat)
        ax.grid(axis='y', color='#e3e3e3', lw=0.8)
        if yhatar:
            ax.set(ylim=yhatar)
    tengelyek[0].set(ylabel=yfelirat)
    abra.legend(vonalak, cimkek, loc='outside lower center', ncol=len(konfigok),
                frameon=False, fontsize=9)
    abra.savefig(os.path.join(abrak, fajlnev), facecolor='white')
    plt.close(abra)


ketpanel(elterj, 'utkozesiarany', 'ütközések aránya [%]', 'V2X-képes járművek aránya [%]',
         'abra11-utkozes-elterjedtseg.png', szazalek=True, yhatar=(-3, 103), xszorzo=100, sav=True)
ketpanel(elterj, 'figyido', 'átlagos figyelmeztetési idő [s]', 'V2X-képes járművek aránya [%]',
         'abra12-figyelmeztetesi-ido.png', yhatar=(0, 4.4), xszorzo=100,
         referencia=(1.19, 'megálláshoz szükséges minimum (≈1,2 s)'))
ketpanel(kesl, 'utkozesiarany', 'ütközések aránya [%]', 'kommunikációs késleltetés [ms]',
         'abra13-kesleltetes.png', konfigok='cd', szazalek=True, yhatar=(-3, 103), xszorzo=1000, sav=True)
ketpanel(veszt, 'utkozesiarany', 'ütközések aránya [%]', 'többlet csomagvesztés [%]',
         'abra14-csomagvesztes.png', konfigok='cd', szazalek=True, yhatar=(-3, 103), xszorzo=100, sav=True)

abra, tengelyek = plt.subplots(1, 2, figsize=(10, 4.0), dpi=200, sharey=True, layout='constrained')
vonalak = []
for ax, szit in zip(tengelyek, ('s1', 's2')):
    qc = sorozat(elterj, szit, 'c')
    qd = sorozat(elterj, szit, 'd')
    x = [r['x'] * 100 for r in qc]
    v1 = ax.plot(x, [r['cambajt'] / 1000 for r in qc], color=szin['b'], lw=2, marker='s', ms=5.5,
                 label='CAM-forgalom', markeredgecolor='white')
    v2 = ax.plot(x, [r['cpmbajt'] / 1000 for r in qc], color=szin['c'], lw=2, marker='^', ms=5.5,
                 label='CPM-forgalom (járművek)', markeredgecolor='white')
    v3 = ax.plot([r['x'] * 100 for r in qd], [r['cpmbajt'] / 1000 for r in qd], color=szin['d'], lw=2, marker='D',
                 ms=5, label='CPM-forgalom (járművek + RSU)', markeredgecolor='white')
    if ax is tengelyek[0]:
        vonalak = v1 + v2 + v3
    ax.set(title=szitnev[szit], xlabel='V2X-képes járművek aránya [%]')
    ax.grid(axis='y', color='#e3e3e3', lw=0.8)
tengelyek[0].set(ylabel='átlagos csatornaterhelés [kB/s]')
abra.legend(vonalak, ['CAM-forgalom', 'CPM-forgalom (járművek)', 'CPM-forgalom (járművek + RSU)'],
            loc='outside lower center', ncol=3, frameon=False, fontsize=9)
abra.savefig(os.path.join(abrak, 'abra15-csatornaterheles.png'), facecolor='white')
plt.close(abra)


def tabla(lista, szit, ertekek, valtozonev, konfigok='abcd', tizedes=3):
    xs = sorted({r['x'] for r in lista if r['szituacio'] == szit})
    szotar = {(r['konfiguracio'], r['x']): r for r in lista if r['szituacio'] == szit}
    kimenet = []
    for ertek in ertekek:
        fejlec = valtozonev.ljust(14) + ''.join(('[' + ertek + '] ' + k.upper()).rjust(22) for k in konfigok)
        kimenet.append(fejlec)
        for x in xs:
            sor = format(x, 'g').ljust(14)
            for k in konfigok:
                r = szotar.get((k, x))
                sor += (format(r[ertek], '.' + str(tizedes) + 'f') if r else 'nincs').rjust(22)
            kimenet.append(sor)
        kimenet.append('')
    return '\n'.join(kimenet)


szoveg = []
for szit in ('s1', 's2'):
    szoveg.append('\n' + szit.upper() + ': a V2X-elterjedtség hatása\n')
    szoveg.append(tabla(elterj, szit, ['utkozesiarany', 'figyido', 'utkozesiseb'], 'elterjedtség'))
    szoveg.append(szit.upper() + ': csatornaterhelés [bájt/s]\n')
    szoveg.append(tabla(elterj, szit, ['cambajt', 'cpmbajt'], 'elterjedtség', konfigok='cd', tizedes=0))
    szoveg.append(szit.upper() + ': késleltetés [s]\n')
    szoveg.append(tabla(kesl, szit, ['utkozesiarany', 'figyido'], 'késleltetés', konfigok='cd'))
    szoveg.append(szit.upper() + ': többlet csomagvesztés\n')
    szoveg.append(tabla(veszt, szit, ['utkozesiarany', 'figyido'], 'vesztés', konfigok='cd'))

szoveg.append('\n60%-os elterjedtség (V. táblázat)\n')
szoveg.append('szituáció  konf.  ütközési arány  tudomás előnye [s]  figy. idő [s]  TTC [s]  ütk. seb. [km/h]  n')
for szit in ('s1', 's2'):
    for k in 'abcd':
        lista = [r for r in adat if r['kiserlet'] == 'elterjedtseg' and r['szituacio'] == szit
                 and r['konfiguracio'] == k and abs(r['elterjedtseg'] - 0.6) < 1e-9]
        if not lista:
            continue
        utk = [r for r in lista if r['utkozott']]
        szoveg.append(szit.upper().ljust(11) + k.upper().ljust(7) +
                      format(atlag([float(r['utkozott']) for r in lista]), '.3f').rjust(14) +
                      format(atlag([r['elony'] for r in lista]), '.2f').rjust(20) +
                      format(atlag([r['figyido'] for r in lista]), '.2f').rjust(15) +
                      format(atlag([r['ttc'] for r in lista]), '.2f').rjust(9) +
                      format(atlag([r['utkozesiseb'] for r in utk]) if utk else 0.0, '.1f').rjust(18) +
                      str(len(lista)).rjust(4))
szoveg.append('(az ütközési sebesség csak az ütközéssel végződő futások átlaga)')
szoveg = '\n'.join(szoveg)
with open(os.path.join('eredmenyek', 'osszefoglalo.txt'), 'w', encoding='utf-8') as f:
    f.write(szoveg)
print(szoveg)
