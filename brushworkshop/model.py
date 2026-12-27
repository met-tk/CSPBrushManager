"""CSP parameter groups. Composition is lossless for unedited native fields."""
from __future__ import annotations

import math
import struct

import stroke
from . import sut
from .schema import TABLES, brush_defaults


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
                       'BrushSharpen', 'BrushAdjustVelocity', 'BrushEnableSnap')) and key != 'BrushInterval':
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
           'BrushMixAlphaEffector', 'BrushBlurEffector', 'DualSizeEffector', 'DualFlowEffector',
           'BrushHueChangeEffector', 'BrushSaturationChangeEffector', 'BrushValueChangeEffector',
           'BrushSubColorEffector',
           'DualThicknessEffector', 'DualIntervalEffector', 'DualTextureDensityEffector',
           'DualSpraySizeEffector', 'DualSprayDensityEffector')
LINE = [[0., 0.], [1., 1.]]
# Only user-editable scalar fields. Never bind arbitrary JSON keys into SQLite.
# Modes 28 and 30 did not produce a distinct ink operation on pen or
# brush sub-tools. Keep unrecognized input values for a lossless export.
INK_MODES = frozenset(range(35)) - {28, 30}

LIMITS = {
    'CompositeMode': (0, 34),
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
    'BrushWaterEdgeRadius': (.1, 20), 'BrushWaterEdgeAlphaPower': (0, 100),
    'BrushHueChange': (-360, 360), 'BrushSaturationChange': (-100, 100), 'BrushValueChange': (-100, 100),
    'BrushStrokeHueChange': (0, 180), 'BrushStrokeSaturationChange': (0, 100),
    'BrushStrokeValueChange': (0, 100), 'BrushStrokeSubColor': (0, 100),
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


# Match the native units on each control. BrushSize and particle size, for
# instance, can use different units, and so can the two tips of a dual brush.
UNITS = ('BrushSizeUnit', 'BrushSpraySizeUnit', 'BrushBlurUnit', 'BrushWaterEdgeRadiusUnit',
         'BrushWaterEdgeBlurUnit', 'BrushInLengthUnit', 'BrushOutLengthUnit', 'DualSizeUnit',
         'DualSpraySizeUnit')
LIMITS.update(dict.fromkeys(UNITS, (0, 2)))
LIMITS.update(dict.fromkeys((
    'BrushSizeSyncViewScale', 'BrushAdjustVelocity', 'FlickerReductionBySpeed', 'FlickerReductionBySpeedType',
    'BrushRevisionBySpeed', 'BrushRevisionByViewScale', 'BrushRevisionBezier',
    'BrushInOutBySpeed', 'BrushSharpenCorner', 'BrushWaterEdgeAfterDrag', 'TextureStressDensity',
    'DualAdjustFlowByInterval', 'DualContinuousPlot', 'DualVerticalThicknes', 'DualTextureReverseDensity',
    'DualTextureStressDensity', 'DualTextureForPlot', 'DualRibbon', 'DualBlendPatternByDarken2',
    'DualUseSpray', 'DualSpraySizeSyncBrushSize',
), (0, 1)))
LIMITS.update({
    'BrushWaterEdgeValuePower': (0, 100), 'BrushWaterEdgeBlur': (0, 200),
    'Stickness': (0, 100), 'BrushInOutType': (0, 2),
    'BrushInLength': (.1, 5000), 'BrushOutLength': (.1, 5000),
    'BrushInRatio': (.1, 100), 'BrushOutRatio': (.1, 100),
    'BrushChangeColorTarget': (0, 2), 'DualAntiAlias': (0, 3),
    'DualRotationRandomScale': (0, 100), 'DualRotationInSpray': (-360, 360),
    'DualRotationRandomInSpray': (0, 100), 'DualPatternOrderType': (0, 5),
    'DualPatternReverseHorizontal': (0, 3), 'DualPatternReverseVertical': (0, 3),
    'DualTextureDensity': (0, 100), 'DualTextureScale': (1, 10000),
    'DualTextureRotate': (-360, 360), 'DualTextureBrightness': (-100, 100),
    'DualTextureContrast': (-100, 100), 'DualTextureCompositeMode': (0, 9),
    'DualSpraySize': (.1, 10000), 'DualSprayDensity': (1, 100), 'DualSprayBias': (-100, 100),
})

def _numeric(value, low, high, integer=False):
    if (type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value)
            or (integer and value != int(value))):
        raise ValueError('笔刷参数超出范围')
    return int(value) if integer else value


DYNAMIC_SOURCES = ('tilt', 'velocity', 'random')
INVERTED = [[0., 1.], [1., 0.]]
_COLOR_DEFAULTS = {key: value for key, value in brush_defaults().items()
                   if key in stroke.HSV_EFFECTORS or key == 'BrushSubColorEffector'}


