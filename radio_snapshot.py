"""Read stock IC-705 SSB filter settings over CI-V and emit a JSON snapshot."""
import argparse
import json
import sys
import time


def query(port, address, command):
    controller = 0xE0
    port.write(bytes([0xFE, 0xFE, address, controller]) + command + b"\xfd")
    deadline = time.monotonic() + 2
    buffer = bytearray()
    while time.monotonic() < deadline:
        byte = port.read(1)
        if byte == b"\xfd":
            start = buffer.rfind(b"\xfe\xfe")
            if start >= 0 and buffer[start + 2:start + 4] == bytes([controller, address]):
                payload = bytes(buffer[start + 4:])
                if payload == b"\xfa":
                    raise ValueError(f"radio rejected {command.hex(' ')}")
                if payload.startswith(command):
                    return payload[len(command):]
            buffer.clear()
        elif byte:
            buffer.extend(byte)
    raise TimeoutError(f"no reply to {command.hex(' ')}")


def snapshot(port, address):
    mode = query(port, address, b"\x04")
    if len(mode) != 2 or mode[0] not in (0, 1):
        raise ValueError(f"select LSB or USB for this snapshot (mode reply {mode.hex()})")
    width = query(port, address, bytes.fromhex("1a 03"))
    if len(width) != 1 or width[0] & 15 > 9 or width[0] > 0x40:
        raise ValueError(f"invalid stock SSB width {width.hex()}")
    index = 10 * (width[0] >> 4) + (width[0] & 15)
    wide = query(port, address, bytes.fromhex("1a 05 00 19"))
    return {"address_hex": f"{address:02X}", "mode": ("LSB", "USB")[mode[0]],
            "filter_slot": mode[1], "rx_width_code": width.hex(),
            "rx_width_hz": 50 * (index + 1) if index < 10 else 600 + 100 * (index - 10),
            "tx_ssb_wide_preset_raw": wide.hex(" ")}


def main():
    import serial
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("--baud", type=int, default=19200)
    parser.add_argument("--address", type=lambda value: int(value, 16), default=0xA4)
    args = parser.parse_args()
    with serial.Serial(port=None, baudrate=args.baud, timeout=0.1, write_timeout=2) as port:
        port.port = args.port
        port.dtr = port.rts = False
        port.open()
        print(json.dumps(snapshot(port, args.address), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
