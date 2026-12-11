"""Decode stored luminance DCT coefficients from single-scan baseline JPEG."""

from io import BytesIO
import re
import numpy as np
from PIL import Image

zz=[8*y+x for d in range(15) for y,x in sorted(((y,d-y) for y in range(8) if 0 <= d-y < 8), reverse=d%2==0)]
assert zz[:10]==[0,1,8,16,9,2,3,10,17,24]

def decode(raw):
    tables={}; quant={}; sampling={}
    reset = 0
    if raw[:2] != b"\xff\xd8" or raw[-2:] != b"\xff\xd9":
        raise ValueError("Expected a complete JPEG from SOI through EOI")
    p=2
    while p<len(raw):
        assert raw[p]==255
        t=raw[p+1]
        n=int.from_bytes(raw[p+2:p+4],'big')
        seg=raw[p+4:p+2+n];p+=n+2
        if t in {0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf}:
            raise ValueError("The teaching decoder supports baseline SOF0 JPEG only")
        if t==0xc0:
            h=int.from_bytes(seg[1:3],'big');w=int.from_bytes(seg[3:5],'big')
            sampling={i:(s>>4,s&15,q) for i,s,q in zip(seg[6::3],seg[7::3],seg[8::3])}
            hf=max(s[0] for s in sampling.values());vf=max(s[1] for s in sampling.values())
        if t==0xdb:
            while seg:
                assert seg[0]>>4==0
                quant[seg[0]]=list(seg[1:65]);seg=seg[65:]
        if t==0xc4:
            while seg:
                kind=seg[0]; counts=seg[1:17]; size=sum(counts); syms=iter(seg[17:17+size]);seg=seg[17+size:]
                tab=[0]*65536; code=0
                for k,count in enumerate(counts,1):
                    for _ in range(count):
                        symbol=next(syms)
                        tab[code<< (16-k):(code+1)<<(16-k)]=[(k<<8)|symbol] * (1<<(16-k))
                        code+=1
                    code<<=1
                tables[kind]=tab
        if t==0xdd:
            reset=int.from_bytes(seg,'big')
        if t==0xda:
            if seg[0] != len(sampling) or seg[-3:] != b"\x00\x3f\x00":
                raise ValueError("Expected one interleaved baseline scan")
            scans=[(i,tables[q>>4],tables[16+(q&15)]) for i,q in zip(seg[1:1+2*seg[0]:2],seg[2:1+2*seg[0]:2])]
            break
    else:
        raise ValueError('No scan')
    mcu_cols=(w+8*hf-1)//(8*hf);mcu_rows=(h+8*vf-1)//(8*vf)
    blocks={i:np.zeros((mcu_rows*v,mcu_cols*u,64),dtype='int16') for i,(u,v,q) in sampling.items()}
    rate=reset
    segments=re.split(b'\xff[\xd0-\xd7]',raw[p:-2])
    assert len(segments)== ((mcu_rows*mcu_cols+rate-1)//rate if rate else 1)
    for index,b in enumerate(segments):
        b=b.replace(b'\xff\x00',b'\xff')+b'\x00\x00\x00'
        last=mcu_rows*mcu_cols if not rate else min((index+1)*rate,mcu_rows*mcu_cols)
        bits=0;pos=0;current=0;delta={i:0 for i in sampling}
        for m in range(index*rate,last):
            my,mx=divmod(m,mcu_cols)
            for comp,dc,ac in scans:
                u,v,q=sampling[comp]
                dst=blocks[comp]
                for y in range(my*v,my*v+v):
                    for x in range(mx*u,mx*u+u):
                        arr=dst[y,x]
                        while bits<16:
                            current=((current<<8)|b[pos])&0xffffff;pos+=1;bits+=8
                        d=dc[(current>>(bits-16)) & 65535]
                        bits-=d>>8; s=d&15
                        if s:
                            while bits<s:
                                current=((current<<8)|b[pos])&0xffffff;pos+=1;bits+=8
                            z=(current>>(bits-s))&((1<<s)-1);bits-=s
                            if z<1<<(s-1): z-= (1<<s)-1
                            delta[comp]+=z
                        arr[0]=delta[comp]
                        idx=1
                        while idx<64:
                            while bits<16:
                                current=((current<<8)|b[pos])&0xffffff;pos+=1;bits+=8
                            d=ac[(current>>(bits-16)) & 65535];bits-=d>>8
                            s=d&15;idx+=(d>>4)&15
                            if s==0:
                                if d&255==0: break
                            else:
                                while bits<s:
                                    current=((current<<8)|b[pos])&0xffffff;pos+=1;bits+=8
                                z=(current>>(bits-s))&((1<<s)-1);bits-=s
                                if z<1<<(s-1): z-= (1<<s)-1
                                arr[zz[idx]]=z
                            idx+=1
    q=quant[sampling[1][2]]
    matrix=np.asarray(q)[np.argsort(zz)].reshape(8,8)
    y=blocks[1][:h//8,:w//8]
    # Mean of each reconstructed block is DC*Q00/8 + 128. Verify it against the image.
    pixels=np.asarray(Image.open(BytesIO(raw)).convert('L'))[:h//8*8, :w//8*8]
    red=pixels.reshape(h//8,8,w//8,8).mean(axis=(1,3))
    validation=np.mean(np.abs(np.clip(y[:,:,0]*matrix[0,0]/8+128,0,255)-red))
    assert validation < 1.2, validation
    return y,matrix,validation
