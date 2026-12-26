"""Synthetic CSP channels. No brush database, material files or tablet needed."""

import json
import math
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stroke


def channel(points=((0., 0.), (1., 1.)), floor=0, mask=16, offset=44):
    body = b''
    if points:
        body = struct.pack('>3I', 12, len(points), 16)
        body += b''.join(struct.pack('>2d', *point) for point in points)
    header = struct.pack('>11I', offset, 240, mask, floor, 0, 0, 0, 0, len(body), 0, 100)
    return header.ljust(offset, b'\x00') + body


def params(**settings):
    return {'A': {'v': settings, 'NodeInputOp': 10,
                  'active': [[Path('private-tip.png')], [Path('private-paper.png')], [], []]}}


class PressureChannelTests(unittest.TestCase):
    def test_raw_graph_is_bounded_and_requires_a_complete_domain(self):
        points = ((0., 1.), (.2, .1), (1., .7))
        raw = channel(points)[44:]
        self.assertEqual(stroke.decode_curve(raw), [list(pair) for pair in points])
        excessive = channel([(i / 256, 1) for i in range(257)])[44:]
        for malformed in (None, raw[:-1], raw + b'x', excessive,
                          channel(((.1, 0.), (1., 1.)))[44:],
                          channel(((0., 0.), (math.inf, 1.)))[44:]):
            self.assertIsNone(stroke.decode_curve(malformed))

    def test_pressure_is_independent_of_other_dynamics(self):
        # The size minimum combines with the graph's output, not its input.
        blob = channel(((0, 0), (.25, .5), (.8, 1), (1, .5)), 20, 16 | 128, 48)
        curve = stroke.pressure_curve(blob)
        np.testing.assert_allclose(curve, [[0, .2], [.25, .6], [.8, 1], [1, .6]])
        self.assertIsNone(stroke.pressure_curve(channel(mask=32 | 64 | 128)))
        self.assertEqual(stroke.pressure_curve(channel((), 25)), [[0, .25], [1, 1]])

    def test_matches_existing_preview_for_pressure_only(self):
        blob = channel(((0, .1), (.2, .3), (.54, .85), (1, 1)), 15)
        points = np.asarray(stroke.pressure_curve(blob))
        pos = np.linspace(0, 1, 501)
        pressure = (1 - abs(2 * pos - 1)) ** 1.42
        np.testing.assert_allclose(np.interp(pressure, points[:, 0], points[:, 1]),
                                   stroke.eff(blob, pos, np.random.default_rng(1)))

    def test_invalid_payloads_do_not_affect_other_channels(self):
        valid = channel()
        malformed = [None, 16, 'blob', b'', valid[:-1], valid[:20], channel(floor=101),
                     channel(((0, 0), (0, .5), (1, 1))), channel(((0, math.nan), (1, 1))),
                     channel(((0, 0), (.8, 1))), channel(((0, 0), (.5, 1.1), (1, 1))),
                     channel(((0, 0), (.7, .5), (.3, .4), (1, 1))),
                     valid[:48] + struct.pack('>I', 99999) + valid[52:],
                     valid[:52] + struct.pack('>I', 8) + valid[56:]]
        for blob in malformed:
            with self.subTest(blob=blob):
                out = stroke.paint_settings(params(BrushSizeEffector=blob, BrushFlowEffector=valid), 'A')
                self.assertIsNone(out['pressure']['size'])
                self.assertEqual(out['pressure']['flow'], [[0, 0], [1, 1]])


