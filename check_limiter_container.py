"""Offline transport test. No ARM overlay address is assigned on hardware."""
import sys
from w14_virtual import *
from sharc_limiter import image
target=lab/'limiter-validation'
target.mkdir(exist_ok=True)
with zipfile.ZipFile(lab/'TX-EQ-limited.emulator.zip') as z:
    cpu=z.read('cpu.bin')
assert len(cpu)==0x2037f000-BASE
dsp=image().translate(flip)
assert dsp==(lab/'limited.dsp-lab').read_bytes()
w.TAG=b'3.14'
trial=w.rebuild((w.lab/'W1.3.test-container').read_bytes(),bytes(cpu),dsp)
with TemporaryDirectory(dir=target) as folder:
    testfile=Path(folder)/'temporary.test-container'
    testfile.write_bytes(trial)
    decoded=Path(folder)/'readback'
    w.decode_file(testfile,decoded,independent=True)
    for file in (lab/'verified').glob('*.bin'):
        if file.name in ('dsp.lzss.bin','main.lzss.bin','main_body.clear.bin'):continue
        expected={'main.application.bin':cpu,'dsp.image.bin':dsp}.get(file.name,file.read_bytes())
        if (decoded/file.name).read_bytes()!=expected:raise ValueError(file.name)
    report=dict(scope='Offline container round trip. Contiguous CPU panel included, hardware bindings incomplete. No device installation.',sha256=digest(trial),size=len(trial),checks=w.parse(trial)['checks'])
    (target/'roundtrip.json').write_text(json.dumps(report,indent=2))
    print('Independent container decode passed',digest(trial))

if '--export-test' in sys.argv:
    if not all(report['checks'].values()):raise ValueError('Container checks failed')
    folder=lab/'eq-navigation-unverified'
    folder.mkdir(exist_ok=True)
    path=folder/'705E141.dat'
    if path.exists() and path.read_bytes()!=trial:raise FileExistsError(path)
    (folder/'README.txt').write_text(
        'Experimental W1.4 TX EQ offline test artifact. Do not flash.\n'
        'This is a modified image, distinct from the official Icom file with the same name.\n'
        'Restore and sender callbacks included. Missing SD slots are created at IC-705/TXEQA.BIN and TXEQB.BIN. Physical ACK unverified.\n'
        'Runtime addresses, bootability, device acceptance and recovery unverified.\n'
        'SHA256 '+report['sha256']+'\n')
    path.write_bytes(trial)
    if digest(path.read_bytes())!=report['sha256']:raise IOError('Export mismatch')
    print(path)
