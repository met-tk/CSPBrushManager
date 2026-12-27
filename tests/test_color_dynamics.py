"""Synthetic CSP color controls through the native, workshop and pad paths."""
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import stroke
from brushworkshop import Workshop, model, sut


HSV = ('BrushHueChangeEffector', 'BrushSaturationChangeEffector', 'BrushValueChangeEffector')
SUB = 'BrushSubColorEffector'
COLOR = dict(BrushChangePatternColor=1, BrushHueChange=-74, BrushSaturationChange=-41,
             BrushValueChange=62, BrushSubColor=75, BrushChangeStrokeColor=1,
             BrushStrokeHueChange=125, BrushStrokeSaturationChange=34,
             BrushStrokeValueChange=7, BrushStrokeSubColor=19, BrushChangeColorTarget=2)


def settings(v, *, library=False, op=10):
    item = dict(v=v, NodeInputOp=op, active=[[], [], [], []])
    if library:
        item['toolType'] = stroke.tool_type(dict(v, NodeInputOp=op, NodeOutputOp=op))
    return stroke.paint_settings({'test': item}, 'test')


def legacy(floor=-100, flags=128):
    return struct.pack('>6Ii4I', 44, 240, flags, 0, 100, 0, floor, 0, 0, 0, 500)


class ColorDynamics(unittest.TestCase):
    def test_hsv_random_is_signed_and_subcolor_is_not(self):
        for channel, name in zip(HSV, ('hue', 'saturation', 'value')):
            for amount in (-100, -65, 0, 23, 100):
                with self.subTest(channel=channel, amount=amount):
                    raw = legacy(amount)
                    self.assertEqual(stroke.input_dynamics(raw), dict(random=amount / 100))
                    v = dict(COLOR, **{channel: raw})
                    info = model.panel(v)['inputs'][channel]['random']
                    self.assertEqual(info, dict(enabled=True, floor=amount, min=-100))
                    self.assertEqual(settings(v)['dynamics'][name], dict(random=amount / 100))
        for key in (SUB, 'BrushSizeEffector', 'BrushFlowEffector'):
            self.assertEqual(model.panel({key: legacy()})['inputs'][key]['random']['floor'], 0)
            self.assertEqual(stroke.input_dynamics(legacy(), key), dict(random=0))

    def test_dynamic_controls_enforce_per_channel_range(self):
        for key, channel, floor in [
                (HSV[0], 'random', -101), (HSV[1], 'random', 101), (HSV[2], 'random', -41.5),
                (HSV[0], 'velocity', -1), (HSV[1], 'tilt', -1), (HSV[2], 'pressure', -1),
                (SUB, 'random', -1), ('BrushSizeEffector', 'random', -1),
                ('DualTextureDensityEffector', 'random', -1)]:
            edit = dict(enabled=True, floor=floor)
            recipe = dict(curves={key: edit}) if channel == 'pressure' else dict(inputs={key: {channel: edit}})
            with self.subTest(key=key, channel=channel, floor=floor), self.assertRaises(ValueError):
                model.compose(model.blank(), None, recipe)

    def test_legacy_curve_upgrade_preserves_signed_minimum_and_other_sources(self):
        a = model.blank()
        raw = a.current[HSV[0]] = legacy(-35)
        curve = dict(enabled=True, floor=12, points=[[0, 0], [.4, .75], [1, 1]])
        tilt = dict(enabled=True, floor=41, points=[[0, 1], [1, 0]])
        velocity = dict(enabled=True, floor=19, speed=312, points=[[0, 1], [.55, .1], [1, 0]])
        plan = dict(values=COLOR, curves={HSV[0]: curve}, inputs={HSV[0]: dict(tilt=tilt, velocity=velocity)})
        v = model.compose(a, None, plan)
        self.assertEqual(a.current[HSV[0]], raw)
        self.assertEqual(stroke.u(v[HSV[0]], 0), 48)
        self.assertEqual(struct.unpack_from('>i', v[HSV[0]], 24)[0], -35)
        self.assertEqual(stroke.flags(v[HSV[0]]), 240)
        self.assertEqual(model.panel(v)['curves'][HSV[0]], curve)
        panel = model.panel(v)['inputs'][HSV[0]]
        self.assertEqual((panel['tilt'], panel['velocity']), (tilt, velocity))
        b = settings(v)
        self.assertEqual(b['pressure']['hue'][0], [0, .12])
        self.assertEqual(b['dynamics']['hue'], dict(
            random=-.35, tilt=dict(amount=.41, points=tilt['points']),
            velocity=dict(minimum=.19, speed=312, points=velocity['points'])))
        plan['inputs'][HSV[0]]['random'] = dict(enabled=False, floor=-73)
        updated = model.compose(a, None, plan)
        self.assertNotIn('random', settings(updated)['dynamics']['hue'])
        self.assertEqual(model.panel(updated)['inputs'][HSV[0]]['random']['floor'], -73)
        self.assertEqual(updated[HSV[0]][28:], v[HSV[0]][28:])

    def test_missing_effectors_follow_native_defaults_but_explicit_flags_win(self):
        v = dict(BrushChangePatternColor=1, BrushHueChange=45, BrushSubColor=100)
        b = settings(v)
        self.assertEqual(b['jitter'], dict(tip=[45, 0, 0, 100], target=1))
        self.assertEqual(model.panel(v)['values']['BrushChangeColorTarget'], 1)
        for name, k in zip(('hue', 'saturation', 'value'), HSV):
            self.assertEqual(b['dynamics'][name], dict(random=-1))
            self.assertEqual(model.panel(v)['inputs'][k]['random'], dict(enabled=True, min=-100, floor=-100))
        self.assertNotIn('subColor', b['dynamics'])
        self.assertFalse(model.panel(v)['inputs'][SUB]['random']['enabled'])
        a = model.blank()
        a.current.pop(HSV[0])
        a.current[HSV[1]] = None
        pressure = dict(enabled=True, points=[[0, 0], [1, 1]])
        edited = model.compose(a, None, dict(
            values=v, curves={HSV[0]: pressure}, inputs={HSV[1]: {'tilt': dict(enabled=True, floor=60)}}))
        self.assertEqual(settings(edited)['dynamics']['hue']['random'], -1)
        self.assertEqual(settings(edited)['dynamics']['saturation']['random'], -1)
        fixed = settings(dict(v, BrushHueChangeEffector=legacy(-80, flags=0)))
        self.assertNotIn('hue', fixed['dynamics'])

    def test_tip_stroke_and_target_are_independent(self):
        for tip, per_stroke in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            for target in (0, 1, 2):
                with self.subTest(tip=tip, stroke=per_stroke, target=target):
                    v = dict(COLOR, BrushChangePatternColor=tip, BrushChangeStrokeColor=per_stroke,
                             BrushChangeColorTarget=target)
                    out = settings(v)
                    expected = dict(target=target) if tip or per_stroke else {}
                    if tip:
                        expected['tip'] = [-74, -41, 62, 75]
                    if per_stroke:
                        expected['stroke'] = [125, 34, 7, 19]
                    self.assertEqual(out['jitter'], expected)
                    self.assertEqual('hue' in out['dynamics'], bool(tip))
                    self.assertEqual('hue' in out['pressure'], bool(tip))
                    self.assertEqual(model.panel(v)['values']['BrushChangeColorTarget'], target)
                    json.dumps(out, allow_nan=False)

    def test_tip_hue_keeps_a_full_signed_turn(self):
        base = model.blank()
        for angle in (-360, -320, -270, -200, 260, 360):
            v = model.compose(base, None, dict(values=dict(COLOR, BrushHueChange=angle)))
            self.assertEqual(settings(v)['jitter']['tip'][0], angle)
            self.assertEqual(model.panel(v)['values']['BrushHueChange'], angle)
            self.assertEqual(sut.read(sut.write('色相', base.node, v, v, [])).current['BrushHueChange'], angle)
        for angle in (-361, 361):
            with self.assertRaises(ValueError):
                model.compose(base, None, dict(values=dict(BrushHueChange=angle)))

    def test_all_mixing_types_have_the_same_workshop_and_virtual_pad_settings(self):
        for kind, amount, density, method, blur in [
                ('watercolor', 65, 85, 0, 5), ('watercolor', 32, 51, 2, 1),
                ('blend', 0, 0, 0, 5), ('smudge', 0, 0, 1, 0), ('blur', 0, 0, 1, 7)]:
            with self.subTest(kind=kind, method=method):
                v = dict(COLOR, BrushUseWaterColor2=1, BrushMixColor=amount, BrushMixAlpha=density,
                         BrushWaterColor=method, BrushBlur=blur, BrushBlurLinkSize=1,
                         BrushUseWaterEdge=1, BrushWaterEdgeRadius=3, BrushWaterEdgeAlphaPower=40,
                         BrushUseRevision=1, BrushRevision=58, BrushSharpenCorner=1, Stickness=28,
                         FlickerReduction=22, BrushAdjustVelocity=0)
                pad = settings(v, library=True, op=11)
                self.assertEqual(pad, settings(v, op=11))
                self.assertEqual(pad['toolType'], kind)
                self.assertEqual(pad['jitter']['stroke'], [125, 34, 7, 19])
                self.assertEqual(pad['jitter']['tip'], [-74, -41, 62, 75])
                self.assertEqual(pad['waterEdge']['opacity'], .4)
                self.assertEqual(pad['correction']['amount'], 58)
                self.assertEqual((pad['stabilization'], pad['stickness'], pad['sharpenCorner']), (22, 28, True))
                self.assertFalse(pad['correctVelocity'])
                self.assertFalse(pad['mixBlurAuto'])
        automatic = settings(dict(v, BrushBlur=0, BrushBlurLinkSize=0))
        self.assertTrue(automatic['mixBlurAuto'])
        self.assertEqual(automatic['toolType'], 'blur')
        erase = settings(dict(COLOR, CompositeMode=27, BrushUseWaterEdge=1, Stickness=18))
        self.assertEqual((erase['toolType'], erase['jitter'], erase['stickness']), ('eraser', {}, 18))
        self.assertNotIn('waterEdge', erase)

    def test_large_sizes_are_not_truncated_as_percentages(self):
        v = dict(BrushSize=2000, BrushUseSpray=1, BrushSpraySize=801, BrushThickness=950,
                 UseDualBrush=1, DualSize=850, DualUseSpray=1, DualSpraySize=470, DualThickness=1000)
        main = settings(v)
        dual = main['secondary']
        self.assertEqual((main['size'], main['spraySize'], main['thickness']), (2000, 801, 9.5))
        self.assertEqual((dual['size'], dual['spraySize'], dual['thickness']), (850, 470, 10))

    def test_blend_and_running_color_suspend_only_opacity_dynamics(self):
        base = model.blank()
        raw = legacy(14, flags=16 | 128)
        for enabled, mode in [(0, 0), (1, 0), (1, 1), (1, 2)]:
            v = dict(base.current, **COLOR, BrushUseWaterColor2=enabled, BrushWaterColor=mode,
                     BrushOpacityEffector=raw, BrushFlowEffector=raw, BrushColorMixingMode=1,
                     BrushLMSLinearity=4, Opacity=47)
            b = settings(v, library=True)
            active = not enabled or mode == 2
            self.assertEqual(b['opacity'], .47)
            self.assertEqual(bool(b['pressure']['opacity']), active)
            self.assertEqual('opacity' in b['dynamics'], active)
            self.assertEqual(b['dynamics']['flow'], dict(random=.14))
            self.assertEqual((b['mixPerceptual'], b['mixLinearity']), (True, 4))
            self.assertTrue(model.panel(v)['curves']['BrushOpacityEffector']['enabled'])
            self.assertEqual(sut.read(sut.write('墨水', base.node, v, v, [])).current['BrushOpacityEffector'], raw)

    def test_spray_and_tip_rotations_retain_independent_directions(self):
        a = model.blank()
        a.current['BrushRotationEffectorInSpray'] = 515
        angles = dict(BrushRotationEffector=64, BrushRotationEffectorInSpray=384,
                      DualRotationEffector=160, DualRotationEffectorInSpray=256)
        values = dict(BrushUseSpray=1, BrushRotation=32, BrushRotationInSpray=79,
                      BrushRotationRandomInSpray=40, UseDualBrush=1, DualUseSpray=1,
                      DualRotationRandomScale=15)
        v = model.compose(a, None, dict(values=values, angles=angles))
        b = settings(v)
        d = b['secondary']
        self.assertEqual(v['BrushRotationEffectorInSpray'], 387)
        self.assertEqual((model.panel(v)['rotationMode'], model.panel(v)['dualRotationMode']), (384, 256))
        self.assertTrue(b['wholeSprayDirection'])
        self.assertTrue(b['sprayDirection']['followDirection'])
        self.assertEqual((b['rotationRandom'], b['rotation'], b['sprayDirection']['rotation']), (72, 79, 32))
        self.assertTrue(d['sprayDirection']['stylusRotation'])
        self.assertEqual((d['rotationRandom'], d['sprayDirection']['rotationRandom']), (0, 27))
        radial = settings(dict(v, BrushRotationEffectorInSpray=641))
        self.assertTrue(radial['towardCenter'])
        self.assertIsNone(radial['sprayDirection'])
        values.update(BrushUseSpray=0, DualUseSpray=0)
        off = model.compose(a, None, dict(values=values, angles=angles))
        self.assertEqual((model.panel(off)['rotationMode'], model.panel(off)['dualRotationMode']), (64, 160))
        self.assertIsNone(settings(off)['sprayDirection'])
        self.assertEqual(off['DualRotationEffectorInSpray'], 257)
        for invalid in ([], {'BrushRotationEffector': 512}, {'DualRotationEffectorInSpray': 1024},
                        {'VariantID': 128}, {'BrushRotationEffector': False}):
            with self.assertRaises(ValueError):
                model.compose(a, None, dict(angles=invalid))
        old = model.compose(a, None, dict(values=dict(BrushUseSpray=1), rotationMode=0))
        self.assertEqual(old['BrushRotationEffectorInSpray'], 3)


