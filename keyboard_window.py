"""GlyphKeyboard: a focused view/controller composed by Console.

Dependencies are injected explicitly; this component owns its interaction state.
"""
import time
import pygame
from atlantis import AtlantisKeyboard, DHD_WINDOW_SIZE, KEYBOARD_SIZE
from drawing_context import DrawingContext
from milkyway_database import glyphs
from ring_motion import DEFAULT_ROTATION_RPM
from ui_geometry import BG, CYAN, DIM, WHITE, YELLOW, GREEN
from offworld import DHD_SIZE


# Glyph numbers follow the physical QWERTY rows, starting with origin at Q.
GLYPH_KEYS = "qwertyuiop[]asdfghjkl;'zxcvbnm,./123456"
GLYPH_KEY_BINDINGS = {ord(key): glyph_id
                      for glyph_id, key in enumerate(GLYPH_KEYS)}
GLYPH_KEY_BINDINGS[pygame.K_SPACE] = 0


def keyboard_bounds(size, position, desktop):
    """Fit the complete client area on screen, allowing room for window chrome."""
    dw, dh = desktop
    width, height = min(size[0], max(1, dw-40)), min(size[1], max(1, dh-60))
    x = max(0, min(position[0], dw-width-20))
    y = max(0, min(position[1], dh-height-40))
    return pygame.Rect(x, y, width, height)


