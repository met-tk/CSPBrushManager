"""Local brush workshop. No writes to the CSP profile or tool database."""
from __future__ import annotations

import base64
from collections import OrderedDict
from datetime import datetime
import json
import os
from pathlib import Path
import re
import secrets
import subprocess

import safeio
import stroke

from . import abr, model, sut
from .schema import TABLES


ROOT = Path(__file__).resolve().parent
ASSETS = {'workshop.js': 'text/javascript; charset=utf-8', 'workshop.css': 'text/css; charset=utf-8'}
FILE_ID = re.compile(r'(sut-[a-f0-9]{64})(?:\.(0|[1-9]\d{0,2}))?')
TIP_ID = re.compile(r'[a-f0-9]{64}')
LOCAL_ID = re.compile('[a-f0-9]{32}')
PROJECT_ID = re.compile(r'\d{8}-\d{6}-\d{6}-[0-9a-f]{8}')
ATTACHMENTS = ('registered', 'paperSource', 'dualTipSource', 'dualPaperSource')
PALETTE_PAGE = 24
FIELDS = {'name', 'base', 'partner', 'initial', 'tip', 'combine', 'groups', 'rotationMode',
          'noTexture', 'noDualTexture', 'values', 'curves', 'inputs', 'locks', 'tipOrder', 'dualTipOrder',
          'dualRotationMode', 'angles', 'taper', 'previewDpi', *ATTACHMENTS}


def _reference_name(name):
    # CSP uses the stem, even when NodeName differs. Each export therefore
    # gets its own directory instead of appending a revision to the tool name.
    stem = re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', name).rstrip(' .') or 'Brush'
    if re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]', stem.split('.')[0], re.I):
        stem = '_' + stem
    return stem


def _require_dir(folder):
    if folder.is_symlink() or folder.is_junction() or (folder.exists() and not folder.is_dir()):
        raise ValueError('工坊目录不可用或指向其他位置')


def _asset_key(data):
    return 'sut-' + safeio.sha(data)


def _source_png(src):
    if not isinstance(src, str) or not src.startswith('data:image/png;base64,') or len(src) > 3_600_000:
        raise ValueError('请先完成自绘笔尖')
    data = base64.b64decode(src.split(',', 1)[1], validate=True)
    return sut.png_mask(data)