def _effect(v, channel):
    """An edit on an older source must keep the other native color defaults."""
    blob = v.get(channel)
    return _COLOR_DEFAULTS.get(channel) if blob is None else blob


def dynamic_info(blob, channel=None):
    """Raw controls for the editor, independent of the live input device."""
    parts = stroke.effector_parts(blob) if blob else [None] * 3
    flags = stroke.flags(blob)
    result = {}
    for i, key in enumerate(DYNAMIC_SOURCES, 1):
        if key == 'random':
            value = stroke.random_floor(blob, channel) if blob else 0
        else:
            value = stroke.u(blob, 12 + 4 * i) if blob else (100 if i == 1 else 0)
        setting = dict(enabled=bool(flags & (16 << i)), floor=min(100, value))
        if key == 'random' and channel in stroke.HSV_EFFECTORS:
            setting['min'] = -100
        if i < 3:
            setting['points'] = parts[i] or INVERTED
        if key == 'velocity':
            setting['speed'] = stroke.u(blob, 40) if blob else 500
        result[key] = setting
    return result


def _graph(points):
    if not isinstance(points, list) or not 2 <= len(points) <= 16:
        raise ValueError('动态曲线需要 2 至 16 个控制点')
    parts = [struct.pack('>III', 12, len(points), 16)]
    for pair in points:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError('动态曲线点无效')
        parts.append(struct.pack('>dd', *(_numeric(k, 0, 1) for k in pair)))
    data = b''.join(parts)
    if not stroke.decode_curve(data):
        raise ValueError('曲线须覆盖 0 至 100%，横坐标须递增')
    return data


def dynamic_edit(old, key, edit, *, channel=None):
    """Only upgrade the legacy header when a velocity graph is actually set."""
    if key not in DYNAMIC_SOURCES or not isinstance(edit, dict) or type(edit.get('enabled')) is not bool:
        raise ValueError('动态输入无效')
    if not set(edit) <= {'enabled', 'floor', 'speed', 'points'}:
        raise ValueError('无法识别动态输入参数')
    if not old:
        old = struct.pack('>12I', 48, 240, 0, 0, 100, 0, 0, 0, 0, 0, 500, 0)
    stroke.effector_parts(old)
    n = stroke.u(old, 0)
    header = bytearray(old[:n])
    payload = old[n:]
    index = DYNAMIC_SOURCES.index(key) + 1
    bit = 16 << index
    flags = stroke.flags(old)
    struct.pack_into('>I', header, 8, flags | bit if edit['enabled'] else flags & ~bit)
    if 'floor' in edit:
        minimum = -100 if key == 'random' and channel in stroke.HSV_EFFECTORS else 0
        struct.pack_into('>i', header, 12 + 4 * index, _numeric(edit['floor'], minimum, 100, True))
    if 'speed' in edit:
        if key != 'velocity':
            raise ValueError('仅速度通道支持速度设置')
        struct.pack_into('>I', header, 40, _numeric(edit['speed'], 100, 1000, True))
    if 'points' in edit:
        if key == 'random':
            raise ValueError('随机变化不使用曲线')
        data = _graph(edit['points'])
        if key == 'velocity' and n == 44:
            header.extend(b'\0' * 4)
            struct.pack_into('>I', header, 0, 48)
        pos = 36 if key == 'tilt' else 44
        start = stroke.u(header, 32) + (stroke.u(header, 36) if key == 'velocity' else 0)
        end = start + stroke.u(header, pos)
        struct.pack_into('>I', header, pos, len(data))
        payload = payload[:start] + data + payload[end:]
    return bytes(header) + payload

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
        data = _graph(edit['points'])
        struct.pack_into('>I', header, 32, len(data))
    return bytes(header) + data + old[start + length:]


def blank():
    node = dict(NodeName='圆形笔尖', NodeInputOp=10, NodeOutputOp=10, NodeRangeOp=0, NodeIcon=112)
    v = brush_defaults()
    v['BrushSizeEffector'] = pressure_edit(v['BrushSizeEffector'], dict(enabled=True, points=LINE))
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


def edit_taper(blob, overrides):
    if not isinstance(overrides, dict):
        raise ValueError('起收笔设置无效')
    fields = stroke.taper_fields(blob)
    if not fields:
        if blob:
            raise ValueError('无法编辑此版本的起收笔设置')
        blob = brush_defaults()['BrushInOutTarget']
        fields = stroke.taper_fields(blob)
    data = bytearray(blob)
    for key, edit in overrides.items():
        if (key not in fields or not isinstance(edit, dict) or
                type(edit.get('enabled')) is not bool or not set(edit) <= {'enabled', 'floor'}):
            raise ValueError('起收笔目标无效')
        pos, _, old = fields[key]
        floor = _numeric(edit.get('floor', old), 0, 100, True)
        struct.pack_into('>2I', data, pos + 4, int(edit['enabled']), floor)
    return bytes(data)


