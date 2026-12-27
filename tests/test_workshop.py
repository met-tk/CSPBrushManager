"""Synthetic presets only. Run without a CSP installation or the user's brushes."""
import base64
import contextlib
import copy
import io
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tarfile
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image
import stroke
from brushworkshop import Workshop, abr, model, sut


def png_data(code="a"):
    tip = Image.new('RGBA', (23, 19))
    if code == 'b':
        tip.paste((0, 0, 0, 255), (2, 2, 21, 6))
        tip.paste((0, 0, 0, 130), (10, 8, 14, 18))
        return stroke.png(tip)
    tip.paste((0, 0, 0, 255), (3, 2, 7, 15))
    tip.paste((0, 0, 0, 96), (7, 11, 21, 15))
    return stroke.png(tip)


def asset(code='a', extra=None):
    directory = '.:14:26:' + code * 36
    path = directory + ':data:material_0.layer'
    ref = (path, 2, '笔尖 ' + code, 1, directory, b'\0' * 4)
    stream = io.BytesIO()
    contents = [('thumbnail/thumbnail.png', png_data(code)), ('data/material_0.layer', b'test-only')]
    if extra is not None:
        contents.append((extra, b'test-only'))
    with tarfile.open(fileobj=stream, mode='w:') as tar:
        for key, data in contents:
            entry = tarfile.TarInfo(key)
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))
    return ref, dict(OriginalPath=path, InstallFolder=0, OldMaterial=0,
                     CatalogPath=directory, MaterialUuid='', FileData=stream.getvalue())


def fixture(key='a', **values):
    base = model.blank()
    layers = []
    if key:
        ref, material = asset(key)
        base.current.update(BrushUsePatternImage=1, BrushPatternImageArray=sut.encode_refs([ref]))
        layers.append(material)
    base.current.update(values)
    return sut.write('测试 ' + str(key), base.node, base.current, base.initial, layers)


def memory(data):
    db = sqlite3.connect(':memory:')
    db.deserialize(data)
    return db


