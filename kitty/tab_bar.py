from pathlib import Path
from kitty.constants import config_dir
_root = Path(config_dir)
_config = (_root / 'kitty.conf').read_text().splitlines()
_hidden = next((s.split()[2:] for s in _config if s.startswith('# viaduct-hide ')), [])
_name = next((s[15:] for s in _config if s.startswith('# viaduct-name ')), 'Arch Linux')
try:
    _close_color = int(next(s.split()[-1][1:] for s in _config if s.startswith('# viaduct-close #')),16)
except (StopIteration, ValueError):
    _close_color = 0xce3b50
_r, _g, _b = ((_close_color >> shift) & 255 for shift in (16,8,0))
_close_text = 0x101827 if 299*_r + 587*_g + 114*_b > 145000 else 0xffffff
_label = '  '.join(x for x in ('󰣇' if 'logo' not in _hidden else '', _name if 'brand' not in _hidden else '') if x)

from kitty.tab_bar import as_rgb, wcswidth


def draw_tab(data, screen, tab, before, max_tab_length, index, is_last, extra_data):
    cursor = screen.cursor
    bg, fg = cursor.bg, cursor.fg
    width = min(max_tab_length, screen.columns - before, 30)
    new_tab = tab.tab_id < 0
    if new_tab:
        bg = as_rgb(0x456582 if tab.is_active else int(data.inactive_bg))
        fg = as_rgb(int(data.inactive_fg))
        content = ' + ' if width >= 5 else '+'
        cursor.bold = True
    else:
        title = ''.join(c for c in tab.title if c.isprintable()).strip() or 'bash'
        if title == '~':
            title = 'Home'
        if tab.num_window_groups > 1:
            title = f'{tab.num_window_groups}× {title}'
        mark = '●' if tab.needs_attention or tab.has_activity_since_last_focus else str(index)
        content = mark
        limit = width - len(mark) - 10
        if limit >= 2:
            if wcswidth(title) > limit:
                title = title[:limit-1]
                while title and wcswidth(title) >= limit:
                    title = title[:-1]
                title += '…'
            content = f' {mark}  {title}  × '
        elif width >= len(mark) + 6:
            content = f'{mark}  × '

    hover,press = _amount(data,tab.tab_id)
    active = int(data.active_bg)
    if new_tab:
        bg = as_rgb(_mix(_mix(bg>>8,active,hover),0xffb57e,press))
        fg = as_rgb(_mix(fg>>8,int(data.active_fg),max(hover,press)))
    else:
        tint = 0xffffff if tab.is_active else active
        strength = .32 if tab.is_active else .27
        bg = as_rgb(_mix(_mix(bg>>8,tint,strength*hover),0xffb57e,.76*press))

    # Default background keeps the rounded caps transparent over GNOME blur.
    if width >= wcswidth(content) + 2:
        cursor.bg, cursor.fg = 0, bg
        screen.draw('')
        cursor.bg, cursor.fg = bg, fg
        close,click = _amount(data,('close',tab.tab_id))
        if content.endswith('× ') and (close or click):
            screen.draw(content[:-3])
            strength = max(close,click)
            highlight = _mix(_close_color,0x000000,.22*click)
            cursor.fg = as_rgb(_mix(bg>>8,highlight,strength))
            screen.draw('')
            cursor.bg = cursor.fg
            cursor.fg = as_rgb(_mix(fg>>8,_close_text,strength))
            screen.draw('×')
            cursor.bg, cursor.fg = bg, as_rgb(_mix(bg>>8,highlight,strength))
            screen.draw('')
        else:
            screen.draw(content)
        cursor.bg, cursor.fg = 0, bg
        screen.draw('')
    else:
        cursor.bg, cursor.fg = bg, fg
        screen.draw(content[:max(0, width)])
    end = cursor.x - 1
    if not extra_data.for_layout:
        if index == 1:
            _targets[data.os_window_id] = {}
        if not new_tab and content.endswith('× '):
            _targets.setdefault(data.os_window_id, {})[tab.tab_id] = end - 2
    cursor.bg, cursor.bold = 0, False
    if not is_last and cursor.x - before < width:
        screen.draw(' ')
    if is_last and not extra_data.for_layout:
        available = screen.columns - cursor.x
        suffix = '   ' + _label if _label and available >= wcswidth(_label)+9 else ''
        if available >= 5:
            cursor.x = screen.columns - wcswidth(suffix) - 3
            cursor.fg = as_rgb(int(data.active_bg))
            _targets.setdefault(data.os_window_id, {})[0] = cursor.x
            gear,click = _amount(data,0)
            if gear or click:
                cursor.x -= 1
                accent = _mix(active,0xffb57e,click)
                color = as_rgb(_mix(int(data.default_bg),accent,max(gear,click)))
                cursor.fg = color
                screen.draw('')
                cursor.bg, cursor.fg = color, as_rgb(_mix(active,int(data.active_fg),max(gear,click)))
                screen.draw('')
                cursor.bg, cursor.fg = 0,color
                screen.draw('')
                cursor.fg = as_rgb(active)
                screen.draw(suffix[1:])
            else:
                screen.draw('' + suffix)
    return end


