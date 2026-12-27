"""Compare a workshop export with its CSP re-export without logging user data."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import stroke
from brushworkshop import sut


def read(path):
    if not path.is_file() or path.stat().st_size > sut.MAX_FILE:
        raise ValueError('Expected a .sut or .sutg within the workshop size limit')
    with path.open('rb') as handle:
        return sut.read_collection(handle.read(sut.MAX_FILE + 1))


def normalized(key, value):
    # CSP 5 expands a 44-byte legacy header. When speed is enabled its
    # formerly implicit graph becomes an explicit, descending straight line.
    if key.endswith('Effector') and isinstance(value, bytes) and stroke.u(value, 0) == 44:
        graph = struct.pack('>3I4d', 12, 2, 16, 0, 1, 1, 0) if stroke.flags(value) & 64 else b''
        return (struct.pack('>I', 48) + value[4:44] + struct.pack('>I', len(graph))
                + value[44:] + graph)
    return value


def layers(source, variant, key, digests):
    sequence = []
    for ref in sut.refs(variant.get(key)):
        path = ref[0]
        if path not in source.materials:
            raise ValueError('Missing embedded layer, cannot verify the native round trip')
        if path not in digests:
            layer = sut._archive_assets(source.materials[path][0])[1]
            digests[path] = sha256(layer).digest()
        sequence.append(digests[path])
    return sequence


def compare(before, after, *, initial=False):
    if (before.skipped or after.skipped or before.group != after.group
            or len(before.brushes) != len(after.brushes)):
        raise ValueError('Tool count, group type or supported tool coverage differs')
    total = Counter(tools=len(before.brushes))
    changed = Counter()
    for a, b in zip(before.brushes, after.brushes, strict=True):
        total['renamed'] += a.name != b.name
        for key in ('NodeInputOp', 'NodeOutputOp', 'NodeRangeOp'):
            if a.node.get(key) != b.node.get(key):
                changed[key] += 1
        cache_a, cache_b = {}, {}
        for which in (('current', 'initial') if initial else ('current',)):
            left, right = getattr(a, which), getattr(b, which)
            for key in (left.keys() | right.keys()) - {'VariantID', *stroke.cols}:
                x, y = left.get(key), right.get(key)
                if x == y:
                    continue
                if key == 'VariantShowParam':
                    total['display_settings'] += 1
                elif normalized(key, x) == normalized(key, y):
                    total['legacy_headers'] += 1
                else:
                    changed[f'{which}.{key}'] += 1
            for key in stroke.cols:
                first = layers(a, left, key, cache_a)
                last = layers(b, right, key, cache_b)
                total[which + '_references'] += len(first)
                if first != last:
                    changed[f'{which}.{key}'] += 1
    return total, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workshop', type=Path)
    parser.add_argument('reexport', type=Path)
    parser.add_argument('--initial', action='store_true', help='Also compare reset settings')
    args = parser.parse_args()
    counts, different = compare(read(args.workshop), read(args.reexport), initial=args.initial)
    print(dict(counts))
    if different:
        print('Differences by field', sorted(different.items()))
        raise SystemExit(1)
    print('PASS drawing parameters and ordered native layers')


if __name__ == '__main__':
    main()
