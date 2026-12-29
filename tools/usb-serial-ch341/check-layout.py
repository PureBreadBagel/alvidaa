import re,subprocess,struct,sys
S,T=sys.argv[1:]  # work dir (tv/Image, tv/kallsyms, gcc49/), kernel tree; P=S+'/gcc49/gcc-4.9.4-nolibc/arm-linux-gnueabi/bin/arm-linux-gnueabi-'
run=lambda *a: subprocess.run(a,capture_output=True,text=True,check=True).stdout
sy={};ra={}
for l in open(S+'/tv/kallsyms'):
    p=l.split()
    if len(p)==3: sy.setdefault(p[2],int(p[0],16)); ra.setdefault(int(p[0],16),set()).add(p[2])
img=open(S+'/tv/Image','rb').read()
def table(ob,var):
    m=[l.split() for l in run(P+'nm','-S',ob).splitlines() if l.endswith(' '+var)][0]; base,sz=int(m[0],16),int(m[1],16)
    r={};sec=None; loc={}
    for l in run(P+'nm',ob).splitlines():
        q=l.split()
        if len(q)==3 and q[1] in 'tT' and not q[2].startswith('$'): loc[int(q[0],16)]=q[2]
    raw=subprocess.run([P+'objcopy','-O','binary','-j','.data',ob,'/dev/stdout'],capture_output=True).stdout
    for l in run(P+'objdump','-r',ob).splitlines():
        q=re.match(r'RELOCATION RECORDS FOR \[(.*)\]',l)
        if q: sec=q[1];continue
        q=l.split()
        if sec=='.data' and len(q)==3 and q[1]=='R_ARM_ABS32' and base<=int(q[0],16)<base+sz: r[int(q[0],16)-base]=q[2]
    return sz,r
for d in ('cp210x','pl2303','f81232'):
    sz,r=table(f'{T}/drivers/usb/serial/{d}.o',d+'_device'); va=sy[d+'_device']; bad=0;ok=0
    for o,s in sorted(r.items()):
        if s.startswith('.'): continue
        t=ra.get(struct.unpack_from('<I',img,va-0xc0008000+o)[0],set())
        if s in t: ok+=1
        else: bad+=1; print('  MISMATCH',d,hex(o),s,t)
    w=[struct.unpack_from('<I',img,va-0xc0008000+o)[0] for o in range(0,sz,4)]
    extra=[hex(i*4) for i,x in enumerate(w) if x in ra and any(n.startswith(d+'_') or n.startswith('usb_serial_') for n in ra[x]) and i*4 not in r]
    print(d,'size',sz,'callbacks matched',ok,'bad',bad,'TV-only slots',extra)
sz,r=table(f'{T}/drivers/usb/serial/ch341.o','ch341_device'); print('ch341 size',sz,{hex(k):v for k,v in sorted(r.items())})
