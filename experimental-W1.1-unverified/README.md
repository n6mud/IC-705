# IC-705 E141 experimental SSB build with 50 Hz lower cutoff

**Unverified hardware prototype. Do not install on a working radio.**
This file could prevent boot, leave the two processors running mismatched
versions or cause unintended RF emissions. It has not been tested on a
radio. The name matches the original firmware. Keep the two files separate.

The experimental file has SHA256
b42b7e9176c53a2ad08cf86878ea71c84f02a1431a3c832d95dfd853ea63b484.
The original has SHA256
707d40103806f15d757767c0859315200a58322b6f0e32a3e7c87d8467db74c6.

## W1.1 identification

The custom internal DSP program tag is 3.11. This is a local identifier,
not an Icom release number. The update header at 0x20 and expected ARM tag
at 0x74cc4 are 3.11. The DSP prefix at 0x40000 is 31101120. Public DSP Program
remains 1.12. The main CPU row label is CPU W1.1: and the base value is 1.41.
The W1.0 filters are unchanged. The DSP encoding seed was recalculated from
header bytes 28 through 43 and tested by decoding the resulting payload.

With synthetic installed tags, the 1.31 and W1.1 ARM selection routines
picked all four program sectors when moving between 3.06 and 3.11 in either
direction and skipped matching tags. This tests only the program selection
bit. It does not establish live DSP version reporting, installation, boot,
hardware compatibility or rollback. If the DSP still reports 3.06 the new
CPU compatibility check may fail. No write to a radio was attempted.

## Implemented changes

* SSB voice RX codes 41 and 42 select 4000 and 5000 Hz widths. At neutral
  Twin PBT the input edges are 50 to 4050 Hz and 50 to 5050 Hz. The
  original DSP computes RX processing from those edges. No RX coefficient
  table was replaced. SSB-D and other mode limits were left unchanged.
* SSB WIDE, MID and NAR offer 50, 200, 300 and 500 Hz lower edges and gain 4000 and 5000 Hz
  upper edges. For example, 50 to 5000 Hz spans 4950 Hz. The existing TX
  menu displays the edge pair in Hz. The 50 Hz choice replaces 100 Hz for all six upper cutoffs. Previously saved index zero now selects 50 Hz.
* TX uses bit 6 of the internal 0x22 command for the additional bank.
  SHARC reads the low nibble and adds 16 for the new bank. The cache mask
  includes bit 6. No change was made to CI-V command definitions.

## Evidence and limits

The stock SHARC short-word code at 0x126474 saves the RX word to DM
0xb2c0a. Routines at 0x127eb3 and 0x128654 extract the nine-bit fields.
At 0x126509 the TX path reads DM 0xb2c0c. Code at 0x12f1da extracts two
two-bit fields, computes an index, and uses gain address 0xb9230 and
coefficient address 0xb9030 plus 32 words per index. The change detector
starts at 0x12f2ad. The modified code points to 0xc2400 and 0xc2000.
Those addresses fall within block 2 SRAM in Table 4 of the
[Analog Devices data sheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ADSP-21477_21478_21479.pdf).
No existing loader record occupies that region. Runtime heap, scratch,
stack and DMA use remain unverified. ARM resource padding at application
offset 0x31b900 holds the new labels and RX code. Its runtime use is also
unverified. The updater may skip
a same-version component. Both modified components are needed.

The model uses eight biquads per filter at an inferred 48 kHz sample
rate and 12 kHz IF. The 16 original responses agree with the nominal
edges to within 21 Hz. The new designs use an eighth-order elliptic
prototype with 0.5 dB ripple and 100 dB stopband target, transformed to
bandpass and stored as float32. bank.csv reports calculated responses at
0.5 Hz spacing. Far stop indicates modeled attenuation at least 2 kHz
outside the passband. It does not predict RF spectral compliance.

Offline verification covered all container MD5 domains and size fields,
two decompression implementations, recovered image equality, preservation
of unrelated components, 231 loader records, patched SHARC disassembly,
24 distinct modeled TX responses, 288 ARM TX packing cases, 72 menu strings,
and 86 ordinary SSB RX mapping and edge cases. Tests execute selected ARM
routines with synthetic registers and memory. They do not run the complete
UI, SHARC execution, updater, FPGA or analog stages.

Before considering hardware use, verify memory ownership and same-version
programming on a recoverable bench unit. Confirm both processor images,
stock settings, display behavior, persistence, reset and rollback. Measure
RX sweeps on both sidebands and conducted TX response, distortion,
unwanted sideband and out-of-band energy into a properly rated dummy load.
No such hardware validation has been performed.

## Reproduction in this workspace

Run python experimental_w11.py, python test_menu_w11.py and python test_update_w11.py. The verified
container is build/experimental-W1.1/E141.test-container. Compare its SHA256
with the value above. The earlier filter_lab.py standalone experiment
overwrites two slots in an offline fixture only. It is not the final build.
The final build imports its filter design functions.

Dependencies include numpy 2.5.5, scipy 1.18.1, unicorn 2.1.4 and pypcode
4.1.0. The workspace contains the [SQ6EMM codec](https://github.com/sq6emm/ic705-ic9700-ic905-bring-your-own-firmware/tree/a91231f64e8afbe34353994786e8276a3b54f1a9)
in build/codec and [Ghidra SHARC](https://github.com/roblg/ghidra-sharc/tree/f4ebdfa7865241249dc8c918291ee55ea4af5a13)
in build/sharc with sharc214xx.slaspec compiled by pypcode's sleigh.exe.



Tests also use the decoded 1.31 and W1.0 builds in this workspace.
