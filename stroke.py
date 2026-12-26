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
    return bool((i<2 or v['UseDualBrush']) and (i%2==1 or v[('BrushUsePatternImage','DualUsePatternImage')[i//2]]))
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

def assemble(db,ids,mat,dirs):
    res={}
    for row in db.execute("select v.*,n.NodeInputOp from Variant v join Node n on n.NodeVariantID=v.VariantID"):
        v=dict(row)
        item=ids.get(v['VariantID'])
        if not item or item['kind']!='brush':continue
        x={'v':v,'NodeInputOp':v['NodeInputOp']}
        try:
            rr=[readrefs(v[col]) if active(v,i) else [] for i,col in enumerate(cols)]
            x['active']=[[resolve(r,mat,dirs) for r in seq] for seq in rr]
            item.update(style=category(x),refs=[[r[2] for r in seq] for seq in rr],
                size=round(v['BrushSize'] or 0,2),unit='mm' if v['BrushSizeUnit']==2 else 'px',
                opacity=v['Opacity'],flow=v['BrushFlow'],dual=bool(v['UseDualBrush']))
            res[item['id']]=x
        except (ValueError,AssertionError,struct.error,IndexError):
            item.update(style='unknown')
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
    if v['BrushUsePatternImage'] and not x['active'][0]:return 'no-tip'
    if v['BrushUseSpray']:return 'spray'
    if v['BrushRibbon'] and x['active'][0]:return 'ribbon'
    if v['UseDualBrush']:return 'dual'
    if not x['active'][0]:return 'basic'
    if v['BrushAutoIntervalType']==0 and v['BrushInterval']>=50:return 'space'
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
def aspx(size,unit):
    return max(.1,float(size or 1)*(10 if unit==2 else 1))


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


def paint_settings(params, uid):
    """Export only the selected brush's numeric controls, never paths or blobs."""
    item = params.get(uid)
    if not item:
        return None
    v = item['v']
    tips, textures = item['active'][:2]

    def number(key, default, low=0, high=100):
        value = v.get(key)
        if type(value) not in (int, float) or not math.isfinite(value):
            return default
        return max(low, min(high, value))

    def size(key, default):
        # Match the palette preview's estimate when no canvas DPI is available.
        return aspx(number(key, default, .01, 10000), v.get(key + 'Unit'))

    mode = int(number('BrushAutoIntervalType', 0, 0, 3))
    spacing = (number('BrushInterval', 10, .1, 2000) / 100, .25, .1, .045)[mode]
    spray = bool(v.get('BrushUseSpray'))
    rotation = 'BrushRotationInSpray' if spray else 'BrushRotation'
    rotation_mask = int(number('BrushRotationEffectorInSpray' if spray else
                               'BrushRotationEffector', 0, 0, 0xffffffff))
    random_key = 'BrushRotationRandomInSpray' if spray else 'BrushRotationRandomScale'
    curves = {
        'size': 'BrushSize', 'opacity': 'BrushOpacity', 'flow': 'BrushFlow',
        'thickness': 'BrushThickness', 'spacing': 'BrushInterval',
        'texture': 'TextureDensity', 'spraySize': 'BrushSpraySize',
        'sprayDensity': 'BrushSprayDensity',
        'mixAmount': 'BrushMixColor', 'mixDensity': 'BrushMixAlpha',
    }
    pressure = {name: pressure_curve(v.get(key + 'Effector')) for name, key in curves.items()}
    mix = bool(v.get('BrushUseWaterColor'))
    if not spray:
        pressure['spraySize'] = pressure['sprayDensity'] = None
    if not textures:
        pressure['texture'] = None
    if not mix:
        pressure['mixAmount'] = pressure['mixDensity'] = None
    return dict(
        size=size('BrushSize', 1), opacity=number('Opacity', 100) / 100,
        flow=number('BrushFlow', 100) / 100, hardness=number('BrushHardness', 100) / 100,
        thickness=number('BrushThickness', 100, 1, 1000) / 100,
        vertical=bool(v.get('BrushVerticalThicknes')),
        rotation=number(rotation, 0, -360, 360), followDirection=bool(rotation_mask & 64),
        rotationRandom=number(random_key, 100) * 1.8 if rotation_mask & 128 else 0,
        spacing=spacing, minPixel=bool(v.get('BrushAtLeast1Pixel')),
        patternOrder=int(number('BrushPatternOrderType', 0, 0, 5)),
        tips=len(tips), texture=bool(textures),
        textureScale=number('TextureScale2', number('TextureScale', 100, 1, 10000), 1, 10000) / 100,
        textureDensity=number('TextureDensity', 100) / 100,
        textureReverse=bool(v.get('TextureReverseDensity')),
        textureRotation=number('TextureRotate', 0, -360, 360),
        pixel=item['NodeInputOp'] == 14, spray=spray, spraySize=size('BrushSpraySize', 1),
        sprayDensity=number('BrushSprayDensity', 1, 1, 100),
        ribbon=bool(v.get('BrushRibbon')), dual=bool(v.get('UseDualBrush')),
        mix=mix, mixMode=int(number('BrushWaterColor', 0, 0, 2)),
        mixAmount=number('BrushMixColor', 70) / 100,
        mixDensity=number('BrushMixAlpha', 70) / 100,
        mixStretch=number('BrushMixColorExtension', 35) / 100,
        mixBlur=number('BrushBlur', 0, 0, 200),
        mixPerceptual=int(number('BrushColorMixingMode', 0, 0, 1)) == 1,
        mixLinearity=int(number('BrushLMSLinearity', 0, 0, 4)),
        pressure=pressure,
    )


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
    return (v.get('Opacity') or 100)*.01*np.interp(ax,X,eff(v['BrushOpacityEffector'],T,rng))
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
    if h>.3:
        beta=(.5,.95,1.15,1.35)[v['AntiAlias'] or 0]
        a=np.minimum((r-normal)/beta+.5,r*2).clip(0,1)
    else:
        a=np.maximum(1-normal/np.maximum(.1,r),0)**(2.5-3*h)
        return 1-(1-a*np.interp(ax,X,flow))**8
    return a*np.interp(ax,X,flow)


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
    gap=(float(g('Interval',10))*.01 if not gapmode else [0,.25,.1,.045][gapmode])
    interval=eff(g('IntervalEffector'),T,rng)
    steps=gap*width*interval
    if spraying:
        particle=aspx(g('SpraySize'),g('SpraySizeUnit'))
        d=np.clip(particle*cap/original,.24,90)
        steps=gap*d*interval
    lo=.42 if not spraying else LSPRAY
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
    if g('AdjustFlowByInterval') and gap<.12:flow0=1-(1-flow0)**np.clip(np.maximum(gap,lo/np.maximum(.001,width0))/.12,.1,1)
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
        if g('VerticalThicknes'):dx*=tu[n]
        else:dy*=tu[n]
        capx=min(78,(dx+dy)*.56+.9)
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
            coverage=np.clip((.5-np.hypot(sx,sy))*width0[n]+.5,0,1)
        q=coverage*flow0[n]*min(1,dx/.75)*min(1,dy/.75)
        patch=out[y0:y1,x0:x1]
        if g('BlendPatternByDarken'):np.maximum(patch,q,out=patch)
        else:patch+=(1-patch)*q
    return out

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
    if tx('ReverseDensity',0):v0=1-v0
    v0=np.clip((v0-.5)*np.exp2(tx('Contrast',0)/75)+.5-tx('Brightness',0)*.005,0,1)
    rho=np.interp(ax,X,eff(tx('DensityEffector',0),T,rng))*tx('Density',100)*.0085
    mode=tx('CompositeMode',0)
    if mode==2:b=np.maximum(a+v0-1,0)
    elif mode==4:b=np.minimum(a,v0)
    elif mode==3:b=a*(.25+.75*v0)
    else:b=a*v0
    return np.maximum(0,a+(b-a)*rho)
def channel(x,dual,rng):
    par=baseparams(x,dual,rng)
    v,p,g,rs,tex,width,flow,thick,cap,original=par
    if g('UseSpray'):a=imprint(par,rng)
    elif g('Ribbon') and rs:a=ribbon(par,rng)
    elif rs:a=imprint(par,rng)
    else:a=simple(x,par,rng)
    return applytex(a,par,rng)
def estimate(x,seed=3):
    v=x['v']
    if x['NodeInputOp']==14:
        return ((abs(gy-np.rint(idealpath(gx)))<.5)&(gx>=19)&(gx<=171)).astype(float)

    rng=np.random.default_rng(seed)
    a=channel(x,False,rng)
    if v['UseDualBrush']:
        b=channel(x,True,rng)
        mode=v['DualBrushCompositeMode']
        if mode in (0,1):a=np.minimum(a,b) if mode==0 else a*b
        elif mode in (4,7,12):a*=.55+.45*b
        elif mode in (2,3):a=np.maximum(a,b)
        else:a*=(1-b)
    return np.clip(a*opacity(v,rng),0,1)
