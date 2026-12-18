#!/usr/bin/python
import os
os.environ['LANGUAGE'] = 'en'
import gi
import tempfile
from pathlib import Path
gi.require_version('Gtk','4.0')
gi.require_version('Adw','1')
from gi.repository import Adw, Gtk, Gdk, GLib

ROOT = Path(__file__).resolve().parent
CONF = ROOT / 'kitty.conf'
BASE = ROOT / 'viaduct.conf'
COLORS = {
    'Terminal': {'background':'Background', 'foreground':'Text', 'cursor':'Cursor',
                 'selection_background':'Selection', 'selection_foreground':'Selected text',
                 'url_color':'Links', 'wayland_titlebar_color':'Title bar'},
    'Tabs and panes': {'active_tab_background':'Active tab and icons', 'active_tab_foreground':'Active tab text',
                     'inactive_tab_background':'Inactive tabs', 'inactive_tab_foreground':'Inactive tab text',
                     'close_hover':'Close button hover (×)',
                     'active_border_color':'Active border', 'inactive_border_color':'Inactive borders'},
    'ANSI palette': {f'color{i}':f'{i}  ·  {name}' + ('  (bright)' if i>=8 else '')
                    for i,name in enumerate('Black Red Green Yellow Blue Purple Cyan White'.split()*2)}
}
FLAGS = {'brand':'Tab bar label','logo':'Arch Linux logo','start':'Welcome screen','art':'Welcome artwork',
         'user':'User and host','system':'System','shell':'Shell','ram':'Memory','time':'Uptime',
         'git':'Git branch','venv':'Python virtual environment','error':'Exit status'}
PRESETS = {
 'Viaduct': None,
 'Lavender': '191828 e7e1ff c4abff 261e3a 352e50 d9cffa f6b5df 262239 b69df9 f5a8bf',
 'Forest': '0e211f e0f7ec 87e4c4 0d3029 20413a c4eddf fbd793 16302c 83dcb8 ffd193',
 'Amber': '241b1b ffeadd ffb57e 351f17 49302a ffdcc2 ffce85 352420 ffb57e ffc58a',
 'Day': 'edf5ff 1a304a 22629c ffffff d1e3f7 24486c 974b23 d7e9fc 1b6193 944214'
}

def parse(text):
    values = {'close_hover':'#ce3b50'}
    for line in text.splitlines():
        key, _, val = line.partition(' ')
        if line.startswith('# viaduct-close '):
            values['close_hover'] = line.split()[-1]
        elif key and key != '#':
            values[key] = val.strip()
    return values

def rgba(value):
    c = Gdk.RGBA()
    if not c.parse(value):
        raise ValueError(value)
    return c

def hexcolor(c):
    return '#' + ''.join(f'{round(x*255):02x}' for x in (c.red,c.green,c.blue))

def save_config(source, values, hidden, name):
    lines = []
    for line in source.splitlines():
        key = line.partition(' ')[0]
        if line.startswith(('# viaduct-hide', '# viaduct-name ', '# viaduct-close ')):
            continue
        lines.append(f'{key} {values[key]}' if key in values else line)
    if hidden:
        lines.append('# viaduct-hide ' + ' '.join(hidden))
    lines += ['# viaduct-name ' + name, '# viaduct-close ' + values['close_hover']]
    if CONF.read_text() != source:
        raise ValueError('The configuration has changed. Reopen Settings.')
    with tempfile.NamedTemporaryFile('w',dir=CONF.parent,delete=False) as f:
        f.write('\n'.join(lines)+'\n')
    os.replace(f.name, CONF)

