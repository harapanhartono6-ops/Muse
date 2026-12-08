#!/usr/bin/env python3
"""Compare saved Kconfig files without treating symbol retention as device support."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re


SELECTED = (
    'CONFIG_ARCH_ATOLL', 'CONFIG_QCOM_KGSL', 'CONFIG_ION',
    'CONFIG_ANDROID_BINDER_IPC', 'CONFIG_MODULES', 'CONFIG_MODVERSIONS',
    'CONFIG_SCSI_UFS_QCOM', 'CONFIG_BUILD_ARM64_APPENDED_DTB_IMAGE',
    'CONFIG_PINCTRL_ATOLL', 'CONFIG_PINCTRL_SC7180', 'CONFIG_SM_GCC_ATOLL',
    'CONFIG_SC_GCC_7180', 'CONFIG_QCOM_ATOLL_LLCC', 'CONFIG_QCOM_LLCC',
)


def read_config(path):
    settings = {}
    for line in Path(path).read_text().splitlines():
        active = re.fullmatch(r'(CONFIG_[A-Za-z0-9_]+)=(.*)', line)
        disabled = re.fullmatch(r'# (CONFIG_[A-Za-z0-9_]+) is not set', line)
        if active:
            key, value = active.groups()
        elif disabled:
            key, value = disabled.group(1), 'n'
        else:
            continue
        if key in settings:
            raise ValueError(f'{path}: duplicate symbol {key}')
        settings[key] = value
    if not settings:
        raise ValueError(f'{path}: no Kconfig settings')
    return settings


def compare(original, resolved):
    requested = {k: v for k, v in original.items() if v != 'n'}
    return {
        'missing_settings': {k: v for k, v in requested.items() if k not in resolved},
        'changed_settings': {
            k: {'original': v, 'target': resolved[k]}
            for k, v in requested.items() if k in resolved and resolved[k] != v
        },
        'selected_hardware_settings': {
            k: {'original': original.get(k), 'target': resolved.get(k)} for k in SELECTED
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', required=True, type=Path)
    parser.add_argument('--resolved', required=True, type=Path)
    parser.add_argument('--label', required=True, choices=('ROM HyperFusionX', 'Running Muse'))
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    report = compare(read_config(args.original), read_config(args.resolved))
    report.update({
        'target': '5.15.227',
        'original_label': args.label,
        'original_sha256': hashlib.sha256(args.original.read_bytes()).hexdigest(),
        'resolved_sha256': hashlib.sha256(args.resolved.read_bytes()).hexdigest(),
        'scope': 'Kconfig resolution only; not a port, driver test or boot test.',
    })
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'config-gap.json').write_text(json.dumps(report, indent=2) + '\n')
    (args.output / 'READ-ME.txt').write_text(
        'NOT A DEVICE PORT. These configs are evidence, not a build prescription.\n'
        'olddefconfig discards unknown symbols and resolves dependencies automatically.\n'
        'A retained symbol does not prove driver, device-tree or vendor ABI compatibility.\n')
    missing = len(report['missing_settings'])
    changed = len(report['changed_settings'])
    print(f'{args.label}: {missing} active settings absent; {changed} changed.')
    print(json.dumps(report['selected_hardware_settings'], indent=2))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
            summary.write(f'## {args.label} config compared with Linux 5.15.227\n\n')
            summary.write(f'{missing} originally active settings absent; {changed} changed.\n\n')
            summary.write('**A successful configuration check is not an RMX2061 port.**\n')


if __name__ == '__main__':
    main()
