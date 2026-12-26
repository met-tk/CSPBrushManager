"""Read-only CSP input, range and output contracts for the scratchpad."""
import json
from pathlib import Path
import sqlite3
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import stroke


class AreaToolTests(unittest.TestCase):
    def settings(self, src, dst, **kwargs):
        v = dict(NodeInputOp=src, NodeOutputOp=dst, **kwargs)
        params = {'test': dict(v=v, toolType=stroke.tool_type(v), NodeInputOp=src, active=[[], [], [], []])}
        result = stroke.paint_settings(params, 'test')
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        return result

    def test_range_op_disambiguates_identical_inputs(self):
        for op, expected in [(0, 'lassoSelect'), (51, 'shrinkSelect'), (53, 'dustSelect'), (1000, None)]:
            v = dict(NodeInputOp=31, NodeOutputOp=20, NodeRangeOp=op, DustModeForSelect=0,
                     CloseFillReferColorType=8, NodeName='same', NodeIcon=202)
            self.assertEqual(stroke.tool_type(v), expected)
        self.assertEqual(self.settings(31, 20, DustModeForSelect=0)['toolType'], 'dustSelect')
        self.assertEqual(self.settings(31, 20, CloseFillReferColorType=8)['toolType'], 'shrinkSelect')
        magnetic = self.settings(31, 20, SelectUseSnap=1, SelectSnapSize=25, SelectOperationMethod=1)
        self.assertEqual(magnetic['toolType'], 'magneticSelect')
        self.assertEqual(magnetic['lasso'], dict(magnet=True, multiple=True, radius=25, snapOff=0))

    def test_real_join_and_canvas_permissions(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript('''
            CREATE TABLE Node(NodeVariantID,NodeInputOp,NodeOutputOp,NodeRangeOp);
            CREATE TABLE Variant(VariantID,SelectCreateType,FixedShapeKind,LayerMoveTarget,PolylineCurveKind);
        ''')
        rows = [(31, 20, 0, 'lassoSelect'), (31, 20, 51, 'shrinkSelect'), (31, 20, 53, 'dustSelect'),
                (30, 20, 0, 'selection'), (33, 20, 0, 'polySelect'), (10, 20, 0, 'selectionEraser'),
                (50, 20, 0, 'autoSelect'), (31, 31, 0, 'lassoFill'), (50, 50, 0, 'fill'),
                (31, 51, 51, 'encloseFill'), (10, 51, 51, 'fillPen'), (30, 53, 53, 'removeDust'),
                (10, 53, 53, 'dustPen'), (50, 54, 0, 'contourFill'), (33, 33, 0, 'bezier'),
                (40, 40, 0, 'moveLayer'), (34, 42, 0, 'selectLayer'), (40, 40, 0, 'moveGrid'),
                (40, 40, 0, 'moveTone'), (100, 100, 0, 'lightTable'), (110, 110, 0, 'timeline'),
                (31, 20, 99, None)]
        ids = {}
        for i, (src, dst, op, expected) in enumerate(rows):
            ids[i] = dict(id=str(i), kind='other', name='renamed', icon=99)
            db.execute('INSERT INTO Node VALUES(?,?,?,?)', (i, src, dst, op))
            target = {'moveGrid': 2, 'moveTone': 1}.get(expected, 0)
            db.execute('INSERT INTO Variant VALUES(?,2,1,?,3)', (i, target))
        params = stroke.assemble(db, ids, Path('unused'), {})
        for i, (_, _, _, expected) in enumerate(rows):
            with self.subTest(tool=expected):
                self.assertEqual(ids[i].get('toolType'), expected)
                self.assertEqual(ids[i]['kind'], 'other')
                available = expected is not None
                self.assertEqual(bool(ids[i].get('paintable')), available)
                self.assertEqual(str(i) in params, available)
        self.assertEqual(ids[3]['selectShape'], 'ellipse')

    def test_fill_expansion_anti_alias_tolerance_and_reference(self):
        out = self.settings(50, 50, FillContinuousPixel=0, FillUseCloseGap=1, FillCloseGap=1.4,
                            FillCloseGapUnit=2, FillSoakIntoNarrowArea=0, FillColorMargin=9.5,
                            FillUseExpand=1, FillExpandLength=-1.5, FillExpandLengthUnit=2,
                            FillExpandType=0, FillAntiAlias=0, Opacity=0, FillReferMultiLayer=1,
                            FillReferLayerType=1, FillNotReferCurrent=1, FillUseNotStartColor=1,
                            FillNotStartColorRed=0xffffffff)
        self.assertEqual(out['fill'], dict(connected=False, margin=9.5, close=True, gap=14,
                                            narrow=False, expand=True, amount=-15, scaling=0,
                                            antiAlias=False, frame=True, target=7, ignore=[255, 0, 0]))
        self.assertEqual(out['opacity'], 0)
        self.assertEqual(out['reference'], dict(multiple=True, layers=1, excludeCurrent=True, excludePaper=True,
                                                excludeText=False, excludeLocked=False, excludeDraft=True))
        self.assertNotIn('selection', out)
        self.assertNotIn('fill', self.settings(31, 31, FillUseCloseGap=1))

    def test_reference_and_click_selection_exclusions_are_independent(self):
        out = self.settings(50, 20, FillNotReferLocked=1, FillNotReferText=1, FillNotReferPaper=0,
                            FillNotReferDraft=0, FillReferLayerType=3)
        self.assertEqual(out['reference'], dict(multiple=False, layers=3, excludeCurrent=False, excludeText=True,
                                                excludeLocked=True, excludeDraft=False, excludePaper=False))
        self.assertNotIn('pickLayer', out)
        pick = self.settings(34, 42, SelectLayerNotSelectLocked=1, SelectLayerNotSelectDraft=1,
                             SelectLayerNotSelectMonochromeFill=1, FillNotReferText=1)
        self.assertEqual(pick['pickLayer'], dict(excludeText=False, excludeDraft=True,
                                                excludeLocked=True, excludeTone=True))
        self.assertNotIn('reference', pick)

    def test_special_modes_remain_distinct_from_ordinary_erasers(self):
        for src, dst, expected in ((31, 31, 'lassoFill'), (31, 51, 'encloseFill'), (50, 50, 'fill')):
            out = self.settings(src, dst, CompositeMode=27, CloseFillReferColorType=9, Opacity=48)
            self.assertEqual((out['toolType'], out['eraser'], out['opacity']), (expected, True, .48))
        self.assertEqual(self.settings(10, 20, SelectCreateType=2)['selection']['mode'], 2)
        sel = self.settings(30, 20, SelectCreateType=3, FixedShapeKind=1,
                            FixedShapeUseAspect=1, FixedShapeAspectType=1,
                            FixedShapeHeight=2, FixedShapeHeightUnit=2, FixedShapeWidth=3)
        self.assertEqual((sel['selection']['mode'], sel['selectShape']), (3, 'ellipse'))
        self.assertEqual(sel['geometry']['fixedSize'], [3, 20])

    def test_contour_and_malformed_settings(self):
        graph = struct.pack('>III6d', 12, 3, 16, 0, 0, .4, .88, 1, 1)
        out = self.settings(50, 54, ContourFillBlendGraph=graph, ContourFillUseBlack=2, ContourFillUseTrans=1)
        self.assertEqual(out['contour'], dict(black=2, clear=1, curve=[[0, 0], [.4, .88], [1, 1]]))
        out = self.settings(50, 54, FillColorMargin=float('nan'), FillExpandLength=float('inf'),
                            ContourFillBlendGraph=graph[:-1], FillExpandType=17)
        self.assertEqual(out['contour']['curve'], [[0, 0], [1, 1]])
        self.assertEqual((out['fill']['margin'], out['fill']['amount'], out['fill']['scaling']), (10, 0, 2))
        self.assertEqual(self.settings(31, 20, NodeRangeOp=53, DustModeForSelect=2,
                                       DustSize=4)['dust'], dict(mode=2, size=4))


if __name__ == '__main__':
    unittest.main()