class Panel(Adw.Application):
    def __init__(self):
        super().__init__(application_id='io.github.viaduct.KittySettings')

    def do_activate(self):
        if self.get_active_window():
            self.win.present()
            return
        self.source = CONF.read_text()
        self.base = parse(BASE.read_text())
        self.current = parse(self.source)
        self.colors, self.flags, self.readers, self.writers = {}, {}, {}, {}
        self.win = Adw.ApplicationWindow(application=self,title='Kitty Settings', default_width=660,default_height=830)
        toast = self.toast = Adw.ToastOverlay()
        self.win.set_content(toast)
        toolbar = Adw.ToolbarView()
        toast.set_child(toolbar)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title='Kitty Settings'))
        reset = Gtk.Button(label='Reset',tooltip_text='Restore the Viaduct defaults before saving')
        reset.connect('clicked',self.reset)
        header.pack_start(reset)
        save = Gtk.Button(label='Save',css_classes=['suggested-action'])
        save.connect('clicked',self.save)
        header.pack_end(save)
        toolbar.add_top_bar(header)
        self.stack = Adw.ViewStack()
        toolbar.add_top_bar(Adw.ViewSwitcher(stack=self.stack,policy=Adw.ViewSwitcherPolicy.WIDE,
                                             margin_top=4,margin_bottom=6))
        toolbar.set_content(self.stack)
        self.page('Appearance','preferences-desktop-display-symbolic')
        group = self.group('Theme')
        self.preview = Gtk.Label(margin_top=13,margin_bottom=13,css_classes=['monospace'])
        group.add(self.preview)
        box = Gtk.Box(homogeneous=True,spacing=4,margin_start=10,margin_end=10,margin_bottom=10)
        for name in PRESETS:
            b = Gtk.Button(label=name)
            b.connect('clicked',self.preset,name)
            box.append(b)
        group.add(box)
        group = self.group('Window')
        self.spin(group,'background_opacity','Background opacity (%)',30,100,1,100)
        self.combo(group,'font_family','Font',['JetBrainsMono Nerd Font Mono','FiraCode Nerd Font Mono','Adwaita Mono'])
        self.spin(group,'font_size','Font size (pt)',7,32,0.5)
        self.spin(group,'window_padding_width','Vertical padding',0,40,1,1,0)
        self.spin(group,'window_padding_width','Horizontal padding',0,40,1,1,1)
        group = self.group('Cursor and history')
        self.combo(group,'cursor_shape','Shape',['beam','block','underline'],['Beam','Block','Underline'])
        self.spin(group,'cursor_trail','Cursor trail (ms, 0 disables)',0,200,5)
        self.spin(group,'scrollback_lines','Scrollback lines',1000,200000,1000)
        self.page('Colors','applications-graphics-symbolic')
        for title,items in COLORS.items():
            group = self.group(title)
            for key, label in items.items():
                row = Adw.ActionRow(title=label)
                btn = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False,title=label),
                                            rgba=rgba(self.current[key]),valign=Gtk.Align.CENTER)
                row.add_suffix(btn)
                group.add(row)
                self.colors[key] = btn
                btn.connect('notify::rgba',self.update_preview)
        self.page('Info','dialog-information-symbolic')
        hidden = self.meta(self.source,'hide','').split()
        for key,label in FLAGS.items():
            if key=='brand':
                group = self.group('Tab bar')
                self.name = Adw.EntryRow(title='Custom label',text=self.meta(self.source,'name','Arch Linux'))
                group.add(self.name)
            if key=='start':
                group = self.group('Welcome screen','Changes below apply to new Bash sessions.')
            if key=='git':
                group = self.group('Prompt')
            row = Adw.SwitchRow(title=label,active=key not in hidden)
            group.add(row)
            self.flags[key] = row
        from artwork import Editor
        self.editor = Editor(self)
        self.update_preview()
        self.win.present()

    @staticmethod
    def meta(source,key,default):
        prefix = '# viaduct-'+key+' '
        return next((line[len(prefix):] for line in source.splitlines() if line.startswith(prefix)),default)

    def page(self,title,icon):
        self.current_page = Adw.PreferencesPage()
        self.stack.add_titled_with_icon(self.current_page,title,title,icon)

    def group(self,title,desc=None):
        g = Adw.PreferencesGroup(title=title)
        if desc: g.set_description(desc)
        self.current_page.add(g)
        return g

    def spin(self,group,key,title,low,high,step,scale=1,index=None):
        row = Adw.SpinRow.new_with_range(low,high,step)
        row.set_title(title)
        row.set_digits(int(step<1))
        group.add(row)
        name = key if index is None else key+str(index)
        def set_value(src):
            val = src[key].split()[index] if index is not None else src[key]
            row.set_value(float(val)*scale)
        set_value(self.current)
        self.writers[name] = set_value
        self.readers[name] = lambda: f'{row.get_value()/scale:g}'

    def combo(self,group,key,title,options,labels=None):
        row = Adw.ComboRow(title=title,model=Gtk.StringList.new(labels or options))
        group.add(row)
        self.writers[key] = lambda src: row.set_selected(options.index(src[key]))
        self.writers[key](self.current)
        self.readers[key] = lambda: options[row.get_selected()]

    def update_preview(self,*args):
        c = {k:hexcolor(v.get_rgba()) for k,v in self.colors.items()}
        r,g,b = bytes.fromhex(c['close_hover'][1:])
        ink = '#101827' if 299*r + 587*g + 114*b > 145000 else '#ffffff'
        self.preview.set_markup(f'<span background="{c["background"]}" foreground="{c["foreground"]}">   '
            f'<span background="{c["active_tab_background"]}" foreground="{c["active_tab_foreground"]}">  1  Home  </span><span background="{c["close_hover"]}" foreground="{ink}"> × </span>'
            f'   +     <span foreground="{c["color12"]}">~</span>  <span foreground="{c["cursor"]}">❯</span>  echo Kitty   </span>')

    def preset(self,button,name):
        values = self.base.copy()
        if PRESETS[name]:
            keys = 'background foreground active_tab_background active_tab_foreground inactive_tab_background inactive_tab_foreground cursor wayland_titlebar_color color12 color3'
            values.update(zip(keys.split(),['#'+x for x in PRESETS[name].split()]))
            values['active_border_color'] = values['active_tab_background']
            if name=='Day':
                for i,v in enumerate('21384e b52737 126844 944214 195995 683897 086371 465971 566781 b92342 147146 924617 1b6193 7241a3 126474 14273a'.split()):
                    values[f'color{i}'] = '#'+v
                values['url_color'] = '#104e93'
        for key,btn in self.colors.items():
            if key != 'close_hover' or button is None:
                btn.set_rgba(rgba(values[key]))

    def reset(self,*args):
        self.preset(None,'Viaduct')
        for write in self.writers.values(): write(self.base)
        for row in self.flags.values(): row.set_active(True)
        self.name.set_text('Arch Linux')
        self.toast.add_toast(Adw.Toast(title='Viaduct defaults restored. Save to apply.'))

    def save(self,*args):
        values = {k:hexcolor(v.get_rgba()) for k,v in self.colors.items()}
        values.update({k:read() for k,read in self.readers.items()})
        values['window_padding_width'] = ' '.join(values.pop('window_padding_width'+i) for i in '01')
        name = ''.join(c for c in self.name.get_text() if c.isprintable()).strip()[:28] or 'Arch Linux'
        try:
            if CONF.read_text()!=self.source:
                raise ValueError('The configuration has changed. Reopen Settings.')
            self.editor.save()
            save_config(self.source, values, [k for k,r in self.flags.items() if not r.get_active()], name)
        except (ValueError,OSError) as exc:
            self.toast.add_toast(Adw.Toast(title=str(exc)))
            return
        # Re-notify the file watcher once it has followed the atomic rename.
        self.hold()
        def notify():
            try:
                if CONF.is_file():
                    os.utime(CONF)
            finally:
                self.release()
            return GLib.SOURCE_REMOVE
        GLib.timeout_add(350, notify)
        self.win.close()

if __name__ == '__main__':
    Panel().run(None)
