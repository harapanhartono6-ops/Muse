### AnyKernel3 Ramdisk Mod Script
## osm0sis @ xda-developers
## RMX2061 (Realme 6 Pro) - Muse 5.15 port candidate

properties() { '
kernel.string=RMX2061 Muse 5.15.227 port candidate - NOT validated
do.devicecheck=1
do.modules=0
do.systemless=1
do.cleanup=1
do.cleanuponabort=0
device.name1=RMX2061
device.name2=RMX2061L1
device.name3=
device.name4=
device.name5=
supported.versions=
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
# Realme 6 Pro is non-A/B; both aliases point to the same boot block.
BLOCK=/dev/block/by-name/boot;
IS_SLOT_DEVICE=0;
RAMDISK_COMPRESSION=auto;
PATCH_VBMETA_FLAG=auto;

# import functions/variables and setup patching - see for reference (DO NOT REMOVE)
. tools/ak3-core.sh;

# boot install
# Reuses the current boot partition's ramdisk (Muse 4.14) and swaps kernel+DTB.
dump_boot;

write_boot;
## end boot install
