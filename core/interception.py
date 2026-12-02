"""ctypes binding to the official Interception C API. No installer bundled."""
import ctypes as C
import os, re, struct, platform
from pathlib import Path
from .input_policy import Key, Mouse
from .driver_setup import require_dll, EXPECTED_SHA256

ROOT=Path(__file__).resolve().parents[1]
TARGET=re.compile(r'VID_32C2&PID_0066(?=$|[&\\#\x00])',re.I)
PRED=C.CFUNCTYPE(C.c_int,C.c_int)
# All seven keyboard filter bits defined by interception.h.
KEY_FILTER_DEFINED=0x007F

class KeyStroke(C.Structure):
    _fields_=[('code',C.c_ushort),('state',C.c_ushort),('information',C.c_uint)]
class MouseStroke(C.Structure):
    _fields_=[('state',C.c_ushort),('flags',C.c_ushort),('rolling',C.c_short),('x',C.c_int),('y',C.c_int),('information',C.c_uint)]

class Driver:
    def __init__(self):
        if os.name!='nt': raise RuntimeError('Interception requires Windows.')
        if struct.calcsize('P') != 8 or platform.machine().upper() not in ('AMD64','X86_64'): raise RuntimeError('Only native Windows x64 is supported.')
        self.path=require_dll()
        self.dll=C.CDLL(str(self.path), use_last_error=True) # C API uses cdecl
        self.verified_sha256=EXPECTED_SHA256
        self.ctx=None
        for name,restype,argtypes in [
            ('create_context',C.c_void_p,[]),('destroy_context',None,[C.c_void_p]),
            ('get_filter',C.c_ushort,[C.c_void_p,C.c_int]),
            ('set_filter',None,[C.c_void_p,PRED,C.c_ushort]),
            ('get_hardware_id',C.c_uint,[C.c_void_p,C.c_int,C.c_void_p,C.c_uint]),
            ('wait_with_timeout',C.c_int,[C.c_void_p,C.c_ulong]),
            ('receive',C.c_int,[C.c_void_p,C.c_int,C.c_void_p,C.c_uint]),
            ('send',C.c_int,[C.c_void_p,C.c_int,C.c_void_p,C.c_uint]),
        ]:
            func=getattr(self.dll,'interception_'+name); func.restype=restype; func.argtypes=argtypes; setattr(self,'_'+name,func)
        self.ctx=self._create_context()
        if not self.ctx: raise RuntimeError('Driver context unavailable. Driver may not be installed or compatible; see SETUP_DRIVER.md.')
    def identity(self,slot):
        buf=C.create_string_buffer(4096)
        n=self._get_hardware_id(self.ctx,slot,buf,len(buf))
        if not 0<n<=len(buf) or n%2: return ''
        return buf.raw[:n].decode('utf-16-le',errors='replace').rstrip('\0')
    def inventory(self):
        return {slot:ident for slot in range(1,21) if (ident:=self.identity(slot))}
    def targets(self):
        found={s:i for s,i in self.inventory().items() if TARGET.search(i)}
        keys=[s for s in found if s<=10]; mice=[s for s in found if s>10]
        if len(keys)!=1 or len(mice)!=1:
            raise RuntimeError(f'Expected exactly one Amkette keyboard and one mouse slot; found {len(keys)} keyboard / {len(mice)} mouse. Run python -m core.interception. No filters applied.')
        return keys[0],mice[0],found
    def filter(self,slot,mask):
        # Keep the exact slot predicate; never fall back to a global filter.
        if not 1 <= slot <= 20 or not 0 <= mask <= 0xFFFF:
            raise ValueError('Invalid filter slot or mask.')
        selected=[]
        def select(s):
            if s == slot:
                selected.append(s)
                return 1
            return 0
        pred=PRED(select)
        C.set_last_error(0)
        self._set_filter(self.ctx,pred,mask)
        set_error=C.get_last_error()
        C.set_last_error(0)
        actual=self._get_filter(self.ctx,slot)
        get_error=C.get_last_error()
        if selected != [slot] or actual != mask:
            raise RuntimeError(
                f'Could not verify filter for slot {slot}: '
                f'requested=0x{mask:04X}, actual=0x{actual:04X}, '
                f'predicate_matches={selected}, '
                f'Win32 hints set={set_error}, get={get_error}. '
                'Driver API does not return IOCTL success; these are diagnostic hints.'
            )
    def wait(self,ms=25): return self._wait_with_timeout(self.ctx,ms)
    def receive(self,slot):
        raw=KeyStroke() if slot<=10 else MouseStroke()
        if self._receive(self.ctx,slot,C.byref(raw),1)!=1: return None
        if slot<=10: return Key(raw.code,raw.state,raw.information)
        return Mouse(raw.state,raw.flags,raw.rolling,raw.x,raw.y,raw.information)
    def send(self,slot,event):
        raw=KeyStroke(event.code,event.state,event.information) if isinstance(event,Key) else MouseStroke(event.state,event.flags,event.rolling,event.x,event.y,event.information)
        if self._send(self.ctx,slot,C.byref(raw),1)!=1: raise RuntimeError(f'Input forwarding failed on slot {slot}.')
    def close(self):
        if self.ctx:
            self._destroy_context(self.ctx); self.ctx=None

def verify_receiver():
    from .device import scan
    devices=scan()
    for usage in (2,6):
        if sum(d.get('usage_page')==1 and d.get('usage')==usage for d in devices)!=1:
            raise RuntimeError('Exactly one matching receiver keyboard and mouse collection required.')

def main():
    print('FLOW Studio: read-only driver discovery (no filters).')
    d=None
    try:
        verify_receiver(); d=Driver()
        for slot,ident in d.inventory().items():
            print(f'{slot:02d} {"keyboard" if slot<=10 else "mouse"}: {ident.replace(chr(0)," | ")}' + (' [MATCH]' if TARGET.search(ident) else ''))
        k,m,_=d.targets(); print(f'PASS: receiver keyboard slot {k}; mouse slot {m}. No filtering performed.')
    except Exception as e:
        print('FAIL:',e); raise SystemExit(1)
    finally:
        if d: d.close()
if __name__=='__main__': main()
