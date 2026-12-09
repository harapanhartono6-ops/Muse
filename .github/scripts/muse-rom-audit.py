#!/usr/bin/env python3
"""Collect evidence from selected ROM ZIP members over bounded HTTPS ranges.

Uses only Python's standard library. Never executes files from the ROM, writes
partition images to disk, repacks a boot image, or builds a flashable package.
"""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

MIB = 1024 * 1024
ROM_URL = (
    "https://mirror.tejas101k.workers.dev/0:/"
    "Project_Infinity-X-4.2-RMX2061-19.11.2026-GAPPS-OFFICIAL.zip"
)
# Observed from the user's URL, NOT a checksum published by the ROM maintainer.
BOOT_SHA256 = "6163e69a2ffd42dcc0e47c54abb009390c77de42c51db1124fbfe15706e98196"


class RangeFile(io.RawIOBase):
    """Seekable remote file; reject servers that ignore the requested range."""

    BLOCK_SIZE = 1024 * 1024

    def __init__(self, url, budget=48 * MIB):
        super().__init__()
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "https" or not parsed.netloc or parsed.username:
            raise ValueError("A public HTTPS URL is required")
        self.url = url
        self.budget = budget
        self.downloaded = 0
        self.requests = 0
        self.position = 0
        self.size = None
        self._cache_start = None
        self._cache = b""
        self._fetch(0, 0)

    def _fetch(self, start, end):
        length = end - start + 1
        if length < 1 or self.downloaded + length > self.budget:
            raise ValueError("HTTP range download budget exceeded")
        request = urllib.request.Request(
            self.url,
            headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity",
                     "User-Agent": "Muse-RMX2061-ROM-Audit/1.0"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status != 206:
                raise ValueError("Server must return HTTP 206; full downloads are disabled")
            if urllib.parse.urlsplit(response.geturl()).scheme != "https":
                raise ValueError("Redirected outside HTTPS")
            match = re.fullmatch(
                r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", "")
            )
            if not match:
                raise ValueError("Missing or invalid Content-Range")
            first, last, total = map(int, match.groups())
            if (first, last) != (start, end) or total <= last:
                raise ValueError("Server returned a different byte range")
            if self.size is not None and self.size != total:
                raise ValueError("Remote archive size changed during inspection")
            if response.headers.get("Content-Encoding", "identity") != "identity":
                raise ValueError("Unexpected HTTP content encoding")
            data = response.read(length + 1)
            if len(data) != length:
                raise ValueError("Incomplete or oversized range response")
            self.size = total
            self.downloaded += length
            self.requests += 1
            return data

    def _load_block(self, position):
        start = position // self.BLOCK_SIZE * self.BLOCK_SIZE
        end = min(self.size - 1, start + self.BLOCK_SIZE - 1)
        self._cache_start = start
        self._cache = self._fetch(start, end)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        bases = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}
        if whence not in bases or bases[whence] + offset < 0:
            raise ValueError("Invalid seek")
        self.position = bases[whence] + offset
        return self.position

    def read(self, size=-1):
        count = self.size - self.position if size < 0 else min(size, self.size - self.position)
        if count <= 0:
            return b""
        chunks = []
        remaining = count
        while remaining:
            if (self._cache_start is None or
                    not self._cache_start <= self.position < self._cache_start + len(self._cache)):
                self._load_block(self.position)
            offset = self.position - self._cache_start
            take = min(remaining, len(self._cache) - offset)
            chunks.append(self._cache[offset:offset + take])
            self.position += take
            remaining -= take
        return b"".join(chunks)


def inflate_gzip(data, limit):
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    result = decoder.decompress(data, limit + 1)
    if len(result) > limit or not decoder.eof:
        raise ValueError("Gzip data is truncated or exceeds the decompression limit")
    return result


