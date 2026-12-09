#!/usr/bin/env bash
# Package the RMX2061 boot candidate with AnyKernel3.
# Usage: muse-package-anykernel.sh PORT_KIT EVIDENCE_DIR
# Inputs: $EVIDENCE/Image.gz and $EVIDENCE/rmx2061.dtb (from the boot build).
set -euo pipefail

if [[ $# != 2 ]]; then
  printf 'Usage: %s PORT_KIT EVIDENCE_DIRECTORY\n' "$0" >&2
  exit 2
fi
KIT="$(realpath "$1")"
mkdir -p "$2"
OUT="$(realpath "$2")"
ZIP="$OUT/RMX2061-5.15-port-candidate.zip"

test -s "$OUT/Image.gz"
test -s "$OUT/rmx2061.dtb"
printf '%s\n' \
  'CANDIDATE FLASHABLE ZIP - NOT VALIDATED ON HARDWARE.' \
  'Built for boot debugging only. Do not flash without a tested boot backup.' \
  > "$OUT/READ-ME-FLASHABLE.txt"

rm -rf "$OUT/ak3" && mkdir -p "$OUT/ak3"
cp -r "$KIT/porting/rmx2061/anykernel3/." "$OUT/ak3/"
# Kernel + appended DTB, named zImage-dtb on purpose: AnyKernel3 removes the
# vendor kernel_dtb from the active boot image when the name ends in -dtb, so
# only our overlap-free DTB is used. The vendor dtbo partition is not touched.
cat "$OUT/Image.gz" "$OUT/rmx2061.dtb" > "$OUT/ak3/zImage-dtb"
test -s "$OUT/ak3/zImage-dtb"
sha256sum "$OUT/ak3/zImage-dtb" > "$OUT/zImage-dtb.sha256"

# AnyKernel3 core tooling is fetched at packaging time from the upstream repo.
git clone --depth 1 https://github.com/osm0sis/AnyKernel3.git "$OUT/ak3-tools" \
  2>&1 | tail -1
cp -r "$OUT/ak3-tools/META-INF" "$OUT/ak3/"
cp -r "$OUT/ak3-tools/tools" "$OUT/ak3/"
cp "$OUT/ak3-tools/LICENSE" "$OUT/ak3/" 2>/dev/null || true

(
  cd "$OUT/ak3"
  zip -qr "$ZIP" META-INF tools zImage-dtb anykernel.sh banner LICENSE 2>/dev/null || \
  zip -qr "$ZIP" META-INF tools zImage-dtb anykernel.sh banner
)
test -s "$ZIP"
sha256sum "$ZIP" > "$OUT/RMX2061-5.15-port-candidate.sha256"
echo "packaged: $ZIP"
ls -la "$ZIP"
