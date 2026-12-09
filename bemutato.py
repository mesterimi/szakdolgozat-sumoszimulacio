import math
import os
import sys
import time

import numpy as np

os.chdir(os.path.dirname(os.path.abspath(sys.argv[0])))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from v2xreteg import beallitas, lepeskoz, szenzorhatotav, szenzorfellatoszog, rsuhatotav
from sumofuttatas import egyfutas, nezet

konfnev = {'a': 'A: csak saját szenzorok', 'b': 'B: saját szenzorok + CAM',
           'c': 'C: + CPM a többi járműtől', 'd': 'D: + CPM az útmenti egységtől (RSU) is'}
szitnev = {'s1': 'S1: takart gyalogos a parkoló kisteherautó mögött',
           's2': 'S2: beláthatatlan kereszteződés'}
forrasnev = {'sajat': 'a saját szenzoraival (közvetlenül meglátta)',
             'cam': 'a keresztező jármű CAM-üzenetéből',
             'cpm': 'egy másik jármű CPM-üzenetéből',
             'rsu': 'az útmenti egység (RSU) CPM-üzenetéből'}
uzenetszin = {'cpm': (40, 110, 230, 255), 'rsu': (150, 60, 200, 255), 'cam': (0, 170, 190, 255)}
elveszettszin = (120, 120, 120, 200)
nezethatar = {'s1': (-72.0, -22.0, 78.0, 20.0), 's2': (-78.0, -48.0, 32.0, 26.0)}


def naplo(t, szoveg):
    print('[' + format(t, '5.2f') + ' s] ' + szoveg, flush=True)


def sugartavolsag(p, irany, hossz, akadalyok):
    legjobb = hossz
    for xmin, xmax, ymin, ymax in akadalyok:
        t0, t1 = 0.0, hossz
        ok = True
        for d, p0, lo, hi in ((irany[0], p[0], xmin, xmax), (irany[1], p[1], ymin, ymax)):
            if abs(d) < 1e-12:
                if p0 < lo or p0 > hi:
                    ok = False
                    break
            else:
                a, b = (lo - p0) / d, (hi - p0) / d
                if a > b:
                    a, b = b, a
                t0, t1 = max(t0, a), min(t1, b)
                if t0 > t1:
                    ok = False
                    break
        if ok and t0 < legjobb:
            legjobb = t0
    return legjobb


def latomezo(p, irany, felszog, hossz, akadalyok, sugarak=72):
    if irany is None:
        szogek = np.linspace(0, 2 * math.pi, sugarak, endpoint=False)
        pontok = []
    else:
        alap = math.atan2(irany[1], irany[0])
        szogek = np.linspace(alap - felszog, alap + felszog, sugarak)
        pontok = [(float(p[0]), float(p[1]))]
    for sz in szogek:
        d = np.array([math.cos(sz), math.sin(sz)])
        r = sugartavolsag(p, d, hossz, akadalyok)
        pontok.append((float(p[0] + d[0] * r), float(p[1] + d[1] * r)))
    return pontok


def vonal(p, q, szelesseg):
    p = np.array(p, dtype=float)
    q = np.array(q, dtype=float)
    d = q - p
    h = float(np.hypot(*d))
    if h < 1e-6:
        d, h = np.array([1.0, 0.0]), 1.0
    n = np.array([-d[1], d[0]]) / h * szelesseg / 2
    return [tuple(map(float, p + n)), tuple(map(float, q + n)), tuple(map(float, q - n)), tuple(map(float, p - n))]


def kor(c, r, n=20):
    return [(float(c[0] + r * math.cos(a)), float(c[1] + r * math.sin(a)))
            for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]


