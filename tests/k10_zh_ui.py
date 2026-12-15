"""Replay the bilingual K10 UI against the original Olafi / losehu glyphs."""
import argparse
from pathlib import Path
import re
import struct

from k10_panel_elf import Radio, REGS, SCRATCH, layout


def hook_raw_read(r, handler):
    symbol = next(name for name in r.sym if name.split(".")[0] == "ReadBufferRaw")
    r.hook(symbol, handler)


def install_font(r, build):
    package = (build / "K10Font.app").read_bytes()
    code_size, = struct.unpack_from("<I", package, 8)
    base = 0x1fc000
    r.nor.extend(b"\xff" * (0x200000 - len(r.nor)))
    for offset, data in [(0, package[:64]), (4096, package[64:64+code_size]),
                         (256, package[64+code_size:])]:
        r.nor[base+offset:base+offset+len(data)] = data


class Display(Radio):
    def __init__(self, build, nor):
        super().__init__(build / "f4hwn.k10.elf")
        self.hook("WaitWIP.lto_priv.0", lambda *_: None)
        install_font(self, build)
        self.cpu.mem_write(self.sym["gBatteryVoltageAverage"], struct.pack("<H", 763))
        self.cpu.mem_write(self.sym["gBatteryDisplayLevel"], b"\x05")
        def read(addr, buf, size, _):
            if 0x1fc000 <= addr < 0x1fe000 or 0x56c00 <= addr < 0x96c00:
                return self.read(addr, buf, size, _)
            raise AssertionError(f"unexpected physical flash read at {addr:x}")
        hook_raw_read(self, read)
        self.call("ZH_RefreshLanguage")
        for sym in ("ST7565_BlitFullScreen", "ST7565_BlitStatusLine", "BACKLIGHT_TurnOn",
                    "K10_GPS_Service10ms", "SYSTEM_DelayMs", "SYSTICK_DelayUs"):
            self.hook(sym, lambda *_: None)

    def frame(self):
        return bytes(self.cpu.mem_read(self.sym["gStatusLine"], 128) +
                     self.cpu.mem_read(self.sym["gFrameBuffer"], 896))

    def put(self, offset, s):
        self.cpu.mem_write(SCRATCH+offset, s.encode("gb2312")+b"\0")
        return SCRATCH+offset


