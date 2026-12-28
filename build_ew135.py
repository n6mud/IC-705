"""Package the 6 kHz SSB RX selector, with compatibility for EW134 EQ profiles."""
from live_panel import update,patch,compile_panel,test,ROOT,w
from rx6000 import widen,verify
from test_live_panel import exercise
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
import w14_lab
from build_ew122 import selection

def build(tmp):
    lab=ROOT/'build/w14-eq-lab'
    source=lab/'EW126-unverified/705EW126.dat'
    raw=source.read_bytes()
    assert sha256(raw).hexdigest()=='097f09cee8bdafeee9044f5871da98e37bc4a606866293dc8fbee5fcb6629a96'
    before,after=tmp/'original',tmp/'new'
    w.decode_file(source,before,independent=True)
    original=(before/'main.application.bin').read_bytes()
    assert original.count(b'EW1.26:  ')==1
    compile_panel(final_frame=True,modal=True,exit_main=True)
    app=widen(update(patch((ROOT/'build/ew124-trace/main.application.bin').read_bytes()))).replace(b'EW1.24:  ',b'EW1.35:  ')
    trial=w.repack(raw,app)
    assert all(w.parse(trial)['checks'].values()) and trial[32:36]==b'3.18'
    path=tmp/'705EW135.dat'
    path.write_bytes(trial)
    w.decode_file(path,after,independent=True)
    for file in before.glob('*.bin'):
        if file.name in ('main.lzss.bin','main_body.clear.bin'):continue
        expected=app if file.name=='main.application.bin' else file.read_bytes()
        assert (after/file.name).read_bytes()==expected,file.name
    result=(after/'main.application.bin').read_bytes()
    dsp=(after/'dsp.image.bin').read_bytes()
    verify(result)
    test(result)
    exercise(result,dsp,ab=True,final_frame=True,modal=True,traffic=True,exit_main=True)
    selection(original,b'3.17',trial)
    selection(original,b'3.18',trial)
    w14_lab.test(result,dsp)
    out=lab/'EW135-unverified'
    out.mkdir(exist_ok=True)
    dest=out/path.name
    if dest.exists() and dest.read_bytes()!=trial:raise FileExistsError(dest)
    dest.write_bytes(trial)
    assert trial==dest.read_bytes()
    digest=sha256(trial).hexdigest()
    (out/'README.txt').write_text('EW1.35 experimental EQ profile rollback fix with +/-18 dB gain in half-dB steps for both profiles. FUNCTION page 2, fourth tile in top row opens TX EQ. TX EQ remains open across underlying screen transitions until X is tapped. Tap X to close. Physical PTT behavior unverified. SSB voice RX code 43 requests a 6000 Hz span. EW124 DSP unchanged. Bench verification pending.\nSHA256 '+digest+'\n')
    print(dest,len(trial),digest)
if __name__=='__main__':
    with TemporaryDirectory() as tmp:build(Path(tmp))
