"""Native palette tile decoder and local approximation of 191 x 35 stroke coverage.
The simulator reads thumbnails only. It does not reproduce CSP's native engine.
"""
import io, math, re, struct, zlib
from collections import defaultdict
from struct import unpack_from as unpack
from pathlib import Path
from PIL import Image
import numpy as np

cols=('BrushPatternImageArray','TextureImage','DualPatternImageArray','DualTextureImage')
def u(d,i):return unpack('>I',d,i)[0]
def readrefs(d):
    if not d:return []
    if len(d)<8 or u(d,0)!=8 or u(d,4)>4096:raise ValueError('素材引用头无效')
    out=[]
    pos=8
    for _ in range(u(d,4)):
        end=pos+u(d,pos)
        a=pos+4
        if end<a or end>len(d):raise ValueError('素材记录长度无效')
        def num():
            nonlocal a
            if a+4>end:raise ValueError('素材记录不完整')
            val=u(d,a)
            a+=4
            return val
        def name():
            nonlocal a
            n=num()
            if n%2 or a+n>end:raise ValueError('素材名称长度无效')
            r=d[a:a+n].decode('utf-16le')
            a+=n
            return r
        path=name()
        kind=num()
        title=name()
        x=num()
        # Older installed tips end after x and do not have a folder field.
        folder=name() if a<end else ''
        rest=d[a:end]
        out.append((path,kind,title,x,folder,rest))
        pos=end
    if pos!=len(d):raise ValueError('素材记录尾部无效')
    return out

