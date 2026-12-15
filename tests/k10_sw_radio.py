"""Replay the packaged SW Radio and resident patch loader with simulated I/O."""
import sys
import struct
from pathlib import Path

from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE

from k10_panel_elf import Radio, REGS, layout


def overlay(firmware, app, cold_reopen=False, shortcut=False):
    r = Radio(firmware)
    package = app.read_bytes()
    base = r.sym["__mb_workspace_start"]
    r.cpu.mem_write(base, package[64:])
    r.sym["SW Radio"] = base
    events = []
    key = [19]
    menu, right, left, back, dial = 10, 12, 11, 13, 15
    keys = [menu, left, menu, right, menu, right, 3, 3, menu, back, 3,
            menu, back, dial, 9, 8, 3, 0, 0, menu, back]
    if cold_reopen:
        keys = [back]
    if shortcut:
        keys = [3, back]
        r.cpu.mem_write(r.sym["fm_shortcut.lto_priv.0"], b"\x01")
    reports = []
    ticks = 0
    def cycle(*_):
        nonlocal ticks
        ticks += 48
        set_result(ticks)
    presses = iter([19] + [n for k in keys for n in (k, 19)])
    def set_result(value):
        r.cpu.reg_write(REGS[0], value)
    def get_key(*_):
        key[0] = next(presses)
        set_result(key[0])
    def io(ptr, n, reply, rn):
        cmd = bytes(r.cpu.mem_read(ptr, n))
        if cmd == b"\x10":
            assert rn == 9
            r.cpu.mem_write(reply, bytes.fromhex("802000009d29000000"))
        if cmd == b"\x42\x00":
            assert rn == 8
            r.cpu.mem_write(reply, bytes.fromhex("81001bbc00000000"))
        events.append((key[0], cmd))
        set_result(1)
    def patch(*_):
        events.append((key[0], b"PATCH"))
        set_result(1)
    for sym in ("app_backlight_on", "app_backlight_update",
                "app_draw_frequency",
                "UI_PrintStringSmallNormal", "UI_PrintString", "app_audio_path",
                "app_set_af", "SYSTEM_DelayMs", "app_cfg_save", "ST7565_BlitFullScreen",
                "ST7565_BlitScreen"):
        r.hook(sym, lambda *_: None)
    if "ZH_Draw" in r.sym:
        r.hook("ZH_Draw", lambda *_: None)  # text pixels are checked in k10_zh_ui.py
    status = r.sym["gStatusLine"]
    r.cpu.mem_write(r.sym["gBatteryVoltageAverage"], (763).to_bytes(2, "little"))
    r.call("app_draw_battery")
    battery = bytes(r.cpu.mem_read(status + 87, 41))
    def status_blit(*_):
        assert bytes(r.cpu.mem_read(status + 87, 41)) == battery
        assert not any(r.cpu.mem_read(status + 66, 21))
    r.hook("ST7565_BlitStatusLine", status_blit)
    def load_config(addr, n, *_):
        saved = struct.pack("<HHIIBBB", 9800, 9650, 7100000, 14200000, 2, 0, 0)
        r.cpu.mem_write(addr, saved if cold_reopen else b"\xff"*n)
    r.hook("app_cfg_load", load_config)
    r.hook("SCHEDULER_Cycles", cycle)
    r.hook("app_serial_ctl", lambda *_: set_result(2 if cold_reopen else 0))
    r.hook("app_serial_write", lambda port,data,n,*_: reports.append(bytes(r.cpu.mem_read(data,n))))
    r.hook("SI4732_Io", io)
    r.hook("SI4732_LoadSsbPatch", patch)
    r.hook("K10_PROTO_SiRefclk", lambda *_: set_result(32768))
    r.sym["app_get_key"] = int.from_bytes(r.cpu.mem_read(r.sym["app_api"] + 44, 4), "little")
    r.hook("app_get_key", get_key)
    r.cpu.mem_write(r.sym["gEeprom"] + layout(firmware.parent)[0], b"\x01")
    r.call("SW Radio", r.sym["app_api"])
    commands = lambda k: [cmd for key,cmd in events if key == k]
    if shortcut:
        assert bytes.fromhex("011005") in commands(19)  # FM power-up
        assert bytes.fromhex("011105") in commands(3)   # AM after Mod
        return
    if cold_reopen:
        assert [cmd for _,cmd in events if cmd[0] == 1] == [bytes.fromhex("013105")]
        assert commands(19).count(b"PATCH") == 1 and commands(back)[-1] == b"\x11"
        assert len(reports) == 1
        magic, up, patch, tune, ready, khz = struct.unpack("<4s5I", reports[0])
        assert magic == b"SWR1" and 0 < up < tune <= ready and patch > 0 and khz == 7100
        return
    assert not reports
    assert commands(3).count(b"PATCH") == 1
    assert commands(3).count(bytes.fromhex("013105")) == 1
    # AM starts at 9650 kHz. Advance from 5 to 9 kHz steps, tune to 9657 kHz.
    assert bytes.fromhex("400125b900") in commands(right)
    assert bytes.fromhex("404025b90001") in commands(3)
    assert bytes.fromhex("408025b90001") in commands(3)
    assert bytes.fromhex("120031020101") in commands(left)  # AM 6 -> 4 kHz
    assert commands(3).count(b"\x11") == 2  # AM -> SSB, SSB -> FM
    assert commands(menu) == [bytes.fromhex("20012666")]  # dial 98300 kHz


