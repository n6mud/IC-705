# Native TX EQ settings integration checkpoint

Status: **native menu and numeric edit integration tested in ARM emulation only**. This is not a radio-ready patch. The ARM graph now uses the decoded layer 18 fill routine in emulation. Hardware display and input dispatch remain open. No radio was written, and the W1.3 candidate is unchanged.

## Implemented and exercised

The simulation adds one Settings > TX EQ entry with EQ Enabled and five band submenus. Each band has Frequency (Hz), Gain (dB), and Q (tenths). The defaults are 70, 160, 320, 2400, and 5000 Hz, flat gain and Q 1.0. Enable starts off. The original tone/TBW menus remain present.

The test runs actual decoded IC-705 ARM instructions for menu construction, list-view preparation, numeric adjustment with bounds, and setting-change callback dispatch. Those callbacks enter the newly compiled radio_settings.c adapter and update the same C EQ core used by the prototype. All 16 fields are exercised. Tests inspect the native view buffer to verify that frequencies are read as 16-bit values rather than truncated to bytes.

The three stock bandwidth presets, four low cuts, and six high cuts are run through the native bandwidth setting-copy/packet-builder instructions. All 72 combinations preserve the shared EQ values.

radio_save/radio_restore provide a versioned 40-byte serialized record with CRC-16/CCITT and all-or-nothing restore. Tests cover round trip, independent checksum calculation, damaged data, valid-checksum out-of-range data, and wrong length. These functions only copy memory. **They do not save to radio flash or restore on radio boot.**

## Reproduce

From the project root:

```powershell
./txeq/build-native-lab.ps1
python txeq/native_settings_lab.py
```

Requires the existing decoded W1.3 main image, Python ziglang, unicorn, and pyelftools. The input image SHA-256 is pinned in the test. Results are written to build/native-txeq-lab/results.json. native-settings.test.elf is linked for emulation, not installation.

## Verified native interfaces

Offsets below are relative to main.application.bin, whose ARM load base is 0x20005000.

| Component | Offset / address | Evidence |
| --- | --- | --- |
| Screen descriptors | 0x2e66d0, stride 24 | Callback, flags, English/Japanese caption pointers |
| Settings descriptors | 0x2e99f0, stride 60 | Value pointer, size/type, default/bounds, change callback, widget and labels |
| Menu child lists | 0x2fd054, stride 12 | Count, pointer to packed type/id triples, layout flags |
| Menu construction | 0x9c758 | Executes stock SET, Tone Control/TBW, TX and SSB lists, and extended lists |
| List-view preparation | 0xa8150 | Produces the value buffers used by the native display |
| Numeric edit | 0x9ee90 | Byte/halfword bounds, value write, callback dispatch |
| Setting callback dispatch | 0x9d8c0 | Loads descriptor callback at +20 and invokes it |
| Menu current-node context | 0x203807ec | Node index at +4 |
| List/edit context | 0x203804c8 | Active setting at +12; field at +16 |
| Screen context | 0x203e84bf | Screen id at +10 |
| Visible list | 0x203dad1c | Packed type/id triples |
| List view data | 0x204bab5c | Value rows at +0x170, stride 128 |

The screen-descriptor callback prepares a native UI data buffer; it is not a direct framebuffer drawing callback. Substituting the prototype's render() function there would not establish correct native rendering.

## Still required before a firmware integration build

1. Allocate code, descriptors and writable state in verified available radio memory. The lab uses an extra emulator mapping starting at 0x21000000; this is NOT a claimed radio allocation. New ids and descriptor relocation have only been tested in that simulation. Descriptor group/metadata fields copied from stock templates need a full audit before use by other native consumers.
2. Connect actual touch/knob navigation and the graphical panel to the native screen composition/event lifecycle, including Back and redraw behavior. Numeric edits are tested at the native edit routine, not through physical input events or LCD output.
3. Connect the serialized settings record to verified persistent storage and boot loading. Existing settings bytes must not be borrowed without proving ownership and compatibility with reset/SD settings/firmware changes.
4. Implement and verify synchronized CPU-to-SHARC coefficient and enable transfer. The CPU C state currently does NOT update W1.3's DSP descriptor or enable word. Keep RX settings intact and restrict execution to ordinary SSB TX.
5. Add block-boundary updates, transition smoothing and headroom policy before live DSP use. The prototype core resets section state on edits; this adapter is deliberately not a live transmitter implementation.
6. Verify full DSP instruction execution and then hardware operation. Neither the emulator menu checks nor the previous W1.3 branch checks establish on-radio operation.

## Interactive ARM panel

Run python txeq/panel_desktop.py from the project root after the native build. Select a band to tune gain, or click the header frequency or Q and use the wheel or arrow keys. An orange underline marks dial focus. Escape closes the desktop window. Edits replace build/native-txeq-lab/desktop-eq.bin via a temporary file.

