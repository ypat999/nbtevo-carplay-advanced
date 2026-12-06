"""QNX usb.sh under the host's sh/ksh, with every mutable path under a temporary root.

The fake packages contain only a recorder carplay-advanced.sh; no installer or reboot command from the host is run.
Run from WSL/Linux (python3 -m unittest tests.test_usb_sh). On Windows, run the same command inside WSL.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'plugin' / 'usb.sh'
KSH = shutil.which('ksh') if os.name == 'posix' else None

FAKE_INSTALLER = r'''#!/bin/sh
echo CALL >> "$FAKE_INSTALL_CALLS"
for a in "$@"; do
  echo "ARG=$a" >> "$FAKE_INSTALL_CALLS"
done
echo "fake installer output; LD_PRELOAD=[$LD_PRELOAD]"
if [ "${FAKE_INSTALL_NO_SUCCESS:-0}" != 1 ]; then
  echo 'SUCCESS: fake install completed'
fi
exit "${FAKE_INSTALL_RC:-0}"
'''


@unittest.skipUnless(sys.platform.startswith('linux') and Path('/bin/sh').exists(),
                     'run the QNX shell test in WSL/Linux')
class UsbSh(unittest.TestCase):
    SHELL = '/bin/sh'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='cpa-usb-sh-')
        self.addCleanup(self.tmp.cleanup)
        self.r = Path(self.tmp.name)
        self.shmem = self.r / 'shmem'
        self.usb = self.r / 'usb'
        self.plugin = self.r / 'plugin'
        self.keep = self.r / 'keep'
        self.iap = self.r / 'iap'
        for d in (self.shmem, self.usb, self.plugin, self.keep, self.iap):
            d.mkdir(parents=True)

        self.self_script = self.shmem / 'carplaymenu-usb.sh'
        shutil.copy2(SOURCE, self.self_script)
        self.self_script.chmod(0o755)
        self.calls = self.r / 'installer-calls'
        self.result_path = self.shmem / 'carplaymenu-usb.result'
        self.log_path = self.shmem / 'carplaymenu-usb.log'
        self.ulog_path = self.shmem / 'carplaymenu-update.log'
        self.lock_path = self.shmem / 'carplaymenu-usb.lock'
        self.install_lock = self.r / 'install.lock'
        self.onoff = self.r / 'OnOffDSICommander'
        self.onoff_calls = self.r / 'onoff-calls'

        self.env = {
            'PATH': '/usr/bin:/bin',
            'LD_PRELOAD': '/must/be/unset',
            'USB_TZF': str(self.shmem / 'tz'),
            'USB_SELF': str(self.self_script),
            'USB_KSH': self.SHELL,
            'USB_RES': str(self.result_path),
            'USB_LOG': str(self.log_path),
            'USB_ULOG': str(self.ulog_path),
            'USB_LOCK': str(self.lock_path),
            'USB_DEST': str(self.r / 'dest'),
            'USB_PLUGIN': str(self.plugin),
            'USB_KEEP': str(self.keep),
            'USB_IAP_DIR': str(self.iap),
            'USB_HMI_LOG': str(self.shmem / 'carplaymenu.log'),
            'USB_INSTALL_LOCK': str(self.install_lock),
            'USB_CPREBOOT_ALT': str(self.r / 'missing-alt-libcpreboot.so'),
            'USB_ONOFF_JACINTO': str(self.r / 'missing-jacinto-onoff'),
            'USB_USB_DIRS': str(self.usb),
            'USB_ONOFF_BINS': str(self.r / 'missing-onoff'),
            'USB_REBOOT_WAIT': '0',
            'USB_WAIT_S': '2',
            'FAKE_INSTALL_CALLS': str(self.calls),
            'FAKE_INSTALL_RC': '0',
        }
        self.env.pop('TZ', None)

    def run_usb(self, action='update', script=None, **overrides):
        env = dict(self.env)
        env.update({k: str(v) for k, v in overrides.items()})
        proc = subprocess.run([self.SHELL, str(script or self.self_script), action, 'test', '7'],
                              capture_output=True, text=True, env=env, timeout=30)
        self.assertTrue(self.result_path.exists(),
                        'no result; rc=%s stdout=%r stderr=%r' % (proc.returncode, proc.stdout, proc.stderr))
        fields = self.result_path.read_text().strip().split(' ', 3)
        if fields[:3] == [fields[0], action, '7']:
            return fields[0] + ' ' + fields[3] if len(fields) == 4 else fields[0]
        return self.result_path.read_text().strip()  # a lock held by another run leaves its old result alone

    def make_package(self, version, parent=None, installer=True):
        parent = Path(parent) if parent is not None else self.usb
        package = parent / ('CPA_own_v' + version)
        (package / 'plugin').mkdir(parents=True)
        (package / 'plugin' / 'payload.txt').write_text(version + '\n')
        (package / 'VERSION.txt').write_text(version + '\n')
        if installer:
            script = package / 'carplay-advanced.sh'
            script.write_text(FAKE_INSTALLER)
            script.chmod(0o755)
        return package

    def installer_calls(self):
        if not self.calls.exists():
            return []
        calls = []
        args = None
        for line in self.calls.read_text().splitlines():
            if line == 'CALL':
                args = []
                calls.append(args)
            elif line.startswith('ARG='):
                self.assertIsNotNone(args)
                args.append(line[4:])
        return calls

    def test_non_hud_only_does_not_install(self):
        self.make_package('1.10')
        result = self.run_usb()
        self.assertEqual(result, 'fail not a HUD-only install: the full plugin is installed from a computer')
        self.assertEqual(self.installer_calls(), [])
        self.assertFalse((self.r / 'dest').exists())

    def test_no_package_or_incomplete_package(self):
        (self.plugin / 'hud_only').write_text('1')
        result = self.run_usb()  # an empty USB stick
        self.assertTrue(result.startswith('fail no CPA_own_v... folder'), result)
        self.make_package('9.0', installer=False)
        result = self.run_usb()
        self.assertTrue(result.startswith('fail no CPA_own_v... folder'), result)
        self.assertEqual(self.installer_calls(), [])

    def test_highest_valid_version_and_arguments(self):
        (self.plugin / 'hud_only').write_text('1')
        for version in ('1.3', '1.9', '1.10'):
            self.make_package(version)
        self.make_package('2.0', installer=False)  # highest name, but incomplete
        nested_parent = self.usb / 'CPA_own_v1.8-bundle'
        nested_parent.mkdir()
        self.make_package('1.8', parent=nested_parent)

        result = self.run_usb()
        self.assertEqual(result, 'ok CPA_own_v1.10 installed: restart the head unit')
        name = 'CPA_own_v1.10'
        dest = self.r / 'dest' / name
        self.assertTrue((dest / 'carplay-advanced.sh').is_file())
        self.assertTrue((dest / 'plugin' / 'payload.txt').is_file())
        self.assertEqual(self.installer_calls(), [[
            'install', '--payload', str(dest / 'plugin'), '--mode', 'hud', '--yes'
        ]])
        self.assertNotIn('--kind', self.calls.read_text())
        self.assertIn('LD_PRELOAD=[]', self.ulog_path.read_text())
        self.assertTrue(list(self.usb.glob('cpa_*_update.log')))

        # ksh treats 08/09 as bad octal; the comparison strips leading zeroes.
        self.make_package('1.10.08')
        self.make_package('1.10.09')
        result = self.run_usb()
        self.assertEqual(result, 'ok CPA_own_v1.10.09 installed: restart the head unit')
        self.assertEqual(self.installer_calls()[-1][2],
                         str(self.r / 'dest' / 'CPA_own_v1.10.09' / 'plugin'))

    def test_failure_requires_zero_rc_and_success_text(self):
        (self.plugin / 'hud_only').write_text('1')
        name = 'CPA_own_v1.2.3'
        self.make_package('1.2.3')

        # SUCCESS text with a nonzero exit is still a failure.
        result = self.run_usb(FAKE_INSTALL_RC='7')
        self.assertTrue(result.startswith('fail %s not installed (exit 7): see cpa_' % name), result)
        self.assertIn('SUCCESS: fake install completed', self.ulog_path.read_text())
        self.assertTrue(list(self.usb.glob('cpa_*_update.log')))
        kept_update = self.keep / 'carplaymenu-update.log'
        self.assertTrue(kept_update.is_file())
        self.assertIn('fake installer output', kept_update.read_text())

        # rc=0 without SUCCESS is also a failure.
        result = self.run_usb(FAKE_INSTALL_NO_SUCCESS='1')
        self.assertTrue(result.startswith('fail %s not installed (exit 0): see cpa_' % name), result)
        self.assertNotIn('SUCCESS', self.ulog_path.read_text())
        self.assertEqual(len(self.installer_calls()), 2)

    def test_active_install_lock_blocks_update(self):
        (self.plugin / 'hud_only').write_text('1')
        package = self.make_package('1.4')
        self.install_lock.mkdir()
        (self.install_lock / 'pid').write_text(str(os.getpid()) + '\n')

        result = self.run_usb()
        self.assertEqual(result, 'fail another install (%d) is going on' % os.getpid())
        self.assertEqual(self.installer_calls(), [])
        self.assertTrue((self.install_lock / 'pid').exists())
        self.assertTrue(package.exists())

    def test_empty_installer_pid_is_not_stolen(self):
        package = self.make_package('2.0.0')
        (self.plugin / 'hud_only').write_text('1\n')
        self.install_lock.mkdir()
        (self.install_lock / 'pid').write_text('')
        result = self.run_usb()
        self.assertTrue(result.startswith('fail another install is starting'), result)
        self.assertEqual(self.installer_calls(), [])
        self.assertTrue(self.install_lock.is_dir())

    def test_live_usb_lock_skips_without_touching_result(self):
        self.lock_path.write_text(str(os.getpid()) + '\n')
        self.result_path.write_text('before\n')
        result = self.run_usb('copy')
        self.assertTrue(result.startswith('fail another USB operation'), result)
        self.assertIn('another run (%d) is going on' % os.getpid(), self.log_path.read_text())
        self.assertTrue(self.lock_path.exists())

    def test_self_copy_and_copy_logs_to_usb(self):
        (self.iap / 'rghook.log').write_text('route log\n')
        (self.shmem / 'carplaymenu.log').write_text('hmi log\n')
        self.ulog_path.write_text('old installer output\n')
        self.self_script.unlink()

        # Invoke the source itself: it must copy to USB_SELF and exec that copy.
        result = self.run_usb('copy', script=SOURCE)
        self.assertTrue(result.startswith('ok 5 files to %s (cpa_' % self.usb), result)
        self.assertFalse(self.self_script.exists())  # the temporary /dev/shmem copy is removed on exit
        copied = [p.name for p in self.usb.iterdir() if p.name.startswith('cpa_')]
        self.assertTrue(any(n.endswith('_rghook.log') for n in copied), copied)
        self.assertTrue(any(n.endswith('_carplaymenu.log') for n in copied), copied)
        self.assertTrue(any(n.endswith('_carplaymenu-usb.log') for n in copied), copied)
        self.assertTrue(any('_kept_carplaymenu-usb.log' in n for n in copied), copied)
        self.assertIn('run starting', self.log_path.read_text())
        self.assertIn('run starting', (self.keep / 'carplaymenu-usb.log').read_text())

    def test_colon_and_space_separated_usb_dirs(self):
        second = self.r / 'second'
        second.mkdir()
        (self.iap / 'rghook.log').write_text('route log\n')
        result = self.run_usb('copy', USB_USB_DIRS='%s:%s' % (self.usb, second))
        self.assertTrue(result.startswith('ok 3 files to %s ' % self.usb), result)
        self.assertFalse(list(second.glob('cpa_*')))

        first = self.usb
        self.usb.rename(self.r / 'first-gone')  # the missing first entry is skipped; the second is used
        result = self.run_usb('copy', USB_USB_DIRS='%s %s' % (first, second))
        self.assertTrue(result.startswith('ok 3 files to %s ' % second), result)
        self.assertTrue(list(second.glob('cpa_*_rghook.log')))

    def test_reboot_refuses_active_or_starting_install_lock(self):
        self.onoff.write_text('#!/bin/sh\necho "$*" >> "%s"\nexit 0\n' % self.onoff_calls)
        self.onoff.chmod(0o755)
        alive = self.r / 'pid-alive'
        alive.write_text('#!/bin/sh\nexit 0\n')
        alive.chmod(0o755)
        self.install_lock.mkdir()
        (self.install_lock / 'pid').write_text('4242\n')
        result = self.run_usb('reboot', USB_ONOFF_BINS=str(self.onoff), USB_INSTALL_PID_CHECK=str(alive),
                              USB_REBOOT_INSTALL_WAIT='0')
        self.assertEqual(result, 'fail another install (4242) is still running: reboot refused')
        self.assertFalse(self.onoff_calls.exists())

        (self.install_lock / 'pid').write_text('')
        result = self.run_usb('reboot', USB_ONOFF_BINS=str(self.onoff), USB_INSTALL_PID_CHECK=str(alive))
        self.assertEqual(result, 'fail another install is starting or its lock has no pid: reboot refused')
        self.assertFalse(self.onoff_calls.exists())

    def test_reboot_waits_for_install_to_finish(self):
        self.onoff.write_text('#!/bin/sh\necho "$*" >> "%s"\nexit 0\n' % self.onoff_calls)
        self.onoff.chmod(0o755)
        checks = self.r / 'pid-checks'
        checks.write_text('#!/bin/sh\nn=0\n[ ! -f "%s" ] || n=$(cat "%s")\nn=$((n + 1))\necho "$n" > "%s"\n[ "$n" -gt 1 ]\n'
                          % (checks, checks, checks))
        checks.chmod(0o755)
        self.install_lock.mkdir()
        (self.install_lock / 'pid').write_text('4242\n')
        result = self.run_usb('reboot', USB_ONOFF_BINS=str(self.onoff), USB_INSTALL_PID_CHECK=str(checks),
                              USB_REBOOT_INSTALL_WAIT='5')
        self.assertIn('appreset did not restart the head unit', result)
        self.assertEqual(self.onoff_calls.read_text().strip(), 'appreset')
        self.assertFalse(self.install_lock.exists())

    def test_reboot_without_tools_or_with_fake_appreset(self):
        result = self.run_usb('reboot')
        self.assertEqual(result, 'fail neither OnOffDSICommander nor libcpreboot.so found: no reboot')

        self.onoff.write_text('#!/bin/sh\necho "$*" >> "%s"\nexit 0\n' % self.onoff_calls)
        self.onoff.chmod(0o755)
        result = self.run_usb('reboot', USB_ONOFF_BINS=str(self.onoff))
        self.assertEqual(result, 'fail %s appreset did not restart the head unit, no libcpreboot.so' % self.onoff)
        self.assertEqual(self.onoff_calls.read_text().strip(), 'appreset')
        self.assertFalse((self.plugin / 'libcpreboot.so').exists())


@unittest.skipUnless(KSH, 'ksh not found')
class UsbKsh(UsbSh):
    SHELL = KSH


if __name__ == '__main__':
    unittest.main()
