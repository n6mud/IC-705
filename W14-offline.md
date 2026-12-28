# W1.4 offline integration and recovery

## Current callback build

The limited archive patches the settings copy at application offset 0x63ce8. Its wrapper calls the original Thumb copy and flags deferred initialization. The presentation callback at 0x1385ec starts EQ once, checks for provisioned slots and queues nine indexed words per idle refresh. The standard archive leaves sending disabled. Only the limited image includes the matching SHARC dispatch vector. A new revision restarts at index zero. Queue submission still has no physical acknowledgment or retry on lost delivery.

The slot layout defaults to two unset values. No radio addresses have been assigned. With explicitly allocated slots the service commits after 30 quiet refreshes or panel close. Run python test_w14_service.py for the startup, unbound, interrupted transfer, edit and cold restore tests. Only that isolated test supplies synthetic addresses to the startup callback.

The callback-test-unverified directory holds a separate offline candidate. Do not flash. The stock restore and refresh paths, scheduling, memory use, storage allocation, physical command ownership and recovery remain unverified on hardware.

## Earlier build notes

Do not install any experimental DAT or test-container. The most recent CPU fix exists only in build/w14-eq-lab/TX-EQ.emulator.zip. The two CPU mode comparisons at offsets 0x1148cc and 0x1148d0 must ignore selector bit 15. Earlier test containers still include that conflict.

| Item | Evidence and limits |
|---|---|
| 1 | The emulator manifest records disjoint address ranges. The largest zero or FF run was 1260 bytes. Code needs 12836 bytes plus data and tables. No radio allocation verified. |
| 2 | The archive contains the patched CPU and separately mapped extension. Reload needs no ELF installation. It still requires emulated memory at 0x21000000. |
| 3 | ARM command 0x22 at 0x204987d8 passes the change check at offset 0x114894 and queue at 0x204988e0. The 74-slot ring emits the word at 0x20380b38 and requests interrupt 0xa2. No EQ payload command identified. |
| 4 | Separate ARM models exercise lab messages and filter state. Live SHARC receiver missing. |
| 5–6 | Cold launches restore both profiles from host storage. The RAM settings base 0x203eaa49 does not establish nonvolatile ownership. Radio boot and commit routines remain unconnected. |
| 7 | Firmware selection, touch routing, scaled dial handling and view refresh execute in emulation. Physical inputs and compositor remain open. |
| 8 | audio.csv contains 768 preset rows using 256 distinct EQ and filter combinations. Presets share the same bank. |
| 9 | Default ten-band response peaks at +10.67 dB near 4496 Hz. Ten aligned +6 dB boosts at 2400 Hz clipped 2160 of 2400 measured samples at 0.01 full scale. No automatic gain change applied. Headroom management is required before use. |
| 10 | Independent decoding, container checks and 36 updater selection cases passed. The updater tests cover the earlier container only. |
| 11 | Offline rollback checks below. Hardware recovery unverified. |
| 12 | Emulator archive only. No installable candidate. |

## Reproduce

Run the native lab build, then python w14_virtual.py, python test_w14_queue.py, python test_w14_audio.py and python test_update_w14.py --eq. Run python txeq/test_navigation.py, python txeq/test_profiles.py and python test_eq_link.py for the underlying overlay tests.

## Recovery boundaries

For emulator rollback, close the emulator and preserve desktop-eq.bin, desktop-eq.backup and desktop-tbw.json in build/native-txeq-lab. Restore a known saved copy or use a fresh temporary profile. The loader checks the primary and backup before falling back to bypass. Rebuild the virtual archive from the pinned baseline if its hashes fail.

The original E141 file at C:/Ham Radio/Icom 705/705E141/705E141.dat matches SHA256 707d40103806f15d757767c0859315200a58322b6f0e32a3e7c87d8467db74c6. Preserve it separately. Experimental folders contain other files with the same name. The native updater selected DSP sectors for 3.14 to 3.06 and skipped same-version pairs. This does not establish downgrade acceptance or bootloader access. Do not attempt a hardware rollback with these experimental files. A verified independent restore path and original device backup are still needed.

