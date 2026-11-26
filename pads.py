"""Read-only SDL2 gamepad polling. Never grabs devices or injects game input."""
import ctypes as C
import ctypes.util
import os

class Pads:
    def __init__(self):
        os.environ['SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS'] = '1'
        self.lib = None
        self.devices = {}
        self.held = {}
        self.error = ''
        try:
            self.lib = C.CDLL(ctypes.util.find_library('SDL2-2.0') or ctypes.util.find_library('SDL2') or 'libSDL2-2.0.so.0')
            signatures = {'SDL_Init':([C.c_uint32],C.c_int),'SDL_NumJoysticks':([],C.c_int),'SDL_IsGameController':([C.c_int],C.c_int),'SDL_GameControllerOpen':([C.c_int],C.c_void_p),'SDL_GameControllerClose':([C.c_void_p],None),'SDL_GameControllerGetAttached':([C.c_void_p],C.c_int),'SDL_GameControllerGetJoystick':([C.c_void_p],C.c_void_p),'SDL_JoystickInstanceID':([C.c_void_p],C.c_int),'SDL_JoystickGetDeviceInstanceID':([C.c_int],C.c_int),'SDL_GameControllerName':([C.c_void_p],C.c_char_p),'SDL_GameControllerGetButton':([C.c_void_p,C.c_int],C.c_uint8),'SDL_GameControllerGetAxis':([C.c_void_p,C.c_int],C.c_int16),'SDL_GameControllerUpdate':([],None),'SDL_PumpEvents':([],None),'SDL_PollEvent':([C.c_void_p],C.c_int),'SDL_GetError':([],C.c_char_p),'SDL_Quit':([],None)}
            for name,(args,result) in signatures.items():
                f=getattr(self.lib,name); f.argtypes=args; f.restype=result
            if self.lib.SDL_Init(0x2000) != 0:
                raise RuntimeError(self.lib.SDL_GetError().decode(errors='replace'))
        except (OSError,AttributeError,RuntimeError) as exc:
            self.error=str(exc); self.lib=None

    def refresh(self):
        if not self.lib: return
        s=self.lib
        for ident,p in list(self.devices.items()):
            if not s.SDL_GameControllerGetAttached(p):
                s.SDL_GameControllerClose(p); del self.devices[ident]; self.held.pop(ident,None)
        for i in range(max(0,s.SDL_NumJoysticks())):
            ident=s.SDL_JoystickGetDeviceInstanceID(i)
            if ident<0 or ident in self.devices or not s.SDL_IsGameController(i): continue
            p=s.SDL_GameControllerOpen(i)
            if p: self.devices[ident]=p; self.held[ident]=set()

    def names(self):
        if not self.lib: return []
        return [(self.lib.SDL_GameControllerName(p) or b'Controller').decode(errors='replace') for p in self.devices.values()]

    def poll(self):
        if not self.lib: return []
        s=self.lib; s.SDL_PumpEvents(); event=C.create_string_buffer(128)
        # Drain SDL's event queue, including hotplug events, without forwarding them.
        for _ in range(256):
            if not s.SDL_PollEvent(C.byref(event)): break
        s.SDL_GameControllerUpdate()
        result=[]
        for ident,p in self.devices.items():
            b=lambda i: bool(s.SDL_GameControllerGetButton(p,i))
            a=lambda i: s.SDL_GameControllerGetAxis(p,i)
            guide=b(5) or (b(4) and b(6))
            states={'g':guide,'Enter':b(0) and not guide,'Escape':b(1) and not guide,'LB':b(9) and not guide,'RB':b(10) and not guide,'ArrowUp':b(11) or a(1)<-18000,'ArrowDown':b(12) or a(1)>18000,'ArrowLeft':b(13) or a(0)<-18000,'ArrowRight':b(14) or a(0)>18000}
            now={k for k,v in states.items() if v}
            old=self.held.get(ident,set()); self.held[ident]=now
            if 'g' in now-old: result.append('g')
            elif not guide: result.extend(k for k in states if k in now-old)
        return result

    def close(self):
        if self.lib:
            for p in self.devices.values(): self.lib.SDL_GameControllerClose(p)
            self.devices.clear(); self.lib.SDL_Quit()