# Kitty 0.51 exposes drawing but no per-button click callback.
# Keep the original handler across configuration reloads.
from kitty.tabs import TabManager, GLFW_MOUSE_BUTTON_LEFT, GLFW_PRESS, GLFW_RELEASE, get_boss

_targets = {}
_pressed = {}
_original = getattr(TabManager.handle_tab_bar_mouse, '_viaduct_original',
                    TabManager.handle_tab_bar_mouse)


def _close_target(bar, x, y):
    if not bar.contains(x, y): return None
    tab_id = bar.tab_id_at(int(x), int(y))
    cell = _targets.get(bar.os_window_id, {}).get(tab_id)
    if cell is not None:
        center = bar.window_geometry.left + (cell + 0.5) * bar.cell_width
        if abs(x - center) <= bar.cell_width * 1.15:
            return tab_id
    return None


def _mouse(manager, x, y, button, modifiers, action):
    if button == GLFW_MOUSE_BUTTON_LEFT:
        bar = manager.tab_bar
        key = bar.os_window_id
        pressed = _pressed.pop(key, None)
        if action == GLFW_PRESS and not modifiers:
            _flash(manager,x,y)
            target = _close_target(bar, x, y)
            if target is not None:
                _pressed[key] = target
                manager.recent_tab_bar_mouse_events.clear()
                return
        elif action == GLFW_RELEASE and pressed is not None:
            if not modifiers and pressed == _close_target(bar, x, y):
                if pressed == 0:
                    get_boss().run_background_process(['/usr/bin/python', str(_root / 'settings.py')])
                    return
                tab = manager.tab_for_id(pressed)
                if tab is not None:
                    get_boss().close_tab(tab)
            return
    return _original(manager, x, y, button, modifiers, action)


_mouse._viaduct_original = _original
TabManager.handle_tab_bar_mouse = _mouse

# The tab bar only receives button and drag events in Kitty 0.51.
# Sample the window's own GLFW pointer, without redirecting mouse events.
import runpy
from time import monotonic
from kitty.fast_data_types import add_timer, viewport_for_window

_levels = {}
_flashes = {}
_last = monotonic()


def _mix(a,b,t):
    if t <= 0: return a
    if t >= 1: return b
    return sum(round(((a>>s)&255)*(1-t) + ((b>>s)&255)*t)<<s for s in (0,8,16))


def _hit(bar,x,y):
    if not bar.contains(x,y): return None
    target = _close_target(bar,x,y)
    if target is not None: return ('close',target) if target else 0
    return bar.tab_id_at(int(x),int(y)) or None


def _flash(manager,x,y):
    target = _hit(manager.tab_bar,x,y)
    if target is not None:
        _flashes[manager.os_window_id,target] = monotonic()
        manager.mark_tab_bar_dirty()


def _amount(data,target):
    key = data.os_window_id,target
    return _levels.get(key,0), max(0,1-(monotonic()-_flashes.get(key,-1))/.24)


def _tick(timer):
    global _last
    if TabManager.handle_tab_bar_mouse is not _mouse: return
    now = monotonic()
    step = min(1,(now-_last)/.135)
    _last = now
    windows = get_boss().os_window_map
    sample = _read() if _read else None
    wanted = set()
    if sample and sample[0]:
        _,w,h,x,y = sample
        matched = [m for k,m in windows.items() if viewport_for_window(k)[2:4]==(w,h)]
        if len(matched)==1:
            manager = matched[0]
            target = _hit(manager.tab_bar,x,y)
            if target is not None:
                wanted.add((manager.os_window_id,target))
                if isinstance(target,tuple): wanted.add((manager.os_window_id,target[1]))
    dirty = set()
    moving = False
    for key in set(_levels)|wanted:
        old = _levels.get(key,0)
        new = min(1,old+step) if key in wanted else max(0,old-step)
        if old!=new:
            dirty.add(key[0])
            moving = True
        if new: _levels[key] = new
        else: _levels.pop(key,None)
    for key,start in list(_flashes.items()):
        dirty.add(key[0])
        if now-start>=.24: del _flashes[key]
    for k in dirty:
        if k in windows: windows[k].mark_tab_bar_dirty()
    delay = .016 if moving or _flashes else (.035 if sample and sample[0] else .105)
    add_timer(_tick,delay,False)


try:
    _read = runpy.run_path(str(_root/'hover.py'))['pointer']()
except (OSError,AttributeError,ImportError):
    _read = None
add_timer(_tick,.08,False)
