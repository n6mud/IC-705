"""Read-only checks for decoded IC-705 E141 images. Run with python inspect_e141.py."""
from pathlib import Path
from hashlib import sha256
import struct

root = Path(__file__).parent / "build" / "decoded"
main = (root / "main.application.bin").read_bytes()
dsp = (root / "dsp.image.bin").read_bytes()
base = 0x20005000

def check(condition):
    if not condition:
        raise ValueError("Unexpected E141 layout")

def word(offset):
    return struct.unpack_from("<I", main, offset)[0]

for name, image in (("Main", main), ("DSP", dsp)):
    print(name, len(image), "bytes, SHA256", sha256(image).hexdigest())
for literal in (0x148164, 0x148168):
    start = word(literal) - base
    check(0 <= start <= len(main)-20)
    values = [int(main[start+i:start+i+4]) for i in range(0,20,5)]
    check(values == ([100,200,300,500] if literal == 0x148164 else [2500,2700,2800,2900]))
    print(f"Table at {start:#x}", values)
for i in range(6):
    row = 0x2e9f90 + i * 60
    label = word(row+36) - base
    name = main[label:label+32].split(bytes(1))[0].decode("ascii")
    check(name == "SSB TBW (" + ("WIDE","MID","NAR")[i//2] + ")")
    low, high, default = word(row+12), word(row+16), word(row+8)
    check((low,high)==(0,3) and default <= high)
    print(f"{row:#x} {name} {['lower','upper'][i%2]} RAM {word(row):#x} range {low}-{high} apparent default {default}")
