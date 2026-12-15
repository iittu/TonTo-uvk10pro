#!/usr/bin/env python3
"""Inspect the first-stage single-image K10 build and its three reference apps."""
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE_BASE = 0x08002000
IMAGE_LIMIT = 0x08020000
WORKSPACE = 0x20000280
# These are the capabilities advertised by this preset in app_overlay.c.
CAPABILITIES = 0x01 | 0x08 | 0x20 | 0x40  # FM, system info, config proxy, serial
HEADER = struct.Struct("<4sHBBIIHH16s16sIIHH")


def require(ok, description):
    if not ok:
        raise ValueError(description)


def inspect_app(path, capabilities=CAPABILITIES):
    data = path.read_bytes()
    require(len(data) >= HEADER.size, f"{path.name}: truncated header")
    (magic, version, abi, api, size, crc, entry, flags, name, _, vma,
     caps, assets_size, assets_crc) = HEADER.unpack_from(data)
    require((magic, version, abi) == (b"FAP1", 1, 1) and 1 <= api <= 4,
            f"{path.name}: incompatible header")
    require(flags & 1 and vma == WORKSPACE and caps & ~capabilities == 0,
            f"{path.name}: incompatible with the single-image K10 preset")
    require(2 <= size <= 4096 and entry % 2 == 0 and entry <= size - 2,
            f"{path.name}: invalid overlay entry or size")
    require(assets_size <= 3840 and len(data) == HEADER.size + size + assets_size,
            f"{path.name}: invalid resource size")
    code = data[HEADER.size:HEADER.size + size]
    assets = data[HEADER.size + size:]
    require(zlib.crc32(code) == crc and zlib.crc32(assets) & 0xffff == assets_crc,
            f"{path.name}: CRC mismatch")
    return dict(name=name.rstrip(b"\x00").decode(), code=size, assets=assets_size,
                api_min=api, sha256=hashlib.sha256(data).hexdigest())


def inspect_build(build=ROOT / "build/K10"):
    image = (build / "f4hwn.k10.bin").read_bytes()
    elf = build / "f4hwn.k10.elf"
    with tempfile.TemporaryDirectory() as directory:
        linked_image = Path(directory) / "image.bin"
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", elf, linked_image], check=True)
        require(image == linked_image.read_bytes(), "binary differs from the linked K10 ELF")
    sections = subprocess.check_output(
        ["arm-none-eabi-objdump", "-h", elf], text=True)
    layout = {}
    for line in sections.splitlines():
        parts = line.split()
        if len(parts) >= 6 and parts[0].isdigit():
            layout[parts[1]] = (int(parts[2], 16), int(parts[3], 16))
    require(layout[".isr_vector"][1] == IMAGE_BASE, "unexpected vector table address")
    require(layout[".mb_workspace"] == (4096, WORKSPACE), "incorrect overlay workspace")
    require(layout.get(".mb_ramfunc", (0,))[0] == 0, "unexpected multiboot stub")
    sp, reset = struct.unpack_from("<II", image)
    require(0x20000000 < sp <= 0x20004000 and sp % 8 == 0, "invalid stack pointer")
    require(len(image) <= IMAGE_LIMIT - IMAGE_BASE and reset & 1 and
            IMAGE_BASE <= reset - 1 < IMAGE_BASE + len(image), "invalid reset vector or image size")
    zh = any(
        line.startswith("ENABLE_K10_ZH:") and line.partition("=")[2].upper() in {"ON","TRUE","1"}
        for line in (build / "CMakeCache.txt").read_text().splitlines())
    app_dir = build / "apps" if zh else ROOT / "build/Apps-K10"
    apps = [inspect_app(app_dir / filename, CAPABILITIES | (0x380 if zh else 0)) for filename in
            ("SystemInfo.app", "SWRadio.app")]
    report = dict(target="K10", bytes=len(image), initial_sp=hex(sp), reset_vector=hex(reset),
                image_base=hex(IMAGE_BASE), overlay_vma=hex(WORKSPACE),
                sha256=hashlib.sha256(image).hexdigest(), apps=apps)
    if zh:
        report["font"] = inspect_app(build / "K10Font.app")
        if (app_dir / "BroadcastFM.app").is_file():
            apps.append(inspect_app(app_dir / "BroadcastFM.app", CAPABILITIES | 0x380))
    return report


if __name__ == "__main__":
    try:
        import argparse
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--build-dir", type=Path, default=ROOT / "build/K10")
        print(json.dumps(inspect_build(parser.parse_args().build_dir), indent=2))
    except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as err:
        sys.exit(str(err))
