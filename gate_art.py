"""Cached, stationary Milky Way gate artwork in screen-pixel coordinates."""
import math
import random
from functools import lru_cache
import pygame
from ui_geometry import CENTER, CHEVRON_ANGLES
from ring_motion import tile_angles

# Artwork corrections apply only to the offworld gate's glyph ring.
OFFWORLD_GATE_GLYPH_ROTATIONS = {
    2: 5,  # Virgo: counterclockwise.
    31: 30,  # Monoceros: counterclockwise.
    37: 120,  # Leo Minor: half turn, then 60 degrees clockwise.
    38: 40,  # Leo: counterclockwise.
}

# Gate-only intentional counters in the bundled font artwork.
GATE_GLYPH_OPENINGS = {
    0: ((.5, .2),),       # Earth's small circle
    2: ((.49, .37),),     # Virgo's central opening (blue in the reference)
    14: ((.55, .56),),    # Capricorn's large triangular center
    15: ((.5, .48),),     # Pisces Austrinus's large center
    22: ((.4, .62),),     # Triangulum
    25: ((.4, .68),),     # Cetus
    32: ((.55, .5),),     # Gemini
}


def ring_point(radius, angle):
    a = math.radians(angle - 90)
    return CENTER[0] + radius*math.cos(a), CENTER[1] + radius*math.sin(a)


def filled_gate_glyph(glyph, glyph_id, size, color):
    """Fill stroke bodies, preserving explicitly identified openings."""
    key = ('filled', glyph_id, size, tuple(color), glyph.origin_mark if glyph_id == 0 else None)
    if key in glyph.cache:
        return glyph.cache[key]
    # Resolve thin contours before reducing to the small gate-tile size.
    source = glyph.image(glyph_id, max(160, size), color)
    padded = pygame.Surface((source.get_width()+4, source.get_height()+4), pygame.SRCALPHA)
    padded.blit(source, (2, 2))
    # Padding connects every exterior region around the cropped font image.
    background = pygame.mask.from_surface(padded)
    background.invert()
    exterior = background.connected_component((0, 0))
    artwork_id = 39 if glyph_id == 0 and glyph.origin_mark == 'abydos' else glyph_id
    for x, y in GATE_GLYPH_OPENINGS.get(artwork_id, ()):
        seed = (2+round(x*(source.get_width()-1)), 2+round(y*(source.get_height()-1)))
        if background.get_at(seed):
            exterior.draw(background.connected_component(seed), (0, 0))
    exterior.invert()
    filled = exterior.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))
    # Retain the original antialiased contour outside the solid interior.
    filled.blit(padded, (0, 0))
    glyph.cache[key] = filled
    return filled


JEWEL_LIT = (230, 108, 43)
JEWEL_OFF = (76, 59, 72)
CHEVRON_CLAMP_ALPHA = 255  # 0 is transparent, 255 is opaque.


def chevron_light_color(off, light, lit_color=JEWEL_LIT):
    return tuple(round(a+(b-a)*light) for a, b in zip(off, lit_color))


def draw_chevron(surface, angle, lit=False, clamp_slide=0, *,
                 palette=(JEWEL_OFF, JEWEL_LIT), scale=1, mount_radius=366, clamp_alpha=None):
    """A broad, lowered clamp surrounds the narrower, projecting jewel."""
    # Rasterize the adjoining faces once in local orientation. Drawing each face
    # at its gate angle gives their shared edges different pixel-rounding errors.
    alpha = CHEVRON_CLAMP_ALPHA if clamp_alpha is None else clamp_alpha
    image, offset = chevron_art(round(float(lit), 3), round(clamp_slide, 3), palette, alpha)
    rotated = pygame.transform.rotozoom(image, -angle, scale) if angle % 360 or scale != 1 else image
    mounting_offset = pygame.Vector2(offset)*scale + (0, 366*scale-mount_radius)
    position = mounting_offset.rotate(angle) + CENTER
    surface.blit(rotated, rotated.get_rect(center=(round(position.x), round(position.y))))


