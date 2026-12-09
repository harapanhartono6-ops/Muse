# Port Linux 5.15.227 untuk RMX2061: status dan bukti

**Status: tahap awal port SoC dan pemeriksaan kompatibilitas. Kernel RMX2061
5.15.227 lengkap belum terimplementasi, belum dibangun, dan belum diuji boot.
Tidak ada paket flashable untuk port ini.** Branch `port/rmx2061-5.15` masih
berisi source perangkat 4.14, bukti runtime, alat penelitian, dan backport DTS
SoC yang diterapkan workflow pada checkout 5.15 terpisah. Nama branch tidak
menyatakan versi source kernel pada root repository.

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
dalam boot bawaan arsip ROM. Arsip `evidence.tar` yang dikirim pengguna kemudian
menyediakan config Muse persis dari `/proc/config.gz` dan identitas runtime.
Commit source build Muse terpasang tetap belum diketahui.

| Bukti runtime | Nilai yang terbaca |
| --- | --- |
| Config Muse | 170.994 byte setelah dekompresi |
| SHA-256 config | `fda3d776cff04476b5d8f2cc495c944f2be14347aadb792793916da99f113a09` |
| SoC | SDM720G / Snapdragon, ID 443, revisi 1.1 |
| DT model / compatible | `IDP`; `qcom,atoll-ab-idp`, `qcom,atoll-ab`, `qcom,idp` |
| DT `qcom,msm-id` | `<443 0>` |
| DT `qcom,board-id` | `<34 0>` |
| LCD | `nt36672c`, `jdi vdo mode` |
| Touch | JDI, versi `0xNVT_JDI08` |
| Firmware touch | `tp/19721/FW_NT36672C_NF_JDI.img` |
| `boot` / `recovery` | `/dev/block/sde11` / `/dev/block/sde23` |
| `dtbo` / `vbmeta` | `/dev/block/sde19` / `/dev/block/sde18` |

SHA-256 arsip adalah
`8dffc7fbaf51061de5dd07e3ee002a7db50d290795cecb11d5f2f153b5dfeef2`.
Collector berhasil berjalan di HP: `read-errors.txt` kosong; hanya properti
`qcom,pmic-id` yang tidak tersedia. Target symlink sama pada dua awalan
`/dev/block/by-name` dan `/dev/block/bootdevice/by-name`. Tidak ada isi partisi
yang dibaca. Bukti config dan ringkasan terpilih tersedia di
[porting/rmx2061/runtime](porting/rmx2061/runtime); arsip mentah tidak dipublikasikan.

Akses root dari terminal telah dikonfirmasi, dengan konteks SELinux KernelSU
`u:r:ksu:s0`. Properti `ro.build.ab_update=false`, slot suffix kosong, dan nama
partisi tanpa suffix slot konsisten dengan konfigurasi non-A/B. Runtime
melaporkan `verifiedbootstate=green` dan `vbmeta.device_state=locked`; properti
dari userspace ber-root ini tidak cukup untuk memastikan kondisi bootloader
secara independen.

Perbandingan config Muse dengan HyperFusionX dari ROM menemukan **20 simbol
berbeda**, termasuk simbol yang tidak ada pada salah satu config. Perbedaannya
mencakup localversion/hostname, Kprobes, integrasi KernelSU/SUSFS, fast charge,
dan tiga parameter ambang memori. Opsi hardware utama ATOLL, pinctrl, GCC,
LLCC, KGSL, ION, UFS, Binder, module/MODVERSIONS dan pstore tetap sama-sama `y`.
Daftar perbedaan ada di `runtime/evidence.json`. Ini tidak membuktikan isi
source driver kedua build sama; perbandingan 5.15 untuk Muse dilakukan tersendiri.

Pengguna memakai **OrangeFox** dan dapat masuk recovery tanpa PC. Ini mengonfirmasi
akses recovery; versi OrangeFox, keberadaan backup boot Muse yang sekarang, dan
keberhasilan restore backup tersebut belum dikonfirmasi.

## Mengulang pengumpulan setelah kernel atau ROM berubah

Pengumpulan untuk kernel Muse di atas sudah selesai; tidak perlu diulang selama
build yang terpasang tetap sama. Jika kernel/ROM berubah, tersedia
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

