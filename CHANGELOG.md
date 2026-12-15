# Changelog

## v3.0.0 — The Atlantis release

### Added

- Travel between Earth and Atlantis. Atlantis has a Pegasus gate with an illuminated glyph track, its own gate sounds, and a dedicated keypad that accepts seven- and eight-symbol addresses, including the local origin Subido.
- Use the on-screen QWERTY shortcut labels to enter glyphs on the SGC console. Q or Space selects Earth as the point of origin.
- Loop a custom event-horizon video from beginning to end with optional timestamps.
- Smoke-test the Atlantis gate and keypad from source and in the Windows and Linux builds. GitHub releases include both platform archives and a SHA-256 checksum file.

### Changed

- Display elapsed wormhole time as seven-segment digits with hundredths of a second.
- Make the Abydos DHD more compact, keep it circular when resized, and clarify its control labels and disabled states.
- Edit video timestamps in place with a cursor and standard navigation and deletion keys.

### Fixed

- Preserve the eight-symbol Pegasus glyph layout during gate shutdown.
- Keep Earth's dialing preference when traveling offworld and returning.
- Smooth the transition from active event-horizon video to the closing sequence.

## v2.0.0 — the Abydos release

### Added

- Earth–Abydos travel through an open wormhole, with a themed Abydos gate, circular DHD, local origin glyph, and synchronized shutdown at both ends.
- Three offworld dialing modes: stationary DHD, continuous Spinning, and glyph-by-glyph Rotary.
- Animated Stargate Command logo on the Earth console.
- Automatic restoration and debounced, atomic saving of per-user preferences.
- Optional event-horizon video on Earth and Abydos, with external file selection, editable opening and closing timestamps, steady-section looping, and a procedural fallback.
- Optional randomized wormhole duration that adds 5–45 seconds to each new connection.

### Changed

- Show elapsed wormhole time counting up from 00:00.
- Extend the speed cycle to 5, 10, 15, 20, and 30 RPM.
- Refine the Options and Event Horizon Video layouts and keep custom video files external to executable packages.

### Fixed

- Smooth video transitions using buffered, multithreaded decoding and preloading opening and closing frames during dialing.

## v1.2.0 — 2026-10-25

### Added

- Master volume slider in Options, with click-and-drag adjustment from 0–100% for all sound channels, including currently playing audio.
- Keyboard speed button cycling between 5, 10, and 15 RPM between dialing attempts.

### Changed

- Center the keyboard controls and destination display above the glyph slots; move glyph keys upward.
- Shorten the aperture glow pulse cycle from 3.2 to 2.6 seconds.
- Immediately reset invalid, restricted, and unavailable dialing attempts to idle, preserving the failure cue, reason, and final ring angle.
- Unify selected, hovered, and disabled control styling across buttons, glyph tiles, and archive filters; center and fit button labels and improve disabled-text legibility.
- Replace Options checkboxes and outline-only keyboard selections with the shared green selection treatment.
- Shorten the keyboard's DHD toggle and indicate its enabled state with a green outline and fill.

## v1.1.1 — 2026-10-24

### Changed

- Correct Destiny's third address glyph from 15 to 20 in both address mappings, based on the included SGU production notes.
- Include the SGU production reference image and align package metadata with version 1.1.1.

## v1.1.0 — 2026-10-24

### Changed

- Inject explicit UI resources, state objects, and callbacks into components instead of passing Console; remove its compatibility properties and forwarding methods.
- Give the main window and keyboard independent drawing contexts; move renderer caches and UI settings to their owning objects.
- Bound interrupted-dial braking to 2.5 seconds and preserve the final ring position when clearing, resetting, shutting down, or redialing after a failed address.
- Add regression coverage for early aborts, failed-address resets, isolated view construction, and the main event loop.

- Share configurable RPM across computer/DHD dialing, ring rendering, and abort braking through common motion calculations; add the `--rpm` launch option.
- Shorten acceleration ramps for fast moves so rendering still stops at the selected symbol.

- Split the console into composed keyboard, archive, options, command, and renderer components, with shared UI geometry in its own module.
- Separate simulation policies for address validation, encoding states, DHD queues, activation, and connection lifetime; retain the public Dialer interface.
- Correct extended-address acquisition messages to show the selected symbol count.
- Consolidate the README around current controls, setup, architecture, and verification.

- Set glyph-track cruising speed to 5 RPM (30 degrees per second), with smooth 1.5-second acceleration and braking ramps.
- Calculate symbol travel times from angular distance while preserving alternating rotation, centered symbol stops, and the 2.8-second encoding and lock interval.
- Synchronize glyph animation, tile flashes, and gate audio with the variable dialing cycle lengths, including DHD resume timing.
- Separate connector colors from chevron colors; inactive connectors remain dim while selected chevrons use yellow outlines.
- Add six stripes along each side of the chevron clamps and narrow their inward-facing ends. Name the outer portion the clamp and the inner portion the jewel in the rendering code.
- Use a black console background and brighter yellow details, and label the glyph keyboard's dialing button ACTIVATE.

### Added

- Native Windows x64 and Linux x64 single-file builds after successful CI tests, with packaged preview checks and downloadable zip/tar archives retained for 14 days.

- GitHub Actions workflow for the locked Python 3.14 environment, headless test discovery, and preview rendering on pushes and pull requests.
- Regression checks for non-default RPM in both dialing behaviors and all address lengths, DHD resume, and abort continuity.

- Regression tests for cruising speed, smooth speed ramps, symbol alignment, and encoding timing.
- Eight program screenshots and an overview in `previews/`.
- Chevron reference photograph in `reference/Front_Face_SG1.jpg`.