class Workshop:
    def __init__(self, lib, material_root):
        self.lib = lib
        self.material_root = Path(material_root)
        self.home = lib.home / 'brush-workshop'
        self._cache = OrderedDict()
        self._cache_bytes = 0
        self._group = None
        self._abr = None
        self._projects = {}
        self._local = OrderedDict()
        self._images = OrderedDict()
        self._image_bytes = 0
        self.last_export = None
        self._revision = None
        self._stock = {}
        self._stock_revision = None
        self._index_revision = None
        self._index = None

    def _dir(self, area, create=False):
        path = self.home / area
        for p in (self.lib.home, self.home, path):
            _require_dir(p)
        if create:
            path.mkdir(parents=True, exist_ok=True)
        return path

    def _put(self, data, source):
        key = _asset_key(data)
        if key not in self._cache:
            size = len(data) + sum(len(x[1]) for x in source.materials.values())
            self._cache[key] = (source, size)
            self._cache_bytes += size
            while len(self._cache) > 2 and (len(self._cache) > 24 or self._cache_bytes > 128 * sut.MIB):
                self._cache_bytes -= self._cache.popitem(last=False)[1][1]
        self._cache.move_to_end(key)
        return key

    def _store_source(self, data, source):
        key = self._put(data, source)
        self._persist(key + '.sut', data)
        return key

    def _persist(self, filename, data):
        path = self._dir('sources', True) / filename
        if path.exists():
            if self._read(path) != data:
                raise ValueError('本地素材快照已变化')
        else:
            safeio.atomic(path, data)

    def _read(self, path, limit=sut.MAX_FILE):
        safeio.guard(path)
        if path.stat().st_size > limit:
            raise ValueError('本地工坊文件过大')
        return safeio.read_stable(path)

    def import_file(self, data):
        if not data.startswith(b'\0'):
            return self.import_sut(data)
        presets, skipped = abr.read(data)
        key = safeio.sha(data)
        # Return the index only. Send a single decoded preset on demand and
        # keep at most one ABR in memory. Saved recipes own a copy of the tip.
        self._abr = key, presets
        return dict(key=key, skipped=skipped,
                    samples=[dict(name=p['name'], hasTip=p['mask'] is not None) for p in presets])

    def sample(self, key, index):
        if not self._abr or key != self._abr[0]:
            raise ValueError('请重新选择 ABR 文件')
        presets = self._abr[1]
        if type(index) is not int or not 0 <= index < len(presets):
            raise ValueError('请选择有效的 ABR 预设')
        fields = dict(presets[index])
        mask = fields.pop('mask')
        fields['tip'] = 'custom' if mask else 'round'
        recipe = dict(base='round', partner='', combine='groups', groups=[], locks=[], **fields)
        self._recipe(recipe)
        png = None
        if mask:
            image = stroke.Image.new('RGBA', mask.size, (0, 0, 0, 0))
            image.putalpha(mask)
            png = 'data:image/png;base64,' + base64.b64encode(stroke.png(image)).decode('ascii')
        return dict(recipe=recipe, png=png)

    def import_sut(self, data):
        result = sut.read_collection(data)
        if not result.group:
            source = result.brushes[0]
            key = self._store_source(data, source)
            return self._summary(key, source)
        # Store the original group once, even if every tool shares a large tip.
        key = _asset_key(data)
        self._persist(key + '.sutg', data)
        self._group = key, result
        return dict(brushes=[self._summary(f'{key}.{i}', x) for i, x in enumerate(result.brushes)],
                    skipped=result.skipped)

    @staticmethod
    def _summary(key, source):
        return dict(id=key, name=source.name, tips=len(sut.refs(source.current.get(stroke.cols[0]))))

    def _member(self, key, index):
        if not self._group or self._group[0] != key:
            data = self._read(self._dir('sources') / (key + '.sutg'))
            if _asset_key(data) != key:
                raise ValueError('本地工具组已变化')
            self._group = key, sut.read_collection(data)
        group = self._group[1]
        if not group.group or not 0 <= index < len(group.brushes):
            raise ValueError('找不到工具组内的笔刷')
        return group.brushes[index]

    def source(self, uid):
        if uid == 'round':
            return model.blank()
        if not isinstance(uid, str):
            raise ValueError('请选择笔刷')
        match = FILE_ID.fullmatch(uid)
        if match and match[2] is not None:
            return self._member(match[1], int(match[2]))
        if match:
            if uid in self._cache:
                self._cache.move_to_end(uid)
                return self._cache[uid][0]
            data = self._read(self._dir('sources') / (uid + '.sut'))
            if _asset_key(data) != uid:
                raise ValueError('笔刷快照不完整或已变化')
            source = sut.read(data)
            self._put(data, source)
            return source
        if not LOCAL_ID.fullmatch(uid) or uid not in self.lib.params:
            raise ValueError('找不到来源笔刷，请重新选择')
        if self._revision != self.lib.key:
            self._local.clear()
            self._revision = self.lib.key
        if uid in self._local:
            self._local.move_to_end(uid)
            return self._local[uid]
        from library import memory
        with memory(self.lib.data) as db:
            def row(table, field, value):
                r = db.execute(f'SELECT * FROM {table} WHERE {field}=?', (value,)).fetchone()
                return {k: v for k, v in dict(r or {}).items() if k in TABLES[table] and v is not None}

            n = row('Node', 'NodeUuid', bytes.fromhex(uid))
            if (n.get('NodeInputOp'), n.get('NodeOutputOp')) not in sut.DRAWING_OPS:
                raise ValueError('请选择钢笔或画笔类子工具')
            v = row('Variant', 'VariantID', n.get('NodeVariantID'))
            init = row('Variant', 'VariantID', n.get('NodeInitVariantID'))
            if not v.get('BrushSize'):
                raise ValueError('缺少来源笔刷参数')
            source = sut.Source(n, v, init, local=True)
        self._local[uid] = source
        if len(self._local) > 24:
            self._local.popitem(last=False)
        return source

    def _catalog(self):
        return self.lib.dir_cache[1] if self.lib.dir_cache else {}

    def _stock_ref(self, key):
        # CSP sometimes omits built-in material rows. Only an exact ID already
        # present in the open local library can supply an installed reference.
        # Never use an imported catalog path for filesystem access.
        revision = (getattr(self.lib, 'key', None), getattr(self.lib, 'preview_key', None))
        if revision != self._stock_revision:
            known = {}
            for brush in self.lib.params.values():
                try:
                    for ref in sut.referenced(brush.get('v', {})):
                        if 'paint' in ref[0].lower():
                            known[ref[0]] = ref
                except ValueError:
                    continue
            self._stock, self._stock_revision = known, revision
        if key not in self._stock:
            raise ValueError('该 .sut 依赖 CSP 自带素材，当前工具库中未找到对应的原生素材')
        return self._stock[key]

    def _material(self, source, ref, export):
        item = source.materials.get(ref[0])
        if item:
            return item[0] if export else item[1]
        if not source.local:
            ref = self._stock_ref(ref[0])
        if export:
            return sut.material_row(ref, self.material_root, self._catalog())
        path = stroke.resolve(ref, self.material_root, self._catalog())
        return stroke.png(stroke.Image.fromarray(stroke.readref(path)))

    def _picture(self, source, ref, edge=384):
        embedded = source.materials.get(ref[0])
        if not embedded and not source.local:
            self._stock_ref(ref[0])
        digest = safeio.sha(embedded[1]) if embedded else getattr(self.lib, 'preview_key', 'offline')
        key = safeio.sha(f'{digest}:{edge}:{ref[0]}'.encode())[:32]
        if key not in self._images:
            image = self._material(source, ref, False)
            # Keep a complete pair of long sequences addressable until the
            # browser has decoded them. Native archives are never resampled.
            if len(image) > 4 * edge * edge:
                thumb = sut._read_png(image)
                thumb.thumbnail((edge, edge), stroke.Image.Resampling.LANCZOS)
                image = stroke.png(thumb)
            self._images[key] = image
            self._image_bytes += len(image)
            while len(self._images) > 1024 or self._image_bytes > 80 * sut.MIB:
                self._image_bytes -= len(self._images.popitem(last=False)[1])
        self._images.move_to_end(key)
        return 'workshop-image/' + key

    def image(self, key):
        return self._images[key]

    def _attachments(self, recipe):
        result = []
        for key in ATTACHMENTS:
            uid = recipe.get(key)
            if uid is not None and (not isinstance(uid, str) or not FILE_ID.fullmatch(uid)):
                raise ValueError('替换素材须使用已注册的 .sut 文件')
            result.append(self.source(uid) if uid else None)
        return tuple(result)

    def _recipe(self, recipe):
        if (not isinstance(recipe, dict) or not set(recipe) <= FIELDS or len(safeio.encode(recipe)) > 128 * 1024
                or not isinstance(recipe.get('locks', []), list)
                or any(not isinstance(g, str) or g not in model.NAMES for g in recipe.get('locks', []))):
            raise ValueError('笔刷配方无效')
        dpi = recipe.get('previewDpi', 254)
        if type(dpi) is not int or not 1 <= dpi <= 2400:
            raise ValueError('试画分辨率须在 1 至 2400 dpi 之间')
        a = self.source(recipe.get('base'))
        b = self.source(recipe['partner']) if recipe.get('partner') else None
        v = model.compose(a, b, recipe)
        for slot, donor in enumerate(self._attachments(recipe)):
            if donor is None:
                continue
            blob = donor.current.get(stroke.cols[slot % 2])
            records = sut.refs(blob)
            if slot % 2 == 0:
                if not donor.current.get('BrushUsePatternImage') or not records:
                    raise ValueError('这个 .sut 没有已注册的图像笔尖')
                if slot == 0:
                    if recipe.get('tip') != 'source' or recipe.get('combine') == 'tips':
                        raise ValueError('接回笔尖须使用已注册的 .sut 文件')
                    v['BrushPatternNameVersion'] = donor.current.get('BrushPatternNameVersion', 1)
                v['DualUsePatternImage' if slot else 'BrushUsePatternImage'] = 1
            elif len(records) != 1:
                raise ValueError('请选择一张纸张纹理')
            v[stroke.cols[slot]] = blob
        for slot, flag in ((1, 'noTexture'), (3, 'noDualTexture')):
            if type(recipe.get(flag, False)) is not bool:
                raise ValueError('纹理开关无效')
            if recipe.get(flag):
                v[stroke.cols[slot]] = None
        # Indices refer to the untouched donor sequence, never to paths from
        # the browser. Duplicates intentionally repeat a tip in the stroke.
        for field, prefix in (('tipOrder', 'Brush'), ('dualTipOrder', 'Dual')):
            if field not in recipe:
                continue
            col = prefix + 'PatternImageArray'
            refs = sut.refs(v.get(col)) if v.get(prefix + 'UsePatternImage') else []
            order = recipe[field]
            if (not isinstance(order, list) or not 1 <= len(order) <= sut.MAX_ASSETS or
                    any(type(i) is not int or not 0 <= i < len(refs) for i in order)):
                raise ValueError('笔尖顺序与笔刷来源不匹配，请还原笔尖列表')
            v[col] = sut.encode_refs([refs[i] for i in order])
        return a, b, v

    @staticmethod
    def _owners(a, b, attachments=()):
        owners = {}
        for source in (a, b, *attachments):
            if not source:
                continue
            for var in (source.current, source.initial):
                for ref in sut.referenced(var):
                    key = ref[0]
                    if key in owners and owners[key] is not source:
                        # Same registered asset may be present in both sources.
                        old = owners[key].materials.get(key)
                        new = source.materials.get(key)
                        if old and new and not sut.same_material(old[0], new[0]):
                            raise ValueError('两支笔刷的素材标识冲突')
                        if old:
                            continue
                    owners[key] = source
        return owners

    def project_source(self, key):
        """Flatten an immutable revision once, so descendants need no chain of projects."""
        recipe = self.open(key)['recipe']
        if recipe.get('tip') == 'custom':
            raise ValueError('先将自绘笔尖接回 .sut，再作为杂交来源')
        a, b, v = self._recipe(recipe)
        data = self._package(recipe['name'], a, b, v, v, self._attachments(recipe), snapshot=True)
        source = sut.read(data)
        return self._summary(self._store_source(data, source), source)

    @staticmethod
    def _appearance(v, custom):
        # Skip dormant controls when offering trial crosses: the hidden size
        # of a disabled spray or an automatic gap cannot change the stroke.
        active = [[ref[0] for ref in sut.refs(v.get(col))] if stroke.active(v, slot) else []
                  for slot, col in enumerate(stroke.cols)]
        if custom:
            active[0] = ['custom']
        b = stroke.paint_settings({'trial': dict(v=v, active=active, NodeInputOp=10)}, 'trial')
        # An enabled switch with zero amounts makes no visible change. Hidden
        # HSV graphs and the target should not create duplicate trial strokes.
        jitter = b['jitter']
        for i, name in enumerate(('hue', 'saturation', 'value', 'subColor')):
            if 'tip' not in jitter or not jitter['tip'][i]:
                b['pressure'].pop(name, None)
                b['dynamics'].pop(name, None)
        for kind in ('tip', 'stroke'):
            if not any(jitter.get(kind, ())):
                jitter.pop(kind, None)
        if not any(any(jitter.get(kind, ())[:3]) for kind in ('tip', 'stroke')):
            jitter.pop('target', None)
        sub_mix = any(jitter.get(kind) and jitter[kind][3] for kind in ('tip', 'stroke'))
        for channel in (b, b.get('secondary')):
            if not channel:
                continue
            for feature in ('texture', 'spray', 'mix', 'dual'):
                if channel.get(feature):
                    continue
                for k in list(channel):
                    if channel is b and sub_mix and k in ('mixPerceptual', 'mixLinearity'):
                        continue
                    if k.startswith(feature):
                        del channel[k]
            if not channel.get('mixPerceptual'):
                channel.pop('mixLinearity', None)
            if channel.get('tips'):
                channel.pop('hardness', None)
            else:
                for k in ('patternOrder', 'flipX', 'flipY', 'ribbon'):
                    channel.pop(k, None)
        return b, active

    def variations(self, recipe):
        """Mix only unlocked, effective differences. The active recipe, both
        sources and custom or hand-ordered tips stay untouched until selection.
        """
        a, b, original = self._recipe(recipe)
        if not b:
            raise ValueError('请先选择来源 B')
        selected = set(recipe.get('groups', []))
        fixed = set(recipe.get('locks', []))
        if recipe.get('combine', 'groups') != 'groups':
            fixed.update(('tip', 'dual'))
        if recipe.get('tip', 'source') != 'source' or recipe.get('tipOrder') or recipe.get('registered'):
            fixed.add('tip')
        if recipe.get('paperSource') or recipe.get('noTexture'):
            fixed.add('texture')
        if recipe.get('dualTipOrder') or recipe.get('dualTipSource') or recipe.get('dualPaperSource') or recipe.get('noDualTexture'):
            fixed.add('dual')
        if recipe.get('taper'):
            fixed.add('correction')

        def swap(keys):
            return dict(recipe, groups=sorted(selected.symmetric_difference(keys)))

        # Test one group at a time after applying manual overrides. This also
        # excludes a group whose only differing setting has been edited by hand.
        choices = []
        custom = recipe.get('tip') == 'custom'
        baseline = self._appearance(original, custom)
        for name in sorted(model.NAMES - fixed):
            candidate = self._recipe(swap([name]))[2]
            if self._appearance(candidate, custom) != baseline:
                choices.append(name)
        if not choices:
            raise ValueError('可变参数都相同或已锁定，请换一支来源或解锁参数组')
        rng = secrets.SystemRandom()
        indexes = range(1, 1 << len(choices))
        variants = []
        for mask in rng.sample(indexes, min(len(indexes), 4)):
            keys = [name for i, name in enumerate(choices) if mask & (1 << i)]
            variant = swap(keys)
            self._recipe(variant)
            variants.append(dict(groups=variant['groups'], changed=keys))
        return dict(variants=variants)

    def _local_materials(self, kind):
        """Index existing native references only. A search never enumerates files."""
        revision = (getattr(self.lib, 'key', None), getattr(self.lib, 'preview_key', None))
        if self._index_revision != revision:
            index = ({}, {})
            titles = {n['id']: n['name'] for n in (getattr(self.lib, 'live', None) or {}).get('nodes', [])}
            for uid, brush in self.lib.params.items():
                for slot, col in enumerate(stroke.cols):
                    try:
                        refs = sut.refs(brush.get('v', {}).get(col))
                    except ValueError:
                        continue
                    for ref in refs:
                        names = index[slot % 2].setdefault(ref[0], (ref, set()))[1]
                        if uid in titles:
                            names.add(titles[uid])
            owner = sut.Source({}, {}, {}, local=True)
            self._index = tuple({
                path: (safeio.sha(safeio.encode([revision, i, path]))[:32], owner, ref, ' '.join(sorted(names)))
                for path, (ref, names) in items.items()} for i, items in enumerate(index))
            self._index_revision = revision
        return self._index[kind]

    def _material_choices(self, recipe, slot):
        if type(slot) is not int or not 0 <= slot < len(stroke.cols):
            raise ValueError('请选择笔尖或纹理')
        a, b, v = self._recipe(recipe)
        attached, kind = self._attachments(recipe), slot % 2
        owners = self._owners(a, b, attached)
        result = {}
        # Put the chosen brush pair and their registered images first. Tokens
        # are resolved again against this recipe when the user confirms.
        for field, source in zip(('base', 'partner', *ATTACHMENTS), (a, b, *attached)):
            if not source:
                continue
            for variant in (source.current, source.initial):
                for col in stroke.cols[kind::2]:
                    for ref in sut.refs(variant.get(col)):
                        token = safeio.sha(safeio.encode([recipe[field], kind, ref[0]]))[:32]
                        result.setdefault(ref[0], (token, owners[ref[0]], ref, source.name))
        for path, entry in self._local_materials(kind).items():
            result.setdefault(path, entry)
        return v, owners, result.values()

    def palette(self, recipe, slot, query='', offset=0):
        if not isinstance(query, str) or len(query) > 128 or type(offset) is not int or offset < 0:
            raise ValueError('素材筛选条件无效')
        v, _, choices = self._material_choices(recipe, slot)
        q = query.strip().casefold()
        found = [x for x in choices if not q or q in x[2][2].casefold() or q in x[3].casefold()]
        items = []
        for key, source, ref, _ in found[offset:offset + PALETTE_PAGE]:
            try:
                src = self._picture(source, ref)
            except (ValueError, KeyError, OSError, SyntaxError):
                src = None
            name = ref[2].strip() or ('未命名纹理' if slot % 2 else '未命名笔尖')
            items.append(dict(key=key, name=name, src=src))
        count = len(sut.refs(v.get(stroke.cols[slot]))) if slot % 2 == 0 and stroke.active(v, slot) else 0
        return dict(items=items, total=len(found), limit=PALETTE_PAGE, current=count)

    def apply_materials(self, recipe, slot, keys, append=False):
        v, owners, choices = self._material_choices(recipe, slot)
        if (type(append) is not bool or not isinstance(keys, list) or not 1 <= len(keys) <= sut.MAX_ASSETS
                or any(not isinstance(k, str) or not LOCAL_ID.fullmatch(k) for k in keys)
                or (slot % 2 and (append or len(keys) != 1))):
            raise ValueError(f'请选择一张纹理或最多 {sut.MAX_ASSETS} 个笔尖')
        lookup = {key: (owner, ref) for key, owner, ref, _ in choices}
        selected = []
        if append:
            refs = sut.refs(v.get(stroke.cols[slot])) if stroke.active(v, slot) else []
            if not refs or len(refs) + len(keys) > sut.MAX_ASSETS:
                raise ValueError(f'请在已有图像笔尖后追加，总数最多 {sut.MAX_ASSETS} 个')
            selected.extend((owners[ref[0]], ref) for ref in refs)
        for key in keys:
            if key not in lookup:
                raise ValueError('素材列表已变化，请重新选择')
            selected.append(lookup[key])

        # Freeze a small, standalone donor at selection time. This retains
        # multi-file catalogs and keeps all future edits independent of the
        # originating brush, installed library, and selection order.
        materials, total = {}, 0
        for owner, ref in selected:
            if ref[0] in materials:
                continue
            row = self._material(owner, ref, True)
            total += len(row['FileData'])
            if total > sut.MAX_FILE - sut.MIB:
                raise ValueError('选中的原生素材过大，请减少数量')
            materials[ref[0]] = row
        seed = model.blank()
        value = dict(seed.current)
        value[stroke.cols[slot % 2]] = sut.encode_refs([ref for _, ref in selected])
        if not slot % 2:
            value['BrushUsePatternImage'] = 1
        data = sut.write('纹理' if slot % 2 else '笔尖', seed.node, value, value,
                         list(materials.values()), snapshot=True)
        result = dict(recipe)
        result[ATTACHMENTS[slot]] = self._store_source(data, sut.read(data))
        if slot == 0:
            result['tip'] = 'source'
            if result.get('combine') == 'tips':
                result['combine'] = 'groups'
        if slot >= 2:
            result['values'] = dict(result.get('values', {}), UseDualBrush=1)
        if slot % 2:
            result.pop('noDualTexture' if slot == 3 else 'noTexture', None)
        else:
            result.pop('dualTipOrder' if slot else 'tipOrder', None)
        self._recipe(result)
        return dict(recipe=result)

    def preview(self, recipe):
        a, b, v = self._recipe(recipe)
        owners = self._owners(a, b, self._attachments(recipe))
        assets, names, missed = [], [], 0
        sequences = {}
        records = [sut.refs(v.get(col)) if stroke.active(v, slot) else []
                   for slot, col in enumerate(stroke.cols)]
        unique = len({item[0] for refs in records for item in refs})
        edge = min(384, int((16 * sut.MIB / max(unique, 1)) ** .5))
        pictures = {}
        for slot, refs in enumerate(records):
            urls, labels = [], []
            if slot == 0 and recipe.get('tip') == 'custom':
                urls.append('custom')
                labels.append('自绘笔尖')
            elif stroke.active(v, slot):
                entries = []
                if slot % 2 == 0:
                    sequences['dualTipOrder' if slot else 'tipOrder'] = entries
                for ref in refs:
                    entries.append(dict(name=ref[2], src=None))
                    try:
                        if ref[0] not in pictures:
                            pictures[ref[0]] = self._picture(owners[ref[0]], ref, edge)
                        urls.append(pictures[ref[0]])
                        entries[-1]['src'] = urls[-1]
                        labels.append(ref[2])
                    except (ValueError, KeyError, OSError, SyntaxError):
                        missed += 1
            assets.append(urls)
            names.append(labels)
        dpi = recipe.get('previewDpi', 254)
        # Only the pad and the pixel-based ABR bridge use document DPI.
        # Preserve every native unit and floating-point value in SUT exports.
        origin = b.current if b and 'size' in recipe.get('groups', []) else a.variant(recipe.get('initial'))
        reset = stroke.aspx(origin.get('BrushSize'), origin.get('BrushSizeUnit'), dpi)
        item = dict(v=dict(v, _previewDpi=dpi), active=assets, NodeInputOp=a.node['NodeInputOp'])
        settings = stroke.paint_settings({'workshop': item}, 'workshop')
        return dict(brush=settings, resetSize=reset, previewDpi=dpi, assets=assets, labels=names, missing=missed, sequences=sequences,
                    sequenceFit=sut.sequence_fit(v), exportWarning=sut.sequence_warning(v),
                    baseName=a.name, partnerName=b.name if b else '',
                    hasInitial=bool(a.initial.get('BrushSize')), **model.panel(v))

    def _collect(self, materials, a, b, v, initial, attachments=()):
        owners = self._owners(a, b, attachments)
        total = sum(len(x['FileData']) for x in materials.values())
        for variant in (v, initial):
            for ref in sut.referenced(variant):
                key = ref[0]
                if key not in owners:
                    raise ValueError('找不到笔尖来源')
                if key in materials:
                    # Each tool owns a separate material table. Repeated
                    # sequence positions and the reset variant share one row.
                    continue
                row = self._material(owners[key], ref, True)
                total += len(row['FileData'])
                if total > sut.MAX_FILE - sut.MIB or len(materials) >= sut.MAX_ASSETS:
                    raise ValueError('笔尖或纹理总量超限，请减少素材数量')
                materials[key] = row

    def _package(self, name, a, b, v, initial, attachments=(), *, snapshot=False):
        materials = {}
        self._collect(materials, a, b, v, initial, attachments)
        return sut.write(name, a.node, v, initial, list(materials.values()),
                         max(a.version, b.version if b else 0), snapshot=snapshot)

    def _group_package(self, recipe, selected):
        if (not isinstance(selected, list) or not 1 <= len(selected) <= sut.MAX_TOOLS or
                any(not isinstance(key, str) for key in selected) or len(set(selected)) != len(selected)):
            raise ValueError('请选择 1 至 128 支不同的笔刷')
        brushes, materials = [], []
        size = 0
        names = set()
        for key in selected:
            item = recipe if key == 'current' else self.open(key)['recipe']
            if item.get('tip') == 'custom':
                raise ValueError('先将自绘笔尖接回 .sut，再加入工具组')
            a, b, v = self._recipe(item)
            attachments = self._attachments(item)
            # CSP indexes material rows per child. Shared tips must be repeated
            # for each child or they become circles on a clean installation.
            part = {}
            self._collect(part, a, b, v, v, attachments)
            size += sum(len(row['FileData']) for row in part.values())
            if size > sut.MAX_FILE - sut.MIB or len(materials) + len(part) > sut.MAX_ASSETS:
                raise ValueError('工具组素材总量超限，请减少笔刷数量')
            materials.extend(dict(row, NodeIndexForMaterial=len(brushes)) for row in part.values())
            label = name = sut.clean_name(item.get('name'))
            number = 1
            while label in names:
                number += 1
                suffix = ' (' + str(number) + ')'
                label = name[:96 - len(suffix)] + suffix
            names.add(label)
            brushes.append(sut.Source(dict(a.node, NodeName=label), v, v,
                                      version=max(a.version, b.version if b else 0)))
        return sut.write_group(brushes, materials)

    def export(self, recipe, kind, png=None, selected=None, group_name=None):
        name = sut.clean_name(recipe.get('name') if isinstance(recipe, dict) else None)
        a, b, v = self._recipe(recipe)
        custom = recipe.get('tip') == 'custom'
        if kind == 'sutg':
            name = sut.clean_name(group_name)
            data = self._group_package(recipe, selected)
        elif kind == 'sut':
            if custom:
                raise ValueError('先将自绘笔尖作为 ABR 载入 CSP，再导出 .sut 并接回笔尖')
            data = self._package(name, a, b, v, v, self._attachments(recipe))
        elif kind in ('abr', 'png') and custom:
            mask = _source_png(png)
            if kind == 'abr':
                data = abr.write(name, mask, dict(v, _previewDpi=recipe.get('previewDpi', 254)))
            else:
                image = stroke.Image.new('RGBA', mask.size, (0, 0, 0, 0))
                image.putalpha(mask)
                data = stroke.png(image)
        else:
            raise ValueError('该笔尖不支持所选格式')
        folder = self._dir('exports', True) / safeio.stamp_name()
        folder.mkdir()
        path = folder / (_reference_name(name) + '.' + kind)
        safeio.atomic(path, data)
        self.last_export = path
        return dict(file=path.name, folder=str(folder), size=len(data), sha256=safeio.sha(data))

    def reveal(self):
        path = self.last_export
        if not path or not path.is_relative_to(self._dir('exports')):
            raise ValueError('请先导出笔刷')
        _require_dir(path.parent)
        safeio.guard(path)
        explorer = Path(os.environ['WINDIR']) / 'explorer.exe'
        subprocess.Popen([str(explorer), '/select,', str(path)], close_fds=True)
        return dict(file=path.name)

    def save(self, recipe, png):
        a, b, _ = self._recipe(recipe)
        snapshot = dict(recipe, name=sut.clean_name(recipe.get('name')))
        tip_key = None
        if recipe.get('tip') == 'custom':
            _source_png(png)
            raw = base64.b64decode(png.split(',', 1)[1], validate=True)
            tip_key = safeio.sha(raw)
            self._persist(tip_key + '.png', raw)
        # A saved recipe must reopen even if a live brush is moved or removed.
        for field, source in (('base', a), ('partner', b), *zip(ATTACHMENTS, self._attachments(recipe))):
            if source and (source.local or any(ref[0] not in source.materials
                                               for var in (source.current, source.initial)
                                               for ref in sut.referenced(var))):
                data = self._package(source.name, source, None, source.current, source.initial, snapshot=True)
                snapshot[field] = self._store_source(data, sut.read(data))
        key = safeio.stamp_name() + '-' + secrets.token_hex(4)
        record = dict(schema=2, recipe=snapshot, tipKey=tip_key)
        safeio.atomic(self._dir('projects', True) / (key + '.json'), safeio.encode(record))
        return dict(id=key, name=snapshot['name'], projects=self.projects())

    def projects(self):
        folder = self._dir('projects')
        result = []
        cache = {}
        if folder.is_dir():
            for path in sorted(folder.glob('*.json'), reverse=True):
                if not PROJECT_ID.fullmatch(path.stem):
                    continue
                try:
                    safeio.guard(path)
                    stat = path.stat()
                    token = (path.stem, stat.st_mtime_ns, stat.st_size)
                    meta = self._projects.get(token)
                    if meta is None:
                        item = json.loads(self._read(path, 4 * sut.MIB))
                        if not isinstance(item, dict) or item.get('schema') not in (1, 2):
                            continue
                        name = sut.clean_name(item['recipe']['name'])
                        when = datetime.strptime(path.stem[:15], '%Y%m%d-%H%M%S')
                        meta = dict(id=path.stem, name=name, date=when.strftime('%Y-%m-%d %H:%M:%S'),
                                    ready=item['recipe'].get('tip') != 'custom')
                    cache[token] = meta
                    result.append(meta)
                except (ValueError, OSError, KeyError, TypeError, RecursionError):
                    continue
        self._projects = cache
        return result

    def open(self, key):
        if not isinstance(key, str) or not PROJECT_ID.fullmatch(key):
            raise ValueError('笔刷配方编号无效')
        record = json.loads(self._read(self._dir('projects') / (key + '.json'), 4 * sut.MIB))
        if not isinstance(record, dict) or record.get('schema') not in (1, 2):
            raise ValueError('无法识别这个配方版本')
        recipe = record.get('recipe')
        a, b, _ = self._recipe(recipe)
        sut.clean_name(recipe.get('name'))
        png = None
        if recipe.get('tip') == 'custom':
            if record['schema'] == 1:
                png = record.get('png')
            else:
                token = record.get('tipKey')
                if not isinstance(token, str) or not TIP_ID.fullmatch(token):
                    raise ValueError('配方中的笔尖编号无效')
                raw = self._read(self._dir('sources') / (token + '.png'), 3 * sut.MIB)
                if safeio.sha(raw) != token:
                    raise ValueError('笔尖快照已变化')
                png = 'data:image/png;base64,' + base64.b64encode(raw).decode('ascii')
            _source_png(png)
        return dict(recipe=recipe, png=png, baseName=a.name, partnerName=b.name if b else '')

    def command(self, body):
        cmd = body['cmd']
        recipe = body.get('recipe')
        if cmd == 'workshop_list':
            return dict(projects=self.projects())
        if cmd == 'workshop_sample':
            return self.sample(body.get('key'), body.get('index'))
        if cmd == 'workshop_donor':
            return self.project_source(body.get('id'))
        if cmd == 'workshop_variations':
            return self.variations(recipe)
        if cmd == 'workshop_palette':
            return self.palette(recipe, body.get('slot'), body.get('query', ''), body.get('offset', 0))
        if cmd == 'workshop_materials':
            return self.apply_materials(recipe, body.get('slot'), body.get('keys'), body.get('append', False))
        if cmd == 'workshop_preview':
            return self.preview(recipe)
        if cmd == 'workshop_save':
            return self.save(recipe, body.get('png'))
        if cmd == 'workshop_open':
            return self.open(body.get('id'))
        if cmd == 'workshop_export':
            return self.export(recipe, body.get('format'), body.get('png'),
                               body.get('selected'), body.get('groupName'))
        if cmd == 'workshop_reveal':
            return self.reveal()
        raise ValueError('未知的工坊操作')