def fdt_inventory(data):
    """Read concatenated FDTs, including root board IDs and driver compatibles."""
    results = []
    cursor = 0
    while cursor < len(data):
        if data[cursor:cursor + 4] != b"\xd0\x0d\xfe\xed":
            if data[cursor] == 0:  # alignment padding between FDTs
                cursor += 1
                continue
            raise ValueError(f"Unexpected data at DTB offset {cursor}")
        if len(data) - cursor < 40:
            raise ValueError("Truncated FDT header")
        header = struct.unpack_from(">10I", data, cursor)
        _, total, structure, strings, _, version, _, _, strings_size, structure_size = header
        if total < 40 or cursor + total > len(data) or version < 17:
            raise ValueError("Unsupported or truncated FDT")
        blob = data[cursor:cursor + total]
        if structure + structure_size > total or strings + strings_size > total:
            raise ValueError("FDT sections exceed the blob")
        names = blob[strings:strings + strings_size]
        pos, depth = structure, 0
        root = {}
        compatibles = set()
        while pos < structure + structure_size:
            token = struct.unpack_from(">I", blob, pos)[0]
            pos += 4
            if token == 1:  # FDT_BEGIN_NODE
                end = blob.index(b"\0", pos, structure + structure_size)
                pos = (end + 4) & ~3
                depth += 1
            elif token == 2:  # FDT_END_NODE
                depth -= 1
            elif token == 3:  # FDT_PROP
                length, name_offset = struct.unpack_from(">2I", blob, pos)
                pos += 8
                if pos + length > structure + structure_size or name_offset >= len(names):
                    raise ValueError("Invalid FDT property bounds")
                name_end = names.index(b"\0", name_offset)
                name = names[name_offset:name_end].decode("ascii")
                value = blob[pos:pos + length]
                pos = (pos + length + 3) & ~3
                if name in ("model", "compatible"):
                    values = [v.decode("utf-8", "replace") for v in value.rstrip(b"\0").split(b"\0")]
                    if name == "compatible":
                        compatibles.update(values)
                    if depth == 1:
                        root[name] = values
                elif depth == 1 and name in ("qcom,msm-id", "qcom,board-id", "qcom,pmic-id"):
                    if length % 4:
                        raise ValueError("Invalid Qualcomm board ID cells")
                    root[name] = list(struct.unpack(f">{length // 4}I", value))
            elif token == 4:  # FDT_NOP
                continue
            elif token == 9:  # FDT_END
                break
            else:
                raise ValueError(f"Invalid FDT token {token}")
        results.append({"offset": cursor, "size": total, "root": root,
                        "driver_compatibles": sorted(compatibles)})
        cursor += total
    return results


def boot_inventory(blob):
    if len(blob) < 48 or blob[:8] != b"ANDROID!":
        raise ValueError("Not an Android boot image")
    version = struct.unpack_from("<I", blob, 40)[0]
    minimum = {0: 1632, 1: 1648, 2: 1660}.get(version)
    if minimum is None or len(blob) < minimum:
        raise ValueError("This inspector supports legacy boot header v0, v1 and v2")
    kernel_size, kernel_addr, ramdisk_size, ramdisk_addr, second_size, _, tags, page = (
        struct.unpack_from("<8I", blob, 8)
    )
    if page < minimum or page > 65536 or page & (page - 1):
        raise ValueError("Invalid boot page size")
    align = lambda value: (value + page - 1) // page * page
    kernel_offset = page
    ramdisk_offset = align(kernel_offset + kernel_size)
    second_offset = align(ramdisk_offset + ramdisk_size)
    end = align(second_offset + second_size)
    if kernel_offset + kernel_size > len(blob) or ramdisk_offset + ramdisk_size > len(blob):
        raise ValueError("Boot sections exceed the image")
    if second_offset + second_size > len(blob):
        raise ValueError("Second stage exceeds the image")
    if version >= 1:
        recovery_size, recovery_offset = struct.unpack_from("<IQ", blob, 1632)
        if recovery_size:
            if recovery_offset < end or recovery_offset + recovery_size > len(blob):
                raise ValueError("Invalid recovery DTBO bounds")
            end = align(recovery_offset + recovery_size)
    kernel = blob[kernel_offset:kernel_offset + kernel_size]
    if kernel.startswith(b"\x1f\x8b"):
        image = inflate_gzip(kernel, 256 * MIB)
        compression = "gzip"
    elif len(kernel) >= 60 and kernel[56:60] == b"ARM\x64":
        image, compression = kernel, "uncompressed arm64"
    else:
        raise ValueError("Unsupported kernel compression; do not guess the kernel version")
    banners = re.findall(rb"Linux version \d[^\x00\r\n]{0,1024}", image)
    config = None
    config_start = image.find(b"IKCFG_ST")
    config_end = image.find(b"IKCFG_ED", max(0, config_start))
    if config_start >= 0 and config_end > config_start:
        config = inflate_gzip(image[config_start + 8:config_end], 2 * MIB)
    cmdline = blob[64:576].split(b"\0", 1)[0] + blob[608:1632].split(b"\0", 1)[0]
    result = {
        "sha256": hashlib.sha256(blob).hexdigest(), "size": len(blob),
        "header_version": version, "page_size": page,
        "kernel_size": kernel_size, "kernel_load_address": hex(kernel_addr),
        "ramdisk_size": ramdisk_size, "ramdisk_load_address": hex(ramdisk_addr),
        "tags_address": hex(tags), "cmdline": cmdline.decode("utf-8", "replace"),
        "kernel_compression": compression, "kernel_uncompressed_size": len(image),
        "kernel_banners": [b.decode("utf-8", "replace") for b in banners],
        "embedded_config_found": config is not None,
    }
    if version == 2:
        dtb_size, dtb_address = struct.unpack_from("<IQ", blob, 1648)
        if end + dtb_size > len(blob):
            raise ValueError("DTB section exceeds the boot image")
        result.update(dtb_size=dtb_size, dtb_load_address=hex(dtb_address),
                      device_trees=fdt_inventory(blob[end:end + dtb_size]))
    return result, config


