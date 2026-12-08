# Port Linux 5.15.227 untuk RMX2061: status dan bukti

**Status: tahap pemeriksaan kompatibilitas. Kernel RMX2061 5.15.227 belum
terimplementasi, belum dibangun, dan belum diuji boot. Tidak ada paket flashable
untuk port ini.** Branch `port/rmx2061-5.15` masih berisi source perangkat 4.14
beserta alat penelitian port; nama branch tidak menyatakan versi source-nya.

## Temuan dari source dan ROM

Audit menggunakan sumber berikut:

- Source perangkat: `Muse-Kernel` commit
  `599deec45a1bde19f794dd2ddc0f8a58712838da`; versi di `Makefile` **4.14.357**.
- ROM yang diberikan pengguna:
  [Project Infinity X 4.2 RMX2061, 19 November 2026](https://mirror.tejas101k.workers.dev/0:/Project_Infinity-X-4.2-RMX2061-19.11.2026-GAPPS-OFFICIAL.zip).
  Nama file berasal dari pengguna; hasil inspeksi dicatat terpisah sebagai bukti.
- Target upstream: [Linux v5.15.227](https://github.com/gregkh/linux/tree/v5.15.227),
  commit `9bdc23a21e3dd189f7352bc41f3c7f225a21ec07`.
  Tag teranotasi `177256550d7e52179dfd0618227cf5d8c1b9d5b4` menunjuk commit
  tersebut. Workflow memeriksa commit dan `make kernelversion`.

Hasil pemeriksaan `boot.img` asli ROM:

| Bagian | Nilai yang terbaca |
| --- | --- |
| Ukuran ZIP | 2.476.460.729 byte |
| Ukuran `boot.img` | 67.108.864 byte |
| Kernel | `4.14.357-HyperFusionX-Zenith-KSUN` |
| Boot header / page size | v2 / 4096 byte |
| Kompresi kernel | gzip |
| Konfigurasi tertanam | Tersedia, 170.769 byte |
| GPU / buffer allocator | `CONFIG_QCOM_KGSL=y`, `CONFIG_ION=y` |
| Platform | `CONFIG_ARCH_ATOLL=y` |
| Module ABI | `CONFIG_MODULES=y`, `CONFIG_MODVERSIONS=y` |
| Binder | IPC dan binderfs aktif; `binder,hwbinder,vndbinder` |
| DTB pada boot v2 | Empat blob; ada ATOLL-AB (`qcom,msm-id = <443 0>`) dan SDMMAGPIE |
| SHA-256 boot asli | `6163e69a2ffd42dcc0e47c54abb009390c77de42c51db1124fbfe15706e98196` |

Checksum di atas dihitung dari mirror pengguna; bukan tanda tangan atau checksum
resmi yang diterbitkan pembuat ROM. ZIP CRC dan checksum ini membantu mendeteksi
perubahan isi saat inspeksi diulang, tetapi tidak membuktikan keaslian penerbit.
Config dari arsip ROM belum membuktikan config kernel Muse yang kini berjalan di
HP; data runtime pengguna dicatat terpisah di bawah.
Kumpulan DTB dalam image tidak mengungkap DTB/panel mana yang dipilih bootloader
pada unit pengguna.

Android 17 pada userspace tidak mengubah kernel perangkat menjadi GKI 5.15.
`Makefile` baru, `uname` yang diganti, atau hasil build ARM64 generik tidak
menyediakan driver dan ABI vendor yang diperlukan RMX2061.

## Data runtime dari HP pengguna

Pengguna melaporkan hasil perintah langsung dari terminal Android:

```text
uname -a:
Linux localhost 4.14.357-Muse-meta- #1 SMP PREEMPT Sat Nov 21 08:59:56 UTC 2026 aarch64 Android

getprop ro.product.device:
RMX2061

getprop ro.boot.slot_suffix:
(kosong)

su -c id:
uid=0(root) gid=0(root) groups=0(root) context=u:r:ksu:s0

getprop ro.build.ab_update:
false
```

Kernel yang berjalan adalah **Muse 4.14.357**, berbeda dari kernel HyperFusionX
dalam boot bawaan arsip ROM. Commit source dan config persis untuk build Muse
terpasang belum diketahui dari output ini. Angka hasil perbandingan config pada
bagian berikut tetap berasal dari boot HyperFusionX dalam arsip ROM.

Akses root dari terminal telah dikonfirmasi, dengan konteks SELinux KernelSU
`u:r:ksu:s0`. Properti `ro.build.ab_update=false`, bersama slot suffix kosong,
menunjukkan ROM melaporkan konfigurasi non-A/B. Nama dan target partisi boot masih
perlu dicatat dari symlink perangkat.

Pengguna memakai **OrangeFox** dan dapat masuk recovery tanpa PC. Ini mengonfirmasi
akses recovery; versi OrangeFox, keberadaan backup boot Muse yang sekarang, dan
keberhasilan restore backup tersebut belum dikonfirmasi.

## Ambil config dan identitas board dari kernel yang sedang berjalan

Agar config HyperFusionX di arsip tidak disamakan dengan Muse yang aktif, tersedia
[script pengumpul data](.github/scripts/muse-device-audit.sh). Dari terminal HP:

```sh
curl -fL 'https://raw.githubusercontent.com/harapanhartono6-ops/Muse/port/rmx2061-5.15/.github/scripts/muse-device-audit.sh' -o /sdcard/Download/muse-device-audit.sh
```

Setelah unduhan berhasil, jalankan:

```sh
su -c '/system/bin/sh /sdcard/Download/muse-device-audit.sh'
```

Script membuat folder baru `rmx2061-runtime.*` di Download dan menyimpan
`evidence.tar` di dalamnya. Unggah arsip TAR itu di chat untuk dianalisis. Jika
terminal belum mendapat akses penyimpanan, izinkan akses file/folder Download
terlebih dahulu; script juga dapat diunduh dari tautan raw dengan browser.

Script memeriksa bahwa perangkat melaporkan `RMX2061`. Ia mengumpulkan
`/proc/config.gz` jika tersedia, properti board/SoC tertentu, nama perangkat input,
dan hanya **target symlink** partisi boot/recovery/DTBO/vbmeta. Sumber dibaca tanpa
membuka isi block device. Penulisan hanya ke folder sementara privat dan arsip
baru di Download; tidak ada reboot, mount, flash atau pengiriman data ke jaringan.
Jika `config.gz` tidak tersedia, laporan lain tetap disimpan.

Script tidak mengambil dump semua properti, dmesg, atau serial perangkat. Build
fingerprint serta ID jenis board tetap ada dalam arsip. Versi OrangeFox dan backup
boot Muse saat ini masih perlu diketahui sebelum uji boot di tahap berikutnya.

## Hasil GitHub Actions yang sudah diverifikasi

[Run 47994176805](https://github.com/harapanhartono6-ops/Muse/actions/runs/47994176805)
berhasil pada commit `0a756adde74a7db6bf379aebc4b8393b39d4b425`:

- **19 pengujian** auditor berhasil.
- Audit ROM berhasil: **28.808.563 byte** lewat **29 permintaan HTTPS range**.
  Config yang dihasilkan sama persis dengan ekstraksi boot asli secara terpisah.
- Inventaris source berhasil.
- Config asli diselesaikan dengan `olddefconfig` pada source upstream 5.15.227:
  **565 setting aktif asli tidak muncul** dan **1 setting berubah**.
- Build Image generik dilewati karena tidak diminta. Tidak ada kernel port yang
  dikompilasi atau diuji boot dalam run ini.

| Setting asli ROM | Hasil config upstream 5.15.227 |
| --- | --- |
| `CONFIG_ARCH_ATOLL=y` | Tidak muncul |
| `CONFIG_QCOM_KGSL=y` | Tidak muncul |
| `CONFIG_ION=y` | Tidak muncul |
| `CONFIG_BUILD_ARM64_APPENDED_DTB_IMAGE=y` | Tidak muncul |
| `CONFIG_ANDROID_BINDER_IPC=y` | Tetap `y` |
| `CONFIG_SCSI_UFS_QCOM=y` | Tetap `y` |
| `CONFIG_MODULES=y`, `CONFIG_MODVERSIONS=y` | Tetap `y` |

Jumlah tersebut mencakup setting vendor, opsi lama, dan perubahan dependensi;
bukan hitungan jumlah driver yang perlu ditulis. Simbol yang tidak muncul pada
config hasil resolusi belum tentu tidak ada pada seluruh source Kconfig. Binder,
UFS, dan module options yang tetap aktif tidak membuktikan kesamaan ABI dengan
kernel 4.14 atau bahwa module/vendor binaries lama bisa dipakai di 5.15.

Artefak run tersedia pada halaman Actions: `NOT-FLASHABLE-rom-evidence-47994176805`
dan `NOT-FLASHABLE-config-gap-5.15.227-47994176805`. Retensi artefak 14 hari;
workflow dapat dijalankan ulang selama mirror masih menyediakan isi yang sama.
Run pertama gagal karena mirror menolak User-Agent bawaan Python; auditor kini
mengidentifikasi diri sebagai `Muse-RMX2061-ROM-Audit/1.0` dan akses telah diuji
berhasil dari lokal maupun runner GitHub.

## Cara menjalankan lewat GitHub Actions dari HP

Buka tab **Actions**, pilih **Muse 5.15 Port Lab - NOT FLASHABLE**, lalu gunakan
branch `port/rmx2061-5.15` jika pilihan **Run workflow** tersedia. GitHub dapat
menyembunyikan tombol manual untuk workflow yang hanya berada di branch selain
default; push perubahan pada file workflow/script di branch eksperimen juga
memicu pemeriksaan tanpa perlu mengubah branch default.

Workflow terdiri dari:

1. **Test auditor ROM** tanpa akses jaringan. Menguji protokol range, batas ukuran,
   boot header, gzip, DTB, checksum, dan penolakan metadata perangkat lain.
2. **Inventaris source** 4.14 dan ketergantungan vendor yang ada.
3. **Audit ROM**: membaca central directory ZIP serta anggota yang dipilih melalui
   HTTPS range. Batas unduhan 48 MiB; gagal jika server mengembalikan file penuh.
   Memeriksa identitas `RMX2061` dan checksum boot yang telah dicatat.
4. **Perbandingan config**: checkout source 5.15.227 yang dipin, menjalankan
   `olddefconfig` dengan config asli ROM, lalu mencatat setting yang hilang atau
   berubah. Ini kompilasi alat konfigurasi host, bukan build kernel perangkat.
5. **Build upstream generik**, opsional dan default **off**. Jika diminta, hasilnya
   diberi nama `GENERIC-NOT-FOR-RMX2061.Image`. Tidak dipaketkan untuk flash.

Opsi `inspect_rom` berlaku untuk pemicu manual; push script/workflow menjalankan
audit ROM dan perbandingan config secara otomatis. Pemeriksaan config bergantung
pada audit ROM yang berhasil dan keberadaan config tertanam.

Artefak pemeriksaan memuat `rom-evidence.json`, config asli ROM, daftar file ZIP,
metadata OTA, hash image, detail board/driver compatible, config hasil resolusi,
dan `config-gap.json`. **Raw `boot.img`, `dtbo.img`, dan image partisi lain tidak
disimpan oleh auditor.** Hanya build generik opsional yang mengunggah Image baru.

`olddefconfig` membuang simbol yang tidak dikenal dan dapat mematikan opsi karena
dependensinya berbeda. Simbol yang bertahan juga belum membuktikan kompatibilitas
driver. Jangan memakai config hasil resolusi sebagai resep build RMX2061.

## Pekerjaan kernel yang masih diperlukan

| Tahap | Hasil yang harus dibuktikan |
| --- | --- |
| Pilih basis port | Source 5.15 nyata, commit dipin, jalur Android/Qualcomm yang jelas; dukungan SM7125 harus diverifikasi |
| Boot minimum | CPU/SMP, interrupt/timer, clock/reset, pinctrl, regulator, SMMU/interconnect, RAM dan UFS; log earlycon/pstore dari perangkat |
| Board RMX2061 | Binding dan DTB/DTBO yang sesuai API driver baru, reserved memory, panel/touch dan variasi board yang tepat |
| Hardware Android | KGSL/ION atau pengganti yang juga cocok dengan userspace; display, Wi-Fi/BT, modem/remoteproc, audio, kamera, sensor, charger dan thermal |
| Integrasi ROM | ABI/ioctl vendor, module ABI/signing, init/fstab, enkripsi storage, SELinux dan VINTF |
| Validasi perangkat | Boot, storage terenkripsi, jaringan, suspend/resume, pengisian daya dan kestabilan dengan metode pemulihan yang telah diuji |

Vanilla upstream 5.15.227 belum menyediakan board RMX2061 pada daftar build DTB
Qualcomm yang diperiksa. Memakai kernel generik atau menyalin DTB 4.14 saja tidak
memenuhi tahapan tersebut. Android Common Kernel 5.15 dapat dipertimbangkan sebagai
basis Android, tetapi juga tidak otomatis menyediakan driver SM7125/RMX2061.
Tidak ada donor 5.15 siap boot untuk RMX2061 yang sudah diverifikasi dalam audit ini.

Lokasi penting pada source perangkat sekarang:

- `arch/arm64/configs/atoll_defconfig` dan
  `arch/arm64/boot/dts/{19771,19721,206B1,20711}`.
  Board yang benar harus ditelusuri dari data runtime, bukan hanya nama folder.
- `drivers/gpu/msm` untuk KGSL dan `drivers/gpu/drm/msm` untuk display.
- `drivers/staging/qcacld-3.0` dan `drivers/staging/qca-wifi-host-cmn` untuk Wi-Fi.
- `drivers/media/platform/msm` untuk beberapa implementasi kamera/video dan
  `techpack/audio` untuk audio.

Ketiadaan `techpack/display` atau `techpack/camera` pada inventaris lama tidak
berarti driver display/kamera tidak ada; source ini menaruhnya di lokasi lain.

## Data HP yang masih dibutuhkan sebelum uji boot

Kumpulkan dari terminal Android, tanpa menulis partisi:

```sh
getprop ro.build.fingerprint
getprop ro.boot.bootloader
getprop ro.boot.verifiedbootstate
getprop ro.boot.vbmeta.device_state
```

Output `uname -a`, identitas perangkat, slot suffix, status root, dan properti A/B
sudah dilaporkan pada bagian data runtime; tidak perlu dikumpulkan ulang kecuali
kernel/ROM berubah. Akses OrangeFox tanpa PC juga sudah dikonfirmasi.

Data berikutnya adalah config Muse yang sedang berjalan, identitas board/SoC,
dan nama partisi boot/recovery. Config dari boot HyperFusionX dalam ZIP ROM tidak
menggantikan data tersebut. Versi OrangeFox, keberadaan backup boot Muse saat ini,
dan kemampuan restore backup masih perlu dipastikan sebelum uji perangkat.
Belum ada instruksi flash untuk port ini.

Referensi format image: [AOSP boot image header](https://source.android.com/docs/core/architecture/bootloader/boot-image-header).
