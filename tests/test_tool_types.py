"""Synthetic CSP subtools and GradationData. No installed profile is required."""

import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
from test_layout import fixture, uid
import layout
import library
import stroke


def gradient(stops, head=16):
    # CSP stores all node records first, followed by each node's curve points.
    header = struct.pack('>4I', head, 28, len(stops), 16)
    if head == 24:
        header += struct.pack('>2i', 1, 3)
    records, points = [], []
    for rgb, alpha, flags, pos, curve in stops:
        channels = [c * 0x01010101 for c in rgb]
        records.append(struct.pack('>7I', *channels, alpha, flags, pos, len(curve)))
        points.extend(struct.pack('>2d', *p) for p in curve)
    return header + b''.join(records + points)


MAIN = ([23, 56, 87], 0xffffffff, 1, 0, [])
SUB = ([45, 67, 89], 0xffffffff, 2, 32768, [])


class GradientTests(unittest.TestCase):
    def test_both_headers_dynamic_colors_alpha_and_curve_offsets(self):
        stops = [([17, 0, 255], 0xffffffff, 17, 4096, [(0, 0), (1, 0)]),
                 ([8, 96, 167], 0x80808080, 16, 16384, [(0, 0), (.25, .7), (1, 1)]),
                 ([4, 5, 6], 0, 2, 28672, [])]
        for head in (16, 24):
            decoded = stroke.gradient_settings(dict(
                GradationData=gradient(stops, head), GradationShapeKind=1,
                GradationRepeatType=3, ShapeStartCenter=1, GradationDither=1,
                LineLockAngle=1, LineLockAngleStep=30, GradationMakeLayer=1))
            self.assertEqual(json.loads(json.dumps(decoded, allow_nan=False)), decoded)
            nodes = decoded.pop('stops')
            self.assertEqual(decoded, dict(shape=1, repeat=3, center=True, dither=True,
                                           mixing=1 if head == 24 else 0, brightness=3 if head == 24 else 0,
                                           snap=True, angleStep=30, makeLayer=True))
            self.assertEqual([s['pos'] for s in nodes], [.125, .5, .875])
            self.assertEqual([s['ref'] for s in nodes], [1, 0, 2])
            self.assertEqual([s['rgb'] for s in nodes], [s[0] for s in stops])
            self.assertEqual([s['alpha'] for s in nodes], [1, 128 / 255, 0])
            self.assertEqual(nodes[0]['curve'], [[0, 0], [1, 0]])
            self.assertEqual(nodes[1]['curve'], [[0, 0], [.25, .7], [1, 1]])
            self.assertEqual(nodes[2]['curve'], [])

    def test_bad_gradient_does_not_export_partial_stops(self):
        valid = gradient([MAIN, SUB])
        for bad in (None, b'', 'not binary', valid[:-1], valid + b'x',
                    struct.pack('>4I', 16, 28, 0xffffffff, 16),
                    gradient([SUB, MAIN]), gradient([MAIN, (*SUB[:3], 32769, [])]),
                    gradient([(*MAIN[:2], 3, 0, []), SUB]),
                    gradient([(*MAIN[:2], 16, 0, [(0, 0), (1, float('nan'))]), SUB])):
            with self.subTest(blob=bad):
                self.assertEqual(stroke.gradient_settings({'GradationData': bad})['stops'], [])


