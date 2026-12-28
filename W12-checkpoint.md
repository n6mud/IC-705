# IC-705 W1.2 offline checkpoint

The latest candidate is build/w12-tx-verified/W1.2.test-container. Its SHA-256 matches results.json in that directory. Keep this as a lab artifact. Hardware operation remains unverified.

Run these from the project root with Python. All three passed on 2026-12-16.

- python test_menu_w12.py checks 96 selector cases, the version row and 86 RX width and edge cases.
- python test_tx_w12.py checks the decoded filter coefficients in a signal model and regenerates tones.csv. It omits the compressor, oscillator and RF stages.
- python test_update_w12.py checks emulated version selection in both directions and same-version skips. It cannot establish successful installation or rollback.

The candidate uses a fixed five-band profile recorded in results.json. The interactive panel is in txeq/TX-EQ.html. The next useful offline check is to trace audio samples through the DSP execution path for 4kEQ and 5kEQ and compare with plain 4000 and 5000. The coefficient model alone cannot establish that live audio passes through the EQ.

The decoded selector trace in test_route_w12.py passes all eight routes. Selectors 6 and 7 reach the cascade with input and output at 0xb8ca2. Other selectors traverse ten delay-reset stores. route-trace.json records the paths. This is branch interpretation and native-loop inspection, not a complete SHARC execution test. Full instruction execution and hardware behavior remain unverified.
