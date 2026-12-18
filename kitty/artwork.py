"""Viaduct welcome art editor."""
import gi
import os
import re
import tempfile
from pathlib import Path
from datetime import datetime
gi.require_version('Gtk','4.0')
gi.require_version('Adw','1')
import cairo, struct
from gi.repository import Gtk, Adw, Gdk, GLib

ROOT = Path(__file__).resolve().parent
ACTIVE = ROOT/'viaduct.ansi'
GALLERY = ROOT/'gallery'
W,H = 26,12

def decode(text):
    pixels = []
    for line in text.splitlines():
        top, bottom = [], []
        for style,glyph in re.findall(r'\x1b\[([0-9;]+)m([▀▄ ])',line):
            cols = [None,None]
            for k,r,g,b in re.findall(r'([34]8);2;(\d+);(\d+);(\d+)',style):
                cols[k=='48'] = bytes(map(int,(r,g,b)))
            a,b = cols
            if glyph=='▄': a,b = b,a
            if glyph==' ': a=b=None
            top.append(a)
            bottom.append(b)
        if len(top)!=W: raise ValueError('Invalid image width')
        pixels.extend(top+bottom)
    if len(pixels)!=W*H: raise ValueError('Invalid image height')
    return pixels

def encode(pixels):
    def cell(a,b):
        if not a and not b: return '\033[0m '
        code = '38;2;'+';'.join(map(str,a or b))
        if a and b: code += ';48;2;'+';'.join(map(str,b))
        else: code += ';49'
        return '\033['+code+'m'+('▀' if a else '▄')
    return ''.join(''.join(cell(pixels[i],pixels[i+W]) for i in range(y*W,y*W+W))+'\n'
                   for y in range(0,H,2))

def load_png(path):
    with open(path,'rb') as f:
        header = f.read(24)
        if len(header)!=24 or header[:8]!=bytes.fromhex('89504e470d0a1a0a'):
            raise ValueError('Choose a PNG file.')
        w,h = struct.unpack('>II',header[16:])
        if not w or not h or w*h>32000000:
            raise ValueError('Choose a PNG up to 32 megapixels.')
        f.seek(0)
        src = cairo.ImageSurface.create_from_png(f)
    dst = cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H)
    ctx = cairo.Context(dst)
    scale = min(W/w,H/h)
    ctx.translate((W-w*scale)/2,(H-h*scale)/2)
    ctx.scale(scale,scale)
    ctx.set_source_surface(src,0,0)
    ctx.get_source().set_filter(cairo.FILTER_BEST if scale<1 else cairo.FILTER_NEAREST)
    ctx.paint()
    dst.flush()
    out = []
    for (v,) in struct.iter_unpack('=I',dst.get_data()):
        a = v>>24
        out.append(bytes(min(255,round(((v>>i)&255)*255/a)) for i in (16,8,0)) if a>=128 else None)
    return out

def save_png(path,pixels):
    buf = bytearray().join(struct.pack('=I',0xff000000|int.from_bytes(c,'big') if c else 0) for c in pixels)
    pix = cairo.ImageSurface.create_for_data(buf,cairo.FORMAT_ARGB32,W,H)
    pix.write_to_png(str(path))

def fill(pixels,index,color):
    old = pixels[index]
    if old==color: return
    todo = [index]
    while todo:
        i = todo.pop()
        if pixels[i]!=old: continue
        pixels[i] = color
        if i%W: todo.append(i-1)
        if i%W<W-1: todo.append(i+1)
        if i>=W: todo.append(i-W)
        if i<W*(H-1): todo.append(i+W)

def render(cr,pixels,w,h,grid=False,background=None):
    cr.set_antialias(1)
    for i,c in enumerate(pixels):
        x,y = i%W,i//W
        rgb = c or background or (b'\x83\x8d\x98' if (x+y)%2 else b'\x66\x70\x7c')
        cr.set_source_rgb(*(v/255 for v in rgb))
        cr.rectangle(x*w/W,y*h/H,w/W+0.5,h/H+0.5)
        cr.fill()
    if grid:
        cr.set_source_rgba(0,0,0,0.22)
        cr.set_line_width(1)
        for x in range(1,W):
            cr.move_to(x*w/W,0); cr.line_to(x*w/W,h)
        for y in range(1,H):
            cr.move_to(0,y*h/H); cr.line_to(w,y*h/H)
        cr.stroke()

