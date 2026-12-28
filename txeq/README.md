# TX EQ for IC-705 development

Open TX-EQ.html in Edge or Chrome. It works offline and contains the EQ and panel logic compiled from txeq.c and panel.h. No installation, microphone permission or radio connection is needed. This is an interactive prototype. The working W1.1 firmware has not changed.

## Band selection

Tap BANDS between the frequency and RESET to switch between 5 and 10 in the browser or ARM desktop emulator. Five is the initial mode. Ten-band mode starts with the [N6MUD Zeus table](https://n6mud.com/articles/zeus-sdr-10-band-eq/) and supports 40?6000 Hz and -13 to +6 dB in half steps. RESET restores the current mode's defaults. Each mode retains its edits during switching. Only the active profile is saved. The separate station output trim is excluded. In the browser use keys 6?9 and 0 for the additional bands. Save settings stores both the mode and all ten slots. Ten-band export uses IC705-TXEQ-2 and is incompatible with the five-stage W1.2/W1.3 firmware builders.

## Controls

The 480 by 272 panel starts flat in five-band mode. The following ranges describe five-band mode. Choose a band by touching its tile or the plot near its frequency. Drag vertically to adjust gain, or use the left minus and plus keys. Tap the gain number to return that band to 0 dB. The default centers are 70, 160, 320, 2400 and 5000 Hz. Each band can be independently set from 40 to 6000 Hz using the selected-band frequency field (1 Hz precision), or by dragging the panel header frequency (10 Hz per pixel). Band identities stay fixed even when frequencies cross. Each offers eleven gain positions from -5 to +5 dB.

Drag the Q number horizontally. The right minus and plus keys step by 0.1. Holding a button repeats. Q 0 is the widest setting and Q 10 the sharpest. The zero endpoint maps to 0.05 internally because an exact zero would divide by zero. The initial Q is 1.0. The cyan curve is the sum in dB of all five responses. The selected contribution is dashed amber. The points lie on the combined curve. The tile shows the individual gain. The plot is logarithmic from 40 Hz to 8 kHz and expands vertically if needed.

Tap EQ ON to bypass the EQ. The gray graph preserves the stored shape during bypass. RESET restores the default frequencies, flat gains and Q 1.0. Keyboard shortcuts are 1 through 5, arrow keys and B after selecting the panel.

The controls below the panel are for preview only. Try example loads an illustrative curve. Save settings writes frequencies, gains and Q values to local browser storage. Recall accepts older gain/Q presets with the original default frequencies. Undo and exported curves also include frequencies. Open audio lets you compare a local recording with and without the EQ, with 26 dB of input attenuation in five-band mode and 52 dB in ten-band mode to accommodate overlapping boosts. The playback engine uses ten Web Audio peaking filters with inactive gains set to zero. The C audio implementation is independently tested. The graph represents the EQ alone. The radio's transmit bandwidth, microphone response and compressor can change the final result. A 5 kHz boost cannot extend a narrower transmit filter.

## Hardware integration status

No new firmware or radio writes. The ARM object is relocatable. test.elf uses artificial host function addresses solely for simulation. Neither is an update file.

The W1.1 application stores the SSB bass and treble indices at 0x203eaa49 and 0x203eaa4e. The copy at application offset 0xcef70 reads them. The packet builder at 0x115628 maps them to 5-bit fields at bits 10 and 15 in command 0x40. The lower ten bits carry receive settings. test_w11.py exercises the actual ARM fragments for all 121 stock pairs with neutral receive fields. These fields alone cannot carry five independent gains and Q values.

The decoded SHARC code at short-word address 0x12e02d reads DM 0xb2c13 and extracts these two TX fields. The other path at 0x12df5b reads the lower fields. The TX call at 0x12eb8c targets 0x12e01b. The observed settings-change path calls 0x12dc51, where the branch at 0x12dc98 sets a count of two. The four-sample loop at 0x12e046 calls the cascade at 0x128877. The working mathematical model uses a gain followed by four normalized coefficients per stage. export_cascade produces 21 float32 values. The model does not verify SHARC execution.

On-device work still requires identifying a screen registration and event path, implementing the graphics and math callbacks against the native runtime, verifying the TX sample rate and the placement of the compressor, allocating independent DSP state, and implementing a synchronized CPU to DSP transfer. Preserve all RX bits and avoid updating live coefficients halfway through a block. Before hardware use, handle transition smoothing, persistence, headroom, clipping and recovery. The host C prototype resets a section's state on edit. Do not wire that behavior directly to a live transmitter.

## Rebuild and tests

In txeq run build.ps1 with Python and ziglang 0.17.1 installed. The ARM target is Cortex-A9 with a test hard-float ABI. Verify the actual firmware ABI before integration.

- node test_audio.js runs coefficient, impulse response, candidate SHARC packing and bypass checks at 12, 16 and 48 kHz.
- python test_arm.py uses unicorn and pyelftools for the compiled ARM logic with host math and display callbacks.
- python test_panel.py uses Playwright and Edge for pointer, preset and playback checks.
- python test_w11.py requires the local decoded W1.1 application in the parent workspace. No proprietary radio images are in the source package.

## Native settings integration work

See [NATIVE-INTEGRATION.md](NATIVE-INTEGRATION.md) for the native ARM menu/edit integration test, verified firmware interfaces, and remaining radio integration gaps. The emulator-only test adds a shared TX EQ settings menu and connects native numeric edits to the C EQ core. It does not connect the graph to the radio display, write persistent radio settings, or transfer coefficients to the radio DSP.
