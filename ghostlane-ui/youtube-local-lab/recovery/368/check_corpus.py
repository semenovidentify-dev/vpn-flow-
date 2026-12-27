from pathlib import Path
import re,collections,ctypes as ct,os,time,sys,resource,hashlib
class Step(ct.Structure):
 _fields_=[('op',ct.c_uint8),('bytes',ct.c_uint8),('anchor',ct.c_uint8)]
class Program(ct.Structure):
 _fields_=[('steps',Step*11),('count',ct.c_size_t),('udp_fake',ct.c_uint8)]
def parse(row):
 tokens=row.split(' ')
 if len(row)>512 or len(tokens)>12:return 'length',None
 units=[]
 udp=None
 for tok in tokens:
  if tok in ('-a0','-a1'):
   if udp is not None:return 'udp duplicate',None
   udp=int(tok[-1])
   continue
  m=re.fullmatch(r'-([srd])([1-9]|[1-5][0-9]|6[0-4])(?:\+s([me])?)?',tok)
  if not m:return 'unsupported '+tok[:2],None
  units.append(('srd'.index(m[1]),int(m[2]),0 if '+' not in tok else {None:1,'m':2,'e':3}[m[3]]))
 if not 1<=len(units)<=11:return 'step count',None
 return 'accepted',(tuple(units),udp or 0)
def loadrows(file):
 data=file.read_bytes()
 assert hashlib.sha256(data).hexdigest()=='36b4576f59a6902fb8ac93107473b15711ce96011650a0e651fc8e06ed8c869f'
 counts=collections.Counter()
 valid={}
 for i,row in enumerate(data.decode('ascii').splitlines(),1):
  reason,p=parse(row)
  if p is not None:
   if p not in valid:valid[p]=i
   else:reason='duplicate'
  counts[reason]+=1
 print(counts,'accepted row numbers',list(valid.values()))
 return valid
if __name__=='__main__':
 valid=loadrows(Path(sys.argv[1]))
 lab=ct.CDLL(sys.argv[2])
 lab.lab_start_program.argtypes=[ct.POINTER(Program)]
 lab.lab_stop.restype=None
 def fds():return len(os.listdir('/proc/self/fd'))
 before=fds()
 n=0
 for repeat in range(10):
  for (steps,udp),i in valid.items():
   p=Program((Step*11)(*(Step(*s) for s in steps)),len(steps),udp)
   port=lab.lab_start_program(ct.byref(p))
   assert port>0,(i,port)
   lab.lab_revoke()
   lab.lab_stop()
   lab.lab_stop()
   n+=1
 print('native starts and repeated stops',n,'fds',before,fds(),'threads',len(os.listdir('/proc/self/task')))
 assert n==90 and fds()==before