def rgb(c):
    return bytes(round(v*255) for v in (c.red,c.green,c.blue))

class Editor:
    def __init__(self,panel):
        self.panel = panel
        self.original = decode((ROOT/'original.ansi').read_text())
        self.source = ACTIVE.read_text()
        self.pixels = decode(self.source)
        self.undo,self.redo = [],[]
        panel.page('Artwork','image-x-generic-symbolic')
        group = panel.group('Pixel editor  ·  26 × 12')
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,
                       margin_top=12,margin_bottom=12,margin_start=12,margin_end=12)
        group.add(body)
        def row():
            box = Gtk.Box(spacing=5,halign=Gtk.Align.CENTER)
            body.append(box)
            return box
        def button(box,label,fn,tip=None):
            b = Gtk.Button(label=label,tooltip_text=tip or label)
            b.connect('clicked',lambda *_:fn())
            box.append(b)
            return b
        tools = row()
        self.tools = []
        for name in ('Brush','Eraser','Fill','Picker'):
            b = Gtk.ToggleButton(label=name)
            if self.tools: b.set_group(self.tools[0])
            self.tools.append(b)
            tools.append(b)
        self.tools[0].set_active(True)
        self.back = button(tools,'↶',lambda:self.step(self.undo,self.redo),'Undo')
        self.forward = button(tools,'↷',lambda:self.step(self.redo,self.undo),'Redo')
        self.canvas = Gtk.DrawingArea(content_height=228,hexpand=True)
        self.canvas.set_draw_func(lambda a,c,w,h:render(c,self.pixels,w,h,True))
        self.canvas.set_cursor_from_name('crosshair')
        body.append(self.canvas)
        drag = Gtk.GestureDrag(button=1)
        drag.connect('drag-begin',self.begin)
        drag.connect('drag-update',self.move)
        self.canvas.add_controller(drag)
        palette = row()
        self.color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False,title='Brush color'))
        self.choose('ffac76')
        self.color.connect('notify::rgba',lambda *_:self.tools[0].set_active(True))
        palette.append(self.color)
        for code in '142338 36577a 5093d3 86bef1 bfdef7 ffffff 8de3be c4b5ff ff897d ff925a ffcc93 000000'.split():
            tile = Gtk.DrawingArea(content_width=25,content_height=27,tooltip_text='#'+code)
            def draw(a,cr,w,h,value=bytes.fromhex(code)):
                cr.set_source_rgb(*(x/255 for x in value))
                cr.arc(w/2,h/2,11,0,6.284)
                cr.fill()
            tile.set_draw_func(draw)
            tile.set_cursor_from_name('pointer')
            tap = Gtk.GestureClick()
            tap.connect('pressed',lambda *_,v=code:self.choose(v))
            tile.add_controller(tap)
            palette.append(tile)
        actions = row()
        button(actions,'Import PNG',self.open_png)
        button(actions,'Clear',lambda:self.replace([None]*(W*H)))
        button(actions,'Viaduct',lambda:self.replace(self.original),'Restore original artwork')
        button(actions,'Add to gallery',self.archive,'Save a PNG copy to the gallery')
        group = panel.group('Terminal preview','Save to show this artwork in new Bash sessions.')
        self.preview = Gtk.DrawingArea(content_height=136)
        self.preview.set_draw_func(self.draw_preview)
        group.add(self.preview)
        panel.colors['background'].connect('notify::rgba',lambda *_:self.preview.queue_draw())
        self.gallery = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,max_children_per_line=4,min_children_per_line=1)
        panel.group('Gallery','Click a thumbnail to edit a copy.').add(self.gallery)
        self.thumbnail(self.original,'Viaduct')
        for path in sorted(GALLERY.glob('*.png'),reverse=True):
            try: self.thumbnail(load_png(path),path.stem)
            except (GLib.Error,ValueError,OSError,cairo.Error): pass
        self.refresh()

    def draw_preview(self,area,cr,w,h):
        bg = rgb(self.panel.colors['background'].get_rgba())
        cr.set_source_rgb(*(x/255 for x in bg))
        cr.paint()
        cr.translate((w-260)/2,5)
        render(cr,self.pixels,260,126,background=bg)

    def choose(self,code):
        c = Gdk.RGBA()
        c.parse('#'+code)
        self.color.set_rgba(c)
        self.tools[0].set_active(True)

    def refresh(self):
        self.canvas.queue_draw()
        self.preview.queue_draw()
        self.back.set_sensitive(bool(self.undo))
        self.forward.set_sensitive(bool(self.redo))

    def remember(self):
        self.undo.append(self.pixels.copy())
        self.undo = self.undo[-100:]
        self.redo.clear()

    def replace(self,pixels):
        if self.pixels!=pixels:
            self.remember()
            self.pixels = pixels.copy()
            self.refresh()

    def step(self,src,dst):
        if src:
            dst.append(self.pixels)
            self.pixels = src.pop()
            self.refresh()

    def point(self,x,y):
        return (min(W-1,max(0,int(x*W/self.canvas.get_width()))),
                min(H-1,max(0,int(y*H/self.canvas.get_height()))))

    def begin(self,gesture,x,y):
        self.origin = x,y
        self.last = a,b = self.point(x,y)
        i = b*W+a
        self.mode = next(i for i,t in enumerate(self.tools) if t.get_active())
        if self.mode==3:
            if self.pixels[i]: self.choose(self.pixels[i].hex())
            else: self.tools[1].set_active(True)
            return
        self.ink = None if self.mode==1 else rgb(self.color.get_rgba())
        self.remember()
        if self.mode==2: fill(self.pixels,i,self.ink)
        else: self.pixels[i] = self.ink
        self.refresh()

    def move(self,gesture,dx,dy):
        if self.mode>1: return
        x,y = self.last
        self.last = a,b = self.point(self.origin[0]+dx,self.origin[1]+dy)
        n = max(abs(a-x),abs(b-y),1)
        for i in range(1,n+1):
            self.pixels[round(y+(b-y)*i/n)*W+round(x+(a-x)*i/n)] = self.ink
        self.refresh()

    def notify(self,msg):
        self.panel.toast.add_toast(Adw.Toast(title=msg))

    def open_png(self):
        f = Gtk.FileFilter()
        f.add_mime_type('image/png')
        dialog = Gtk.FileDialog(title='Import PNG image',default_filter=f)
        dialog.open(self.panel.win,None,self.loaded)

    def loaded(self,dialog,result):
        try:
            path = dialog.open_finish(result).get_path()
            if not path: raise ValueError('Choose a local PNG file.')
            self.replace(load_png(path))
        except GLib.Error as e:
            if not e.matches(Gtk.dialog_error_quark(),Gtk.DialogError.DISMISSED): self.notify(str(e))
        except (ValueError,OSError,cairo.Error) as e: self.notify(str(e))

    def thumbnail(self,pixels,title):
        art = pixels.copy()
        thumb = Gtk.DrawingArea(content_width=104,content_height=48)
        thumb.set_draw_func(lambda a,c,w,h:render(c,art,w,h))
        b = Gtk.Button(child=thumb,tooltip_text=title)
        b.connect('clicked',lambda *_:self.replace(art))
        self.gallery.insert(b,0)

    def archive(self):
        try:
            GALLERY.mkdir(exist_ok=True)
            path = GALLERY/datetime.now().strftime('Viaduct-%Y%m%d-%H%M%S-%f.png')
            save_png(path,self.pixels)
            self.thumbnail(self.pixels,path.stem)
            self.notify('PNG saved to gallery')
        except (GLib.Error,OSError,cairo.Error) as e: self.notify(str(e))

    def save(self):
        text = encode(self.pixels)
        if text==self.source: return
        if ACTIVE.read_text()!=self.source: raise ValueError('Artwork changed. Reopen Settings.')
        with tempfile.NamedTemporaryFile('w',dir=ACTIVE.parent,delete=False) as f:
            f.write(text)
        os.replace(f.name,ACTIVE)
        self.source = text