[Run 48006349222](https://github.com/harapanhartono6-ops/Muse/actions/runs/48006349222)
berhasil pada commit `3b8d881` untuk seluruh job yang diminta:

- Pengujian alat bukti, inventaris source, audit ROM, perbandingan config ROM,
  perbandingan config Muse, dan uji source SM7125 semuanya lulus.
- Build Image generik tetap dilewati karena tidak diminta. **Tidak ada kernel
  RMX2061, boot image, atau paket flash yang dihasilkan.**

Hasil perbandingan config pada source 5.15.227 yang dipin:

| Config asli | Setting aktif tidak muncul | Setting berubah |
| --- | --- | --- |
| HyperFusionX dari ROM | 565 | 1 |
| Muse yang berjalan | 561 | 1 |

Satu-satunya setting berubah pada keduanya adalah
`CONFIG_USB_GADGET_VBUS_DRAW` (`900` menjadi `2`). Selisih 565 dan 561 berasal
dari perbedaan kedua config 4.14, bukan dari dukungan perangkat. Pengelompokan
setting aktif yang tidak muncul pada config Muse: 21 ATOLL/SM7125/SDMMAGPIE,
4 KGSL/GPU, 8 display/SDE, 2 ION, 3 audio/SLIMBUS, 2 Wi-Fi, 4 kamera/video, dan
77 opsi KernelSU/SUSFS/vendor. Angka ini menunjukkan cakupan pekerjaan, bukan
jumlah driver yang harus ditulis dari nol.

Setting hardware yang dipertahankan oleh resolusi Kconfig pada kedua config:

| Setting asli | Hasil config upstream 5.15.227 |
| --- | --- |
| `CONFIG_ARCH_ATOLL=y` | Tidak muncul |
| `CONFIG_QCOM_KGSL=y` | Tidak muncul |
| `CONFIG_ION=y` | Tidak muncul |
| `CONFIG_BUILD_ARM64_APPENDED_DTB_IMAGE=y` | Tidak muncul |
| `CONFIG_PINCTRL_ATOLL=y`, `CONFIG_SM_GCC_ATOLL=y` | Tidak muncul |
| `CONFIG_QCOM_ATOLL_LLCC=y` | Tidak muncul |
| `CONFIG_PINCTRL_SC7180`, `CONFIG_SC_GCC_7180` | `n` (tidak diminta config asli) |
| `CONFIG_QCOM_LLCC=y` | Tetap `y` |
| `CONFIG_ANDROID_BINDER_IPC=y` | Tetap `y` |
| `CONFIG_SCSI_UFS_QCOM=y` | Tetap `y` |
| `CONFIG_MODULES=y`, `CONFIG_MODVERSIONS=y` | Tetap `y` |

Simbol yang tidak muncul pada config hasil resolusi belum tentu tidak ada pada
seluruh source Kconfig; bisa juga hanya tidak dipilih atau dependensinya berbeda.
Binder, UFS, dan module options yang tetap aktif tidak membuktikan kesamaan ABI
dengan kernel 4.14 atau bahwa module/vendor binaries lama bisa dipakai di 5.15.

[Run 47994176805](https://github.com/harapanhartono6-ops/Muse/actions/runs/47994176805)
sebelumnya berhasil untuk audit ROM saja pada commit `0a756ad` dengan **19
pengujian**: audit ROM mengunduh **28.808.563 byte** lewat **29 permintaan HTTPS
range**, dan config yang dihasilkan sama persis dengan ekstraksi boot terpisah.
Run pertama gagal karena mirror menolak User-Agent bawaan Python; auditor kini
mengidentifikasi diri sebagai `Muse-RMX2061-ROM-Audit/1.0`.

Artefak run 48006349222 (retensi 14 hari):

- `NOT-FLASHABLE-rom-evidence-48006349222` (ID `16143378610`)
- `NOT-FLASHABLE-config-gap-rom-5.15.227-48006349222` (ID `16143052580`)
- `NOT-FLASHABLE-config-gap-muse-runtime-5.15.227-48006349222` (ID `16143163005`)
- `NOT-FLASHABLE-sm7125-source-probe-48006349222` (ID `16144056437`)
- `muse-source-audit-48006349222` (ID `16143162847`)

## Cara menjalankan lewat GitHub Actions dari HP

Buka tab **Actions**, pilih **Muse 5.15 Port Lab - NOT FLASHABLE**, lalu gunakan
branch `port/rmx2061-5.15` jika pilihan **Run workflow** tersedia. GitHub dapat
menyembunyikan tombol manual untuk workflow yang hanya berada di branch selain
default; push perubahan pada file workflow/script di branch eksperimen juga
memicu pemeriksaan tanpa perlu mengubah branch default.

Workflow terdiri dari:

1. **Test alat bukti** tanpa akses jaringan. Menguji protokol range, batas ukuran,
   boot header, gzip, DTB, checksum, metadata perangkat dan semantik perbandingan
   config (simbol tidak muncul dibedakan dari `n`).
2. **Inventaris source** 4.14 dan ketergantungan vendor yang ada.
3. **Audit ROM**: membaca central directory ZIP serta anggota yang dipilih melalui
   HTTPS range. Batas unduhan 48 MiB; gagal jika server mengembalikan file penuh.
   Memeriksa identitas `RMX2061` dan checksum boot yang telah dicatat.
4. **Perbandingan config ROM dan Muse**, dua job matrix terpisah pada source
   5.15.227 yang dipin. Keduanya menjalankan `olddefconfig` dan mencatat setting
   aktif asli yang tidak muncul atau berubah. Simbol baru serta setting yang
   semula `n` tidak termasuk hitungan tersebut. Ini kompilasi alat konfigurasi
   host, bukan build kernel perangkat. Hash config Muse diperiksa sebelum dipakai.
5. **Uji source SM7125**: menerapkan backport DTS upstream, mengompilasi DTS SoC
   uji serta tiga object ARM64 pinctrl/GCC/LLCC, dan membandingkan tabel LLCC
   vendor dengan SC7180. Tidak mengompilasi Image atau board RMX2061.
6. **Build upstream generik**, opsional dan default **off**. Jika diminta, hasilnya
   diberi nama `GENERIC-NOT-FOR-RMX2061.Image`. Tidak dipaketkan untuk flash.

Opsi `inspect_rom` berlaku untuk pemicu manual; push script/workflow atau bukti
port menjalankan audit ROM dan perbandingan config secara otomatis. Perbandingan
Muse dan uji source SM7125 tidak memerlukan unduhan ROM yang berhasil. Jika
`inspect_rom=false`, matrix hanya memeriksa Muse; jika audit ROM diminta tetapi
gagal, perbandingan ROM juga dinyatakan gagal, tanpa menggantinya dengan Muse.

Artefak pemeriksaan memuat `rom-evidence.json`, config asli ROM, daftar file ZIP,
metadata OTA, hash image, detail board/driver compatible, config hasil resolusi,
dan `config-gap.json`. **Raw `boot.img`, `dtbo.img`, dan image partisi lain tidak
disimpan oleh auditor.** Hanya build generik opsional yang mengunggah Image baru.

`olddefconfig` membuang simbol yang tidak dikenal dan dapat mematikan opsi karena
dependensinya berbeda. Simbol yang bertahan juga belum membuktikan kompatibilitas
driver. Jangan memakai config hasil resolusi sebagai resep build RMX2061.

## Jalur SM7125 yang sedang diuji

Upstream menambahkan DTS SM7125 melalui commit
[`72fbf05149bd451e7222c2ed1e3823972f19df9c`](https://github.com/torvalds/linux/commit/72fbf05149bd451e7222c2ed1e3823972f19df9c),
`arm64: dts: qcom: Add SM7125 device tree`, yang tersedia di Linux 6.7.
Patch asli disimpan dengan atribusi dan lisensinya di
[upstream-backports](porting/rmx2061/upstream-backports).
DTS tersebut memakai `sc7180.dtsi` dan mengganti compatible delapan CPU menjadi
`qcom,kryo465`. Ini jalur reuse source SoC; bukan bukti semua board SM7125 dapat
memakai DTS SC7180 tanpa perubahan.

| Bagian vendor aktif | Kandidat upstream 5.15.227 | Bukti / batasan |
| --- | --- | --- |
| `PINCTRL_ATOLL` | `PINCTRL_SC7180`, `pinctrl-sc7180.c` | Driver tersedia; pin/function board belum seluruhnya dibandingkan |
| `SM_GCC_ATOLL` | `SC_GCC_7180`, `gcc-sc7180.c` | Driver tersedia; ID clock/binding vendor tidak otomatis sama |
| `QCOM_ATOLL_LLCC` | `QCOM_LLCC`, tabel `sc7180_data` | Empat slice cocok pada seluruh 12 field numerik bersama |

Tabel LLCC cocok untuk CPUSS (256 KiB), modem (128 KiB), GPUHTW (128 KiB), dan
GPU (128 KiB). Field baru upstream `write_scid_en` tidak ditulis pada initializer
SC7180 sehingga bernilai nol. Binding DT, layout register dan API client masih
perlu ditinjau; kecocokan tabel tidak menjamin kompatibilitas bagian tersebut.

Workflow menerapkan patch pada checkout **5.15.227 terpisah**, lalu membangun
DTS SoC sementara dan object driver untuk menguji kelayakan backport. Hasil run
48006349222:

- Patch upstream diterapkan bersih pada `9bdc23a2`.
- Tiga object ARM64 (`pinctrl-sc7180.o`, `gcc-sc7180.o`, `llcc-qcom.o`) berhasil
  dikompilasi; header ELF64 AArch64 `REL` tercatat.
- DTS SoC sementara berhasil dikompilasi tanpa error phandle. `fdtget`
  memverifikasi `compatible` root `qcom,sm7125` dan kedelapan CPU
  `qcom,kryo465`; hasil dekompilasi berisi 8 node CPU.
- Perbandingan tabel LLCC: `all_shared_fields_match: true` untuk 4 slice.
- Hanya source, config, hash dan log yang diunggah; tidak ada DTB biner, object
  atau Image pada artefak uji ini.

Kompilasi ini membuktikan patch DTS dan tiga driver dasar dapat dibangun pada
5.15.227. Ini **bukan** bukti boot, bukan board RMX2061, dan tidak memvalidasi
register, regulator, atau ABI vendor.

`sc7180.dtsi` pada target 5.15.227 belum memuat node UFS maupun LLCC; clock XO
default-nya 38,4 MHz. Node `remoteproc@4080000`, `video-codec@aa00000`, dan
`wifi@18800000` merujuk reserved memory dari file board; DTS uji memakai region
placeholder dari `sc7180-idp` yang **bukan** nilai RMX2061. Nilai sebenarnya harus
diturunkan dari source/evidence perangkat. Patch SoC kecil ini tidak menutup
kebutuhan UFS, PMIC/regulator, reserved memory, display, maupun ABI Android vendor.

Firmware touch dan ID runtime memperkuat **`19721` sebagai kandidat source board**.
DTS `19721/atoll-ab-idp-overlay.dts` cocok pada compatible, msm-id dan board-id,
tetapi masih mengaktifkan display Visionox default, sedangkan unit pengguna
melaporkan JDI. `19721/atoll-idp-overlay.dts` memilih display JDI tetapi ber-ID SoC
407, bukan 443. Karena itu tidak satu pun boleh disalin sebagai board yang sudah
tervalidasi. Panel JDI berada di `19721/dsi-panel-nt36672c-jdi-fhd-plus-video.dtsi`;
touch di `19721/atoll-idp.dtsi` dan
`drivers/input/touchscreen/oppo_touchscreen/Novatek/NT36672C_noflash`.

## DTS board RMX2061 mulai disusun dan dikompilasi

[porting/rmx2061/dts/rmx2061.dts](porting/rmx2061/dts/rmx2061.dts) memulai
deskripsi board RMX2061 di atas basis SM7125 + PM6150/PM6150L, dengan nilai dari
source vendor 4.14 dan bukti runtime:

- Identitas: `model` Realme 6 Pro, `compatible` `realme,rmx2061`, `qcom,atoll-ab-idp`,
  `qcom,sm7125`; `qcom,msm-id = <443 0>` dan `qcom,board-id = <34 0>`.
- Reserved memory dari `19721/atoll.dtsi` (hyp, xbl/aop, smem, TZ, modem, kamera,
  NPU, video, CDSP, ADSP, WLAN, IPA, kontinu splash, qseecom, CDSP-sec, ramoops).
- Regulator PM6150/PM6150L dari referensi SC7180, dengan rail UFS yang cocok
  dengan vendor: L19 (vcc 2,96 V), L12 (vccq2 1,8 V), L4 (vdda-phy 0,9 V),
  L3 PM6150L (vdda-pll 1,2 V).
- UFS host `qcom,ufshc`, PHY `qcom,sc7180-qmp-ufs-phy`, dan ICE, dengan reg,
  interrupt, SMMU stream dan clock SC7180.

[Run 48059464362](https://github.com/harapanhartono6-ops/Muse/actions/runs/48059464362)
berhasil untuk semua job yang diminta, termasuk kompilasi DTS board:

- DTB `rmx2061.dtb` berhasil dikompilasi; `fdtget` memverifikasi `realme,rmx2061`
  sebagai compatible pertama, `msm-id=443`, `board-id=34`.
- Object `phy-qcom-qmp.o`, `ufshcd.o`, `ufs-qcom.o` berhasil dikompilasi.
- Node UFS dan PHY tetap `disabled`, sesuai harapan: driver UFS PHY untuk
  SC7180/SM7150 belum ada di 5.15, sehingga PHY belum bisa mengikat driver.

Ini bukan kernel yang bisa boot dan bukan paket flash. UFS PHY untuk SC7180/
SM7150 (`phy-qcom-qmp-ufs.c`, `sm7150_ufsphy_cfg`) baru tersedia sekitar 6.9;
backport-nya masih diperlukan agar storage dapat berfungsi. Reserved memory dan
nilai regulator selain UFS juga belum divalidasi terhadap peta memori XBL/ABL
serta sumber daya perangkat yang sebenarnya.


## Kandidat boot pertama (debug, bukan untuk flash tanpa backup)

Run 48204247648 berhasil membangun `boot-candidate.img` (11.964.416 byte):

- Kernel Image 5.15.227 di-resolve dari source upstream yang dipin, DTB `rmx2061.dtb`
  (identitas 443/34 terverifikasi).
- Repack boot header v2 (page 4096), kernel gzip, ramdisk placeholder.
- UFS host dan PHY diaktifkan (`status = "okay"`).
- Self-verification: magic `ANDROID!`, header_version 2, page 4096, dtb_addr 0x1f00000.

Penting: ramdisk masih placeholder (bukan ramdisk asli ROM), jadi ini hanya untuk
menguji apakah kernel 5.15 mau naik dan log-nya terbaca. Belum untuk dipakai
harian, dan JANGAN di-flash tanpa backup boot yang bisa dipulihkan.


### Flashable AnyKernel3 zip (debug candidate)

Run 48262840862 menghasilkan `RMX2061-5.15-port-candidate.zip` (14.802.808 byte)
di artefak `NOT-FLASHABLE-boot-candidate-48262840862` (ID 16264347626, retensi 14 hari).

Cara kerjanya ala Muse kernel: AnyKernel3 membaca boot partition yang aktif,
memakai ramdisk-nya (Muse 4.14), dan mengganti kernel dengan Image.gz 5.15.227
+ DTB RMX2061. Artinya ramdisk yang dipakai persis yang sekarang boot.

Ini kandidat debug: belum divalidasi di hardware, UFS baru diaktifkan, banyak
driver masih belum ada. JANGAN di-flash tanpa backup boot yang bisa dipulihkan.


### Perbaikan boot: ramdisk ROM asli + temuan init panic

Diagnosis dari pstore (ramoops) yang dikirim pengguna:

- Kernel 5.15 **semp at boot sampai userspace**, lalu `panic - not syncing:
  Attempted to kill init! exitcode=0x00000007`.
- Penyebabnya ramdisk: AnyKernel3 memakai ramdisk boot aktif (Muse 4.14),
  yang init-nya tidak cocok dengan kernel 5.15 (ABI/selinux/fstab).
- Solusi: audit ROM kini mengekstrak `rom-ramdisk.gz` dari boot.img asli, dan
  build kandidat memakai ramdisk ROM tersebut (bukan placeholder).

Run 48294407923 menghasilkan `RMX2061-5.15-port-candidate.zip` (14.803.208 byte)
di artefak `NOT-FLASHABLE-boot-candidate-48294407923`, dengan ramdisk ROM asli
(1.522.905 byte) + kernel 5.15.227 + DTB RMX2061. Self-verification:
`boot header v2, kernel gzip, dtb at 0x1f00000`.

Masih kandidat debug: belum divalidasi, dan kalau ramdisk ROM juga gagal, berarti
perlu ramdisk Android 5.15 (donor) bukan cuma kernel 5.15.


### Fix boot header second_size (DTB) dan kesimpulan dtbo

Kernel 5.15.227 SEMPAT BOOT (banner di console-ramoops) dan UFS `sda`
muncul, tapi init gagal (`Attempted to kill init, exitcode 7`). Dua jejak
overlap reserved-memory (`removed_region vs modem`, `disp_rdump vs cont_splash`)
muncul di log kernel 5.15 — ini dari DTB **vendor (dtbo)**, bukan DTS kita,
karena bootloader Realme memakai dtbo untuk memilih board.

Build boot-candidate.img sebelumnya menulis `second_size=0x100` (salah),
sehingga bootloader mengabaikan DTB di boot image. Sudah diperbaiki menjadi
ukuran DTB sebenarnya. Namun zip AnyKernel3 tidak memakai boot-candidate.img,
melainkan `zImage` (kernel+DTB appended) dan ramdisk boot aktif; bootloader
tetap bisa memakai dtbo. Overlap di DTB vendor kemungkinan penyebab init gagal
(kernel 5.15 menolak reserved-memory overlap).

## Pekerjaan kernel yang masih diperlukan

### Backport UFS PHY SC7180/SM7150

[Run 48099652175](https://github.com/harapanhartono6-ops/Muse/actions/runs/48099652175)
berhasil untuk semua job, termasuk kompilasi backport UFS PHY:

- Patch `porting/rmx2061/upstream-backports/0002-phy-qcom-qmp-sm7150-ufs.patch`
  (atau generator di script) menambah `sm7150_ufsphy_cfg` ke 5.15 monolitik.
- `phy-qcom-qmp.o`, `ufshcd.o`, `ufs-qcom.o` terkompilasi sebagai ELF64 AArch64 REL.
- DTB board tetap memuat PHY dengan status `disabled` karena node-nya memang
  belum diaktifkan; compatible sudah cocok dengan driver.
- Patch ini hanya menambah varian PHY. Driver host UFS, regulator dan SMMU
  adalah bagian terpisah yang belum diaktifkan.

Backport ini dibuktikan kompilasi saja, bukan runtime. Masih diperlukan
verifikasi pada perangkat bahwa PHY berhasil diinisialisasi dan UFS terdeteksi.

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
  Runtime menunjuk kandidat `19721`; variasi AB/JDI masih harus direkonsiliasi.
- `drivers/gpu/msm` untuk KGSL dan `drivers/gpu/drm/msm` untuk display.
- `drivers/staging/qcacld-3.0` dan `drivers/staging/qca-wifi-host-cmn` untuk Wi-Fi.
- `drivers/media/platform/msm` untuk beberapa implementasi kamera/video dan
  `techpack/audio` untuk audio.

Ketiadaan `techpack/display` atau `techpack/camera` pada inventaris lama tidak
berarti driver display/kamera tidak ada; source ini menaruhnya di lokasi lain.

## Data HP yang masih dibutuhkan sebelum uji boot

Config Muse, identitas board/SoC, firmware touch, properti build/AVB, serta nama
dan target symlink partisi telah diperoleh dari arsip pengguna. Tidak perlu
mengumpulkannya ulang kecuali kernel/ROM berubah. Properti bootloader kosong;
status `green`/`locked` yang dilaporkan Android tetap belum diverifikasi secara
independen. Akses OrangeFox tanpa PC sudah dikonfirmasi.

Versi OrangeFox, keberadaan backup boot Muse saat ini, dan kemampuan restore
backup masih perlu dipastikan sebelum uji perangkat. Kebutuhan ini tidak
menghalangi penelitian dan kompilasi source di Actions. Belum ada instruksi
flash untuk port ini.

Referensi format image: [AOSP boot image header](https://source.android.com/docs/core/architecture/bootloader/boot-image-header).
