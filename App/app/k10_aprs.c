/* Resident K10 position beacon and AX.25 monitor. RF audio is on PB1 / ADC9. */
#include "ui/language.h"
#ifdef ENABLE_K10_ZH
#include "ui/k10_zh.h"
#endif
#include "font.h"
#include <string.h>
#include "app/k10_aprs.h"
#include "app/k10_aprs_modem.h"
#include "app/k10_gps.h"
#include "driver/bk4819.h"
#include "driver/keyboard.h"
#include "driver/py25q16.h"
#include "driver/st7565.h"
#include "driver/system.h"
#include "external/printf/printf.h"
#include "frequencies.h"
#include "helper/battery.h"
#include "misc.h"
#include "scheduler.h"
#include "radio.h"
#include "settings.h"
#include "functions.h"
#include "app/scanner.h"
#include "app/chFrScanner.h"
#include "ui/helper.h"
#include "ui/ui.h"
#include "py32f071_ll_adc.h"

#define PROFILE_ADDR 0x00A180u /* logical custom settings bank */
struct profile {
    uint8_t version, saved;
    char call[7], lat[9], lon[10];
    uint8_t interval;
    uint32_t frequency;
};

static struct profile profile;
static const uint8_t minutes[] = {0, 1, 5, 10, 30};
static uint32_t last_beacon;

static void load_profile(void)
{
    if (profile.version == 2)
        return;
    PY25Q16_ReadBuffer(PROFILE_ADDR, &profile, sizeof(profile));
    if (profile.version != 1 && profile.version != 2)
        memset(&profile, 0, sizeof(profile));
    if (profile.version != 2 || profile.interval >= sizeof(minutes))
        profile.interval = 0;
    profile.version = 2;
    profile.saved = profile.saved == 1;
    profile.call[6] = profile.lat[8] = profile.lon[9] = 0;
    for (unsigned i = 0; profile.call[i]; i++)
        if (!aprs_call_char(profile.call[i]))
            profile.call[i] = 0;
    int32_t lat, lon;
    if (!K10_GPS_ParseAprs(profile.lat, profile.lon, &lat, &lon)) {
        /* The Shanghai reference is an editor seed until explicitly saved. */
        profile.saved = 0;
        profile.lat[0] = profile.lon[0] = 0;
    }
    last_beacon = SCHEDULER_GetTick10ms();
}

static void save_profile(void)
{
    PY25Q16_WriteBuffer(PROFILE_ADDR, &profile, sizeof(profile), false);
}

static const char *transmit(const uint8_t *frame, unsigned len)
{
#ifndef ENABLE_K10_TX
    return LCD_STR("TX disabled", "发射禁用");
#else
    uint32_t ranks = ADC1->SQR3, sampling = ADC1->SMPR3;
    LL_ADC_REG_SetSequencerRanks(ADC1, LL_ADC_REG_RANK_1, LL_ADC_CHANNEL_8);
    BATTERY_Sample(false);
    ADC1->SQR3 = ranks;
    ADC1->SMPR3 = sampling;
    if (gTxVfo->Modulation != MODULATION_FM || TX_freq_check(gTxVfo->pTX->Frequency) ||
        SerialConfigInProgress() || !gBatteryDisplayLevel || gBatteryDisplayLevel > 6 ||
        (gTxVfo->BUSY_CHANNEL_LOCK && (BK4819_ReadRegister(BK4819_REG_0C) & 2)))
        return LCD_STR("TX denied", "发射受限");

    struct aprs_modulator tx;
    aprs_modulator_start(&tx, frame, len, 300);
    RADIO_SetTxParameters();
    BK4819_WriteRegister(BK4819_REG_51, 0);
    BK4819_TransmitTone(false, 1200);
    SYSTEM_DelayMs(50);
    uint32_t deadline = SCHEDULER_Cycles();
    uint16_t tone, last = 0;
    const uint32_t cycles_per_bit = SystemCoreClock / 1200;
    while ((tone = aprs_modulator_step(&tx))) {
        if (tone != last)
            BK4819_WriteRegister(BK4819_REG_71, tone);
        last = tone;
        deadline += cycles_per_bit;
        while ((int32_t)(SCHEDULER_Cycles() - deadline) < 0) {
        }
    }
    BK4819_EnterTxMute();
    BK4819_ToggleGpioOut(BK4819_GPIO1_PIN29_PA_ENABLE, false);
    RADIO_SetupRegisters(true);
    BK4819_SetAF(BK4819_AF_FM);
    return LCD_STR("Packet sent", "已发送");
#endif
}

