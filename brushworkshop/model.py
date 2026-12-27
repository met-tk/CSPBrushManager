"""CSP parameter groups. Composition is lossless for unedited native fields."""
from __future__ import annotations

import math
import struct

import stroke
from . import sut
from .schema import TABLES


# Groups partition fields rather than interpolating opaque CSP effectors.
def _group(key):
    if key.startswith('Dual') or key in ('UseDualBrush', 'ChangeRGBByDual', 'SyncDualBrushSize'):
        return 'dual'
    if key.startswith('Texture'):
        return 'texture'
    if key.startswith(('BrushSpray', 'BrushUseSpray')) or key.endswith('InSpray'):
        return 'spray'
    if key in ('BrushSizeEffector', 'BrushOpacityEffector', 'BrushFlowEffector',
               'BrushThicknessEffector', 'BrushIntervalEffector'):
        return 'pressure'
    if key.startswith(('BrushMix', 'BrushUseWaterColor', 'BrushWaterColor', 'BrushBlur',
                       'BrushColorMixing', 'BrushLMS', 'BrushWaterEdge', 'BrushUseWaterEdge')):
        return 'mix'
    if key.startswith(('BrushChange', 'BrushStroke', 'BrushHue', 'BrushSaturation',
                       'BrushValue', 'BrushSubColor')):
        return 'color'
    if key.startswith(('BrushRevision', 'BrushUseRevision', 'Flicker', 'Stickness',
                       'BrushIn', 'BrushOut', 'BrushUseIn', 'BrushUseOut',
                       'BrushSharpen', 'BrushAdjustVelocity')) and key != 'BrushInterval':
        return 'correction'
    if key in ('BrushInterval', 'BrushAutoIntervalType', 'BrushAdjustFlowByInterval',
               'BrushContinuousPlot', 'BrushRibbon', 'BrushBlendPatternByDarken') or key.startswith('BrushPatternOrder'):
        return 'stroke'
    if key.startswith(('BrushPattern', 'BrushThickness', 'BrushVertical', 'BrushRotation',
                       'BrushUsePattern', 'BrushHardness')):
        return 'tip'
    if key.startswith('BrushSize') or key in ('BrushAtLeast1Pixel', 'AntiAlias', 'BrushQuality'):
        return 'size'
    if key in ('Opacity', 'CompositeMode', 'BrushFlow'):
        return 'ink'
    return None


GROUPS = {key: group for key in TABLES['Variant'] if (group := _group(key))}
NAMES = frozenset(GROUPS.values())
EFFECTS = ('BrushSizeEffector', 'BrushOpacityEffector', 'BrushFlowEffector',
           'BrushThicknessEffector', 'BrushIntervalEffector', 'TextureDensityEffector',
           'BrushSpraySizeEffector', 'BrushSprayDensityEffector', 'BrushMixColorEffector',
           'BrushMixAlphaEffector', 'BrushBlurEffector', 'DualSizeEffector', 'DualFlowEffector')
LINE = [[0., 0.], [1., 1.]]
# Only user-editable scalar fields. Never bind arbitrary JSON keys into SQLite.
LIMITS = {
    'BrushSize': (.1, 10000), 'BrushSizeUnit': (0, 2), 'AntiAlias': (0, 3),
    'Opacity': (0, 100), 'BrushFlow': (0, 100), 'BrushHardness': (1, 100),
    'BrushInterval': (.1, 2000), 'BrushAutoIntervalType': (0, 3),
    'BrushThickness': (1, 1000), 'BrushRotation': (-360, 360),
    'BrushRotationInSpray': (-360, 360), 'BrushRotationRandomScale': (0, 100),
    'BrushRotationRandomInSpray': (0, 100), 'BrushPatternOrderType2': (0, 5),
    'BrushPatternReverseHorizontal': (0, 3), 'BrushPatternReverseVertical': (0, 3),
    'BrushSpraySize': (.1, 10000), 'BrushSprayDensity': (1, 100), 'BrushSprayBias': (-100, 100),
    'TextureScale2': (1, 10000), 'TextureDensity': (0, 100), 'TextureRotate': (-360, 360),
    'TextureContrast': (-100, 100), 'TextureBrightness': (-100, 100), 'TextureCompositeMode': (0, 9),
    'BrushWaterColor': (0, 2), 'BrushMixColor': (0, 100), 'BrushMixAlpha': (0, 100),
    'BrushMixColorExtension': (0, 100), 'BrushBlur': (0, 200), 'BrushLMSLinearity': (0, 4),
    'BrushWaterEdgeRadius': (.1, 10), 'BrushWaterEdgeAlphaPower': (0, 100),
    'BrushHueChange': (0, 100), 'BrushSaturationChange': (0, 100), 'BrushValueChange': (0, 100),
    'BrushSubColor': (0, 100), 'FlickerReduction': (0, 100), 'BrushRevision': (0, 100),
    'DualSize': (.1, 10000), 'DualBrushCompositeMode': (0, 12), 'DualFlow': (0, 100),
    'DualThickness': (1, 1000), 'DualRotation': (-360, 360), 'DualInterval': (.1, 2000),
    'DualAutoIntervalType': (0, 3), 'DualHardness': (1, 100),
}
LIMITS.update(dict.fromkeys((
    'BrushVerticalThicknes', 'BrushAdjustFlowByInterval', 'BrushContinuousPlot',
    'BrushAtLeast1Pixel', 'BrushUseSpray', 'BrushSpraySizeSyncBrushSize', 'BrushRibbon',
    'BrushBlendPatternByDarken', 'BrushUseWaterColor2', 'BrushColorMixingMode',
    'BrushBlurLinkSize', 'BrushUseWaterEdge', 'BrushChangePatternColor', 'BrushChangeStrokeColor',
    'BrushUseRevision', 'BrushUseIn', 'BrushUseOut', 'BrushEnableSnap', 'TextureReverseDensity',
    'TextureForPlot', 'UseDualBrush', 'SyncDualBrushSize', 'ChangeRGBByDual',
), (0, 1)))


