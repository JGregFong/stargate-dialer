"""Offworld gate rendering; does not call into the Earth console renderer."""
import pygame
from atlantis import ACCENT, GLYPH_LETTERS, PegasusGlyphs, draw_gate
from pegasus import glyph_routes
from gate_drawing import GateDrawing
from gate_art import make_gate_image, draw_chevron
from ui_geometry import CENTER, CHEVRON_ANGLES, HORIZON_RADIUS, GATE_SCALE, dialing_angles
from offworld import can_travel


class OffworldRenderer(GateDrawing):
    horizon_radius = 268
    horizon_feather = round(70*GATE_SCALE*268/HORIZON_RADIUS)

    def __init__(self, *, ui, dialer, visual, settings, track_rotation):
        self.ui, self.dialer, self.visual = ui, dialer, visual
        self.settings, self.track_rotation = settings, track_rotation
        self.gate_image = None
        self.ring_image = None
        sources = [ui.glyph.image(i, 215) for i in range(39)]
        self.slot_reference_size = (max(s.get_width() for s in sources), max(s.get_height() for s in sources))
        self.event_horizon = None
        self.pegasus_glyphs = PegasusGlyphs()

    def reset(self, visual):
        self.visual = visual
        self.gate_image = self.ring_image = None

    def draw(self, now):
        ui, d = self.ui, self.dialer
        self.visual.update(now)
        ui.canvas.fill(d.theme.background)
        ui.buttons = []
        locked = self.visual.closing_chevrons if self.visual.horizon_closing else d.locked
        symbol_count = d.symbol_count
        if d.pegasus_dialing and not d.sequence and self.visual.closing_dhd:
            symbol_count = self.visual.closing_symbol_count
        lights = {angle: self.visual.chevron_light(index, locked, now)
                  for index, angle in enumerate(dialing_angles(symbol_count))}
        if d.pegasus_dialing:
            draw_gate(ui.canvas, lights, self.pegasus_track(now), self.pegasus_glyphs)
            self.draw_event_horizon(now)
        else:
            self.draw_milky_way(now, lights)
        ui.button((435, 883, 215, 30), 'DIAL HOME DEVICE', 'keyboard')
        ui.button((675, 883, 155, 30), 'TRAVEL', 'travel', can_travel(d))

    def pegasus_track(self, now):
        d, visual = self.dialer, self.visual
        if not visual.show_address(d):
            return {}
        routes = glyph_routes(d.symbol_count)
        track = {route[-1]: (glyph, ACCENT)
                 for route, glyph in zip(routes, d.sequence[:d.locked]) if glyph in GLYPH_LETTERS}
        if not d.sequence and visual.fade_alpha:
            color = tuple(round(channel*visual.fade_alpha/255) for channel in ACCENT)
            routes = glyph_routes(visual.closing_symbol_count)
            track = {route[-1]: (glyph, color)
                     for route, glyph in zip(routes, visual.closing_slots) if glyph in GLYPH_LETTERS}
        motion = d.pegasus_motion(now)
        if motion is not None:
            glyph, angle = motion
            if glyph in GLYPH_LETTERS and angle not in track:
                track[angle] = (glyph, (207, 246, 255))
        return track

    def draw_milky_way(self, now, lights):
        ui, d = self.ui, self.dialer
        if self.gate_image is None:
            self.gate_image = make_gate_image(ui, include_chevrons=False)
        ui.canvas.blit(self.gate_image, (0, 0))
        if self.ring_image is None:
            clean = make_gate_image(ui, include_chevrons=False)
            mask = pygame.Surface(clean.get_size(), pygame.SRCALPHA)
            pygame.draw.circle(mask, (255, 255, 255, 255), CENTER, 321)
            pygame.draw.circle(mask, (0, 0, 0, 0), CENTER, 285)
            clean.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            # An even crop puts the gate center exactly at the transform pivot.
            # Odd dimensions offset the artwork by half a pixel when rotating.
            self.ring_image = clean.subsurface((CENTER[0] - 322, CENTER[1] - 322, 644, 644)).copy()
        rotation = self.track_rotation(now)
        self.visual.last_ring_rotation = rotation
        ring = pygame.transform.rotozoom(self.ring_image, -rotation, 1)
        ui.canvas.blit(ring, ring.get_rect(center=CENTER))
        pygame.draw.circle(ui.canvas, (0, 0, 0), CENTER, self.horizon_radius)
        self.draw_event_horizon(now)
        slide = 0
        encoding = self.visual.rotary_encoding(d, now)
        if encoding is not None:
            index, slide, top_light, assigned_light = encoding
            assigned_angle = dialing_angles(d.symbol_count)[index]
            lights[assigned_angle] = max(lights.get(assigned_angle, 0), assigned_light)
            lights[0] = max(lights.get(0, 0), top_light)
        for angle in (0,) + CHEVRON_ANGLES:
            draw_chevron(ui.canvas, angle, lit=lights.get(angle, 0),
                         clamp_slide=slide if angle == 0 else 0)
        for index in range(d.symbol_count):
            slot = self.glyph_slot(index)
            ui.panel(slot, (146, 126, 94))
            if index < d.locked:
                self.draw_slot_glyph(d.sequence[index], slot)
            elif index < len(self.visual.closing_slots):
                self.draw_slot_glyph(self.visual.closing_slots[index], slot,
                                     alpha=self.visual.fade_alpha)