static const char *send_position(const struct profile *p)
{
    char lat[9], lon[10];
    int32_t la, lo;
    if (!p->call[0])
        return LCD_STR("Set callsign (1)", "按1设置呼号");
    if (p->saved) {
        memcpy(lat, p->lat, sizeof(lat));
        memcpy(lon, p->lon, sizeof(lon));
    } else if (!K10_GPS_AprsPos(lat, lon))
        return LCD_STR("No GPS fix", "尚未定位");
    if (!K10_GPS_ParseAprs(lat, lon, &la, &lo))
        return LCD_STR("No valid position", "位置无效");
    uint8_t frame[38];
    aprs_position_frame(frame, p->call, lat, lon);
    return transmit(frame, sizeof(frame));
}

/* Called from the cooperative main loop, or from the APRS receiver between
 * packets. Retain the frequency selected when the timer was armed. */
static const char *beacon_due(bool in_page)
{
    load_profile();
    uint32_t now = SCHEDULER_GetTick10ms();
    if (!profile.interval || now - last_beacon < minutes[profile.interval] * 6000u)
        return NULL;
    if (!gTxVfo || !gTxVfo->pTX || gTxVfo != gRxVfo || gTxVfo != gCurrentVfo ||
        gTxVfo->pTX->Frequency != profile.frequency ||
        gScanStateDir != SCAN_OFF || gMonitor || SCANNER_IsScanning() ||
        SerialConfigInProgress() || gPttIsPressed ||
#ifdef ENABLE_DTMF_CALLING
        gSetting_KILLED ||
#endif
        (!in_page && (g_SquelchLost || gScreenToDisplay != DISPLAY_MAIN ||
         (gCurrentFunction != FUNCTION_FOREGROUND &&
          (gCurrentFunction != FUNCTION_POWER_SAVE || gRxIdleMode)))))
        return NULL;
    if (KEYBOARD_GetKey() != KEY_INVALID || (BK4819_ReadRegister(BK4819_REG_0C) & 2))
        return NULL;
    last_beacon = now;
    const char *status = send_position(&profile);
    if (!in_page)
        RADIO_SetupRegisters(true);
    return status;
}

void K10_APRS_Service(void)
{
    (void)beacon_due(false);
}

static void draw_editor_title(const char *title)
{
#ifdef ENABLE_K10_ZH
    if (!LCD_IS_ENGLISH) {
        ZH_Draw(title, 0, 127, 0, 6);
        return;
    }
#endif
    UI_PrintStringSmallBold(title, 0, 127, 0);
}

static const char *edit_position(void)
{
    char lat[9], lon[10];
    strcpy(lat, profile.lat[0] ? profile.lat : "3113.82N");
    strcpy(lon, profile.lon[0] ? profile.lon : "12128.42E");
    unsigned cursor = 0;
    const char *hint = LCD_STR("MENU Save  EXIT", "MENU保存 EXIT返回");
    KEY_Code_t previous = KEYBOARD_GetKey();
    for (;;) {
        unsigned column = cursor < 6 ? cursor : cursor - 6;
        if (column >= (cursor < 6 ? 4u : 5u)) column++;
        char *field = cursor < 6 ? lat : lon;
        UI_DisplayClear();
        draw_editor_title(LCD_STR("Saved position", "保存位置"));
        /* Use native ASCII glyphs and a separate caret row at the active digit. */
        unsigned pitch = LCD_TEXT(7,6);
        UI_PrintStringSmallNormal(lat, 2, 0, 2);
        UI_PrintStringSmallNormal(lon, 2, 0, 4);
        gFrameBuffer[cursor < 6 ? 3 : 5][2 + column*pitch] |= 1;
        GUI_DisplaySmallest("* GPS  # N/S E/W", 64, 20, false, true);
        UI_PrintStringSmallNormal(hint, 0, 127, 6);
        ST7565_BlitFullScreen();
        KEY_Code_t key;
        do {
            SYSTEM_DelayMs(10);
            K10_GPS_Service10ms();
            key = KEYBOARD_GetKey();
            if (key == KEY_INVALID) previous = key;
        } while (key == previous);
        previous = key;
        if (key == KEY_EXIT) return LCD_STR("Listening", "接收中");
        if (key == KEY_MENU) {
            int32_t la, lo;
            if (K10_GPS_ParseAprs(lat, lon, &la, &lo)) {
                strcpy(profile.lat, lat);
                strcpy(profile.lon, lon);
                profile.saved = 1;
                save_profile();
                return LCD_STR("Position saved", "位置已存");
            }
            hint = LCD_STR("Invalid position", "位置无效");
        } else if (key == KEY_STAR) {
            char la[9], lo[10];
            if (K10_GPS_AprsPos(la, lo)) {
                strcpy(lat, la);
                strcpy(lon, lo);
            } else hint = LCD_STR("No GPS fix", "尚未定位");
        } else if (key == KEY_F) {
            if (cursor < 6) lat[7] = lat[7] == 'N' ? 'S' : 'N';
            else lon[8] = lon[8] == 'E' ? 'W' : 'E';
        } else if (key <= KEY_9 || key == KEY_UP) {
            if (key <= KEY_9) field[column] = '0' + key;
            cursor = (cursor + 1) % 13;
        } else if (key == KEY_DOWN) cursor = (cursor + 12) % 13;
    }
}

