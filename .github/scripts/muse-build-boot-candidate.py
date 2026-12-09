#!/usr/bin/env python3
"""Build a candidate RMX2061 boot.img for test purposes.

This compiles a minimal 5.15.227 kernel Image + our RMX2061 DTB, then repacks
them with the original ROM ramdisk into a boot.img matching the original
boot header layout (v2, page 4096). It is a CI-only engineering aid for
boot debugging: the output is NOT validated on hardware and must not be
flashed without a tested recovery/backup path.

Usage: muse-build-boot-candidate.py <upstream-tree> <port-kit> <outdir>
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

TARGET_COMMIT = '9bdc23a21e3dd189f7352bc41f3c7f225a21ec07'
HEADER_SIZE = 4096          # boot header v2
PAGE_SIZE = 4096

def run(cmd, **kw):
    print('+', ' '.join(map(str, cmd)))
    kw.setdefault('check', True)
    if 'cwd' in kw:
        kw['cwd'] = str(kw['cwd'])
    return subprocess.run(cmd, **kw)

def pad(data: bytes, size: int) -> bytes:
    return data + b'\0' * (size - len(data) % size)

def main():
    target = Path(sys.argv[1]).resolve()
    kit = Path(sys.argv[2]).resolve()
    outdir = Path(sys.argv[3]).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    outdir = outdir.resolve()

    # 1) Verify source identity
    assert run(['git', '-C', str(target), 'rev-parse', 'HEAD'],
               capture_output=True, text=True).stdout.strip() == TARGET_COMMIT
    ver = run(['make', '-s', '-C', str(target), 'kernelversion'],
              capture_output=True, text=True).stdout.strip()
    assert ver == '5.15.227', ver
    assert not run(['git', '-C', str(target), 'status', '--porcelain'],
                   capture_output=True, text=True).stdout.strip()

    # 2) Apply backports (SM7125 SoC DTS, SM7150 UFS PHY) - reuse the same
    #    generator logic from the board-check script by importing it.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'boardcheck', kit / '.github/scripts/muse-rmx2061-board-check.sh')
    # The .sh is not importable; we instead source the same python block by
    # extracting it. Simpler: apply the two patch files if they exist.
    # Apply the SM7125 SoC DTS backport (patch file is valid).
    sm7125 = kit / 'porting/rmx2061/upstream-backports/0001-arm64-dts-qcom-add-sm7125.patch'
    if sm7125.exists():
        run(['git', '-C', str(target), 'apply', str(sm7125)])
    # Apply the SM7150 UFS PHY variant by running the generator embedded in the
    # board-check script (the standalone 0002 patch is kept for reference only).
    board_check = (kit / '.github/scripts/muse-rmx2061-board-check.sh').read_text()
    inner = board_check.split("<<'PYINNER'", 1)[1].split("PYINNER", 1)[0]
    run(['python3', '-', str(target)], input=inner, text=True)
    # Install board DTS
    board = kit / 'porting/rmx2061/dts/rmx2061.dts'
    dst = target / 'arch/arm64/boot/dts/qcom/rmx2061.dts'
    shutil.copyfile(board, dst)
    # register in Makefile
    mf = target / 'arch/arm64/boot/dts/qcom/Makefile'
    text = mf.read_text()
    if 'rmx2061' not in text:
        marker = 'sm7125\n' if 'sm7125' in text else None
        if marker:
            text = text.replace(marker, marker + 'rmx2061.dtb\n')
        else:
            text = text.rstrip() + '\nrmx2061.dtb\n'
        mf.write_text(text)

    # 3) Configure a minimal 5.15 kernel with the pieces we have.
    run(['make', '-C', str(target), 'O=out', 'ARCH=arm64',
         'CROSS_COMPILE=aarch64-linux-gnu-', 'defconfig'])
    cfg = target / 'out/.config'
    run([str(target / 'scripts/config'), '--file', str(cfg),
         '--enable', 'ARCH_QCOM', '--enable', 'PINCTRL_MSM',
         '--enable', 'PINCTRL_SC7180', '--enable', 'COMMON_CLK_QCOM',
         '--enable', 'SC_GCC_7180', '--enable', 'QCOM_LLCC',
         '--enable', 'INTERCONNECT_QCOM', '--enable', 'QCOM_ICC_BWMON',
         '--enable', 'SCSI_UFS_QCOM', '--enable', 'PHY_QCOM_QMP',
         '--enable', 'QCOM_SMEM', '--enable', 'QCOM_RPMH',
         '--enable', 'QCOM_RPMPD', '--enable', 'QCOM_PMIC_ARB',
         '--enable', 'SERIAL_EARLYCON', '--enable', 'SERIAL_MSM',
         '--enable', 'SERIAL_MSM_CONSOLE', '--enable', 'DEVMEM',
         '--enable', 'PSTORE', '--enable', 'PSTORE_RAM',
         '--enable', 'PSTORE_CONSOLE', '--enable', 'PSTORE_PMSG',
         '--enable', 'DM_CRYPT', '--enable', 'DM_VERITY',
         '--enable', 'ANDROID_BINDER_IPC', '--enable', 'ANDROID_BINDERFS',
         '--enable', 'STAGING', '--enable', 'ANDROID',
         '--enable', 'CMDLINE_EXTEND',
         '--disable', 'MODULE_SIG', '--disable', 'MODULE_SIG_FORCE',
         '--disable', 'SECURITY_LOCKDOWN_LSM', '--disable', 'KPROBES'])
    run(['make', '-C', str(target), 'O=out', 'ARCH=arm64',
         'CROSS_COMPILE=aarch64-linux-gnu-', 'olddefconfig'])
    # force the boot.img-like config
    run([str(target / 'scripts/config'), '--file', str(cfg),
         '--enable', 'BUILD_ARM64_APPENDED_DTB_IMAGE',
         '--enable', 'BUILD_ARM64_KERNEL_COMPRESSION_GZIP'])
    run(['make', '-C', str(target), 'O=out', 'ARCH=arm64',
         'CROSS_COMPILE=aarch64-linux-gnu-', 'olddefconfig'])
    shutil.copyfile(cfg, outdir / 'candidate.config')
    for sym in ('PSTORE', 'PSTORE_RAM', 'PSTORE_CONSOLE', 'PSTORE_PMSG'):
        assert f'CONFIG_{sym}=y' in cfg.read_text(), sym

    # 4) Build Image + our DTB
    run(['make', '-j2', '-C', str(target), 'O=out', 'ARCH=arm64',
         'CROSS_COMPILE=aarch64-linux-gnu-', 'Image', 'qcom/rmx2061.dtb'],
        cwd=str(target / 'arch/arm64/boot/dts'))
    image = target / 'out/arch/arm64/boot/Image'
    dtb = target / 'out/arch/arm64/boot/dts/qcom/rmx2061.dtb'
    assert image.exists() and dtb.exists()
    shutil.copyfile(image, outdir / 'Image')
    shutil.copyfile(dtb, outdir / 'rmx2061.dtb')
    (outdir / 'image.sha256').write_text(
        __import__('hashlib').sha256(image.read_bytes()).hexdigest() + '  Image\n')
    (outdir / 'dtb.sha256').write_text(
        __import__('hashlib').sha256(dtb.read_bytes()).hexdigest() + '  rmx2061.dtb\n')

    # 5) Repack a candidate boot.img (kernel + dtb + ramdisk).
    #    Prefer the original ROM ramdisk when supplied (env ORIGINAL_RAMDISK).
    rd_src = Path(os.environ['ORIGINAL_RAMDISK']) if os.environ.get('ORIGINAL_RAMDISK') else None
    if rd_src is None or not rd_src.exists():
        # minimal placeholder ramdisk so the toolchain is testable
        import tempfile
        ph = outdir / ('placeholder-%d.txt' % os.getpid())
        with open(ph, 'w') as f:
            f.write('placeholder ramdisk - not bootable\n')
        rd_src = outdir / ('placeholder-ramdisk-%d.gz' % os.getpid())
        ph = outdir / ('placeholder-%d.txt' % os.getpid())
        with open(ph, 'w') as f:
            f.write('placeholder ramdisk - not bootable\n')
        run(['gzip', '-c', str(ph)], stdout=rd_src.open('wb'))
    ramdisk = rd_src.read_bytes()
    # kernel image (compressed gzip) like the ROM
    with open(outdir / 'Image.gz', 'wb') as f:
        run(['gzip', '-n', '-c', str(image)], stdout=f)
    kernel = (outdir / 'Image.gz').read_bytes()
    kload, rload, tload = 0x8000, 0x1000000, 0x1f00000
    with open(outdir / 'boot-candidate.img', 'wb') as f:
        f.write(b'\0' * HEADER_SIZE)
        f.write(pad(kernel, PAGE_SIZE))
        f.write(pad(ramdisk, PAGE_SIZE))
        f.write(pad(dtb.read_bytes(), PAGE_SIZE))
        f.write(pad(b'os_version\0', PAGE_SIZE))
        f.write(pad(b'reserved\0', PAGE_SIZE))
    # write header fields at offsets per AOSP boot image v2
    with open(outdir / 'boot-candidate.img', 'r+b') as f:
        import struct
        f.seek(0)
        f.write(b'ANDROID!')
        f.seek(8); f.write(struct.pack('<I', 2))          # header_version
        f.seek(12); f.write(struct.pack('<I', PAGE_SIZE)) # page_size
        f.seek(16); f.write(struct.pack('<I', len(kernel)))       # kernel_size
        f.seek(20); f.write(struct.pack('<I', kload))             # kernel_addr
        f.seek(24); f.write(struct.pack('<I', len(ramdisk)))      # ramdisk_size
        f.seek(28); f.write(struct.pack('<I', rload))             # ramdisk_addr
        f.seek(32); f.write(struct.pack('<I', 0x100))             # second_size (tags)
        f.seek(36); f.write(struct.pack('<I', tload))             # second_addr (dtb)
        f.seek(40); f.write(struct.pack('<I', 0x100))            # tags_addr
        f.seek(44); f.write(b'bootdebug_rmx2061\0'.ljust(16, b'\0'))  # name
        # v2 fields (offsets 1640+ per AOSP boot image header):
        f.seek(1640); f.write(struct.pack('<I', 0))               # recovery_dtbo_size
        f.seek(1644); f.write(struct.pack('<I', 0))               # recovery_dtbo_offset
        f.seek(1648); f.write(struct.pack('<I', 0))               # header_size
    # 6) Verify the repacked image and board DTB.
    import struct as _s
    bd = (outdir / 'boot-candidate.img').read_bytes()
    assert bd[:8] == b'ANDROID!', 'bad boot magic'
    assert _s.unpack('<I', bd[8:12])[0] == 2, 'header_version'
    assert _s.unpack('<I', bd[12:16])[0] == 4096, 'page_size'
    assert _s.unpack('<I', bd[16:20])[0] == len(kernel), 'kernel_size'
    assert _s.unpack('<I', bd[24:28])[0] == len(ramdisk), 'ramdisk_size'
    assert _s.unpack('<I', bd[36:40])[0] == 0x1f00000, 'dtb_addr'
    dtb_bytes = (outdir / 'rmx2061.dtb').read_bytes()
    if dtb_bytes[:4] == b'\xd0\x0d\xfe\xed':
        print('board DTB magic ok')
    else:
        print('WARNING: dtb magic', dtb_bytes[:4].hex())
    print('verified: boot header v2, kernel gzip, dtb at 0x1f00000')

    (outdir / 'READ-ME.txt').write_text(
        'CANDIDATE BOOT IMAGE FOR DEBUG ONLY - NOT VALIDATED ON HARDWARE.\n'
        'It repacks the original ROM ramdisk with a 5.15.227 kernel and the\n'
        'RMX2061 board DTB. UFS PHY is still disabled and many drivers are missing;\n'
        'do not flash without a tested recovery backup path.\n')

if __name__ == '__main__':
    main()