def _angle(v, prefix):
    return prefix + ('RotationEffectorInSpray' if v.get(prefix + 'UseSpray') else 'RotationEffector')


_ANGLES = frozenset(prefix + 'RotationEffector' + suffix
                    for prefix in ('Brush', 'Dual') for suffix in ('', 'InSpray'))
_ROTATIONS = (0, 16, 32, 64, 128, 144, 160, 192)
_SPRAY_ROTATIONS = _ROTATIONS + (256, 384, 512, 640)


def _set_angle(v, key, mode):
    particles = key.endswith('InSpray')
    if key not in _ANGLES or type(mode) is not int or mode not in (
            _SPRAY_ROTATIONS if particles else _ROTATIONS):
        raise ValueError('笔尖旋转方式无效')
    # Low capability bits, e.g. 1 vs 3, belong to the native channel.
    old = v.get(key)
    if old is None:
        old = 1 if particles else 3
    v[key] = (old & ~1008) | mode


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
        if (key not in LIMITS or (key in UNITS and val not in (0, 2)) or
                (key == 'CompositeMode' and (type(val) is not int or val not in INK_MODES))):
            raise ValueError('不支持的笔刷设置')
        v[key] = _numeric(val, *LIMITS[key], TABLES['Variant'][key] == 'INTEGER')
    if 'BrushUseWaterColor2' in controls:
        v['BrushUseWaterColor'] = v['BrushUseWaterColor2']
    if 'BrushPatternOrderType2' in controls:
        v['BrushPatternOrderType'] = min(v['BrushPatternOrderType2'], 3)
    if 'DualBlendPatternByDarken2' in controls:
        v['DualBlendPatternByDarken'] = v['DualBlendPatternByDarken2']
    if 'taper' in recipe and recipe['taper'] != {}:
        v['BrushInOutTarget'] = edit_taper(v.get('BrushInOutTarget'), recipe['taper'])
    for prefix, field in [('Brush', 'rotationMode'), ('Dual', 'dualRotationMode')]:
        if field not in recipe:
            continue
        mode = recipe[field]
        # A 1.11 recipe could retain the last particle mode after switching
        # spray off. Such an angle cannot describe the regular brush tip.
        key = (prefix + 'RotationEffectorInSpray' if mode in (256, 384, 512, 640)
               else _angle(v, prefix))
        _set_angle(v, key, mode)
    angles = recipe.get('angles', {})
    if not isinstance(angles, dict):
        raise ValueError('笔尖旋转方式无效')
    for key, mode in angles.items():
        _set_angle(v, key, mode)
    for key, edit in curves.items():
        if key not in EFFECTS:
            raise ValueError('不支持的压感通道')
        v[key] = pressure_edit(_effect(v, key), edit)
    inputs = recipe.get('inputs', {})
    if not isinstance(inputs, dict):
        raise ValueError('动态设置无效')
    for channel, edits in inputs.items():
        if channel not in EFFECTS or not isinstance(edits, dict):
            raise ValueError('不支持的动态通道')
        for key, edit in edits.items():
            v[channel] = dynamic_edit(_effect(v, channel), key, edit, channel=channel)
    return v


def panel(v):
    values = {k: v[k] for k in LIMITS if v.get(k) is not None}
    values.setdefault('BrushPatternOrderType2', v.get('BrushPatternOrderType') or 0)
    values.setdefault('BrushUseWaterColor2', v.get('BrushUseWaterColor') or 0)
    values.setdefault('DualBlendPatternByDarken2', v.get('DualBlendPatternByDarken') or 0)
    values.setdefault('BrushChangeColorTarget', 1)
    values.setdefault('BrushBlurLinkSize', 1)  # Legacy fields only specified a fixed width.
    targets = stroke.taper_fields(v.get('BrushInOutTarget') or brush_defaults()['BrushInOutTarget'])
    return dict(values=values, rotationMode=(v.get(_angle(v, 'Brush')) or 0) & 1008,
                dualRotationMode=(v.get(_angle(v, 'Dual')) or 0) & 1008,
                angleModes={k: (v.get(k) or 0) & 1008 for k in sorted(_ANGLES)},
                taper={name: dict(enabled=enabled, floor=floor)
                       for name, (_, enabled, floor) in targets.items()},
                curves={k: pressure_info(_effect(v, k)) for k in EFFECTS},
                inputs={k: dynamic_info(_effect(v, k), k) for k in EFFECTS})
