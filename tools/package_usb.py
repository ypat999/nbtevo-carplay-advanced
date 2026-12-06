#!/usr/bin/env python3
"""Build the CPA_own_v<version> folder/zip accepted by the car's Install update from USB.

The car looks for VERSION.txt, carplay-advanced.sh and plugin/ in a CPA_own_v* directory.
This package is for HUD-only installation; full installs still need a computer for HMI checks.
"""
import argparse
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_FILES = (
    'CarPlayMenu.manifest', 'CarPlayMenu.xml', 'CarPlayMenu-hud.xml', 'CarPlayMenu_ALL_Texts.zip',
    'libCarPlayMenu.so', 'libCarPlayMenu-hud.so', 'librghook.so', 'librghook-kombi.so',
    'librghook-most.so', 'librghook-both.so', 'libcppinch.so', 'libcpreboot.so', 'libcpprobe.so',
    'boot.sh', 'restart.sh', 'usb.sh',
)


def version_from_file():
    return (ROOT / 'VERSION.txt').read_text().strip()


def package(version, out_dir, check_installer_version=True):
    if not version or any(c not in '0123456789.' for c in version):
        raise SystemExit('version must contain only digits and dots, e.g. 2.1.0')
    installer_version = (ROOT / 'carplay-advanced.sh').read_text()
    if check_installer_version and ('VERSION=' + version) not in installer_version:
        raise SystemExit('VERSION.txt and carplay-advanced.sh VERSION= disagree; update both')
    for name in PLUGIN_FILES:
        p = ROOT / 'plugin' / name
        if not p.is_file():
            raise SystemExit('missing plugin/%s; run ./build.sh first' % name)
    target = out_dir / ('CPA_own_v' + version)
    if target.exists():
        shutil.rmtree(target)
    (target / 'plugin').mkdir(parents=True)
    shutil.copy2(ROOT / 'carplay-advanced.sh', target / 'carplay-advanced.sh')
    (target / 'VERSION.txt').write_text(version + '\n')
    for name in PLUGIN_FILES:
        shutil.copy2(ROOT / 'plugin' / name, target / 'plugin' / name)
    archive = out_dir / (target.name + '.zip')
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(target.rglob('*')):
            if p.is_file():
                z.write(p, Path(target.name) / p.relative_to(target))
    with zipfile.ZipFile(archive) as z:
        bad = z.testzip()
        if bad:
            raise SystemExit('zip CRC failed: ' + bad)
    return target, archive


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--version', default=version_from_file())
    ap.add_argument('--out', type=Path, default=ROOT / 'dist')
    args = ap.parse_args()
    target, archive = package(args.version, args.out)
    print('USB update folder: %s' % target)
    print('USB update zip:    %s' % archive)
    print('Extract the zip to the USB stick root; keep the CPA_own_v%s folder.' % args.version)


if __name__ == '__main__':
    main()
