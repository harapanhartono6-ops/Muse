#!/system/bin/sh
# Collect a small runtime snapshot on RMX2061. Reads kernel/device information;
# writes only a private temporary directory and a new evidence TAR in Download.
# No network access, block-device reads/writes, flashing, mounts or reboot.
set -eu
umask 077

usage() {
    printf '%s\n' \
        'Usage: su -c "/system/bin/sh /path/to/muse-device-audit.sh"' \
        'Output: a new private folder under /sdcard/Download' \
        'Collects running config, selected board properties and partition symlinks.' \
        'No full getprop dump, serial numbers, dmesg, or raw partition images.'
}

case "${1:-}" in
    -h|--help) usage; exit 0 ;;
esac
if [ "$#" -ne 0 ]; then
    usage >&2
    exit 2
fi
if [ -d /system/bin ]; then
    PATH=/system/bin:/system/xbin:/vendor/bin
    export PATH
fi
if [ "$(id -u)" != 0 ]; then
    printf '%s\n' 'Root required. Run this script through su -c.' >&2
    exit 1
fi
if ! command -v getprop >/dev/null 2>&1; then
    printf '%s\n' 'Run on Android RMX2061; Android getprop is unavailable.' >&2
    exit 1
fi
muse_device=$(getprop ro.product.device)
if [ "$muse_device" != RMX2061 ]; then
    printf 'Expected RMX2061; received: %s\n' "$muse_device" >&2
    exit 1
fi
muse_output_dir=/sdcard/Download
if [ ! -d "$muse_output_dir" ]; then
    printf 'Output directory does not exist: %s\n' "$muse_output_dir" >&2
    exit 1
fi
muse_work=$(mktemp -d /data/local/tmp/rmx2061-runtime.XXXXXX)
muse_export_dir=
muse_keep_archive=false
cleanup() {
    rm -rf "$muse_work"
    if [ "$muse_keep_archive" != true ] && [ -n "$muse_export_dir" ]; then
        rm -rf "$muse_export_dir"
    fi
}
trap cleanup 0
trap 'exit 1' HUP INT TERM
muse_data="$muse_work/rmx2061-runtime"
mkdir -p "$muse_data/devicetree" "$muse_data/soc" "$muse_data/devinfo"

copy_evidence() {
    if [ -r "$1" ]; then
        if cp "$1" "$muse_data/$2" 2>> "$muse_data/read-errors.txt"; then
            printf 'OK: %s -> %s\n' "$1" "$2" >> "$muse_data/collection-status.txt"
        else
            rm -f "$muse_data/$2"
            printf 'READ FAILED: %s\n' "$1" >> "$muse_data/collection-status.txt"
        fi
    else
        printf 'UNAVAILABLE: %s\n' "$1" >> "$muse_data/collection-status.txt"
    fi
}

{
    printf 'Device: %s\n' "$muse_device"
    printf 'Collected at UTC: %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    uname -a
    id
    for muse_prop in \
        ro.product.device ro.build.fingerprint ro.vendor.build.fingerprint \
        ro.build.version.release ro.build.version.sdk ro.build.ab_update \
        ro.boot.slot_suffix ro.boot.bootloader ro.boot.verifiedbootstate \
        ro.boot.vbmeta.device_state; do
        printf '%s=%s\n' "$muse_prop" "$(getprop "$muse_prop")"
    done
} > "$muse_data/runtime.txt"

# Keep the original compressed config. The analysis host can decompress it;
# no gzip, Python or extra package is needed on the phone.
copy_evidence /proc/config.gz running-kernel.config.gz

muse_dt=/sys/firmware/devicetree/base
if [ ! -d "$muse_dt" ]; then
    muse_dt=/proc/device-tree
fi
# Do not copy the whole DT or chosen/bootargs; those can contain unique IDs.
for muse_prop in model compatible qcom,msm-id qcom,board-id qcom,pmic-id; do
    copy_evidence "$muse_dt/$muse_prop" "devicetree/$muse_prop"
done
for muse_prop in family machine soc_id revision; do
    copy_evidence "/sys/devices/soc0/$muse_prop" "soc/$muse_prop"
done
for muse_prop in lcd tp; do
    copy_evidence "/proc/devinfo/$muse_prop" "devinfo/$muse_prop"
done

# Record link targets only. Never open a partition block device.
: > "$muse_data/boot-partition-links.txt"
for muse_link_dir in /dev/block/by-name /dev/block/bootdevice/by-name \
    /dev/block/platform/*/by-name; do
    [ -d "$muse_link_dir" ] || continue
    for muse_part in boot boot_a boot_b recovery recovery_a recovery_b \
        dtbo dtbo_a dtbo_b vbmeta vbmeta_a vbmeta_b; do
        muse_link="$muse_link_dir/$muse_part"
        if [ -L "$muse_link" ]; then
            ls -l "$muse_link" >> "$muse_data/boot-partition-links.txt" \
                2>> "$muse_data/read-errors.txt" || :
        fi
    done
done

: > "$muse_data/input-device-names.txt"
for muse_name in /sys/class/input/input*/name; do
    [ -r "$muse_name" ] || continue
    printf '%s: ' "$muse_name" >> "$muse_data/input-device-names.txt"
    tr '\000' ' ' < "$muse_name" >> "$muse_data/input-device-names.txt"
    printf '\n' >> "$muse_data/input-device-names.txt"
done

printf '%s\n' \
    'Runtime evidence from the running phone; not a boot image or flashable package.' \
    'running-kernel.config.gz is the original /proc/config.gz, if available.' \
    'Devicetree property files are binary (NUL-separated strings or big-endian cells).' \
    'Missing paths are recorded in collection-status.txt; absence is not hardware detection.' \
    'No partition contents, full DT, all-properties dump, serial numbers or logs collected.' \
    'Opening OrangeFox was reported by the user; restoring a backup has not been verified.' \
    > "$muse_data/READ-ME.txt"

tar -cf "$muse_work/evidence.tar" -C "$muse_work" rmx2061-runtime
test -s "$muse_work/evidence.tar"
# mktemp creates this unpredictable, private directory atomically; no existing
# output entry (regular file, symlink, FIFO or device) can be overwritten.
muse_export_dir=$(mktemp -d "$muse_output_dir/rmx2061-runtime.XXXXXXXX")
muse_archive="$muse_export_dir/evidence.tar"
cat "$muse_work/evidence.tar" > "$muse_archive"
test -s "$muse_archive"
muse_keep_archive=true
printf 'Evidence saved: %s\n' "$muse_archive"
if [ -f "$muse_data/running-kernel.config.gz" ]; then
    printf '%s\n' 'Running kernel config collected. Attach the TAR for analysis.'
else
    printf '%s\n' 'Kernel config unavailable; other evidence was saved. Attach the TAR for analysis.'
fi
