"""Read-only, opt-in round trip of every drawing brush in a local CSP library.

Only aggregate counts, parameter column names and integer variant IDs are
reported. All generated SUT files are kept in memory and discarded.
"""
import argparse
from collections import Counter
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import library
import safeio
from brushworkshop import Workshop, sut


def check(work, uid):
    source, partner, variant = work._recipe(dict(base=uid, name='QA'))
    assets = {}
    work._collect(assets, source, partner, variant, variant)
    data = sut.write('QA', source.node, variant, variant, list(assets.values()), source.version)
    back = sut.read(data)
    changed = {key for key, value in source.current.items() if key != 'VariantID' and
               (value != back.current.get(key) or value != back.initial.get(key))}
    if changed:
        raise AssertionError('Changed fields: ' + ','.join(sorted(changed)))
    if back.materials.keys() != assets.keys() or any(
            back.materials[key][0]['FileData'] != item['FileData'] for key, item in assets.items()):
        raise AssertionError('Changed native material')
    return len(data), len(back.materials)


def audit(path, home):
    lib = library.Library(path=path, home=home)
    lib.refresh()
    work = Workshop(lib, library.MATERIAL)
    with library.memory(lib.data) as db:
        selected = list(db.execute(
            'SELECT lower(hex(NodeUuid)), NodeVariantID FROM Node '
            'WHERE NodeInputOp IN (10,11) AND NodeOutputOp=NodeInputOp ORDER BY NodeVariantID'))
    if not selected:
        raise RuntimeError('No drawing brushes found')
    counts = Counter()
    for index, (uid, vid) in enumerate(selected, 1):
        try:
            size, rows = check(work, uid)
            counts.update(written=1, material_rows=rows, bytes=size)
            counts['largest'] = max(counts['largest'], size)
        except (ValueError, OSError, AssertionError) as exc:
            counts['failed'] += 1
            # Omit local paths, names and any file contents.
            print('FAIL', vid, type(exc).__name__, str(exc) if isinstance(exc, AssertionError) else '', flush=True)
        if index % 100 == 0 or index == len(selected):
            print(index, 'of', len(selected), dict(counts), flush=True)
    if safeio.sha(safeio.read_stable(path)) != lib.key:
        raise RuntimeError('Tool database changed during the sweep')
    if counts['failed']:
        raise RuntimeError('One or more tools did not round trip')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', type=Path, default=library.DB, help='Read-only local tool database or snapshot')
    args = parser.parse_args()
    qa = ROOT / '.qa'
    if qa.is_symlink() or qa.is_junction():
        raise RuntimeError('Refusing redirected test directory')
    qa.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=qa, prefix='workshop-check-') as home, \
            patch.object(safeio, 'running', return_value=False), \
            patch.object(safeio, 'install', side_effect=AssertionError('Unexpected library write')):
        audit(args.database.resolve(strict=True), Path(home))


if __name__ == '__main__':
    main()
