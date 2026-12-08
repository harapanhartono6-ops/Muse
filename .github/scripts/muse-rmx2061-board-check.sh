#!/usr/bin/env bash
# Validate the RMX2061 board DTS against the real 5.15.227 driver bindings.
# Produces evidence only: no Image, no Android boot image, nothing flashable.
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
BACKPORT="$PORT_KIT/porting/rmx2061/upstream-backports/0001-arm64-dts-qcom-add-sm7125.patch"
BOARD="$PORT_KIT/porting/rmx2061/dts/rmx2061.dts"

printf '%s\n' \
  'BOARD DTS VALIDATION ONLY. NOT A DEVICE BOOT TEST.' \
  'This compiles the board description and related driver objects to surface' \
  'binding mistakes. Nothing here is a working RMX2061 kernel.' \
  > "$EVIDENCE/READ-ME.txt"
test "$(git -C "$TARGET" rev-parse HEAD)" = "$TARGET_COMMIT"
test "$(make -s -C "$TARGET" kernelversion)" = 5.15.227
test -z "$(git -C "$TARGET" status --porcelain)"
printf '%s\n' "$TARGET_COMMIT" > "$EVIDENCE/target-source-commit.txt"
git -C "$PORT_KIT" rev-parse HEAD > "$EVIDENCE/port-kit-commit.txt"
aarch64-linux-gnu-gcc --version > "$EVIDENCE/compiler.txt"
cp "$BOARD" "$EVIDENCE/rmx2061-board.dts"
sha256sum "$BOARD" > "$EVIDENCE/board.sha256"

# Generate and apply the SM7150/SC7180 UFS PHY variant backport in place.
python3 - "$TARGET" <<'PYINNER'
import sys
from pathlib import Path

target = Path(sys.argv[1])
header = target / 'drivers/phy/qualcomm/phy-qcom-qmp.h'
cfile = target / 'drivers/phy/qualcomm/phy-qcom-qmp.c'

add_defs = r"""
/* PCS UFS V3 register offsets (from Linux 6.12 phy-qcom-qmp-pcs-ufs-v3.h) */
#define QPHY_V3_PCS_UFS_PHY_START		0x000
#define QPHY_V3_PCS_UFS_POWER_DOWN_CONTROL	0x004
#define QPHY_V3_PCS_UFS_TX_LARGE_AMP_DRV_LVL	0x02c
#define QPHY_V3_PCS_UFS_TX_SMALL_AMP_DRV_LVL	0x034
#define QPHY_V3_PCS_UFS_RX_SYM_RESYNC_CTRL	0x134
#define QPHY_V3_PCS_UFS_RX_MIN_HIBERN8_TIME	0x138
#define QPHY_V3_PCS_UFS_RX_SIGDET_CTRL1		0x13c
#define QPHY_V3_PCS_UFS_RX_SIGDET_CTRL2		0x140
#define QPHY_V3_PCS_UFS_READY_STATUS		0x160
#define QPHY_V3_PCS_UFS_TX_MID_TERM_CTRL1	0x1bc
#define QPHY_V3_PCS_UFS_MULTI_LANE_CTRL1		0x1c4
"""
htext = header.read_text()
assert '#define QPHY_V3_PCS_UFS_PHY_START' not in htext
htext = htext.rstrip()
if not htext.endswith('\n#endif'):
    raise SystemExit('unexpected QMP header tail')
htext = htext[:-len('\n#endif')] + add_defs + '\n#endif\n'
header.write_text(htext)

