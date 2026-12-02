"""Shared timing and tile routes for fixed-track Pegasus gates."""
from functools import cache

from ui_geometry import dialing_angles

TILE_ANGLE = 10
TILE_SECONDS = .10
LOCK_PAUSE_SECONDS = .15
MIN_GLYPH_TRAVEL = 270


@cache
def glyph_routes(symbol_count):
    """Alternate counterclockwise and clockwise routes between chevrons."""
    targets = dialing_angles(symbol_count)
    routes = []
    for index, (start, target) in enumerate(zip((0,) + targets, targets)):
        direction = -1 if index % 2 == 0 else 1
        span = ((target-start)*direction) % 360
        if span < MIN_GLYPH_TRAVEL:
            span += 360
        routes.append(tuple((start+offset*direction) % 360
                            for offset in range(0, span+TILE_ANGLE, TILE_ANGLE)))
    return tuple(routes)