@lru_cache(maxsize=128)
def chevron_art(light, slide, palette=(JEWEL_OFF, JEWEL_LIT), clamp_alpha=CHEVRON_CLAMP_ALPHA):
    """One shared set of face boundaries for every offworld chevron angle."""
    layer = pygame.Surface((1280, 960), pygame.SRCALPHA)
    draw_wings(layer, 0)
    assembly = pygame.Surface(layer.get_size(), pygame.SRCALPHA)
    if clamp_alpha == 255:
        draw_clamp(assembly, 0, light, slide, palette=palette)
    else:
        clamp = pygame.Surface(layer.get_size(), pygame.SRCALPHA)
        ribs = pygame.Surface(layer.get_size(), pygame.SRCALPHA)
        draw_clamp(clamp, 0, light, slide, palette=palette, rib_surface=ribs)
        clamp.set_alpha(clamp_alpha)
        assembly.blit(clamp, (0, 0))
        assembly.blit(ribs, (0, 0))
    draw_jewel(assembly, 0, light, palette=palette)
    # Mirror the right-hand raster, including the jewel's overlap, so diagonal
    # rounding cannot leave the left inner rail thicker than the right one.
    bounds = assembly.get_bounding_rect()
    right = assembly.subsurface((CENTER[0]+1, bounds.y,
                                 bounds.right-CENTER[0]-1, bounds.height)).copy()
    assembly.fill((0, 0, 0, 0), (0, 0, CENTER[0], assembly.get_height()))
    assembly.blit(pygame.transform.flip(right, True, False),
                  (2*CENTER[0]-bounds.right+1, bounds.y))
    layer.blit(assembly, (0, 0))
    bounds = layer.get_bounding_rect().inflate(6, 6)
    # Keep the rotation pivot on a whole pixel and leave filtering room at edges.
    bounds.width += bounds.width % 2
    bounds.height += bounds.height % 2
    offset = (bounds.centerx-CENTER[0], bounds.centery-CENTER[1])
    return layer.subsurface(bounds).copy(), offset


def chevron_geometry(surface, angle, lateral_scale):
    """Shorten inward from the fixed outer edge, along each chevron's own axes."""
    a = math.radians(angle)

    def p(x, radius):
        x *= lateral_scale * .81
        # Lower just the outer tops, blending to zero before the inward ends.
        top_drop = 5*max(0, min(1, (radius-320)/36))
        radius = 366 + (radius-366)*.62 - top_drop
        return (CENTER[0] + x*math.cos(a) + radius*math.sin(a),
                CENTER[1] + x*math.sin(a) - radius*math.cos(a))

    def face(color, points, width=0):
        pygame.draw.polygon(surface, color, [p(x, r) for x, r in points], width)

    return p, face


def draw_wings(surface, angle):
    """Raised metal shoulder plates taper outward along the gate's rim."""
    p, face = chevron_geometry(surface, angle, 1)
    for side in (-1, 1):
        def points(vertices):
            return [(side*x, radius) for x, radius in vertices]

        # A shallow curved crown meets a level lower edge at the fine outer tip.
        crest = [(31+77*i/20, 367-15*(i/20)**2) for i in range(21)]
        face((29, 35, 47), points([(27, 352), (108, 352), (108, 347), (28, 347)]))
        plate = crest + [(27, 352)]
        face((119, 132, 154), points(plate))
        face((170, 179, 196), points(plate), 1)
        face((77, 90, 113), points([(27, 352), (108, 352), (104, 349), (28, 349)]))
        # Shallow panel seams echo the triangular engraving on the prop.
        pygame.draw.line(surface, (88, 101, 124), p(side*45, 365), p(side*67, 353), 1)
        pygame.draw.line(surface, (88, 101, 124), p(side*33, 353), p(side*62, 361), 1)


