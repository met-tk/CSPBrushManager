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
        self.assertEqual((out['rotation'], out['followDirection'], out['spacing']), (12, True, .04))
        self.assertIsNone(out['pressure']['texture'])
        self.assertEqual(out['pressure']['spraySize'], [[0, 0], [1, 1]])
        data['A']['v']['BrushUseSpray'] = 0
        self.assertIsNone(stroke.paint_settings(data, 'A')['pressure']['spraySize'])

    def test_native_automatic_gaps_and_round_tap_profiles(self):
        # CSP 5.1, 90% flow, one 80px particle per tap. Manual 30%, then
        # wide, normal and narrow. Repeated with a plain 100px round brush.
        for spray in (0, 1):
            for mode, sample in enumerate((207, 82, 55, 27)):
                data = params(BrushInterval=30, BrushAutoIntervalType=mode,
                              BrushUseSpray=spray, BrushFlow=90, BrushSpraySize=80)
                out = stroke.paint_settings(data, 'A')
                alpha = out['flow'] * min(1, 3*out['spacing'])
                self.assertAlmostEqual(alpha, sample/255, delta=1/255)
        r = np.array([0., 20., 40., 60., 80., 100., 120.])
        for hardness, coverage in [
                (.01, [.898,.747,.527,.292,.127,.029,0]),
                (.50, [1,1,.988,.692,.178,0,0]),
                (.75, [1,1,1,1,.206,0,0])]:
            np.testing.assert_allclose(stroke.round_coverage(r, 80, hardness, 2), coverage, atol=.03)
        for mode, value in enumerate((255, 255, 204, 188)):
            center = stroke.round_coverage(math.hypot(.5, .5), 2.7, 1., mode)
            self.assertAlmostEqual(center, value/255, delta=2/255)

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

    def test_dual_tips_have_independent_units_textures_and_dynamics(self):
        data = params(BrushSize=20, Opacity=40, BrushOpacityEffector=channel(),
                      BrushUseWaterColor=1, BrushUseSpray=0, TextureScale2=40,
                      UseDualBrush=1, SyncDualBrushSize=1, DualBrushCompositeMode=12,
                      DualSize=3, DualSizeUnit=2, DualSizeEffector=channel(floor=15),
                      DualAntiAlias=0, DualFlow=25, DualAdjustFlowByInterval=1,
                      DualUseSpray=1, DualSpraySize=2, DualSpraySizeUnit=2,
                      DualSpraySizeSyncBrushSize=0, DualSprayBias=-75,
                      DualSprayDensity=16, DualSprayDensityEffector=channel(floor=10),
                      DualRotationInSpray=90, DualRotationEffectorInSpray=128,
                      DualRotationRandomInSpray=50, DualBlendPatternByDarken2=1,
                      DualPatternReverseHorizontal=2, DualPatternReverseVertical=3,
                      DualTextureDensityEffector=channel(floor=30), DualTextureScale=120,
                      DualTextureForPlot=1, DualTextureBrightness=-20, DualTextureContrast=40,
                      DualTextureCompositeMode=7)
        data['A']['active'][2:] = [[Path('second-1'), Path('second-2')], [Path('paper-2')]]
        main = stroke.paint_settings(data, 'A')
        self.assertEqual((main['dual'], main['dualMode'], main['dualSync']), (True, 12, True))
        self.assertEqual((main['size'], main['opacity'], main['textureScale']), (20, .4, .4))
        self.assertIsNone(main['pressure']['sprayDensity'])
        other = main['secondary']
        self.assertEqual((other['tips'], other['size'], other['flow'], other['antiAlias']), (2, 30, .25, 0))
        self.assertEqual((other['opacity'], other['pressure']['opacity'], other['mix']), (1, None, False))
        self.assertEqual(other['pressure']['size'], [[0, .15], [1, 1]])
        self.assertEqual(other['pressure']['sprayDensity'], [[0, .1], [1, 1]])
        self.assertEqual((other['spraySize'], other['sprayBias'], other['spraySync']), (20, -75, False))
        self.assertEqual((other['rotation'], other['rotationRandom']), (90, 90))
        self.assertEqual((other['adjustFlow'], other['darken'], other['flipX'], other['flipY']),
                         (True, True, 2, 3))
        self.assertEqual((other['texture'], other['textureScale'], other['texturePerDab']), (True, 1.2, True))
        self.assertEqual((other['textureBrightness'], other['textureContrast'], other['textureMode']),
                         (-20, 40, 7))
        self.assertEqual(other['pressure']['texture'], [[0, .3], [1, 1]])
        self.assertNotIn('second-', json.dumps(main, allow_nan=False))
        data['A']['v']['UseDualBrush'] = 0
        off = stroke.paint_settings(data, 'A')
        self.assertIsNone(off['secondary'])
        self.assertFalse(off['dualSync'])

    def test_inactive_spray_ribbon_and_mixing_parameters_do_not_leak(self):
        data = params(BrushUseWaterColor=1, BrushUseWaterColor2=None, BrushBlur=1.5,
                      BrushBlurUnit=2, BrushBlurLinkSize=1, BrushBlurEffector=channel(),
                      BrushUseSpray=1, BrushSpraySizeSyncBrushSize=1, BrushSprayBias=100,
                      BrushRibbon=1, BrushIntervalEffector=channel(), BrushAutoIntervalType=1,
                      BrushPatternOrderType=0, BrushPatternOrderType2=5)
        main = stroke.paint_settings(data, 'A')
        self.assertEqual((main['mixBlur'], main['mixBlurAuto']), (15, False))
        self.assertEqual(main['pressure']['mixBlur'], [[0, 0], [1, 1]])
        self.assertEqual((main['ribbon'], main['spraySync'], main['sprayBias']), (False, True, 100))
        self.assertEqual(main['patternOrder'], 5)
        self.assertIsNone(main['pressure']['spacing'])
        data['A']['v'].update(BrushUseSpray=0, BrushUseWaterColor2=0, BrushAutoIntervalType=0)
        ribbon = stroke.paint_settings(data, 'A')
        self.assertTrue(ribbon['ribbon'])
        self.assertEqual((ribbon['spraySync'], ribbon['sprayBias'], ribbon['mixBlurAuto']), (False, 0, False))
        self.assertIsNone(ribbon['pressure']['mixBlur'])
        data['A']['active'][0].clear()
        plain = stroke.paint_settings(data, 'A')
        self.assertFalse(plain['ribbon'])
        self.assertEqual(plain['pressure']['spacing'], [[0, 0], [1, 1]])

    def test_native_blend_and_running_color_ignore_dormant_ink_modes(self):
        for kind in (0, 1, 2):
            for mode in (0, 2, 8, 27):
                data = params(BrushUseWaterColor2=1, BrushWaterColor=kind, CompositeMode=mode)
                settings = stroke.paint_settings(data, 'A')
                self.assertEqual(settings['compositeMode'], mode if kind==2 else 0)
                self.assertEqual(settings['eraser'], kind==2 and mode==27)
                self.assertEqual(data['A']['v']['CompositeMode'], mode)
                data['A']['v']['BrushUseWaterColor2'] = 0
                self.assertEqual(stroke.paint_settings(data, 'A')['compositeMode'], mode)

    def test_eraser_keeps_its_tip_and_disables_paint_mixing(self):
        for op, mode in ((12, 0), (10, 27), (11, 27)):
            with self.subTest(op=op):
                data = params(CompositeMode=mode, BrushUseWaterColor=1, BrushFlow=24,
                              BrushMixColorEffector=channel(), BrushFlowEffector=channel())
                data['A']['NodeInputOp'] = op
                out = stroke.paint_settings(data, 'A')
                self.assertEqual((out['toolType'], out['eraser'], out['mix']), ('eraser', True, False))
                self.assertEqual((out['tips'], out['texture'], out['flow']), (1, True, .24))
                self.assertEqual(out['pressure']['flow'], [[0, 0], [1, 1]])
                self.assertIsNone(out['pressure']['mixAmount'])


