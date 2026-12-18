"""Install Viaduct for the current desktop user with per-file rollback."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / 'kitty'
DEST = Path(os.environ.get('KITTY_CONFIG_DIRECTORY') or
            Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'kitty').absolute()
STATE = Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'viaduct'
FILES = ('artwork.py', 'settings.py', 'hover.py', 'tab_bar.py', 'bashrc',
         'prompt.bash', 'help.bash', 'original.ansi', 'viaduct.ansi', 'viaduct.conf', 'kitty.conf')


def check_runtime():
    import gi
    gi.require_version('Gtk','4.0')
    gi.require_version('Adw','1')
    gi.require_foreign('cairo')
    from gi.repository import Adw, Gtk
    if not hasattr(Adw, 'SpinRow') or not hasattr(Gtk, 'ColorDialogButton'):
        raise SystemExit('GTK 4.10 and libadwaita 1.4 or newer are required.')
    version = subprocess.check_output(['/usr/bin/kitty','--version'],text=True).split()[1]
    if tuple(map(int,version.split('.')[:2])) < (0,51):
        raise SystemExit('Kitty 0.51 or newer is required. Update Arch before installing.')
    if not version.startswith('0.51.'):
        print(f'Kitty {version} detected. Custom tab controls were tested on 0.51.1.')


def stage_files(stage):
    if any(c in str(DEST) for c in '\n\r$'):
        raise SystemExit('Kitty paths containing newlines or dollar signs are unsupported.')
    for name in FILES:
        if name in ('kitty.conf','viaduct.conf'):
            text = (SOURCE/'kitty.conf').read_text().replace('@KITTY_DIR@',shlex.quote(str(DEST)))
            (stage/name).write_text(text)
        elif name == 'viaduct.ansi':
            previous = DEST/name
            shutil.copyfile(previous if previous.is_file() else SOURCE/'original.ansi',stage/name)
        else:
            shutil.copyfile(SOURCE/name,stage/name)
        if name.endswith('.py'):
            compile((stage/name).read_text(), name, 'exec')
        if name.endswith('.bash') or name == 'bashrc':
            subprocess.run(['/usr/bin/bash','-n',stage/name],check=True)
    subprocess.run(['/usr/bin/kitty','+runpy',
                    'from kitty.config import load_config; errors=[]; '
                    'o=load_config("kitty.conf",accumulate_bad_lines=errors); '
                    'assert not errors, errors; assert o.tab_bar_show_new_tab_button'],
                   cwd=stage,check=True)


def restore(backup):
    manifest = json.loads((backup/'manifest.json').read_text())
    if manifest['destination'] != str(DEST) or set(manifest['files']) != set(FILES):
        raise SystemExit('This backup belongs to a different configuration.')
    for name in FILES:
        if manifest['files'][name] and not (backup/name).is_file():
            raise SystemExit(f'Incomplete backup: {name}')
    with tempfile.TemporaryDirectory(dir=DEST) as tmp:
        for name in FILES:
            if manifest['files'][name]:
                shutil.copy2(backup/name,Path(tmp)/name)
                os.replace(Path(tmp)/name,DEST/name)
            else:
                (DEST/name).unlink(missing_ok=True)
    print(f'Restored {DEST}. Open a new Kitty window.')


def install():
    check_runtime()
    if DEST.resolve() == SOURCE.resolve():
        raise SystemExit('Keep the repository separate from your Kitty configuration.')
    DEST.mkdir(parents=True,exist_ok=True)
    for name in FILES:
        p = DEST/name
        if p.is_symlink() or (p.exists() and not p.is_file()):
            raise SystemExit(f'Refusing to overwrite a link or special file: {p}')
    with tempfile.TemporaryDirectory(dir=DEST) as tmp:
        stage = Path(tmp)
        stage_files(stage)
        if all((DEST/f).is_file() and (DEST/f).read_bytes()==(stage/f).read_bytes() for f in FILES):
            print('Viaduct is already installed.')
            return
        STATE.mkdir(parents=True,exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix='backup-',dir=STATE))
        present = {name:(DEST/name).exists() for name in FILES}
        for name in FILES:
            if present[name]:
                shutil.copy2(DEST/name,backup/name)
        (backup/'manifest.json').write_text(json.dumps({'destination':str(DEST),'files':present}))
        print(f'Backup: {backup}')
        try:
            for name in FILES:  # Reload Kitty only after its modules are in place.
                os.replace(stage/name,DEST/name)
        except (OSError,KeyboardInterrupt):
            restore(backup)
            raise
    print(f'Installed Viaduct in {DEST}. Open a new Kitty window.')
    print(f'Undo with ./install.sh --restore {shlex.quote(str(backup))}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--restore',type=Path)
    args = parser.parse_args()
    if args.restore:
        restore(args.restore)
    else:
        install()
