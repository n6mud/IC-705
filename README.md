# IC-705 wide SSB development

The C library implements 50–4000 Hz and 50–5000 Hz voice passbands for upper and lower sideband. Each transmit or receive path needs its own SsbFilter instance. Call ssb_init to select the profile and sideband. Changing either clears the filter history. ssb_transmit converts real audio into complex baseband and ssb_receive converts complex baseband into real audio. Positive baseband frequency corresponds to USB.

## Windows build and test

```powershell
cmake -S . -B build
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
```

## Processing sample captures

Run these examples in cmd.exe with the Visual Studio multi-configuration build.

```bat
build\Release\ssb_process tx usb 5000 < audio.f32 > transmit.iq
build\Release\ssb_process rx usb 5000 < transmit.iq > recovered.f32
```

Both streams use 16000 sample frames per second and native binary floats (little-endian float32 on Windows). Audio has one float per frame. I/Q has two floats per frame, I first. The processor emits one output frame per input frame. Append 2048 zero frames to capture the full filter tail at end of input.

## Firmware integration status

This project builds a host executable and a portable DSP library. The 2049-tap reference filter has 64 ms group delay per path. Integrating it into the IC-705 requires identifying the actual sample stream, format, and processing budget, connecting the radio's profile controls, and verifying TX and RX responses on hardware. The build produces no radio update image.

## Radio integration

The first hardware-facing tool reads the radio's stock SSB filter settings over USB CI-V. Install pyserial with `python -m pip install pyserial`. Select USB or LSB voice mode, then run `python radio_snapshot.py COM4 --baud 19200` using the actual CI-V port and configured baud rate. The default radio address is A4. Use `--address` for a custom hexadecimal address.

Capture one snapshot with the RX filter at 3.0 kHz and another at 3.6 kHz. The expected RX codes are 34 and 40 (packed decimal). The TX field records the configured WIDE preset regardless of which TX preset is active. These observations establish stock control values for comparison during firmware development. CI-V does not expose the internal DSP command or sample stream through these queries.

[IC-705 CI-V Reference Guide](https://www.icomeurope.com/wp-content/uploads/2020/08/IC-705_ENG_CI-V_1_20200721.pdf)
