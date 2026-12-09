import csv
import glob
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import threading
import time

mappa = os.path.dirname(os.path.abspath(sys.argv[0]))
os.chdir(mappa)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

try:
    import tkinter as tk
    from tkinter import ttk, messagebox
except ImportError:
    print('A program grafikus felületéhez a tkinter modul kell, ez hiányzik a Python-telepítésből.')
    print('Telepítse újra a Pythont a python.org oldalról (a "tcl/tk and IDLE" opció legyen bejelölve).')
    input('Nyomjon Entert a kilépéshez...')
    sys.exit(1)

eredmenycsv = os.path.join('eredmenyek', 'osszes-futas.csv')
beallitasokszama = 78
csomagok = [('sumo', 'SUMO (eclipse-sumo)', True), ('traci', 'TraCI', True), ('sumolib', 'sumolib', True),
            ('numpy', 'NumPy', True), ('matplotlib', 'Matplotlib', True),
            ('libsumo', 'libsumo (gyorsítás, nem kötelező)', False)]
szituaciok = {'S1: takart gyalogos (parkoló kisteherautó mögül lép ki)': 's1',
              'S2: beláthatatlan kereszteződés (elsőbbséget nem adó autó)': 's2'}
konfiguraciok = [('a', 'A: csak saját szenzorok (kamera, radar, LiDAR)'),
                 ('b', 'B: saját szenzorok + CAM (a V2X-es járművek a saját helyzetüket küldik)'),
                 ('c', 'C: + CPM (a V2X-es járművek az általuk észlelt objektumokat is megosztják)'),
                 ('d', 'D: + CPM egy kamerás útmenti egységtől (RSU) is')]
sebessegek = {'nagyon lassú (0,25×)': 0.25, 'lassú (0,5×)': 0.5, 'valós idő (1×)': 1.0}
elterjedtsegek = ['0%', '20%', '40%', '50%', '60%', '80%', '100%']
ellenorzokod = ('import sys\n'
                'for m in sys.argv[1:]:\n'
                '    try:\n'
                '        exec("import " + m)\n'
                '        print(m, 1)\n'
                '    except Exception:\n'
                '        print(m, 0)\n')


def megnyit(utvonal):
    try:
        if os.name == 'nt':
            os.startfile(utvonal)
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', utvonal])
        else:
            subprocess.Popen(['xdg-open', utvonal])
    except Exception as hiba:
        messagebox.showerror('Hiba', 'Nem sikerült megnyitni: ' + utvonal + '\n' + str(hiba))


class folyamat:
    def indit(self, app, parancs, sorfeldolgozo=None, vege=None):
        self.app, self.vege, self.sorfeldolgozo = app, vege, sorfeldolgozo
        self.proc = subprocess.Popen(parancs, cwd=mappa, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                                     encoding='utf-8', errors='replace', bufsize=1)
        threading.Thread(target=self.olvas, daemon=True).start()
        return self

    def olvas(self):
        for sor in self.proc.stdout:
            self.app.sorok.put((self, sor.rstrip('\n'), None))
        kod = self.proc.wait()
        self.app.sorok.put((self, None, kod))

    def fut(self):
        return self.proc.poll() is None

    def leallit(self):
        if not self.fut():
            return
        if os.name == 'nt':
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.proc.pid)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        else:
            self.proc.terminate()


