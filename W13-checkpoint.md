# W1.3 shared SSB TX EQ ? offline checkpoint

Requested behavior: one Settings > TX EQ panel shared by all ordinary SSB TX bandwidths. AM/FM and other modes are outside this request. The five default frequencies are 70, 160, 320, 2400 and 5000 Hz; frequency, gain and Q remain user adjustable in the prototype. Switching bandwidth must preserve this one shared EQ profile and enable state.

## Implemented offline

w13_lab.py builds build/w13-shared-tx-lab/W1.3.test-container from the W1.1 baseline. W1.2 files are preserved. The bandwidth menu contains 2500, 2700, 2800, 2900, 4000 and 5000, with no 4kEQ/5kEQ selections. The DSP hook reads a dedicated enable word at DM 0xc2442 instead of inspecting the TX bandwidth command. Bit 0 selects the common five-stage cascade. Bypass clears the ten delay words. The candidate starts bypassed (enable word zero).

The enable address is an offline allocation, NOT a verified CPU command or settings address. The current candidate still contains a fixed build-time coefficient profile. The browser prototype supports adjustable bands, but no radio Settings screen or live CPU-to-DSP coefficient transfer is connected.

## Verification

- python w13_lab.py: independent container decode/readback, loader allocation checks, decoded instructions and float32 impulse model passed.
- python test_route_w13.py: 48 decoded branch routes passed (enable/bypass, six high cuts, four low cuts). The routing gate does not read the bandwidth command.
- python test_menu_w13.py: 72 menu/selector cases, version label and 86 RX width/edge cases passed.
- python test_update_w13.py: emulated version/sector selection passed. This does not prove installation or rollback.

These are offline checks, not full SHARC execution or hardware validation. The route test covers the injected gate; reachability from every radio mode/input remains unverified.

## Remaining integration

Identify and validate the native Settings screen registration and input callbacks. Add one TX EQ entry with enable, five frequency/gain/Q controls, reset and persistence. Implement a synchronized transfer of the shared profile to DSP with block-boundary updates, transition smoothing and headroom handling. Verify the hook is reached for ordinary SSB TX and is excluded from other modes. Then trace actual samples through the native DSP instructions for every SSB bandwidth before hardware testing.

## Native settings follow-up

The subsequent emulator-only menu and numeric edit integration is recorded in txeq/NATIVE-INTEGRATION.md. It uses separate test mappings and does not modify this W1.3 container. Native menu construction, list-view preparation, numeric edits, callback dispatch, shared state across 72 bandwidth combinations, and memory-record serialization are tested. Radio allocation, graphical screen/event integration, persistent storage and CPU-to-DSP transfer remain unverified.