class megjelenito:
    def beallit(self, szunet=1.5):
        self.szunet = szunet
        self.traci = None
        self.poligonok = set()
        self.uzenetvonalak = []
        self.uzenetszamlalo = 0
        self.cellatszott = None
        return self

    def poligon(self, azon, alak, szin, reteg):
        try:
            if azon in self.poligonok:
                self.traci.polygon.setShape(azon, alak)
                self.traci.polygon.setColor(azon, szin)
            else:
                self.traci.polygon.add(azon, alak, szin, True, 'megjelenites', reteg)
                self.poligonok.add(azon)
        except Exception:
            pass

    def torol(self, azon):
        if azon in self.poligonok:
            try:
                self.traci.polygon.remove(azon)
            except Exception:
                pass
            self.poligonok.discard(azon)

    def elokeszites(self, traci, beall, forg):
        self.traci, self.beall, self.forg = traci, beall, forg
        self.akadalyok = forg['akadalyok']
        print('', flush=True)
        print('Szituáció:        ' + szitnev[beall.szituacio], flush=True)
        print('Konfiguráció:     ' + konfnev[beall.konfiguracio], flush=True)
        print('V2X-elterjedtség: ' + format(beall.elterjedtseg * 100, '.0f') +
              '% (a zöld autó V2X-képes, a szürke nem)', flush=True)
        print('Jelmagyarázat: a narancs legyező az ego látótere; az egótól a veszélyforrásig húzott vonal zöld, '
              'ha az ego látja, és piros, ha takarva van; a felvillanó vonalak a V2X-üzenetek; a piros pötty azt '
              'mutatja, hol sejti az ego a veszélyforrást.', flush=True)
        print('', flush=True)

    def elsolepes(self, traci):
        try:
            traci.gui.setBoundary(nezet, *nezethatar[self.beall.szituacio])
        except Exception:
            pass
        if self.beall.konfiguracio == 'd':
            rsu = self.forg['rsu'].poz
            self.poligon('rsulatoter', latomezo(rsu, None, 0, rsuhatotav, self.akadalyok, 120), (60, 120, 255, 45), 1)
            self.poligon('rsujel', kor(rsu, 1.2, 4), (40, 80, 220, 255), 6)
        naplo(0.0, 'A szimuláció indul. Az ego 50 km/h-val közeledik.')
        time.sleep(self.szunet)

    def ciklus(self, traci, t, ego, cel, cellathato, ismert, uzenetek, fekez):
        self.poligon('egolatoter', latomezo(ego.elsopoz, ego.irany, szenzorfellatoszog, szenzorhatotav,
                                            self.akadalyok),
                     (255, 150, 30, 55) if not fekez else (255, 60, 60, 55), 1)
        if cel is not None:
            self.poligon('latovonal', vonal(ego.elsopoz, cel.poz, 0.25),
                         (40, 180, 60, 230) if cellathato else (220, 40, 40, 200), 4)
            if self.cellatszott is not None and cellathato and not self.cellatszott:
                naplo(t, 'A veszélyforrás most került az ego saját szenzorainak látóterébe.')
            self.cellatszott = cellathato
        else:
            self.torol('latovonal')
        if ismert is not None:
            self.poligon('ismertpoz', kor(ismert, 0.9), (230, 30, 30, 170), 7)
        for tipus, kuldo, kuldopoz, sikeres, acelrol in uzenetek:
            self.uzenetszamlalo += 1
            azon = 'uzenet' + str(self.uzenetszamlalo)
            if sikeres:
                r, g, b, a = uzenetszin[tipus]
                szin = (r, g, b, 255 if acelrol else 110)
            else:
                szin = elveszettszin
            self.poligon(azon, vonal(kuldopoz, ego.poz, 0.45 if acelrol else 0.15), szin, 3)
            self.uzenetvonalak.append((azon, t + (0.5 if acelrol else 0.25)))
            if acelrol and not sikeres:
                if tipus == 'rsu':
                    naplo(t, 'Az RSU egyik, a veszélyforrásról szóló CPM-üzenete elveszett a rádiós csatornán.')
                else:
                    naplo(t, 'Egy, a veszélyforrásról szóló ' + tipus.upper() + '-üzenet (küldő: ' + kuldo +
                          ') elveszett a rádiós csatornán.')
        megmarad = []
        for azon, lejar in self.uzenetvonalak:
            if t >= lejar:
                self.torol(azon)
            else:
                megmarad.append((azon, lejar))
        self.uzenetvonalak = megmarad

    def tudomas(self, t, forras, kuldo):
        honnan = forrasnev.get(forras, forras)
        if forras in ('cpm', 'cam'):
            honnan += ' (küldő: ' + kuldo + ')'
        naplo(t, 'TUDOMÁSSZERZÉS: az ego ' + honnan + ' értesült a veszélyforrásról. '
                 'A veszélyforrás színe pirosra vált.')
        time.sleep(self.szunet)

    def esemeny(self, t, szoveg, fajta):
        naplo(t, szoveg)
        if fajta in ('veszely', 'utkozes'):
            time.sleep(self.szunet)

    def vege(self, e):
        print('', flush=True)
        if e['utkozott']:
            print('EREDMÉNY: ütközés történt, ' + format(e['utkozesisebkmh'], '.1f') + ' km/h sebességgel.',
                  flush=True)
        else:
            print('EREDMÉNY: az ego időben megállt, nem történt ütközés.', flush=True)
        if e['figyelmeztetesiido'] is not None:
            print('Figyelmeztetési idő (a felismeréstől a beavatkozás nélküli ütközésig): ' +
                  format(e['figyelmeztetesiido'], '.2f') + ' s  (a megálláshoz kb. 1,2 s kell)', flush=True)
        else:
            print('Az ego nem ismerte fel a veszélyt.', flush=True)
        print('A SUMO-ablak nyitva marad; a végállapot megnézése után bezárható.', flush=True)
        print('', flush=True)


def bemutato(szituacio='s1', konfiguracio='c', elterjedtseg=0.5, mag=1003, sebesseg=0.5):
    kesleltetes = int(lepeskoz * 1000 / max(0.05, sebesseg))
    beall = beallitas(szituacio=szituacio, konfiguracio=konfiguracio, elterjedtseg=elterjedtseg)
    return egyfutas(beall, mag, gui=True, guikesleltetes=kesleltetes, megfigyelo=megjelenito().beallit())


parameterek = sys.argv[1:]
bemutato(parameterek[0].lower() if len(parameterek) > 0 else 's1',
         parameterek[1].lower() if len(parameterek) > 1 else 'c',
         float(parameterek[2]) if len(parameterek) > 2 else 0.5,
         int(parameterek[3]) if len(parameterek) > 3 else 1003,
         float(parameterek[4]) if len(parameterek) > 4 else 0.5)