class GlyphKeyboard:
    def __init__(self, *, glyph, dialer, visual, iris, window, action, stop_gate, modal_open):
        self.glyph = glyph
        self.dialer = dialer
        self._visual = visual
        self.iris = iris
        self.window = window
        self.action = action
        self.stop_gate = stop_gate
        self.modal_open = modal_open
        self.keyboard_window = None
        self.keyboard_visible = False
        self.ui = DrawingContext(pygame.Surface((1280, 240)), glyph)
        self.keyboard_buttons = []
        self.keyboard_mouse = (-1, -1)
        self.hover = None
        self.atlantis = AtlantisKeyboard()

    @property
    def visual(self):
        return self._visual() if callable(self._visual) else self._visual

    def content_rect(self):
        """Keep the offworld keyboard proportional in a resized window."""
        width, height = self.keyboard_window.size
        if not self.dialer.theme.offworld:
            return pygame.Rect(0, 0, width, height)
        cw, ch = self.ui.canvas.get_size()
        scale = min(width/cw, height/ch)
        size = (max(1, round(cw*scale)), max(1, round(ch*scale)))
        return pygame.Rect((width-size[0])//2, (height-size[1])//2, *size)

    def preferred_size(self):
        if self.dialer.theme.atlantis:
            return KEYBOARD_SIZE
        return DHD_SIZE if self.dialer.theme.offworld else (1280, 240)

    def window_bounds(self, position, desktop):
        size = self.preferred_size()
        if self.dialer.theme.atlantis:
            width, height = DHD_WINDOW_SIZE
            scale = min(1, max(1, desktop[0]-40)/width, max(1, desktop[1]-60)/height)
            size = (max(1, round(width*scale)), max(1, round(height*scale)))
        return keyboard_bounds(size, position, desktop)

    def open_keyboard(self):
        if self.keyboard_window is None:
            x, y = self.window.position
            desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
            bounds = self.window_bounds((x, y+round(self.window.size[1]*.74)),
                                        (desktop_w, desktop_h))
            self.keyboard_window = pygame.Window(
                'Stargate / Dial Home Device' if self.dialer.theme.offworld else 'Stargate / Glyph Keyboard',
                size=bounds.size, resizable=True, position=bounds.topleft)
        self.keyboard_visible = True
        self.keyboard_window.show()
        self.keyboard_window.focus()

    def draw_keyboard(self, now=None):
        size = self.preferred_size()
        if self.ui.canvas.get_size() != size:
            self.ui.canvas = pygame.Surface(size)
            if self.keyboard_window is not None:

                bounds = self.window_bounds(self.keyboard_window.position,
                                            pygame.display.get_desktop_sizes()[0])
                self.keyboard_window.size = bounds.size
                self.keyboard_window.position = bounds.topleft
        if self.dialer.theme.offworld:
            if self.dialer.theme.atlantis:
                self.atlantis.draw(self, time.monotonic() if now is None else now)
            else:
                from offworld import draw_keyboard
                draw_keyboard(self)
            if self.keyboard_window is not None and self.keyboard_visible:
                surface = self.keyboard_window.get_surface()
                area = self.content_rect()
                surface.fill(self.dialer.theme.background)
                surface.blit(pygame.transform.smoothscale(self.ui.canvas, area.size), area.topleft)
                self.keyboard_window.flip()
            return
        self.ui.buttons = []
        self.ui.mouse = self.keyboard_mouse
        self.ui.canvas.fill(BG)


        pygame.draw.rect(self.ui.canvas, CYAN, (8, 8, 1264, 224), 2, border_radius=12)
        d = self.dialer
        idle = d.state == 'idle' and not self.visual.busy
        accepting_glyphs = (idle or (d.behavior == 'dhd' and d.state in ('dialing', 'dhd_wait'))) and not self.visual.busy
        origin_rect = pygame.Rect(55, 19, 235, 42)
        origin_enabled = accepting_glyphs and len(d.selected) == d.symbol_count - 1 and not d.origin_selected
        origin_color = self.ui.control(origin_rect, origin_enabled, selected=d.origin_selected)
        self.ui.text('EARTH', (75, 24), 15, origin_color)
        self.ui.text('Q / SPACE', (75, 44), 10, origin_color)
        self.ui.buttons.append((origin_rect, 0, origin_enabled))
        self.ui.glyph.draw(self.ui.canvas, 0, (261, 40), 30, origin_color, (30, 30))
        for count in (7, 8, 9):
            self.ui.button((355 + (count-7)*80, 19, 70, 42), f'{count} SYM', ('mode', count), idle,
                           selected=d.symbol_count == count)
        self.ui.button((615, 19, 105, 42), 'UNDO', 'undo', idle and bool(d.selected))
        self.ui.button((730, 19, 105, 42), 'CLEAR', 'clear', idle or d.state == 'failed')
        self.ui.button((845, 19, 155, 42), 'ACTIVATE', 'dial', d.state in ('dialing', 'ready') and len(d.sequence) == d.symbol_count and not d.activation_requested if d.behavior == 'dhd' else idle and len(d.selected) == d.symbol_count - 1)
        self.ui.button((1010, 19, 215, 42), 'SHUTDOWN / ESC', 'shutdown', d.state != 'idle')
        self.hover = None
        for glyph_id in range(1, 39):
            index = glyph_id - 1
            rect = pygame.Rect((self.ui.canvas.get_width() - (19 * 56 + 18 * 6)) // 2 + index % 19 * 62, 80 + index // 19 * 53, 56, 47)
            enabled = accepting_glyphs and not d.origin_selected and glyph_id not in d.selected and len(d.selected) < d.symbol_count - 1
            hot = rect.collidepoint(self.ui.mouse)
            if hot:
                self.hover = glyph_id
            color = self.ui.control(rect, enabled, selected=glyph_id in d.selected)
            self.ui.glyph.draw(self.ui.canvas, glyph_id, (rect.centerx, rect.centery - 3), 29, color, (33, 28))
            self.ui.text(f'{glyph_id:02}', (rect.x + 3, rect.bottom - 13), 10, color)
            self.ui.text(GLYPH_KEYS[glyph_id].upper(), (rect.right - 14, rect.bottom - 13), 10, color)
            self.ui.buttons.append((rect, glyph_id, enabled))

        mode_editable = d.state in ('idle', 'failed') and not self.visual.busy
        self.ui.button((780, 201, 145, 28), 'DHD', 'toggle_dialing',
                       mode_editable, selected=d.behavior == 'dhd')
        self.ui.button((945, 201, 280, 28), f'SPEED: {d.rotation_rpm or DEFAULT_ROTATION_RPM:g} RPM',
                       'cycle_speed', mode_editable)
        self.ui.button((615, 201, 145, 28), 'IRIS', 'iris', selected=self.iris.target_closed)
        self.keyboard_buttons = self.ui.buttons[:]
        if self.modal_open():
            cover = pygame.Surface(self.ui.canvas.get_size(), pygame.SRCALPHA)
            cover.fill((0, 0, 0, 170))
            self.ui.canvas.blit(cover, (0, 0))
            self.ui.text('CLOSE THE CONSOLE MENU TO USE THE KEYBOARD', (370, 115), 20, CYAN)
        if self.keyboard_window is not None and self.keyboard_visible:
            surface = self.keyboard_window.get_surface()
            surface.blit(pygame.transform.smoothscale(self.ui.canvas, surface.get_size()), (0, 0))
            self.keyboard_window.flip()

    def keyboard_event(self, event, now):
        if event.type == pygame.WINDOWLEAVE and self.dialer.theme.atlantis:
            self.keyboard_mouse = (-1, -1)
            return
        if event.type == pygame.WINDOWCLOSE:
            self.keyboard_window.hide()
            self.keyboard_visible = False
            return
        if self.modal_open():
            return
        if hasattr(event, 'pos'):
            area = self.content_rect()
            self.keyboard_mouse = ((event.pos[0]-area.x)*self.ui.canvas.get_width()/max(1, area.width),
                                   (event.pos[1]-area.y)*self.ui.canvas.get_height()/max(1, area.height))
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.dialer.theme.atlantis:
                self.draw_keyboard(now)
            for rect, action, enabled in self.keyboard_buttons:
                if enabled and rect.collidepoint(self.keyboard_mouse):
                    self.action(action, now)
                    break
        elif event.type == pygame.KEYDOWN:
            if self.dialer.theme.atlantis and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.draw_keyboard(now)
                for _, action, enabled in self.keyboard_buttons:
                    if enabled and action in ('dial', 'shutdown'):
                        self.action(action, now)
                        break
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.action('dial', now)
            elif event.key == pygame.K_ESCAPE:
                self.stop_gate(now)
            elif event.key == pygame.K_BACKSPACE:
                self.action('undo', now)
            else:
                self.glyph_key_event(event, now)

    def glyph_key_event(self, event, now):
        """Use the same enabled controls as mouse input for glyph shortcuts."""
        if (event.type != pygame.KEYDOWN or self.dialer.theme.offworld or self.modal_open()
                or getattr(event, 'repeat', False)
                or getattr(event, 'mod', 0) & (pygame.KMOD_CTRL | pygame.KMOD_ALT | pygame.KMOD_GUI)):
            return
        glyph_id = GLYPH_KEY_BINDINGS.get(event.key)
        if glyph_id is None:
            return
        # Refresh eligibility even if several key presses arrive in one frame.
        self.draw_keyboard()
        if any(action == glyph_id and enabled for _, action, enabled in self.keyboard_buttons):
            self.action(glyph_id, now)
