"""Photoshop ABR 6.1, one sampled grayscale tip for registration in CSP.

The interchange file deliberately contains a shape, not a synthetic CSP layer.
CSP owns material registration. For an exact CSP preset use its .sut export
as the tip donor; this also works for hand-registered color materials.
"""
from struct import pack
from uuid import uuid4

import stroke

from .sut import clean_name


def _count(n):
    return pack('>I', n)


def _text(value):
    data = (value + '\0').encode('utf-16be')
    return _count(len(data) // 2) + data


def _id(value):
    raw = value.encode('ascii')
    return _count(0 if len(raw) == 4 else len(raw)) + raw


def _unit(unit, value):
    return b'UntF#' + unit + pack('>d', value)


def _bool(value):
    return b'bool' + bytes([bool(value)])


def _object(kind, entries):
    return _text('') + _id(kind) + _count(len(entries)) + b''.join(
        _id(key) + field for key, field in entries.items())


def _padded(content):
    return _count(len(content)) + content + b'\0' * (-len(content) % 4)


def _variation(mode, minimum, jitter=0):
    return b'Objc' + _object('brVr', {
        'bVTy': b'long' + _count(mode), 'fStp': b'long' + _count(25),
        'jitter': _unit(b'Prc', jitter), 'Mnm ': _unit(b'Prc', minimum),
    })


def _pressure(v, key):
    curve = stroke.pressure_curve(v.get(key))
    return (2, round(curve[0][1] * 100)) if curve else (0, 0)


def write(name, mask, v):
    name = clean_name(name)
    if mask.mode != 'L' or not mask.getbbox() or max(mask.size) > 2048:
        raise ValueError('需要 1 至 2048 px 的灰度笔尖')
    width, height = mask.size
    sample_id = str(uuid4())
    bounds = (0, 0, height, width)
    image = (b'\x24' + sample_id.encode('ascii') + pack('>4hH4iHB', *bounds, 0, *bounds, 8, 0)
             + mask.tobytes())
    samples = _padded(image)
    b = stroke.paint_settings({'tip': dict(v=v, active=[[True], [], [], []], NodeInputOp=10)}, 'tip')
    shape = {
        'Dmtr': _unit(b'Pxl', min(5000, b['size'])),
        'Angl': _unit(b'Ang', -b['rotation']),
        'Rndn': _unit(b'Prc', min(100, b['thickness'] * 100)),
        'Spcn': _unit(b'Prc', max(1, min(1000, b['spacing'] * 100))),
        'Intr': _bool(True), 'flipX': _bool(b['flipX'] == 1), 'flipY': _bool(b['flipY'] == 1),
        'Nm  ': b'TEXT' + _text(name), 'sampledData': b'TEXT' + _text(sample_id),
    }
    size, floor = _pressure(v, 'BrushSizeEffector')
    opacity, flow = _pressure(v, 'BrushOpacityEffector'), _pressure(v, 'BrushFlowEffector')
    settings = {
        'Nm  ': b'TEXT' + _text(name), 'Brsh': b'Objc' + _object('sampledBrush', shape),
        'useTipDynamics': _bool(size or b['followDirection'] or b['rotationRandom']),
        'szVr': _variation(size, floor), 'minimumDiameter': _unit(b'Prc', floor),
        'angleDynamics': _variation(6 if b['followDirection'] else 0, 0, b['rotationRandom'] / 1.8),
        'usePaintDynamics': _bool(opacity[0] or flow[0]),
        'opVr': _variation(*opacity), 'prVr': _variation(*flow),
        'useScatter': _bool(False), 'useTexture': _bool(False), 'useDualBrush': _bool(False),
        'useColorDynamics': _bool(False),
        'toolOptions': b'Objc' + _object('PbTl', {
            'Opct': b'long' + _count(round(100 * b['opacity'])),
            'flow': b'long' + _count(round(100 * b['flow'])),
        }),
    }
    preset = b'Objc' + _object('brushPreset', settings)
    descriptor = _count(16) + _object('null', {'Brsh': b'VlLs' + _count(1) + preset})
    return (pack('>HH', 6, 1) + b'8BIMsamp' + _padded(samples)
            + b'8BIMpatt' + _count(0) + b'8BIMdesc' + _padded(descriptor))