static void show(const struct profile *p, const struct aprs_packet *pkt, unsigned offset,
                 const char *status)
{
    char line[24];
    UI_DisplayClear();
#ifdef ENABLE_K10_ZH
    if (!LCD_IS_ENGLISH) {
    UI_StatusClear();
    sprintf(line, "APRS %s  %s", p->saved ? "MEM" : "GPS", p->call);
    GUI_DisplaySmallest(line, 2, 1, true, true);
    sprintf(line, "5:%um", minutes[p->interval]);
    GUI_DisplaySmallest(line, 95, 1, true, true);
    ST7565_BlitStatusLine();
    ZH_Draw(status, 2, 0, 1, 6);
    ZH_Draw(pkt->sender, 2, 0, 16, 6);
    unsigned n = strlen(pkt->text);
    unsigned take = n > offset ? MIN(n-offset,20u) : 0;
    memcpy(line,pkt->text+offset,take);
    line[take]=0;
    ZH_Draw(line, 2, 0, 29, 6);
    ZH_Draw(LCD_STR("1Call 2Src 3Mem 4Msg", "1呼号 2源 3存 4消息"),0,127,44,6);
    } else
#endif
    {
    sprintf(line, "%s %s", p->saved ? "SAVED" : "GPS", p->call);
    UI_PrintStringSmallBold(line, 0, 0, 0);
    sprintf(line, "5:%um", minutes[p->interval]);
    GUI_DisplaySmallest(line, 98, 1, false, true);
    UI_PrintStringSmallNormal(status, 0, 127, 1);
    UI_PrintStringSmallBold(pkt->sender, 0, 127, 2);
    for (unsigned i = 0; i < 2; i++) {
        unsigned start = offset + 18 * i;
        if (strlen(pkt->text) <= start)
            break;
        unsigned take = MIN(18u, strlen(pkt->text) - start);
        memcpy(line, pkt->text + start, take);
        line[take] = 0;
        UI_PrintStringSmallNormal(line, 0, 127, 3 + i);
    }
    UI_PrintStringSmallNormal(LCD_STR("1 Call 2 Src 3 Pos", "1呼号 2来源 3存位置"), 0, 127, 5);
    UI_PrintStringSmallNormal(LCD_STR("4 Msg PTT Position", "4消息 PTT发位置 EXIT"), 0, 127, 6);
    }
    ST7565_BlitFullScreen();
}

/* Multi-tap follows the letters printed on the K10 keys. A different key,
 * right arrow or an 800 ms pause commits the current letter. */