class alkalmazas:
    def inditas(self):
        self.ablak = tk.Tk()
        self.ablak.title('Kooperatív érzékelés (CPM): SUMO-szimuláció')
        self.ablak.geometry('1080x880')
        self.ablak.minsize(900, 720)
        self.sorok = queue.Queue()
        self.kiserlet = None
        self.kiserletkezdet = None
        self.utolsotabla = 0.0
        self.telepites = None
        self.hianyzik = []
        self.felulet()
        self.ablak.after(100, self.sorokfeldolgozasa)
        self.ablak.after(300, self.csomagokellenorzese)
        self.ablak.bind('<Destroy>', self.bezaras)
        self.ablak.mainloop()

    def felulet(self):
        fejlec = ttk.Frame(self.ablak, padding=(12, 10, 12, 4))
        fejlec.pack(fill='x')
        ttk.Label(fejlec, text='Kooperatív érzékelés vizsgálata takart veszélyhelyzetekben',
                  font=('Segoe UI', 15, 'bold')).pack(anchor='w')
        ttk.Label(fejlec, font=('Segoe UI', 10),
                  text='SUMO forgalomszimulátor + saját V2X-réteg (érzékelők, takarás, CAM- és CPM-üzenetek, '
                       'rádiós csatorna)').pack(anchor='w')

        self.lapok = ttk.Notebook(self.ablak)
        self.lapok.pack(fill='x', padx=12, pady=6)
        self.lapok.add(self.laptelepites(), text='  1. Telepítés  ')
        self.lapok.add(self.lapbemutato(), text='  2. Bemutató a SUMO-ban  ')
        self.lapok.add(self.lapkiserlet(), text='  3. Kísérletsor  ')
        self.lapok.add(self.lapkiertekeles(), text='  4. Kiértékelés  ')

        naplokeret = ttk.LabelFrame(self.ablak, text='Napló (a futó programok kimenete)', padding=6)
        naplokeret.pack(fill='both', expand=True, padx=12, pady=(0, 10))
        belso = ttk.Frame(naplokeret)
        belso.pack(fill='both', expand=True)
        self.naplo = tk.Listbox(belso, font=('Consolas', 10), activestyle='none', highlightthickness=0)
        fuggoleges = ttk.Scrollbar(belso, orient='vertical', command=self.naplo.yview)
        vizszintes = ttk.Scrollbar(naplokeret, orient='horizontal', command=self.naplo.xview)
        self.naplo.config(yscrollcommand=fuggoleges.set, xscrollcommand=vizszintes.set)
        fuggoleges.pack(side='right', fill='y')
        self.naplo.pack(side='left', fill='both', expand=True)
        vizszintes.pack(fill='x')
        ttk.Button(naplokeret, text='Napló törlése', command=lambda: self.naplo.delete(0, 'end')).pack(
            anchor='e', pady=(4, 0))

    def szoveg(self, szulo, szoveg):
        ttk.Label(szulo, wraplength=1000, justify='left', text=szoveg).pack(anchor='w')

    def laptelepites(self):
        lap = ttk.Frame(self.lapok, padding=12)
        self.szoveg(lap, 'A program futásához a SUMO forgalomszimulátor és néhány Python-csomag kell. Az alábbi '
                         'lista mutatja, mi van már telepítve. A hiányzó csomagokat a gomb internetkapcsolat '
                         'mellett automatikusan telepíti (ez néhány percig tarthat). A requirements.txt-ben nem pontos '
                         'verziók vannak, hanem minimumok, ezért a pip a megadottnál újabb verziót is telepíthet.')
        self.csomagcimkek = {}
        racs = ttk.Frame(lap, padding=(0, 8))
        racs.pack(anchor='w')
        for i, (modul, nev, kotelezo) in enumerate(csomagok):
            ttk.Label(racs, text=nev, width=36).grid(row=i, column=0, sticky='w')
            c = ttk.Label(racs, text='…', width=24)
            c.grid(row=i, column=1, sticky='w')
            self.csomagcimkek[modul] = c
        gombok = ttk.Frame(lap)
        gombok.pack(anchor='w', pady=4)
        self.telepitgomb = ttk.Button(gombok, text='Hiányzó csomagok telepítése', command=self.telepit)
        self.telepitgomb.pack(side='left')
        ttk.Button(gombok, text='Újraellenőrzés', command=self.csomagokellenorzese).pack(side='left', padx=8)
        return lap

    def lapbemutato(self):
        lap = ttk.Frame(self.lapok, padding=12)
        self.szoveg(lap, 'Egy futás lassítva, a SUMO grafikus ablakában. A narancssárga legyező azt mutatja, amit az '
                         'ego (a saját, narancssárga autó) érzékelői látnak; a takart rész kimarad belőle. Az egótól a '
                         'veszélyforrásig húzott vonal zöld, ha az ego közvetlenül látja, és piros, ha valami takarja. A '
                         'felvillanó vonalak a beérkező V2X-üzenetek (kék: CPM járműtől, lila: CPM az RSU-tól, türkiz: '
                         'CAM, szürke: elveszett). A piros pötty azt jelzi, hol sejti az ego a veszélyforrást. A '
                         'veszélyforrás sárga, amíg az ego nem tud róla, utána piros. A zöld autó V2X-képes, a szürke nem.')
        racs = ttk.Frame(lap, padding=(0, 10, 0, 0))
        racs.pack(anchor='w', fill='x')
        ttk.Label(racs, text='Szituáció:').grid(row=0, column=0, sticky='w', pady=3)
        self.szitvalaszto = ttk.Combobox(racs, values=list(szituaciok), state='readonly', width=62)
        self.szitvalaszto.current(0)
        self.szitvalaszto.grid(row=0, column=1, sticky='w')

        ttk.Label(racs, text='Konfiguráció:').grid(row=1, column=0, sticky='nw', pady=3)
        self.konf = tk.StringVar(value='c')
        kk = ttk.Frame(racs)
        kk.grid(row=1, column=1, sticky='w')
        for betu, szoveg in konfiguraciok:
            ttk.Radiobutton(kk, text=szoveg, value=betu, variable=self.konf).pack(anchor='w')

        ttk.Label(racs, text='V2X-elterjedtség:').grid(row=2, column=0, sticky='w', pady=3)
        ek = ttk.Frame(racs)
        ek.grid(row=2, column=1, sticky='w')
        self.elterj = ttk.Combobox(ek, values=elterjedtsegek, state='readonly', width=8)
        self.elterj.current(3)
        self.elterj.pack(side='left')
        ttk.Label(ek, text='  (a járművek hány százaléka képes V2X-kommunikációra)').pack(side='left')

        ttk.Label(racs, text='Lejátszási sebesség:').grid(row=3, column=0, sticky='w', pady=3)
        self.sebesseg = ttk.Combobox(racs, values=list(sebessegek), state='readonly', width=22)
        self.sebesseg.current(1)
        self.sebesseg.grid(row=3, column=1, sticky='w')

        ttk.Label(racs, text='Véletlenmag:').grid(row=4, column=0, sticky='w', pady=3)
        mk = ttk.Frame(racs)
        mk.grid(row=4, column=1, sticky='w')
        self.mag = tk.StringVar(value='1003')
        ttk.Entry(mk, textvariable=self.mag, width=8).pack(side='left')
        ttk.Button(mk, text='Új véletlen helyzet',
                   command=lambda: self.mag.set(str(random.randint(1000, 9999)))).pack(side='left', padx=6)
        ttk.Label(mk, text='(azonos maggal ugyanaz a forgalmi helyzet ismétlődik, így A és D ugyanazon a helyzeten '
                           'hasonlítható össze)').pack(side='left')

        ttk.Button(lap, text='▶  Bemutató indítása', command=self.bemutato).pack(anchor='w', pady=(12, 0))
        return lap

    def lapkiserlet(self):
        lap = ttk.Frame(self.lapok, padding=12)
        self.szoveg(lap, 'A teljes kísérletsor 78 beállítást (2 szituáció, 4 konfiguráció, különböző elterjedtség, '
                         'késleltetés és csomagvesztés) futtat le, mindegyiket sokszor, más-más véletlen forgalmi '
                         'helyzettel. A futások grafikus felület nélkül, több párhuzamos SUMO-példányban zajlanak. '
                         'Megszakítás után újraindítva ott folytatja, ahol abbahagyta.')
        sor = ttk.Frame(lap, padding=(0, 8))
        sor.pack(anchor='w')
        ttk.Label(sor, text='Futások száma beállításonként:').pack(side='left')
        self.futasok = ttk.Combobox(sor, values=['10 (gyors próba, 780 futás)', '30 (2340 futás)',
                                                 '100 (a dolgozat eredményei, 7800 futás)'],
                                    state='readonly', width=40)
        self.futasok.current(2)
        self.futasok.pack(side='left', padx=6)
        ttk.Label(sor, text='   Párhuzamos SUMO-példányok:').pack(side='left')
        self.parhuzamos = ttk.Combobox(sor, values=['1', '2', '4', '6', '8', '12', '16'], state='readonly', width=5)
        self.parhuzamos.current(2)
        self.parhuzamos.pack(side='left', padx=6)
        gombok = ttk.Frame(lap)
        gombok.pack(anchor='w')
        self.kiserletgomb = ttk.Button(gombok, text='▶  Kísérletsor indítása', command=self.kiserletinditasa)
        self.kiserletgomb.pack(side='left')
        self.leallitgomb = ttk.Button(gombok, text='■  Leállítás', command=self.kiserletleallitasa, state='disabled')
        self.leallitgomb.pack(side='left', padx=8)
        ttk.Button(gombok, text='Korábbi eredmények archiválása', command=self.archival).pack(side='left', padx=8)

        self.folyamatsav = ttk.Progressbar(lap, length=600, mode='determinate')
        self.folyamatsav.pack(anchor='w', pady=(10, 2), fill='x')
        self.folyamatcimke = ttk.Label(lap, text='Még nem indult el.')
        self.folyamatcimke.pack(anchor='w')

        keret = ttk.LabelFrame(lap, text='Élő eredménytábla: ütközési arány 60%-os V2X-elterjedtségnél '
                                         '(az A konfiguráció nem függ az elterjedtségtől)', padding=6)
        keret.pack(anchor='w', fill='x', pady=(8, 0))
        oszlopok = ('szit', 'a', 'b', 'c', 'd')
        self.tabla = ttk.Treeview(keret, columns=oszlopok, show='headings', height=2)
        for o, fej, sz in zip(oszlopok, ('Szituáció', 'A: saját szenzor', 'B: + CAM', 'C: + CPM', 'D: + RSU'),
                              (300, 150, 150, 150, 150)):
            self.tabla.heading(o, text=fej)
            self.tabla.column(o, width=sz, anchor='w' if o == 'szit' else 'center')
        self.tabla.pack(fill='x')
        self.tablasorok = {s: self.tabla.insert('', 'end', values=(n, 'még nincs', 'még nincs', 'még nincs', 'még nincs'))
                           for s, n in (('s1', 'S1: takart gyalogos'), ('s2', 'S2: beláthatatlan kereszteződés'))}
        self.ablak.after(500, self.tablafrissitese)
        return lap

    def lapkiertekeles(self):
        lap = ttk.Frame(self.lapok, padding=12)
        self.szoveg(lap, 'A kiértékelés a kísérletsor eredményeiből összesítő táblázatokat (95%-os Wilson-féle '
                         'konfidenciaintervallummal) és a dolgozatban szereplő grafikonokat készíti el, majd itt meg '
                         'is jeleníti őket. Az eredmények az eredmenyek, a grafikonok az abrak mappába kerülnek.')
        gombok = ttk.Frame(lap, padding=(0, 10))
        gombok.pack(anchor='w')
        ttk.Button(gombok, text='▶  Kiértékelés és grafikonok', command=self.kiertekeles).pack(side='left')
        ttk.Button(gombok, text='Grafikonok megtekintése', command=self.grafikonok).pack(side='left', padx=8)
        ttk.Button(gombok, text='Eredménymappa megnyitása',
                   command=lambda: megnyit(os.path.join(mappa, 'eredmenyek'))).pack(side='left')
        return lap

    def ir(self, szoveg, fajta=None):
        self.naplo.insert('end', szoveg)
        szinek = {'fontos': '#b00020', 'jo': '#1b7a2e', 'info': '#1f4e9c'}
        if fajta in szinek:
            self.naplo.itemconfig('end', fg=szinek[fajta])
        self.naplo.see('end')

    def sorokfeldolgozasa(self):
        try:
            while True:
                fo, sor, kod = self.sorok.get(block=False)
                if sor is None:
                    if fo.vege:
                        fo.vege(kod)
                    continue
                if fo.sorfeldolgozo and fo.sorfeldolgozo(sor):
                    continue
                fajta = None
                if any(k in sor for k in ('ÜTKÖZÉS', 'HIBA', 'Error', 'Traceback')):
                    fajta = 'fontos'
                elif any(k in sor for k in ('TUDOMÁSSZERZÉS', 'nem történt ütközés', 'kész', 'Successfully')):
                    fajta = 'jo'
                elif sor.startswith('['):
                    fajta = 'info'
                self.ir(sor, fajta)
        except queue.Empty:
            pass
        except tk.TclError:
            return
        self.ablak.after(100, self.sorokfeldolgozasa)

    def csomagokellenorzese(self):
        eredmeny = subprocess.run([sys.executable, '-c', ellenorzokod] + [m for m, n, k in csomagok],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        van = {}
        for sor in eredmeny.stdout.splitlines():
            reszek = sor.split()
            if len(reszek) == 2:
                van[reszek[0]] = reszek[1] == '1'
        if not van.get('sumo') and shutil.which('sumo'):
            van['sumo'] = True
        self.hianyzik = []
        for modul, nev, kotelezo in csomagok:
            if van.get(modul):
                self.csomagcimkek[modul].config(text='✔ telepítve', foreground='#1b7a2e')
            elif kotelezo:
                self.csomagcimkek[modul].config(text='✘ hiányzik', foreground='#b00020')
                self.hianyzik.append(modul)
            else:
                self.csomagcimkek[modul].config(text='– nincs (nem baj)', foreground='#777777')
        if self.hianyzik:
            self.ir('Hiányzó csomagok: ' + ', '.join(self.hianyzik) + '; ezek az „1. Telepítés” lapon telepíthetők.',
                    'fontos')
            self.lapok.select(0)
        return not self.hianyzik

    def telepit(self):
        if self.telepites and self.telepites.fut():
            return
        self.telepitgomb.config(state='disabled')
        self.ir('Csomagok telepítése (pip)… Ez néhány percig is eltarthat.', 'info')

        def vege2(kod2):
            self.telepitgomb.config(state='normal')
            if self.csomagokellenorzese():
                self.ir('Minden szükséges csomag telepítve. Jöhet a „2. Bemutató” vagy a „3. Kísérletsor”.', 'jo')

        def vege(kod):
            if kod != 0:
                self.ir('A telepítés hibával állt le. Ellenőrizze az internetkapcsolatot, és nézze meg a fenti '
                        'hibaüzenetet.', 'fontos')
                self.telepitgomb.config(state='normal')
                self.csomagokellenorzese()
                return
            self.ir('A kötelező csomagok telepítve. A gyorsító libsumo telepítésének kísérlete '
                    '(ha nem sikerül, a program enélkül is működik)…', 'info')
            self.telepites = folyamat().indit(self, [sys.executable, '-m', 'pip', 'install', 'libsumo'], vege=vege2)

        self.telepites = folyamat().indit(self, [sys.executable, '-m', 'pip', 'install', '-r', 'requirements.txt'],
                                          vege=vege)

    def bemutato(self):
        if not self.csomagokellenorzese():
            return
        try:
            mag = int(self.mag.get())
        except ValueError:
            messagebox.showwarning('Véletlenmag', 'A véletlenmag egész szám legyen (például 1003).')
            return
        szit = szituaciok[self.szitvalaszto.get()]
        elterj = int(self.elterj.get().rstrip('%')) / 100
        seb = sebessegek[self.sebesseg.get()]
        konf = self.konf.get()
        self.ir('')
        self.ir('Bemutató indul: ' + szit.upper() + ', ' + konf.upper() + ' konfiguráció, ' +
                format(elterj * 100, '.0f') + '% elterjedtség, mag ' + str(mag) +
                '. A SUMO-ablak néhány másodperc múlva megjelenik.', 'info')

        def vege(kod):
            if kod == 0:
                self.ir('A bemutató véget ért.')
            else:
                self.ir('A bemutató hibával állt le (kód: ' + str(kod) + '); a hibaüzenet fent látható.', 'fontos')

        folyamat().indit(self, [sys.executable, 'bemutato.py', szit, konf, str(elterj), str(mag), str(seb)],
                         vege=vege)

    def kiserletinditasa(self):
        if not self.csomagokellenorzese():
            return
        if self.kiserlet and self.kiserlet.fut():
            return
        n = int(self.futasok.get().split()[0])
        p = self.parhuzamos.get()
        self.ir('')
        self.ir('A kísérletsor indul (' + str(n) + ' futás beállításonként, összesen ' +
                str(n * beallitasokszama) + ', ' + p + ' párhuzamos példánnyal).', 'info')
        self.kiserletgomb.config(state='disabled')
        self.leallitgomb.config(state='normal')
        self.folyamatsav.config(value=0, maximum=1)
        self.kiserletkezdet = None

        def sor(s):
            talalat = re.match(r'^(\d+) / (\d+) kész', s)
            if talalat:
                i, osszes = int(talalat.group(1)), int(talalat.group(2))
                if self.kiserletkezdet is None:
                    self.kiserletkezdet = (time.time(), i)
                self.folyamatsav.config(maximum=osszes, value=i)
                t0, i0 = self.kiserletkezdet
                eltelt = time.time() - t0
                hatra = ''
                if i > i0 and eltelt > 2:
                    mp = (osszes - i) * eltelt / (i - i0)
                    if mp >= 3600:
                        hatra = ', hátralévő idő kb. ' + str(int(mp // 3600)) + ' óra ' + str(int(mp % 3600 // 60)) + ' perc'
                    else:
                        hatra = ', hátralévő idő kb. ' + str(int(mp // 60)) + ' perc ' + str(int(mp % 60)) + ' mp'
                self.folyamatcimke.config(text=str(i) + ' / ' + str(osszes) + ' futás kész (' +
                                          format(100 * i / osszes, '.0f') + '%)' + hatra)
                self.tablafrissitese(kenyszer=False)
                return True
            if 'futás van hátra' in s:
                self.folyamatcimke.config(text=s)
            return False

        def vege(kod):
            self.kiserletgomb.config(state='normal')
            self.leallitgomb.config(state='disabled')
            self.tablafrissitese()
            if kod == 0:
                self.folyamatcimke.config(text='A kísérletsor elkészült. Jöhet a „4. Kiértékelés”.')
                self.ir('A kísérletsor elkészült. Jöhet a „4. Kiértékelés”.', 'jo')
            else:
                self.folyamatcimke.config(text='A kísérletsor leállt; újraindítva ott folytatja, ahol abbahagyta.')

        self.kiserlet = folyamat().indit(self, [sys.executable, 'kiserletekfuttatasa.py', str(n), p],
                                         sorfeldolgozo=sor, vege=vege)

    def kiserletleallitasa(self):
        if self.kiserlet and self.kiserlet.fut():
            self.kiserlet.leallit()
            self.ir('A kísérletsor leállítva. Az eddigi eredmények megmaradtak.', 'fontos')

    def archival(self):
        if self.kiserlet and self.kiserlet.fut():
            messagebox.showinfo('Archiválás', 'Előbb állítsa le a futó kísérletsort.')
            return
        if not os.path.exists('eredmenyek'):
            messagebox.showinfo('Archiválás', 'Nincsenek korábbi eredmények.')
            return
        if not messagebox.askyesno('Archiválás', 'A korábbi eredmények átkerülnek egy eredmenyek-<dátum> mappába, '
                                                 'és a következő kísérletsor elölről indul. Folytatja?'):
            return
        uj = time.strftime('eredmenyek-%Y%m%d-%H%M%S')
        shutil.move('eredmenyek', uj)
        self.ir('A korábbi eredmények a(z) ' + uj + ' mappába kerültek.', 'info')
        self.tablafrissitese()

    def tablafrissitese(self, kenyszer=True):
        if not kenyszer and time.time() - self.utolsotabla < 3:
            return
        self.utolsotabla = time.time()
        szamlalo = {}
        try:
            with open(eredmenycsv, encoding='utf-8') as f:
                for s in csv.DictReader(f):
                    if s.get('hiba') or s.get('kiserlet') != 'elterjedtseg':
                        continue
                    konf, elterj = s['konfiguracio'], float(s['elterjedtseg'])
                    if (konf == 'a' and elterj == 0.0) or (konf != 'a' and abs(elterj - 0.6) < 1e-9):
                        k = (s['szituacio'], konf)
                        n, u = szamlalo.get(k, (0, 0))
                        szamlalo[k] = (n + 1, u + (s['utkozott'].lower() == 'true'))
        except (OSError, KeyError, ValueError):
            pass
        for szit, azon in self.tablasorok.items():
            ertekek = list(self.tabla.item(azon, 'values'))
            for i, konf in enumerate('abcd', 1):
                n, u = szamlalo.get((szit, konf), (0, 0))
                ertekek[i] = (format(100 * u / n, '.0f') + '% (' + str(n) + ' futás)') if n else 'még nincs'
            self.tabla.item(azon, values=ertekek)

    def kiertekeles(self):
        if not os.path.exists(eredmenycsv):
            messagebox.showinfo('Kiértékelés', 'Még nincsenek eredmények. Előbb futtassa a „3. Kísérletsor” lapot.')
            return
        self.ir('')
        self.ir('Kiértékelés…', 'info')

        def vege(kod):
            if kod == 0:
                self.ir('A kiértékelés elkészült.', 'jo')
                self.grafikonok()
            else:
                self.ir('A kiértékelés hibával állt le; a hibaüzenet fent látható.', 'fontos')

        folyamat().indit(self, [sys.executable, 'kiertekeles.py'], vege=vege)

    def grafikonok(self):
        kepek = sorted(glob.glob(os.path.join(mappa, 'abrak', '*.png')))
        if not kepek:
            messagebox.showinfo('Grafikonok', 'Még nincsenek grafikonok. Előbb futtassa a kiértékelést.')
            return
        nezo = tk.Toplevel(self.ablak)
        nezo.title('Eredmények: grafikonok')
        nezo.geometry('1100x800')
        allapot = {'i': 0, 'foto': None}
        felso = ttk.Frame(nezo, padding=6)
        felso.pack(fill='x')
        vaszon = ttk.Label(nezo, anchor='center')
        cim = ttk.Label(felso, font=('Segoe UI', 11, 'bold'))

        def mutat():
            utvonal = kepek[allapot['i']]
            try:
                foto = tk.PhotoImage(file=utvonal)
                arany = max(1, -(-foto.width() // 1060), -(-foto.height() // 720))
                allapot['foto'] = foto.subsample(arany) if arany > 1 else foto
                vaszon.config(image=allapot['foto'], text='')
            except tk.TclError as hiba:
                vaszon.config(image='', text='A kép nem jeleníthető meg: ' + str(hiba))
            cim.config(text=str(allapot['i'] + 1) + ' / ' + str(len(kepek)) + ':  ' + os.path.basename(utvonal))

        def lapoz(d):
            allapot['i'] = (allapot['i'] + d) % len(kepek)
            mutat()

        ttk.Button(felso, text='◀ Előző', command=lambda: lapoz(-1)).pack(side='left')
        ttk.Button(felso, text='Következő ▶', command=lambda: lapoz(1)).pack(side='left', padx=6)
        cim.pack(side='left', padx=12)
        ttk.Button(felso, text='Összefoglaló táblázatok', command=lambda: self.osszefoglalo(nezo)).pack(side='right')
        vaszon.pack(fill='both', expand=True)
        nezo.bind('<Left>', lambda e: lapoz(-1))
        nezo.bind('<Right>', lambda e: lapoz(1))
        mutat()

    def osszefoglalo(self, szulo):
        utvonal = os.path.join(mappa, 'eredmenyek', 'osszefoglalo.txt')
        if not os.path.exists(utvonal):
            messagebox.showinfo('Összefoglaló', 'Az összefoglaló még nem készült el.', parent=szulo)
            return
        ablak = tk.Toplevel(szulo)
        ablak.title('Összefoglaló táblázatok')
        ablak.geometry('1000x650')
        szoveg = tk.Text(ablak, font=('Consolas', 10), wrap='none')
        gorgeto = ttk.Scrollbar(ablak, orient='vertical', command=szoveg.yview)
        szoveg.config(yscrollcommand=gorgeto.set)
        gorgeto.pack(side='right', fill='y')
        szoveg.pack(fill='both', expand=True)
        with open(utvonal, encoding='utf-8') as f:
            szoveg.insert('1.0', f.read())
        szoveg.config(state='disabled')

    def bezaras(self, esemeny):
        if esemeny.widget is self.ablak and self.kiserlet and self.kiserlet.fut():
            self.kiserlet.leallit()


print('Ez a fekete ablak a program része (ide is kerülhetnek üzenetek), ne zárja be.')
print('A program ablaka külön nyílik meg.')
try:
    alkalmazas().inditas()
except Exception:
    import logging
    logging.exception('Hiba történt')
    input('Nyomjon Entert a kilépéshez...')