class Interchange(unittest.TestCase):
    def test_native_audit_checks_material_order_and_velocity_curve_after_csp_upgrade(self):
        from workshop_native_compare import compare

        src = model.blank()
        key = 'BrushSizeEffector'
        old = src.current[key]
        new = model.dynamic_edit(old, 'velocity', dict(
            enabled=True, floor=8, speed=320, points=[[0, 1], [1, 0]]))
        legacy = struct.pack('>I', 44) + new[4:44] + new[48:-44]
        a, row_a = asset('a')
        b, row_b = asset('b')
        row_b['FileData'] = row_b['FileData'].replace(b'test-only', b'secondary')

        def group(refs, blob):
            v = dict(src.current, BrushSizeEffector=blob, BrushUsePatternImage=1,
                     BrushPatternImageArray=sut.encode_refs(refs))
            return sut.read_collection(sut.write('验证', src.node, v, v, [row_a, row_b]))

        before = group([a, b, a], legacy)
        counts, diff = compare(before, group([a, b, a], new), initial=True)
        self.assertFalse(diff)
        self.assertEqual(counts['legacy_headers'], 2)
        self.assertEqual(counts['current_references'], 3)
        changed = model.dynamic_edit(new, 'velocity', dict(
            enabled=True, floor=8, speed=320, points=[[0, 1], [1, .3]]))
        _, diff = compare(before, group([b, a, a], changed))
        self.assertEqual(dict(diff), {'current.BrushPatternImageArray': 1, 'current.' + key: 1})

    def test_taper_matches_native_control_ids_and_preserves_short_lists(self):
        source = model.blank()
        original = source.current['BrushInOutTarget']
        self.assertEqual(len(stroke.taper_fields(original)), 21)
        targets = {'size': 1001, 'flow': 1021, 'spacing': 1041, 'thickness': 1051,
                   'dual.flow': 51021, 'dual.texture': 50112}
        edit = {label: dict(enabled=True, floor=5) for label in targets}
        values = dict(BrushInOutType=1, BrushInRatio=45., BrushOutRatio=35., BrushInOutBySpeed=0,
                      DualUseSpray=1, DualSprayDensity=9, DualTextureRotate=155, DualSizeUnit=2)
        v = model.compose(source, None, dict(taper=edit, values=values, dualRotationMode=384))
        for name, key in targets.items():
            pos, on, floor = stroke.taper_fields(v['BrushInOutTarget'])[name]
            self.assertEqual(struct.unpack_from('>III', v['BrushInOutTarget'], pos), (key, 1, 5))
            self.assertEqual((on, floor), (True, 5))
        self.assertEqual(v['DualRotationEffectorInSpray'] & 496, 384)
        self.assertEqual(stroke.taper_settings(v)['start'], .45)
        self.assertEqual(stroke.taper_settings(v, True)['floors'], dict(flow=.05, texture=.05))
        self.assertEqual(source.current['BrushInOutTarget'], original)
        legacy = struct.pack('>III', 12, 7, 12) + original[12:96]
        result = model.edit_taper(legacy, dict(flow=dict(enabled=True, floor=8)))
        self.assertEqual(len(result), 96)
        self.assertEqual(result[48:], legacy[48:])
        for req in [dict(taper={'unknown': {}}), dict(taper={'flow': dict(enabled=True, floor=120)}),
                    dict(taper=False), dict(values={'DualSizeUnit': 1}), dict(dualRotationMode=42)]:
            with self.assertRaises(ValueError):
                model.compose(source, None, req)

    def test_every_exposed_scalar_has_native_storage_and_value_bounds(self):
        from brushworkshop.schema import TABLES
        for name, (lo, hi) in model.LIMITS.items():
            with self.subTest(name=name):
                self.assertIn(TABLES['Variant'][name], ('INTEGER','REAL'))
                for value in (lo, hi):
                    result = model.compose(model.blank(), None, dict(values={name: value}))
                    self.assertEqual(result[name], value)
                with self.assertRaises(ValueError):
                    model.compose(model.blank(), None, dict(values={name: hi + 1}))
        for name in model.EFFECTS:
            self.assertEqual(TABLES['Variant'][name], 'BLOB')

    def test_native_paper_controls_before_density_reversal(self):
        # Black ink on paper at 30% intrinsic coverage.
        for settings, coverage in [({}, .30), (dict(brightness=50), .05),
                                   (dict(brightness=-66), .63), (dict(contrast=50), .10),
                                   (dict(contrast=-50), .40), (dict(reverse=True), .70),
                                   (dict(reverse=True, brightness=100), 1.),
                                   (dict(reverse=True, brightness=100, contrast=8, emphasize=True), 1.)]:
            self.assertAlmostEqual(stroke.texture_tone(.30, **settings), coverage, delta=2/255)
        self.assertAlmostEqual(stroke.texture_coverage(9, .10, .20, .28), .08, delta=2/255)

    def test_native_paper_samples_at_different_densities(self):
        # Same texture coordinate in 10 tools, flow 60%, texture density 80%.
        # The material is 37.5% pigment at this point, so t=.5 after scaling.
        expected = [.600, .299, .099, .501, .581, .601, 1., .201, .702, 1.]
        for mode, value in enumerate(expected):
            with self.subTest(mode=mode):
                self.assertAlmostEqual(stroke.texture_coverage(mode, .6, .375, .8), value, delta=2/255)
                self.assertEqual(stroke.texture_coverage(mode, 0, .375, .8), 0)
        self.assertAlmostEqual(stroke.texture_coverage(9, .1, .4, 1), .6, delta=2/255)
        self.assertAlmostEqual(stroke.texture_coverage(4, .5, .2, .3), .41, delta=2/255)

    def test_dual_coverage_matches_native_crossed_ellipse_samples(self):
        # CSP 5.1, primary 60% density, secondary 35%, 100% opacity.
        primary = [.6, 0, .6, .6, 0, .6, .6, .2, .6, 0, 0, .2, 1]
        secondary = [.349, 0, .349, 0, 0, .349, .349, 0, 0, 0, 0, 0, 0]
        overlap = [.741, .208, .953, .247, .349, .6, .741, .478, .925, 0, 0, .549, .722]
        for mode, samples in enumerate(zip(primary, secondary, overlap)):
            for (a, b), expected in zip(((.6, 0), (0, .35), (.6, .35)), samples):
                with self.subTest(mode=mode, a=a, b=b):
                    self.assertAlmostEqual(stroke.dual_coverage(mode, a, b), expected, delta=2/255)
        for mode, a, b, expected in [(9, .8, .7, .714), (10, .8, .7, .498), (11, .3, .8, .4),
                                      (12, .2, .3, .278), (12, .65, .55, .616), (12, .95, .35, .969)]:
            self.assertAlmostEqual(stroke.dual_coverage(mode, a, b), expected, delta=2/255)

    def test_roundtrip_with_assets_and_separate_initial_settings(self):
        data = fixture(BrushSize=83, BrushFlow=59, BrushRotation=-90)
        x = sut.read(data)
        self.assertEqual(x.name, '测试 a')
        self.assertEqual(x.current['BrushSize'], 83)
        self.assertEqual(x.initial['BrushSize'], 32)
        self.assertEqual(x.current['BrushRotation'], -90)
        self.assertEqual(x.current['BrushFlow'], 59)
        ref, row = asset()
        self.assertEqual(sut.refs(x.current['BrushPatternImageArray']), [ref])
        self.assertEqual(x.materials[ref[0]][0]['FileData'], row['FileData'])
        self.assertEqual(x.node['NodeNextUuid'], b'\0')
        self.assertNotEqual(x.node['NodeUuid'], sut.read(fixture()).node['NodeUuid'])
        self.assertEqual(x.node['NodeInstalledState'], 0)
        self.assertEqual(x.node['NodeShortCutKey'], 0)

    def test_only_whitelisted_single_brush_tables(self):
        for sql in ("CREATE VIEW v AS SELECT 1", "CREATE TABLE Credentials(x)",
                    "UPDATE Node SET NodeInputOp=30", "UPDATE Node SET NodeFirstChildUuid=x'02'",
                    "UPDATE Variant SET BrushSize='invalid'", "DROP TABLE MaterialFile",
                    "UPDATE MaterialFile SET CatalogPath='../../temp'", "DELETE FROM Node",
                    "UPDATE Variant SET BrushSize=1e100", "UPDATE Node SET NodeVariantID=999",
                    "CREATE TRIGGER t AFTER UPDATE ON Node BEGIN SELECT 1; END"):
            with self.subTest(sql=sql):
                db = memory(fixture())
                db.execute(sql)
                db.commit()
                with self.assertRaises(ValueError):
                    sut.read(db.serialize())
                db.close()
        for malformed in (b'', b'not a brush', fixture()[:8192], b'SQLite format 3\0' + b'x' * 800):
            with self.assertRaises(ValueError):
                sut.read(malformed)

    def test_group_links_are_ordered_and_bounded(self):
        items = [sut.read(fixture(None, BrushSize=x)) for x in (18, 45, 71)]
        data = sut.write_group(items, [])
        with self.assertRaises(ValueError):
            sut.read(data)
        db = memory(data)
        try:
            db.execute('UPDATE Node SET _PW_ID=20-_PW_ID WHERE NodeInputOp>0')
            db.commit()
            group = sut.read_collection(db.serialize())
            self.assertTrue(group.group)
            self.assertEqual([x.current['BrushSize'] for x in group.brushes], [18, 45, 71])
            db.execute('UPDATE Node SET NodeInputOp=99 WHERE NodeVariantID=3')
            db.commit()
            group = sut.read_collection(db.serialize())
            self.assertEqual(group.skipped, 1)
            self.assertEqual([x.current['BrushSize'] for x in group.brushes], [18, 71])
            db.execute('UPDATE Node SET NodeNextUuid=NodeUuid WHERE NodeVariantID=3')
            db.commit()
            with self.assertRaises(ValueError):
                sut.read_collection(db.serialize())
        finally:
            db.close()
        with self.assertRaises(ValueError):
            sut.write_group(items * 43, [])

    def test_material_package_never_extracts(self):
        for value in ('../outside', 'catalog.xml', 'C:/bad', 'data/material_0.layer'):
            with self.assertRaises(ValueError):
                sut.archive_thumbnail(asset(extra=value)[1])
        ref, row = asset()
        with self.assertRaises(ValueError):
            sut.refs(sut.encode_refs([('..:outside', *ref[1:])]))
        with self.assertRaises(ValueError):
            sut.archive_thumbnail(dict(row, FileData=row['FileData'][:512]))

    def test_native_effectors_preserve_other_channels(self):
        tail = struct.pack('>3I4d', 12, 2, 16, 0, 1, 1, 0)
        for n in (44, 48):
            fields = [n, 0x1f0, 0xb0, 30, 90, 0, 50, 0, 0, len(tail), 175, 0]
            raw = struct.pack('>' + str(n // 4) + 'I', *fields[:n // 4]) + tail
            edit = dict(enabled=True, floor=18, points=[[0, 0], [.4, .77], [1, 1]])
            updated = model.pressure_edit(raw, edit)
            self.assertEqual(model.pressure_info(updated), edit)
            self.assertEqual(updated[-len(tail):], tail)
            self.assertEqual(stroke.flags(updated), 0xb0)
            self.assertAlmostEqual(stroke.pressure_curve(updated)[1][1], .18 + .82 * .77)
            self.assertFalse(stroke.pressure_curve(model.pressure_edit(updated, dict(enabled=False))))
        for points in ([], [[1, 0], [0, 1]], [[0, 0], [1, 2]], [[0, 0], [0, 1], [1, 1]]):
            with self.assertRaises(ValueError):
                model.pressure_edit(None, dict(enabled=True, points=points))

    def test_tilt_velocity_and_random_preserve_independent_channels(self):
        orig = model.blank()
        key = 'BrushSizeEffector'
        raw = orig.current[key]
        legacy = struct.pack('>I', 44) + raw[4:44] + raw[48:]
        orig.current[key] = legacy
        edits = {
            'tilt': dict(enabled=True, floor=95, points=[[0, 1], [.4, .88], [1, .4]]),
            'velocity': dict(enabled=True, floor=23, speed=310, points=[[0, 1], [.6, .4], [1, 0]]),
            'random': dict(enabled=True, floor=62),
        }
        v = model.compose(orig, None, dict(inputs={key: edits}))
        self.assertEqual(stroke.u(v[key], 0), 48)
        self.assertEqual(stroke.flags(v[key]), 240)
        self.assertEqual(model.panel(v)['inputs'][key], edits)
        self.assertEqual(model.pressure_info(v[key]), model.pressure_info(legacy))
        x = sut.read(sut.write('动态', orig.node, v, v, []))
        self.assertEqual(model.dynamic_info(x.current[key]), edits)
        self.assertEqual(stroke.input_dynamics(v[key])['velocity']['speed'], 310)
        self.assertEqual(stroke.input_dynamics(v[key])['random'], .62)
        self.assertEqual(stroke.u(orig.current[key], 0), 44)
        for invalid in (dict(enabled=True, speed=0), dict(enabled=True, floor=150),
                        dict(enabled=True, points=[[.4, 0], [1, 1]])):
            with self.assertRaises(ValueError):
                model.dynamic_edit(legacy, 'velocity', invalid)
        with self.assertRaises(ValueError):
            model.dynamic_edit(legacy, 'random', edits['tilt'])
        for malformed in (raw[:14], raw + b'.', raw[:32] + b'\xff' * 4 + raw[36:]):
            with self.assertRaises(ValueError):
                sut.write('invalid', orig.node, dict(v, BrushSizeEffector=malformed), v, [])

    def test_native_nested_material_paths_and_related_catalog_metadata(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=ROOT)))
        catalog_id, sub = 'b' * 36, 'c' * 36
        catalog = root / '14' / '26' / catalog_id
        folder = catalog / sub
        ref = ('.:14:26:' + catalog_id + ':' + sub + ':data:material_0.layer', 2, '子素材', 1,
               '.:14:26:' + catalog_id, struct.pack('>I', 72) + sub.encode('utf-16le'))
        for filename, raw in (('catalog.zip', b'catalog'), ('info.zip', b'info'),
                              (sub + '/data/material_0.layer', b'opaque'),
                              (sub + '/thumbnail/thumbnail.png', png_data()),
                              (sub + '/icedata/layerData.xml', b'<data/>')):
            target = catalog / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        row = sut.material_row(ref, root, {})
        self.assertEqual(row['MaterialUuid'], sub)
        with tarfile.open(fileobj=io.BytesIO(row['FileData']), mode='r:') as tar:
            self.assertEqual(tar.getnames(), ['catalog.zip','info.zip',sub + '/data/material_0.layer',
                                              sub + '/thumbnail/thumbnail.png',sub + '/icedata/layerData.xml'])
        with self.assertRaises(ValueError):
            sut.archive_thumbnail(dict(row, MaterialUuid='d' * 36))
        with self.assertRaises(ValueError):
            sut.archive_thumbnail(dict(row, MaterialUuid=''))

    def test_group_inheritance_does_not_modify_donors(self):
        a = sut.read(fixture('a', BrushSize=13., BrushRotation=16., Opacity=70))
        b = sut.read(fixture('b', BrushSize=80., BrushRotation=77., Opacity=40,
                             BrushMixAlpha=61, BrushPatternOrderType2=3,
                             BrushUseWaterColor2=1, BrushInterval=111., BrushUseSpray=1))
        before = copy.deepcopy((a, b))
        v = model.compose(a, b, dict(groups=['size', 'tip', 'mix'], values={'BrushThickness': 45}))
        self.assertEqual((v['BrushRotation'], v['BrushSize'], v['BrushMixAlpha']), (77, 80, 61))
        self.assertEqual((v['Opacity'], v['BrushThickness'], v['BrushInterval']), (70, 45, 10))
        self.assertEqual(next(sut.referenced(v))[2], '笔尖 b')
        v = model.compose(a, b, dict(combine='dual'))
        self.assertEqual(v['DualPatternOrderType'], 3)
        self.assertEqual((v['DualSize'], v['DualRotation']), (80, 77))
        self.assertEqual(v['DualUseSpray'], 1)
        self.assertEqual(v['DualPatternImageArray'], b.current['BrushPatternImageArray'])
        v = model.compose(a, b, dict(combine='tips'))
        self.assertEqual([ref[2] for ref in sut.referenced(v)], ['笔尖 a', '笔尖 b'])
        self.assertEqual((a, b), before)

    def test_malformed_controls_cannot_override_private_fields(self):
        for edits in (dict(groups=['NodeName']), dict(combine='dual'), dict(tip='url'),
                      dict(values={'Opacity': None}), dict(values={'BrushSize': float('nan')}),
                      dict(values={'BrushPatternImageArray': 'oops'}), dict(rotationMode=35),
                      dict(curves={'NodeIcon': {}}), dict(values={'BrushSizeUnit': 1})):
            with self.assertRaises(ValueError):
                model.compose(model.blank(), None, edits)

    def test_abr_readback_checks_native_pixels_dynamics_and_shape(self):
        tip = sut.png_mask(png_data())
        values = dict(BrushSize=69, Opacity=83, BrushFlow=41, BrushThickness=55,
                      BrushAdjustFlowByInterval=0, BrushRotation=28, BrushInterval=83, BrushAutoIntervalType=0)
        v = model.compose(model.blank(), None, dict(values=values, rotationMode=64,
                          curves=dict(BrushSizeEffector=dict(enabled=True, floor=26))))
        payload = abr.write('雨丝', tip, v)
        brushes, skipped = abr.read(payload)
        self.assertEqual(skipped, 0)
        preset, = brushes
        self.assertEqual(preset['name'], '雨丝')
        self.assertEqual(preset['mask'].tobytes(), tip.tobytes())
        self.assertEqual(preset['mask'].size, tip.size)
        self.assertEqual(preset['rotationMode'], 64)
        self.assertEqual(preset['curves']['BrushSizeEffector'], dict(enabled=True, floor=26))
        for key, val in values.items():
            self.assertAlmostEqual(preset['values'][key], val, msg=key)
        for invalid in [payload[:27], payload[:4] + b'8BIMsamp\xff\xff\xff\xfe',
                        payload[:79]+b'\xff\xff\xff\xfe'+payload[83:]]:
            with self.assertRaises(ValueError):
                abr.read(invalid)

    def test_abr_packbits_and_sixteen_bit_samples_and_round_tools(self):
        def sample(uid, data, depth, mode):
            return abr._padded(bytes([len(uid)]) + uid + bytes(264)
                               + struct.pack('>4iHB', 0, 0, 1, 4, depth, mode) + data)
        def samples(data):
            return struct.pack('>HH', 9, 2) + b'8BIMsamp' + abr._padded(data)
        one = sample(b'a', b'\0\4\x80\xfd\x7f\x80', 8, 1)
        two = sample(b'b', b'\xff\xff\xab\xcd\x80\0\0\0', 16, 0)
        result, _ = abr.read(samples(one + two))
        self.assertEqual(result[0]['mask'].tobytes(), bytes([127] * 4))
        self.assertEqual(result[1]['mask'].tobytes(), b'\xff\xab\x80\0')
        for invalid in [one + one, sample(b'c', b'\0\2\x81\0', 8, 1),
                        sample(b'c', b'\0\2\xff\0', 8, 1), sample(b'd', b'', 32, 0)]:
            with self.assertRaises(ValueError):
                abr.read(samples(invalid))
        circle = abr._object('computedBrush', {'Dmtr': abr._unit(b'Pxl', 37.5)})
        item = b'Objc' + abr._object('brushPreset', {'Brsh': b'Objc' + circle})
        desc = abr._count(16) + abr._object('null', {'Brsh': b'VlLs' + abr._count(1) + item})
        tools, _ = abr.read(samples(b'') + b'8BIMdesc' + abr._padded(desc))
        self.assertIsNone(tools[0]['mask'])
        self.assertEqual(tools[0]['values']['BrushSize'], 37.5)

    def test_sampled_abr_v6_has_original_coverage_and_link(self):
        tip = sut.png_mask(png_data())
        data = abr.write('积云', tip, model.blank().current)
        self.assertEqual(data[:12], b'\0\6\0\1' + b'8BIMsamp')
        self.assertEqual(data[20], 36)
        key = data[21:57].decode('ascii')
        self.assertIn(key.encode('utf-16be'), data)
        self.assertIn('积云'.encode('utf-16be'), data)
        self.assertIn(b'8BIMdesc', data)
        self.assertIn(tip.tobytes(), data)
        self.assertEqual(struct.unpack_from('>4iHB', data, 67), (0, 0, 19, 23, 8, 0))