def _numeric(value, low, high, integer=False):
    if (type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value)
            or (integer and value != int(value))):
        raise ValueError('笔刷参数超出范围')
    return int(value) if integer else value


def pressure_info(blob):
    if not blob or len(blob) < 44:
        return dict(enabled=False, floor=0, points=LINE)
    start, size = stroke.u(blob, 0), stroke.u(blob, 32)
    points = stroke.decode_curve(blob[start:start + size]) if size else None
    return dict(enabled=bool(stroke.flags(blob) & 16), floor=min(100, stroke.u(blob, 12)),
                points=points or LINE)


def pressure_edit(old, edit):
    """Replace only the pressure channel, retaining tilt, speed and random data."""
    if not isinstance(edit, dict) or type(edit.get('enabled')) is not bool:
        raise ValueError('压感曲线设置无效')
    if not old:
        old = struct.pack('>12I', 48, 0x1f0, 0, 0, 100, 0, 0, 0, 0, 0, 150, 0)
    if len(old) < 44:
        raise ValueError('原笔刷的动态参数不完整')
    start, length = stroke.u(old, 0), stroke.u(old, 32)
    if start not in (44, 48) or start + length > len(old):
        raise ValueError('暂不支持编辑该版本的动态参数')
    header = bytearray(old[:start])
    flags = stroke.flags(old)
    struct.pack_into('>I', header, 8, flags | 16 if edit['enabled'] else flags & ~16)
    if 'floor' in edit:
        struct.pack_into('>I', header, 12, _numeric(edit['floor'], 0, 100, True))
    data = old[start:start + length]
    if 'points' in edit:
        points = edit['points']
        if not isinstance(points, list) or not 2 <= len(points) <= 256:
            raise ValueError('压感曲线点数无效')
        parts = [struct.pack('>III', 12, len(points), 16)]
        for pair in points:
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError('压感曲线点无效')
            parts.append(struct.pack('>dd', *(_numeric(k, 0, 1) for k in pair)))
        data = b''.join(parts)
        if not stroke.decode_curve(data):
            raise ValueError('曲线须覆盖 0 至 100%，横坐标须递增')
        struct.pack_into('>I', header, 32, len(data))
    return bytes(header) + data + old[start + length:]


def blank():
    node = dict(NodeName='圆形笔尖', NodeInputOp=10, NodeOutputOp=10, NodeRangeOp=0, NodeIcon=112)
    v = dict(BrushSize=32., BrushSizeUnit=0, AntiAlias=2, Opacity=100, CompositeMode=0,
             BrushFlow=100, BrushHardness=100, BrushAutoIntervalType=2, BrushInterval=10.,
             BrushAdjustFlowByInterval=0, BrushUsePatternImage=0, BrushPatternNameVersion=1,
             BrushThickness=100, BrushRotation=0., BrushRotationEffector=3, BrushRotationRandomScale=100,
             BrushRotationEffectorInSpray=3, BrushRotationRandomInSpray=100, BrushUseSpray=0,
             BrushSpraySize=6., BrushSpraySizeUnit=0, BrushSprayDensity=5, BrushSprayBias=0,
             BrushEnableSnap=1, TextureScale2=100., TextureDensity=50, BrushUseWaterColor2=0,
             BrushMixColor=50, BrushMixAlpha=50, BrushMixColorExtension=10, BrushBlur=5.,
             BrushRevision=10, BrushWaterEdgeRadius=3., BrushWaterEdgeAlphaPower=20,
             UseDualBrush=0, DualBrushCompositeMode=1, DualSize=30., DualFlow=100,
             DualHardness=100, DualThickness=100, DualInterval=10., DualAutoIntervalType=2,
             DualAntiAlias=2, DualRotationEffector=3, DualRotationRandomScale=100,
             BrushSizeEffector=pressure_edit(None, dict(enabled=True, points=LINE)))
    return sut.Source(node, v, v.copy())


