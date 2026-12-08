#!/usr/bin/env bash
# Read-only source inventory. Never run build.sh or third-party setup hooks here.
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
OUT="$ROOT/out/port-audit"
mkdir -p "$OUT"

{
  printf '%s\n' 'MUSE RMX2061 PORT INVENTORY - NOT A BOOT TEST'
  printf 'UTC: '; date -u +'%Y-%m-%dT%H:%M:%SZ'
  printf 'Source commit: '; git rev-parse HEAD
  printf 'Source branch: '; git symbolic-ref --short -q HEAD || true
  printf '\nKernel version declared by source:\n'
  rg -n '^(VERSION|PATCHLEVEL|SUBLEVEL|EXTRAVERSION|NAME)[[:space:]]*=' Makefile
  printf '\nCompiler expectations in existing build script:\n'
  if [[ -f build.sh ]]; then
    rg -n 'clang|CROSS_COMPILE|defconfig|Image|ANYKERNEL|LLVM|KSU|SUSFS' build.sh || true
  fi
  printf '\nHardware and userspace coupling in atoll_defconfig:\n'
  if [[ -f arch/arm64/configs/atoll_defconfig ]]; then
    rg -n '^CONFIG_(LOCALVERSION|ARCH_QCOM|ARCH_ATOLL|MODULES|MODVERSIONS|QCOM_KGSL|ION|DRM|SCSI_UFS|MMC|PSTORE|ANDROID_BINDER|BUILD_ARM64|KSU|SUSFS)' \
      arch/arm64/configs/atoll_defconfig || true
  fi
  printf '\nCandidate device trees (name matches are NOT proof of board compatibility):\n'
  rg --files arch/arm64/boot/dts | rg -i 'atoll|rmx206|sm7125|sm6150|19721' || true
  printf '\nVendor subsystem locations:\n'
  for path in drivers/gpu/msm drivers/gpu/drm/msm drivers/staging/qca-wifi-host-cmn \
      drivers/staging/qcacld-3.0 drivers/input/touchscreen techpack/display \
      techpack/camera techpack/audio drivers/power/supply; do
    if [[ -d "$path" ]]; then
      printf 'PRESENT %s\n' "$path"
    else
      printf 'ABSENT %s\n' "$path"
    fi
  done
  printf '\nDeclared configuration / DT identifiers for device family:\n'
  rg -n -i 'rmx206[0-9]|realme.?6.?pro|19721|sm7125' \
    arch/arm64/boot/dts arch/arm64/configs \
    -g '*Makefile*' -g '*Kconfig*' -g '*.dts' -g '*.dtsi' -g '*defconfig' || true
} > "$OUT/source-inventory.txt"

for file in Makefile build.sh .github/workflows/kernel.yml \
    arch/arm64/configs/atoll_defconfig arch/arm64/configs/vendor/atoll_defconfig \
    arch/arm64/configs/vendor/atoll-perf_defconfig; do
  if [[ -f "$file" ]]; then
    target="$OUT/source/$file"
    mkdir -p "$(dirname "$target")"
    cp "$file" "$target"
  fi
done

printf '%s\n' \
  'Source inventory only. No compilation, source migration, boot-image generation or flashing.' \
  'Vendor/HAL compatibility cannot be established from this inventory alone.' \
  > "$OUT/READ-ME.txt"

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf '%s\n' \
    '## RMX2061 source inventory collected' \
    'Inspect the muse-source-audit artifact for configuration and vendor dependencies.' \
    '**This is not a 5.15 port and no flashable package was created.**' \
    >> "$GITHUB_STEP_SUMMARY"
fi
printf 'Inventory ready: %s\n' "$OUT"
