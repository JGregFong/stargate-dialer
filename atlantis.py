"""Atlantis keypad, animated address slots, and static Pegasus gate artwork."""
import math
from pathlib import Path
from string import ascii_lowercase, ascii_uppercase

import pygame

from gate_art import draw_chevron
from offworld import can_travel
from pegasus import TILE_ANGLE
from pegasus_database import GLYPH_NAMES
from themes import ATLANTIS_GLYPHS
from ui_geometry import CENTER, CHEVRON_ANGLES, ORIGIN_ANGLE, WHITE

KEYBOARD_SIZE = (980, 550)
DHD_WINDOW_SIZE = (1176, 660)
FONT_PATH = Path(__file__).with_name('atlantis-glyphs.ttf')
ORIGIN = 'E'  # Subido
LETTERS = ascii_lowercase + ascii_uppercase[:10]
# Exchange the old provisional origin artwork with Subido without renumbering
# the other symbols used by existing simulator addresses.
GLYPH_IDS = dict(zip(LETTERS.replace('y', '').replace(ORIGIN, 'y'), ATLANTIS_GLYPHS))
GLYPH_IDS[ORIGIN] = 0
GLYPH_LETTERS = {glyph_id: letter for letter, glyph_id in GLYPH_IDS.items()}
KEY_ROWS = (
    'gtvHr',      # Arami, Olavii, Elenami, Sibbron, Hacemill
    'fioapwx',    # Ca Po, Illume, Zamilloz, Earth, Danami, Sandovi, Dawnre
    'ldqI JnEu',  # Lenchan, Amiwill, Salma, Once El, center, Laylox, Ecrumig, Subido, Roehi
    'myhzkFDAb',  # Alura, Aldeni, Aaxel, Recktic, Avoniv, Bydo, Zeo, Poco Re, Tahnan
    'jCeBscG',    # Ramnon, Gilltin, Acjesis, Abrin, Hamlinto, Setas, Robandus
)
# The labelled chart shows a different Dawnre outline from the font's x glyph.
DAWNRE_PATHS = (
    ((11, 37), (74, 111), (85, 58), (125, 33), (190, 78), (179, 148),
     (114, 184), (159, 206), (70, 210)),
    ((231, 51), (247, 100), (283, 131), (304, 62)),
    ((212, 173), (267, 223), (172, 237)),
)
SPAWN_HOLD_SECONDS = .25
FLIGHT_SECONDS = .24
TRANSFER_SECONDS = SPAWN_HOLD_SECONDS + FLIGHT_SECONDS
ACCENT = (107, 225, 255)
CHEVRON_PALETTE = ((28, 59, 91), ACCENT)


class GlyphOutline:
    def __init__(self, points, inset=1, padding=3):
        self.center = pygame.Vector2(sum(x for x, _ in points)/len(points),
                                     sum(y for _, y in points)/len(points))
        self.points = tuple(self.center.lerp(point, inset) for point in points)
        self.padding = padding

    def collidepoint(self, point):
        sides = [(b-a).cross(point-a) for a, b in zip(self.points, self.points[1:]+self.points[:1])]
        return min(sides) >= 0 or max(sides) <= 0

    def glyph_scale(self, size):
        """Fit a centered glyph rectangle inside the padded edges."""
        width, height = size
        scales = []
        for a, b in zip(self.points, self.points[1:]+self.points[:1]):
            edge = b-a
            clearance = abs(edge.cross(self.center-a)) - self.padding*edge.length()
            rectangle_extent = (abs(edge.y)*width + abs(edge.x)*height)/2
            scales.append(clearance/rectangle_extent)
        return min(scales)


class Triangle(GlyphOutline):
    def __init__(self, points, inset=.88, corner_radius=12):
        super().__init__(points, inset, padding=5)
        if not corner_radius:
            return
        corners = self.points
        rounded = []
        for index, corner in enumerate(corners):
            start = corner + (corners[index-1]-corner).normalize()*corner_radius
            end = corner + (corners[(index+1) % len(corners)]-corner).normalize()*corner_radius
            for step in range(9):
                t = step/8
                rounded.append(start.lerp(corner, t).lerp(corner.lerp(end, t), t))
        self.points = tuple(rounded)


