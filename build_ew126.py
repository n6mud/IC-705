"""Package the persistent ARM editor, preserving the entire EW125 DSP."""
from live_panel import update,compile_panel,test,ROOT,w
from test_live_panel import exercise
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
import w14_lab
from build_ew122 import selection

def build(tmp):
    lab=ROOT/'build/w14-eq-lab'
    source=lab/'EW125-unverified/705EW125.dat'
    raw=source.read_bytes()
    assert sha256(raw).hexdigest()=='c88d3d77ba6519aa23b8750420901e745d7c783e01bd18204e1508ad0ae63b54'
    before,after=tmp/'original',tmp/'new'
    w.decode_file(source,before,independent=True)
    original=(before/'main.application.bin').read_bytes()
    assert original.count(b'EW1.25:  ')==1
    compile_panel()
    app=update(original).replace(b'EW1.25:  ',b'EW1.26:  ')
    trial=w.repack(raw,app)
    assert all(w.parse(trial)['checks'].values()) and trial[32:36]==b'3.18'
    path=tmp/'705EW126.dat'
    path.write_bytes(trial)
    w.decode_file(path,after,independent=True)
    for file in before.glob('*.bin'):
        if file.name in ('main.lzss.bin','main_body.clear.bin'):continue
        expected=app if file.name=='main.application.bin' else file.read_bytes()
        assert (after/file.name).read_bytes()==expected,file.name
    result=(after/'main.application.bin').read_bytes()
    dsp=(after/'dsp.image.bin').read_bytes()
    test(result)
    exercise(result,dsp)
    selection(original,b'3.17',trial)
    selection(original,b'3.18',trial)
    w14_lab.test(result,dsp)
    out=lab/'EW126-unverified'
    out.mkdir(exist_ok=True)
    dest=out/path.name
    if dest.exists() and dest.read_bytes()!=trial:raise FileExistsError(dest)
    dest.write_bytes(trial)
    assert trial==dest.read_bytes()
    digest=sha256(trial).hexdigest()
    (out/'README.txt').write_text('EW1.26 experimental test image. FUNCTION page 2, fourth tile in top row opens TX EQ. EQ stays open over the main view. Tap X to close. Physical PTT behavior unverified. EW125 DSP unchanged. Bench verification pending.\nSHA256 '+digest+'\n')
    print(dest,len(trial),digest)
if __name__=='__main__':
    with TemporaryDirectory() as tmp:build(Path(tmp))
