"""Deterministic orthogonal tile alternatives with protected shared borders."""

from bisect import bisect_right
from hashlib import blake2s
from itertools import accumulate
from math import gcd


RIM = 2


def _rim_points(width, height):
    sides = (*range(RIM), *range(width - RIM, width))
    for y in range(height):
        xs = range(width) if y < RIM or y >= height - RIM else sides
        for x in xs:
            yield x, y


def _weighted_pool(token, names, overrides):
    if not isinstance(overrides, dict):
        raise ValueError(f"tilemap.variant_weights[{token!r}] must be an object keyed by participating def")
    for name, weight in overrides.items():
        if name not in names:
            raise ValueError(f"tilemap.variant_weights[{token!r}] def {name!r} is not in that variant group")
        if type(weight) is not int or not 1 <= weight <= 1000:
            raise ValueError(f"tilemap.variant_weights[{token!r}] def {name!r} needs an integer from 1 to 1000")
    weights = [overrides.get(name, 1) for name in names]
    divisor = gcd(*weights)
    return names, tuple(accumulate(weight // divisor for weight in weights))


def prepare_variants(op, mode, mapping, defs, size):
    """Check variants before any cells are drawn; base is always eligible."""
    if "variants" not in op:
        for key in ("variant_seed", "variant_weights"):
            if key in op:
                raise ValueError(f"tilemap.{key} requires variants")
        return {}, 0
    if mode != "ortho":
        raise ValueError("tilemap.variants requires ortho mode")
    groups = op["variants"]
    if not isinstance(groups, dict) or not groups:
        raise ValueError("tilemap.variants must map tile tokens to nonempty lists of alternate defs")
    weights = op.get("variant_weights", {})
    if not isinstance(weights, dict):
        raise ValueError("tilemap.variant_weights must map tile tokens to weight objects")
    for token in weights:
        if token not in groups:
            raise ValueError(f"tilemap.variant_weights token {token!r} has no variant group")
    seed = op.get("variant_seed", 0)
    if type(seed) is not int or not -(2**63) <= seed < 2**63:
        raise ValueError("tilemap.variant_seed must be a signed 64-bit integer")
    width, height = size
    if min(size) <= 2 * RIM:
        raise ValueError("tilemap.variants needs tiles at least 5x5 to protect a 2px rim")

    pools = {}
    for token, alternatives in groups.items():
        if not isinstance(token, str) or not token or token == "." or token.split() != [token]:
            raise ValueError("tilemap.variants keys must be nonempty tile tokens; '.' is reserved")
        if (not isinstance(alternatives, list) or not alternatives
                or any(not isinstance(name, str) or not name for name in alternatives)):
            raise ValueError(f"tilemap.variants[{token!r}] needs a nonempty list of def names")
        base = mapping.get(token, token)
        names = [base, *alternatives]
        if len(set(names)) != len(names):
            raise ValueError(f"tilemap.variants[{token!r}] repeats a def; the base is already included")
        tiles = []
        for name in names:
            if name not in defs:
                raise ValueError(f"tilemap.variants[{token!r}] references unknown def {name!r}")
            tile = defs[name]
            if (tile.width, tile.height) != size:
                raise ValueError(f"tilemap.variants[{token!r}] def {name!r} needs exactly {width}x{height} pixels")
            tiles.append(tile)
        reference = tiles[0]
        for name, tile in zip(alternatives, tiles[1:], strict=True):
            for x, y in _rim_points(width, height):
                before, after = reference.get_pixel(x, y), tile.get_pixel(x, y)
                if before != after and (before[3] or after[3]):
                    raise ValueError(f"tilemap.variants[{token!r}] def {name!r} changes the protected "
                                     f"2px rim of {base!r} at ({x},{y}); edit the interior instead")
        pools[token] = _weighted_pool(token, names, weights.get(token, {}))
    return pools, seed


def choose_variant(pool, seed, x, y, token):
    """Cell-local hashing keeps adjacent cells stable when unrelated rows edit."""
    key = f"{seed}:{x}:{y}:{token}".encode("utf-8")
    hashed = blake2s(key, digest_size=8).digest()
    names, ends = pool
    return names[bisect_right(ends, int.from_bytes(hashed, "big") % ends[-1])]
