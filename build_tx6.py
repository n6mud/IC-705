"""Generate the SSB transmit bank in the firmware's IF coefficient layout."""
import filter_lab as f
from txeq.bandwidth import LOW,HIGH,BANK
import csv

data=(f.root/'build/decoded/dsp.image.bin').read_bytes().translate(f.flip)
template=f.read(data,3)[0]
rows=[]
bank=bytearray()
for lo in LOW:
    for hi in HIGH:
        coeff,gain=f.design(lo,hi,template)
        rows.append(f.verify(coeff,gain,lo,hi,False))
        bank.extend(coeff.tobytes()+f.struct.pack('<f',gain))
BANK.parent.mkdir(exist_ok=True,parents=True)
BANK.write_bytes(bank)
with BANK.with_suffix('.csv').open('w',newline='') as stream:
    writer=csv.writer(stream)
    writer.writerow('low high measuredLow measuredHigh poleRadius minDb maxDb stopDb'.split())
    writer.writerows(rows)
print(len(rows),'stable filters passed edge, ripple and rejection checks')
