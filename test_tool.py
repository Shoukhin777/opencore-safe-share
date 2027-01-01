import contextlib, io, plistlib, tempfile, unittest
from pathlib import Path
import share as S
import tool

SERIAL, BOARD, UUID, ROM = 'C02TESTTEST1', 'C02TESTBOARD00001', '11111111-2222-3333-4444-555555555555', bytes.fromhex('A1B2C3D4E5F6')


def config():
    return {'PlatformInfo': {'Generic': {'SystemProductName': 'iMac20,1', 'SystemSerialNumber': SERIAL, 'MLB': BOARD, 'SystemUUID': UUID, 'ROM': ROM}, 'SMBIOS': {'BoardSerialNumber': BOARD}},
            'NVRAM': {'Add': {S.APPLE: {'ROM': ROM, 'MLB': BOARD}, '7C436110-AB2A-4BBB-A880-FE41995C9F82': {'boot-args': '-v', 'current-network': b'HomeWifi'}}},
            'Misc': {'Security': {'EnablePassword': True, 'PasswordHash': b'h' * 64, 'PasswordSalt': b's' * 16, 'Vault': 'Optional'}}}


class Share(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.src, self.out = Path(t.name, 'EFI'), Path(t.name, 'clean')
        (self.src / 'OC/Kexts/itlwm.kext/Contents').mkdir(parents=True)
        self.put('OC/config.plist', config())
        self.put('OC/Kexts/itlwm.kext/Contents/Info.plist', {'CFBundleVersion': '2.3.0', 'IOKitPersonalities': {'itlwm': {'WiFiConfig': {'WiFi_1': {'ssid': 'HomeWifi', 'password': 'example-pass'}}}}})
        (self.src / 'OC/OpenCore.efi').write_bytes(b'MZ program')
        (self.src / 'opencore-2027-01-01-120000.txt').write_text('log with ' + SERIAL)

    def put(self, name, d):
        (self.src / name).write_bytes(plistlib.dumps(d))

    def test_clean_copy(self):
        before = {p: p.read_bytes() for p in self.src.rglob('*') if p.is_file()}
        changed, skipped = S.clean(self.src, self.out)
        self.assertEqual(before, {p: p.read_bytes() for p in self.src.rglob('*') if p.is_file()})
        everything = b''.join(p.read_bytes() for p in self.out.rglob('*') if p.is_file())
        for secret in (SERIAL, BOARD, UUID, 'HomeWifi', 'example-pass'):
            self.assertNotIn(secret.encode(), everything)
        d = plistlib.loads((self.out / 'OC/config.plist').read_bytes())
        self.assertEqual(d['PlatformInfo']['Generic'], {'SystemProductName': 'iMac20,1', **S.SAFE})
        self.assertEqual(d['NVRAM']['Add']['7C436110-AB2A-4BBB-A880-FE41995C9F82'], {'boot-args': '-v'})
        self.assertEqual(d['Misc']['Security'], {'EnablePassword': False, 'PasswordHash': b'', 'PasswordSalt': b'', 'Vault': 'Optional'})
        self.assertEqual(skipped, ['opencore-2027-01-01-120000.txt'])
        self.assertEqual((self.out / 'OC/OpenCore.efi').read_bytes(), b'MZ program')
        self.assertEqual(S.inspect(self.out), [])

    def test_value_in_another_file_stops_the_copy(self):
        for text in (SERIAL, ROM.hex(':'), UUID.lower()):
            (self.src / 'notes.md').write_text('mine: ' + text)
            with self.assertRaises(S.Problem) as e:
                S.clean(self.src, self.out)
            self.assertIn('notes.md', str(e.exception))
            self.assertNotIn(text, str(e.exception))
            self.assertFalse(self.out.exists())

    def test_sample_values_are_fine(self):
        c = config()
        c['PlatformInfo'] = {'Generic': dict(S.SAFE)}
        c['NVRAM'], c['Misc'] = {'Add': {}}, {}
        self.put('OC/config.plist', c)
        self.put('OC/Kexts/itlwm.kext/Contents/Info.plist', {})
        self.assertEqual(S.inspect(self.src), [])

    def test_single_file(self):
        S.clean(self.src / 'OC/config.plist', self.out)
        self.assertEqual(S.inspect(self.out), [])

    def test_refuses(self):
        with self.assertRaises(S.Problem):
            S.clean(self.src, self.src / 'copy')
        self.out.mkdir()
        with self.assertRaises(S.Problem):
            S.clean(self.src, self.out)
        (self.src / 'OC/config.plist').write_text('broken')
        with self.assertRaises(S.Problem):
            S.clean(self.src, Path(str(self.out) + '2'))

    def test_command_never_prints_values(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(tool.main([str(self.src)]), 1)
            self.assertEqual(tool.main([str(self.src), '-o', str(self.out)]), 0)
            self.assertEqual(tool.main([str(self.out)]), 0)
        for secret in (SERIAL, BOARD, UUID, 'HomeWifi', 'example-pass', ROM.hex()):
            self.assertNotIn(secret, out.getvalue())


if __name__ == '__main__':
    unittest.main()
