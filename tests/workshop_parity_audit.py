"""Exercise the workshop and library parameter paths without opening CSP.

Run with no flags for generated fixtures. Pass --local or --database PATH
to compare every drawing preset in an existing tool database. No test reads
the referenced images. Tests of rendered pixels run in the browser suites.
"""
import argparse
from collections import Counter
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import library
import safeio
import stroke
from brushworkshop import Workshop, model, sut
from brushworkshop.schema import TABLES


class ParameterWorkshop(Workshop):
    """Run production preview composition, using an in-memory donor and dummy images."""

    def __init__(self, source):
        super().__init__(SimpleNamespace(home=ROOT), ROOT)
        self.donor = source

    def source(self, uid):
        if uid != 'fixture':
            raise ValueError('Unexpected source')
        return self.donor

    def _picture(self, source, ref, edge=384):
        # Neither resolve material paths nor require a particular CSP installation.
        return 'fixture'


def fixture():
    seed = model.blank()
    folder = '.:12:01:' + '1' * 36
    ref = (folder + ':data:material_0.layer', 2, 'Fixture', 1, folder, bytes(4))
    for i, key in enumerate(stroke.cols):
        seed.current[key] = sut.encode_refs([ref] * (1 if i % 2 else 2))
    seed.current.update(BrushUsePatternImage=1, DualUsePatternImage=1)
    return seed


def context(*, spray=False, by_percent=False):
    # Several controls are intentionally dormant unless their section is enabled.
    values = dict(
        BrushUseRevision=1, BrushAutoIntervalType=0, DualAutoIntervalType=0,
        BrushUseWaterColor2=1, BrushWaterColor=1, BrushBlurLinkSize=0,
        BrushUseWaterEdge=1, BrushWaterEdgeAfterDrag=1, BrushWaterEdgeBlur=6,
        BrushInOutType=int(by_percent), BrushChangePatternColor=1,
        BrushChangeStrokeColor=1, BrushHueChange=15, BrushSubColor=20,
        BrushStrokeHueChange=15, BrushStrokeSubColor=20, UseDualBrush=1,
        BrushUseSpray=int(spray), DualUseSpray=int(spray),
    )
    angles = {prefix + 'RotationEffector' + suffix: 128
              for prefix in ('Brush', 'Dual') for suffix in ('', 'InSpray')}
    return dict(base='fixture', values=values, angles=angles, taper={'size': dict(enabled=True, floor=20)})


def audit_controls():
    work = ParameterWorkshop(fixture())
    contexts = [context(), context(spray=True), context(by_percent=True),
                dict(base='fixture', values=dict(UseDualBrush=1, BrushChangePatternColor=1,
                                                 BrushChangeStrokeColor=1, BrushSubColor=30))]
    failures = []
    for key, limits in model.LIMITS.items():
        if key not in model.GROUPS:
            failures.append(key + ': no inheritance group')
        for recipe in contexts:
            outputs = []
            for v in limits:
                row = work.preview(dict(recipe, values={**recipe['values'], key: v}))
                if row['values'].get(key) != v:
                    failures.append(key + ': inspector lost value')
                outputs.append(row['brush'])
            if outputs[0] != outputs[1]:
                break
        else:
            failures.append(key + ': no change to paint settings')

    def response(key, kind, enabled):
        edit = dict(enabled=enabled, floor=25)
        option = dict(curves={key: edit}) if kind == 'pressure' else dict(inputs={key: {kind: edit}})
        recipe = context(spray='Spray' in key)
        if key == 'BrushOpacityEffector':
            # Blend and Running Color can disable opacity input.
            recipe['values']['BrushUseWaterColor2'] = 0
        return work.preview(dict(recipe, **option))['brush']

    for key in model.EFFECTS:
        for kind in ('pressure', *model.DYNAMIC_SOURCES):
            if response(key, kind, True) == response(key, kind, False):
                failures.append(key + '.' + kind + ': no change to paint settings')

    targets = stroke.taper_fields(work.donor.current['BrushInOutTarget'])
    for key in targets:
        edit = {key: dict(enabled=True, floor=37)}
        brush = work.preview(dict(context(spray=True), taper=edit))['brush']
        if key.startswith('dual.'):
            brush = brush['secondary']
        if (brush.get('taper') or {}).get('floors', {}).get(key.split('.')[-1]) != .37:
            failures.append(key + ': missing starting and ending control')

    for key in context()['angles']:
        recipe = context(spray=key.endswith('InSpray'))
        field = 'dualRotationMode' if key.startswith('Dual') else 'rotationMode'
        modes = ([0, 64, 128, 192, 256, 384, 512, 640] if key.endswith('InSpray')
                 else [0, 16, 32, 64, 128, 144, 160, 192])
        results = []
        for mode in modes:
            row = work.preview(dict(recipe, angles={**recipe['angles'], key: mode}))
            if row[field] != mode or row['brush'] in results:
                failures.append(key + ': lost direction mode ' + str(mode))
            results.append(row['brush'])

    if failures:
        raise AssertionError('\n'.join(failures))
    print('PASS', len(model.LIMITS), 'editable settings and', len(model.EFFECTS),
          'dynamics with 4 inputs each,', len(targets), 'starting/ending targets and 4 angle channels')