class RecipeStore(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory(dir=ROOT))
        self.lib = SimpleNamespace(home=Path(root), params={}, dir_cache=None)
        self.work = Workshop(self.lib, self.lib.home / 'no-material-root')
        self.one = self.work.import_sut(fixture('a', BrushSize=81))['id']
        self.two = self.work.import_sut(fixture('b', BrushSize=38))['id']
        self.r = dict(base=self.one, partner=self.two, name='新笔刷', combine='dual')

    def test_a_saved_hybrid_can_be_used_as_an_independent_parent(self):
        r = dict(self.r, name='第一代', combine='tips', tipOrder=[0, 1, 0], values={'BrushSize': 41.5})
        key = self.work.save(r, None)['id']
        donor = self.work.command(dict(cmd='workshop_donor', id=key))
        self.assertEqual(self.work.project_source(key), donor)
        self.assertEqual((donor['name'], donor['tips']), ('第一代', 3))
        self.assertFalse((self.work.home / 'exports').exists())
        cross = dict(base=self.two, partner=donor['id'], name='第二代', combine='dual')
        self.assertEqual(self.work.preview(cross)['labels'][2], ['笔尖 a', '笔尖 b', '笔尖 a'])
        saved = self.work.save(cross, None)
        (self.work.home / 'projects' / (key+'.json')).unlink()
        reopened = Workshop(self.lib, Path('.'))
        data = reopened.open(saved['id'])
        reopened.export(data['recipe'], 'sut')
        brush = sut.read(reopened.last_export.read_bytes())
        self.assertEqual((brush.current['DualSize'], len(brush.materials)), (41.5, 2))
        with self.assertRaises(ValueError):
            self.work.project_source('../not-a-project')

    def test_variations_skip_inactive_settings(self):
        a = self.work.import_sut(fixture(None, BrushAutoIntervalType=2, BrushInterval=5.,
                                         BrushUseSpray=0, BrushSprayDensity=1))['id']
        b = self.work.import_sut(fixture(None, BrushAutoIntervalType=2, BrushInterval=130.,
                                         BrushUseSpray=0, BrushSprayDensity=80))['id']
        with self.assertRaisesRegex(ValueError, '相同'):
            self.work.variations(dict(base=a,partner=b))

    def test_variants_respect_locks_manual_edits_and_custom_tip(self):
        original = dict(self.r, combine='groups', groups=['size'], locks=['size'])
        before = copy.deepcopy(original)
        possible = self.work.variations(original)['variants']
        self.assertEqual(possible, [dict(groups=['size', 'tip'], changed=['tip'])])
        self.assertEqual(original, before)
        with self.assertRaisesRegex(ValueError, '锁定'):
            self.work.variations(dict(original, locks=['tip', 'size']))
        with self.assertRaises(ValueError):
            self.work.variations(dict(original, tip='custom'))
        with self.assertRaises(ValueError):
            self.work.variations(dict(original, locks=[], tipOrder=[0], values=dict(BrushSize=8)))
        mixed = self.work.variations(dict(original, locks=[]))['variants']
        self.assertEqual(len(mixed), 3)
        self.assertEqual(len({tuple(x['groups']) for x in mixed}), 3)
        for x in mixed:
            self.assertNotEqual(x['groups'], original['groups'])

    def test_order_repeat_remove_and_reopen_references_without_duplicating_materials(self):
        r = dict(self.r, combine='tips', tipOrder=[1, 0, 1])
        record = self.work.save(r, None)
        loaded = self.work.open(record['id'])['recipe']
        preview = self.work.preview(loaded)
        self.assertEqual([x['name'] for x in preview['sequences']['tipOrder']], ['笔尖 b', '笔尖 a', '笔尖 b'])
        self.work.export(loaded, 'sut')
        result = sut.read(self.work.last_export.read_bytes())
        self.assertEqual(len(result.materials), 2)
        for v in (result.current, result.initial):
            self.assertEqual([x[2] for x in sut.refs(v[stroke.cols[0]])], preview['labels'][0])
        self.work.export(dict(r, tipOrder=[1]), 'sut')
        self.assertEqual(len(sut.read(self.work.last_export.read_bytes()).materials), 1)
        dual = self.work.preview(dict(self.r, dualTipOrder=[0, 0]))
        self.assertEqual(dual['labels'][2], ['笔尖 b', '笔尖 b'])
        for invalid in [[], [True], [0, -1], [2], '10', [0] * 257]:
            with self.assertRaises(ValueError):
                self.work.preview(dict(r, tipOrder=invalid))
        self.assertEqual(self.work.preview(self.r)['labels'][0], ['笔尖 a'])

    def test_long_tip_sequence_keeps_each_position_without_reloading_repeated_images(self):
        order = [int(i in (64, 255)) for i in range(256)]
        recipe = dict(self.r, combine='tips', tipOrder=order)
        with patch.object(self.work, '_picture', wraps=self.work._picture) as fetch:
            data = self.work.preview(recipe)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual((data['missing'], data['brush']['tips']), (0, 256))
        self.assertEqual(data['labels'][0], ['笔尖 ' + 'ab'[i] for i in order])
        self.assertEqual(len(data['assets'][0]), 256)
        self.assertEqual(data['sequenceFit'], {'tipOrder': 255})
        self.assertIn('64 KiB', data['exportWarning'])
        saved = self.work.save(recipe, None)['id']
        self.assertEqual(self.work.open(saved)['recipe']['tipOrder'], order)
        with self.assertRaisesRegex(ValueError, '主笔尖引用超过'):
            self.work.export(recipe, 'sut')
        with self.assertRaisesRegex(ValueError, '主笔尖引用超过'):
            self.work.export(self.r, 'sutg', selected=['current', saved], group_name='混合组')
        self.assertIsNone(self.work.last_export)
        self.work.export(dict(recipe, tipOrder=order[:255]), 'sut')
        back = sut.read(self.work.last_export.read_bytes())
        self.assertEqual([x[2] for x in sut.refs(back.current[stroke.cols[0]])], data['labels'][0][:255])
        self.assertEqual(len(back.materials), 2)

    def test_sequence_budget_is_per_channel_in_bytes_not_per_tool_or_per_position(self):
        ref, row = asset('a')
        smaller = (*ref[:2], '短笔尖', *ref[3:])
        # 256 entries still fit when their stored names are a little shorter.
        exact = sut.encode_refs([smaller] * 4 + [ref] * 252)
        over = sut.encode_refs([smaller] * 3 + [ref] * 253)
        self.assertEqual((len(exact), len(over)), (65536, 65538))
        seed = model.blank()
        v = dict(seed.current, BrushUsePatternImage=1, BrushPatternImageArray=exact,
                 UseDualBrush=1, DualUsePatternImage=1, DualPatternImageArray=exact)
        ok = sut.read(sut.write('边界', seed.node, v, v, [row]))
        self.assertEqual(len(sut.refs(ok.current['DualPatternImageArray'])), 256)
        v['DualPatternImageArray'] = over
        self.assertEqual(sut.sequence_fit(v), dict(dualTipOrder=255))
        with self.assertRaisesRegex(ValueError, '第二笔尖'):
            sut.write('越界', seed.node, v, v, [row])
        draft = sut.write('本地草稿', seed.node, v, v, [row], snapshot=True)
        self.assertEqual(sut.read(draft).current['DualPatternImageArray'], over)

    def test_physical_units_are_preview_only_and_use_requested_document_resolution(self):
        values = dict(BrushSize=2.54, BrushSizeUnit=2, DualSize=1.27, DualSizeUnit=2,
                      BrushSpraySize=1.27, BrushSpraySizeUnit=2, BrushUseSpray=1,
                      BrushUseRevision=1, BrushContinuousPlot=1, DualContinuousPlot=1)
        recipe = dict(self.r, values=values, previewDpi=300)
        result = self.work.preview(recipe)
        primary = result['brush']
        self.assertAlmostEqual(primary['size'], 30)
        self.assertAlmostEqual(primary['secondary']['size'], 15)
        self.assertAlmostEqual(primary['spraySize'], 15)
        self.assertFalse(primary['continuous'] or primary['secondary']['continuous'])
        self.assertEqual(result['previewDpi'], 300)
        self.assertEqual(result['resetSize'], 81)
        key = self.work.save(recipe, None)['id']
        self.assertEqual(self.work.open(key)['recipe'], recipe)
        self.work.export(recipe, 'sut')
        restored = sut.read(self.work.last_export.read_bytes()).current
        self.assertEqual({k:restored[k] for k in values}, values)
        for bad in (0, -1, 2401, True, 300.5, '300'):
            with self.assertRaises(ValueError):
                self.work.preview(dict(recipe, previewDpi=bad))
        data = 'data:image/png;base64,' + base64.b64encode(png_data()).decode()
        self.work.export(dict(recipe, tip='custom'), 'abr', data)
        samples, _ = abr.read(self.work.last_export.read_bytes())
        self.assertEqual(samples[0]['values']['BrushSize'], 30)

    def test_immutable_versions_and_complete_sut_export(self):
        first = self.work.save(self.r, None)
        self.r['values'] = {'Opacity': 61}
        other = self.work.save(self.r, None)
        self.assertNotEqual(first['id'], other['id'])
        self.assertEqual(len(self.work.projects()), 2)
        reopened = Workshop(self.lib, Path('.')).open(first['id'])
        self.assertNotIn('values', reopened['recipe'])
        preview = self.work.preview(self.r)
        self.assertEqual((preview['brush']['size'], preview['brush']['secondary']['size']), (81, 38))
        self.assertEqual(preview['brush']['opacity'], .61)
        self.assertEqual(preview['missing'], 0)
        self.assertNotIn('FileData', str(preview))
        self.assertNotIn('.:14:26', str(preview))
        original = self.work.export(self.r, 'sut')
        fresh = self.work.export(self.r, 'sut')
        self.assertNotEqual(original['folder'], fresh['folder'])
        x = sut.read(self.work.last_export.read_bytes())
        self.assertEqual(len(x.materials), 2)
        self.assertEqual(x.name, '新笔刷')
        self.assertEqual(x.current['UseDualBrush'], 1)
        self.assertEqual(x.initial['Opacity'], 61)

    def test_group_export_uses_selected_versions_and_stores_one_source(self):
        key = self.work.save(self.r, None)['id']
        r = dict(self.r, values={'BrushSize': 55})
        result = self.work.command(dict(cmd='workshop_export', recipe=r, format='sutg',
                                        groupName='对比', selected=['current', key]))
        self.assertEqual(result['file'], '对比.sutg')
        data = self.work.last_export.read_bytes()
        content = sut.read_collection(data)
        self.assertEqual([x.name for x in content.brushes], ['新笔刷', '新笔刷 (2)'])
        self.assertEqual([x.current['BrushSize'] for x in content.brushes], [55, 81])
        with contextlib.closing(memory(data)) as db:
            self.assertEqual([x[0] for x in db.execute('SELECT NodeIndexForMaterial FROM MaterialFile')],
                             [0, 0, 1, 1])
            db.execute('UPDATE MaterialFile SET NodeIndexForMaterial=999')
            db.commit()
            with self.assertRaises(ValueError):
                sut.read_collection(db.serialize())
        stored = self.work.import_sut(data)
        self.assertEqual(stored['skipped'], 0)
        self.assertEqual(len(list((self.work.home / 'sources').glob('*.sutg'))), 1)
        first, last = stored['brushes']
        recipe = dict(self.r, base=first['id'], partner=last['id'])
        saved = self.work.save(recipe, None)
        fresh = Workshop(self.lib, Path('.'))
        preview = fresh.preview(fresh.open(saved['id'])['recipe'])
        self.assertEqual((preview['brush']['size'], preview['brush']['secondary']['size']), (55, 81))
        with self.assertRaises(ValueError):
            fresh.source(first['id'][:-1] + '999')
        for selected in ([], ['current', 'current'], ['../'], [key, None], ['x'] * 129):
            with self.assertRaises(ValueError):
                self.work.export(recipe, 'sutg', selected=selected, group_name='验证')

    def test_sample_book_is_temporary_but_saved_tip_is_independent(self):
        tip = sut.png_mask(png_data())
        data = abr.write('墨花', tip, model.blank().current)
        book = self.work.import_file(data)
        self.assertEqual(book['samples'], [dict(name='墨花', hasTip=True)])
        for key, i in [(book['key'], -1), (book['key'], True), (book['key'], 1), ('unknown', 0)]:
            with self.assertRaises(ValueError):
                self.work.sample(key, i)
        sample = self.work.command(dict(cmd='workshop_sample', key=book['key'], index=0))
        saved = self.work.save(**sample)
        with self.assertRaisesRegex(ValueError, 'ABR'):
            self.work.export(kind='sut', **sample)
        work = Workshop(self.lib, self.lib.home / 'none')
        with self.assertRaises(ValueError):
            work.sample(book['key'], 0)
        loaded = work.open(saved['id'])
        self.assertEqual(loaded['recipe'], sample['recipe'])
        self.assertEqual(loaded['png'], sample['png'])
        work.export(loaded['recipe'], 'abr', loaded['png'])
        self.assertEqual(abr.read(work.last_export.read_bytes())[0][0]['mask'].tobytes(), tip.tobytes())

    def test_versions_share_one_tip_and_reject_changed_or_invalid_png_snapshot(self):
        uri = 'data:image/png;base64,' + base64.b64encode(png_data()).decode()
        recipe = dict(base='round', name='云雾', tip='custom')
        first = self.work.save(recipe, uri)['id']
        second = self.work.save(dict(recipe, name='云雾二'), uri)['id']
        self.assertEqual(self.work.open(second)['png'], uri)
        png, = list((self.work.home / 'sources').glob('*.png'))
        path = self.work.home / 'projects' / (first + '.json')
        self.assertNotIn('base64', path.read_text(encoding='utf-8'))
        path.write_text(json.dumps(dict(schema=1, recipe=recipe, png=uri)), encoding='utf-8')
        self.assertEqual(self.work.open(first)['png'], uri)
        path.write_text(json.dumps(dict(schema=2, recipe=recipe, tipKey='../outside')), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '编号'):
            self.work.open(first)
        png.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, '变化'):
            self.work.open(second)

    def test_custom_tip_requires_csp_registration_for_sut(self):
        uri = 'data:image/png;base64,' + base64.b64encode(png_data()).decode()
        r = dict(self.r, combine='groups', tip='custom')
        saved = self.work.save(r, uri)
        self.assertEqual(self.work.open(saved['id'])['png'], uri)
        self.assertEqual(self.work.preview(r)['assets'][0], ['custom'])
        with self.assertRaises(ValueError):
            self.work.export(r, 'sut', uri)
        self.work.export(r, 'png', uri)
        self.assertEqual(sut.png_mask(self.work.last_export.read_bytes()).tobytes(),
                         sut.png_mask(png_data()).tobytes())
        self.work.export(r, 'abr', uri)
        self.assertIn(b'8BIMsamp', self.work.last_export.read_bytes())

    def test_ink_modes_are_inherited_overridden_and_kept_separate_from_dual_composition(self):
        partner = self.work.import_sut(fixture('b', CompositeMode=12))['id']
        recipe = dict(self.r, partner=partner, groups=['ink'], values={'DualBrushCompositeMode': 8})
        self.assertEqual(self.work.preview(recipe)['brush']['compositeMode'], 12)
        for mode in sorted(model.INK_MODES):
            recipe['values']['CompositeMode'] = mode
            a, b, v = self.work._recipe(recipe)
            back = sut.read(self.work._package('叠色测试', a, b, v, v)).current
            self.assertEqual((back['CompositeMode'], back['DualBrushCompositeMode']), (mode, 8))
        for invalid in (28, 30, -1, 35, 2.5, True, None, []):
            with self.assertRaises(ValueError):
                self.work.preview(dict(recipe, values={'CompositeMode':invalid}))
        # An unsupported source value should still survive when never edited.
        for mode in (28, 30):
            base = self.work.import_sut(fixture(None, CompositeMode=mode))['id']
            self.work.export(dict(base=base, name='原样'), 'sut')
            self.assertEqual(sut.read(self.work.last_export.read_bytes()).current['CompositeMode'], mode)

    def test_palette_uses_four_native_slots_independently_through_save_and_group_export(self):
        seed = model.blank()
        tip, row = asset('a')
        paper, sheet = asset('c')
        paper2, sheet2 = asset('d')
        v = dict(seed.current, BrushUsePatternImage=1, BrushPatternImageArray=sut.encode_refs([tip]),
                 TextureImage=sut.encode_refs([paper]), DualTextureImage=sut.encode_refs([paper2]))
        third = self.work.import_sut(sut.write('三种素材', seed.node, v, v, [row, sheet, sheet2]))['id']
        r = dict(self.r, base=third, combine='tips', tipOrder=[1, 0, 1], values=dict(
            BrushSize=56.25, BrushThickness=67, BrushRotation=15, TextureDensity=81, DualTextureScale=43))
        original = self.work.preview(r)
        tips = self.work.command(dict(cmd='workshop_palette', recipe=r, slot=0))
        self.assertEqual((tips['total'], tips['current']), (2, 3))
        self.assertTrue(all(len(i['key']) == 32 and self.work.image(i['src'].split('/')[1]) for i in tips['items']))
        a, b = [i['key'] for i in tips['items']]
        c, d = [i['key'] for i in self.work.palette(r, 1)['items']]
        self.assertEqual(self.work.palette(r, 2, '三种')['items'], tips['items'][:1])
        out = self.work.command(dict(cmd='workshop_materials', recipe=r, slot=0, keys=[a], append=True))['recipe']
        self.assertEqual(out['combine'], 'groups')
        self.assertNotIn('tipOrder', out)
        out = self.work.apply_materials(out, 1, [d])['recipe']
        out = self.work.apply_materials(out, 2, [a, b])['recipe']
        out = self.work.apply_materials(out, 3, [c])['recipe']
        expected = [['笔尖 b', '笔尖 a', '笔尖 b', '笔尖 a'], ['笔尖 d'], ['笔尖 a', '笔尖 b'], ['笔尖 c']]
        self.assertEqual(self.work.preview(out)['labels'], expected)
        self.assertEqual(self.work.preview(r), original)
        hidden = self.work.preview(dict(out, noTexture=True, noDualTexture=True))
        self.assertEqual(hidden['labels'][1::2], [[], []])
        saved = self.work.save(out, None)['id']
        other = Workshop(self.lib, self.lib.home / 'offline')
        restored = other.open(saved)['recipe']
        self.assertEqual(other.preview(restored)['labels'], expected)
        other.export(restored, 'sutg', selected=[saved, 'current'], group_name='笔尖与纸张')
        brushes = sut.read_collection(other.last_export.read_bytes()).brushes
        self.assertEqual(len(brushes), 2)
        for brush in brushes:
            for variant in (brush.current, brush.initial):
                self.assertEqual([[x[2] for x in sut.refs(variant[col])] for col in stroke.cols], expected)
                self.assertEqual({k: variant[k] for k in r['values']}, r['values'])
            self.assertEqual(len(brush.materials), 4)
            for code in 'abcd':
                ref, entry = asset(code)
                self.assertEqual(brush.materials[ref[0]][0]['FileData'], entry['FileData'])

    def test_palette_local_material_is_frozen_before_original_library_disappears(self):
        ref, _ = asset('a')
        folder = self.work.material_root / '14' / '26' / ('a' * 36)
        (folder / 'data').mkdir(parents=True)
        (folder / 'thumbnail').mkdir()
        layer = folder / 'data/material_0.layer'
        layer.write_bytes(b'local-native-sample')
        (folder / 'thumbnail/thumbnail.png').write_bytes(png_data())
        self.lib.live = dict(nodes=[dict(id='host', name='Pencil 2B')])
        self.lib.params['host'] = dict(v=dict(BrushPatternImageArray=sut.encode_refs([ref, ref])))
        self.lib.key = 'private'
        r = dict(base='round', name='任意笔尖', values=dict(BrushSize=43))
        menu = self.work.palette(r, 0, 'pencil')
        self.assertEqual(menu['total'], 1)
        self.assertTrue(menu['items'][0]['src'])
        key = menu['items'][0]['key']
        one = self.work.apply_materials(r, 0, [key])['recipe']
        two = self.work.apply_materials(r, 0, [key])['recipe']
        self.assertEqual(one, two)
        self.assertEqual(len(list((self.work.home / 'sources').glob('*.sut'))), 3)
        self.lib.params.clear()
        self.lib.key = 'outdated'
        self.assertFalse(self.work.palette(r, 0)['items'])
        with self.assertRaisesRegex(ValueError, '重新选择'):
            self.work.apply_materials(r, 0, [key])
        self.assertEqual(layer.read_bytes(), b'local-native-sample')
        offline = Workshop(self.lib, self.lib.home / 'unavailable')
        offline.export(one, 'sut')
        restored = sut.read(offline.last_export.read_bytes())
        self.assertEqual(restored.current['BrushSize'], 43)
        self.assertIn(b'local-native-sample', restored.materials[ref[0]][0]['FileData'])

    def test_palette_rejects_wrong_kinds_client_paths_and_unbounded_requests(self):
        key = self.work.palette(self.r, 0)['items'][0]['key']
        for bad in [[], ['../source.sut'], ['a' * 32], [None], key, [key] * 257]:
            with self.assertRaises(ValueError):
                self.work.apply_materials(self.r, 0, bad)
        for slot in (True, 4, -1, '1', None):
            with self.assertRaises(ValueError):
                self.work.palette(self.r, slot)
        with self.assertRaises(ValueError):
            self.work.apply_materials(self.r, 1, [key])
        for bad in (dict(offset=-1), dict(query='q' * 129), dict(offset=True)):
            with self.assertRaises(ValueError):
                self.work.palette(self.r, 0, **bad)
        for field in ('registered', 'paperSource', 'dualTipSource', 'dualPaperSource'):
            with self.assertRaises(ValueError):
                self.work.preview(dict(self.r, **{field: '../source.sut'}))
        with self.assertRaises(ValueError):
            self.work.apply_materials(dict(self.r, tip='custom'), 0, [key], append=True)
        self.assertEqual(len(list((self.work.home / 'sources').glob('*.sut'))), 2)

    def test_register_tip_keeps_hand_edited_parameters(self):
        r = dict(base='round', name='接回笔尖', tip='source', registered=self.one,
                 values={'BrushSize': 99, 'BrushMixColor': 45, 'BrushRotation': 18.5})
        self.assertEqual(self.work.preview(r)['labels'][0], ['笔尖 a'])
        self.work.export(r, 'sut')
        x = sut.read(self.work.last_export.read_bytes())
        self.assertEqual(len(x.materials), 1)
        self.assertEqual(x.current['BrushSize'], 99)
        self.assertEqual(x.current['BrushRotation'], 18.5)
        self.assertEqual(x.current['BrushMixColor'], 45)
        with self.assertRaises(ValueError):
            self.work.preview(dict(r, registered='round'))

    def test_omitted_stock_material_must_match_the_local_library_and_becomes_portable(self):
        stock = '.:Install:Paint001:' + 'd'*36 + ':data:material_0.layer'
        ref = (stock, 2, '预置图像', 1, '', b'\0'*4)
        trusted = dict(BrushUsePatternImage=1, BrushPatternImageArray=sut.encode_refs([ref]))
        source = self.work.import_sut(fixture(None, **trusted))['id']
        recipe = dict(base=source, name='自带素材')
        # Even a correctly named file on disk must be unreachable until the
        # *local* tool library contains a matching reference.
        folder = self.work.material_root / 'Install' / 'Paint001' / ('d'*36)
        (folder / 'data').mkdir(parents=True)
        (folder / 'thumbnail').mkdir()
        (folder / 'data/material_0.layer').write_bytes(b'native-sample')
        (folder / 'thumbnail/thumbnail.png').write_bytes(png_data())
        with patch.object(stroke, 'readref', side_effect=AssertionError('unregistered file read')):
            self.assertEqual(self.work.preview(recipe)['missing'], 1)
        with self.assertRaisesRegex(ValueError, '自带素材'):
            self.work.export(recipe, 'sut')
        self.lib.params = {'known': dict(v=trusted)}
        self.lib.key = 'with-sample'
        self.assertEqual(self.work.preview(recipe)['missing'], 0)
        self.work.export(recipe, 'sut')
        self.assertIn(stock, sut.read(self.work.last_export.read_bytes()).materials)
        self.assertEqual(sut.read(self.work.last_export.read_bytes()).materials[stock][0]['InstallFolder'], 0)
        saved = self.work.save(recipe, None)['id']
        self.lib.params.clear()
        self.lib.key = 'empty'
        self.assertEqual(self.work.preview(recipe)['missing'], 1)
        fresh = Workshop(self.lib, self.lib.home / 'now-offline')
        recovered = fresh.open(saved)['recipe']
        self.assertNotEqual(recovered['base'], source)
        self.assertEqual(fresh.preview(recovered)['missing'], 0)
        fresh.export(recovered, 'sut')
        self.assertIn(stock, sut.read(fresh.last_export.read_bytes()).materials)

    def test_export_uses_relative_install_marker_only_for_short_stock_references(self):
        seed = model.blank()
        for folder, kind, marker in (('Paint001', 3, 1), ('Install:Paint001', 2, 0), ('Install2:Paint001', 2, 0)):
            with self.subTest(folder=folder):
                path = '.:' + folder + ':' + 'a'*36 + ':data:material_0.layer'
                catalog = '.:' + ('Install:' if kind == 3 else '') + folder + ':' + 'a' * 36
                ref = (path, kind, '原生素材', 1, catalog, b'\0' * 4)
                v = dict(seed.current, BrushUsePatternImage=1, BrushPatternImageArray=sut.encode_refs([ref]))
                old = dict(asset()[1], OriginalPath=path, CatalogPath=catalog, InstallFolder=1)
                raw = sut.write('来源', seed.node, v, v, [old], snapshot=True)
                source = self.work.import_sut(raw)['id']
                r = dict(name='原生素材', base=source)
                for ext in ('sut', 'sutg'):
                    self.work.export(r, ext, selected=['current'], group_name='测试')
                    tool, = sut.read_collection(self.work.last_export.read_bytes()).brushes
                    row = tool.materials[path][0]
                    self.assertEqual(row['InstallFolder'], marker)
                    self.assertEqual(row['FileData'], old['FileData'])
                    self.assertEqual(sut.refs(tool.current[stroke.cols[0]]), [ref])
                self.assertEqual(self.work.source(source).materials[path][0]['InstallFolder'], 1)

    def test_equal_thumbnails_cannot_hide_conflicting_native_layers(self):
        ref, row = asset()
        rewrapped = dict(row, FileData=row['FileData'] + b'\0'*1024)
        self.assertTrue(sut.same_material(row, rewrapped))
        changed = dict(row, FileData=row['FileData'].replace(b'test-only', b'other-tip'))
        self.assertEqual(sut.archive_thumbnail(row), sut.archive_thumbnail(changed))
        self.assertFalse(sut.same_material(row, changed))
        a = model.blank()
        v = dict(a.current, BrushUsePatternImage=1, BrushPatternImageArray=sut.encode_refs([ref]))
        other = self.work.import_sut(sut.write('不同内容', a.node, v, v, [changed]))['id']
        with self.assertRaisesRegex(ValueError, '标识冲突'):
            self.work.export(dict(self.r, partner=other), 'sut')

    def test_no_client_supplied_paths_or_modified_sources(self):
        for uid in ('..', 'C:/not-a-file', 'sut-' + '0' * 63 + '/'):
            with self.assertRaises(ValueError):
                self.work.source(uid)
            with self.assertRaises(ValueError):
                self.work.open(uid)
        home = self.lib.home
        self.work.export(dict(self.r, name='../NUL\\outside'), 'sut')
        self.assertTrue(self.work.last_export.resolve().is_relative_to(home))
        (self.work.home / 'sources' / (self.one + '.sut')).write_bytes(fixture('c'))
        with self.assertRaises(ValueError):
            Workshop(self.lib, home).source(self.one)

    def test_snapshot_does_not_depend_on_live_donor_after_save(self):
        db = memory(fixture(None, BrushSize=78.))
        uid = db.execute('SELECT hex(NodeUuid) FROM Node').fetchone()[0].lower()
        self.lib.data = db.serialize()
        db.close()
        self.lib.params[uid] = {}
        self.lib.key = 'first'
        recipe = dict(base=uid, name='副本')
        with patch('safeio.running', return_value=False):
            saved = self.work.save(recipe, None)
            self.work.save(recipe, None)
            self.assertEqual(len(list((self.work.home / 'sources').glob('*.sut'))), 3)
        self.lib.params.clear()
        self.lib.key = 'second'
        fresh = Workshop(self.lib, self.lib.home)
        result = fresh.preview(fresh.open(saved['id'])['recipe'])
        self.assertEqual(result['values']['BrushSize'], 78)


if __name__ == '__main__':
    unittest.main()