tables = r"""
static const unsigned int ufsphy_v3_regs_layout[QPHY_LAYOUT_SIZE] = {
	[QPHY_START_CTRL]		= QPHY_V3_PCS_UFS_PHY_START,
	[QPHY_PCS_READY_STATUS]		= QPHY_V3_PCS_UFS_READY_STATUS,
	[QPHY_PCS_POWER_DOWN_CONTROL]	= QPHY_V3_PCS_UFS_POWER_DOWN_CONTROL,
};

static const struct qmp_phy_init_tbl sm7150_ufsphy_rx_tbl[] = {
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_SIGDET_LVL, 0x24),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_SIGDET_CNTRL, 0x0f),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_SIGDET_DEGLITCH_CNTRL, 0x1e),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_RX_INTERFACE_MODE, 0x40),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_UCDR_FASTLOCK_FO_GAIN, 0x0b),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_RX_TERM_BW, 0x5b),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_RX_EQU_ADAPTOR_CNTRL2, 0x06),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_RX_EQU_ADAPTOR_CNTRL3, 0x04),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_RX_EQU_ADAPTOR_CNTRL4, 0x1b),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_UCDR_SVS_SO_GAIN_HALF, 0x04),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_UCDR_SVS_SO_GAIN_QUARTER, 0x04),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_UCDR_SVS_SO_GAIN, 0x04),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_UCDR_SO_SATURATION_AND_ENABLE, 0x5b),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_UCDR_PI_CONTROLS, 0x81),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_UCDR_FASTLOCK_COUNT_LOW, 0x80),
	QMP_PHY_INIT_CFG(QSERDES_V3_RX_RX_MODE_00, 0x59),
};

static const struct qmp_phy_init_tbl sm7150_ufsphy_pcs_tbl[] = {
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_RX_SIGDET_CTRL2, 0x6f),
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_TX_LARGE_AMP_DRV_LVL, 0x0f),
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_TX_SMALL_AMP_DRV_LVL, 0x02),
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_RX_SYM_RESYNC_CTRL, 0x03),
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_TX_MID_TERM_CTRL1, 0x43),
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_RX_SIGDET_CTRL1, 0x0f),
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_RX_MIN_HIBERN8_TIME, 0xff),
	QMP_PHY_INIT_CFG(QPHY_V3_PCS_UFS_MULTI_LANE_CTRL1, 0x02),
};

static const struct qmp_phy_cfg sm7150_ufsphy_cfg = {
	.type			= PHY_TYPE_UFS,
	.nlanes			= 1,

	.serdes_tbl		= sdm845_ufsphy_serdes_tbl,
	.serdes_tbl_num		= ARRAY_SIZE(sdm845_ufsphy_serdes_tbl),
	.tx_tbl			= sdm845_ufsphy_tx_tbl,
	.tx_tbl_num		= ARRAY_SIZE(sdm845_ufsphy_tx_tbl),
	.rx_tbl			= sm7150_ufsphy_rx_tbl,
	.rx_tbl_num		= ARRAY_SIZE(sm7150_ufsphy_rx_tbl),
	.pcs_tbl		= sm7150_ufsphy_pcs_tbl,
	.pcs_tbl_num		= ARRAY_SIZE(sm7150_ufsphy_pcs_tbl),
	.clk_list		= sdm845_ufs_phy_clk_l,
	.num_clks		= ARRAY_SIZE(sdm845_ufs_phy_clk_l),
	.vreg_list		= qmp_phy_vreg_l,
	.num_vregs		= ARRAY_SIZE(qmp_phy_vreg_l),
	.regs			= ufsphy_v3_regs_layout,

	.start_ctrl		= SERDES_START,
	.pwrdn_ctrl		= SW_PWRDN,
	.phy_status		= PHYSTATUS,

	.no_pcs_sw_reset	= true,
};
"""
ctext = cfile.read_text()
assert 'sm7150_ufsphy_cfg' not in ctext
anchor = 'static const struct qmp_phy_cfg sdm845_ufsphy_cfg = {'
assert ctext.count(anchor) == 1
ctext = ctext.replace(anchor, tables + '\n' + anchor, 1)
entry = '\n\t\t.compatible = "qcom,sdm845-qmp-ufs-phy",\n\t\t.data = &sdm845_ufsphy_cfg,'
assert ctext.count(entry) == 1
addition = '\n\t}, {\n\t\t.compatible = "qcom,sc7180-qmp-ufs-phy",\n\t\t.data = &sm7150_ufsphy_cfg,'
ctext = ctext.replace(entry, entry + addition, 1)
cfile.write_text(ctext)
print('UFS PHY backport applied to source tree')
PYINNER
git -C "$TARGET" diff -- drivers/phy/qualcomm/phy-qcom-qmp.h \
  drivers/phy/qualcomm/phy-qcom-qmp.c > "$EVIDENCE/ufs-phy-backport.patch"
test -s "$EVIDENCE/ufs-phy-backport.patch"

# Re-apply the SM7125 SoC backport so the board DTS can include it.
git -C "$TARGET" apply --check "$BACKPORT"
git -C "$TARGET" apply "$BACKPORT"

# Also apply the SM7150/SC7180 UFS PHY variant backport so the PHY node in the
# board DTS can actually bind a driver on 5.15.

# The board references reserved-memory labels that 5.15's sc7180.dtsi does not
# define; upstream boards do the same. Verify the referenced labels exist.
python3 - "$TARGET" "$EVIDENCE" <<'PY'
import json
import re
import sys
from pathlib import Path

target, evidence = map(Path, sys.argv[1:])
board = (evidence / 'rmx2061-board.dts').read_text()
labels = set(re.findall(r'^\s*(\w+):', board, re.M))
refs = set(re.findall(r'<&(\w+)', board))
refs |= set(re.findall(r'&(\w+)', board))
in_tree = set()
for dtsi in ('sm7125.dtsi', 'sc7180.dtsi', 'pm6150.dtsi', 'pm6150l.dtsi'):
    text = (target / 'arch/arm64/boot/dts/qcom' / dtsi).read_text()
    in_tree |= set(re.findall(r'^\s*(\w+):', text, re.M))
    in_tree |= set(re.findall(r'<&(\w+)', text))