## Sample peak protection follow-up

The rebuilt emulator uses 13048 bytes of ARM code. The 48 kHz ARM audio model now limits each active EQ branch to 0.89 full scale before crossfading. It uses immediate gain reduction, a 25 ms hold and a 100 ms release time constant. Bypass stays dry. The accepted overall coefficient gain now covers ten broad +6 dB sections, with a bound of 1024. The CSV still reports linear filter responses before limiting.

Run python test_w14_audio.py after rebuilding the native lab and virtual archive. In the 2400 Hz overload case the last 2400 samples had zero clips and 0.000022 percent steady-state harmonic distortion. Both layouts passed the wide boost and bypass checks. This measurement excludes attack transients and does not measure intersample peaks, downstream IF overshoot or RF emissions. The SHARC image does not implement this limiter. The virtual archive remains unsuitable for installation.

## Compact emulator build and bus follow-up

The virtual extension now occupies a 128 KiB mapping at 0x21000000. The linker script txeq/panel_lab.ld places code at 0x21019000 and limits the end to 0x21020000. The latest ARM code is 13624 bytes. The archive manifest checks allocation boundaries. Rebuild with txeq/build-native-lab.ps1 followed by python w14_virtual.py. Earlier emulator archives use a different address layout.

Run python test_w14_slots.py to exercise two independent 108-byte settings slots. The caller must provide separate erase units, preserve the last committed slot, write the final marker last and verify readback. The test covers every truncated write, a bit flip in every byte, sequence wrap and both slot orders. No device storage driver is bound. The desktop continues to use its original files.

Run python test_w14_bus.py after rebuilding the limited emulator. The virtual ARM sender queues two bursts of 45 indexed halfwords under an exclusive queue assumption. The lab replaces the 0xfe stub vector and runs the stock dispatcher at 0x125c41. This opcode has no verified hardware assignment. Only the emulated bus is supported. Rebuild in order with txeq/build-native-lab.ps1, python test_sharc_limiter.py, python w14_virtual.py and python w14_virtual.py --limited.

## SHARC instruction and allocation follow-up

Run python sharc_lab.py and python audit_sharc.py from the project root. The SHARC test disassembles the W1.4 VISA path and interprets the subset reached by the EQ hook. It uses the packaged ten-stage descriptor and a separate five-stage fixture. The model uses single precision, abstract call frames and synthetic inputs. It checks bypass, state clearing, register restoration and section counts. It does not implement processor timing, interrupts, DMA, SHARC limiter code or physical execution.

The memory audit uses Table 4 of the [ADSP-21478 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ADSP-21477_21478_21479.pdf). The 230 original records and seven added records were compared after conversion to short-word units. The original 48-bit program segment ends just 22 short words before the added program. The contiguous tails after the final added program and data records are 21190 and 10748 bytes respectively. Neither tail has verified runtime ownership. Three potential address literals cross instruction boundaries. The fourth, at DM 0xb868d, ends an increasing 80-value sequence and appears numeric. Indirect references, dynamic allocations and stack use remain unresolved. The separate ARM virtual mapping has no confirmed hardware backing.
## SHARC limiter and integrated offline path

The latest archive is build/w14-eq-lab/TX-EQ-limited.emulator.zip. It holds the emulated ARM extension and a DSP image with a sample limiter after the EQ cascade. Reproduce with the native lab build and these commands from the project root.

    python sharc_limiter.py
    python test_sharc_limiter.py
    python audit_sharc.py --limited
    python w14_virtual.py --limited
    python test_w14_bus.py
    python test_w14_slots.py
    python check_limiter_container.py

