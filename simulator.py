"""Time-based dialing logic, independent of Pygame."""
from milkyway_database import address_database
from pegasus_database import address_database as pegasus_addresses
from address_validation import AddressValidator
from dialing_states import update_dialing
from dhd_queue import DHDQueue, OFFWORLD_ENGAGE_DELAY
from activation import Activation
from connection import Connection, TRAVEL_CLOSE_SECONDS
from themes import EARTH, theme_for
from pegasus import glyph_routes, LOCK_PAUSE_SECONDS, TILE_SECONDS

# Re-export motion helpers for existing callers.
from ring_motion import (
    ROTATION_RAMP_SECONDS, ENCODING_SECONDS, rotation_steps, validate_rpm,
)


class Dialer:
    # Initialize pure dialing state and configurable cycle and connection timing.
    def __init__(self, lock_seconds=10.8, connection_seconds=38 * 60, rotation_rpm=None):
        self.lock_seconds = lock_seconds
        self.rotation_rpm = None if rotation_rpm is None else validate_rpm(rotation_rpm)
        self.rotation_origin = lambda: 0.0
        self.connection = Connection(connection_seconds)
        self.activation = Activation()
        self.dial_id = 0
        self.behavior = 'current'
        self.theme = EARTH
        self.offworld_dialing_mode = 'dhd'
        self.preferred_symbol_count = 7
        self.selected = []
        self.origin_selected = False
        self.sequence = []
        self.locked = 0
        self.activation.reset()
        self.state = 'idle'
        self.connection.arrival_close_at = None
        self.message = f'SELECT {self.symbol_count - 1} DISTINCT GLYPHS'
        self.destination = 'MANUAL ADDRESS'
        self.started = 0.0
        self.connected_at = 0.0

    @property
    def destinations(self):
        return pegasus_addresses if self.pegasus_dialing else address_database

    @property
    def symbol_count(self):
        if self.pegasus_dialing:
            return 8 if len(self.selected) >= 7 else 7
        return self.preferred_symbol_count

    @symbol_count.setter
    def symbol_count(self, count):
        self.preferred_symbol_count = count

    @property
    def offworld_dialing_mode(self):
        return 'dhd' if self.theme.gate_family == 'Pegasus' else self.preferred_offworld_dialing_mode

    @offworld_dialing_mode.setter
    def offworld_dialing_mode(self, mode):
        self.preferred_offworld_dialing_mode = mode

    @property
    def offworld_sgc_dialing(self):
        return self.offworld_dialing_mode == 'rotary'

    @offworld_sgc_dialing.setter
    def offworld_sgc_dialing(self, enabled):
        self.offworld_dialing_mode = 'rotary' if enabled else 'dhd'

    # Compatibility attributes delegate storage to their owning components.
    @property
    def connection_seconds(self):
        return self.connection.duration

    @connection_seconds.setter
    def connection_seconds(self, value):
        self.connection.duration = value

    @property
    def connected_at(self):
        return self.connection.connected_at

    @connected_at.setter
    def connected_at(self, value):
        self.connection.connected_at = value

    @property
    def activation_requested(self):
        return self.activation.requested

    @activation_requested.setter
    def activation_requested(self, value):
        self.activation.requested = value

    @property
    def activation_at(self):
        return self.activation.deadline

    @activation_at.setter
    def activation_at(self, value):
        self.activation.deadline = value

    @property
    def activation_sound_pending(self):
        return self.activation.sound_pending

    @activation_sound_pending.setter
    def activation_sound_pending(self, value):
        self.activation.sound_pending = value

    # Change speed only between dialing attempts.
    def set_rotation_rpm(self, rpm):
        if self.state not in ('idle', 'failed'):
            return False
        self.rotation_rpm = validate_rpm(rpm)
        return True

    # Switch between 7-, 8-, and 9-symbol addresses while idle.
    def set_symbol_count(self, count):
        supported = (7, 8) if self.pegasus_dialing else (7,) if self.theme.offworld else (7, 8, 9)
        if self.state != 'idle' or count not in supported:
            return False
        if not self.pegasus_dialing:
            self.symbol_count = count
        self.reset()
        return True

    # Load an ordered address and automatically queue encoding in DHD mode.
    def load_destination(self, name, now=0):
        data = self.destinations.get(name)
        if data is None:
            self.message = 'UNKNOWN DESTINATION'
            return False
        if self.theme.offworld and any(g not in self.theme.keyboard_glyphs for g in data['Address']):
            self.message = 'ADDRESS CONTAINS A GLYPH UNAVAILABLE ON THIS DHD'
            return False
        if not self.set_symbol_count(len(data['Address']) + 1):
            return False
        self.selected = data['Address'][:]
        self.origin_selected = True
        self.destination = name.upper()
        if self.behavior == 'dhd':
            self.sequence = self.selected[:] + [0]
            self.started = now
            self.state = 'dialing'
            self.message = 'DHD / ENCODING ADDRESS'
        return True

    # Change dialing behavior only when no active procedure would be interrupted.
    def set_behavior(self, behavior):
        if self.theme.offworld and behavior != 'dhd':
            return False
        if behavior not in ('current', 'dhd') or self.state not in ('idle', 'failed'):
            return False
        self.behavior = behavior
        self.reset()
        return True

    # Validate glyph entry and immediately queue or resume DHD encoding.
    def can_select_glyph(self, glyph):
        if self.theme.offworld and glyph not in self.theme.keyboard_glyphs:
            return False
        if self.pegasus_dialing:
            count = self.symbol_count if glyph == 0 else 8
        else:
            count = self.symbol_count
        return AddressValidator.can_select(glyph, self.selected, count, self.origin_selected)

    def select(self, glyph, now=0):
        allowed = self.state == 'idle' or (self.behavior == 'dhd' and self.state in ('dialing', 'dhd_wait'))
        if not allowed or not self.can_select_glyph(glyph):
            return False
        if glyph == 0:
            self.origin_selected = True
        else:
            self.selected.append(glyph)
            self.destination = 'MANUAL ADDRESS'
        if self.behavior == 'dhd':
            DHDQueue.append(self, glyph, now)
        return True

    # Clear address and activation state while retaining selected mode preferences.
    def reset(self, message=None):
        self.dial_id += 1
        self.selected = []
        self.origin_selected = False
        self.sequence = []
        self.locked = 0
        self.activation.reset()
        self.connection.arrival_close_at = None
        self.state = 'idle'
        self.destination = 'MANUAL ADDRESS'
        prompt = 'SELECT 6 OR 7 DISTINCT GLYPHS' if self.pegasus_dialing else f'SELECT {self.symbol_count - 1} DISTINCT GLYPHS'
        self.message = message or prompt

    # Begin the complete-address dialing sequence in computer mode.
    def start(self, now):
        if self.behavior == 'dhd' or self.state != 'idle' or not AddressValidator.complete(self.selected, self.symbol_count):
            return False
        self.origin_selected = True
        self.sequence = self.selected[:] + [0]
        self.locked = 0
        self.activation.reset()
        self.dial_id += 1
        self.started = now
        self.state = 'dialing'
        self.message = 'DIALING SEQUENCE INITIATED'
        return True

    # Keep animation and audio on the same floating-point-safe cycle boundary.
    @property
    def pegasus_dialing(self):
        return self.theme.gate_family == 'Pegasus'

    @property
    def instant_dhd(self):
        return (self.theme.offworld and not self.pegasus_dialing
                and self.behavior == 'dhd' and not self.offworld_sgc_dialing)

    def cycle_durations(self):
        if self.pegasus_dialing:
            return [(len(route)-1)*TILE_SECONDS + (LOCK_PAUSE_SECONDS if index else 0)
                    for index, route in enumerate(glyph_routes(self.symbol_count)[:len(self.sequence)])]
        if self.instant_dhd:
            return [OFFWORLD_ENGAGE_DELAY]*len(self.sequence)
        if self.rotation_rpm is None:
            return [self.lock_seconds] * len(self.sequence)
        return [spin + ENCODING_SECONDS for _, spin in rotation_steps(
            self.sequence, self.rotation_origin(), self.rotation_rpm)]

    def cycle_elapsed(self, count):
        return sum(self.cycle_durations()[:count])

    def spin_fraction(self, now):
        if self.pegasus_dialing:
            return 1.0
        if self.instant_dhd:
            return 0.0
        if self.rotation_rpm is None or not self.sequence:
            return 8 / 10.8
        index = min(self.dialing_position(now)[0], len(self.sequence) - 1)
        duration = self.cycle_durations()[index]
        return (duration - ENCODING_SECONDS) / duration

    def pegasus_motion(self, now):
        """The active symbol and stationary tile it currently occupies."""
        if self.state != 'dialing' or now < self.started:
            return None
        index, phase = self.dialing_position(now)
        if index >= len(self.sequence):
            return None
        route = glyph_routes(self.symbol_count)[index]
        elapsed = phase*self.cycle_durations()[index] - (LOCK_PAUSE_SECONDS if index else 0)
        if elapsed < -1e-7:
            return None
        tile = min(len(route)-2, int((elapsed+1e-7)/TILE_SECONDS))
        return self.sequence[index], route[tile]

    def dialing_position(self, now):
        """One shared, boundary-safe cycle clock for animation and sound."""
        elapsed = max(0.0, now-self.started)
        if self.rotation_rpm is not None or self.instant_dhd or self.pegasus_dialing:
            durations = self.cycle_durations()
            for index, duration in enumerate(durations):
                if elapsed < duration - 1e-7:
                    return index, max(0.0, elapsed) / duration
                elapsed -= duration
            return len(durations), 0.0
        nearest = round(elapsed/self.lock_seconds)
        if abs(elapsed-nearest*self.lock_seconds) < 1e-7:
            return nearest, 0.0
        index = int(elapsed/self.lock_seconds)
        return index, (elapsed-index*self.lock_seconds)/self.lock_seconds

    # Advance glyph locks, queued activation, destination resolution, and timeout.
    def update(self, now):
        if self.state == 'dialing':
            update_dialing(self, now)
        elif self.state == 'activating' and self.activation.due(now):
            self.resolve_connection(now)
        elif self.state == 'connected':
            self.connection.travel_locked = now < self.connection.travel_unlock_at
            if self.connection.arrival_close_at is not None:
                if now >= self.connection.arrival_close_at:
                    self.reset('TRAVEL COMPLETE / BOTH GATES DISENGAGED')
            elif self.connection.expired(now):
                self.reset('CONNECTION LIMIT REACHED / DISENGAGED')

    # Accept a DHD activation request once every address symbol has been selected.
    def activate(self, now):
        if not self.activation.request(self.behavior, self.state, self.sequence,
                                       self.symbol_count, self.origin_selected):
            return False
        if self.state == 'ready':
            self.begin_activation(now)
        else:
            self.message = 'ACTIVATION QUEUED / WAITING FOR FINAL LOCK'
        return True

    # Schedule the post-lock activation pause and one pending button sound.
    def begin_activation(self, now):
        self.state = 'activating'
        self.activation.begin(now)
        self.message = 'ALL SYMBOLS LOCKED / ACTIVATING WORMHOLE'

    # Consume the one-shot notification used by the UI audio layer.
    def consume_activation_sound(self):
        return self.activation.consume_sound()

    # Check address order and eligibility before connecting or reporting failure.
    def resolve_connection(self, now):
        result = AddressValidator(self.destinations).resolve(self.selected, origin=self.theme.name)
        if result.destination is not None:
            self.destination = result.destination.upper()
        self.state = 'connected' if result.available else 'failed'
        self.message = result.message
        if result.available:
            self.connection.origin = self.theme.name
            self.connection.destination = result.destination
            self.connection.connect(now)
            self.message = f'WORMHOLE ESTABLISHED / {self.theme.name.upper()} ORIGIN'

    def travel(self, now=0):
        """Arrive through the existing connection, then close both ends after a grace period."""
        target = theme_for(self.destination)
        if (self.state != 'connected' or target is None or target == self.theme
                or now < self.connection.travel_unlock_at
                or self.connection.arrival_close_at is not None):
            return False
        origin = self.theme
        self.connection.origin = self.connection.origin or origin.name
        self.connection.destination = self.connection.destination or target.name
        self.connection.arrival_close_at = now+TRAVEL_CLOSE_SECONDS
        self.theme = target
        if target.offworld and not self.pegasus_dialing:
            self.symbol_count = 7
        self.behavior = 'dhd' if target.offworld else 'current'
        self.destination = origin.name.upper()
        self.message = f'ARRIVED / {target.name.upper()} / GATES CLOSING SHORTLY'
        return True

    # Return the nonnegative remaining connected duration.
    def remaining(self, now):
        return self.connection.remaining(now)

    # Reset the logical gate; the UI owns the visible shutdown animations.
    def shutdown(self):
        self.reset('STARGATE DISENGAGED')
