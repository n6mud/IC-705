"""Offline application overlay for the EW1.38 EQ regression suite."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from elftools.elf.elffile import ELFFile
CODE = 0x20379900
STATE = 0x20379dfc
BASE = 0x20005000
HOOKS = {
    "dispatch": (0x2007edd4, 0xebfff945),
    "poll": (0x2007f134, 0xebfff8d2),
    "send": (0x20109c58, 0xeb0016b7),
    "mode": (0x200d44f0, 0xe1a0000a),
    "key": (0x2011b8a4, 0xe3110020),
}


def apply(app):
    """Build an offline EW1.38 EQ application for simulation."""
    if sha256(app).hexdigest() != "d8e2600037681108ae950a078f8fdb128d7fb132e538692cbf1b77dbd5034a9e":
        raise ValueError("Expected the original EW1.38 EQ application")
    result = bytearray(app)
    if any(result[CODE-BASE:STATE+4-BASE]):
        raise ValueError("AUTO TUNE region occupied")
    source = Path(__file__).with_name("txeq") / "tune_button_lab.S"
    with TemporaryDirectory() as directory:
        obj = Path(directory) / "tune.o"
        subprocess.run([sys.executable, "-m", "ziglang", "cc", "-target",
                        "arm-freestanding-eabihf", "-mcpu=cortex_a9", "-c",
                        f"-DTUNE_STATE={STATE}", str(source), "-o", str(obj)], check=True)
        with obj.open("rb") as stream:
            elf = ELFFile(stream)
            assert not elf.get_section_by_name(".rel.text")
            code = elf.get_section_by_name(".text").data()
            symbols = {s.name: s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
    if CODE + len(code) > STATE:
        raise ValueError("AUTO TUNE exceeds reserved lab space")
    result[CODE-BASE:CODE-BASE+len(code)] = code
    for name, (site, original) in HOOKS.items():
        if struct.unpack_from("<I", app, site-BASE)[0] != original:
            raise ValueError(f"Unexpected instruction at {name}")
        delta = CODE + symbols[name] - site - 8
        assert delta % 4 == 0 and -0x2000000 <= delta < 0x2000000
        branch = 0xeb000000 if name in ("dispatch", "poll", "send") else 0xea000000
        struct.pack_into("<I", result, site-BASE, branch | ((delta // 4) & 0xffffff))
    return bytes(result)


