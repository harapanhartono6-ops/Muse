#!/usr/bin/env bash
# Source compilation only. Produces no Image, Android boot image or flash package.
set -euo pipefail

if [[ $# != 3 ]]; then
  printf 'Usage: %s UPSTREAM_CHECKOUT PORT_KIT EVIDENCE_DIRECTORY\n' "$0" >&2
  exit 2
fi
TARGET="$(realpath "$1")"
PORT_KIT="$(realpath "$2")"
mkdir -p "$3"
EVIDENCE="$(realpath "$3")"
TARGET_COMMIT=9bdc23a21e3dd189f7352bc41f3c7f225a21ec07
PATCH="$PORT_KIT/porting/rmx2061/upstream-backports/0001-arm64-dts-qcom-add-sm7125.patch"

printf '%s\n' \
  'SOURCE PROBE ONLY. NOT AN RMX2061 KERNEL BUILD OR BOOT TEST.' \
  'The DTS contains SoC data, not an RMX2061 board or validated memory layout.' \
  'Reserved-memory placeholders in the test DTS come from sc7180-idp and are not RMX2061 values.' \
  'Only selected driver objects and a disposable SoC DTB are compiled.' \
  'A matching LLCC table does not establish register, binding or client ABI compatibility.' \
  > "$EVIDENCE/READ-ME.txt"
test "$(git -C "$TARGET" rev-parse HEAD)" = "$TARGET_COMMIT"
test "$(make -s -C "$TARGET" kernelversion)" = 5.15.227
test -z "$(git -C "$TARGET" status --porcelain)"
printf '%s\n' "$TARGET_COMMIT" > "$EVIDENCE/target-source-commit.txt"
git -C "$PORT_KIT" rev-parse HEAD > "$EVIDENCE/port-kit-commit.txt"
aarch64-linux-gnu-gcc --version > "$EVIDENCE/compiler.txt"
sha256sum "$PATCH" > "$EVIDENCE/backport.sha256"
git -C "$PORT_KIT" show HEAD:drivers/soc/qcom/llcc-atoll.c \
  > "$EVIDENCE/vendor-llcc-atoll.c"

# Compare the named fields rather than assuming the different C layouts match.
python3 - "$TARGET" "$EVIDENCE" <<'PY'
import json
from pathlib import Path
import re
import sys

target, evidence = map(Path, sys.argv[1:])
source = (target / 'drivers/soc/qcom/llcc-qcom.c').read_text()
header = (target / 'include/linux/soc/qcom/llcc-qcom.h').read_text()
vendor = (evidence / 'vendor-llcc-atoll.c').read_text()
ids = {k: int(v) for k, v in re.findall(r'^#define\s+(LLCC_\w+)\s+(\d+)\s*$', header, re.M)}
match = re.search(r'static const struct llcc_slice_config sc7180_data\[\]\s*=\s*\{(.*?)\n\};', source, re.S)
if not match:
    raise ValueError('Target SC7180 LLCC table not found')
rows = []
for row in re.findall(r'\{([^{}]+)\}', match.group(1)):
    values = [v.strip() for v in row.split(',') if v.strip()]
    rows.append([ids[v] if v in ids else int(v, 0) for v in values])
old_rows = [
    [int(v.strip(), 0) for v in row.split(',')]
    for row in re.findall(r'^\s*SCT_ENTRY\("[^\"]+",\s*([^\)]+)\)', vendor, re.M)
]
fields = ['usecase_id', 'slice_id', 'max_cap', 'priority', 'fixed_size',
          'bonus_ways', 'res_ways', 'cache_mode', 'probe_target_ways',
          'dis_cap_alloc', 'retain_on_pc', 'activate_on_init']
if not (len(rows) == len(old_rows) == 4 and all(len(r) == len(fields) for r in rows + old_rows)):
    raise ValueError('Unexpected LLCC table shape')
report = {
    'target_commit': '9bdc23a21e3dd189f7352bc41f3c7f225a21ec07',
    'vendor_table': 'atoll_data', 'upstream_table': 'sc7180_data',
    'all_shared_fields_match': rows == old_rows,
    'shared_fields': fields,
    'upstream_rows': [dict(zip(fields, row)) for row in rows],
    'vendor_rows': [dict(zip(fields, row)) for row in old_rows],
    'upstream_only_write_scid_en': 'Omitted in the SC7180 initializer; zero-initialized.',
    'scope': 'Table data only; no claim about register layout, device-tree bindings or client APIs.',
}
(evidence / 'llcc-table-comparison.json').write_text(json.dumps(report, indent=2) + '\n')
if rows != old_rows:
    raise ValueError('Vendor ATOLL and upstream SC7180 LLCC table mismatch')
print('LLCC: four slices match across all 12 shared numeric fields.')
PY

git -C "$TARGET" apply --check "$PATCH"
git -C "$TARGET" apply "$PATCH"
cat > "$TARGET/arch/arm64/boot/dts/qcom/sm7125-soc-compile-test.dts" <<'DTS'
// SPDX-License-Identifier: GPL-2.0
/dts-v1/;
#include "sm7125.dtsi"

/*
 * Placeholders only. sc7180.dtsi references these reserved-memory labels,
 * which real boards define. The addresses below are copied from the upstream
 * sc7180-idp board to make this SoC-only compile test resolve; they are NOT
 * RMX2061 memory reservations and must never be used for this phone.
 */
/ {
	model = "SM7125 SoC compile test - no device board";
	compatible = "qcom,sm7125";

	reserved-memory {
		atf_placeholder: memory@80b00000 {
			reg = <0x0 0x80b00000 0x0 0x100000>;
			no-map;
		};

		mpss_placeholder: memory@86000000 {
			reg = <0x0 0x86000000 0x0 0x8c00000>;
			no-map;
		};

		camera_placeholder: memory@8ec00000 {
			reg = <0x0 0x8ec00000 0x0 0x500000>;
			no-map;
		};

		venus_placeholder: memory@8f600000 {
			reg = <0x0 0x8f600000 0x0 0x500000>;
			no-map;
		};

		wlan_placeholder: memory@94100000 {
			reg = <0x0 0x94100000 0x0 0x200000>;
			no-map;
		};

		mba_placeholder: memory@94400000 {
			reg = <0x0 0x94400000 0x0 0x200000>;
			no-map;
		};
	};
};

/* Bind the SoC's phandles to the placeholders above. */
&remoteproc_mpss { memory-region = <&mpss_placeholder>; };
&venus { memory-region = <&venus_placeholder>; };
&wifi { memory-region = <&wlan_placeholder>; };
DTS
cp "$TARGET/arch/arm64/boot/dts/qcom/sm7125.dtsi" "$EVIDENCE/backported-sm7125.dtsi"
cp "$TARGET/arch/arm64/boot/dts/qcom/sm7125-soc-compile-test.dts" "$EVIDENCE/compile-test.dts"

make -C "$TARGET" O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- defconfig \
  2>&1 | tee "$EVIDENCE/configure.log"
"$TARGET/scripts/config" --file "$TARGET/out/.config" \
  --enable ARCH_QCOM --enable PINCTRL_MSM --enable PINCTRL_SC7180 \
  --enable COMMON_CLK_QCOM --enable SC_GCC_7180 --enable QCOM_LLCC
make -C "$TARGET" O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig \
  2>&1 | tee -a "$EVIDENCE/configure.log"
for symbol in PINCTRL_SC7180 SC_GCC_7180 QCOM_LLCC; do
  grep -qx "CONFIG_${symbol}=y" "$TARGET/out/.config"
done
cp "$TARGET/out/.config" "$EVIDENCE/source-probe.config"
make -j2 -C "$TARGET" O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
  drivers/pinctrl/qcom/pinctrl-sc7180.o drivers/clk/qcom/gcc-sc7180.o \
  drivers/soc/qcom/llcc-qcom.o qcom/sm7125-soc-compile-test.dtb \
  2>&1 | tee "$EVIDENCE/compile.log"

for object in drivers/pinctrl/qcom/pinctrl-sc7180.o drivers/clk/qcom/gcc-sc7180.o \
    drivers/soc/qcom/llcc-qcom.o; do
  test -s "$TARGET/out/$object"
  aarch64-linux-gnu-readelf -h "$TARGET/out/$object" >> "$EVIDENCE/object-headers.txt"
  sha256sum "$TARGET/out/$object" >> "$EVIDENCE/compiled-source.sha256"
done
DTB="$TARGET/out/arch/arm64/boot/dts/qcom/sm7125-soc-compile-test.dtb"
test -s "$DTB"
for cpu in 0 100 200 300 400 500 600 700; do
  test "$(fdtget -t s "$DTB" "/cpus/cpu@$cpu" compatible)" = qcom,kryo465
done
test "$(fdtget -t s "$DTB" / compatible)" = qcom,sm7125
sha256sum "$DTB" >> "$EVIDENCE/compiled-source.sha256"
dtc -I dtb -O dts "$DTB" > "$EVIDENCE/compiled-soc.dts" 2> "$EVIDENCE/decompile-warnings.txt"

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf '%s\n' \
    '## SM7125 source probe on exact Linux 5.15.227' \
    '' \
    '- Applied attributed upstream SM7125 SoC DTS backport.' \
    '- Compiled SC7180 pinctrl, GCC and LLCC ARM64 objects.' \
    '- Compiled disposable SoC DTS; all eight CPU compatibles are qcom,kryo465.' \
    '- Vendor ATOLL and upstream SC7180 LLCC tables match across 12 shared fields.' \
    '' \
    '**No RMX2061 board, complete kernel Image, Android boot image or boot test.**' \
    >> "$GITHUB_STEP_SUMMARY"
fi