def keypad():
    # The five rows cut the three corners from a seven-unit triangular grid.
    half_width, height = 49, 85
    keys = []
    for row, letters in enumerate(KEY_ROWS):
        top = 76 + row*height
        for column, letter in enumerate(letters):
            x = 263 + (column-(len(letters)-1)/2)*half_width
            up = (column + (row >= 3)) % 2 == 0
            points = ((x, top), (x+half_width, top+height), (x-half_width, top+height)) if up else (
                (x, top+height), (x-half_width, top), (x+half_width, top))
            keys.append((Triangle(points, inset=.79, corner_radius=0),
                         None if letter == ' ' else GLYPH_IDS[letter]))
    return keys


KEYS = keypad()
HUB = (785, 195)
RIM = tuple((HUB[0]+92*math.cos(math.radians(angle)),
             HUB[1]+92*math.sin(math.radians(angle))) for angle in range(0, 360, 60))
SLOTS = tuple(Triangle((HUB, RIM[index], RIM[(index+1) % 6]))
              for index in (1, 0, 5, 4, 3, 2))
SLOT_7_Y = SLOTS[-1].center.y
EXTRA_SLOT = Triangle(((650, SLOT_7_Y-53), (696, SLOT_7_Y+26.5), (604, SLOT_7_Y+26.5)))
FINAL = Triangle(((579, 112), (671, 112), (625, 192)))


class PegasusGlyphs:
    def __init__(self):
        self.font = None
        self.images = {}

    def draw(self, canvas, glyph_id, center, color, fit=41, outline=None):
        if self.font is None:
            self.font = pygame.font.Font(str(FONT_PATH) if FONT_PATH.is_file() else None, 84)
        key = (glyph_id, color, fit, outline)
        if key not in self.images:
            letter = GLYPH_LETTERS[glyph_id]
            if letter == 'x':
                source = pygame.Surface((320, 250), pygame.SRCALPHA)
                for path in DAWNRE_PATHS:
                    pygame.draw.lines(source, color, False, path, 9)
                    for point in path:
                        pygame.draw.circle(source, color, point, 10)
            else:
                source = self.font.render(letter, True, color)
            source = source.subsurface(source.get_bounding_rect())
            scale = fit / max(source.get_size())
            if outline is not None:
                scale = min(scale, outline.glyph_scale(source.get_size()))
            self.images[key] = pygame.transform.smoothscale(
                source, tuple(max(1, round(value*scale)) for value in source.get_size()))
        image = self.images[key]
        canvas.blit(image, image.get_rect(center=center))


