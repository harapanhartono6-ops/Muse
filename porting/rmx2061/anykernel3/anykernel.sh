### AnyKernel3 Ramdisk Mod Script
## RMX2061 (Realme 6 Pro) - Muse 5.15 port candidate
## Based on osm0sis @ xda-developers; follows the Muse kernel package layout.

properties() { '
kernel.string=RMX2061 Muse 5.15.227 port candidate - NOT validated
do.devicecheck=1
do.modules=0
do.systemless=1
do.cleanup=1
do.cleanuponabort=0

# Supported devices (same set as the Muse kernel package)
device.name1=RMX2061
device.name2=RMX2170
device.name3=atoll
device.name4=reatoll
device.name5=realme6pro
device.name6=realme7pro
device.name7=rmx2061
device.name8=rmx2170

# Supported Android versions
supported.versions=12-17
supported.patchlevels=
supported.vendorpatchlevels=
'; } # end properties


### AnyKernel install
## boot files attributes
boot_attributes() {
  set_perm_recursive 0 0 755 644 $RAMDISK/*;
  set_perm_recursive 0 0 750 750 $RAMDISK/init* $RAMDISK/sbin;
} # end attributes


# boot shell variables
# Realme 6 Pro (RMX2061, atoll) is a non-A/B device.
BLOCK=/dev/block/bootdevice/by-name/boot;
IS_SLOT_DEVICE=0;
RAMDISK_COMPRESSION=auto;
PATCH_VBMETA_FLAG=auto;

# import functions/variables and setup patching - see for reference (DO NOT REMOVE)
. tools/ak3-core.sh;

# boot install
# Keeps the active boot ramdisk and swaps in our kernel plus appended DTB.
dump_boot; # use split_boot to skip ramdisk unpack, e.g. for devices with init_boot ramdisk

# Drop the vendor DTB stored in the boot image. Kernel 5.15 rejects the
# overlapping reserved-memory regions in that older DTB, and our appended DTB
# is used instead. The dtbo partition is left untouched.
rm -f $SPLITIMG/kernel_dtb $SPLITIMG/dtb;

write_boot;
ui_print " " "  >> RMX2061 5.15 port candidate booted." " ";
## end boot install