def screens(build, nor):
    r = Display(build, nor)
    def byte(sym, val):
        r.cpu.mem_write(r.sym[sym], bytes([val]))
    display_field, message = layout(build, ["offsetof(__typeof__(gEeprom),POWER_ON_DISPLAY_MODE)",
                                            "POWER_ON_DISPLAY_MODE_MESSAGE"])
    r.cpu.mem_write(r.sym["gEeprom"] + display_field, bytes([message]))
    r.nor[0xa0c8:0xa0e8] = b"UV-K10 Pro".ljust(16,b"\0") + b"GPS / SW".ljust(16,b"\0")
    r.hook("ST7565_ContrastAndInv", lambda *_: None)
    for lang, flag in (("en",1), ("zh",0)):
        byte("gK10English",flag)
        r.call("UI_DisplayWelcome")
        yield "welcome-" + lang, r.frame()

    for symbol, val in (("gMenuCategory",0),("gMenuLevel",0),("gMenuCursor",0)):
        byte(symbol,val)
    r.call("UI_MENU_BuildCategoryScreen")
    r.call("UI_DisplayMenu")
    yield "categories", r.frame()
    byte("gMenuLevel",1)
    r.call("UI_MENU_BuildView")
    byte("gMenuCursor",1)
    r.call("MENU_ShowCurrentSetting")
    r.call("UI_DisplayMenu")
    yield "menu-position", r.frame()

    # Select the real Display / Lang entry, accept both options, and redraw.
    lang_id, cat = layout(build, ["MENU_K10_LANGUAGE", "CAT_DISPLAY"])
    byte("gMenuCategory", cat)
    r.call("UI_MENU_BuildView")
    byte("gMenuCursor", r.call("UI_MENU_GetViewPos", lang_id))
    assert r.call("UI_MENU_GetCurrentMenuId") == lang_id
    language_frames = {}
    for value in (1, 0, 1, 0):
        r.cpu.mem_write(r.sym["gSubMenuSelection"], struct.pack("<i",value))
        r.call("MENU_AcceptSetting")
        assert r.byte("gK10English") == value and r.byte("gRequestSaveSettings")
        r.call("MENU_ShowCurrentSetting")
        r.call("UI_DisplayMenu")
        # Switching back must reproduce the whole frame, with no residual pixels.
        assert language_frames.setdefault(value, r.frame()) == r.frame()
        yield ("language-en" if value else "language-zh"), r.frame()

    off, size, channel, dual = layout(build, ["offsetof(__typeof__(gEeprom),VfoInfo)", "sizeof(VFO_Info_t)",
                                            "offsetof(__typeof__(gEeprom),ScreenChannel)", "offsetof(__typeof__(gEeprom),DUAL_WATCH)"])
    ee = r.sym["gEeprom"]
    r.hook("RADIO_ConfigureSquelchAndOutputPower",lambda *_:None)
    for i,(ch,freq) in enumerate(((1029,43880000),(1025,11905000))):
        r.call("RADIO_InitInfo",ee+off+i*size,ch,freq)
        r.cpu.mem_write(ee+channel+2*i,struct.pack("<H",ch))
    r.cpu.mem_write(ee+dual,b"\x01")
    r.call("RADIO_SelectVfos")
    for lang, flag in (("en",1), ("zh",0)):
        byte("gK10English",flag)
        r.call("UI_DisplayMain")
        r.call("UI_DisplayStatus.part.0")
        yield "main-" + lang, r.frame()

    # Compare all F4 indicators and the full frequency bitmap in both languages.
    # Only the name and the one-pixel gutter above the frequency may change.
    name_mode, mode_offset = layout(build, ["MDF_NAME_FREQ",
        "offsetof(__typeof__(gEeprom),CHANNEL_DISPLAY_MODE)"])
    r.cpu.mem_write(ee + mode_offset, bytes([name_mode]))
    for i, freq in enumerate((43880000, 14550000)):
        r.nor[i * 16:(i + 1) * 16] = struct.pack("<I", freq) + bytes(12)
        r.nor[0x8000 + i * 2:0x8002 + i * 2] = bytes(2)
        r.call("RADIO_InitInfo", ee + off + i * size, i, freq)
        r.cpu.mem_write(ee + channel + i * 2, struct.pack("<H", i))
    r.call("RADIO_SelectVfos")
    for lang, flag in (("en", 1), ("zh", 0)):
        byte("gK10English", flag)
        def draw_names(names):
            for i, name in enumerate(names):
                r.nor[0x4000+i*16:0x4010+i*16] = name.encode("gb2312").ljust(16, b"\0")
            r.call("UI_DisplayMain")
            r.call("UI_DisplayStatus.part.0")
            return r.frame()
        plain = draw_names(("A", "B"))
        frame = draw_names(("通透无线电", "A中继台01"))
        for page in range(8):
            row = slice(page*128, (page+1)*128)
            if page in (1, 5):
                assert frame[row][36:85] != plain[row][36:85]
                assert frame[row][:36] == plain[row][:36] and frame[row][85:] == plain[row][85:]
            elif page in (2, 6):
                freq = plain[row][36:105]
                assert any(freq) and max(freq) < 128
                assert frame[row] == plain[row][:36] + bytes(c << 1 for c in freq) + plain[row][105:]
            else:
                assert frame[row] == plain[row], (lang, page)
        yield "main-dual-name-" + lang, frame

    # Walk the full list, including the hidden entries, without changing settings.
    all_cat, name_id = layout(build, ["CAT_ALL", "MENU_MEM_NAME"])
    byte("gMenuCategory", all_cat)
    byte("gF_LOCK", 1)
    r.call("UI_MENU_BuildView")
    for i in range(r.byte("gMenuListCount")):
        byte("gMenuCursor", i)
        r.call("MENU_ShowCurrentSetting")
        r.call("UI_DisplayMenu")
        body = r.frame()[128:]
        assert all(body[page*128+48] == 255 for page in range(7))
        for y in (12, 13, 14, 27, 28, 29):
            assert not any(c & (1 << (y%8)) for c in body[y//8*128:y//8*128+48]), (i, y)
        assert any(body[2*128+9:2*128+45]), i
    byte("gMenuCursor", r.call("UI_MENU_GetViewPos", name_id))
    assert r.call("UI_MENU_GetCurrentMenuId") == name_id
    byte("gIsInSubMenu", 1)
    r.cpu.mem_write(r.sym["gSubMenuSelection"], bytes(4))
    r.cpu.mem_write(r.sym["edit"], "A中继台012".encode("gb2312") + b"\0")
    for i in range(10):
        r.cpu.mem_write(r.sym["edit_index"], struct.pack("<i", i))
        r.call("UI_DisplayMenu")
        row = r.frame()[4*128:5*128]
        assert not any(c & 0x10 for c in row[50:])
        assert [x for x in range(50,128) if row[x] & 0x40] == list(range(59+6*i,62+6*i))
    yield "channel-name-editor", r.frame()
    byte("gIsInSubMenu", 0)
    byte("gF_LOCK", 0)

    # These fixed-size badges sit on consecutive lines and on the last LCD page.
    scan, list_id, mix = layout(build, ["CAT_SCAN", "MENU_S_LIST", "SCAN_LIST_MODE_MIX"])
    byte("gMenuCategory", scan)
    r.call("UI_MENU_BuildView")
    byte("gMenuCursor", r.call("UI_MENU_GetViewPos", list_id))
    assert r.call("UI_MENU_GetCurrentMenuId") == list_id
    r.cpu.mem_write(r.sym["gSubMenuSelection"], struct.pack("<i", mix))
    r.call("UI_DisplayMenu")
    summary = r.frame()
    assert any(summary[7*128+50:]) and not any(summary[6*128+50:7*128])
    yield "scan-mix", summary
    byte("gScanMixEditorActive", 1)
    r.cpu.mem_write(r.sym["gScanMixEditorMask"], b"\xff"*4)
    r.call("UI_DisplayMenu")
    editor = r.frame()
    for page in range(1, 8):
        badge = editor[page*128+115:page*128+126]
        if 2 <= page <= 6:
            assert badge == editor[2*128+115:2*128+126] and any(badge)
        else:
            assert not any(badge)
    yield "scan-editor", editor
    byte("gScanMixEditorActive", 0)

    # UV CPS stores GB2312 names. Keep complete characters even when the
    # 10-byte field ends halfway through the next one.
    channel_name = "A绿谷无线".encode("gb2312")
    r.nor[0x4000:0x400a] = channel_name + b"\xc4"
    r.nor[0x8000:0x8002] = bytes(2)
    r.call("SETTINGS_FetchChannelName", SCRATCH, 0)
    assert r.cpu.mem_read(SCRATCH, 10) == channel_name + b"\0"

    # 巅 is absent from the compact interface font. Put distinct pixels on
    # both pages of its factory glyph and check that they reach the display.
    lead, trail = "巅".encode("gb2312")
    address = 0x56c00 + 32 * ((lead - 0xa1) * 94 + trail - 0xa1)
    r.nor[address:address + 32] = bytes(32)
    r.nor[address + 2] = 1 << 2
    r.nor[address + 17 + 2] = 1 << 6
    r.call("UI_DisplayClear")
    r.call("UI_PrintString", r.put(0, "巅"), 0, 0, 1, 8)
    frame = r.frame()
    assert frame[2 * 128] == 1 << 2
    assert frame[3 * 128 + 1] == 1 << 5

    # Exercise the actual message editor (including EXIT) at every row boundary.
    r.hook("KEYBOARD_GetKey", lambda *_: r.cpu.reg_write(REGS[0], next(keys)))
    for lang, flag in (("en",1), ("zh",0)):
        byte("gK10English",flag)
        keys = iter((19,13))
        r.call("edit_position")
        yield "aprs-position-" + lang, r.frame()
    for length in (0, 9, 18, 36, 54, 67):
        keys = iter((19,13))
        title = "目标呼号" if length == 9 else "消息正文"
        field = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ"*3)[:length]
        assert r.call("edit_text",r.put(0,title),r.put(64,field),9 if length==9 else 67,
                      r.put(160,"MENU继续  EXIT返回" if length==9 else "MENU发送  EXIT取消")) == 0
        frame = r.frame()
        row, col = divmod(length,18)
        py = 8 + 21 + min(2, row)*10
        assert frame[(py//8)*128+2+6*col] & (1<<(py%8))
        assert any(frame[7*128:])
        if length in (9,67): yield f"aprs-{length}",frame


def verify_glyphs(build, raw, chars, legacy):
    r = Display(build, raw)
    assert r.byte("font_pack_ready") and not r.byte("gK10English")
    # Six-pixel mixed ASCII cells have five ink columns and a blank gutter.
    for code in range(33, 127):
        r.call("UI_DisplayClear")
        r.call("ZH_DrawSmall", r.put(0, chr(code)*2), 0, 0, 0, 6)
        glyph = bytes(r.cpu.mem_read(r.sym["gFontSmallK10"] + (code-33)*5, 5))
        assert any(glyph) and max(glyph) < 128
        assert r.frame()[128:140] == (glyph + bytes(1))*2
    for ch in chars:
        high, low = ch.encode("gb2312")
        index = (high - 0xb0) * 94 + low - 0xa1 - (5 if high >= 0xd8 else 0)
        r.call("UI_DisplayClear")
        r.call("UI_PrintString", r.put(0, ch), 0, 0, 1, 8)
        frame = r.frame()
        small = bytearray(8)
        for y in range(12):
            for x in range(11):
                bit = index*132 + y*11 + x
                pixel = bool(raw[bit // 8] & (1 << (bit % 8)))
                py = 18 + y
                assert bool(frame[py//8*128+x] & (1 << (py%8))) == pixel, (ch,x,y)
                if pixel:
                    small[x*2//3] |= 1 << (y*2//3)
            assert not (frame[py//8*128+11] & (1 << (py%8))), ch
        r.call("UI_DisplayClear")
        r.call("UI_PrintStringSmallNormal", r.put(0, ch*2), 0, 0, 6)
        assert r.frame()[128:] == bytes(768) + (small + bytes(1))*2 + bytes(110), ch

    # Exercise the bounds using the actual resident drawing functions.
    for font in ([None, legacy] if legacy else [None]):
        if font:
            install_font(r, font)
            r.call("ZH_RefreshLanguage")
            assert r.byte("font_pack_ready") and not r.byte("gK10English")
        for line in range(7):
            for draw in ("UI_PrintStringSmallBold", "UI_PrintStringSmallNormal"):
                r.call("UI_DisplayClear")
                r.call(draw, r.put(0, "通透A中1"), 50, 99, line)
                body = r.frame()[128:]
                start = 128*line + 50
                assert any(body[start:start+50])
                assert not any(body[:start] + body[start+50:]), (line,draw)
        for draw, width, height in (("ZH_Draw",11,12), ("ZH_DrawSmall",8,8)):
            r.call("UI_DisplayClear")
            r.call(draw, r.put(0, "中中"), 128-width, 127, 56-height, 6)
            assert any(r.frame()[128:]), draw
            r.call("UI_DisplayClear")
            r.call(draw, r.put(0, "中"), 129-width, 127, 56-height, 6)
            r.call(draw, r.put(0, "中"), 0, 127, 57-height, 6)
            assert not any(r.frame()[128:]), draw

    # Reject a mismatched pair of CRCs or an uncommitted overlay.
    for offset in (12, 18, 62):
        install_font(r, build)
        r.nor[0x1fc000 + offset] ^= 1
        r.call("ZH_RefreshLanguage")
        assert not r.byte("font_pack_ready") and r.byte("gK10English")


def verify_language_storage(build):
    class SettingsRadio(Radio):
        def write(self, addr, buf, size, append):
            assert addr + size <= len(self.nor)
            self.nor[addr:addr+size] = self.cpu.mem_read(buf,size)

    r = SettingsRadio(build/"f4hwn.k10.elf")
    r.nor.extend(b"\xff" * (0x200000 - len(r.nor)))
    r.hook("WaitWIP.lto_priv.0", lambda *_: None)
    stock = bytearray(b"\xff"*0x12000)
    channel = bytearray(64)
    struct.pack_into("<II",channel,0,43880000,0)
    channel[14] = 12  # stock step index for 25 kHz
    channel[24:28] = b"TEST"
    stock[:128] = channel*2
    stock[0x11000:0x11002] = bytes([5,5])
    # The same number already exists in the native bank.
    r.nor[16:32] = struct.pack("<I",14550000) + bytes(12)
    r.nor[0x8002:0x8004] = bytes(2)
    def read(addr, buf, size, _):
        if addr >= len(stock):
            r.read(addr, buf, size, _)
        else:
            r.cpu.mem_write(buf, bytes(stock[addr:addr+size]))
    hook_raw_read(r, read)
    for raw, expected in [(0xff,0), (0x52,0), (0xda,1)]:
        r.nor[0xa15a] = raw
        r.call("SETTINGS_InitEEPROM")
        if raw == 0xff:
            assert r.byte("gK10English") == 1  # Neither source of Chinese glyphs is available.
            # Factory 16x16 bitmap for 中 at its GB2312 slot.
            r.nor[0x7e0a0:0x7e0c0] = bytes.fromhex(
                "000000f808080808fe08080808f8000000000007020202027f02020202070000")
            r.call("SETTINGS_InitEEPROM")
            assert r.byte("gK10English") == 0
            assert r.byte("font_pack_ready") == 0
            r.cpu.mem_write(SCRATCH, "中".encode("gb2312") + b"\0")
            r.cpu.mem_write(r.sym["gFrameBuffer"], bytes(896))
            r.call("ZH_Draw", SCRATCH, 0, 0, 0, 6)
            assert r.cpu.mem_read(r.sym["gFrameBuffer"] + 6, 1)[0] == 0xff
            r.call("UI_DisplayClear")
            r.call("UI_PrintStringSmallNormal", SCRATCH, 1, 0, 6)
            body = r.cpu.mem_read(r.sym["gFrameBuffer"], 896)
            assert any(body[-128:]) and not any(body[:-128])
            install_font(r, build)
            r.call("APP_NotifySlotChanged")
            assert r.byte("font_pack_ready") == 1
        assert r.byte("gK10English") == expected
        assert struct.unpack_from("<I",r.nor,16)[0] == 14550000
        if raw == 0xff:
            assert struct.unpack_from("<I",r.nor)[0] == 43880000
            assert r.nor[14] == 5 and r.nor[0x4000:0x4004] == b"TEST"
            r.nor[:16] = b"\xff"*16
            r.nor[0x8000:0x8002] = b"\xff"*2
        else:
            assert r.nor[:16] == b"\xff"*16
    for choice in (0,1):
        r.cpu.mem_write(r.sym["gK10EnglishPreference"],bytes([choice]))
        r.call("ZH_RefreshLanguage")
        r.call("SETTINGS_SaveSettings")
        assert r.nor[0xa15a] == (0xd2 | choice << 3)
        r.cpu.mem_write(r.sym["gK10English"],bytes([1-choice]))
        r.call("SETTINGS_InitEEPROM")
        assert r.byte("gK10English") == choice


def launcher(build, nor, english):
    r = Display(build,nor)
    r.cpu.mem_write(r.sym["gK10English"],bytes([english]))
    headers = [(build/"apps"/(name+".app")).read_bytes()[:64]
               for name in ("SystemInfo","SWRadio","BroadcastFM")]
    def info(slot, ptr, *_):
        if slot < len(headers):
            r.cpu.mem_write(ptr, headers[slot])
        r.cpu.reg_write(REGS[0],int(slot >= len(headers)))
    r.hook("APP_SlotInfo", info)
    class Painted(Exception): pass
    def stop(*_): raise Painted()
    r.hook("ST7565_BlitFullScreen",stop)
    try:
        r.call("APP_MenuOpen",255)
    except Painted:
        return r.frame()
    raise AssertionError("App list did not draw")


def check_spacing(frames):
    # Inclusive, body-relative blank bands between rendered text blocks.
    bands = {
        "categories": [(2, 62, 12, 14), (2, 62, 27, 29)],
        "menu-position": [(2, 46, 12, 14), (2, 46, 27, 29)],
        "SystemInfo": [(0, 127, 12, 13), (0, 127, 26, 27), (0, 127, 40, 41)],
        "SWRadio": [(0, 127, 16, 23), (0, 127, 36, 39)],
        "BroadcastFM": [(0, 127, 12, 15), (0, 127, 32, 33)],
        "aprs-67": [(0, 127, 12, 13), (0, 127, 22, 23), (0, 127, 42, 43)],
    }
    for screen, gutters in bands.items():
        frame = frames[screen][128:]
        for left, right, top, bottom in gutters:
            for y in range(top, bottom + 1):
                assert not any(frame[(y // 8) * 128 + x] & (1 << (y % 8))
                               for x in range(left, right + 1)), (screen, y)


def app_screen(build, nor, name, english=False):
    # Run the packaged app entry point against the actual resident drawing API.
    r = Display(build, nor)
    r.cpu.mem_write(r.sym["gK10English"], bytes([english]))
    package = (build / "apps" / (name+".app")).read_bytes()
    size, = struct.unpack_from("<I",package,8)
    base = r.sym["__mb_workspace_start"]
    r.cpu.mem_write(base,package[64:64+size])
    assets = package[64+size:]
    def result(value):
        r.cpu.reg_write(REGS[0],value)
    def read(off,buf,n,_):
        block = assets[off:off+n]
        r.cpu.mem_write(buf,block)
        result(len(block))
    r.hook("app_asset_read",read)
    r.sym["overlay_key"] = int.from_bytes(r.cpu.mem_read(r.sym["app_api"]+44,4),"little")
    r.hook("overlay_key",lambda *_: result(19))
    for sym in ("app_backlight_on","app_backlight_update","app_fm_enter","app_audio_path","app_set_af"):
        r.hook(sym,lambda *_:None)
    r.hook("app_cfg_load",lambda buf,n,*_:r.cpu.mem_write(buf,b"\xff"*n))
    r.hook("SCHEDULER_Cycles",lambda *_:result(100))
    r.hook("K10_PROTO_SiRefclk",lambda *_:result(32768))
    def si_io(cmd,n,buf,rn):
        if rn: r.cpu.mem_write(buf,b"\x80\x20"+bytes(rn-2))
        result(1)
    r.hook("SI4732_Io",si_io)
    if name == "SystemInfo":
        for page in (0x40010000,0x40012000,0x40015000,0x40021000,0x40022000,0x1fff3000,0xe000e000):
            r.cpu.mem_map(page,4096)
        # Skip analog and stack probes. Their test readings are irrelevant to the text layout.
        for sym in ("refresh_power", "refresh_memory", "refresh_temperature"):
            r.hook(sym, lambda *_: None)
    class ScreenReady(Exception): pass
    def capture(*_): raise ScreenReady()
    r.hook("ST7565_BlitFullScreen",capture)
    r.sym["screen_entry"] = base
    try:
        r.call("screen_entry",r.sym["app_api"])
    except ScreenReady:
        return r.frame()
    raise AssertionError("App did not paint a frame: "+name)


def verify_packages(build):
    for name, labels in {
        "SystemInfo": ["系统信息","提交号","芯片温度"],
        "SWRadio": ["加载单边带补丁","带宽","步进"],
        "BroadcastFM": ["调频广播","保存电台","手动搜台"],
    }.items():
        data = (build/"apps"/(name+".app")).read_bytes()
        assert struct.unpack_from("<I",data,56)[0] & 0x80
        assert all(label.encode("gb2312") in data for label in labels)
        assert b"SSB init" not in data

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("build",type=Path)
    p.add_argument("olafi",type=Path)
    p.add_argument("--legacy",type=Path,help="Directory containing K10Font.app from v1.0.2")
    p.add_argument("--frames",type=Path)
    args = p.parse_args()
    nor = (args.olafi/"App/ui/fonts/losehu/gb2312.dat").read_bytes()
    font = (Path(__file__).resolve().parents[1] / "App/ui/k10_zh_font.inc").read_text()
    chars = re.findall(r'/\* (.) \*/', font)
    verify_packages(args.build)
    verify_glyphs(args.build, nor, chars, args.legacy)
    frames = dict(screens(args.build,nor))
    for app in ("SystemInfo","SWRadio","BroadcastFM"):
        frames[app] = app_screen(args.build,nor,app)
        frames[app+"-en"] = app_screen(args.build,nor,app,True)
        assert frames[app] != frames[app+"-en"], app
    verify_language_storage(args.build)
    for mode in (False,True):
        frames["apps-en" if mode else "apps-zh"] = launcher(args.build,nor,mode)
    assert frames["apps-en"] != frames["apps-zh"]
    assert frames["language-en"] != frames["language-zh"]
    check_spacing(frames)
    for name, image in frames.items():
        assert any(image)
        if args.frames:
            args.frames.mkdir(parents=True,exist_ok=True)
            (args.frames/(name+".lcd")).write_bytes(image)
    print(f"{len(chars)} Olafi glyphs, compact rows, bilingual dual VFO, menu and APRS boundaries passed")
