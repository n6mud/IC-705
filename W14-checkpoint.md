# W1.4 offline checkpoint

Do not install build/w14-bandwidth-lab/W1.4-bandwidth.test-container. This bandwidth experiment inherits the W1.3 EQ and excludes the desktop EQ overlay. SHA256 566868d2512be4c340cdebc4539bbc3d9d03e0abf859649daa52ab1d32f7cce8.

1. Memory. The builder checks expected ARM bytes at file offsets 0x31b960 and 0x31ba00 and checks SHARC loader records against DM 0xc2500 and PM 0x131680. Runtime ownership and space for the ARM UI remain unresolved.
2. Display and controls. The native panel test runs with host events and a simulated surface. Radio event registration, LCD context and font rendering remain open.
3. Audio. The ARM test consumer runs both EQ sizes. Hardware needs the actual SHARC message dispatch, coefficient update and acknowledgement with block boundary synchronization.
4. Bandwidth. The offline CPU selector encodes low in bits 0 through 3 and high in bits 6, 7 and 15. The tests exercise seven mode bits and both flags. Verify that every consumer permits repurposing bit 15 before hardware use. Verify the DSP index on the running target and test saved preset migration.
5. Storage. Host restart and corrupt record tests passed. Identify reserved radio storage, commit and boot callbacks and verify actual cold starts.
6. Package. Independent decoding and emulated sector selection passed. Full execution, installation and recovery remain untested.

## Reproduce from project root

    python w14_lab.py
    python test_menu_w14.py
    python test_update_w14.py
    python txeq/test_native_panel.py
    python txeq/test_live.py
    python txeq/test_tx6.py

## Superseding offline build

Retire the original bandwidth experiment above. Several DSP readers extract bits 8 through 15 of DM 0xb2c0c. The first build could change their mode. The revised build saves the wire word at DM 0xc3580, clears bit 15 before the mode comparison at 0x12650c and redirects the bandwidth and change readers to the saved word. Disassembly and synthetic checks cover the identified path. The wire encoding assumes mode values under 128. Indirect readers, initialization and concurrent updates need further validation.

The isolated bandwidth package is under build/w14-isolated-lab. The latest experimental file is build/w14-eq-lab/W1.4-eq.test-container with SHA256 720460fd167cb61b5487ad7703b3f815716a66e91ecfb99bd9bec126e54aaf1f. Both share version 3.14 so same-version sector selection skips the DSP. Neither is for installation.

The EQ experiment contains ten Zeus stages bypassed on startup, 40 coefficient words and 20 history words. Both fixture sizes use the same allocation. The comparison uses SciPy against emulated ARM audio. It does not execute the SHARC cascade. The panel remains a separate emulator overlay. Live transport, native display and persistent storage are outstanding.

After the earlier commands run

    python test_eq_loader.py
    python w14_eq_lab.py
    python test_update_w14.py --eq