The limiter runs four samples per call at SW 0x131700. DM 0xc2461 through 0xc2469 hold gain, hold duration and constants. Bypass resets the state. The restricted interpreter uses an approximate reciprocal seed and single precision. Both overload runs peaked near 0.89 with a maximum absolute difference of 1.2e-7 against the ARM model. The test injects the EQ state and checks hold, release and bypass. No cycle timing or actual DSP execution has been measured.

Nine added records passed the loader overlap check. The two additional literal hits at offsets 0x5b098 and 0x5b136 cross instruction boundaries. The remaining contiguous program and data tails measure 20134 and 10748 bytes respectively. Runtime ownership remains unknown.

The limited bus test uses archived ARM and SHARC images. The host models interrupt handoff and passes captured command words to the interpreted stock dispatcher. A second ARM instance provides a reference for comparison. The DSP publishes a local acknowledgment. The physical return path is unverified.

The temporary container check excludes the virtual UI mapping and retains the experimental 3.14 tag. It only verifies encoding and readback. No hardware installation or recovery has been demonstrated.
## Contiguous CPU image and DSP receiver

This supersedes the separate ARM mapping described above. Both emulator archives now load one contiguous CPU image. The stock application ends at 0x2036a1a0. The panel tables begin at 0x2036a200 and the image ends at 0x2037f000, leaving 4096 bytes before the startup data destination. The recovered Thumb scatter loader at application offset 0x2c8 ran in Unicorn, copied initialized data, cleared the specified RAM and left the image intact. Full runtime ownership, actual boot and hardware event registration are unconfirmed.

The limited DSP image adds a 50-word mailbox at DM 0xc2470, an audio block handler at SW 0x131900 and a command receiver at SW 0x131b00. The receiver checks order, CRC32, enable, band count and revision. It relies on ARM validation for coefficient stability. The audio handler clears histories, applies the bank and acknowledges the revision. Unlike the reference ARM path it does not crossfade. Timing, transient response and runtime memory ownership remain unverified.

Rebuild the native lab and both virtual archives after layout changes. Run python test_w14_bus.py, python test_w14_slots.py and python check_limiter_container.py. The transient package now includes the contiguous CPU code and the DSP receiver. Independent decode passed. No hardware DAT was retained. The two-slot provider still uses host files. No verified nonvolatile storage allocation or radio save and boot callbacks have been identified.
## Settings storage follow-up

The desktop panel now uses two slots and can import the earlier EQ record. The host adapter invokes ARM offsets 0x59464 for writes and 0x59698 for reads. Both use 0x5732c to split logical addresses across two banks at 64-byte boundaries. Unicorn intercepts the low-level transfers at 0x56b18 and 0x56bc4. All storage is simulated. The host snapshots use .a and .b suffixes. The two offsets in settings_device.py belong exclusively to the synthetic device.

In the lab, the native read fragment at 0xd6c24 reads 0x1099 bytes from logical 0x392c0. The restore fragment at 0x63cd8 copies that block to RAM 0x203eaa49. The six preset bytes start at logical 0x392ea. This block contains existing radio settings. Its surrounding space has no established allocation for EQ.

Run python test_w14_slots.py. The test checks native preset recovery and interrupts the 109-byte invalidate, payload and final marker sequence at each byte boundary. A complete write requires readback. The actual radio still needs verified slot ownership, commit scheduling and startup binding. No radio storage was accessed.
## Firmware callback integration

The CPU now calls the EQ touch handler from 0x103738, routes dial entry 0x3fd58 through a screen check and draws the panel before the original call at 0x1385ec. Run python txeq/test_dispatch.py to exercise these instructions. The test stops at the original graphics presentation entry. LCD output, physical events and menu exit timing still require hardware observation.

The ARM settings adapter reads and writes two caller-supplied logical offsets through the native 64-byte storage routines. The dispatch test binds an isolated device, exercises close, cold restore, a failed partial write and retry. There is no verified radio storage allocation. The adapter defaults to unbound and no radio startup call supplies those offsets. The CPU still requires a physical sender and corresponding DSP bus handler. The host bridge remains in the bus test.

