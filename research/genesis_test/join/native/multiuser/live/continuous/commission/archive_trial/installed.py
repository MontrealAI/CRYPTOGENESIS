"""Load only the checked mirror2 reader, never Python modules from a proof directory."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from release import check, readback, runtime


def bind(app):
    check(sys.flags.isolated and sys.dont_write_bytecode and __debug__, 'Use python -I -B')
    for key in ('NODE_PATH', 'NODE_OPTIONS', 'PYTHONHOME', 'PYTHONPATH', 'MESH_TRACE'):
        os.environ.pop(key, None)
    runtime()
    readback(app)
    base = app/'native/station1'
    mesh = base/'research/genesis_test/join/native/multiuser/live/continuous/mesh'
    os.environ['BEACON_MESH'] = str(mesh)
    sys.path[:0] = list(map(str, [app/'beacon', app/'native/stream2', mesh, mesh.parent,
                                 mesh.parents[1], mesh.parents[2], mesh.parents[3]/'web', base]))