def _secondary(v, donor):
    # Copy a primary brush to CSP's independent Dual fields, including all
    # associated blobs. Some fields use a different generation in each channel.
    for key in TABLES['Variant']:
        if not key.startswith('Dual') or key == 'DualBrushCompositeMode':
            continue
        part = key[4:]
        primary = {
            'AntiAlias': 'AntiAlias', 'PatternOrderType': 'BrushPatternOrderType2',
            'TextureScale': 'TextureScale2', 'BlendPatternByDarken2': 'BrushBlendPatternByDarken',
        }.get(part, part if part.startswith('Texture') else 'Brush' + part)
        v[key] = donor.get(primary)
        if v[key] is None and key == 'DualPatternOrderType':
            v[key] = donor.get('BrushPatternOrderType', 0)
    v['UseDualBrush'] = 1
    if v.get('DualBrushCompositeMode') is None:
        v['DualBrushCompositeMode'] = 1


def compose(a, b, recipe):
    """A fresh settings dictionary. Both donors and the source .todb stay immutable."""
    if not isinstance(recipe, dict):
        raise ValueError('配方无效')
    initial = recipe.get('initial', False)
    groups = recipe.get('groups', [])
    combo = recipe.get('combine', 'groups')
    tip = recipe.get('tip', 'source')
    if (type(initial) is not bool or not isinstance(groups, list) or len(groups) > len(NAMES)
            or any(not isinstance(x, str) or x not in NAMES for x in groups)
            or combo not in ('groups', 'dual', 'tips') or tip not in ('source', 'round', 'custom')):
        raise ValueError('笔刷来源或杂交分组无效')
    v = a.variant(initial).copy()
    if groups or combo != 'groups':
        if not b:
            raise ValueError('请选择第二支笔刷')
        for key, group in GROUPS.items():
            if group in groups:
                v[key] = b.current.get(key)
        if combo == 'dual':
            _secondary(v, b.current)
        if combo == 'tips':
            records = []
            for source in (a.variant(initial), b.current):
                items = sut.refs(source.get('BrushPatternImageArray')) if source.get('BrushUsePatternImage') else []
                if not items:
                    raise ValueError('合并笔尖需要两支都有图像笔尖的画笔')
                records.extend(items)
            if len(records) > sut.MAX_ASSETS:
                raise ValueError('合并后的笔尖数量过多')
            v.update(BrushUsePatternImage=1, BrushPatternImageArray=sut.encode_refs(records))
    if tip != 'source':
        v.update(BrushUsePatternImage=0, BrushPatternImageArray=None)
        if tip == 'round':
            v['BrushRibbon'] = 0
    if recipe.get('noTexture') is True:
        v['TextureImage'] = None
    controls, curves = recipe.get('values', {}), recipe.get('curves', {})
    if not isinstance(controls, dict) or not isinstance(curves, dict):
        raise ValueError('参数设置无效')
    for key, val in controls.items():
        if key not in LIMITS or (key == 'BrushSizeUnit' and val not in (0, 2)):
            raise ValueError('不支持的笔刷设置')
        v[key] = _numeric(val, *LIMITS[key], TABLES['Variant'][key] == 'INTEGER')
    if 'BrushUseWaterColor2' in controls:
        v['BrushUseWaterColor'] = v['BrushUseWaterColor2']
    if 'BrushPatternOrderType2' in controls:
        v['BrushPatternOrderType'] = min(v['BrushPatternOrderType2'], 3)
    if 'rotationMode' in recipe:
        mode = recipe['rotationMode']
        if type(mode) is not int or mode not in (0, 64, 128, 192):
            raise ValueError('笔尖旋转方式无效')
        key = 'BrushRotationEffectorInSpray' if v.get('BrushUseSpray') else 'BrushRotationEffector'
        v[key] = ((v.get(key) or 3) & 15) | mode
    for key, edit in curves.items():
        if key not in EFFECTS:
            raise ValueError('不支持的压感通道')
        v[key] = pressure_edit(v.get(key), edit)
    return v


def panel(v):
    values = {k: v[k] for k in LIMITS if v.get(k) is not None}
    values.setdefault('BrushPatternOrderType2', v.get('BrushPatternOrderType') or 0)
    values.setdefault('BrushUseWaterColor2', v.get('BrushUseWaterColor') or 0)
    angle = 'BrushRotationEffectorInSpray' if v.get('BrushUseSpray') else 'BrushRotationEffector'
    return dict(values=values, rotationMode=(v.get(angle) or 0) & 192,
                curves={k: pressure_info(v.get(k)) for k in EFFECTS})
