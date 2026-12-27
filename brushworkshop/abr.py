"""Bounded Photoshop ABR import and ABR 6.1 sampled brush export for CSP.

The interchange file deliberately contains a shape, not a synthetic CSP layer.
CSP owns material registration. For an exact CSP preset use its .sut export
as the tip donor; this also works for hand-registered color materials.
"""
import math
from struct import pack, unpack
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


# Limited interchange reader. Work on bounded in-memory slices. A malformed
# pixel stream is fatal. An unfamiliar optional descriptor can be omitted while
# the original sampled shape remains usable.
class _Reader:
    def __init__(self, data):
        self.data = memoryview(data)
        self.pos = 0
        self.items = 0

    def __len__(self):
        return len(self.data) - self.pos

    def get(self, count):
        if not 0 <= count <= len(self):
            raise ValueError('ABR 数据不完整')
        self.pos += count
        return self.data[self.pos - count:self.pos]

    def num(self, width=4, signed=False):
        return int.from_bytes(self.get(width), 'big', signed=signed)

    def block(self):
        length = self.num()
        out = _Reader(self.get(length))
        if len(self):
            self.get(-length % 4)
        return out

    def text(self):
        count = self.num()
        if count > 32768:
            raise ValueError('ABR 文本过长')
        return bytes(self.get(count * 2)).decode('utf-16be').rstrip('\0')

    def code(self):
        size = self.num() or 4
        if size > 256:
            raise ValueError('ABR 字段名过长')
        return bytes(self.get(size)).decode('ascii')

    def count(self):
        n = self.num()
        self.items += n
        if self.items > 50000:
            raise ValueError('ABR 参数数量过多')
        return n

    def descriptor(self, depth=0):
        self.text()
        obj = {'class': self.code()}
        for _ in range(self.count()):
            key = self.code()
            obj[key] = self.value(depth + 1)
        return obj

    def value(self, depth):
        if depth > 16:
            raise ValueError('ABR 参数嵌套过深')
        kind = bytes(self.get(4))
        if kind in (b'Objc', b'GlbO'):
            return self.descriptor(depth)
        if kind == b'VlLs':
            return [self.value(depth + 1) for _ in range(self.count())]
        if kind in (b'doub', b'UntF'):
            if kind == b'UntF':
                self.get(4)
            return unpack('>d', self.get(8))[0]
        if kind == b'TEXT':
            return self.text()
        if kind == b'enum':
            self.code()
            return self.code()
        if kind in (b'long', b'comp'):
            return self.num(4 if kind == b'long' else 8, signed=True)
        if kind == b'bool':
            return bool(self.num(1))
        if kind in (b'tdta', b'alis', b'Pth '):
            self.get(self.num())
            return None
        if kind in (b'type', b'GlbC'):
            self.text()
            return self.code()
        raise ValueError('不支持的 ABR 描述符')


def _packbits(data, width):
    scan = _Reader(data)
    result = bytearray()
    while scan:
        n = scan.num(1)
        if n < 128:
            result.extend(scan.get(n + 1))
        elif n > 128:
            result.extend(bytes(scan.get(1)) * (257 - n))
        if len(result) > width:
            raise ValueError('ABR 压缩行过长')
    if len(result) != width:
        raise ValueError('ABR 压缩行不完整')
    return result


