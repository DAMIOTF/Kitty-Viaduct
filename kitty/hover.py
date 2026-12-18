import ctypes as c
from pathlib import Path
import kitty.fast_data_types as f
from kitty.constants import is_wayland

def pointer():
    lib = c.CDLL(str(Path(f.__file__).with_name('glfw-'+('wayland' if is_wayland() else 'x11')+'.so')))
    ptr = c.c_void_p
    def function(name,result,*args):
        fun = getattr(lib,'glfwGet'+name)
        fun.restype,fun.argtypes = result,args
        return fun
    context = function('CurrentContext',ptr)
    attr = function('WindowAttrib',c.c_int,ptr,c.c_int)
    size = function('WindowSize',None,ptr,c.POINTER(c.c_int),c.POINTER(c.c_int))
    pos = function('CursorPos',None,ptr,c.POINTER(c.c_double),c.POINTER(c.c_double))
    def read():
        obj = context()
        if not obj: return
        w,h = c.c_int(),c.c_int()
        x,y = c.c_double(),c.c_double()
        size(obj,c.byref(w),c.byref(h))
        pos(obj,c.byref(x),c.byref(y))
        return attr(obj,0x2000B), w.value,h.value, x.value,y.value
    return read