The latest package check independently decoded the combined CPU and DSP payloads. The temporary container was discarded. See integration-check.json and limiter-validation/roundtrip.json in build/w14-eq-lab. These results do not authorize installation.

## ARM queue and storage regression tests

The virtual ARM allocation begins at 0x20379e00. The linker and bundle builder enforce the upper bound at 0x2037f000 and check separation from menu strings. Hardware runtime availability remains unverified.

Run python test_w14_bus.py after rebuilding the limited emulator. With EQ_VIRTUAL_BUS defined, lab_queue_eq snapshots a revision, computes the frame CRC and calls the stock enqueue routine 60 times. It requires exclusive queue access and rejects stale revisions and pending traffic. The harness drives interrupts, captures the synthetic 0xfe packets, reassembles the bytes and transfers the validated bank to the DSP mailbox. The stock SHARC dispatcher at 0x125c41 is a candidate for further study. No command ID is reserved for EQ on the radio.

Run python txeq/test_dispatch.py to check both slot positions, changes after binding and all 109 same-session retry boundaries. On restart a surviving valid profile can load even if the other slot is damaged. The adapter leaves writes disabled if either slot contains unrecognized data, including a torn record. Slot ownership and recovery after an actual power failure remain unverified.


The desktop and packaged slot simulations now call eq_storage_start and eq_storage_flush. ARM code owns record selection, readback and sequence advancement. The host snapshots committed bytes using temporary files and checks for changes from other sessions. Test with python test_w14_slots.py. Physical slot addresses and radio boot bindings are still unknown.
## Stock nonvolatile storage ranges traced from W1.4

Application routine 0xd1050 reads the following logical ranges. End addresses are exclusive.

| Start | End | Use observed |
|---|---|---|
| 0x00000 | 0x35170 | Bulk read including both emulator slot addresses |
| 0x35180 | 0x37310 | Settings block |
| 0x37340 | 0x37c4a | Settings block |
| 0x37c80 | 0x38d18 | Settings block |
| 0x38d40 | 0x38ea5 | Settings block |
| 0x38ec0 | 0x3abf4 | Settings block |
| 0x3ac00 | 0x3b200 | Eight selectable 192-byte records |
| 0x3fc80 | 0x3fc81 | Record selector |

Routine 0x2d24 also supports a 404-byte write starting at 0x3fd00. Other writers use computed addresses. Gaps in this partial map do not establish a reservation for EQ.

The stock bulk commit at 0x63c10 can write all logical bytes from 0 through 0x355bf. It clamps the compare length to 0x355c0, writes changed 1024-byte chunks, then tail-branches to the writer for the residual range. trace_bulk_commit.py runs this path on differing buffers with eight lengths. The direct ARM inventory now includes 23 branch transfers to the logical writer in addition to 133 calls. Stock writers also address 16-byte fields starting at 0x3ff40 and 0x3ff70. Two indexed writes at 0x109118 and 0x10912c use 0x2eda3 + 8*i and 0x2f703 + 16*i respectively. The selector bounds and remaining indirect paths have not been fully established.
## Internal slot eligibility

The assessment in assess_internal_slots.py examines all 2,048 aligned positions. The bulk commit overlaps 1,708. For each of the other 340, the native writer at 0x1090d0 emits an overlapping 16-byte write when its table contains the corresponding unsigned halfword. The harness sets that halfword directly. This establishes a condition for overlap, not that factory settings or a supported menu operation produces those values. The caller at 0x10921c fills the table from a bitmap scan; the caller at 0x1093a0 uses an existing index. Without an invariant covering table restoration and editing, no internal slot qualifies on this evidence. The conservative allocation decision is to use the two microSD files. A complete map of reachable writes under every supported stock operation remains unresolved.