def compare(source, full):
    """Compare classified library settings with the actual preview of the same donor."""
    v = source.current
    category = stroke.tool_type(full) or 'brush'
    active = [stroke.readrefs(v.get(k)) if stroke.active(v, i) else []
              for i, k in enumerate(stroke.cols)]
    item = dict(v=full, active=active, NodeInputOp=full['NodeInputOp'], toolType=category)
    pad = stroke.paint_settings({'fixture': item}, 'fixture')
    workshop = ParameterWorkshop(source).preview(dict(base='fixture'))['brush']
    changes = {k for k in pad.keys() | workshop.keys()
               if k not in pad or k not in workshop or pad[k] != workshop[k]}
    return category, changes


def audit_variants(sources):
    categories, different = Counter(), Counter()
    for source, full in sources:
        category, changes = compare(source, full)
        categories[category] += 1
        different.update((category, key) for key in changes)
    if not categories:
        raise RuntimeError('No drawing tools in snapshot')
    if different:
        raise AssertionError('Mismatched drawing fields by tool category: ' + str(dict(sorted(different.items()))))
    print('PASS workshop and pad parameters for', sum(categories.values()), 'tools', dict(categories))
    return set(categories)


def generated():
    for settings in (dict(BrushUseWaterColor2=0), dict(CompositeMode=27, BrushUseWaterColor2=0),
                     dict(BrushWaterColor=1, BrushBlur=0, BrushBlurLinkSize=1, BrushMixAlpha=0, BrushMixColor=0),
                     dict(BrushWaterColor=1, BrushBlur=5, BrushMixAlpha=0, BrushMixColor=0),
                     dict(BrushWaterColor=0, BrushMixAlpha=0, BrushMixColor=0),
                     dict(BrushWaterColor=1, BrushMixAlpha=60, BrushMixColor=75)):
        seed = fixture()
        seed.current = model.compose(seed, None, context())
        seed.current.update(settings)
        yield seed, dict(seed.current, NodeInputOp=10, NodeOutputOp=10)


def sources(db):
    for row in db.execute(
        'SELECT v.*, n.NodeInputOp, n.NodeOutputOp FROM Variant v '
        'JOIN Node n ON n.NodeVariantID=v.VariantID '
        'WHERE n.NodeInputOp IN (10, 11) AND n.NodeOutputOp=n.NodeInputOp'
    ):
        # Mirror how Workshop.source strips NULLs and non-exported columns.
        node = dict(NodeName='Fixture', NodeInputOp=row['NodeInputOp'], NodeOutputOp=row['NodeOutputOp'])
        full = dict(row)
        current = {k: v for k, v in full.items() if k in TABLES['Variant'] and v is not None}
        yield sut.Source(node, current, {}, local=True), full


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--local', action='store_true', help='Read the current CSP tool database in memory')
    group.add_argument('--database', type=Path, help='Read a specified .todb snapshot in memory')
    args = parser.parse_args()
    audit_controls()
    if audit_variants(generated()) != {'brush', 'eraser', 'blend', 'blur', 'smudge', 'watercolor'}:
        raise AssertionError('Synthetic fixtures do not cover all drawing tool categories')
    path = library.DB if args.local else args.database
    if path:
        data = safeio.read_stable(path)
        try:
            with library.memory(data) as db:
                audit_variants(sources(db))
        finally:
            if safeio.sha(safeio.read_stable(path)) != safeio.sha(data):
                raise RuntimeError('The tool database changed during the audit')


if __name__ == '__main__':
    main()