def read_member(archive, name, limit):
    entry = archive.getinfo(name)
    if entry.file_size > limit or entry.compress_size > 32 * MIB or entry.flag_bits & 1:
        raise ValueError(f"Oversized or encrypted ROM member: {name}")
    with archive.open(entry) as stream:
        data = stream.read(limit + 1)
    if len(data) != entry.file_size:
        raise ValueError(f"Incorrect extracted size: {name}")
    return data  # zipfile verifies the member CRC when the stream reaches EOF


def collect(url, output, expected_boot_sha256):
    output.mkdir(parents=True, exist_ok=True)
    with RangeFile(url) as remote, zipfile.ZipFile(remote) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)):
            raise ValueError("Ambiguous ZIP with duplicate member names")
        listing = [{"name": i.filename, "size": i.file_size,
                    "compressed_size": i.compress_size, "crc32": f"{i.CRC:08x}"}
                   for i in entries]
        (output / "zip-members.json").write_text(json.dumps(listing, indent=2) + "\n")
        metadata = read_member(archive, "META-INF/com/android/metadata", 256 * 1024)
        device_line = re.search(rb"^pre-device=(.*)$", metadata, re.MULTILINE)
        if not device_line or b"RMX2061" not in device_line[1].strip().split(b","):
            raise ValueError("OTA metadata does not identify RMX2061")
        (output / "ota-metadata.txt").write_bytes(metadata)
        script_name = "META-INF/com/google/android/updater-script"
        if script_name in names:
            (output / "updater-script.txt").write_bytes(read_member(archive, script_name, 256 * 1024))
        boot = read_member(archive, "boot.img", 80 * MIB)
        if hashlib.sha256(boot).hexdigest() != expected_boot_sha256:
            raise ValueError("ROM boot.img changed from the recorded source; review its new checksum")
        report, config = boot_inventory(boot)
        # Keep the original boot ramdisk for the port build; it is the only
        # ramdisk known to match this board's vendor userspace. Save the raw
        # compressed ramdisk, not a full partition image.
        page = report.get("page_size", 4096)
        ksz = report.get("kernel_size")
        rsz = report.get("ramdisk_size")
        roff = ((page + ksz + page - 1) // page) * page if ksz else 0
        if ksz and rsz and roff + rsz <= len(boot):
            (output / "rom-ramdisk.gz").write_bytes(boot[roff:roff + rsz])
        del boot
        if config is not None:
            (output / "rom-kernel.config").write_bytes(config)
        images = {}
        for name in ("dtbo.img", "vbmeta.img", "vbmeta_system.img"):
            if name in names:
                data = read_member(archive, name, 32 * MIB)
                images[name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        evidence = {
            "rom_url": url, "archive_size": remote.size,
            "range_requests": remote.requests, "bytes_downloaded": remote.downloaded,
            "boot_checksum_provenance": "Observed from the user's mirror; not a publisher signature",
            "boot": report, "other_images": images,
            "vendor_boot_present": "vendor_boot.img" in names,
            "scope": "Static ROM evidence only. No source port, build, device boot test or flashable image.",
        }
        (output / "rom-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
        (output / "READ-ME.txt").write_text(
            "Original ROM evidence only. Raw partition images were not saved.\n"
            "ZIP CRC and the observed boot checksum do not authenticate the ROM publisher.\n"
            "Embedded config and devicetrees describe the ROM build, not necessarily the running phone.\n"
            "This is not a 5.15 port or a flashable package.\n"
        )
        return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("out/rom-audit"))
    args = parser.parse_args()
    evidence = collect(ROM_URL, args.output, BOOT_SHA256)
    boot = evidence["boot"]
    print(f"ROM inspected: {evidence['bytes_downloaded']} bytes over HTTPS ranges")
    print(f"Boot header v{boot['header_version']}; embedded config: {boot['embedded_config_found']}")
    for banner in boot["kernel_banners"]:
        print(banner)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as stream:
            stream.write(
                "## RMX2061 ROM evidence collected\n\n"
                f"Downloaded {evidence['bytes_downloaded']} bytes using HTTPS ranges. "
                f"Boot header v{boot['header_version']}; original kernel config extracted: "
                f"{boot['embedded_config_found']}.\n\n"
                "**Static evidence only; no 5.15 device port or flashable package.**\n"
            )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, urllib.error.URLError, zipfile.BadZipFile,
            KeyError, struct.error, zlib.error) as error:
        raise SystemExit(f"ROM audit failed: {error}") from error