def draw_clamp(surface, angle, lit=False, slide=0, *,
               palette=(JEWEL_OFF, JEWEL_LIT), rib_surface=None):
    """Broad straight-sided V housing with a short, flat lower foot."""
    project, _ = chevron_geometry(surface, angle, .927)

    def p(x, radius):
        # Use one linear projection so the ribs, channel, and frame share edges.
        px, py = project(x, radius)
        a = math.radians(angle)
        return px-slide*math.sin(a), py+slide*math.cos(a)

    def face(color, points, width=0):
        pygame.draw.polygon(surface, color, [p(x, r) for x, r in points], width)
    outer = [(-54, 352), (54, 352), (14, 263), (-14, 263)]
    face((16, 19, 24), [(-56, 351), (56, 351), (16, 258), (-16, 258)])
    face((67, 74, 88), outer)
    face((106, 115, 133), outer, 1)
    face((30, 35, 45), [(-29, 352), (29, 352), (6, 279), (-6, 279)])
    # Draw the inner faces before the ribs so each rib reaches the channel edge.
    for side in (-1, 1):
        face((149, 159, 179), [(side*31, 354), (side*23, 354),
                              (side*4, 279), (side*8, 279)])
    # Six ribs per side extend down the shoulders, leaving the inward tip bare.
    if rib_surface is None:
        rib_surface = surface
    rib_color = chevron_light_color(palette[0], lit, palette[1])
    for side in (-1, 1):
        for i in range(6):
            r = 347-i*9
            # Interpolate the housing edge at each end of the rib's depth.
            outside = 54-(352-r)*40/89
            outside_bottom = 54-(352-(r-4))*40/89
            # Begin the darkened section at the outer edge of the inner rail.
            inside = 31-(354-r)*23/75
            inside_bottom = 31-(354-(r-4))*23/75
            pygame.draw.polygon(rib_surface, rib_color,
                                [p(side*outside, r), p(side*inside, r),
                                 p(side*inside_bottom, r-4), p(side*outside_bottom, r-4)])
            pygame.draw.line(rib_surface, rib_color,
                             p(side*outside, r), p(side*inside, r), 1)
            # The inner extension slopes down slightly while the main rib stays level.
            drop = 1.5
            tip = 23-(354-(r-drop))*19/75
            tip_bottom = 23-(354-(r-4-drop))*19/75
            extension_color = tuple(round(c*.82) for c in rib_color)
            pygame.draw.polygon(rib_surface, extension_color,
                                [p(side*inside, r), p(side*tip, r-drop),
                                 p(side*tip_bottom, r-4-drop), p(side*inside_bottom, r-4)])
            pygame.draw.circle(rib_surface, (33, 38, 47), p(side*(outside-2), r-2), 1)
    # Join the inner rails at their feet with a matching-width bottom bevel.
    face((149, 159, 179), [(-8, 279), (8, 279), (4, 275), (-4, 275)])
    # Short grey facets sit within the light inner rails at the lower bend.
    for side in (-1, 1):
        face((99, 109, 129), [(side*5, 282), (side*6.5, 282),
                             (side*6, 277), (side*4.5, 277)])
    # Center seam in the bare inward foot, following the clamp's own axis.
    pygame.draw.line(surface, (39, 45, 58), p(0, 275), p(0, 263), 1)


def draw_jewel(surface, angle, lit=False, *, palette=(JEWEL_OFF, JEWEL_LIT)):
    """Raised jewel with a short outward extrusion and its own beveled sides."""
    project, base_face = chevron_geometry(surface, angle, .7)

    def p(x, radius):
        return project(x, radius+6)

    def face(color, points, width=0):
        pygame.draw.polygon(surface, color, [p(x, radius) for x, radius in points], width)

    # Join the original footprint to the raised face without widening the jewel.
    base_face((34, 29, 34), [(-30, 360), (30, 360), (30, 366), (-30, 366)])
    # Raised side rails and a flat lower lip frame the lens, leaving its top open.
    for side in (-1, 1):
        face((113, 124, 145), [(side*34, 364), (side*30, 364),
                              (side*8, 292), (side*13, 292)])
    face((113, 124, 145), [(-13, 292), (13, 292), (10, 288), (-10, 288)])
    # The broad upper cap is part of the same jewel, not a metallic strip.
    jewel = [(-30, 360), (30, 360), (26, 348), (10, 296), (7, 296),
             (0, 303), (-7, 296), (-10, 296), (-26, 348)]
    face(chevron_light_color(palette[0], lit, palette[1]), jewel)
    face((38, 42, 51), [(-7, 296), (0, 303), (7, 296), (4, 291), (0, 289), (-4, 291)])
    # A real bevel band follows the triangular notch underneath its fine outline.
    face((113, 124, 145), [(-8, 295), (0, 304), (8, 295),
                          (6, 296), (0, 301), (-6, 296)])
    # Open at the top: outline only the left side, bottom, and right side.
    border = [jewel[0]] + list(reversed(jewel[1:]))
    pygame.draw.lines(surface, (163, 169, 181), False,
                      [p(x, radius) for x, radius in border], 1)


