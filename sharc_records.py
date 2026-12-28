"""Extract the candidate IC202 loader records, keeping offsets in dsp.image.bin."""
from pathlib import Path
from hashlib import sha256
from struct import unpack_from
from collections import Counter
import csv

folder = Path(__file__).parent / 'build/decoded'
image = (folder/'dsp.image.bin').read_bytes()
if sha256(image).hexdigest() != '0bf7c9921e3c603dda92a7cac2f688a100f39084fd4fe115efcf82d454fdadf4':
    raise ValueError('Requires E141 DSP image')
data = image.translate(bytes(int(f'{v:08b}'[::-1],2) for v in range(256)))
start, end = 0x40008, 0x633e4
pos = start + 256*6
sizes = {1:0, 2:0, 3:2, 4:4, 5:6}
records = []
while pos < end:
    kind, count, address = unpack_from('<III',data,pos)
    if kind == 0:
        break
    size = sizes[kind]
    payload = pos+12
    records.append((hex(pos),kind,hex(address),count,size,hex(payload),count*size))
    pos = payload + size*(count + (count%2 if size in (2,6) else 0))
if pos != 0x62dd8 or data[pos:pos+8] != bytes(8):
    raise ValueError('Unexpected loader layout')
(folder/'ic202.bit_reversed.bin').write_bytes(data[start:end])
with (folder/'ic202.csv').open('w',newline='') as f:
    out = csv.writer(f)
    out.writerow(['header_offset','type','target','words','bytes_per_payload_word','payload_offset','payload_bytes'])
    out.writerows(records)
print(len(records),'records',Counter(row[1] for row in records))
print('First constants',unpack_from('<6f',data,0x40614))
