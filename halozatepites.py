import os
import subprocess
import sys

mappa = os.path.dirname(os.path.abspath(sys.argv[0]))
halozat = os.path.join(mappa, 'halozat')


def sumobinaris(nev):
    kiterjesztes = '.exe' if os.name == 'nt' else ''
    for utvonal in sys.path:
        jelolt = os.path.join(utvonal, 'sumo', 'bin', nev + kiterjesztes)
        if os.path.isfile(jelolt):
            return jelolt
    return nev


def halozatepites(szituacio, kenyszer=False):
    kimenet = os.path.join(halozat, szituacio + '.net.xml')
    if os.path.exists(kimenet) and not kenyszer:
        return kimenet
    parancs = [sumobinaris('netconvert'),
               '--node-files', os.path.join(halozat, szituacio + '.nod.xml'),
               '--edge-files', os.path.join(halozat, szituacio + '.edg.xml'),
               '--output-file', kimenet,
               '--offset.disable-normalization', 'true',
               '--no-turnarounds', 'true',
               '--no-warnings', 'true',
               '--xml-validation', 'never']
    kapcsolatok = os.path.join(halozat, szituacio + '.con.xml')
    if os.path.exists(kapcsolatok):
        parancs += ['--connection-files', kapcsolatok, '--walkingareas', 'true']
    print('netconvert:', szituacio, flush=True)
    subprocess.run(parancs, check=True)
    return kimenet