Run python txeq/test_native_panel.py for the ARM display and cold restart checks. The screen descriptor calls panel_prepare. The desktop event loop supplies pointer phases, encoder deltas and redraw scheduling. The stock ARM hit tester at offset 0x10253c handles panel bounds. Dial adjustments use the native numeric editor. Touch edits copy the panel state back to the same settings words. Graph lines and dots use the firmware rectangle routine at offset 0x142794. The emulator intercepts graphics context selection, color and clear commands and supplies labels with Pillow. The PNG records this simulated surface. Rectangle corners are square.

Fresh ARM instances restored the edited settings from a host file and rejected a truncated record. This does not verify flash writes or radio boot restore. Physical event delivery, frame scheduling, native fonts, memory allocation, DSP transport and real power cycles remain open. No device was flashed.

## Settings and audio follow-up

EXIT returns the emulator to a SET > TX EQ button and rebuilds the native root list. Reopening preserves the shared values. Desktop storage flushes the new record before replacement and keeps the previous validated record as a backup. A corrupt pair falls back to bypass and flat defaults.

The ARM build includes ssb_live.c. The panel publishes a complete 21-float cascade, revision and enable state on each edit. The serialized consumer takes the latest pending change between four-sample blocks and crossfades over 960 samples at 48 kHz. The model clamps output to full scale. It does not implement radio headroom management, asynchronous hardware transport or a SHARC binary. The desktop window does not stream audio. Run python txeq/test_live.py to feed the emulated consumer. The test measured +3.0 dB at 2400 Hz after a queued change. Native menu, panel recovery and desktop EXIT/reopen checks passed.

Hardware dependencies remain the LCD compositor and physical event callbacks, a verified storage allocation and boot loader for EQ records, and the CPU-to-SHARC command and acknowledgement path. The emulated addresses and files have no established hardware equivalents.
## W1.4 panel and persistence follow-up

The intended route is SET > TX EQ, the last entry in the root Settings list. The desktop emulator starts inside the EQ. EXIT reveals the SET > TX EQ shortcut. Tap BYPASS to enable EQ. Tap the band count to switch layouts. Select a band for gain or tap its frequency or Q control before turning the dial. RESET affects the selected layout. Changes save automatically.

The panel harness loads the verified W1.4 CPU when available and falls back to W1.3 for initial builds. panel_runtime.c implements the 48 kHz panel math and bitmap labels using ARM instructions. The simulated LCD still supplies the context, color and drawing surface. Desktop events supply input. The panel ELF remains separately mapped in the emulator.

Version 4 is a 100-byte CRC-protected record containing both profiles and a shared enable flag. Older 40 and 70 byte records are accepted. The desktop saves to a host file and keeps a backup. No nonvolatile radio addresses have been allocated.

Build with txeq/build-native-lab.ps1. Run python txeq/test_profiles.py and python test_eq_link.py from the root in addition to the existing tests. The latter runs two independent ARM instances exchanging 180-byte lab frames and compares the received 65-word state with the DSP layout. Sequence tracking is per session. A producer restart requires resetting the receiver session. No hardware command ID, bus driver or live SHARC receiver is implemented. These changes do not alter the offline firmware container.

## Native selection and dial follow-up

Run python txeq/test_navigation.py after building the ARM panel. The root list now resolves TX EQ immediately after OTHERS. The original 13 selections and route records are checked. Screen 361 is reserved because the selector returns it for non-screen rows. TX EQ uses 362 in the emulator.

The harness supplies a list cursor, runs the selector at offset 0xa0778 and the route lookup at 0xeb070, and copies the selected screen and menu IDs into emulated context. It executes the route callback at 0xe7d38 and the stock dispatch fragment from 0x90ef8 through the indirect preparation call at 0x913cc. It stops before compositor refresh at 0x91420. The desktop still supplies the input events. This does not exercise the physical MENU key.

All 45 frequency, gain and Q fields across both layouts use the native numeric editor at 0x9ee90. Ten additional gain rows support half steps in ten-band mode. The W1.4 settings regression exercises all 384 preset and bandwidth combinations. No radio flash or update container was modified.

## Input routing and view update

This supersedes the previous dispatch stopping point. The emulator executes the view update calls at 0x91420 through 0x91450 and stops before the pop at 0x91454. The graphics backend still supplies a simulated LCD.

The emulated primary touch router at 0x102e8c now uses a copy of the original 52 maps plus a panel-only entry. The call at 0x102e9c resolves to panel_touch_map while the lab overlay is installed. The original selector handles other screens. The stock router records touch coordinates and invokes the hit tester. The desktop still provides pointer phases.

The desktop writes synthetic scaled steps at 0x203801a1 and direction at 0x203801a7. The panel adapter temporarily selects the target row and enters the native post-scaling handler at 0x3fbc8. A matching push instruction at the emulated trampoline balances its register restore. This tail reads the event bytes, calls the numeric editor and requests redraw. Physical encoder sampling, acceleration and real scheduler delivery remain unverified. Never use these scratch mappings on hardware without verifying ownership.

Build with txeq/build-native-lab.ps1 and run python txeq/test_navigation.py. Regression coverage includes all original root touch map selections, four corners, input suppression on another screen or while dragging, multi-byte step splitting and the stock redraw flag. Only the lab overlay was updated.