class ToolTypeTests(unittest.TestCase):
    def test_input_output_pairs_take_precedence_over_shared_brush_properties(self):
        for src, dst, extras, expected in [
            (10, 10, {}, 'eraser'), (11, 11, {}, 'eraser'), (12, 12, {}, 'eraser'),
            (10, 20, {}, 'selectionPen'), (10, 20, {'SelectCreateType': 2}, 'selectionEraser'),
            (10, 51, {}, 'fillPen'), (10, 81, {}, 'vector'), (10, 61, {}, 'balloon'),
            (30, 30, {'FixedShapeKind': 0}, 'rectangle'),
            (30, 30, {'FixedShapeKind': 1}, 'ellipse'),
            (30, 30, {'FixedShapeKind': 2}, 'polygon'),
            (30, 61, {'FixedShapeKind': 1}, 'balloon'),
            (32, 32, {'LineCurveKind': 0}, 'line'), (32, 32, {'LineCurveKind': 1}, 'curve'),
            (32, 90, {'LineCurveKind': 0}, 'ruler'), (52, 52, {}, 'gradient'),
            (33, 33, {'PolylineCurveKind': 3}, 'bezier'), (10, 99, {}, None),
        ]:
            with self.subTest(pair=(src, dst), extras=extras):
                v = dict(NodeInputOp=src, NodeOutputOp=dst, CompositeMode=27, **extras)
                self.assertEqual(stroke.tool_type(v), expected)

    def test_blending_requires_active_color_mixing_and_respects_erase_mode(self):
        v = dict(NodeInputOp=11, NodeOutputOp=11, BrushMixAlpha=0,
                 BrushMixColor=0, BrushWaterColor=0, BrushUseWaterColor=0)
        self.assertIsNone(stroke.tool_type(v))
        for change, expected in [({'BrushUseWaterColor': 1}, 'blend'),
                                 ({'BrushUseWaterColor2': 0}, None),
                                 ({'BrushUseWaterColor2': None}, 'blend'),
                                 ({'BrushUseWaterColor': 0, 'BrushUseWaterColor2': 1}, 'blend'),
                                 ({'BrushWaterColor': 1, 'BrushBlur': 0}, 'smudge'),
                                 ({'BrushBlur': 5}, 'blur'), ({'BrushMixColor': 25}, 'watercolor'),
                                 # CSP 5.1 keeps the selected composite value while
                                 # Blend and Running Color disable its effect.
                                 ({'CompositeMode': 27}, 'watercolor'),
                                 ({'BrushWaterColor': 0}, 'watercolor'),
                                 ({'BrushWaterColor': 2}, 'eraser'),
                                 ({'BrushUseWaterColor2': 0}, 'eraser'),
                                 ({'BrushUseWaterColor2': None, 'BrushUseWaterColor': 1}, 'eraser')]:
            v.update(change)
            self.assertEqual(stroke.tool_type(v), expected)

    def test_zero_opacity_is_not_replaced_by_a_default(self):
        self.assertFalse(stroke.opacity({'Opacity': 0}, None).any())
        self.assertTrue((stroke.opacity({}, None) == 1).all())

    def test_canvas_tools_and_read_only_brushes_have_distinct_capabilities(self):
        ops = [(1, 'zoom'), (2, 'hand'), (3, 'rotate'), (41, 'eyedropper'),
               (52, 'gradient'), (120, 'liquify'), (12, 'eraser'), (13, 'clone'),
               (30, 'ellipse'), (32, 'line'), (70, 'text'), (77, None)]
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript('''
            CREATE TABLE Node (NodeVariantID, NodeInputOp, NodeOutputOp);
            CREATE TABLE Variant (VariantID, BrushSize, FixedShapeKind, LineCurveKind,
                                  GradationData, BrushUsePatternImage, BrushPatternImageArray);
        ''')
        ids = {}
        for op, _ in ops:
            ids[op] = dict(id=str(op), kind='other', name='same', icon=9999)
            db.execute('INSERT INTO Node VALUES (?, ?, ?)', (op, op, op))
            db.execute('INSERT INTO Variant VALUES (?, 15, 1, 0, ?, 1, ?)',
                       (op, gradient([MAIN, SUB]), b'broken tip'))
        params = stroke.assemble(db, ids, Path('unused'), {})
        for op, expected in ops:
            node = ids[op]
            self.assertEqual(node.get('toolType'), expected)
            self.assertEqual(node['kind'], 'other')
            if op == 77:
                self.assertNotIn(str(op), params)
                self.assertFalse(node.get('paintable'))
                continue
            self.assertTrue(node['paintable'])
            self.assertEqual(params[str(op)]['toolType'], expected)
            if op in (12, 13, 30, 32):
                self.assertEqual(node['style'], 'no-tip')
                self.assertEqual(node['size'], 15)
                self.assertEqual(node['refs'], [[], [], [], []])
            else:
                self.assertNotIn('style', node)
                self.assertNotIn('refs', node)
        self.assertEqual(len(ids[52]['gradientStops']), 2)
        self.assertEqual(ids[120]['size'], 15)

    def test_metadata_survives_a_draft_without_expanding_write_access(self):
        data = fixture('''
            ALTER TABLE Variant ADD COLUMN GradationData BLOB;
            UPDATE Node SET NodeInputOp=52, NodeOutputOp=52 WHERE NodeVariantID=7;
        ''')
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.deserialize(data)
        db.execute('UPDATE Variant SET GradationData=? WHERE VariantID=7', (gradient([MAIN, SUB]),))
        db.commit()
        data = db.serialize()
        with self.assertRaises(ValueError):
            layout.project(data, [{'op': 'rename', 'id': uid(7), 'name': 'forbidden'}])
        with tempfile.TemporaryDirectory(dir=ROOT) as folder, patch.object(library.io, 'running', return_value=False):
            base = Path(folder)
            path = base / 'test.todb'
            path.write_bytes(data)
            lib = library.Library(path, base / 'data', base / 'missing-cache', base / 'missing-materials')
            lib.refresh()
            original = next(n for n in lib.view()['nodes'] if n['id'] == uid(7))
            self.assertEqual(original['toolType'], 'gradient')
            self.assertTrue(original['paintable'])
            self.assertEqual(len(original['gradientStops']), 2)
            lib.draft['steps'].append(dict(ops=[dict(op='rename', id=uid(9), name='new')]))
            self.assertEqual(next(n for n in lib.view()['nodes'] if n['id'] == uid(7)), original)
            self.assertEqual(path.read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
