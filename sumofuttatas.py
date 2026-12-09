import math
import os
import numpy as np

from v2xreteg import (objektum, v2xallomas, lepeskoz, egosebesseg, jarmuhossz, jarmuszelesseg, gyalogossugar,
                      fekezesilassulas, beavatkozasikeses, feldolgozasikeses, eszlelesivaloszinuseg, cammeret,
                      cpmalapmeret, cpmszenzorinfomeret, cpmobjektummeret, iranyvektor, poligonbefoglalo,
                      befoglaloteglalap, atfedes, korteglalaptavolsag, latja, meres, camesedekes,
                      cpmobjektumokkivalasztasa, utkozeselorejelzes, csomagvesztesiarany)
from halozatepites import halozatepites, halozat, sumobinaris

nezet = 'View #0'
szinego = (192, 106, 28, 255)
szinv2x = (63, 138, 70, 255)
szinnemv2x = (140, 150, 165, 255)
szincelismert = (200, 40, 40, 255)


def tracibetoltese(gui):
    if not gui:
        try:
            import libsumo
            return libsumo
        except ImportError:
            pass
    import traci
    return traci


def sumoparancs(szituacio, mag, gui, guikesleltetes=80):
    parancs = [sumobinaris('sumo-gui' if gui else 'sumo'), '-c', os.path.join(halozat, szituacio + '.sumocfg'),
               '--seed', str(mag), '--step-length', str(lepeskoz)]
    if gui:
        parancs += ['--start', '--delay', str(guikesleltetes), '--window-size', '1400,860', '--window-pos', '40,40']
    return parancs


def jarmuallapot(traci, azon, tipus='auto'):
    eleje = np.array(traci.vehicle.getPosition(azon))
    irany = iranyvektor(traci.vehicle.getAngle(azon))
    hossz = traci.vehicle.getLength(azon)
    sb = traci.vehicle.getSpeed(azon)
    return objektum(azon, tipus, eleje - irany * hossz / 2, irany * sb, irany, hossz,
                    traci.vehicle.getWidth(azon), eleje)


def gyalogosallapot(traci, azon):
    poz = np.array(traci.person.getPosition(azon))
    irany = iranyvektor(traci.person.getAngle(azon))
    return objektum(azon, 'gyalogos', poz, irany * traci.person.getSpeed(azon), irany,
                    2 * gyalogossugar, 2 * gyalogossugar, poz)


def biztonsagospozicio(traci, sav, pozicio):
    hossz = traci.lane.getLength(sav)
    return 1.0 <= pozicio <= hossz - 1.0


def savok(traci):
    lista = {}
    for sav in traci.lane.getIDList():
        lista.setdefault(traci.lane.getEdgeID(sav), []).append(sav)
    for el in lista:
        lista[el].sort()
    return lista


def atkelosav(traci, lista):
    for el, elsavok in lista.items():
        if not el.startswith(':'):
            continue
        for sav in elsavok:
            if list(traci.lane.getAllowed(sav)) != ['pedestrian']:
                continue
            alak = traci.lane.getShape(sav)
            ys = [p[1] for p in alak]
            if min(ys) < 0 < max(ys):
                return sav
    return None