class ColorWorkflow(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory(dir=ROOT))
        self.lib = SimpleNamespace(home=Path(home), params={}, dir_cache=None)
        self.work = Workshop(self.lib, self.lib.home / 'no-material-root')

    def source(self, **values):
        a = model.blank()
        current = dict(a.current, **values)
        data = sut.write('样本', a.node, current, current, [])
        return self.work.import_sut(data)['id']

    def test_group_inheritance_overrides_and_round_trip(self):
        b = self.source(**COLOR, BrushHueChangeEffector=legacy(-43), BrushEnableSnap=0)
        recipe = dict(base='round', partner=b, groups=['color'], name='颜色',
                      values=dict(BrushSubColor=58), inputs={
                          HSV[2]: dict(random=dict(enabled=True, floor=-12)),
                          SUB: dict(random=dict(enabled=True, floor=40))})
        first = self.work.preview(recipe)
        self.assertEqual(first['brush']['jitter']['tip'], [-74, -41, 62, 58])
        self.assertTrue(first['brush']['snap'])
        recipe['groups'].append('correction')
        self.assertFalse(self.work.preview(recipe)['brush']['snap'])
        saved = self.work.save(recipe, None)['id']
        fresh = Workshop(self.lib, self.work.material_root)
        restored = fresh.open(saved)['recipe']
        self.assertEqual(fresh.preview(restored)['brush']['jitter'], first['brush']['jitter'])
        for kind in ('sut', 'sutg'):
            fresh.export(restored, kind, selected=['current'], group_name='测试')
            brush, = sut.read_collection(fresh.last_export.read_bytes()).brushes
            for v in (brush.current, brush.initial):
                self.assertEqual(settings(v)['jitter'], first['brush']['jitter'])
                self.assertEqual(v[HSV[0]], legacy(-43))
                self.assertEqual(struct.unpack_from('>i', v[HSV[2]], 24)[0], -12)
                self.assertEqual(struct.unpack_from('>i', v[SUB], 24)[0], 40)
                self.assertEqual(settings(v)['dynamics']['value']['random'], -.12)
                self.assertFalse(settings(v)['snap'])

    def test_inactive_color_controls_do_not_create_lookalike_trials(self):
        base = self.source(BrushChangePatternColor=0, BrushHueChange=43)
        quiet = self.source(BrushChangePatternColor=1, BrushChangeStrokeColor=1,
                            BrushChangeColorTarget=2, BrushHueChangeEffector=legacy(-24))
        with self.assertRaisesRegex(ValueError, '相同'):
            self.work.variations(dict(base=base, partner=quiet))
        vivid = self.source(BrushChangePatternColor=1, BrushHueChange=62)
        trials = self.work.variations(dict(base=base, partner=vivid))
        self.assertEqual(trials['variants'], [dict(groups=['color'], changed=['color'])])

    def test_legacy_and_current_angle_recipes_round_trip(self):
        recipe = dict(base='round', name='方向', values=dict(BrushUseSpray=1),
                      angles=dict(BrushRotationEffector=64, BrushRotationEffectorInSpray=640))
        saved = self.work.save(recipe, None)['id']
        self.assertEqual(self.work.preview(self.work.open(saved)['recipe'])['rotationMode'], 640)
        self.work.export(recipe, 'sut')
        brush = sut.read(self.work.last_export.read_bytes())
        self.assertEqual((brush.current['BrushRotationEffector'], brush.current['BrushRotationEffectorInSpray']),
                         (67, 641))
        recipe.pop('angles')
        recipe['rotationMode'] = 384
        self.assertEqual(self.work.preview(recipe)['rotationMode'], 384)
        recipe['values']['BrushUseSpray'] = 0
        recipe['dualRotationMode'] = 256
        hidden = self.work.preview(recipe)
        self.assertEqual((hidden['rotationMode'], hidden['dualRotationMode']), (0, 0))
        self.work.export(recipe, 'sut')
        off = sut.read(self.work.last_export.read_bytes()).current
        self.assertEqual((off['BrushRotationEffector'], off['DualRotationEffector']), (3, 3))
        self.assertEqual((off['BrushRotationEffectorInSpray'], off['DualRotationEffectorInSpray']), (385, 257))

    def test_subcolor_trials_respect_perceptual_mixing_even_on_dry_brush(self):
        common = dict(BrushUseWaterColor2=0, BrushChangePatternColor=1, BrushSubColor=50)
        dry = self.source(**common)
        perceptual = self.source(**common, BrushColorMixingMode=1, BrushLMSLinearity=3)
        result = self.work.variations(dict(base=dry, partner=perceptual))
        self.assertEqual(result['variants'], [dict(groups=['mix'], changed=['mix'])])


if __name__ == '__main__':
    unittest.main()
