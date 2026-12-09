Collective perception (CPM) study in a SUMO + TraCI environment

Appendix to the BSc thesis
Imre Miklós Mester: Autonomous Vehicles and IoT. The Role of IoT in Self-Driving Cars.
University of Nyíregyháza, 2026

SUMO (Simulation of Urban MObility) simulates the traffic: vehicles, the pedestrian, the
intersection and the right-of-way rules. Through the TraCI interface a Python program controls
the ego vehicle and adds the V2X layer: a sensor model (field of view, range, occlusion),
CAM and CPM messages, and the radio channel.

Note: file, folder and variable names in the source code and the user interface are in Hungarian.


1. Development tools and versions

    SUMO 1.28.0 (eclipse-sumo Python package; sumo, sumo-gui, netconvert)
    traci, sumolib, libsumo 1.28.0 (libsumo is optional, it only speeds things up)
    Python 3.9 or newer, Tkinter (installed together with Python);
    developed and tested with Python 3.15.2
    NumPy 1.24 or newer, Matplotlib 3.7 or newer

The required packages are listed in requirements.txt. It does not pin exact versions but
gives minimum versions (e.g. eclipse-sumo>=1.20), so pip may install newer releases. This way
the installation does not fail if an exact version is not available for your Python version.
The results in the thesis were produced with SUMO 1.28.0. To install exactly this version:
    pip install eclipse-sumo==1.28.0 traci==1.28.0 sumolib==1.28.0
The exact versions of all packages actually used for the experiments are pinned in
requirements-pontos.txt. The same environment can be reproduced with:
    pip install -r requirements-pontos.txt


2. Starting the program

  1. Install Python (https://www.python.org/downloads/). On the first screen of the
     installer, tick "Add Python to PATH".
  2. Double-click program.py (or run: python program.py).
     A black console window opens next to the program window; it is part of the program.

The window has four tabs:

  1. Telepítés (installation): shows which packages are installed and installs the
     missing ones with one button (internet connection needed).
  2. Bemutató (demo): one selected run, slowed down, with explanatory drawings in the
     SUMO GUI (see section 3).
  3. Kísérletsor (experiments): the full experiment set (10, 30 or 100 runs per setting;
     with 100 it is 7800 runs, taking about half an hour to three hours) with a progress
     bar, remaining time and a live results table. If interrupted, it resumes where it
     stopped.
  4. Kiértékelés (evaluation): summary tables and charts, displayed in the program.

The log at the bottom of the window shows the messages of the running parts.


3. Drawings and colours in the demo

    orange car:          the ego vehicle
    green or grey car:   V2X-equipped or non-equipped vehicle
    yellow or red:       the hazard (pedestrian or crossing car); yellow while the ego is
                         unaware of it, red once the ego has become aware of it
    orange fan:          field of view of the ego's sensors; occluded parts are cut out
    blue area:           field of view of the roadside unit (RSU), configuration D
    line from the ego to the hazard: green if directly visible, red if occluded
    flashing lines:      received V2X messages; blue: CPM from a vehicle, purple: CPM from
                         the RSU, cyan: CAM, grey: lost message; a thick line is a message
                         about the hazard
    red dot:             where the ego believes the hazard is, based on received information

At important events the playback pauses briefly and the log prints them with a timestamp.
The same random seed reproduces the same traffic situation, so for example configurations
A and D can be compared on the same situation.


4. Manual run (from a command prompt opened in this folder)

    pip install -r requirements.txt
    python kiserletekfuttatasa.py 100 4
        full experiment set (runs per setting, number of parallel SUMO instances;
        resumable)
    python kiertekeles.py
        summary and charts (eredmenyek folder, abrak folder)
    python bemutato.py s1 d 0.5 1003 0.5
        demo (scenario, configuration, penetration rate, random seed, playback speed)

The road networks (halozat/s1.net.xml, s2.net.xml) are built automatically on the first run.

The results of the 7800 runs reported in the thesis are included in
eredmenyek/osszes-futas.csv, so the evaluation tab works immediately. To re-run the
experiments, first move this file aside with the "Korábbi eredmények archiválása" button.


5. Scenarios and configurations

S1, occluded pedestrian: two-way road with a zebra crossing; a pedestrian steps out from
    behind a van parked half on the pavement right before the crossing.
S2, blind intersection: a corner building hides a vehicle approaching from the side road
    that fails to give way.
Both scenarios are timed so that a collision occurs without intervention (worst case).

A: on-board sensors only
B: on-board sensors and CAM
C: in addition, CPM from vehicles
D: in addition, a camera-equipped RSU sending CPM


6. Files

    program.py:              launcher with graphical user interface
    halozat folder:          SUMO inputs (*.nod.xml, *.edg.xml, s1.con.xml,
                             *.poly.xml with the occluders, tipusok.rou.xml, *.sumocfg)
    halozatepites.py:        building the road networks (netconvert)
    v2xreteg.py:             V2X layer: sensing, occlusion, CAM and CPM, channel,
                             collision prediction, parameters
    sumofuttatas.py:         one run: scenario set-up and TraCI control loop
    kiserletekfuttatasa.py:  distributes the experiments to parallel worker processes
    dolgozo.py:              one worker process: runs the assigned simulations
    kiertekeles.py:          aggregation and charts
    bemutato.py:             slowed-down visualisation with explanatory drawings
    requirements.txt:        required Python packages (minimum versions)
    requirements-pontos.txt: exact package versions used for the experiments
    olvassel.txt, readme.txt: Hungarian and English description


7. Output fields (eredmenyek/osszes-futas.csv)

    utkozott:            collision occurred
    utkozesisebkmh:      ego speed at collision [km/h]
    ttudomas:            time the ego first became aware of the hazard [s]
    tveszely:            time the collision risk was detected (braking starts) [s]
    ttcfelismereskor:    time to collision at detection [s]
    tutkozesnevleges:    nominal collision time without intervention [s]
    figyelmeztetesiido:  time from detection to the nominal collision [s]
    elonytudomas:        time from awareness to the nominal collision [s]
    cambajtpers, cpmbajtpers: channel load [bytes/s]
    celv2x:              whether the crossing vehicle was V2X-equipped (S2)
    tevesriasztas:       whether the ego braked before the pedestrian started (S1)
    hiba:                error message if a run failed


8. Troubleshooting

  If program.py does not start on double-click, run it from a command prompt
  (python program.py) to see the error message.
  If tkinter is missing, reinstall Python from python.org with "tcl/tk and IDLE" ticked.
  If the package installation fails, check the internet connection. A failed libsumo
  installation is not a problem; the program works without it, only more slowly.
  If the SUMO window does not appear, wait a few seconds; the log shows any error.
