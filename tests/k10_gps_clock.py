"""Replay NMEA into the K10 GPS service with an emulated resident RTC."""
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

from k10_panel_elf import Radio

RTC = 0x40002800
DMA = 0x40020000


def run(path):
    radio = Radio(path)
    cpu = radio.cpu

    def set_flag(name, enabled):
        symbol = radio.sym.get(name) or radio.sym[f"{name}.lto_priv.0"]
        cpu.mem_write(symbol, bytes([enabled]))

    cpu.mem_map(RTC & ~0xFFF, 4096)
    cpu.mem_map(DMA, 4096)
    cpu.mem_write(RTC + 4, struct.pack("<I", 1 << 5))  # RTC ready
    set_flag("gRtcOk", True)

    # The GPS details page powers the receiver while the main loop is paused,
    # even with GPS disabled in settings. Replay the page's 10 ms GPS service.
    set_flag("gSetting_k10_gps", False)
    set_flag("pagePower", True)
    set_flag("gApplied", True)
    cursor = 0

    def send(body):
        nonlocal cursor
        checksum = 0
        for byte in body.encode():
            checksum ^= byte
        for byte in f"${body}*{checksum:02X}\r\n".encode():
            cpu.mem_write(radio.sym["UART_DMA_Buffer"] + cursor, bytes([byte]))
            cursor = (cursor + 1) % 256
        cpu.mem_write(DMA + 0x20, struct.pack("<I", 256 - cursor))
        radio.call("K10_GPS_Service10ms")

    def rmc(time, date="121226"):
        send(f"GNRMC,{time},A,3112.1234,N,12128.1234,E,0,0,{date},,,A")

    def rtc():
        high, low = struct.unpack("<II", cpu.mem_read(RTC + 0x18, 8))
        return (high << 16) | low

    expected = int(datetime(2026, 12, 12, 12, 0, 1, tzinfo=timezone.utc).timestamp())
    send("GNRMC,120000,V,,,,,,,121226,,,N")
    rmc("", "121226")
    assert rtc() == 0
    rmc("120001")
    assert rtc() == expected, "a fresh fix on the GPS page must update the system RTC"
    rmc("120003")
    assert rtc() == expected, "preserve the existing two-second tolerance"
    rmc("", "131226")
    rmc("120007", "")
    assert rtc() == expected, "do not sync using a date or time cached from another RMC"

    set_flag("gSetting_k10_gps", True)
    set_flag("pagePower", False)
    rmc("120008")
    assert rtc() == expected + 7
    for year, month, day in ((2024, 1, 1), (2024, 2, 29), (2024, 3, 1), (2099, 12, 31)):
        expected = int(datetime(year, month, day, tzinfo=timezone.utc).timestamp())
        assert radio.call("K10_Clock_DateUtc", year, month, day) == expected
    print("GPS page and background RTC sync passed for fresh, incomplete and void RMC")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