def make_gate_image(ui, *, include_chevrons=True):
    image = pygame.Surface(ui.canvas.get_size(), pygame.SRCALPHA)
    # Raised concentric moldings surround the recessed glyph track.
    for radius, color, width in (
        (356, (28, 33, 43), 5), (352, (134, 143, 162), 3),
        (349, (68, 78, 97), 19), (331, (144, 152, 171), 3),
        (328, (35, 43, 58), 8), (321, (92, 101, 120), 36),
        (286, (151, 158, 176), 2), (284, (60, 70, 89), 13),
        (272, (135, 145, 166), 2), (270, (32, 39, 53), 3),
    ):
        pygame.draw.circle(image, color, CENTER, radius, width)
    # Paired arches and engraved panel divisions in the outer band.
    for i in range(180):
        angle = i*2
        pygame.draw.line(image, (35, 43, 59), ring_point(333, angle), ring_point(347, angle), 1)
        for base, height in ((333, 12), (333, 6)):
            arch = [ring_point(base+height*math.sin(math.pi*j/12), angle+j*2/12) for j in range(13)]
            pygame.draw.lines(image, (127, 138, 158), False, arch, 1)
        # Cross-braced lattice between the ornamental frieze and glyph track.
        pygame.draw.line(image, (141, 150, 167), ring_point(322, angle), ring_point(328, angle+2), 1)
        pygame.draw.line(image, (109, 120, 140), ring_point(328, angle), ring_point(322, angle+2), 1)
    for i in range(39):
        angle = i*360/39
        pygame.draw.circle(image, (27, 32, 44), ring_point(350, angle), 2)
        pygame.draw.circle(image, (163, 170, 184), ring_point(350, angle), 2, 1)
    for i in range(39):
        angle, start, end = tile_angles(i)
        # All 39 panels share the same radii and exact half-pitch boundaries.
        # The thin highlight sits inside the panel, without shifting its seam.
        for boundary, color in ((start, (32, 37, 48)), (start+.35, (151, 156, 166))):
            pygame.draw.line(image, color, ring_point(288, boundary), ring_point(320, boundary), 1)
        center = ring_point(303, angle)
        # Symbols follow their tiles around the ring, as on the physical prop.
        for color, offset in (((26, 31, 43), (1, 2)), ((166, 174, 191), (0, 0))):
            glyph = filled_gate_glyph(ui.glyph, i, 42, color)
            scale = min(29/glyph.get_width(), 28/glyph.get_height())
            glyph = pygame.transform.smoothscale(glyph, (max(1, round(glyph.get_width()*scale)),
                                                       max(1, round(glyph.get_height()*scale))))
            glyph = pygame.transform.rotate(glyph, -angle+OFFWORLD_GATE_GLYPH_ROTATIONS.get(i, 0))
            image.blit(glyph, glyph.get_rect(center=(center[0]+offset[0], center[1]+offset[1])))
    # Narrow inner vents and the zigzag engraving directly around the aperture.
    for i in range(195):
        angle = i*360/195
        pygame.draw.line(image, (20, 27, 40), ring_point(275, angle), ring_point(282, angle), 2)
        pygame.draw.line(image, (135, 146, 168), ring_point(275, angle+.3), ring_point(282, angle+.3), 1)
    zigzag = [ring_point(268 if i % 2 else 272, i*360/156) for i in range(157)]
    pygame.draw.lines(image, (126, 132, 146), False, zigzag, 1)
    # Fixed weathering: rebuilding the cache always produces the same surface.
    rng = random.Random(7143)
    for _ in range(650):
        radius, angle = rng.uniform(289, 319), rng.uniform(0, 360)
        pygame.draw.line(image, rng.choice(((105, 111, 123), (75, 81, 96))),
                         ring_point(radius, angle), ring_point(radius+rng.uniform(-3, 3), angle+.7), 1)
    if include_chevrons:
        for angle in (0,) + CHEVRON_ANGLES:
            draw_chevron(image, angle)
    return image
