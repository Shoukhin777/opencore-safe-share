"""Makes a copy of an OpenCore folder without the values that belong to one person."""
import base64
import plistlib
import re
import shutil
from pathlib import Path

APPLE = '4D1EDE05-38C7-4A6A-9CC6-4BCCA8B38C14'
SAFE = {'SystemSerialNumber': 'W00000000001', 'MLB': 'M0000000000000001', 'SystemUUID': '00000000-0000-0000-0000-000000000000', 'ROM': b'\x11\x22\x33\x44\x55\x66'}
SAFE_TEXT = {'W00000000001', 'M0000000000000001', '00000000-0000-0000-0000-000000000000', 'OEM', ''}
# where a Mac identity can stand in PlatformInfo: section -> keys
PLACES = {'Generic': ('SystemSerialNumber', 'MLB', 'SystemUUID', 'ROM'), 'DataHub': ('SystemSerialNumber', 'SystemUUID'), 'PlatformNVRAM': ('MLB', 'ROM', 'SystemSerialNumber', 'SystemUUID'),
          'SMBIOS': ('SystemSerialNumber', 'SystemUUID', 'ChassisSerialNumber', 'BoardSerialNumber')}
SKIP = re.compile(r'(opencore-\d.*\.txt|panic-.*\.txt|\.DS_Store|\._.*|\.Trashes|\.fseventsd|\.Spotlight-V100|System Volume Information|SysReport)$', re.I)


class Problem(ValueError):
    pass


class Cleaner:
    def __init__(self):
        self.secrets, self.changed = [], []

    def hide(self, d, key, value, where):
        """Replaces d[key] and remembers the old value for the last search."""
        old = d.get(key)
        if old in (None, '', b'', value) or isinstance(old, str) and old in SAFE_TEXT:
            return
        d[key] = value
        self.changed.append(f'{where} > {key}')
        self.remember(old)

    def remember(self, old):
        if isinstance(old, bytes):
            if len(old) >= 4 and any(old):
                self.secrets += [old, base64.b64encode(old).rstrip(b'='), old.hex().encode(), old.hex().upper().encode(), old.hex(':').encode(), old.hex(':').upper().encode()]
        elif len(str(old)) >= 4:
            t = str(old)
            self.secrets += [t.encode(), t.encode('utf-16-le')] + ([t.lower().encode(), t.upper().encode()] if t.lower() != t.upper() else [])

    def config(self, c):
        for section, keys in PLACES.items():
            part = (c.get('PlatformInfo') or {}).get(section)
            if isinstance(part, dict):
                for k in keys:
                    empty = b'' if isinstance(part.get(k), bytes) else ''
                    self.hide(part, k, SAFE[k] if k in SAFE and section == 'Generic' else empty, f'PlatformInfo > {section}')
        nvram = c.get('NVRAM') or {}
        for guid, values in (nvram.get('Add') or {}).items():
            if not isinstance(values, dict):
                continue
            for k in list(values):
                if guid.upper() == APPLE and k in ('MLB', 'ROM') or re.search(r'(wifi|wi-fi).*(pass|ssid|network)|current-network|preferred-networks|preferred-count|token|fmm-|bluetooth.*(info|address)|LocationServicesEnabled', k, re.I):
                    old = values.pop(k)
                    self.changed.append(f'NVRAM > {k} (left out)')
                    self.remember(old) if isinstance(old, (str, bytes)) else None
        sec = (c.get('Misc') or {}).get('Security')
        if isinstance(sec, dict):
            self.hide(sec, 'PasswordHash', b'', 'Misc > Security')
            self.hide(sec, 'PasswordSalt', b'', 'Misc > Security')
            self.hide(sec, 'ApECID', 0, 'Misc > Security')
            if 'Misc > Security > PasswordHash' in self.changed:
                sec['EnablePassword'] = False

    def kext(self, d, name):
        """Wi-Fi names and passwords that itlwm keeps in its Info.plist."""
        def walk(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    if k == 'WiFiConfig' and isinstance(v, dict):
                        for entry in v.values():
                            if isinstance(entry, dict):
                                self.hide(entry, 'ssid', '', f'{name} > Wi-Fi')
                                self.hide(entry, 'password', '', f'{name} > Wi-Fi')
                    else:
                        walk(v)
            elif isinstance(x, list):
                [walk(v) for v in x]
        walk(d)


def rewrite(src, dst, change):
    """Changes a plist file. Returns False if it is not a plist."""
    try:
        with open(src, 'rb') as f:
            d = plistlib.load(f)
    except Exception:
        return False
    before = plistlib.dumps(d, sort_keys=False)
    change(d)
    after = plistlib.dumps(d, sort_keys=False)
    shutil.copyfile(src, dst) if after == before else dst.write_bytes(after)
    return True


def clean(source, target):
    """Copies source to target. Returns (changed, skipped). Raises Problem if anything private is still there."""
    source, target = Path(source), Path(target)
    if not source.exists():
        raise Problem(f'{source} does not exist')
    if target.exists():
        raise Problem(f'{target} already exists. Choose a new name.')
    if source.is_dir() and source.resolve() in target.resolve().parents:
        raise Problem('the copy must lie outside the folder that is copied')
    c, skipped, seen = Cleaner(), [], 0
    files = [source] if source.is_file() else sorted(p for p in source.rglob('*'))
    for p in files:
        rel = Path(p.name) if source.is_file() else p.relative_to(source)
        if any(SKIP.match(x) for x in rel.parts):
            if p.is_file():
                skipped.append(rel.as_posix())
            continue
        if p.is_symlink():
            skipped.append(rel.as_posix() + ' (link)')
            continue
        out = target if source.is_file() else target / rel
        if p.is_dir():
            out.mkdir(parents=True, exist_ok=True)
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        is_config = p.suffix.lower() == '.plist' and not any(x.lower().endswith('.kext') for x in rel.parts)
        if is_config and rewrite(p, out, lambda d: c.config(d) if isinstance(d, dict) else None):
            seen += 1
        elif p.name == 'Info.plist' and b'WiFiConfig' in p.read_bytes() and rewrite(p, out, lambda d: c.kext(d, next((x for x in rel.parts if x.lower().endswith('.kext')), 'kext'))):
            pass
        else:
            shutil.copyfile(p, out)
    if not seen:
        shutil.rmtree(target) if target.is_dir() else target.unlink(missing_ok=True)
        raise Problem(f'no readable config.plist in {source}')
    left = search(target, c.secrets)
    if left:
        shutil.rmtree(target) if target.is_dir() else target.unlink()
        raise Problem('a private value is also inside ' + ', '.join(left) + '. The copy was deleted. Remove it there by hand, then try again.')
    return list(dict.fromkeys(c.changed)), skipped


def search(folder, secrets):
    """Names of files that still hold one of the values."""
    base = Path(folder)
    files = [base] if base.is_file() else [p for p in base.rglob('*') if p.is_file()]
    return sorted((p.name if p == base else p.relative_to(base).as_posix()) for p in files if any(s in p.read_bytes() for s in secrets) or any(s.decode('ascii', 'ignore') and s in p.name.encode() for s in secrets))


def inspect(source):
    """What would be changed, without writing anything."""
    c, source = Cleaner(), Path(source)
    files = [source] if source.is_file() else sorted(source.rglob('*.plist'))
    for p in files:
        try:
            with open(p, 'rb') as f:
                d = plistlib.load(f)
        except Exception:
            continue
        if isinstance(d, dict):
            kext = next((x for x in p.parts if x.lower().endswith('.kext')), None)
            c.kext(d, kext) if kext else c.config(d)
    return list(dict.fromkeys(c.changed))