def s1elokeszites(traci, beall, vel):
    lista = savok(traci)
    jarda = traci.lane.getShape(lista['wc'][0])
    ut = traci.lane.getShape(lista['wc'][1])
    xveg, yjarda = jarda[-1]
    atkelo = atkelosav(traci, lista)
    if atkelo is not None:
        alak = traci.lane.getShape(atkelo)
        xatk = sum(p[0] for p in alak) / len(alak)
        yatkdel = min(p[1] for p in alak)
    else:
        xatk, yatkdel = xveg + 4.0, -3.5
    yalso, yfelso = yjarda - 0.85, -3.0
    furgon = [(xveg - 7.5, yalso), (xveg - 1.0, yalso), (xveg - 1.0, yfelso), (xveg - 7.5, yfelso)]
    traci.polygon.setShape('furgon', furgon)
    akadalyok = [poligonbefoglalo(furgon)]
    furgonobj = objektum('furgon', 'statikus', np.array([xveg - 4.25, (yalso + yfelso) / 2]),
                         np.zeros(2), np.array([1.0, 0.0]), 6.5, yfelso - yalso, np.array([xveg - 1.0, -4.3]))

    traci.route.add('rego', ['wc', 'ce'])
    traci.route.add('rec', ['ec', 'cw'])
    traci.route.add('rcw', ['cw'])

    xego0 = -60.0
    traci.vehicle.add('ego', 'rego', typeID='egotipus', depart='now', departLane='1',
                      departPos=str(xego0 - ut[0][0]), departSpeed=str(egosebesseg))

    gyalogosseb = vel.uniform(1.2, 1.8)
    eltolas = vel.uniform(-1.0, 1.0)
    jardahossz = traci.lane.getLength(lista['wc'][0])
    xgy, ygy = xveg - 0.3, yjarda
    uthossza = math.hypot(xatk - xgy, yatkdel - ygy) + max(0.0, -1.75 - yatkdel)
    tutk = (xatk + eltolas - xego0) / egosebesseg
    tindulas = max(0.5, tutk - uthossza / gyalogosseb)
    traci.person.add('gyalogos', 'wc', jardahossz - 0.3, typeID='gyalogostipus')
    traci.person.appendWaitingStage('gyalogos', tindulas, 'varakozas')
    traci.person.appendWalkingStage('gyalogos', ['wc', 'cw'], 30.0, speed=gyalogosseb)

    v2xjarmuvek = set()
    ecsav, cwsav = lista['ec'][-1], lista['cw'][-1]
    ec = traci.lane.getShape(ecsav)
    cw = traci.lane.getShape(cwsav)
    x = vel.uniform(-150, -100)
    k = 0
    while x < 340:
        felszerelt = vel.random() < beall.elterjedtseg
        if x > 50.0:
            sav, utvonal, poz = ecsav, 'rec', ec[0][0] - x
        else:
            sav, utvonal, poz = cwsav, 'rcw', cw[0][0] - x
        if biztonsagospozicio(traci, sav, poz):
            azon = 'auto' + str(k)
            traci.vehicle.add(azon, utvonal, typeID='autotipus', depart='now', departLane='1',
                              departPos=str(poz), departSpeed='max')
            if felszerelt:
                v2xjarmuvek.add(azon)
            k += 1
        x += vel.exponential(50.0) + 8.0

    rsu = v2xallomas('rsu', rsu=True, poz=np.array([xveg + 4.0, -7.5]))
    return dict(akadalyok=akadalyok, statikus=[furgonobj], cel='gyalogos', celgyalogos=True, rsu=rsu,
                v2xjarmuvek=v2xjarmuvek, tutk=tindulas + uthossza / gyalogosseb, tindulas=tindulas,
                tvege=tindulas + uthossza / gyalogosseb + 3.0, celv2x=False)


def s2elokeszites(traci, beall, vel):
    lista = savok(traci)
    akadalyok = [poligonbefoglalo(traci.polygon.getShape('epulet'))]
    for azon, elek in (('rego', ['wj', 'je']), ('rcel', ['sj', 'jn']), ('rnj', ['nj', 'js']), ('rej', ['ej', 'jw'])):
        traci.route.add(azon, elek)

    xego0 = -67.75
    kozep0 = xego0 - jarmuhossz / 2
    celseb = vel.uniform(35, 45) / 3.6
    eltolas = vel.uniform(-1.5, 1.5)
    tutk = (1.75 + eltolas - kozep0) / egosebesseg
    yceleleje0 = (-1.75 + jarmuhossz / 2) - celseb * tutk
    wj = traci.lane.getShape(lista['wj'][0])
    sj = traci.lane.getShape(lista['sj'][0])
    traci.vehicle.add('ego', 'rego', typeID='egotipus', depart='now', departLane='0',
                      departPos=str(xego0 - wj[0][0]), departSpeed=str(egosebesseg))
    traci.vehicle.add('keresztezo', 'rcel', typeID='autotipus', depart='now', departLane='0',
                      departPos=str(yceleleje0 - sj[0][1]), departSpeed=str(celseb))
    v2xjarmuvek = set()
    celv2x = vel.random() < beall.elterjedtseg
    if celv2x:
        v2xjarmuvek.add('keresztezo')

    njsav, ejsav = lista['nj'][0], lista['ej'][0]
    nj = traci.lane.getShape(njsav)
    ej = traci.lane.getShape(ejsav)
    k = 0
    for utvonal, sav, kezdet in (('rnj', njsav, nj[0][1]), ('rej', ejsav, ej[0][0])):
        d = vel.uniform(15, 40)
        while d < 260:
            felszerelt = vel.random() < beall.elterjedtseg
            poz = kezdet - d
            if biztonsagospozicio(traci, sav, poz):
                azon = 'auto' + str(k)
                traci.vehicle.add(azon, utvonal, typeID='autotipus', depart='now', departLane='0',
                                  departPos=str(poz), departSpeed='max')
                if felszerelt:
                    v2xjarmuvek.add(azon)
                k += 1
            d += vel.exponential(60.0) + 8.0
    rsu = v2xallomas('rsu', rsu=True, poz=np.array([9.0, -9.0]))
    return dict(akadalyok=akadalyok, statikus=[], cel='keresztezo', celgyalogos=False, rsu=rsu,
                v2xjarmuvek=v2xjarmuvek, tutk=tutk, tindulas=None, tvege=tutk + 3.0, celv2x=celv2x,
                celseb=celseb)


