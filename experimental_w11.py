"""Experimental E141 build. See E141.md for unverified hardware assumptions."""
from filter_lab import (check, root, read, verify, design, flip, high, parse,
    sha256, md5, struct, lzss_compress, feedback_encode, decode_file, csv)
from ic_rza1_repack import repack
import trace_filters as arm
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2
import pypcode

low = (50,200,300,500)
lab = root/'build/experimental-W1.1'
original = root/'build/decoded'
def words(*values):
    return struct.pack('<'+'I'*len(values),*values)

def branch(pc,target):
    check((target-pc)%4==0 and abs(target-pc)<0x2000000,'branch')
    return 0xea000000 | (((target-pc-8)//4)&0xffffff)

def patch_arm():
    m=bytearray(arm.code)
    check(m[0x74cc4:0x74cc8]==b'3.06','old DSP compatibility tag')
    m[0x74cc4:0x74cc8]=b'3.11'
    check(m[0x35ffec:0x35fff6]==b'Main CPU:\x00','Version row')
    m[0x35ffec:0x35fff5]=b'CPU W1.1:'
    # Padding inside a static resource. Do not extend the executable into BSS.
    check(m[0x313e22:0x313e27]==b' 100\x00','TX low label')
    m[0x313e22:0x313e27]=b'  50\x00'
    pos=0x31b900
    check(not any(m[pos:pos+128]),'padding')
    m[pos:pos+30]=m[0x313e36:0x313e4a]+b'4000\x005000\x00'
    m[0x148168:0x14816c]=words(arm.base+pos)
    for row in (0x2e9fcc,0x2ea044,0x2ea0bc):
        check(m[row+16:row+20]==words(3),'upper menu max')
        m[row+16:row+20]=words(5)
    # OR upper selector into bits 4..6 before restoring the unrelated bits 4..5.
    # TX selector uses bits 6,3,2,1,0. Low nibble is unchanged on stock settings.
    m[0x114e60:0x114e84]=words(0xe5d60035,0xe59d1024,0xe1811200,0xe7c11010,
        0xe5d62034,0xe7c31112,0xe5d62036,0xe7c51212,0xe5841018)
    # Ordinary SSB only, preserving the limits for SSB-D, CW, RTTY and AM.
    check(m[0x2dd4f3]==40,'RX max')
    m[0x2dd4f3]=42
    def hook(pc,where,insns):
        block=words(*insns,branch(where+4*len(insns),pc+4))
        m[where:where+len(block)]=block
        m[pc:pc+4]=words(branch(pc,where))
    # Keep 0..40 unchanged. Map 41,42 to virtual steps 44,54.
    hook(0x6cfe0,pos+32,[0xe3510029,0x03a0102c,0xe351002a,0x03a01036,0xe2410004])
    # Stock center for ordinary widths. Put the lower edge at 50 Hz for wide SSB.
    hook(0x6d084,pos+64,[0xe30005dc,0xe3510ee1,0x81a000a1,0x82800032])
    check(len(m)==len(arm.code),'length')
    return bytes(m)

def swap(data):
    a=bytearray(data)
    a[::2],a[1::2]=data[1::2],data[::2]
    return bytes(a)

def patch_dsp(orig):
    check(orig[0x40000:0x40008]==b'30601120','old program prefix')
    data=bytearray(orig.translate(flip))
    data[0x40000:0x40004]=b'3110'.translate(flip)
    def visa(offset,expected,new):
        old=swap(bytes.fromhex(expected))
        check(data[offset:offset+len(old)]==old,'SHARC signature')
        data[offset:offset+len(old)]=swap(bytes.fromhex(new))
    visa(0x5e578,'023e 0010 8221 023e 0010 8001 023e 0000 0222',
                 '023e 0010 4621 023e 0810 0001 023e 0000 0422')
    visa(0x5e596,'0f14 000b 9230','0f14 000c 2400')
    visa(0x5e5a0,'0f15 000b 9030','0f15 000c 2000')
    visa(0x5e720,'00ff 000f','00ff 004f')
    # Relocate a full 32-entry bank, duplicating valid entries in unused slots.
    bank=bytearray()
    gains=bytearray()
    for index in range(32):
        k=(index>>2)&3
        if index<4:
            x,g=design(50,high[index],read(data,index)[0])
        elif index<16:
            x,g=read(data,index)
        else:
            x,g=design(low[k],4000+1000*(index&1),read(data,4*k+3)[0])
        bank+=x.astype('<f4').tobytes()
        gains+=struct.pack('<f',g)
    block=words(4,1056,0xc2000)+bank+gains
    end=0x633e4
    check(data[end:end+len(block)]==b'\xff'*len(block),'DSP space')
    data[0x62dd8:end+len(block)]=block+data[0x62dd8:end]
    return bytes(data).translate(flip)

def test_arm(m):
    arm.cpu.mem_write(arm.base,m)
    def call(start,r0,r1):
        arm.reg(UC_ARM_REG_R0,r0)
        arm.reg(UC_ARM_REG_R1,r1)
        arm.reg(UC_ARM_REG_LR,arm.base+0x5000)
        arm.run(start,0x5000)
        return arm.cpu.reg_read(UC_ARM_REG_R0)
    for mode in range(9):
        limit=call(0x6cf98,mode,0)
        check(limit==(42 if mode==0 else arm.code[0x2dd4f3+mode]),'mode limit')
        for idx in range(limit+1):
            width=call(0x6cfb0,mode,idx)
            expected=200*(idx+1) if mode==4 else 50*(idx+1) if idx<10 else 100*(idx-4)
            if mode==0 and idx>40:
                expected=(idx-37)*1000
            check(width==expected,'width')
            if mode==0:
                center=call(0x6d068,0,width)
                check(center==(1500 if idx<=40 else 50+width//2),'center')
                if idx>40:
                    packet=arm.rx(center-width//2,center+width//2)
                    check(packet==0x20000000|(322<<9)|((width+50)//25),'edge encoding')
    for extra in range(4):
        arm.write(0x203e1e8a,bytes([extra]))
        for preset in range(3):
            for lo in range(4):
                for hi in range(6):
                    cmd=arm.tx(preset,lo,hi)
                    check(cmd==0x22000000|(extra<<4)|(lo<<2)|(hi&3)|((hi&4)<<4),'TX pack')
    print('ARM tests passed',flush=True)

def test_dsp(d):
    data=d.translate(flip)
    lang=root/'build/sharc/data/languages/sharc214xx.ldefs'
    ctx=pypcode.Context(pypcode.Arch('sharc',str(lang)).languages[0])
    ctx.setVariableDefault('visa',1)
    def listing(off,pc,size):
        return [x.body for x in ctx.disassemble(swap(data[off:off+size]),base_address=pc*2).instructions]
    sequence=listing(0x5e572,0x12f1da,54)
    check(sequence[1:5]==['R2 = FEXT R1 BY 0x6:0x1','R0 = FEXT R1 BY 0x0:0x4',
        'R2 = LSHIFT R2 BY 0x4','R2 = R2 + R0'],'SHARC index')
    check('I4 = 0xc2400' in sequence and 'I5 = 0xc2000' in sequence,'SHARC bases')
    check('R1 = 0xff004f' in listing(0x5e718,0x12f2ad,16),'cache')
    check(data[0x62dd8:0x62de4]==words(4,1056,0xc2000),'record')
    rows=[]
    for lo in range(4):
        for hi,hz in enumerate(high+(4000,5000)):
            cmd=arm.tx(0,lo,hi)
            index=((cmd>>6)&1)*16+(cmd&15)
            import numpy as np
            x=np.frombuffer(data,'<f4',32,0x62de4+index*128).reshape(8,4)
            g=struct.unpack_from('<f',data,0x62de4+4096+index*4)[0]
            rows.append([index,*verify(x,g,low[lo],hz,hi<4 and lo!=0)])
    check(len({q[0] for q in rows})==24,'selector collision')
    with (lab/'bank.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('slot low_Hz high_Hz edge_low_Hz edge_high_Hz max_pole_radius min_pass_dB peak_dB far_stop_dB'.split())
        w.writerows(rows)
    print('SHARC disassembly and 24 modeled responses passed',flush=True)

def build():
    from pathlib import Path
    lab.mkdir(exist_ok=True)
    raw=Path(r'C:\Ham Radio\Icom 705\705E141\705E141.dat').read_bytes()
    check(sha256(raw).hexdigest()=='707d40103806f15d757767c0859315200a58322b6f0e32a3e7c87d8467db74c6','source')
    orig=(original/'dsp.image.bin').read_bytes()
    check(sha256(orig).hexdigest()=='0bf7c9921e3c603dda92a7cac2f688a100f39084fd4fe115efcf82d454fdadf4','DSP')
    m=patch_arm()
    d=patch_dsp(orig)
    test_arm(m)
    test_dsp(d)
    raw=repack(raw,m)
    p=next(x for x in parse(raw)['parts'] if x['name']=='dsp')
    start=p['offset']
    stream=lzss_compress(d)
    check(stream[0]==255,'seed')
    check(raw[32:36]==b'3.06','header')
    check(((raw[start]^255)-75)&255==sum(raw[28:44])%256,'original DSP seed')
    raw=raw[:32]+b'3.11'+raw[36:]
    enc,_=feedback_encode(stream,100,sum(raw[28:44])%256)
    trial=bytearray(raw[:start]+enc+md5(enc).digest()+raw[p['md5_offset']+16:])
    struct.pack_into('<I',trial,0x54,len(enc))
    print(parse(trial)['checks'],flush=True)
    path=lab/'E141.test-container'
    path.write_bytes(trial)
    decode_file(path,lab/'verified',independent=True)
    for name in ('main.application','dsp.image','aux1.application','aux2.application','wlan.image','bootstrap','loader'):
        expected=m if name=='main.application' else d if name=='dsp.image' else (original/(name+'.bin')).read_bytes()
        check((lab/'verified'/(name+'.bin')).read_bytes()==expected,name)
    test_arm((lab/'verified/main.application.bin').read_bytes())
    test_dsp((lab/'verified/dsp.image.bin').read_bytes())
    print('Offline verification complete',sha256(trial).hexdigest())

if __name__=='__main__':
    build()