static bool edit_text(const char *title, char *text, unsigned limit, const char *action)
{
    static const char *const groups[] = {" 0",   ".,?-1", "ABC2",  "DEF3", "GHI4",
                                         "JKL5", "MNO6",  "PQRS7", "TUV8", "WXYZ9"};
    unsigned n = strlen(text), letter = 0;
    uint32_t at = 0;
    KEY_Code_t previous = KEY_INVALID;
    KEY_Code_t last = KEYBOARD_GetKey();
    UI_StatusClear();
    GUI_DisplaySmallest("APRS", 2, 1, true, true);
    ST7565_BlitStatusLine();
    for (;;) {
        UI_DisplayClear();
        draw_editor_title(title);
        unsigned first_row = 0;
#ifdef ENABLE_K10_ZH
        if (!LCD_IS_ENGLISH && n >= 54)
            first_row = n / 18 - 2;
        char hint[32];
        sprintf(hint, "APRS  *:DEL  >:NEXT   %u/%u", n, limit);
        UI_StatusClear();
        GUI_DisplaySmallest(hint, 2, 1, true, true);
        ST7565_BlitStatusLine();
#endif
        for (unsigned start = first_row * 18; start < n; start += 18) {
            char line[19];
            unsigned take = n - start > 18 ? 18 : n - start;
            memcpy(line, text + start, take);
            line[take] = 0;
#ifdef ENABLE_K10_ZH
    if (!LCD_IS_ENGLISH) {
            ZH_Draw(line, 2, 0, 12 + (start / 18 - first_row) * 10, 6);
    } else
#endif
    {
            UI_PrintStringSmallNormal(line, 2, 0, 1 + start / 18);
    }
        }
        /* Keep the insertion point visible even on an empty field. */
#ifdef ENABLE_K10_ZH
    if (!LCD_IS_ENGLISH) {
        unsigned cursor_y = 21 + (n / 18 - first_row) * 10;
        for (unsigned x = 0; x < 3; ++x)
            gFrameBuffer[cursor_y / 8][2 + (n % 18) * 6 + x] |= 1u << (cursor_y % 8);
        ZH_Draw(action, 0, 127, 44, 6);
    } else
#endif
    {
        gFrameBuffer[1 + n / 18][2 + (n % 18) * FONT_SMALL_PITCH] |= 0x60;
        UI_PrintStringSmallNormal(LCD_STR("* Delete   > Next", "*删除  >下一字"), 0, 127, 5);
        UI_PrintStringSmallNormal(action, 0, 127, 6);
    }
        ST7565_BlitFullScreen();
        KEY_Code_t key;
        do {
            SYSTEM_DelayMs(10);
            K10_GPS_Service10ms();
            key = KEYBOARD_GetKey();
            if (key == KEY_INVALID)
                last = key;
        } while (key == last);
        last = key;
        if (key == KEY_EXIT)
            return false;
        if (key == KEY_MENU && n)
            return true;
        if (key == KEY_STAR && n)
            text[--n] = 0;
        if (key > KEY_9) {
            previous = KEY_INVALID;
            continue;
        }
        uint32_t now = SCHEDULER_GetTick10ms();
        if (key == previous && now - at < 80 && n) {
            letter = (letter + 1) % strlen(groups[key]);
        } else {
            if (n == limit)
                continue;
            n++;
            letter = 0;
        }
        text[n - 1] = groups[key][letter];
        text[n] = 0;
        previous = key;
        at = now;
    }
}

static const char *edit_call(struct profile *p)
{
    char call[7];
    strcpy(call, p->call);
    if (!edit_text(LCD_STR("Source callsign", "本机呼号"), call, 6, LCD_STR("MENU Save  EXIT Back", "MENU保存  EXIT返回")))
        return LCD_STR("Listening", "接收中");
    for (unsigned i = 0; call[i]; i++)
        if (!aprs_call_char(call[i]))
            return LCD_STR("Invalid callsign", "呼号无效");
    strcpy(p->call, call);
    save_profile();
    return LCD_STR("Call saved", "呼号已存");
}

static const char *send_message(const struct profile *p)
{
    if (!p->call[0])
        return LCD_STR("Set callsign (1)", "按1设置呼号");
    char to[10] = "", text[68] = "";
    if (!edit_text(LCD_STR("To: call-SSID", "目标呼号"), to, 9, LCD_STR("MENU Next  EXIT Back", "MENU继续  EXIT返回")) ||
        !edit_text(LCD_STR("Message", "消息正文"), text, 67, LCD_STR("MENU Send  EXIT Back", "MENU发送  EXIT取消")))
        return LCD_STR("Listening", "接收中");
    uint8_t frame[96]; /* 16 header + 11 addressee + 67 text + 2 FCS */
    unsigned len = aprs_message_frame(frame, p->call, to, text);
    return len ? transmit(frame, len) : LCD_STR("Invalid address", "地址无效");
}

