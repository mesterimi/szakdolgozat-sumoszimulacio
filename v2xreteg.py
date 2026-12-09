import math
import numpy as np

lepeskoz = 0.05
egosebesseg = 50 / 3.6
jarmuhossz, jarmuszelesseg = 4.5, 1.8
gyalogossugar = 0.3
fekezesilassulas = 7.0
beavatkozasikeses = 0.2
feldolgozasikeses = 0.05
eszlelesivaloszinuseg = 0.9
pozicioszoras = 0.15
sebessegszoras = 0.1
szenzorhatotav = 80.0
szenzorfellatoszog = math.radians(60)
rsuhatotav = 60.0
elorejelzesihorizont = 4.0

cammeret = 300
cpmalapmeret = 220
cpmszenzorinfomeret = 30
cpmobjektummeret = 35


class rekord:
    pass


def uj(**mezok):
    r = rekord()
    for nev, ertek in mezok.items():
        setattr(r, nev, ertek)
    return r


def beallitas(szituacio='s1', konfiguracio='a', elterjedtseg=0.5, kesleltetes=0.05, kesleltetesszoras=0.02,
              tobbletvesztes=0.0):
    return uj(szituacio=szituacio, konfiguracio=konfiguracio, elterjedtseg=elterjedtseg, kesleltetes=kesleltetes,
              kesleltetesszoras=kesleltetesszoras, tobbletvesztes=tobbletvesztes)


def objektum(azon, tipus, poz, seb, irany, hossz, szelesseg, elsopoz):
    return uj(azon=azon, tipus=tipus, poz=poz, seb=seb, irany=irany, hossz=hossz, szelesseg=szelesseg,
              elsopoz=elsopoz)


def v2xallomas(azon, rsu=False, poz=None):
    return uj(azon=azon, rsu=rsu, poz=poz, kovetesek={}, utolsobeillesztes={}, utolsocpmido=-10.0,
              utolsoszenzorinfoido=-10.0, utolsocamido=-10.0, utolsocampoz=None, utolsocamseb=0.0)


def szakaszmetszi(p, q, t):
    x0, y0 = p
    x1, y1 = q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0 - t[0]), (dx, t[1] - x0), (-dy, y0 - t[2]), (dy, t[3] - y0)):
        if pk == 0:
            if qk < 0:
                return False
        else:
            r = qk / pk
            if pk < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 < t1


def vanralatas(p, q, akadalyok):
    return not any(szakaszmetszi(p, q, a) for a in akadalyok)


def poligonbefoglalo(alak):
    xs = [p[0] for p in alak]
    ys = [p[1] for p in alak]
    return (min(xs), max(xs), min(ys), max(ys))


def csomagvesztesiarany(tavolsag, tobblet):
    alap = 0.5 * (tavolsag / 300.0) ** 3
    return min(1.0, alap + tobblet - alap * tobblet)


def iranyvektor(sumoszog):
    r = math.radians(sumoszog)
    return np.array([math.sin(r), math.cos(r)])


def befoglaloteglalap(kozeppont, irany, hossz, szelesseg, nagyitas=0.0):
    if abs(irany[0]) >= abs(irany[1]):
        fx, fy = hossz / 2, szelesseg / 2
    else:
        fx, fy = szelesseg / 2, hossz / 2
    return (kozeppont[0] - fx - nagyitas, kozeppont[0] + fx + nagyitas,
            kozeppont[1] - fy - nagyitas, kozeppont[1] + fy + nagyitas)


def atfedes(a, b):
    return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def korteglalaptavolsag(c, t):
    dx = max(t[0] - c[0], 0, c[0] - t[1])
    dy = max(t[2] - c[1], 0, c[1] - t[3])
    return math.hypot(dx, dy)


def latja(forraspoz, forrasirany, obj, akadalyok, rsu=False):
    d = obj.poz - forraspoz
    tav = math.hypot(*d)
    if rsu:
        if tav > rsuhatotav:
            return False
    else:
        if tav > szenzorhatotav or tav < 1e-6:
            return False
        if (d @ forrasirany) / tav < math.cos(szenzorfellatoszog):
            return False
    akad = [a for a in akadalyok if not (obj.tipus == 'statikus' and
                                         a[0] <= obj.poz[0] <= a[1] and a[2] <= obj.poz[1] <= a[3])]
    return vanralatas(forraspoz, obj.poz, akad)


def meres(obj, vel):
    return (obj.poz + vel.normal(0, pozicioszoras, 2), obj.seb + vel.normal(0, sebessegszoras, 2))


def camesedekes(allomas, obj, t):
    if t - allomas.utolsocamido < 0.1 - 1e-9:
        return False
    sb = float(np.hypot(*obj.seb))
    return (t - allomas.utolsocamido >= 1.0 - 1e-9 or allomas.utolsocampoz is None or
            np.hypot(*(obj.poz - allomas.utolsocampoz)) > 4.0 or abs(sb - allomas.utolsocamseb) > 0.5)


def cpmobjektumokkivalasztasa(allomas, latott, t):
    beillesztett = []
    for obj in latott:
        p, v = allomas.kovetesek[obj.azon][1]
        sb = float(np.hypot(*v))
        ir = math.atan2(v[1], v[0]) if sb > 0.3 else 0.0
        elozo = allomas.utolsobeillesztes.get(obj.azon)
        maxszunet = 0.5 if obj.tipus == 'gyalogos' else 1.0
        if (elozo is None or t - elozo[0] >= maxszunet - 1e-9 or np.hypot(*(p - elozo[1])) > 4.0
                or abs(sb - elozo[2]) > 0.5
                or abs((ir - elozo[3] + math.pi) % (2 * math.pi) - math.pi) > math.radians(4)):
            beillesztett.append((obj, p, v))
            allomas.utolsobeillesztes[obj.azon] = (t, p.copy(), sb, ir)
    return beillesztett


def utkozeselorejelzes(ego, celpoz, celseb, celgyalogos):
    for tau in np.arange(0.0, elorejelzesihorizont, 0.05):
        epoz = ego.poz + ego.seb * tau
        eteglalap = befoglaloteglalap(epoz, ego.irany, jarmuhossz, jarmuszelesseg, nagyitas=0.3)
        opoz = celpoz + celseb * tau
        if celgyalogos:
            if korteglalaptavolsag(opoz, eteglalap) < gyalogossugar:
                return float(tau)
        else:
            sb = float(np.hypot(*celseb))
            oirany = celseb / sb if sb > 0.1 else np.array([0.0, 1.0])
            if atfedes(eteglalap, befoglaloteglalap(opoz, oirany, jarmuhossz, jarmuszelesseg)):
                return float(tau)
    return None