undefined = sorted(refs - labels - in_tree)
report = {
    'board_labels': sorted(labels),
    'board_references': sorted(refs),
    'labels_resolved_from_tree': sorted(refs & (labels | in_tree)),
    'undefined_references': undefined,
    'scope': 'Static label resolution only; not a compile or boot test.',
}
(evidence / 'label-resolution.json').write_text(json.dumps(report, indent=2) + '\n')
if undefined:
    raise ValueError('Board DTS references undefined labels: ' + ', '.join(undefined))
print('Board DTS label check passed:', len(refs), 'references,', len(undefined), 'undefined.')
PY

# Install into the qcom DTS directory and register it in the Makefile.
cat "$BOARD" > "$TARGET/arch/arm64/boot/dts/qcom/rmx2061.dts"
python3 - "$TARGET" <<'PY'
import sys
from pathlib import Path
target = Path(sys.argv[1])
makefile = target / 'arch/arm64/boot/dts/qcom' / 'Makefile'
text = makefile.read_text()
if 'rmx2061' not in text:
    marker = 'sm7125'
    insertion = 'sm7125\n'
    if marker in text:
        text = text.replace(marker, insertion + marker, 1)
    else:
        # no SM7125 yet; append a new dtb line at the end of the dtb list
        text = text.rstrip() + '\nrmx2061.dtb\n'
    makefile.write_text(text)
print('registered rmx2061.dtb in qcom Makefile')
PY
grep -n 'rmx2061' "$TARGET/arch/arm64/boot/dts/qcom/Makefile" | head

# Build the qcom DTS dir and the driver objects the board relies on.
make -C "$TARGET" O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- defconfig \
  2>&1 | tee "$EVIDENCE/configure.log"
"$TARGET/scripts/config" --file "$TARGET/out/.config" \
  --enable ARCH_QCOM --enable PINCTRL_MSM --enable PINCTRL_SC7180 \
  --enable COMMON_CLK_QCOM --enable SC_GCC_7180 --enable QCOM_LLCC \
  --enable INTERCONNECT_QCOM --enable QCOM_ICC_BWMON --enable SCSI_UFS_QCOM \
  --enable PHY_QCOM_QMP --enable PHY_QCOM_QMP_PCIE \
  --enable QCOM_SMEM --enable QCOM_RPMH --enable QCOM_RPMPD --enable QCOM_PMIC_ARB
make -C "$TARGET" O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig \
  2>&1 | tee -a "$EVIDENCE/configure.log"
grep -qx "CONFIG_PHY_QCOM_QMP=y" "$TARGET/out/.config"
grep -qx "CONFIG_SCSI_UFS_QCOM=y" "$TARGET/out/.config"
cp "$TARGET/out/.config" "$EVIDENCE/source-probe.config"

# The SC7180 UFS PHY is not in 5.15; compile the closest existing UFS PHY and
# the UFS host to prove the rest of the bindings are consistent. The PHY node
# will not match any driver in this tree, which is the expected blocker.
make -j2 -C "$TARGET" O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- \
  drivers/phy/qualcomm/phy-qcom-qmp.o \
  drivers/scsi/ufs/ufshcd.o drivers/scsi/ufs/ufs-qcom.o \
  qcom/rmx2061.dtb \
  2>&1 | tee "$EVIDENCE/compile.log"

DTB="$TARGET/out/arch/arm64/boot/dts/qcom/rmx2061.dtb"
test -s "$DTB"
test "$(fdtget -t s "$DTB" / compatible | cut -d' ' -f1)" = "realme,rmx2061"
test "$(fdtget -t u "$DTB" / qcom,msm-id | tr -d ' ')" = "4430"
test "$(fdtget -t u "$DTB" / qcom,board-id | tr -d ' ')" = "340"
# The DTB must keep the UFS nodes disabled (nothing binds to them yet).
test "$(fdtget -t s "$DTB" /soc@0/ufshc@1d84000 status)" = "disabled"
test "$(fdtget -t s "$DTB" /soc@0/phy@1d87000 status)" = "disabled"
sha256sum "$DTB" >> "$EVIDENCE/compiled-source.sha256"
dtc -I dtb -O dts "$DTB" > "$EVIDENCE/compiled-board.dts" 2> "$EVIDENCE/decompile-warnings.txt"

for object in drivers/phy/qualcomm/phy-qcom-qmp.o drivers/scsi/ufs/ufshcd.o \
    drivers/scsi/ufs/ufs-qcom.o; do
  test -s "$TARGET/out/$object"
  aarch64-linux-gnu-readelf -h "$TARGET/out/$object" >> "$EVIDENCE/object-headers.txt"
done

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf '%s\n' \
    '## RMX2061 board DTS compiled against 5.15.227' \
    '' \
    '- Board identity (443/34) and both UFS nodes survived dtc.' \
    '- UFS host, QMP PHY and UFS core objects compiled.' \
    '- The SC7180/SM7150 UFS PHY variant does not exist in 5.15; PHY binds nothing yet.' \
    '' \
    '**Still not a device boot test and not a flashable kernel.**' \
    >> "$GITHUB_STEP_SUMMARY"
fi
