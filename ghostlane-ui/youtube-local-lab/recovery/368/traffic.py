"""Paired CPU and delivery check for the real C proxy. Synthetic loopback only."""
import os,sys,ctypes,socket,time,csv,statistics as st,resource
from pathlib import Path
from multiprocessing import get_context
# Reuse the same authenticated loopback client from the revoke regression.
import types
src=Path(__file__).with_name('check_loopback.py').read_text()
assert src.count('def observe(')==1
helpers=types.ModuleType('client')
exec('import socket,struct\nhost="127.0.0.1"\n'+src[src.index('def exact('):src.index('def observe(')],vars(helpers))

def process(pipe,path,cpu):
    os.sched_setaffinity(0,{cpu})
    lib=ctypes.CDLL(path)
    lib.lab_stop.restype=None
    port=lib.lab_start()
    assert port>0
    pipe.send(port)
    while pipe.recv():
        r=resource.getrusage(resource.RUSAGE_SELF)
        pipe.send((time.process_time_ns(),r.ru_nvcsw,r.ru_nivcsw))
    lib.lab_stop()

def measure(pipe,mode,a,b):
    # The driver is outside the measured process and runs on a separate CPU.
    packet=bytes(range(256))*(256 if mode=='stream' else 1)
    count={'stream':128,'transactions':1024,'idle':0}[mode]
    pipe.send(True)
    before=pipe.recv()
    start=time.monotonic_ns()
    if not count: time.sleep(5)
    for i in range(count):
        a.sendall(packet)
        assert helpers.exact(b,len(packet))==packet
        b.sendall(packet)
        assert helpers.exact(a,len(packet))==packet
    wall=time.monotonic_ns()-start
    pipe.send(True)
    after=pipe.recv()
    cpu,vol,invol=(x-y for x,y in zip(after,before))
    return dict(cpu_us=cpu/1000,wall_us=wall/1000,payload=2*len(packet)*count,voluntary=vol,involuntary=invol)

def main():
    socket.setdefaulttimeout(6)
    cpus=sorted(os.sched_getaffinity(0))
    assert len(cpus)>1
    ctx=get_context('fork')
    pipes={}
    children=[]
    links={}
    try:
        for tag,path in zip(['367','368'],sys.argv[1:3]):
            parent,child=ctx.Pipe()
            p=ctx.Process(target=process,args=(child,path,cpus[-1]))
            p.start()
            children.append(p)
            pipes[tag]=parent
            with socket.socket() as server:
                server.bind(('127.0.0.1',0))
                server.listen(1)
                a,b=helpers.tcp(parent.recv(),server)
                links[tag]=(a,b)
                for sock in (a,b):sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        os.sched_setaffinity(0,{cpus[0]})
        with open(sys.argv[3],'x',newline='') as f:
            writer=None
            for mode in ['stream','transactions','idle']:
                for tag,pipe in pipes.items():
                    if mode!='idle':measure(pipe,mode,*links[tag])
                rows={tag:[] for tag in pipes}
                for trial in range(3 if mode=='idle' else int(sys.argv[4])):
                    for tag in (list(pipes) if trial%2==0 else list(reversed(pipes))):
                        row=dict(mode=mode,trial=trial,build=tag,**measure(pipes[tag],mode,*links[tag]))
                        if writer is None:
                            writer=csv.DictWriter(f,fieldnames=row.keys())
                            writer.writeheader()
                        writer.writerow(row)
                        f.flush()
                        rows[tag].append(row)
                for tag,samples in rows.items():
                    print('C_LOOPBACK_DELIVERED',tag,mode,len(samples),
                        {k:st.median(r[k] for r in samples) for k in ('cpu_us','wall_us','payload','voluntary','involuntary')},flush=True)
    finally:
        for a,b in links.values():a.close();b.close()
        for pipe in pipes.values():
            try:pipe.send(False)
            except OSError:pass
        for p in children:
            p.join(5)
            if p.is_alive():p.terminate();p.join()
            assert p.exitcode==0
if __name__=='__main__':main()
