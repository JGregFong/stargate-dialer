"""State-driven gate audio on channels separate from the DHD buttons."""
from pathlib import Path
import random
import pygame
from ring_motion import ENCODING_SECONDS


class GateAudio:
    def set_volume(self, volume):
        """Adjust every gate channel, including any currently playing loops."""
        volume = max(0.0, min(1.0, volume))
        for channel in self.channels.values():
            channel.set_volume(volume)

    # Reserve independent audio channels and load gate and computer cue variants.
    def __init__(self):
        self.sounds = {}
        self.channels = {}
        self.previous_state = 'idle'
        self.spin_key = None
        self.engaged = None
        self.returning = False
        self.return_failure_played = False
        self.close_duration = 1.2
        self.open_duration = 1.2
        self.computer_enabled = True
        self.computer_token = None
        self.computer_stage = None
        self.offworld_chevron_bag = []
        self.last_offworld_chevron = None
        self.incoming_arrival = None
        self.incoming_lock_at = None
        if not pygame.mixer.get_init():
            return
        pygame.mixer.set_num_channels(max(9, pygame.mixer.get_num_channels()))
        pygame.mixer.set_reserved(9)
        self.channels = {name: pygame.mixer.Channel(i) for i, name in enumerate(
            ('roll', 'chevron', 'effect', 'wormhole', 'computer', 'computer_beep', 'iris', 'teleport'), 1)}
        directory = Path(__file__).resolve().parent / 'media' / 'sounds' / 'stargate'
        files = {
            'roll': ('roll.wav',),
            'chevron': ('sgc_chevron.mp3', 'sgc_chevron2.mp3'),
            'rotary_chevron': ('chevron.mp3', 'chevron2.mp3'),
            'final_chevron': ('chevron_lock.mp3',),
            'open': ('open.mp3', 'eh_usual_open.wav'),
            'wormhole': ('wormhole_loop.wav',),
            'close': ('close.mp3', 'gate_close.mp3'),
            'fail': ('dial_fail_sg1.mp3',),
            'teleport': ('teleport.mp3',) + tuple(f'teleport_{i}.mp3' for i in range(2, 9)),
            **{f'pegasus_{cue}': (f'pegasus/{cue}.{ext}',) for cue, ext in (
                ('chevron', 'mp3'), ('chevron_incoming', 'mp3'), ('fail', 'mp3'),
                ('lock_incoming', 'mp3'), ('open', 'mp3'), ('roll', 'wav'))},
        }
        for key, names in files.items():
            self.sounds[key] = []
            for name in names:
                try:
                    self.sounds[key].append(pygame.mixer.Sound(str(directory / name)))
                except (pygame.error, OSError) as error:
                    print(f'Unable to load sound {name}: {error}')

        computer_directory = directory.parent / 'computer'
        self.sounds['offworld_chevron'] = []
        for number in range(1, 8):
            path = directory.parent / 'chevron' / f'chev_usual_{number}.wav'
            try:
                self.sounds['offworld_chevron'].append(pygame.mixer.Sound(str(path)))
            except (pygame.error, OSError) as error:
                print(f'Unable to load {path.name}: {error}')
        for key, names in {
            'computer_in': ('dial_chevron_encode_fr.wav', 'dial_chevron_encode2_fr.wav'),
            'computer_out': ('dial_chevron_encode.wav', 'dial_chevron_encode2.wav'),
            'computer_beep': ('dial_chevron_beep.wav', 'dial_chevron_beep2.wav'),
        }.items():
            self.sounds[key] = []
            for name in names:
                try:
                    self.sounds[key].append(pygame.mixer.Sound(str(computer_directory / name)))
                except (pygame.error, OSError) as error:
                    print(f'Unable to load sound {name}: {error}')

        # Iris motion has its own channel so gate and keyboard cues continue.
        for key in ('iris_open', 'iris_close'):
            self.sounds[key] = []
            try:
                path = directory.parent / 'iris' / (key + '.mp3')
                self.sounds[key].append(pygame.mixer.Sound(str(path)))
            except (pygame.error, OSError) as error:
                print(f'Unable to load {key}: {error}')

    # Toggle computer cues and immediately stop any cue already playing.
    def set_computer_enabled(self, enabled):
        self.computer_enabled = bool(enabled)
        self.stop('computer')
        self.stop('computer_beep')
        self.computer_token = None
        self.computer_stage = None

    # Trigger one cue per glyph-animation stage using stable dial and symbol IDs.
    def update_computer(self, dialer, returning, now, spin_fraction):
        if (dialer.theme.offworld or not self.computer_enabled or returning
                or dialer.state != 'dialing' or now < dialer.started):
            if self.computer_token is not None:
                self.stop('computer')
                self.stop('computer_beep')
                self.computer_token = None
                self.computer_stage = None
            return
        index, phase = dialer.dialing_position(now)
        index = min(len(dialer.sequence)-1, index)
        token = (dialer.dial_id, index)
        progress = (phase-spin_fraction) / (1-spin_fraction)
        stage = (0 if progress < 0 else 1 if progress < 1.34/2.8
                 else 2 if progress < 1.66/2.8 else 3 if progress < 2.2/2.8 else 4)
        if (token, stage) == (self.computer_token, self.computer_stage):
            return
        self.computer_token, self.computer_stage = token, stage
        self.stop('computer')
        self.stop('computer_beep')
        if stage == 1:
            self.play('computer_in', 'computer')
        elif stage == 3:
            self.play('computer_out', 'computer')
        elif stage in (2, 4):
            self.play('computer_beep', 'computer_beep')

    # Choose a sound variant and return its duration for synchronized visual effects.
    def play(self, sound, channel, loop=False):
        choices = self.sounds.get(sound, [])
        if choices and channel in self.channels:
            if sound == 'offworld_chevron':
                if not self.offworld_chevron_bag:
                    self.offworld_chevron_bag = choices[:]
                    random.shuffle(self.offworld_chevron_bag)
                    if len(choices) > 1 and self.offworld_chevron_bag[-1] is self.last_offworld_chevron:
                        self.offworld_chevron_bag[0], self.offworld_chevron_bag[-1] = (
                            self.offworld_chevron_bag[-1], self.offworld_chevron_bag[0])
                sound_file = self.offworld_chevron_bag.pop()
                self.last_offworld_chevron = sound_file
            else:
                sound_file = random.choice(choices)
            self.channels[channel].play(sound_file, loops=-1 if loop else 0)
            return sound_file.get_length()
        return 0.0

    # Stop one dedicated channel without interrupting unrelated sounds.
    def stop(self, channel):
        if channel in self.channels:
            self.channels[channel].stop()

    def play_gate(self, dialer, cue, channel, loop=False):
        if dialer.pegasus_dialing:
            cue = f'pegasus_{cue}'
        return self.play(cue, channel, loop=True) if loop else self.play(cue, channel)

    def update_pegasus_arrival(self, dialer, now):
        arrival = dialer.connection.arrival_close_at
        if not dialer.pegasus_dialing or dialer.state != 'connected' or arrival is None:
            self.incoming_arrival = self.incoming_lock_at = None
            return
        if arrival != self.incoming_arrival:
            self.incoming_arrival = arrival
            duration = self.play('pegasus_chevron_incoming', 'chevron')
            self.incoming_lock_at = now + duration
        if self.incoming_lock_at is not None and now >= self.incoming_lock_at:
            self.play('pegasus_lock_incoming', 'chevron')
            self.incoming_lock_at = None

    # Synchronize roll, chevrons, activation, shutdown, and failure with gate state.
    def update(self, dialer, ring_return, now, spin_fraction):
        spin_fraction = dialer.spin_fraction(now)
        state = dialer.state
        returning = ring_return is not None
        self.update_computer(dialer, returning, now, spin_fraction)
        spin_key = None
        self.update_pegasus_arrival(dialer, now)
        if dialer.pegasus_dialing:
            if dialer.pegasus_motion(now) is not None:
                spin_key = ('pegasus', dialer.dial_id)
            if dialer.locked and state in ('dialing', 'dhd_wait', 'ready', 'activating'):
                token = (dialer.dial_id, dialer.locked-1)
                if token != self.engaged:
                    self.play('pegasus_chevron', 'chevron')
                    self.engaged = token
        elif dialer.theme.offworld:
            if returning:
                # Continue the existing loop only until the centered stop.
                if now < ring_return[0]+ring_return[2]:
                    spin_key = self.spin_key
            elif dialer.sequence and state in ('dialing', 'dhd_wait', 'ready', 'activating'):
                if dialer.offworld_sgc_dialing:
                    # Rotary encoding is stationary: roll only during symbol travel.
                    index, phase = dialer.dialing_position(now)
                    if state == 'dialing' and now >= dialer.started and phase < spin_fraction:
                        spin_key = ('offworld-rotary', dialer.dial_id, index)
                elif dialer.locked < dialer.symbol_count:
                    # Instant/spinning DHD modes retain their continuous loop.
                    spin_key = ('offworld', dialer.dial_id)
                engaged_index = dialer.locked-1
                if dialer.offworld_sgc_dialing and state == 'dialing':
                    index, phase = dialer.dialing_position(now)
                    if index < len(dialer.sequence):
                        duration = dialer.cycle_durations()[index]
                        if phase*duration-(duration-ENCODING_SECONDS) >= -1e-7:
                            engaged_index = index
                token = (dialer.dial_id, engaged_index)
                if engaged_index >= 0 and self.engaged != token:
                    cue = ('final_chevron' if engaged_index == dialer.symbol_count-1
                           else 'rotary_chevron') if dialer.offworld_sgc_dialing else 'offworld_chevron'
                    self.play(cue, 'chevron')
                    self.engaged = token
        elif returning:
            # Keep an already playing roll uninterrupted across an abort.
            spin_key = self.spin_key or ('return', ring_return[0])
        elif state == 'dialing' and now >= dialer.started:
            index, phase = dialer.dialing_position(now)
            index = min(len(dialer.sequence)-1, index)
            token = (dialer.dial_id, index)
            if phase < spin_fraction:
                spin_key = token
            elif self.engaged != token:
                self.play('final_chevron' if index == dialer.symbol_count - 1 else 'chevron', 'chevron')
                self.engaged = token
        if spin_key != self.spin_key:
            if spin_key is None:
                self.stop('roll')
            else:
                self.play_gate(dialer, 'roll', 'roll', loop=True)
            self.spin_key = spin_key
        if returning:
            if not self.returning:
                self.return_failure_played = False
            return_end = ring_return[0] + ring_return[2]
            cue_at = return_end if dialer.theme.offworld else return_end-.5
            if not self.return_failure_played and now >= cue_at:
                self.play_gate(dialer, 'fail', 'effect')
                self.return_failure_played = True
        elif self.returning and not self.return_failure_played:
            # Fall back if a delayed frame skipped the early cue.
            self.play_gate(dialer, 'fail', 'effect')
            self.return_failure_played = True
        if state != self.previous_state:
            if state == 'connected':
                self.open_duration = self.play_gate(dialer, 'open', 'effect') or 1.2
                self.play('wormhole', 'wormhole', loop=True)
            elif self.previous_state == 'connected':
                self.stop('wormhole')
                self.close_duration = self.play('close', 'effect') or 1.2
            elif state == 'failed':
                self.play_gate(dialer, 'fail', 'effect')
            if state == 'idle':
                self.engaged = None
        self.previous_state = state
        self.returning = returning