class AtlantisKeyboard:
    def __init__(self):
        self.glyph = PegasusGlyphs().draw
        self.flights = {}
        self.address = ()
        self.dial_id = None

    def draw(self, keyboard, now):
        ui, d, visual = keyboard.ui, keyboard.dialer, keyboard.visual
        ui.canvas.fill(d.theme.background)
        ui.mouse = keyboard.keyboard_mouse
        ui.buttons = []
        keyboard.hover = None
        pygame.draw.line(ui.canvas, (65, 62, 100), (42, 57), (938, 57))

        show_address = visual.show_address(d)
        address = tuple(d.selected) if show_address else ()
        if self.dial_id != d.dial_id or address[:len(self.address)] != self.address:
            self.flights.clear()
            self.address = ()
        self.dial_id = d.dial_id
        for index in range(len(self.address), len(address)):
            self.flights[index] = max(now, self.flights.get(index-1, now-TRANSFER_SECONDS)+TRANSFER_SECONDS)
        self.address = address
        origin = show_address and d.origin_selected
        origin_arrived = origin and now >= self.flights.get(len(address)-1, now-TRANSFER_SECONDS)+TRANSFER_SECONDS
        ready = (d.state in ('dialing', 'ready') and len(d.sequence) == d.symbol_count
                 and not d.activation_requested)
        accepting = d.state in ('idle', 'dialing', 'dhd_wait') and not visual.busy

        for triangle, glyph_id in KEYS:
            if glyph_id is None:
                action = 'dial' if ready else 'shutdown'
                enabled = not visual.busy and (ready or d.state not in ('idle', 'failed'))
                enabled = enabled and not (d.state == 'connected' and visual.activation_locked)
                selected = d.activation_requested
            else:
                action = glyph_id
                enabled = accepting and d.can_select_glyph(glyph_id)
                selected = origin if glyph_id == 0 else glyph_id in address
            hovered = glyph_id is not None and triangle.collidepoint(ui.mouse)
            if hovered:
                keyboard.hover = glyph_id
            hot = hovered and enabled
            fill = ((31, 82, 111) if selected else (57, 45, 97) if hot
                    else (34, 28, 66) if glyph_id is None else (25, 23, 53))
            edge = ACCENT if selected else (192, 163, 255) if hot else (101, 84, 150)
            pygame.draw.polygon(ui.canvas, fill, triangle.points)
            pygame.draw.polygon(ui.canvas, edge, triangle.points, 2)
            if glyph_id is not None:
                color = ACCENT if selected else (185, 166, 230) if enabled else (112, 98, 157)
                self.glyph(ui.canvas, glyph_id, triangle.center, color, outline=triangle)
            ui.buttons.append((triangle, action, enabled))

        slots = (*SLOTS, EXTRA_SLOT) if len(address) > len(SLOTS) else SLOTS
        for index, slot in enumerate((*slots, FINAL)):
            pygame.draw.polygon(ui.canvas, (20, 29, 62), slot.points)
            pygame.draw.polygon(ui.canvas, (78, 111, 160), slot.points, 2)
            center = slot.center
            if index < len(address) and now >= self.flights[index]+TRANSFER_SECONDS:
                self.glyph(ui.canvas, address[index], center, ACCENT)
            elif slot is FINAL and origin_arrived:
                self.glyph(ui.canvas, 0, center, ACCENT)
        for index, glyph_id in enumerate(address):
            elapsed = now-self.flights[index]
            if 0 <= elapsed < TRANSFER_SECONDS:
                progress = max(0, (elapsed-SPAWN_HOLD_SECONDS)/FLIGHT_SECONDS)
                eased = progress*progress*(3-2*progress)
                self.glyph(ui.canvas, glyph_id, FINAL.center.lerp(slots[index].center, eased), ACCENT)

        message = d.message

        ui.centered_slot_text(message, pygame.Rect(503, 347, 444, 40), 347, 16, WHITE)
        ui.button((722, 416, 176, 40), 'TRAVEL', 'travel', can_travel(d))
        if keyboard.hover is not None:
            glyph_id = keyboard.hover
            name = GLYPH_NAMES[GLYPH_LETTERS[glyph_id]]
            ui.centered_slot_text(f'GLYPH {glyph_id:02} / {name.upper()}',
                                  pygame.Rect(503, 478, 444, 30), 478, 18, WHITE)
        keyboard.keyboard_buttons = ui.buttons[:]


def tile_outline(angle, inner, outer):
    def point(radius, degrees):
        radians = math.radians(degrees-90)
        return (CENTER[0]+radius*math.cos(radians), CENTER[1]+radius*math.sin(radians))

    start, end = angle-4.4, angle+4.4
    return GlyphOutline((point(inner, start), point(inner, end),
                         point(outer, end), point(outer, start)))


GATE_CHEVRONS = (ORIGIN_ANGLE,) + CHEVRON_ANGLES
GATE_TILES = {angle: tile_outline(angle, 290, 320)
              for angle in range(ORIGIN_ANGLE, ORIGIN_ANGLE+360, TILE_ANGLE)}


def draw_gate(canvas, lights, track_glyphs, glyphs):
    """Draw a fixed segmented ring with blue Pegasus indicator lights."""
    for radius, color in ((342, (43, 54, 72)), (337, (114, 133, 151)),
                          (328, (52, 64, 82)), (300, (32, 46, 65)),
                          (278, (124, 145, 164)), (273, (29, 49, 73)), (268, (0, 0, 0))):
        pygame.draw.circle(canvas, color, CENTER, radius)
    for angle, tile in GATE_TILES.items():
        pygame.draw.polygon(canvas, (71, 91, 112), tile.points)
        if angle in track_glyphs:
            glyph_id, color = track_glyphs[angle]
            glyphs.draw(canvas, glyph_id, tile.center, color, fit=26, outline=tile)
    for angle in GATE_CHEVRONS:
        draw_chevron(canvas, angle, lit=lights.get(angle, 0),
                     palette=CHEVRON_PALETTE, scale=.78, mount_radius=353)
