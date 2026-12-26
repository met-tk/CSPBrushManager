"""Canvas-only sub-tools are decoded from the variant, not localized names."""
import json
import math
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stroke


class DrawingToolTests(unittest.TestCase):
    def test_light_table_and_timeline_settings(self):
        self.assertEqual(self.settings(110, 110)['timeline'], dict(forward=True, rightNext=True))
        t = self.settings(110, 110, TimeLineNext=0, TimeLineDragType=0)
        self.assertEqual(t['timeline'], dict(forward=False, rightNext=False))
        t = self.settings(100, 100, LightTableClickOperation=1, LightTableDragOperation=1,
                          LightTableTouchOperation=99)
        self.assertEqual(t['light'], dict(rotate=True, pivot=True, touch=2))
        self.assertNotIn('timeline', t)
        self.assertNotIn('light', self.settings(10, 10))

    def test_vector_variants_and_vector_eraser(self):
        cases = [(80,80,'control'), (10,81,'simplify'), (82,82,'pinch'), (10,83,'width'),
                 (84,84,'redrawWidth'), (85,85,'redraw')]
        for src, dst, mode in cases:
            self.assertEqual(self.settings(src,dst)['vector']['mode'],mode)
        self.assertEqual(self.settings(10,81,VectorUseConnect=1)['vector']['mode'],'connect')
        self.assertEqual(self.settings(10,83,LineWidthAddValue=1.4,LineWidthAddValueUnit=2)['vector']['widths'][0],14)
        self.assertEqual(self.settings(12,12,BrushUseVectorEraser=1,BrushVectorEraserType=1)['eraseVector'],1)
        self.assertEqual(self.settings(12,12,BrushUseVectorEraser=0,BrushVectorEraserType=1)['eraseVector'],0)

    def test_ruler_kinds_scopes_and_snap_flags(self):
        for src, kind in [(10,'pen'), (30,'figure'), (32,'line'), (33,'curve'), (92,'perspective'), (93,'symmetry')]:
            settings = self.settings(src, 90 if src < 90 else src, RulerCurrentLayer=1,
                                     SymmetryRulerLineNumber=99, SymmetryRulerLineSymmetry=0)
            self.assertEqual(settings['ruler']['kind'], kind)
            self.assertTrue(settings['ruler']['local'])
            self.assertEqual(settings['ruler']['number'], 16)
            self.assertFalse(settings['ruler']['reflect'])
        self.assertEqual(self.settings(91,91,SpecialRulerKind=4)['ruler']['kind'], 'guide')
        self.assertTrue(self.settings(50,20,EnableSnapSymmetry=1)['snapSymmetry'])
        self.assertFalse(self.settings(10,10,BrushEnableSnap=0)['snap'])

    def test_text_is_bounded_and_never_exports_fonts_as_paths(self):
        p = self.settings(70, 70, TextFontName='Iwata Antic Std B', TextFontSize=30,
                          TextLayoutCircularEnabled=1, TextLayoutCircularRadius=50, TextVertical=1)
        self.assertEqual(p['text']['font'], 'Iwata Antic Std B')
        self.assertEqual(p['size'], 40)
        self.assertTrue(p['text']['vertical'] and p['text']['circular'])
        self.assertEqual(p['text']['radius'], 50)
        for name in ['C:/fonts/font.ttc', '<style>', None, b'blob', 'x'*1025]:
            p = self.settings(70, 70, TextFontName=name, TextFontSize=math.nan)
            self.assertEqual(p['text']['font'], '')
            self.assertLess(p['size'], 300)

    def settings(self, src, dst, **kwargs):
        v = dict(NodeInputOp=src, NodeOutputOp=dst, **kwargs)
        args = dict(v=v, toolType=stroke.tool_type(v), NodeInputOp=src, active=[[], [], [], []])
        result = stroke.paint_settings({'x': args}, 'x')
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        return result

    def test_comic_inputs_keep_shared_output_types(self):
        for dst, expected in [(60, 'frame'), (61, 'balloon')]:
            for src, variant in [(10, 'pen'), (30, 'figure'), (33, 'path')]:
                p = self.settings(src, dst, FixedShapeKind=1, ShapeStrokeAndFillType=2,
                                  PolylineCurveKind=1, ShapeStartCenter=1, BalloonFillOpacity=55)
                self.assertEqual(p['toolType'], expected)
                self.assertEqual(p['input'], variant)
                self.assertEqual(p['selectShape'], 'ellipse')
                self.assertTrue(p['geometry']['center'])
                if src == 33:
                    self.assertTrue(p['poly']['close'])
                if dst == 61:
                    self.assertEqual(p['balloon']['opacity'], .55)
        p = self.settings(30, 61, ShapeLineColorType=2, ShapeLineColorRed=0xffffffff,
                          ShapeLineColorGreen=0x80000000, ShapeLineColorBlue=0)
        self.assertEqual(p['colors'], dict(line='#ff8000', fill='sub'))

    def test_tails_frames_and_gutters(self):
        p = self.settings(62, 62, BalloonTailWidth=1.2, BalloonTailWidthUnit=2, BalloonTailType=1)
        self.assertEqual(p['tail']['width'], 12)
        self.assertTrue(p['tail']['round'])
        p = self.settings(63, 63, CutFrameHorizontalGap=8, CutFrameVerticalGap=12, CutFrameCutFolderType=2)
        self.assertEqual(p['divider'], dict(gapX=8, gapY=12, separate=False))
        p = self.settings(30, 60, ComicFrameDrawLine=0, ComicFrameMakeFillLayer=0, ComicFrameInsertType=1)
        self.assertEqual(p['frame'], dict(stroke=False, fill=False, add=True))

    def test_stream_settings_and_sane_bounds(self):
        p = self.settings(30, 64, StreamBrushSize=1.3, StreamBrushSizeUnit=2,
                          StreamLineLength=30, StreamLineLengthUnit=2, StreamUseLineLengthDisturb=1,
                          StreamLineLengthDisturb=50, ConcentrateStreamIntervalType=0,
                          ConcentrateStreamIntervalAngle=9, BrushUseIn=1, BrushInRatio=75,
                          StreamUseGroup=1, StreamGroupSize=8)
        self.assertEqual(p['size'], 13)
        s = p['stream']
        self.assertEqual((s['length'], s['lengthVar'], s['group'], s['taperIn']), (300, .5, 8, .75))
        self.assertTrue(s['angular'])
        self.assertEqual(s['degrees'], 9)
        p = self.settings(33, 65, PolylineCurveKindWithoutCubic=1, ParallelStreamLineAngle=90,
                          ParallelStreamMaxLineNumber=10**9, ParallelStreamInterval=-5,
                          StreamBrushSize=math.nan, StreamLineLength=math.inf)
        self.assertEqual(p['poly']['kind'], 1)
        self.assertEqual(p['size'], 3)
        self.assertEqual(p['stream']['limit'], 4096)
        self.assertGreater(p['stream']['interval'], 0)
        self.assertEqual(p['stream']['angle'], 90)

    def test_no_material_resolution_or_write_permissions_for_geometry(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE Node (NodeVariantID, NodeInputOp, NodeOutputOp);
            CREATE TABLE Variant (VariantID, BrushSize, BrushSizeUnit, AntiAlias,
                                  BrushUsePatternImage, BrushPatternImageArray);
        """)
        ids = {}
        for src, dst in [(45, 45), (62, 62), (63, 63), (30, 64), (33, 65)]:
            ids[dst] = dict(id=str(dst), kind='other')
            db.execute('INSERT INTO Node VALUES (?,?,?)', (dst,src,dst))
            db.execute('INSERT INTO Variant VALUES (?,12,0,2,1,?)', (dst,b'never material'))
        args = stroke.assemble(db, ids, Path('unused'), {})
        for op, item in ids.items():
            self.assertEqual(item['kind'], 'other')
            self.assertTrue(item['paintable'])
            self.assertNotIn('refs', item)
            self.assertNotIn('style', item)
            self.assertEqual(stroke.paint_settings(args, str(op))['tips'], 0)


if __name__ == '__main__':
    unittest.main()