def _sample(entry, sub, budget):
    uid = bytes(entry.get(entry.num(1))).decode('ascii').rstrip('\0')
    entry.get(10 if sub == 1 else 264)
    top, left, bottom, right, depth, compression = unpack('>4iHB', entry.get(19))
    w, h = right - left, bottom - top
    if not (1 <= w <= 8192 and 1 <= h <= 8192 and depth in (8, 16)):
        raise ValueError('ABR 笔尖尺寸或位深不受支持')
    row = w * (depth // 8)
    if row * h > min(32 * 1024**2, budget):
        raise ValueError('ABR 笔尖解压后过大')
    if compression == 0:
        pixels = entry.get(row * h)
    elif compression == 1:
        sizes = [entry.num(2) for _ in range(h)]
        pixels = b''.join(_packbits(entry.get(n), row) for n in sizes)
    else:
        raise ValueError('无法解码这种 ABR 压缩方式')
    mask = stroke.Image.frombytes('L', (w, h), bytes(pixels[::depth // 8]))
    if not mask.getbbox():
        raise ValueError('ABR 笔尖为空')
    if max(mask.size) > 1024:
        mask.thumbnail((1024, 1024), stroke.Image.Resampling.LANCZOS)
    return uid, mask, row * h


def _number(obj, key, default, low, high):
    value = obj.get(key)
    return min(high, max(low, value)) if type(value) in (float, int) and math.isfinite(value) else default


def _dict(obj, key):
    return obj[key] if isinstance(obj.get(key), dict) else {}


def _preset(preset, shape, mask, fallback):
    name = next((x for x in (preset.get('Nm  '), shape.get('Nm  '), fallback)
                 if isinstance(x, str) and x.strip()), fallback)
    name = ''.join(c for c in name.strip() if ord(c) >= 32)[:96].strip() or fallback
    options = _dict(preset, 'toolOptions')
    values = dict(
        BrushSize=_number(shape, 'Dmtr', max(mask.size) if mask else 32, .1, 10000),
        BrushRotation=-_number(shape, 'Angl', 0, -360, 360),
        BrushThickness=round(_number(shape, 'Rndn', 100, 1, 100)),
        BrushHardness=round(_number(shape, 'Hrdn', 100, 1, 100)),
        BrushAutoIntervalType=0 if shape.get('Intr', True) else 2,
        BrushInterval=_number(shape, 'Spcn', 10, .1, 2000),
        BrushPatternReverseHorizontal=int(bool(shape.get('flipX'))),
        BrushPatternReverseVertical=int(bool(shape.get('flipY'))),
        BrushAdjustFlowByInterval=0,
        Opacity=round(_number(options, 'Opct', 100, 0, 100)),
        BrushFlow=round(_number(options, 'flow', 100, 0, 100)),
    )
    curves = {}
    for dest, key, use in [('Size', 'szVr', 'useTipDynamics'), ('Opacity', 'opVr', 'usePaintDynamics'),
                           ('Flow', 'prVr', 'usePaintDynamics')]:
        obj = _dict(preset, key)
        enabled = bool(preset.get(use) and obj.get('bVTy') == 2)
        floor = _number(preset, 'minimumDiameter', 0, 0, 100) if dest == 'Size' else 0
        curves['Brush' + dest + 'Effector'] = dict(enabled=enabled,
                                                   floor=round(_number(obj, 'Mnm ', floor, 0, 100)))
    angle = _dict(preset, 'angleDynamics') if preset.get('useTipDynamics') else {}
    values['BrushRotationRandomScale'] = round(_number(angle, 'jitter', 0, 0, 100))
    mode = (64 if angle.get('bVTy') == 6 else 0) | (128 if values['BrushRotationRandomScale'] else 0)
    return dict(name=name, values=values, curves=curves, rotationMode=mode, mask=mask)


def read(data):
    """Read static round or sampled 8/16-bit presets, returning only editable fields.

    Versions 6/7/9/10 share a tagged section layout. No embedded path, external
    texture or executable expression is interpreted. Unsupported descriptors
    leave sampled masks available as independent tips.
    """
    if not isinstance(data, bytes) or not 16 <= len(data) <= 64 * 1024**2:
        raise ValueError('ABR 文件大小无效')
    src = _Reader(data)
    version, sub = src.num(2), src.num(2)
    if version not in (6, 7, 9, 10) or sub not in (1, 2):
        raise ValueError('仅支持 ABR 6、7、9、10 版的采样或圆形笔刷')
    masks, brushes, used = {}, [], set()
    limit = 64 * 1024**2
    descriptors, sections, skipped = [], 0, 0
    while src:
        sections += 1
        if sections > 128 or bytes(src.get(4)) != b'8BIM':
            raise ValueError('ABR 分区无效')
        kind = bytes(src.get(4))
        block = src.block()
        if kind == b'samp':
            while block:
                if len(masks) >= 256:
                    raise ValueError('ABR 笔尖数量超限')
                uid, mask, size = _sample(block.block(), sub, limit)
                if uid in masks:
                    raise ValueError('ABR 笔尖编号重复')
                masks[uid] = mask
                limit -= size
        elif kind == b'desc' and block and block.num() == 16:
            try:
                items = block.descriptor().get('Brsh', [])
                if isinstance(items, list):
                    descriptors.extend(items)
            except (ValueError, UnicodeError):
                skipped += 1
        if len(descriptors) > 1024:
            raise ValueError('ABR 预设过多')
    for preset in descriptors:
        shape = _dict(preset, 'Brsh') if isinstance(preset, dict) else {}
        key = shape.get('sampledData')
        mask = masks.get(key) if isinstance(key, str) else None
        if mask:
            used.add(key)
        elif shape.get('class') != 'computedBrush':
            skipped += 1
            continue
        brushes.append(_preset(preset, shape, mask, 'ABR ' + str(len(brushes) + 1)))
    for key, mask in masks.items():
        if key not in used:
            brushes.append(_preset({}, {}, mask, 'ABR ' + str(len(brushes) + 1)))
    if not brushes or len(brushes) > 256:
        raise ValueError('请选择含 1 至 256 支采样笔刷或圆笔的 ABR')
    return brushes, skipped