def patch_loader(firmware):
    r = Radio(firmware)
    payload = bytes((i * 17 + i // 256) & 255 for i in range(15832))
    reads, fast, slow, resets = [], [], [], []
    i2c = 0x40005400
    r.cpu.mem_map(i2c & ~4095, 4096)
    r.cpu.mem_map(0x40021000, 4096)
    r.cpu.mem_map(0x50000000, 4096)
    def put(addr, word):
        r.cpu.mem_write(addr, word.to_bytes(4, "little"))
    put(r.sym["SystemCoreClock"], 48000000)
    put(0x50000410, 0x300)
    ticks = 0
    def tick(*_):
        nonlocal ticks
        ticks += 4800
        r.cpu.reg_write(REGS[0], ticks)
    r.hook("SCHEDULER_Cycles", tick)
    def read(addr, buf, n, *_):
        off = addr - 0xa0000
        assert 0 <= off <= len(payload) - n
        reads.append((off, n))
        r.cpu.mem_write(buf, payload[off:off+n])
    r.hook("ReadBufferRaw" if "ReadBufferRaw" in r.sym else "ReadBufferRaw.lto_priv.0", read)
    r.hook("WaitWIP.lto_priv.0", lambda *_: None)
    def result(value):
        r.cpu.reg_write(REGS[0], value)
    def sw_cmd(ptr, n, *_):
        cmd = bytes(r.cpu.mem_read(ptr, n))
        if n == 8:
            slow.append(cmd)
        else:
            assert cmd in (b"\x11", b"\x01\x31\x05")
            resets.append(cmd)
        result(1)
    r.hook("si_cmd" if "si_cmd" in r.sym else "si_cmd.lto_priv.0", sw_cmd)
    for sym in ("I2C_Start", "I2C_Stop", "I2C_Write", "SYSTICK_DelayUs"):
        r.hook(sym, lambda *_: result(0))
    fault = ""
    r.hook("I2C_Read", lambda *_: result(0xc0 if fault == "both" and len(slow) >= 3 else 0x80))
    address = None
    line = bytearray()
    polls = 0
    def bus_write(cpu, kind, addr, size, value, _):
        nonlocal address
        if addr == i2c and value & (1 << 8):
            address = None
            line.clear()
        if addr == i2c + 0x10:
            if address is None:
                assert value in (0x22, 0x23)
                address = value
            else:
                assert address == 0x22
                line.append(value)
        if addr == i2c and value & (1 << 9) and address == 0x22:
            assert len(line) == 8
            fast.append(bytes(line))
    def bus_read(cpu, kind, addr, size, value, _):
        nonlocal polls
        if addr == i2c:
            put(addr, int.from_bytes(cpu.mem_read(addr, 4), "little") & ~0x300)
        elif addr == i2c + 0x14:
            put(addr, 0x400 if fault == "nack" and len(fast) == 3 else 0xc7)
        elif addr == i2c + 0x10:
            assert address == 0x23
            polls += 1
            if fault and len(fast) == 3:
                put(addr, 0 if fault == "timeout" else 0xc0)
            else:
                put(addr, 0 if polls == 2 else 0x80)
    r.cpu.hook_add(UC_HOOK_MEM_WRITE, bus_write, begin=i2c, end=i2c+0x24)
    r.cpu.hook_add(UC_HOOK_MEM_READ, bus_read, begin=i2c, end=i2c+0x24)
    for fault in ("", "chip", "timeout", "nack", "both"):
        for seq in (fast, slow, resets, reads):
            seq.clear()
        polls = 0
        assert r.call("SI4732_LoadSsbPatch") == (fault != "both")
        assert not any(r.cpu.mem_read(0x4002103c, 4))  # release shared peripheral
        if not fault:
            assert len(reads) == 124 and len(fast) == 1979 and not resets and not slow
            assert polls == 1981 and b"".join(fast) == payload
        else:
            assert fast == [payload[i:i+8] for i in (0, 8, 16)]
            assert resets == [b"\x11", b"\x01\x31\x05"]
            assert b"".join(slow) == (payload[:24] if fault == "both" else payload)


if __name__ == "__main__":
    firmware, app = map(Path, sys.argv[1:])
    overlay(firmware, app)
    overlay(firmware, app, cold_reopen=True)
    overlay(firmware, app, cold_reopen=True, shortcut=True)
    patch_loader(firmware)
    print("SW Radio keys, tuning, patch reuse, all patch bytes and chip error handling passed")