def active(v,i):
    return bool((i<2 or v.get('UseDualBrush')) and
                (i%2==1 or v.get(('BrushUsePatternImage','DualUsePatternImage')[i//2])))
def parseblocks(at,dt):
    assert at[20:38].decode('utf-16be')=='Parameter'
    w,h,nx,ny,fmt,am,cm,bpp=unpack('>8I',at,38)
    assert (fmt,am,cm,bpp)==(33,1,4,5) and (w,h)==(nx*256,ny*256)
    assert 0<nx*ny<=256
    i=0
    blocks=[]
    for j in range(nx*ny):
        end=i+u(dt,i)
        assert dt[i+8:i+46].decode('utf-16be')=='BlockDataBeginChunk'
        assert dt[end-34:end].decode('utf-16be')=='BlockDataEndChunk'
        n,usize,tw,th,flag=unpack('>5I',dt,i+46)
        assert (tw,th,usize)==(256,256,327680), (n,tw,th,usize)
        if flag:
            zbytes=unpack('<I',dt,i+70)[0]
            assert zbytes==end-i-112
            dec=zlib.decompressobj()
            raw=dec.decompress(dt[i+74:end-38],usize+1)
            assert len(raw)==usize and dec.eof and not dec.unused_data
        else:
            assert end-i==104
            raw=b'\0'*usize
        blocks.append(raw)
        i=end
    assert dt[i+4:i+26].decode('utf-16be')=='BlockStatus'
    return blocks,w,h,nx
def readpixeldata(blocks,w,h,nx,x0,y0,x1,y1):
    assert 0<=x0<x1<=w and 0<=y0<y1<=h
    bb=bytearray()
    for y in range(y0,y1):
        x=x0
        while x<x1:
            tile=blocks[y//256*nx+x//256]
            start=y%256*256+x%256
            take=min(256-x%256,x1-x)
            rgbastart=65536+4*start
            pix=bytearray(4*take)
            pix[3::4]=tile[start:start+take]
            for k in range(3):
                pix[k::4]=tile[rgbastart+2-k:rgbastart+4*take:4]
            bb.extend(pix)
            x+=take
    assert len(bb)==4*(x1-x0)*(y1-y0)
    return bytes(bb)

def original(c, mapping):
    ans={}
    for uid,area,attr,data in c.execute('select ToolNodeUuid,AreaData,Attribute,BlockData from CacheOffscreenInfo c join Offscreen o on o.MainId=c.OffscreenIndex'):
        try:
            head,count,sz=unpack('>3I',area)
            if (head,sz,len(area))!=(12,24,count*24+12):continue
            blocks=parseblocks(attr,data)
            for vid,x0,y0,x1,y1,flag in struct.iter_unpack('>6I',area[12:]):
                if not flag or vid not in mapping or x1-x0!=191 or y1-y0!=35:continue
                item=mapping[vid]
                if item['parent']!=uid.hex():continue
                raw=readpixeldata(*blocks,x0,y0,x1,y1)
                if any(raw[3::4]):ans[item['id']]=png(Image.frombytes('RGBA',(191,35),raw))
        except (AssertionError,IndexError,ValueError,zlib.error,struct.error,UnicodeError):
            continue
    return ans

def catalog(m):
    dirs=defaultdict(set)
    for uid,path in m.execute('select CatalogUuid,Path from MaterialModifier'):
        if path and re.fullmatch(r'\.:(?:(?:Install2?:)?Paint[0-9]+|[0-9]{2}:[0-9]{2}):[0-9a-f-]{36}',path,re.I):
            parts=path.split(':')[1:]
            if parts[0].lower().startswith('paint'):parts.insert(0,'Install')
            if parts[2]==uid:dirs[uid].add(tuple(parts))
    return {k:next(iter(v)) for k,v in dirs.items() if len(v)==1}

def resolve(ref,mat,dirs):
    src=ref[0]
    if not re.fullmatch(r'\.:(?:(?:Install2?:)?Paint[0-9]+|[0-9]{2}:[0-9]{2}):[0-9a-f-]{36}(?::[0-9a-f-]{36})?:data:material(?:_\d+)?\.layer',src,re.I):
        raise ValueError('素材路径无法识别')
    parts=src.split(':')[1:-2]
    if parts[0].lower().startswith('paint'):parts.insert(0,'Install')
    parts[:3]=dirs.get(parts[2],parts[:3])
    return mat.joinpath(*parts,'thumbnail','thumbnail.png')

# Observed CSP 145 input/output pairs. The same input may paint, select,
# create a balloon or edit vectors. A tool's name, icon and group are editable.
_TOOL_TYPES = {
    (1, 1): 'zoom', (2, 2): 'hand', (3, 3): 'rotate',
    (12, 12): 'eraser', (13, 13): 'clone', (14, 14): 'pixel',
    (30, 20): 'selection', (31, 20): 'lassoSelect', (33, 20): 'polySelect',
    (50, 20): 'autoSelect', (31, 31): 'lassoFill', (40, 40): 'moveLayer',
    (41, 41): 'eyedropper', (34, 42): 'selectLayer', (45, 45): 'object',
    (50, 50): 'fill', (10, 51): 'fillPen', (31, 51): 'encloseFill',
    (52, 52): 'gradient', (10, 53): 'dustPen', (30, 53): 'removeDust',
    (50, 54): 'contourFill', (10, 60): 'frame', (30, 60): 'frame',
    (33, 60): 'frame', (10, 61): 'balloon', (30, 61): 'balloon',
    (33, 61): 'balloon', (62, 62): 'balloonTail', (63, 63): 'divideFrame',
    (30, 64): 'focusLines', (33, 64): 'focusLines', (33, 65): 'speedLines',
    (70, 70): 'text', (80, 80): 'vector', (10, 81): 'vector',
    (82, 82): 'vector', (10, 83): 'vector', (84, 84): 'vector',
    (85, 85): 'vector', (10, 90): 'ruler', (30, 90): 'ruler',
    (32, 90): 'ruler', (33, 90): 'ruler', (91, 91): 'ruler',
    (92, 92): 'ruler', (93, 93): 'ruler', (100, 100): 'lightTable',
    (110, 110): 'timeline', (120, 120): 'liquify',
}
_SELECT_TOOLS = {'selection', 'lassoSelect', 'magneticSelect', 'shrinkSelect', 'dustSelect',
                 'polySelect', 'selectionPen', 'selectionEraser', 'autoSelect'}
_FILL_TOOLS = {'fill', 'autoSelect', 'contourFill', 'fillPen', 'encloseFill', 'shrinkSelect'}
_DUST_TOOLS = {'dustSelect', 'removeDust', 'dustPen'}
_AREA_PENS = {'selectionPen', 'selectionEraser', 'fillPen', 'dustPen'}
_STREAMS = {'focusLines', 'speedLines'}
_COMIC_SHAPES = {'balloon', 'frame'} | _STREAMS
_CANVAS_TOOLS = ((_SELECT_TOOLS | _FILL_TOOLS | _DUST_TOOLS) - _AREA_PENS) | _STREAMS | {
    'zoom', 'hand', 'rotate', 'eyedropper', 'gradient', 'liquify', 'lassoFill',
    'moveLayer', 'selectLayer', 'object', 'balloonTail', 'divideFrame', 'text', 'ruler', 'moveGrid', 'vector',
    'moveTone', 'lightTable', 'timeline',
}
_POLY_TOOLS = {'polyline', 'spline', 'quadratic', 'bezier'}
_STROKE_TOOLS = _AREA_PENS | _POLY_TOOLS | {
    'eraser', 'clone', 'line', 'curve', 'rectangle', 'ellipse', 'polygon', 'balloon', 'frame',
}


def _drawing_type(v):
    if _ink_mode(v) == 27:
        return 'eraser'
    if not _mix_enabled(v):
        return None
    if v.get('BrushMixColor') == v.get('BrushMixAlpha') == 0:
        if v.get('BrushWaterColor') == 1:
            automatic = v.get('BrushBlurLinkSize') == 0
            return 'smudge' if not automatic and v.get('BrushBlur') == 0 else 'blur'
        return 'blend'
    return 'watercolor'


def tool_type(v):
    pair = v.get('NodeInputOp'), v.get('NodeOutputOp')
    if pair in ((10, 10), (11, 11)):
        return _drawing_type(v)
    if pair == (10, 20):
        return 'selectionEraser' if v.get('SelectCreateType') == 2 else 'selectionPen'
    if pair == (31, 20):
        # Identical I/O and icons occur on tools with different range operations.
        # Fall back to parameter presence only on older schemas without NodeRangeOp.
        op = v.get('NodeRangeOp')
        if op == 51 or (op is None and v.get('CloseFillReferColorType') is not None):
            return 'shrinkSelect'
        if op == 53 or (op is None and v.get('DustModeForSelect') is not None):
            return 'dustSelect'
        if op not in (0, None):
            return None
        return 'magneticSelect' if v.get('SelectUseSnap') else 'lassoSelect'
    if pair == (40, 40):
        # Moving the grid or a tone pattern must never move the actual pixels.
        return {0:'moveLayer', 1:'moveTone', 2:'moveGrid', None:'moveLayer'}.get(v.get('LayerMoveTarget'))
    if pair == (30, 30):
        return {0:'rectangle', 1:'ellipse', 2:'polygon'}.get(v.get('FixedShapeKind'), 'shape')
    if pair == (32, 32):
        return {0:'line', 1:'curve'}.get(v.get('LineCurveKind'), 'shape')
    if pair == (33, 33):
        return {0:'polyline', 1:'spline', 2:'quadratic', 3:'bezier'}.get(v.get('PolylineCurveKind'), 'shape')
    return _TOOL_TYPES.get(pair)


def _gradient_stops(blob):
    # GradationData: big-endian header, a contiguous stop table, then each
    # stop's mixing-rate curve. Newer headers contain two extra words.
    if not isinstance(blob, bytes) or not 16 <= len(blob) <= 1024 * 1024:
        return []
    head, stride, count, point = unpack('>4I', blob)
    if head not in (16, 24) or stride != 28 or point != 16 or not 2 <= count <= 4096:
        return []
    offset = head + count * stride
    if offset > len(blob):
        return []
    stops = []
    previous = 0
    for i in range(count):
        r, g, b, a, flags, pos, n = unpack('>7I', blob, head + i * stride)
        if (not previous <= pos <= 32768 or flags & ~0x13 or flags & 3 == 3
                or n > 256 or offset + n * point > len(blob)):
            return []
        previous = pos
        curve = []
        for _ in range(n):
            x, y = unpack('>2d', blob, offset)
            offset += point
            if not (0 <= x <= 1 and 0 <= y <= 1) or (curve and curve[-1][0] > x):
                return []
            curve.append([x, y])
        # Preserve endpoint jumps (e.g. the stripes preset ends at [1, 0]).
        # An inactive curve can still have saved points in the blob.
        stops.append(dict(pos=pos / 32768, rgb=[round(c * 255 / 0xffffffff) for c in (r,g,b)],
                          alpha=a / 0xffffffff, ref=flags & 3,
                          curve=curve if flags & 16 and n >= 2 else []))
    return stops if offset == len(blob) else []


def gradient_settings(v):
    """Decode the saved gradient without exposing binary data or resolving UI colors."""
    shape, repeat, angle = (v.get(k) for k in ('GradationShapeKind', 'GradationRepeatType',
                                              'LineLockAngleStep'))
    blob = v.get('GradationData')
    stops = _gradient_stops(blob)
    mixing, brightness = unpack('>2i', blob, 16) if stops and u(blob, 0) == 24 else (0, 0)
    return dict(stops=stops, mixing=mixing if 0 <= mixing <= 3 else 0,
                brightness=brightness if 0 <= brightness <= 4 else 0,
                shape=shape if shape in (0, 1, 2) else 0,
                repeat=repeat if repeat in (0, 1, 2, 3) else 0,
                center=bool(v.get('ShapeStartCenter')), dither=bool(v.get('GradationDither')),
                snap=bool(v.get('LineLockAngle')),
                angleStep=angle if isinstance(angle, (int, float)) and 0 < angle <= 360 else 45,
                makeLayer=bool(v.get('GradationMakeLayer')))


def _materials(v, mat, dirs):
    paths, names = [], []
    for slot, key in enumerate(cols):
        paths.append([])
        names.append([])
        if not active(v, slot):
            continue
        try:
            refs = readrefs(v.get(key))
        except (ValueError, TypeError, struct.error, IndexError):
            continue
        for ref in refs:
            try:
                path = resolve(ref, mat, dirs)
            except ValueError:
                continue
            paths[-1].append(path)
            names[-1].append(ref[2])
    return paths, names


def assemble(db, ids, mat, dirs):
    res = {}
    node_cols = {col[1] for col in db.execute("PRAGMA table_info(Node)")}
    range_op = 'n.NodeRangeOp' if 'NodeRangeOp' in node_cols else 'NULL AS NodeRangeOp'
    for row in db.execute(f"SELECT v.*, n.NodeInputOp, n.NodeOutputOp, {range_op} FROM Variant v "
                          "JOIN Node n ON n.NodeVariantID=v.VariantID"):
        v = dict(row)
        item = ids.get(v['VariantID'])
        if not item:
            continue
        tool = tool_type(v)
        if tool:
            item['toolType'] = tool
            if tool == 'selection':
                item['selectShape'] = _figure_kind(v)
        # The layout kind remains the sole authority for editing. Canvas and
        # geometry tools can be tried without granting any new write access.
        if item['kind'] != 'brush' and tool not in _CANVAS_TOOLS and tool not in _STROKE_TOOLS:
            continue
        x = dict(v=v, NodeInputOp=v['NodeInputOp'], toolType=tool, active=[[], [], [], []])
        item['paintable'] = True
        res[item['id']] = x
        if tool in _CANVAS_TOOLS:
            if tool == 'gradient':
                gradient = gradient_settings(v)
                item.update(gradientStops=gradient['stops'], gradientMixing=gradient['mixing'],
                            gradientBrightness=gradient['brightness'])
            elif tool == 'liquify':
                item.update(size=round(v.get('BrushSize') or 1, 2),
                            unit='mm' if v.get('BrushSizeUnit') == 2 else 'px')
            continue
        # Older databases omit some optional brush columns. Also, dot pens
        # have a fixed one-pixel nib and no saved BrushSize.
        for key, default in (('BrushSize', 1), ('BrushSizeUnit', 0), ('AntiAlias', 0),
                             ('BrushOpacityEffector', None), ('UseDualBrush', 0),
                             ('DualBrushCompositeMode', 0), ('Opacity', 100), ('BrushFlow', 100)):
            if v.get(key) is None:
                v[key] = default
        x['active'], refs = _materials(v, mat, dirs)
        item.update(style=category(x), refs=refs, size=round(v['BrushSize'], 2),
                    unit='mm' if v['BrushSizeUnit'] == 2 else 'px',
                    opacity=v['Opacity'], flow=v['BrushFlow'], dual=bool(v['UseDualBrush']))
    return res

def png(img):
    b=io.BytesIO()
    img.save(b,format='PNG',compress_level=2)
    return b.getvalue()

def readref(p):
    if any(f.is_symlink() or f.is_junction() for f in (p,*p.parents[:6])) or p.stat().st_size>16000000:
        raise ValueError('素材路径或大小异常')
    with Image.open(io.BytesIO(p.read_bytes()),formats=['PNG']) as im:
        if im.width*im.height>4000000: raise ValueError('素材超出预览尺寸')
        return np.asarray(im.convert('RGBA'))

def preview(x):
    a=estimate(x)
    if np.max(a)<.005:
        for seed in (1,2,4):
            more=estimate(x,seed)
            if more.sum()>a.sum():a=more
    im=Image.new('RGBA',(191,35),'white')
    im.putalpha(Image.fromarray(np.rint(a*255).astype('uint8')))
    return png(im)
def category(x):
    v=x['v']
    if x['NodeInputOp']==14:return 'dot'
    if v.get('BrushUsePatternImage') and not x['active'][0]:return 'no-tip'
    if v.get('BrushUseSpray'):return 'spray'
    if v.get('BrushRibbon') and x['active'][0]:return 'ribbon'
    if v.get('UseDualBrush'):return 'dual'
    if not x['active'][0]:return 'tex' if x['active'][1] else 'basic'
    if v.get('BrushAutoIntervalType')==0 and (v.get('BrushInterval') or 0)>=50:return 'space'
    if len(x['active'][0])>1:return 'multi'
    if x['active'][1]:return 'tex'
    return 'mask'
def flags(blob):
    return u(blob,8) if type(blob)==bytes and len(blob)>=12 else 0
def idealpath(x):
    d=(x-95)/76.4
    return 17+d*(35-43.75*np.abs(d))
from functools import lru_cache
from math import atan,pi,cos,sin,sqrt,ceil
@lru_cache(96)
def plane(r,texture=False):
    a=readref(r).astype(np.float32)/255
    v=a[:,:,3]
    rgb=a[:,:,:3].mean(axis=2)
    if texture:
        v=v*(1-rgb)
    elif v.min()>.96 and rgb.max()-rgb.min()>.25 and rgb.mean()>.5:
        v=v*(1-rgb)
    return v
def lookup(m,x,y):
    h,w=m.shape
    a=(x*w-.5).clip(0,w-1.0001) if w>1 else np.zeros_like(x)
    b=(y*h-.5).clip(0,h-1.0001) if h>1 else np.zeros_like(y)
    i=a.astype(np.int32); j=b.astype(np.int32)
    ii=i+(w>1); jj=j+(h>1)
    s=a-i; t=b-j
    return (m[j,i]*(1-s)+m[j,ii]*s)*(1-t)+(m[jj,i]*(1-s)+m[jj,ii]*s)*t
def eff(d,pos,rng,lo=0):
    if not d or not isinstance(d,bytes) or not u(d,8):return np.ones_like(pos)
    offset=u(d,0)
    mask=u(d,8)
    g=np.ones_like(pos)
    tri=1-abs(2*pos-1)
    for i,z in enumerate((tri**1.42,1-tri*.33,pos)):
        n=u(d,32+4*i) if i<2 else (u(d,44) if u(d,0)>=48 else 0)
        if mask&(16<<i):
            if n:
                assert unpack('>I',d,offset)[0]==12
                pp=np.frombuffer(d,dtype='>f8',offset=offset+12,count=(n-12)//8).reshape(-1,2)
                val=np.interp(z,pp[:,0],pp[:,1])
            else:val=z if i==0 else 1-z
            mn=u(d,12+i*4)/100
            if i==1:
                val=1-(1-val)*.28*min(mn,1.)
                mn=0
            g*=(mn+(1-mn)*val) if i!=2 else (.65+.35*(mn+(1-mn)*val))
        offset+=n
    if mask&128:
        m=min(1,u(d,24)/100)
        g*=m+(1-m)*rng.random(len(pos))
    return g.clip(lo,2)
X=np.linspace(18.6,171.4,765)
Y=idealpath(X)
T=(X-18.6)/152.8
S=np.r_[0,np.cumsum(np.hypot(np.diff(X),np.diff(Y)))]
L=S[-1]
def slope(x):return (35-87.5*abs((x-95)/76.4))/76.4
gy,gx=np.mgrid[:35,:191]
def nearest():
    xx=gx.copy().astype(float)
    for it in range(7):
        k=slope(xx)
        xx=np.clip(xx+(gx-xx+(gy-idealpath(xx))*k)/(1+k*k),18.6,171.4)
    k=slope(xx)
    ds=np.sqrt(1+k*k)
    return xx,(gy-idealpath(xx)-(gx-xx)*k)/ds,np.interp(xx,X,S),np.hypot(gx-xx,gy-idealpath(xx))
ax,perp,arc,normal=nearest()
def orderseq(n,k,rng,count):
    if n<2:return np.zeros(count,np.int32)
    if k==1:return np.r_[np.arange(n),np.arange(n-2,0,-1)][np.arange(count)%(2*n-2)]
    if k==2:return np.minimum(np.arange(count),n-1)
    if k==3:return rng.integers(0,n,count)
    if k==5:return rng.permutation(n)
    return np.arange(count)%n
CSPRAY,LSPRAY=35.,.90
# Measured on individual taps with interval adjustment enabled.
AUTO_SPACING = (0., .12, .08, .04)
def aspx(size, unit, dpi=254):
    return max(.1, float(size or 1) * (dpi / 25.4 if unit == 2 else 1))


_MAX_CURVE_POINTS = 256


def decode_curve(blob):
    """Read a complete CSP graph with strictly increasing normalized inputs."""
    if not isinstance(blob, bytes) or len(blob) < 44:
        return None
    header, count, stride = unpack('>3I', blob, 0)
    if (header != 12 or stride != 16 or not 2 <= count <= _MAX_CURVE_POINTS
            or len(blob) != header + count * stride):
        return None
    points = []
    for i in range(count):
        x, y = unpack('>2d', blob, header + i * stride)
        if not (0 <= x <= 1 and 0 <= y <= 1) or (points and x <= points[-1][0]):
            return None
        points.append([x, y])
    if points[0][0] != 0 or points[-1][0] != 1:
        return None
    return points


def effector_parts(blob):
    """Validate the three length-prefixed curves in CSP 4.x/5.x effectors.

    The legacy 44-byte header predates the speed graph. The fourth input,
    random, is a scalar and has no graph payload.
    """
    if not isinstance(blob, bytes) or len(blob) < 44 or u(blob, 0) not in (44, 48):
        raise ValueError('无法识别动态参数头')
    offset = u(blob, 0)
    curves = []
    for field in (32, 36, 44):
        length = u(blob, field) if field < u(blob, 0) else 0
        if length > len(blob) - offset or length > 12 + 16 * _MAX_CURVE_POINTS:
            raise ValueError('动态曲线长度无效')
        points = decode_curve(blob[offset:offset + length]) if length else None
        if length and not points:
            raise ValueError('动态曲线控制点无效')
        curves.append(points)
        offset += length
    if offset != len(blob):
        raise ValueError('动态参数含未识别的数据')
    return curves


HSV_EFFECTORS = frozenset(('BrushHueChangeEffector', 'BrushSaturationChangeEffector',
                           'BrushValueChangeEffector'))


def random_floor(blob, channel=None):
    """The random minimum is a signed percentage on HSV change only."""
    # Raw consumers may have only the native blob. All paint paths supply
    # its channel so a negative minimum can't escape into size or opacity.
    minimum = -100 if channel is None or channel in HSV_EFFECTORS else 0
    return max(minimum, min(100, unpack('>i', blob, 24)[0]))


def input_dynamics(blob, channel=None):
    """Companion to pressure_curve for tilt, velocity and random inputs."""
    active = flags(blob)
    if not active & 0xe0:
        return None
    try:
        _, tilt, velocity = effector_parts(blob)
    except ValueError:
        return None
    dynamics = {}
    if active & 32:
        dynamics['tilt'] = dict(amount=min(100, u(blob, 16)) / 100, points=tilt or [[0., 1.], [1., 0.]])
    if active & 64:
        dynamics['velocity'] = dict(minimum=min(100, u(blob, 20)) / 100,
                                    speed=max(1, min(10000, u(blob, 40))),
                                    points=velocity or [[0., 1.], [1., 0.]])
    if active & 128:
        dynamics['random'] = random_floor(blob, channel) / 100
    return dynamics

def pressure_curve(blob):
    """Return the enabled pressure channel as [input, multiplier] pairs.

    Follow eff()'s first channel, without baking in the simulated path's
    tilt, velocity or random values. Other channels may follow the first.
    """
    if not (flags(blob) & 16) or len(blob) < 44:
        return None
    start, floor, length = u(blob, 0), u(blob, 12), u(blob, 32)
    if (start not in (44, 48) or start + length > len(blob) or floor > 100
            or length > 12 + 16 * _MAX_CURVE_POINTS):
        return None
    floor /= 100
    if length == 0:
        return [[0., floor], [1., 1.]]
    points = decode_curve(blob[start:start + length])
    if points is None:
        return None
    return [[x, floor + (1 - floor) * y] for x, y in points]


def _paint_number(v, key, default, low=0, high=100):
    value = v.get(key)
    if type(value) not in (int, float) or not math.isfinite(value):
        return default
    return max(low, min(high, value))


def _paint_distance(v, key, default=0):
    # No document exists in the portable pad. The workshop can supply
    # an explicit resolution without changing the original CSP variant.
    scale = v.get('_previewDpi', 254) / 25.4 if v.get(key + 'Unit') == 2 else 1
    return _paint_number(v, key, default, 0, 10000) * scale


def _mix_enabled(v):
    return bool(_paint_number(v, 'BrushUseWaterColor2', _paint_number(v, 'BrushUseWaterColor', 0)))


def _ink_mode(v):
    # The native selector is disabled while Blend or Running Color is
    # active. Preserve dormant fields in the recipe and file, not the dab.
    if v.get('BrushUseWaterColor2') and v.get('BrushWaterColor') != 2:
        return 0
    return v.get('CompositeMode')


def _figure_kind(v):
    return {1: 'ellipse', 2: 'polygon'}.get(v.get('FixedShapeKind'), 'rectangle')


def _area_settings(tool, v):
    """Only decode settings used by this operation. Distances are pad CSS pixels."""
    out = {}

    def number(key, default=0, low=0, high=100):
        return _paint_number(v, key, default, low, high)

    def choice(key, default, last):
        value = v.get(key)
        return value if type(value) is int and 0 <= value <= last else default

    if tool in _SELECT_TOOLS:
        default = {'selectionPen': 1, 'selectionEraser': 2}.get(tool, 0)
        out['selection'] = dict(mode=choice('SelectCreateType', default, 3),
                                moveImage=bool(number('SelectMoveImage')))
    if tool in ('selection', 'removeDust'):
        out['selectShape'] = _figure_kind(v)
    if tool in ('lassoSelect', 'magneticSelect', 'lassoFill', 'encloseFill', 'shrinkSelect'):
        out['lasso'] = dict(multiple=bool(number('SelectOperationMethod')),
                            magnet=bool(number('SelectUseSnap')),
                            radius=_paint_distance(v, 'SelectSnapSize', 10),
                            snapOff=choice('SelectSnapOffCondition', 0, 2))
    if tool in _FILL_TOOLS or tool in _DUST_TOOLS:
        out['reference'] = dict(multiple=bool(number('FillReferMultiLayer')),
                                layers=choice('FillReferLayerType', 0, 3),
                                excludeCurrent=bool(number('FillNotReferCurrent')),
                                excludeText=bool(number('FillNotReferText') or number('FillNotReferBalloon')),
                                excludeDraft=bool(number('FillNotReferDraft', 1)),
                                excludeLocked=bool(number('FillNotReferLocked')),
                                excludePaper=bool(number('FillNotReferPaper', 1)))
    if tool in _FILL_TOOLS:
        expand = number('FillExpandLength', 0, -10000, 10000)
        if v.get('FillExpandLengthUnit') == 2:
            expand *= 10
        out['fill'] = dict(connected=bool(number('FillContinuousPixel', 1)),
                           margin=number('FillColorMargin', 10),
                           close=bool(number('FillUseCloseGap')),
                           gap=_paint_distance(v, 'FillCloseGap', 2),
                           narrow=bool(number('FillSoakIntoNarrowArea', 1)),
                           expand=bool(number('FillUseExpand')), amount=expand,
                           scaling=choice('FillExpandType', 2, 2),
                           antiAlias=bool(number('FillAntiAlias', 1)),
                           frame=bool(number('FillReferFrame', 1)),
                           target=choice('CloseFillReferColorType', 8 if tool == 'shrinkSelect' else 7, 9))
        if number('FillUseNotStartColor'):
            out['fill']['ignore'] = [round(number('FillNotStartColor' + c, 0, 0, 0xffffffff)
                                            * 255 / 0xffffffff) for c in ('Red', 'Green', 'Blue')]
    if tool == 'contourFill':
        out['contour'] = dict(black=choice('ContourFillUseBlack', 0, 2),
                              clear=choice('ContourFillUseTrans', 0, 2),
                              curve=decode_curve(v.get('ContourFillBlendGraph')) or [[0, 0], [1, 1]])
    if tool in _DUST_TOOLS:
        mode = choice('DustModeForSelect', 0, 2) if tool == 'dustSelect' else choice(
            'DustMode', 2 if tool == 'dustPen' else 0, 3)
        out['dust'] = dict(size=_paint_distance(v, 'DustSize', 4), mode=mode)
    if tool == 'moveLayer':
        out['move'] = dict(copy=bool(number('LayerMoveRemainOriginal')),
                           clicked=bool(number('LayerMoveClicked')),
                           inSelection=bool(number('LayerMoveInSelectArea')))
    if tool == 'selectLayer':
        out['pickLayer'] = dict(excludeText=bool(number('SelectLayerNotSelectText')),
                                excludeDraft=bool(number('SelectLayerNotSelectDraft')),
                                excludeLocked=bool(number('SelectLayerNotSelectLocked')),
                                excludeTone=bool(number('SelectLayerNotSelectMonochromeFill')))
    if tool in _POLY_TOOLS or tool == 'polySelect':
        out['poly'] = dict(kind=choice('PolylineCurveKind', 0, 3),
                           close=tool == 'polySelect' or bool(number('PolylineClose')),
                           prediction=bool(number('PolylineShowPrediction', 1)),
                           editPoints=bool(number('PolylineAddAndDeletePoint', 1)))
    return out


# Identifiers used by BrushInOutTarget, not column offsets. CSP has emitted
# lists of 7, 11, 14 and 21 entries. Keep the order defined by the source.
TAPER_TARGETS = {
    1001: 'size', 1021: 'flow', 1041: 'spacing', 1051: 'thickness',
    1132: 'spraySize', 1134: 'sprayDensity', 112: 'texture',
    1082: 'mixAmount', 1084: 'mixDensity', 1093: 'mixBlur',
    1104: 'hue', 1106: 'saturation', 1108: 'value', 1100: 'subColor',
}
TAPER_TARGETS.update({50000 + k: 'dual.' + v for k, v in tuple(TAPER_TARGETS.items())
                      if k in (112, 1001, 1021, 1041, 1051, 1132, 1134)})


def taper_fields(blob):
    """Return offsets so an edit can preserve all other native entries."""
    if not blob or len(blob) < 12:
        return {}
    offset, count, stride = unpack('>3I', blob, 0)
    if offset < 12 or stride < 12 or count > 256 or offset + stride * count != len(blob):
        return {}
    fields = {}
    for pos in range(offset, len(blob), stride):
        code, enabled, floor = unpack('>3I', blob, pos)
        if code in TAPER_TARGETS and enabled <= 1 and floor <= 100:
            fields[TAPER_TARGETS[code]] = (pos, bool(enabled), floor)
    return fields


def taper_settings(v, secondary=False):
    prefix = 'dual.' if secondary else ''
    targets = {label[len(prefix):]: floor / 100 for label, (_, enabled, floor)
               in taper_fields(v.get('BrushInOutTarget')).items()
               if enabled and label.startswith('dual.') == secondary}
    if not targets:
        return None
    mode = _paint_number(v, 'BrushInOutType', 0, 0, 2)

    def distance(key):
        if not v.get('BrushUse' + key) or (mode == 2 and key == 'In'):
            return 0
        if mode == 1:
            return _paint_number(v, 'Brush' + key + 'Ratio', 30) / 100
        return _paint_distance(v, 'Brush' + key + 'Length')

    return dict(mode=mode, start=distance('In'), end=distance('Out'),
                speed=bool(v.get('BrushInOutBySpeed')), floors=targets)

def _paint_channel(v, tips, textures, *, secondary=False, eraser=False):
    """Decode one tip. The second tip has its own dynamics and texture fields."""
    prefix = 'Dual' if secondary else 'Brush'
    texture = 'DualTexture' if secondary else 'Texture'

    def number(key, default, low=0, high=100):
        return _paint_number(v, key, default, low, high)

    def size(key, default):
        # Match the palette preview's estimate when no canvas DPI is available.
        return aspx(number(key, default, .01, 10000), v.get(key + 'Unit'), v.get('_previewDpi', 254))

    def tip(key, default=0, low=0, high=100):
        return number(prefix + key, default, low, high)

    def curve(key, enabled=True):
        return pressure_curve(v.get(prefix + key + 'Effector')) if enabled else None

    mode = int(tip('AutoIntervalType', 0, 0, 3))
    spacing = tip('Interval', 10, .1, 2000) / 100 if not mode else AUTO_SPACING[mode]
    spray = bool(tip('UseSpray'))
    ribbon = bool(tips and tip('Ribbon') and not spray)
    def direction(particles):
        mask = int(tip('RotationEffectorInSpray' if particles else 'RotationEffector', 0, 0, 0xffffffff))
        random_key = 'RotationRandomInSpray' if particles else 'RotationRandomScale'
        return dict(rotation=tip('RotationInSpray' if particles else 'Rotation', 0, -360, 360),
                    followDirection=bool(mask & 64), stylusDirection=bool(mask & 16),
                    stylusRotation=bool(mask & 32),
                    rotationRandom=tip(random_key, 100) * 1.8 if mask & 128 else 0)

    spray_mask = int(tip('RotationEffectorInSpray', 0, 0, 0xffffffff)) if spray else 0
    # Older brushes have only the first generation of these fields.
    order = tip('PatternOrderType', 0, 0, 5)
    scale = number(texture + 'Scale', 100, 1, 10000)
    darken = tip('BlendPatternByDarken')
    if secondary:
        darken = tip('BlendPatternByDarken2', darken)
    else:
        order = tip('PatternOrderType2', order, 0, 5)
        scale = number('TextureScale2', scale, 1, 10000)
    # Opacity and color mixing apply to the composed stroke, once.
    mix = not secondary and not eraser and _mix_enabled(v)
    # CSP retains the opacity graph but ignores it when Blend or Running
    # Color controls transparency. Smear still responds to opacity input.
    opacity_input = not secondary and (not mix or v.get('BrushWaterColor') == 2)
    blur = _paint_distance(v, prefix + 'Blur')
    pressure = dict(
        size=curve('Size'), opacity=curve('Opacity', opacity_input), flow=curve('Flow'),
        thickness=curve('Thickness'), spacing=curve('Interval', not mode and not ribbon),
        texture=pressure_curve(v.get(texture + 'DensityEffector')) if textures else None,
        spraySize=curve('SpraySize', spray), sprayDensity=curve('SprayDensity', spray),
        mixAmount=curve('MixColor', mix), mixDensity=curve('MixAlpha', mix),
        mixBlur=curve('Blur', mix),
    )
    dynamics = {}
    for label, suffix, enabled in (
            ('size', 'Size', True), ('opacity', 'Opacity', opacity_input), ('flow', 'Flow', True),
            ('thickness', 'Thickness', True), ('spacing', 'Interval', not mode and not ribbon),
            ('texture', 'Density', bool(textures)), ('spraySize', 'SpraySize', spray),
            ('sprayDensity', 'SprayDensity', spray), ('mixAmount', 'MixColor', mix),
            ('mixDensity', 'MixAlpha', mix), ('mixBlur', 'Blur', mix)):
        if enabled:
            key = (texture if label == 'texture' else prefix) + suffix + 'Effector'
            if extra := input_dynamics(v.get(key), key):
                dynamics[label] = extra
    return dict(
        size=size(prefix + 'Size', 1), opacity=1 if secondary else number('Opacity', 100) / 100,
        antiAlias=int(number('DualAntiAlias' if secondary else 'AntiAlias', 1, 0, 3)),
        flow=tip('Flow', 100) / 100, hardness=tip('Hardness', 100) / 100,
        thickness=tip('Thickness', 100, 1, 1000) / 100,
        vertical=bool(tip('VerticalThicknes')),
        **direction(spray), towardCenter=bool(spray_mask & 512),
        wholeSprayDirection=bool(spray_mask & 256),
        sprayDirection=direction(False) if spray_mask & 256 else None,
        spacing=spacing, minPixel=bool(tip('AtLeast1Pixel')),
        patternOrder=int(order) if tips else 0,
        flipX=int(tip('PatternReverseHorizontal', 0, 0, 3)) if tips else 0,
        flipY=int(tip('PatternReverseVertical', 0, 0, 3)) if tips else 0,
        adjustFlow=bool(tip('AdjustFlowByInterval')), darken=bool(darken),
        tips=len(tips), texture=bool(textures),
        textureScale=scale / 100, textureDensity=number(texture + 'Density', 100) / 100,
        textureReverse=bool(number(texture + 'ReverseDensity', 0)),
        textureRotation=number(texture + 'Rotate', 0, -360, 360),
        textureBrightness=number(texture + 'Brightness', 0, -100, 100),
        textureContrast=number(texture + 'Contrast', 0, -100, 100),
        textureMode=int(number(texture + 'CompositeMode', 0, 0, 9)),
        textureEmphasis=bool(number(texture + 'StressDensity', 0)),
        texturePerDab=bool(textures and number(texture + 'ForPlot', 0)),
        pixel=False, spray=spray, spraySize=size(prefix + 'SpraySize', 1),
        sprayDensity=tip('SprayDensity', 1, 1, 100),
        spraySync=spray and bool(tip('SpraySizeSyncBrushSize')),
        sprayBias=tip('SprayBias', 0, -100, 100) if spray else 0,
        ribbon=ribbon, dual=False,
        continuous=bool(tip('ContinuousPlot') and not v.get('BrushUseRevision') and not ribbon),
        taper=taper_settings(v, secondary),
        fixedViewSize=not secondary and bool(tip('SizeSyncViewScale')),
        mix=mix, mixMode=int(tip('WaterColor', 0, 0, 2)),
        mixAmount=tip('MixColor', 70) / 100, mixDensity=tip('MixAlpha', 70) / 100,
        mixStretch=tip('MixColorExtension', 35) / 100,
        mixBlur=blur, mixBlurAuto=mix and v.get(prefix + 'BlurLinkSize') == 0,
        mixPerceptual=int(tip('ColorMixingMode', 0, 0, 1)) == 1,
        mixLinearity=int(tip('LMSLinearity', 0, 0, 4)),
        pressure=pressure, dynamics=dynamics,
    )


def _comic_settings(primary, v):
    """Use the input operation for gesture, the output operation for artwork."""
    tool = primary['toolType']
    src = v.get('NodeInputOp')

    def number(key, default=0, low=0, high=100):
        return _paint_number(v, key, default, low, high)

    def distance(key, default):
        return _paint_distance(v, key, default)

    def flag(key, default=False):
        return bool(number(key, int(default)))

    def color(kind, fallback):
        prefix = 'Shape' + kind + 'Color'
        mode = int(number(prefix + 'Type', fallback, 0, 2))
        if mode != 2:
            return ('main', 'sub')[mode]
        return '#' + ''.join('%02x' % round(number(prefix + c, 0, 0, 0xffffffff) * 255 / 0xffffffff)
                             for c in ('Red', 'Green', 'Blue'))

    if tool == 'balloonTail':
        primary['tail'] = dict(round=flag('BalloonTailType'),
                               width=max(1, distance('BalloonTailWidth', 20)),
                               curve=int(number('BalloonTailCurveKind', 0, 0, 2)))
    if tool == 'divideFrame':
        primary['divider'] = dict(gapX=distance('CutFrameHorizontalGap', 8),
                                  gapY=distance('CutFrameVerticalGap', 15),
                                  separate=number('CutFrameCutFolderType') != 2)
    if tool not in _COMIC_SHAPES:
        return
    primary['input'] = {10: 'pen', 30: 'figure', 33: 'path'}.get(src, 'figure')
    primary['selectShape'] = _figure_kind(v)
    primary['colors'] = dict(line=color('Line', 0), fill=color('Fill', 1))
    if src == 33:
        kind = 'PolylineCurveKindWithoutCubic' if tool in _STREAMS else 'PolylineCurveKind'
        primary['poly'] = dict(kind=int(number(kind, 0, 0, 3)),
                               close=tool in ('frame', 'balloon') or flag('PolylineClose'),
                               prediction=flag('PolylineShowPrediction', True),
                               editPoints=flag('PolylineAddAndDeletePoint', True))
    if tool == 'frame':
        primary['frame'] = dict(stroke=flag('ComicFrameDrawLine', True),
                                fill=flag('ComicFrameMakeFillLayer', True),
                                add=flag('ComicFrameInsertType'))
    elif tool == 'balloon':
        primary['balloon'] = dict(add=flag('BalloonInsertType', True),
                                  joinText=flag('BalloonUniteText', True),
                                  opacity=number('BalloonFillOpacity', 100) / 100)
    elif tool in _STREAMS:
        focus = tool == 'focusLines'
        prefix = 'ConcentrateStream' if focus else 'ParallelStream'

        def variation(name, default):
            return number('Stream' + name + 'Disturb', default) / 100 if flag(
                'StreamUse' + name + 'Disturb') else 0

        size = distance('StreamBrushSize', 3)
        primary['size'] = max(.5, min(size, 300))
        primary['stream'] = dict(
            taperIn=number('BrushInRatio', 30) / 100 if flag('BrushUseIn', True) else 0,
            taperOut=number('BrushOutRatio', 30) / 100 if flag('BrushUseOut', not focus) else 0,
            layer=int(number(prefix + 'MakeLayer', 1, 0, 2)),
            length=distance('StreamLineLength', 500), lengthVar=variation('LineLength', 10),
            sizeVar=variation('BrushSize', 50), extend=flag('StreamExtendToFrame', True),
            start=distance('StreamStartGapDisturb', 50) if flag('StreamUseStartGapDisturb') else 0,
            interval=max(.25, distance(prefix + ('IntervalDistance' if focus else 'Interval'), 10)),
            angular=focus and number(prefix + 'IntervalType', 1) == 0,
            degrees=number(prefix + 'IntervalAngle', 2, .1, 180),
            angle=number('ParallelStreamLineAngle', 0, -360, 360), intervalVar=variation('Interval', 50),
            group=int(number('StreamGroupSize', 5, 1, 128)) if flag('StreamUseGroup') else 1,
            groupVar=variation('Group', 25), gap=number('StreamGroupGap', 4, 0, 1000),
            limit=4096 if focus else int(number('ParallelStreamMaxLineNumber', 200, 1, 4096)),
            base=int(number(prefix + 'BasePointType', 0 if focus else 1, 0, 2)),
            jag=int(number('StreamJagNumber', 12, 1, 512)) if flag('StreamUseJag') else 0,
            jagLength=distance('StreamJagLength', 20),
            fill=number('ConcentrateStreamFillOpacity', 100) / 100 if flag('ConcentrateStreamUseFill') else 0)


def _text_settings(v):
    """Copy typography values only. Never expose native text blocks or font paths."""
    def number(key, default, low=0, high=100):
        return _paint_number(v, 'Text' + key, default, low, high)

    def rgb(prefix):
        return '#' + ''.join('%02x' % round(number(prefix + c, 0, 0, 0xffffffff) * 255 / 0xffffffff)
                             for c in ('Red', 'Green', 'Blue'))

    name = v.get('TextFontName')
    if not isinstance(name, str) or len(name) > 128 or any(
            ord(c) < 32 or c in '"<>/\\' for c in name):
        name = ''
    style = int(number('FontStyle', 0, 0, 15))
    color = int(number('ColorType', 0, 0, 2))
    return dict(font=name, size=number('FontSize', 20, 1, 225), bold=bool(style & 1),
                italic=bool(style & 2), vertical=bool(number('Vertical', 0)),
                align=int(number('Alignment', 0, 0, 2)),
                leading=number('LineSpacePercent', 120, 30, 500) / 100,
                wrap=bool(number('Wrapping', 1)), circular=bool(number('LayoutCircularEnabled', 0)),
                radius=number('LayoutCircularRadius', 100, 4, 2048),
                reverse=bool(number('LayoutCircularDirection', 0)),
                color=('main', 'sub', rgb('Color'))[color],
                edge=rgb('EdgeColor') if number('EdgeEnabled', 0) else None,
                edgeWidth=min(30, _paint_distance(v, 'TextEdgeWidth', 1)),
                bg=rgb('BackgroundColor') if number('BackgroundEnabled', 0) else None,
                bgAlpha=number('BackgroundAlpha', 100) / 100)


def _ruler_settings(primary, v):
    op = v['NodeInputOp']
    special = v.get('SpecialRulerKind')
    options = {0: 'parallel', 1: 'parallelCurve', 2: 'radial', 3: 'radialCurve',
               4: 'guide', 5: 'concentric', 6: 'multipleCurve'}
    kind = {10: 'pen', 30: 'figure', 32: 'line', 33: 'curve',
            91: options.get(special, 'parallel'), 92: 'perspective', 93: 'symmetry'}[op]
    primary['input'] = 'path' if kind in ('curve', 'parallelCurve', 'multipleCurve', 'radialCurve') else kind
    primary['selectShape'] = _figure_kind(v)
    if primary['input'] == 'path':
        prop = 'SpecialRulerCurveKind' if op == 91 else 'PolylineCurveKind'
        primary['poly'] = dict(kind=int(_paint_number(v, prop, 1, 0, 3)), close=bool(v.get('PolylineClose')))
    primary['ruler'] = dict(kind=kind,
                            local=bool(_paint_number(v, 'RulerCurrentLayer', int(op not in (91, 92)))),
                            number=int(_paint_number(v, 'SymmetryRulerLineNumber', 2, 2, 16)),
                            reflect=bool(_paint_number(v, 'SymmetryRulerLineSymmetry', 1)),
                            rotate=kind == 'concentric' and bool(_paint_number(v, 'SpecialRulerRotate', 1)),
                            lock=bool(_paint_number(v, 'SpecialRulerLockAngle', 0)),
                            step=_paint_number(v, 'SpecialRulerLockAngleStep', 45, 1, 360))


def _vector_settings(v):
    def num(key, default=0, low=0, high=100):
        return _paint_number(v, key, default, low, high)

    def distance(key, default):
        return min(1000, _paint_distance(v, key, default))

    op = v.get('NodeOutputOp')
    mode = {80: 'control', 81: 'connect' if num('VectorUseConnect') else 'simplify',
            82: 'pinch', 83: 'width', 84: 'redrawWidth', 85: 'redraw'}[op]
    out = dict(mode=mode, allLayers=bool(num('VectorAllLayer', int(op in (80, 82, 85)))),
               whole=bool(num('VectorWhole')) or (op == 81 and bool(num('VectorWholeForSmooth'))))
    if op == 80:
        out.update(point=int(num('VectorPointOperation', 1, 0, 6)))
    elif op == 81:
        out.update(smooth=bool(num('VectorUseSmooth', int(mode == 'simplify'))),
                   tolerance=num('VectorSmoothLevel', 5, 0, 20), corner=bool(num('VectorSmoothCorner')),
                   link=num('VectorConnectLevel', 10, 0, 20), different=bool(num('VectorConnectDifferent')),
                   dust=distance('VectorDustSize', 5) if num('VectorUseDust') else 0)
    elif op in (82, 85):
        out.update(radius=distance('VectorPinchArea', 30),
                   strength=num('VectorPinchLevel', 10, 1, 20),
                   pressure=bool(num('VectorPressureForPinchLevel')),
                   fix=int(num('VectorPinchOperation', 0, 0, 2)))
    elif op == 83:
        out.update(widthMode=int(num('LineWidthOperation', 0, 0, 4)),
                   widths=[distance('LineWidthAddValue', 1), distance('LineWidthSubtractValue', 1),
                           num('LineWidthMultiplyValue', 1.1, 1, 10), num('LineWidthDivideValue', .9, .01, 1),
                           distance('LineWidthConstantValue', 5)],
                   keep=bool(num('LineWidthRemainCoreLine')))
    return out


def _tool_settings(primary, v):
    """Only expose controls belonging to the selected input/output operation."""
    tool = primary['toolType']
    primary.update(_area_settings(tool, v))
    if tool in _COMIC_SHAPES or tool in ('balloonTail', 'divideFrame'):
        _comic_settings(primary, v)
    if tool == 'ruler':
        _ruler_settings(primary, v)

    def number(key, default=0, low=0, high=100):
        return _paint_number(v, key, default, low, high)

    if tool in ('fill', 'autoSelect'):
        primary['snapSymmetry'] = bool(number('EnableSnapSymmetry', 0))
    if tool in _FILL_TOOLS and number('FillReferVectorCenter'):
        primary['reference']['vectorCenter'] = True
    if 'lasso' in primary and number('SelectSnapToVectorCenter'):
        primary['lasso']['vectorCenter'] = True
    if tool == 'timeline':
        primary['timeline'] = dict(forward=bool(number('TimeLineNext', 1)),
                                   rightNext=bool(number('TimeLineDragType', 1)))
    if tool == 'lightTable':
        primary['light'] = dict(rotate=bool(number('LightTableDragOperation')),
                                pivot=bool(number('LightTableClickOperation')),
                                touch=int(number('LightTableTouchOperation', 2, 0, 2)))
    if tool == 'vector':
        primary['vector'] = _vector_settings(v)
    if tool == 'eraser':
        primary['eraseVector'] = int(number('BrushVectorEraserType', 0, 0, 2)) if number(
            'BrushUseVectorEraser', 1) else 0
        primary['eraseReferAll'] = bool(number('BrushVectorEraserReferAllLayer'))
        primary['eraseAll'] = bool(number('BrushEraseAllLayer'))
    if tool == 'text':
        primary['text'] = _text_settings(v)
        primary['size'] = primary['text']['size'] * 4 / 3
    elif tool == 'clone':
        primary.update(cloneAligned=bool(number('StampAdjustPosition', 1)),
                       cloneSourceMode=int(number('StampSetReferPointMode', 0, 0, 2)))
    elif tool == 'zoom':
        primary.update(zoomExpand=bool(number('ZoomExpand', 1)),
                       zoomDragType=int(number('ZoomDragType', 1, 0, 2)))
    elif tool == 'rotate':
        primary.update(rotateLock=bool(number('RotateLockAngle')),
                       rotateStep=number('RotateLockAngleStep', 45, 1, 360),
                       rotateDoubleClick=int(number('RotateDoubleClick', 1, 0, 2)))
    elif tool == 'eyedropper':
        primary.update(pickSource=int(number('SpuitReferType', 2, 0, 2)),
                       pickRadius=_paint_distance(v, 'SpuitAroundPixel', 5)
                       if number('SpuitUseAroundPixel') else 0,
                       pickNoPaper=bool(number('SpuitNotReferPaper')))
    elif tool == 'liquify':
        primary.update(liquifyMode=int(number('LiquifyOperation', 0, 0, 6)),
                       liquifyStrength=number('LiquifyStrength', 70) / 100,
                       liquifyDensity=number('LiquifyDensity', 50) / 100,
                       liquifyReferDragged=bool(number('LiquifyReferDraggedArea')),
                       liquifyAntiAlias=bool(number('LiquifyAntiAlias', 1)))
        primary['pressure']['liquifyStrength'] = pressure_curve(v.get('LiquifyStrengthEffector'))
    elif tool == 'gradient':
        primary['gradient'] = gradient_settings(v)
    elif tool in _POLY_TOOLS or tool in _COMIC_SHAPES or tool in (
            'line', 'curve', 'rectangle', 'ellipse', 'polygon', 'selection', 'removeDust', 'polySelect', 'ruler'):
        angle = 'LineLockAngle' if tool in _POLY_TOOLS or tool in ('line', 'curve', 'polySelect') else 'ShapeLockAngle'
        rounded = bool(number('FixedShapeUseRoundCorner'))
        relative = number('FixedShapeRoundValueType') == 1
        width = number('FixedShapeWidthRate', 1, .01, 10000)
        height = number('FixedShapeHeightRate', 1, .01, 10000)
        if number('FixedShapeAspectType') == 1:
            width = max(.01, _paint_distance(v, 'FixedShapeWidth', 100))
            height = max(.01, _paint_distance(v, 'FixedShapeHeight', 100))
        primary['geometry'] = dict(
            center=bool(number('ShapeStartCenter', 1 if tool == 'focusLines' else 0)),
            vertices=int(number('FixedShapeVertexNumber', 6, 3, 100)),
            lockAspect=bool(number('FixedShapeUseAspect')), aspect=width / height,
            fixedSize=[width, height] if number('FixedShapeUseAspect') and number('FixedShapeAspectType') == 1 else None,
            lockAngle=bool(number(angle)), angleStep=number(angle + 'Step', 45, 1, 360),
            rotateAfter=bool(number('RotateShape')),
            roundRadius=_paint_distance(v, 'FixedShapeRoundSize') if rounded and not relative else 0,
            roundRate=number('FixedShapeRoundRate') / 100 if rounded and relative else 0,
            paintMode=int(number('ShapeStrokeAndFillType', 2 if tool == 'balloon' else 1, 0, 2)),
        )


def _color_jitter(primary, v):
    # Keep the two switches independent. Per-stroke amplitudes are random,
    # per-tip amounts are signed adjustments controlled by their effectors.
    channels = (('hue', 'HueChange', -360, 360), ('saturation', 'SaturationChange', -100, 100),
                ('value', 'ValueChange', -100, 100), ('subColor', 'SubColor', 0, 100))
    jitter = {}
    if v.get('BrushChangePatternColor'):
        jitter['tip'] = [_paint_number(v, 'Brush' + suffix, 0, low, high)
                         for _, suffix, low, high in channels]
        for name, suffix, _, _ in channels:
            key = 'Brush' + suffix + 'Effector'
            blob = v.get(key)
            primary['pressure'][name] = pressure_curve(blob)
            # Old tools can omit these fields. Match the native default
            # written by the SUT exporter, but respect an explicit flags=0.
            if blob is None and key in HSV_EFFECTORS:
                primary['dynamics'][name] = dict(random=-1.)
            elif extra := input_dynamics(blob, key):
                primary['dynamics'][name] = extra
    if v.get('BrushChangeStrokeColor'):
        jitter['stroke'] = [_paint_number(v, 'BrushStroke' + suffix, 0, 0, 180 if name == 'hue' else 100)
                            for name, suffix, _, _ in channels]
    if jitter:
        jitter['target'] = int(_paint_number(v, 'BrushChangeColorTarget', 1, 0, 2))
    return jitter


def paint_settings(params, uid):
    """Export the selected tool's controls, never material paths or blobs."""
    item = params.get(uid)
    if not item:
        return None
    v, active = item['v'], item['active']
    mode = _ink_mode(v) if item['NodeInputOp'] in (10, 11) else v.get('CompositeMode')
    mode = mode if type(mode) is int and 0 <= mode <= 255 else 0
    # Library entries carry the type selected during assembly. A workshop
    # recipe can change it through mixing, erasing or its second parent.
    tool_type = item.get('toolType')
    if 'toolType' not in item and item['NodeInputOp'] in (10, 11):
        tool_type = _drawing_type(v)
    tool_type = tool_type or 'brush'
    eraser = item['NodeInputOp'] == 12 or mode == 27 or tool_type == 'eraser'
    # A gradient can also erase. Keep its drag geometry and color stops.
    if eraser and (tool_type == 'brush' or item['NodeInputOp'] == 12):
        tool_type = 'eraser'
    primary = _paint_channel(v, *active[:2], eraser=eraser)
    dual = bool(v.get('UseDualBrush'))
    dual_mode = v.get('DualBrushCompositeMode')
    primary.update(
        toolType=tool_type, eraser=eraser, compositeMode=mode,
        pixel=item['NodeInputOp'] == 14, dual=dual,
        dualMode=dual_mode if type(dual_mode) is int and 0 <= dual_mode <= 12 else 1,
        dualColor=dual and bool(v.get('ChangeRGBByDual')),
        dualSync=dual and bool(v.get('SyncDualBrushSize')),
        secondary=_paint_channel(v, *active[2:4], secondary=True) if dual else None,
    )
    # Changing the ink family does not turn off dynamics or correction.
    if tool_type in ('brush', 'watercolor', 'smudge', 'blur', 'blend', 'eraser'):
        primary['stabilization'] = _paint_number(v, 'FlickerReduction', 0)
        primary['stickness'] = _paint_number(v, 'Stickness', 0)
        primary['sharpenCorner'] = bool(v.get('BrushSharpenCorner'))
        primary['correctVelocity'] = bool(_paint_number(v, 'BrushAdjustVelocity', 1))
        primary['stabilizeBySpeed'] = bool(v.get('FlickerReductionBySpeed'))
        primary['stabilizeMode'] = _paint_number(v, 'FlickerReductionBySpeedType', 0, 0, 1)
        if v.get('BrushUseRevision'):
            primary['correction'] = dict(
                amount=_paint_number(v, 'BrushRevision', 10),
                bySpeed=bool(v.get('BrushRevisionBySpeed')), byScale=bool(v.get('BrushRevisionByViewScale')),
                bezier=bool(v.get('BrushRevisionBezier')))
        if not eraser and v.get('BrushUseWaterEdge'):
            primary['waterEdge'] = dict(
                radius=_paint_distance(v, 'BrushWaterEdgeRadius', 3),
                opacity=_paint_number(v, 'BrushWaterEdgeAlphaPower', 20) / 100,
                darkness=_paint_number(v, 'BrushWaterEdgeValuePower', 0) / 100,
                blur=_paint_distance(v, 'BrushWaterEdgeBlur'), after=bool(v.get('BrushWaterEdgeAfterDrag')))
        primary['jitter'] = {} if eraser else _color_jitter(primary, v)
    primary['snap'] = bool(_paint_number(v, 'BrushEnableSnap', _paint_number(v, 'ShapeEnableSnap', 1)))
    _tool_settings(primary, v)
    return primary


def components(x,dual):
    v=x['v']
    p='Dual' if dual else 'Brush'
    refs=x['active'][2 if dual else 0]
    tex=x['active'][3 if dual else 1]
    return v,p,refs,tex
def baseparams(x,dual,rng):
    v,p,rs,tex=components(x,dual)
    def g(key,defv=0):return v.get(p+key) if v.get(p+key)!=None else defv
    size=aspx(g('Size'),g('SizeUnit'))
    base=aspx(v['BrushSize'],v['BrushSizeUnit'])
    capped=min(size,CSPRAY if g('UseSpray') else 17.5)
    if dual:
        capped=np.clip(size*min(17.5/base,1.),.8,36.)
    sizefx=g('SizeEffector')
    ratio=eff(sizefx,T,rng)
    if flags(sizefx)&32 and not flags(sizefx)&16:ratio=np.ones_like(T)
    width=capped*ratio
    flow=g('Flow',100)*.01*eff(g('FlowEffector'),T,rng)
    thick=g('Thickness',100)/100*eff(g('ThicknessEffector'),T,rng)
    if v.get('BrushAtLeast1Pixel') and not dual and not g('UseSpray'):
        width=np.maximum(1.1,width)
        thick=np.maximum(1.0/width,thick)
    return v,p,g,rs,tex,width,flow,thick,capped,size
def opacity(v,rng):
    return _paint_number(v,'Opacity',100)*.01*np.interp(ax,X,eff(v.get('BrushOpacityEffector'),T,rng))
def round_coverage(distance, radius, hardness, aa):
    """CSP 5.1 round tap approximation, in pixels at the preview scale."""
    soft = 1 - max(0., min(1., hardness))
    edge = radius * (1 + .495 * soft)
    feather = np.maximum(1.294 * soft * edge, np.minimum(radius, (0., 1.5, 2.5, 3.5)[aa]))
    t = np.clip((edge - distance) / np.maximum(feather, 1e-8), 0, 1)
    return np.where(t < .5, 2*t*t, 1 - 2*(1-t)**2) if soft else t


def preview_spacing(g):
    mode = int(max(0, min(3, g('AutoIntervalType'))))
    return g('Interval', 10)*.01 if not mode else AUTO_SPACING[mode]


def simple(x,params,rng):
    v,p,g,rs,tex,width,flow,thick,capped,size=params
    # First-order elliptical cross-section along the local normal
    theta=np.arctan(slope(ax))-np.deg2rad(g('Rotation'))
    if not g('VerticalThicknes'):theta+=pi/2
    t=np.interp(ax,X,thick)
    r=np.interp(ax,X,width)*.5
    if g('Rotation') or np.any(abs(t-1)>.02):
        r*=np.sqrt((t*np.cos(theta))**2+np.sin(theta)**2)
    h=g('Hardness',100)/100
    if flags(g('SizeEffector'))&32 and not flags(g('SizeEffector'))&16:r*=.88
    aa = int(g('AntiAlias', 1) if p == 'Dual' else v.get('AntiAlias') or 0)
    coverage = round_coverage(normal, r, h, min(3, max(0, aa)))
    gap = np.maximum(1., 2*r*preview_spacing(g))
    density = np.interp(ax, X, flow)
    if g('AdjustFlowByInterval'):
        density *= np.minimum(1., 3*gap / np.maximum(.01, 2*r))
    # Estimate the number of overlapping dabs from the chord length.
    # Widely spaced dabs are plotted individually.
    alpha = np.clip(coverage * density, 0, 1)
    if g('BlendPatternByDarken'):
        return alpha
    extent_sq = (r*(1+.495*(1-h)))**2
    count = np.maximum(1., 2*np.sqrt(np.maximum(0., extent_sq-normal**2))/gap)
    return 1 - (1-alpha)**count


def flips(g,rng,n,k,count):
    backwards=(np.arange(count)%max(1,2*n-2)>=n) if k==1 else np.zeros(count,bool)
    def side(i):
        m=g('PatternReverse'+i)
        if m==3:return backwards
        if m==2:return rng.random(count)<.5
        return np.full(count,m==1)
    return side('Horizontal'),side('Vertical')
def ribbon(par,rng):
    v,p,g,rs,tex,width,flow,thick,cap,original=par
    k=g('PatternOrderType')
    rot=round((g('Rotation')%360)/90)%4
    arrays=[plane(r) for r in rs]
    # align scanlines with arc length. the varying width lives across the arc
    arrays=[np.rot90(a,(-rot)%4) for a in arrays]
    for j,m in enumerate(arrays):
        span=np.flatnonzero(m.max(0)>.05)
        if len(span) and span[-1]-span[0]+1<m.shape[1]*.12 and m.shape[0]>=100:
            p0=max(0,span[0]-4);p1=min(m.shape[1],span[-1]+5)
            arrays[j]=m[:,p0:p1]
    u=np.interp(ax,X,width).clip(.3,60)
    thick=thick.clip(.05,4)
    if (rot%2==0)==bool(g('VerticalThicknes')):u*=np.interp(ax,X,thick)
    else:width=width*thick
    valid=(np.abs(perp)<u*.5)&(ax>18.6)&(ax<171.4)
    f=.5-perp[valid]/u[valid]
    lens=np.clip(np.array([a.shape[0]/a.shape[1] for a in arrays]),.035,80)
    track=np.interp(ax[valid],X,np.cumsum(np.r_[0,np.diff(S)/np.maximum(width[1:],1.)]))
    order=orderseq(len(rs),k,rng,min(65536,int((np.max(track,initial=0)+.1)/min(lens))+4))
    if k in (4,5):order=order[:len(rs)]
    spans=lens[order]
    start=np.r_[0,np.cumsum(spans)]
    j=np.searchsorted(start,track,side='right')-1
    fx,fy=flips(g,rng,len(rs),k,len(order))
    if rot%2:fx,fy=fy,fx
    yes=j<len(order)
    j=j.clip(0,len(order)-1)
    t=(track-start[j])/spans[j]
    f=np.where(fx[j],1-f,f);t=np.where(fy[j],1-t,t)
    values=np.zeros_like(t)
    for idx in np.unique(order[j][yes]):
        take=yes&(order[j]==idx)
        s1,t1=f[take],t[take]
        m=arrays[idx]
        if m.shape[1]>60:
            ds=.25/u[valid][take]
            dt=.25/np.maximum(u[valid][take]*lens[idx],1)
            values[take]=.25*sum(lookup(m,s1+sx*ds,(t1+sy*dt)%1) for sx,sy in [(-1,-1),(-1,1),(1,-1),(1,1)])
        else:values[take]=lookup(m,s1,t1)
    out=np.zeros_like(ax)
    out[valid]=values*np.interp(ax[valid],X,flow)
    return out
def imprint(par,rng):
    v,p,g,rs,tex,width,flow,thick,cap,original=par
    spraying=bool(g('UseSpray'))
    gapmode=g('AutoIntervalType')
    gap=preview_spacing(g)
    interval=eff(g('IntervalEffector'),T,rng) if not gapmode else np.ones_like(T)
    steps=gap*width*interval
    if spraying:
        particle=aspx(g('SpraySize'),g('SpraySizeUnit'))
        d=np.clip(particle*cap/original,.24,90)
        steps=gap*d*interval
    lo=1. if not spraying else LSPRAY
    cum=np.cumsum(np.r_[0,np.diff(S)/np.maximum(lo,steps[1:])])
    pos=np.interp(np.arange(0,cum[-1]+.001),cum,X)
    if spraying:
        repeats=eff(g('SprayDensityEffector'),T,rng)*g('SprayDensity')
        rep=np.rint(np.interp(pos,X,repeats)).clip(1,24).astype(int)
        pos=np.repeat(pos,rep)
        if len(pos)>3000:pos=pos[np.linspace(0,len(pos)-1,3000).astype(int)]
    ordertype=g('PatternOrderType')
    if ordertype in (4,5) and rs:pos=pos[:len(rs)]
    ni=len(pos)
    seq=orderseq(len(rs),ordertype,rng,ni)[:ni]
    fx,fy=flips(g,rng,len(rs),ordertype,ni)
    py=idealpath(pos)
    px=pos.copy()
    radius=np.interp(pos,X,width)
    if spraying:
        az=rng.random(ni)*2*pi
        k=2.0**(g('SprayBias')/65)
        delta=radius*.5*(rng.random(ni)**(.5*k))
        px+=delta*np.cos(az)
        py+=delta*np.sin(az)
        radius=d*eff(g('SpraySizeEffector'),(pos-18.6)/152.8,rng)
    width0=radius.clip(0.,64.)
    tu=np.interp(pos,X,thick).clip(.03,3)
    flow0=np.interp(pos,X,flow)
    if g('AdjustFlowByInterval'):
        flow0 *= np.minimum(1,3*np.maximum(lo,np.interp(pos,X,steps))/np.maximum(.001,width0))
    aa=int(g('AntiAlias',1) if p=='Dual' else v.get('AntiAlias') or 0)
    rotation=g('RotationEffectorInSpray' if spraying else 'RotationEffector')
    angles=np.full(ni,float(g('RotationInSpray' if spraying else 'Rotation'))*pi/180)
    if rotation&128:angles+=(rng.random(ni)*2-1)*pi*g('RotationRandomInSpray' if spraying else 'RotationRandomScale',100)/100
    if rotation&64:angles-=np.arctan(slope(pos))
    out=np.zeros((35,191))
    for n in range(ni):
        if flow0[n]<=0 or width0[n]<=0:continue
        frame=plane(rs[seq[n]]) if rs else None
        h,w=frame.shape if frame is not None else (1,1)
        dx=width0[n]*(w/max(h,w))
        dy=width0[n]*(h/max(h,w))
        if g('VerticalThicknes'):dy*=tu[n]
        else:dx*=tu[n]
        capx=min(96,(dx+dy)*(.56 if frame is not None else .8)+.9)
        x0=max(0,math.floor(px[n]-capx))
        x1=min(191,ceil(px[n]+capx+1))
        y0=max(0,math.floor(py[n]-capx))
        y1=min(35,ceil(py[n]+capx+1))
        if x0>=x1 or y0>=y1:continue
        yy=gy[y0:y1,x0:x1]-py[n]
        xx=gx[y0:y1,x0:x1]-px[n]
        co=cos(angles[n])
        sn=sin(angles[n])
        sx=(co*xx-sn*yy)/max(.7,dx)
        sy=(sn*xx+co*yy)/max(.7,dy)
        if fx[n]:sx=-sx
        if fy[n]:sy=-sy
        small=(not spraying and max(dx,dy)<4.5 and (v['AntiAlias'] or 0)>0)
        if frame is not None and small:
            ox=np.array([-.25,-.25,.25,.25])
            oy=np.array([-.25,.25,-.25,.25])
            U=sx[:,:,None]+(co*ox-sn*oy)/max(.7,dx)
            V=sy[:,:,None]+(sn*ox+co*oy)/max(.7,dy)
            inside=(abs(U)<=.5)&(abs(V)<=.5)
            if not np.any(inside):continue
            area=np.zeros_like(U)
            area[inside]=lookup(frame,.5+U[inside],.5+V[inside])
            coverage=area.mean(2)
        elif frame is not None:
            inside=(abs(sx)<=.5)&(abs(sy)<=.5)
            if not np.any(inside):continue
            coverage=np.zeros_like(sx)
            coverage[inside]=lookup(frame,.5+sx[inside],.5+sy[inside])
        else:
            coverage=round_coverage(np.hypot(sx,sy)*width0[n],width0[n]*.5,
                                    g('Hardness',100)*.01,min(3,max(0,aa)))
        q=coverage*flow0[n]*min(1,dx/.75)*min(1,dy/.75)
        patch=out[y0:y1,x0:x1]
        if g('BlendPatternByDarken'):np.maximum(patch,q,out=patch)
        else:patch+=(1-patch)*q
    return out

def texture_tone(grain, brightness=0, contrast=0, reverse=False, emphasize=False):
    """Transform the paper before compositing, in CSP's operation order."""
    c = contrast / 100
    slope = 1 + c if c < 0 else 1 / max(1/255, 1 - c)
    value = np.clip((grain - .5) * slope + .5 - brightness / 200, 0, 1)
    if reverse:
        value = 1 - value
    # Approximate the narrow transition in the native density threshold.
    return np.clip((value - .52) * 9 + .5, 0, 1) if emphasize else value


def texture_coverage(mode, a, grain, strength):
    """The texture field represents pigment coverage, including transparency."""
    t = 1 - strength * (1 - grain)
    if mode == 0:
        out = a * (.5 + t)
    elif mode == 2:
        out = a + t - 1
    elif mode == 3:
        out = np.minimum(a, t)
    elif mode == 4:
        out = a * (1 + strength) + t - 1
    elif mode in (5, 6, 7, 8):
        out = dual_coverage({5: 7, 6: 8, 7: 9, 8: 11}[mode], a, t)
    elif mode == 9:
        out = 10 * a * strength - grain
    else:
        out = a * t
    return np.where(a > 0, np.clip(out, 0, 1), 0)

def applytex(a,par,rng):
    v,p,g,rs,tex,width,flow,thick,cap,original=par
    if not tex:return a
    def tx(k,default):
        vv=v.get(('' if p=='Brush' else 'Dual')+'Texture'+k)
        return default if vv is None else vv
    t=plane(tex[0],True)
    scale=tx('Scale2',tx('Scale',100))*.01
    theta=tx('Rotate',0)/180*pi
    ra=cos(theta);rb=sin(theta)
    # image sample phase is only an estimate
    sx=(gx*ra-gy*rb)/max(3,t.shape[1]*scale)
    sy=(gy*ra+gx*rb)/max(3,t.shape[0]*scale)
    v0=lookup(t,sx%1,sy%1)
    v0 = texture_tone(v0, tx('Brightness', 0), tx('Contrast', 0),
                      tx('ReverseDensity', 0), tx('StressDensity', 0))
    rho = np.interp(ax, X, eff(tx('DensityEffector', 0), T, rng)) * tx('Density', 100) * .01
    return texture_coverage(tx('CompositeMode', 0), a, v0, np.clip(rho, 0, 1))
def channel(x,dual,rng):
    par=baseparams(x,dual,rng)
    v,p,g,rs,tex,width,flow,thick,cap,original=par
    if g('UseSpray'):a=imprint(par,rng)
    elif g('Ribbon') and rs:a=ribbon(par,rng)
    elif rs or preview_spacing(g)>=.25:a=imprint(par,rng)
    else:a=simple(x,par,rng)
    return applytex(a,par,rng)
def dual_coverage(mode, a, b):
    """Two independent opacity fields. See the equivalent pad function."""
    if mode in (0, 6):
        return a + b - a * b
    if mode == 2:
        return np.minimum(1, a + b)
    if mode == 3:
        return np.maximum(0, a - b)
    if mode == 4:
        return np.minimum(a, b)
    if mode == 5:
        return np.maximum(a, b)
    if mode == 7:
        return np.where(a < .5, 2 * a * b, 1 - 2 * (1 - a) * (1 - b))
    if mode == 8:
        return np.minimum(1, a / np.maximum(1e-9, 1 - b))
    if mode == 9:
        return np.maximum(0, 1 - (1 - a) / np.maximum(1e-9, b))
    if mode == 10:
        return np.maximum(0, a + b - 1)
    if mode == 11:
        return np.clip(2 * a + b - 1, 0, 1)
    if mode == 12:
        return np.where(a < .5, 2 * a * (1 - b), 1 - 2 * (1 - a) * b)
    return a * b

def estimate(x,seed=3):
    v=x['v']
    if x['NodeInputOp']==14:
        return ((abs(gy-np.rint(idealpath(gx)))<.5)&(gx>=19)&(gx<=171)).astype(float)

    rng=np.random.default_rng(seed)
    a=channel(x,False,rng)
    if v['UseDualBrush']:
        b=channel(x,True,rng)
        a=dual_coverage(v['DualBrushCompositeMode'],a,b)
    return np.clip(a*opacity(v,rng),0,1)