void K10_APRS_Page(void)
{
    load_profile();
    const uint8_t old_vfo = gEeprom.RX_VFO;
    VFO_Info_t *old_rx = gRxVfo, *old_current = gCurrentVfo;
    gEeprom.RX_VFO = gEeprom.TX_VFO;
    gCurrentVfo = gRxVfo = gTxVfo;
    RADIO_SetupRegisters(true);
    BK4819_SetAF(BK4819_AF_FM);
    const uint32_t ranks = ADC1->SQR3, sampling = ADC1->SMPR3;
    LL_ADC_SetChannelSamplingTime(ADC1, LL_ADC_CHANNEL_9, LL_ADC_SAMPLINGTIME_41CYCLES_5);
    LL_ADC_REG_SetSequencerRanks(ADC1, LL_ADC_REG_RANK_1, LL_ADC_CHANNEL_9);
    K10_GPS_PagePower(true);
    struct aprs_demodulator rx = {0};
    struct aprs_packet packet = {0};
    unsigned offset = 0;
    const char *status = LCD_STR("Listening", "接收中");
    show(&profile, &packet, offset, status);
    KEY_Code_t last = KEYBOARD_GetKey();
    uint32_t deadline = SCHEDULER_Cycles(), poll = SCHEDULER_GetTick10ms();
    uint32_t serviced = poll;
    const uint32_t cycles_per_sample = SystemCoreClock / 8000;
    int32_t dc = 2048 * 256;
    for (;;) {
        deadline += cycles_per_sample;
        while ((int32_t)(SCHEDULER_Cycles() - deadline) < 0) {
        }
        LL_ADC_REG_StartConversionSWStart(ADC1);
        while (!LL_ADC_IsActiveFlag_EOS(ADC1)) {
        }
        int sample = LL_ADC_REG_ReadConversionData12(ADC1);
        dc += sample - (dc >> 8);
        if (aprs_receive_sample(&rx, sample - (dc >> 8), &packet)) {
            offset = 0;
            status = LCD_STR("Received", "已收到");
            show(&profile, &packet, offset, status);
            deadline = SCHEDULER_Cycles();
        }
        uint32_t now = SCHEDULER_GetTick10ms();
        if (now == serviced)
            continue;
        serviced = now;
        K10_GPS_Service10ms();
        if (now - poll < 5 || (rx.active && rx.length && now - poll < 50))
            continue;
        poll = now;
        KEY_Code_t key = KEYBOARD_GetKey();
        if (key != last && key != KEY_INVALID) {
            if (key == KEY_EXIT)
                break;
            if (key == KEY_1)
                status = edit_call(&profile);
            if (key == KEY_4)
                status = send_message(&profile);
            if (key == KEY_UP && offset + LCD_TEXT(36,20) < strlen(packet.text))
                offset += 18;
            if (key == KEY_DOWN && offset >= 18)
                offset -= 18;
            if (key == KEY_2) {
                if (!profile.saved && !profile.lat[0]) status = edit_position();
                else {
                    profile.saved = !profile.saved;
                    save_profile();
                    status = LCD_STR("Source selected", "来源已选");
                }
            }
            if (key == KEY_3) status = edit_position();
            if (key == KEY_5) {
                profile.interval = (profile.interval + 1) % sizeof(minutes);
                profile.frequency = gTxVfo->pTX->Frequency;
                last_beacon = now;
                save_profile();
                status = profile.interval ? LCD_STR("Beacon timer on", "定时发送") :
                                            LCD_STR("Beacon timer off", "定时关闭");
            }
            if (key == KEY_PTT)
                status = send_position(&profile);
            show(&profile, &packet, offset, status);
            key = KEYBOARD_GetKey();
        }
        if (key == KEY_INVALID && !(rx.active && rx.length)) {
            const char *result = beacon_due(true);
            if (result) show(&profile, &packet, offset, result);
        }
        last = key;
        deadline = SCHEDULER_Cycles();
    }
    ADC1->SMPR3 = sampling;
    ADC1->SQR3 = ranks;
    K10_GPS_PagePower(false);
    gEeprom.RX_VFO = old_vfo;
    gRxVfo = old_rx;
    gCurrentVfo = old_current;
    RADIO_SetupRegisters(true);
    while (KEYBOARD_GetKey() != KEY_INVALID)
        SYSTEM_DelayMs(10);
    gUpdateStatus = gUpdateDisplay = true;
}
