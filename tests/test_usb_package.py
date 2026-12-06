"""The CPA_own_v* folder/zip consumed by plugin/usb.sh."""
import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.package_usb import PLUGIN_FILES, package, version_from_file  # noqa: E402


class UsbPackage(unittest.TestCase):
    def test_package_layout_and_crc(self):
        if not (ROOT / 'plugin' / 'usb.sh').is_file():
            self.skipTest('usb.sh missing')
        with tempfile.TemporaryDirectory(prefix='cpa-dist-') as td:
            target, archive = package('9.8.7', Path(td), check_installer_version=False)
            self.assertEqual(target.name, 'CPA_own_v9.8.7')
            self.assertEqual((target / 'VERSION.txt').read_text().strip(), '9.8.7')
            self.assertTrue((target / 'carplay-advanced.sh').is_file())
            for name in PLUGIN_FILES:
                self.assertTrue((target / 'plugin' / name).is_file(), name)
            with zipfile.ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                tops = {n.split('/')[0] for n in z.namelist()}
                self.assertEqual(tops, {'CPA_own_v9.8.7'})
                self.assertIn('CPA_own_v9.8.7/VERSION.txt', z.namelist())
                self.assertIn('CPA_own_v9.8.7/plugin/usb.sh', z.namelist())

    def test_built_dist_zip_matches_current_installer_and_plugins(self):
        version = version_from_file()
        archive = ROOT / 'dist' / ('CPA_own_v%s.zip' % version)
        if not archive.is_file():
            self.skipTest('no built dist zip; run ./build.sh usb-package')
        with zipfile.ZipFile(archive) as z:
            top = 'CPA_own_v%s' % version
            self.assertEqual(z.read(top + '/VERSION.txt').decode().strip(), version)
            expected = ['carplay-advanced.sh'] + ['plugin/' + n for n in PLUGIN_FILES]
            for name in expected:
                packaged = hashlib.sha256(z.read(top + '/' + name)).hexdigest()
                current = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                self.assertEqual(packaged, current, name + ' is stale; rebuild ./build.sh usb-package')


if __name__ == '__main__':
    unittest.main()