class SpecializedToolTests(unittest.TestCase):
    def settings(self, tool_type, **values):
        data = params(**values)
        data['A']['toolType'] = tool_type
        data['A']['active'] = [[], [], [], []]
        result = stroke.paint_settings(data, 'A')
        self.assertEqual(result['toolType'], tool_type)
        json.dumps(result, allow_nan=False)
        return result

    def test_clone_and_navigation_keep_their_own_controls(self):
        clone = self.settings('clone', StampAdjustPosition=0, StampSetReferPointMode=1,
                              BrushSize=32, BrushHardness=30, BrushSizeEffector=channel())
        self.assertEqual((clone['cloneAligned'], clone['cloneSourceMode']), (False, 1))
        self.assertEqual((clone['size'], clone['hardness']), (32, .3))
        self.assertEqual(clone['pressure']['size'], [[0, 0], [1, 1]])
        self.assertNotIn('cloneAligned', self.settings('hand', StampAdjustPosition=1))
        zoom = self.settings('zoom', ZoomExpand=0, ZoomDragType=1)
        self.assertEqual((zoom['zoomExpand'], zoom['zoomDragType']), (False, 1))
        rotate = self.settings('rotate', RotateLockAngle=1, RotateLockAngleStep=15, RotateDoubleClick=0)
        self.assertEqual((rotate['rotateLock'], rotate['rotateStep'], rotate['rotateDoubleClick']),
                         (True, 15, 0))

    def test_eyedropper_layer_and_display_sources(self):
        layer = self.settings('eyedropper', SpuitReferType=0, SpuitUseAroundPixel=1,
                              SpuitAroundPixel=1.2, SpuitAroundPixelUnit=2, SpuitNotReferPaper=1)
        self.assertEqual((layer['pickSource'], layer['pickRadius'], layer['pickNoPaper']), (0, 12, True))
        screen = self.settings('eyedropper', SpuitReferType=2, SpuitUseAroundPixel=0, SpuitAroundPixel=5)
        self.assertEqual((screen['pickSource'], screen['pickRadius']), (2, 0))

    def test_liquify_strength_has_a_distinct_pressure_curve(self):
        liquify = self.settings('liquify', BrushSize=24, BrushSizeEffector=channel(mask=0),
                                LiquifyOperation=6, LiquifyStrength=70, LiquifyDensity=50,
                                LiquifyStrengthEffector=channel(floor=15),
                                LiquifyReferDraggedArea=1, LiquifyAntiAlias=0)
        self.assertEqual((liquify['size'], liquify['liquifyMode'], liquify['liquifyStrength'],
                          liquify['liquifyDensity']), (24, 6, .7, .5))
        self.assertEqual((liquify['liquifyReferDragged'], liquify['liquifyAntiAlias']), (True, False))
        self.assertIsNone(liquify['pressure']['size'])
        self.assertEqual(liquify['pressure']['liquifyStrength'], [[0, .15], [1, 1]])

    def test_gradient_eraser_keeps_the_gradient_operation(self):
        blob = struct.pack('>4I', 16, 28, 2, 16)
        blob += struct.pack('>7I', 0, 0, 0, 0xffffffff, 1, 0, 0)
        blob += struct.pack('>7I', 0, 0, 0, 0, 1, 32768, 0)
        out = self.settings('gradient', CompositeMode=27, Opacity=65, GradationData=blob,
                            GradationShapeKind=2, GradationRepeatType=3)
        self.assertTrue(out['eraser'])
        self.assertEqual((out['opacity'], out['gradient']['shape'], out['gradient']['repeat']),
                         (.65, 2, 3))
        self.assertEqual([s['alpha'] for s in out['gradient']['stops']], [1, 0])

    def test_geometry_uses_line_or_shape_constraints(self):
        line = self.settings('line', LineLockAngle=1, LineLockAngleStep=5, ShapeLockAngleStep=45)
        self.assertEqual((line['geometry']['lockAngle'], line['geometry']['angleStep']), (True, 5))
        shape = self.settings('rectangle', ShapeStartCenter=1, FixedShapeUseAspect=1,
                              FixedShapeWidthRate=3, FixedShapeHeightRate=2, RotateShape=1,
                              FixedShapeUseRoundCorner=1, FixedShapeRoundSize=2, FixedShapeRoundSizeUnit=2,
                              FixedShapeRoundValueType=0, ShapeStrokeAndFillType=0)['geometry']
        self.assertTrue(shape['center'] and shape['lockAspect'] and shape['rotateAfter'])
        self.assertEqual((shape['aspect'], shape['roundRadius'], shape['paintMode']), (1.5, 20, 0))


if __name__ == '__main__':
    unittest.main()
