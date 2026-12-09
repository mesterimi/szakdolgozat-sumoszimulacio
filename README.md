Kooperatív érzékelés (CPM) vizsgálata SUMO és TraCI környezetben

Szakdolgozati melléklet. Mester Imre Miklós: Autonóm járművek és IoT. Az IoT szerepe az önvezető autóknál. Nyíregyházi Egyetem, 2026. Konzulens: Vegera József mesteroktató.

A program azt vizsgálja, hogy a V2X kommunikáció, azon belül a kollektív érzékelési üzenet (Collective Perception Message, CPM) mennyivel csökkenti az ütközések számát olyan helyzetekben, ahol a saját jármű (ego) érzékelői nem látják a veszélyforrást. A forgalmat a SUMO szimulálja, a V2X réteget (érzékelők, takarás, CAM és CPM üzenetek, rádiós csatorna) a Python program adja hozzá a TraCI interfészen keresztül.


vizsgált szituációk és konfigurációk

S1: takart gyalogos: egy parkoló kisteherautó mögül a gyalogátkelőre lépő gyalogos

S2: beláthatatlan kereszteződés: épület takarja az elsőbbséget meg nem adó keresztező járművet

A: csak saját szenzorok

B: saját szenzorok és CAM

C: ezen felül CPM a járművektől

D: ezen felül egy kamerával felszerelt, CPM-et küldő út menti egység (RSU)


eredményállomány

A dolgozatban szereplő 7800 futás nyers eredménye az eredmenyek/osszes-futas.csv fájlban található. A mezők leírása az olvassel.txt 7. pontjában olvasható. A python kiertekeles.py parancs ebből a fájlból állítja elő a dolgozat összesítő táblázatait és grafikonjait (14-18. ábra).


telepítés és futtatás

A program a SUMO 1.28.0 verziójával és Python 3.15.2-vel készült (Python 3.9 vagy újabb szükséges).

    pip install -r requirements-pontos.txt
    python program.py

A requirements-pontos.txt a kísérletekhez ténylegesen használt csomagverziókat rögzíti, így a dolgozat eredményei ugyanazzal a környezettel reprodukálhatók. A requirements.txt csak minimális verziókat ad meg; akkor érdemes használni, ha a pontos verziók valamelyike az adott Python verzióhoz nem érhető el.

Az indítóprogram négy lapja: telepítés, bemutató (egy futás lassítva, magyarázó rajzokkal a SUMO grafikus ablakában), kísérletsor és kiértékelés. Parancssorból:

    python kiserletekfuttatasa.py 100 4
    python kiertekeles.py
    python bemutato.py s1 d 0.5 1003 0.5

Az első parancs a teljes kísérletsort futtatja (beállításonként 100 futás, 4 párhuzamos SUMO példány), a második összesít, a harmadik egy bemutató futást indít (szituáció, konfiguráció, elterjedtség, véletlenmag, lejátszási sebesség). Azonos véletlenmag mindig ugyanazt a futást adja.

A kísérletsor újrafuttatása előtt a meglévő eredményállományt félre kell tenni (az indítóprogram „Korábbi eredmények archiválása” gombjával), mert a program a már elkészült futásokat kihagyja.


fájlok

program.py: indítóprogram grafikus felülettel

halozat: SUMO bemenetek (csomópontok, élek, takaró épületek, járműtípusok)

halozatepites.py: az úthálózatok elkészítése netconverttel

v2xreteg.py: V2X réteg: érzékelés, takarás, CAM és CPM, csatorna, ütközés előrejelzés

sumofuttatas.py: egy futás: forgatókönyv és TraCI vezérlési ciklus

kiserletekfuttatasa.py, dolgozo.py: a kísérletsor párhuzamos futtatása

kiertekeles.py: összesítés és grafikonok

bemutato.py: lassított, magyarázó rajzokkal kiegészített megjelenítés

olvassel.txt, readme.txt: részletes leírás magyarul és angolul


english summary

Bachelor thesis supplement (University of Nyíregyháza, 2026). The program evaluates how V2X Collective Perception Messages reduce collisions in two occlusion scenarios (hidden pedestrian, blind intersection) using SUMO 1.28.0 and TraCI. Install with pip install -r requirements-pontos.txt, start with python program.py. The raw results of the 7800 runs reported in the thesis are in eredmenyek/osszes-futas.csv; see readme.txt for details.


licenc

MIT, lásd a LICENSE fájlt.