class nincsmegfigyelo:
    def elokeszites(self, *adatok):
        pass

    def elsolepes(self, *adatok):
        pass

    def esemeny(self, *adatok):
        pass

    def tudomas(self, *adatok):
        pass

    def ciklus(self, *adatok):
        pass

    def vege(self, *adatok):
        pass


def egyfutas(beall, mag, gui=False, guikesleltetes=80, megfigyelo=None):
    halozatepites(beall.szituacio)
    traci = tracibetoltese(gui)
    traci.start(sumoparancs(beall.szituacio, mag, gui, guikesleltetes))
    m = megfigyelo or nincsmegfigyelo()
    try:
        eredmeny = futas(traci, beall, mag, gui, m)
        m.vege(eredmeny)
        return eredmeny
    finally:
        if gui:
            try:
                traci.close(False)
            except TypeError:
                traci.close()
        else:
            traci.close()


def generatorok(mag):
    sorozat = np.random.SeedSequence(mag)
    return [np.random.Generator(np.random.PCG64(x)) for x in sorozat.spawn(4)]


def futas(traci, beall, mag, gui, m):
    velforg, velego, velsegito, velkom = generatorok(mag)
    forg = (s1elokeszites if beall.szituacio == 's1' else s2elokeszites)(traci, beall, velforg)
    m.elokeszites(traci, beall, forg)
    akadalyok, celazon, celgyalogos = forg['akadalyok'], forg['cel'], forg['celgyalogos']
    v2xjarmuvek = forg['v2xjarmuvek']

    camhasznalat = beall.konfiguracio in ('b', 'c', 'd')
    cpmhasznalat = beall.konfiguracio in ('c', 'd')
    rsuhasznalat = beall.konfiguracio == 'd'
    allomasok = {}

    vilag = {}
    sajatkovetes = {}
    beerkezo = []
    cambajt = cpmbajt = camdb = cpmdb = 0
    ttudomas = tveszely = ttcfelismereskor = fekezeskezdete = None
    utkozott, utkozesiseb = False, 0.0
    egoseb = egosebesseg
    lepes = 0
    t = 0.0
    egobeallitva = celbeallitva = False
    szinezett = set()
    gyalogoselindult = False

    while t < forg['tvege']:
        traci.simulationStep()
        lepes += 1
        t = traci.simulation.getTime()
        jarmulista = set(traci.vehicle.getIDList())
        if 'ego' not in jarmulista:
            continue
        if not egobeallitva:
            traci.vehicle.setSpeedMode('ego', 0)
            m.elsolepes(traci)
            egobeallitva = True
        if beall.szituacio == 's2' and not celbeallitva and 'keresztezo' in jarmulista:
            traci.vehicle.setSpeedMode('keresztezo', 0)
            traci.vehicle.setSpeed('keresztezo', forg['celseb'])
            celbeallitva = True
        if gui:
            for a in jarmulista - szinezett:
                if a == 'ego':
                    traci.vehicle.setColor(a, szinego)
                elif not (a == celazon and ttudomas is not None):
                    traci.vehicle.setColor(a, szinv2x if a in v2xjarmuvek else szinnemv2x)
                szinezett.add(a)

        if fekezeskezdete is not None and t >= fekezeskezdete:
            egoseb = max(0.0, egoseb - fekezesilassulas * lepeskoz)
        traci.vehicle.setSpeed('ego', egoseb)

        ego = jarmuallapot(traci, 'ego', 'ego')
        cel = None
        if celgyalogos:
            if celazon in traci.person.getIDList():
                cel = gyalogosallapot(traci, celazon)
        elif celazon in jarmulista:
            cel = jarmuallapot(traci, celazon)

        if cel is not None:
            eteglalap = befoglaloteglalap(ego.poz, ego.irany, jarmuhossz, jarmuszelesseg)
            if celgyalogos:
                talalat = korteglalaptavolsag(cel.poz, eteglalap) < gyalogossugar
            else:
                talalat = atfedes(eteglalap, befoglaloteglalap(cel.poz, cel.irany, jarmuhossz, jarmuszelesseg))
            if talalat:
                utkozott, utkozesiseb = True, float(np.hypot(*ego.seb)) * 3.6
                m.esemeny(t, 'ÜTKÖZÉS ' + format(utkozesiseb, '.1f') + ' km/h sebességgel.', 'utkozes')
                break

        if forg['tindulas'] is not None and not gyalogoselindult and t >= forg['tindulas']:
            gyalogoselindult = True
            m.esemeny(t, 'A gyalogos elindul a kisteherautó mögül az átkelő felé.', 'info')
        if fekezeskezdete is not None and abs(t - fekezeskezdete) < lepeskoz / 2:
            m.esemeny(t, 'A fékek működésbe lépnek (vészfékezés 7 m/s² lassulással).', 'info')

        if lepes % 2:
            continue

        objektumok = [ego]
        for a in sorted(jarmulista - {'ego'}):
            objektumok.append(jarmuallapot(traci, a))
        for p in sorted(traci.person.getIDList()):
            objektumok.append(gyalogosallapot(traci, p))
        objektumok += forg['statikus']
        objszotar = {o.azon: o for o in objektumok}

        cellathato = False
        uzenetek = []
        for obj in objektumok[1:]:
            if obj.tipus == 'statikus':
                continue
            lathato = latja(ego.elsopoz, ego.irany, obj, akadalyok)
            if obj.azon == celazon:
                cellathato = lathato
            if lathato and velego.random() < eszlelesivaloszinuseg:
                sajatkovetes[obj.azon] = sajatkovetes.get(obj.azon, 0) + 1
                if sajatkovetes[obj.azon] >= 2:
                    pm, vm = meres(obj, velego)
                    beerkezo.append((t + feldolgozasikeses, t, obj.azon, pm, vm, 'sajat', 'ego'))
            elif not lathato:
                sajatkovetes[obj.azon] = 0

        if camhasznalat:
            for azon in ['ego'] + sorted(v2xjarmuvek):
                obj = objszotar.get(azon)
                if obj is None:
                    continue
                al = allomasok.setdefault(azon, v2xallomas(azon))
                if camesedekes(al, obj, t):
                    al.utolsocamido, al.utolsocampoz = t, obj.poz.copy()
                    al.utolsocamseb = float(np.hypot(*obj.seb))
                    camdb += 1
                    cambajt += cammeret
                    if azon != 'ego':
                        tav = float(np.hypot(*(obj.poz - ego.poz)))
                        sikeres = velkom.random() >= csomagvesztesiarany(tav, beall.tobbletvesztes)
                        if sikeres:
                            erkezes = t + beall.kesleltetes + velkom.uniform(0, beall.kesleltetesszoras)
                            beerkezo.append((erkezes, t, azon, obj.poz + velkom.normal(0, 0.3, 2), obj.seb.copy(),
                                             'cam', azon))
                        if azon == celazon:
                            uzenetek.append(('cam', azon, obj.poz.copy(), sikeres, True))

        if cpmhasznalat:
            kuldok = [(azon, objszotar[azon]) for azon in sorted(v2xjarmuvek) if azon in objszotar]
            if rsuhasznalat:
                kuldok.append(('rsu', None))
            for azon, kobj in kuldok:
                al = forg['rsu'] if azon == 'rsu' else allomasok.setdefault(azon, v2xallomas(azon))
                rsu = al.rsu
                fpoz = al.poz if rsu else kobj.elsopoz
                firany = None if rsu else kobj.irany
                latott = []
                for obj in objektumok:
                    if obj.azon == azon:
                        continue
                    lathato = latja(fpoz, firany, obj, akadalyok, rsu)
                    if lathato and velsegito.random() < eszlelesivaloszinuseg:
                        kov = al.kovetesek.setdefault(obj.azon, [0, None])
                        kov[0] += 1
                        kov[1] = meres(obj, velsegito)
                        if kov[0] >= 2:
                            latott.append(obj)
                    elif not lathato and obj.azon in al.kovetesek:
                        al.kovetesek[obj.azon][0] = 0
                if t - al.utolsocpmido < 0.1 - 1e-9:
                    continue
                beillesztett = cpmobjektumokkivalasztasa(al, latott, t)
                szenzorinfo = t - al.utolsoszenzorinfoido >= 1.0 - 1e-9
                if not beillesztett and not szenzorinfo:
                    continue
                al.utolsocpmido = t
                al.utolsoszenzorinfoido = t
                cpmdb += 1
                cpmbajt += cpmalapmeret + cpmszenzorinfomeret + cpmobjektummeret * len(beillesztett)
                kuldopoz = al.poz if rsu else kobj.poz
                tav = float(np.hypot(*(kuldopoz - ego.poz)))
                sikeres = velkom.random() >= csomagvesztesiarany(tav, beall.tobbletvesztes)
                if sikeres:
                    erkezes = t + beall.kesleltetes + velkom.uniform(0, beall.kesleltetesszoras)
                    for obj, pm, vm in beillesztett:
                        if obj.azon != 'ego':
                            beerkezo.append((erkezes, t, obj.azon, pm, vm, 'rsu' if rsu else 'cpm', azon))
                uzenetek.append(('rsu' if rsu else 'cpm', azon, np.array(kuldopoz, dtype=float), sikeres,
                                 any(o.azon == celazon for o, pp, vv in beillesztett)))

        megmarad = []
        for elem in beerkezo:
            erkezes, meresido, azon, pm, vm, forras, kuldo = elem
            if erkezes <= t + 1e-9:
                if azon not in vilag or vilag[azon][0] < meresido:
                    vilag[azon] = (meresido, pm, vm, forras)
                if azon == celazon and ttudomas is None:
                    ttudomas = t
                    if gui:
                        if celgyalogos:
                            traci.person.setColor(celazon, szincelismert)
                        else:
                            traci.vehicle.setColor(celazon, szincelismert)
                    m.tudomas(t, forras, kuldo)
            else:
                megmarad.append(elem)
        beerkezo = megmarad

        if tveszely is None and celazon in vilag:
            meresido, pm, vm, forras = vilag[celazon]
            ttc = utkozeselorejelzes(ego, pm + vm * (t - meresido), vm, celgyalogos)
            if ttc is not None:
                tveszely, ttcfelismereskor = t, ttc
                fekezeskezdete = t + beavatkozasikeses
                m.esemeny(t, 'ÜTKÖZÉSVESZÉLY! Az előrejelzés szerint ' + format(ttc, '.1f') +
                          ' s múlva ütközne, ezért vészfékezés indul.', 'veszely')

        ismert = None
        if celazon in vilag:
            meresido, pm, vm, forras = vilag[celazon]
            ismert = pm + vm * (t - meresido)
        m.ciklus(traci, t, ego, cel, cellathato, ismert, uzenetek, fekezeskezdete is not None)

    idotartam = max(t, lepeskoz)
    tutk = forg['tutk']
    return dict(tutkozesnevleges=tutk, ttudomas=ttudomas, tveszely=tveszely,
                ttcfelismereskor=ttcfelismereskor, utkozott=utkozott, utkozesisebkmh=utkozesiseb,
                elonytudomas=(tutk - ttudomas) if ttudomas is not None else None,
                figyelmeztetesiido=(tutk - tveszely) if tveszely is not None else None,
                cambajtpers=cambajt / idotartam, cpmbajtpers=cpmbajt / idotartam,
                camuzenetpers=camdb / idotartam, cpmuzenetpers=cpmdb / idotartam,
                celv2x=bool(forg['celv2x']),
                tevesriasztas=(forg['tindulas'] is not None and tveszely is not None
                               and tveszely < forg['tindulas']))