class PaintSettingsTests(unittest.TestCase):
    def test_preview_units_and_controls_without_material_reads(self):
        data = params(BrushSize=3.7, BrushSizeUnit=2, Opacity=0, BrushFlow=23, BrushHardness=50,
                      BrushThickness=150, BrushVerticalThicknes=1, BrushInterval=20,
                      BrushRotationEffector=64 | 128, BrushRotationRandomScale=50, BrushRotation=80,
                      TextureScale2=25, TextureDensity=30, TextureDensityEffector=channel(),
                      BrushFlowEffector=channel(floor=20))
        out = stroke.paint_settings(data, 'A')
        self.assertEqual(out['size'], 37)
        self.assertEqual((out['opacity'], out['flow'], out['hardness']), (0, .23, .5))
        self.assertEqual((out['thickness'], out['vertical'], out['spacing']), (1.5, True, .2))
        self.assertEqual((out['rotation'], out['followDirection'], out['rotationRandom']), (80, True, 90))
        self.assertEqual((out['textureScale'], out['textureDensity']), (.25, .3))
        self.assertEqual(out['pressure']['texture'], [[0, 0], [1, 1]])
        self.assertEqual(out['pressure']['flow'], [[0, .2], [1, 1]])
        self.assertIsNone(out['pressure']['size'])
        self.assertNotIn('private-', json.dumps(out, allow_nan=False))
        self.assertIsNone(stroke.paint_settings(data, 'no-such-brush'))

    def test_spray_active_and_inactive_channels(self):
        data = params(BrushAutoIntervalType=3, BrushUseSpray=1, BrushSpraySize=7,
                      BrushRotationInSpray=12, BrushRotationEffectorInSpray=64,
                      BrushSprayDensity=5, BrushSpraySizeEffector=channel(),
                      TextureDensityEffector=channel())
        data['A']['active'][1].clear()
        out = stroke.paint_settings(data, 'A')
        self.assertEqual((out['spray'], out['spraySize'], out['sprayDensity']), (True, 7, 5))
        self.assertEqual((out['rotation'], out['followDirection'], out['spacing']), (12, True, .045))
        self.assertIsNone(out['pressure']['texture'])
        self.assertEqual(out['pressure']['spraySize'], [[0, 0], [1, 1]])
        data['A']['v']['BrushUseSpray'] = 0
        self.assertIsNone(stroke.paint_settings(data, 'A')['pressure']['spraySize'])

    def test_missing_numeric_fields_are_json_safe(self):
        data = params(BrushSize=float('inf'), Opacity=None, BrushFlow='80', BrushHardness=math.nan,
                      BrushAutoIntervalType=-200, TextureScale2=None, TextureScale=12)
        data['A']['NodeInputOp'] = 14
        out = stroke.paint_settings(data, 'A')
        self.assertTrue(out['pixel'])
        self.assertEqual((out['size'], out['opacity'], out['flow'], out['hardness']), (1, 1, 1, 1))
        self.assertEqual(out['textureScale'], .12)
        self.assertFalse(out['mix'])
        self.assertIsNone(out['pressure']['mixAmount'])
        self.assertIsNone(out['pressure']['mixDensity'])
        json.dumps(out, allow_nan=False)

    def test_color_mixing_settings_and_curves(self):
        data = params(BrushUseWaterColor=1, BrushWaterColor=2, BrushMixColor=61, BrushMixAlpha=81,
                      BrushMixColorExtension=87, BrushBlur=5.0, BrushColorMixingMode=1,
                      BrushLMSLinearity=2, BrushMixColorEffector=channel(floor=25),
                      BrushMixAlphaEffector=channel(floor=10))
        out = stroke.paint_settings(data, 'A')
        self.assertTrue(out['mix'])
        self.assertEqual(out['mixMode'], 2)
        self.assertAlmostEqual(out['mixAmount'], .61)
        self.assertAlmostEqual(out['mixDensity'], .81)
        self.assertAlmostEqual(out['mixStretch'], .87)
        self.assertEqual(out['mixBlur'], 5.0)
        self.assertTrue(out['mixPerceptual'])
        self.assertEqual(out['mixLinearity'], 2)
        self.assertEqual(out['pressure']['mixAmount'], [[0, .25], [1, 1]])
        self.assertEqual(out['pressure']['mixDensity'], [[0, .1], [1, 1]])
        data['A']['v']['BrushUseWaterColor'] = 0
        off = stroke.paint_settings(data, 'A')
        self.assertFalse(off['mix'])
        self.assertIsNone(off['pressure']['mixAmount'])
        self.assertIsNone(off['pressure']['mixDensity'])


if __name__ == '__main__':
    unittest.main()
