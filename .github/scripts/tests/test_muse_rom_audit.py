"""Protocol, bounds and extraction tests; no network or phone required."""

import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / "muse-rom-audit.py"
SPEC = importlib.util.spec_from_file_location("rom_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def fdt_fixture():
    names = b"model\0compatible\0qcom,msm-id\0qcom,board-id\0"
    properties = (
        (0, b"Test Atoll board\0"),
        (6, b"qcom,atoll\0"),
        (17, struct.pack(">2I", 407, 65536)),
        (29, struct.pack(">2I", 8, 0)),
    )
    body = struct.pack(">I", 1) + b"\0\0\0\0"
    for name_offset, value in properties:
        body += struct.pack(">3I", 3, len(value), name_offset) + value
        body += b"\0" * (-len(value) % 4)
    body += struct.pack(">2I", 2, 9)
    structure = 56
    strings = structure + len(body)
    total = strings + len(names)
    return (struct.pack(">10I", 0xD00DFEED, total, structure, strings, 40, 17, 16,
                        0, len(names), len(body)) + b"\0" * 16 + body + names)


def boot_fixture():
    config = b"CONFIG_ARCH_ATOLL=y\nCONFIG_ION=y\nCONFIG_QCOM_KGSL=y\n"
    image = (b"\0Linux version 4.14.357-fixture (ci@test)\0"
             b"IKCFG_ST" + gzip.compress(config) + b"IKCFG_ED")
    kernel = gzip.compress(image)
    ramdisk = b"fixture"
    dtb = fdt_fixture()
    header = bytearray(4096)
    header[:8] = b"ANDROID!"
    struct.pack_into("<10I", header, 8, len(kernel), 0x8000, len(ramdisk),
                     0x1000000, 0, 0, 0x100, 4096, 2, 0)
    struct.pack_into("<IQI", header, 1632, 0, 0, 1660)
    struct.pack_into("<IQ", header, 1648, len(dtb), 0x1F00000)
    cmdline = b"androidboot.hardware=qcom\0"
    header[64:64 + len(cmdline)] = cmdline
    blob = bytes(header) + kernel + b"\0" * (-len(kernel) % 4096)
    blob += ramdisk + b"\0" * (-len(ramdisk) % 4096) + dtb
    return blob, config


class Response(io.BytesIO):
    def __init__(self, data, status=206, content_range=None):
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Range": content_range} if content_range else {}
        self.bytes_read = 0

    def geturl(self):
        return "https://example.test/rom.zip"

    def read(self, size=-1):
        data = super().read(size)
        self.bytes_read += len(data)
        return data


def range_server(data):
    def serve(request, timeout):
        match = re.fullmatch(r"bytes=(\d+)-(\d+)", request.get_header("Range"))
        start, end = map(int, match.groups())
        return Response(data[start:end + 1], content_range=f"bytes {start}-{end}/{len(data)}")
    return serve


class RangeTests(unittest.TestCase):
    def test_seek_and_read_exact_ranges(self):
        with patch.object(audit.urllib.request, "urlopen", side_effect=range_server(b"0123456789")):
            with audit.RangeFile("https://example.test/rom.zip") as remote:
                remote.seek(-3, io.SEEK_END)
                self.assertEqual(remote.read(), b"789")
                remote.seek(1)
                self.assertEqual(remote.read(2), b"12")
                self.assertEqual(remote.tell(), 3)
                self.assertEqual(remote.downloaded, 11)
                self.assertEqual(remote.requests, 2)
                remote.seek(100)
                self.assertEqual(remote.read(10), b"")

    def test_requests_identify_the_auditor(self):
        with patch.object(audit.urllib.request, "urlopen", side_effect=range_server(b"abc")) as opened:
            remote = audit.RangeFile("https://example.test/rom.zip")
            remote.read(1)
            for call in opened.call_args_list:
                request = call.args[0]
                self.assertEqual(request.get_header("User-agent"), "Muse-RMX2061-ROM-Audit/1.0")

    def test_cross_block_reads_and_cache_reuse(self):
        with patch.object(audit.RangeFile, "BLOCK_SIZE", 4):
            with patch.object(audit.urllib.request, "urlopen", side_effect=range_server(b"0123456789")):
                remote = audit.RangeFile("https://example.test/rom.zip")
                self.assertEqual(remote.read(6), b"012345")
                remote.seek(5)
                self.assertEqual(remote.read(3), b"567")
                self.assertEqual(remote.requests, 3)
                self.assertEqual(remote.read(2), b"89")
                self.assertEqual(remote.downloaded, 11)
                self.assertEqual(remote.requests, 4)

    def test_full_download_response_is_rejected_before_reading(self):
        response = Response(b"A large body", status=200)
        with patch.object(audit.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "HTTP 206"):
                audit.RangeFile("https://example.test/rom.zip")
        self.assertEqual(response.bytes_read, 0)

    def test_different_range_is_rejected(self):
        response = Response(b"a", content_range="bytes 1-1/100")
        with patch.object(audit.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "different byte range"):
                audit.RangeFile("https://example.test/rom.zip")

    def test_truncated_response_is_rejected(self):
        response = Response(b"", content_range="bytes 0-0/100")
        with patch.object(audit.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                audit.RangeFile("https://example.test/rom.zip")

    def test_size_change_is_rejected(self):
        responses = [Response(b"a", content_range="bytes 0-0/100"),
                     Response(b"a", content_range="bytes 0-99/101")]
        with patch.object(audit.urllib.request, "urlopen", side_effect=responses):
            remote = audit.RangeFile("https://example.test/rom.zip")
            remote.seek(1)
            with self.assertRaisesRegex(ValueError, "size changed"):
                remote.read(1)

    def test_download_budget_is_enforced(self):
        with patch.object(audit.urllib.request, "urlopen", side_effect=range_server(b"abc")) as opened:
            remote = audit.RangeFile("https://example.test/rom.zip", budget=1)
            with self.assertRaisesRegex(ValueError, "budget"):
                remote.read(1)
            self.assertEqual(opened.call_count, 1)

    def test_public_https_required(self):
        for url in ("http://example.test/a", "file:///etc/passwd", "https://user:pass@example.test/a"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                audit.RangeFile(url)


class ImageTests(unittest.TestCase):
    def test_actual_kernel_banner_config_and_board_ids(self):
        blob, config = boot_fixture()
        result, extracted = audit.boot_inventory(blob)
        self.assertEqual(result["header_version"], 2)
        self.assertEqual(result["page_size"], 4096)
        self.assertEqual(result["cmdline"], "androidboot.hardware=qcom")
        self.assertEqual(result["kernel_banners"], ["Linux version 4.14.357-fixture (ci@test)"])
        self.assertEqual(extracted, config)
        tree = result["device_trees"][0]
        self.assertEqual(tree["root"]["qcom,msm-id"], [407, 65536])
        self.assertEqual(tree["root"]["qcom,board-id"], [8, 0])
        self.assertIn("qcom,atoll", tree["driver_compatibles"])

    def test_truncated_boot_section_is_rejected(self):
        blob, _ = boot_fixture()
        with self.assertRaisesRegex(ValueError, "DTB section"):
            audit.boot_inventory(blob[:-1])

    def test_different_header_is_not_guessed(self):
        blob, _ = boot_fixture()
        blob = bytearray(blob)
        struct.pack_into("<I", blob, 40, 4)
        with self.assertRaisesRegex(ValueError, "legacy boot header"):
            audit.boot_inventory(blob)

    def test_gzip_bomb_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "decompression limit"):
            audit.inflate_gzip(gzip.compress(b"a" * 4096), 1024)

    def test_truncated_gzip_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "truncated"):
            audit.inflate_gzip(gzip.compress(b"data")[:-4], 1024)

    def test_concatenated_device_trees_and_truncation(self):
        tree = fdt_fixture()
        self.assertEqual(len(audit.fdt_inventory(tree + b"\0\0" + tree)), 2)
        with self.assertRaises(ValueError):
            audit.fdt_inventory(tree[:-1])


class CollectionTests(unittest.TestCase):
    def rom(self, device="RMX2061"):
        boot, config = boot_fixture()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("META-INF/com/android/metadata", f"pre-device={device}\n")
            archive.writestr("META-INF/com/google/android/updater-script", 'assert(getprop("ro.product.device") == "RMX2061");')
            archive.writestr("boot.img", boot)
            archive.writestr("vbmeta.img", b"avb fixture")
            archive.writestr("vendor.new.dat.br", b"never-extracted")
        return stream.getvalue(), hashlib.sha256(boot).hexdigest(), config

    def test_collect_reports_and_never_saves_partition_images(self):
        data, digest, config = self.rom()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            with patch.object(audit.urllib.request, "urlopen", side_effect=range_server(data)):
                report = audit.collect("https://example.test/rom.zip", output, digest)
            self.assertEqual((output / "rom-kernel.config").read_bytes(), config)
            self.assertEqual(report["archive_size"], len(data))
            self.assertEqual(report["boot"]["sha256"], digest)
            self.assertFalse(report["vendor_boot_present"])
            self.assertFalse(list(output.rglob("*.img")))
            self.assertFalse((output / "vendor.new.dat.br").exists())
            self.assertEqual(json.loads((output / "rom-evidence.json").read_text()), report)

    def test_changed_boot_checksum_is_rejected(self):
        data, _, _ = self.rom()
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(audit.urllib.request, "urlopen", side_effect=range_server(data)):
                with self.assertRaisesRegex(ValueError, "boot.img changed"):
                    audit.collect("https://example.test/rom.zip", Path(folder), "0" * 64)

    def test_wrong_device_is_rejected(self):
        data, digest, _ = self.rom(device="other-board")
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(audit.urllib.request, "urlopen", side_effect=range_server(data)):
                with self.assertRaisesRegex(ValueError, "does not identify RMX2061"):
                    audit.collect("https://example.test/rom.zip", Path(folder), digest)

    def test_member_size_limit(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("boot.img", b"x" * 100)
        with zipfile.ZipFile(io.BytesIO(stream.getvalue())) as archive:
            with self.assertRaisesRegex(ValueError, "Oversized"):
                audit.read_member(archive, "boot.img", 50)


if __name__ == "__main__":
    unittest.main()
