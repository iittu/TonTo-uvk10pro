/* UV-K10 Pro built-in GNSS (CASIC AT6558-class module).
 *
 * Hardware (stock 8.02.16): module power = BK4829 GPIO6, NMEA on USART1
 * (PA9/PA10, shared with the K-port programming cable). The module talks at
 * 9600 baud (measured 2026-12-05: at 115200 only 0x00 bytes arrive, so no
 * sentence was ever parsed). Like stock, 1 s after power-on it gets
 * "$PCAS03,1,1,1,0,1,1,1,1*03" (no GSV, so 9600 is never full). USART1
 * goes back to 38400 for the K port when GPS is off.
 *
 * This is a modal status page opened with the K10 beacon key on the main
 * screen: GPS powered and USART1 at 9600 while it is open, RMC/GGA parsed
 * from the USART1 RX DMA ring, EXIT (or the beacon key again) leaves and
 * restores 38400 so the K-port programming protocol works again.
 * Soft power-off still works here through the SysTick fallback (board.c). */

#include "ui/language.h"
#include <string.h>
#include "app/k10_clock.h"
#include "app/k10_gps.h"
#include "driver/bk4819.h"
#include "driver/keyboard.h"
#include "driver/st7565.h"
#include "driver/system.h"
#include "driver/uart.h"
#include "driver/si4732.h"
#include "external/printf/printf.h"
#include "misc.h"
#include "settings.h"
#include "scheduler.h"
#include "ui/helper.h"
#include "ui/ui.h"
#include "py32f071_ll_dma.h"

#define GPS_DMA_CHANNEL LL_DMA_CHANNEL_2   /* same channel as driver/uart.c */

typedef struct {
    char time[9];      /* hh:mm:ss */
    char date[9];      /* dd/mm/yy */
    char lat[13];      /* ddmm.mmmmm N */
    char lon[14];      /* dddmm.mmmmm E */
    char alt[9];       /* metres */
    char sats[3];
    char valid;        /* RMC status 'A' / 'V' */
    uint32_t sentences;
} gps_info_t;

static gps_info_t gGps;
static uint32_t lastRmc, lastFixReport;
static bool reportedFix;
static bool pagePower;
static bool       gSi;   /* Si4732 fitted (detected when the page opens) */
static char       gLine[96];
static uint8_t    gLineLen;

static unsigned decimal_pair(const char *p)
{
    return (unsigned)((p[0] - '0') * 10 + p[1] - '0');
}

static void sync_clock(void)
{
    const unsigned d = decimal_pair(gGps.date);
    const unsigned m = decimal_pair(gGps.date + 3);
    const unsigned y = decimal_pair(gGps.date + 6) + 2000;
    if (m < 1 || m > 12 || d < 1 || d > 31 || y < 2024 || y > 2099)
        return;
    K10_Clock_FromGps(K10_Clock_DateUtc(y, m, d) + decimal_pair(gGps.time) * 3600u +
                      decimal_pair(gGps.time + 3) * 60u + decimal_pair(gGps.time + 6));
}

static uint8_t hexval(char c)
{
    if (c >= '0' && c <= '9') return (uint8_t)(c - '0');
    if (c >= 'A' && c <= 'F') return (uint8_t)(c - 'A' + 10);
    return 0xFF;
}

/* Copy NMEA field n (0 = talker+type) of the current line into dst. */
static unsigned field(unsigned n, char *dst, unsigned size)
{
    const char *p = gLine;
    while (n && *p) { if (*p++ == ',') n--; }
    unsigned i = 0;
    while (*p && *p != ',' && *p != '*' && i + 1 < size) dst[i++] = *p++;
    dst[i] = 0;
    return i;
}

/* "hhmmss..." -> "hh:mm:ss" (sep ':') or "ddmmyy" -> "dd/mm/yy" */
static void split3(char *dst, const char *f, char sep)
{
    dst[0] = f[0]; dst[1] = f[1]; dst[2] = sep;
    dst[3] = f[2]; dst[4] = f[3]; dst[5] = sep;
    dst[6] = f[4]; dst[7] = f[5]; dst[8] = 0;
}

static void parse_line(void)
{
    /* checksum: "$....*hh" */
    char *star = strchr(gLine, '*');
    if (gLine[0] != '$' || !star || hexval(star[1]) > 15 || hexval(star[2]) > 15)
        return;
    uint8_t sum = 0;
    for (const char *p = gLine + 1; p < star; p++) sum ^= (uint8_t)*p;
    if (sum != (uint8_t)(hexval(star[1]) << 4 | hexval(star[2])))
        return;

    const char *type = gLine + 3;   /* skip "$GN" / "$GP" / "$BD" */
    char f[16], h[3];

    if (memcmp(type, "RMC", 3) == 0) {
        const bool hasTime = field(1, f, sizeof(f)) >= 6;
        if (hasTime)
            split3(gGps.time, f, ':');
        field(2, f, sizeof(f));
        gGps.valid = f[0];
        lastRmc = SCHEDULER_GetTick10ms();
        gGps.lat[0] = gGps.lon[0] = 0;
        field(3, f, 11); field(4, h, sizeof(h));
        if (f[0] && (h[0]=='N' || h[0]=='S') && !h[1])
            sprintf(gGps.lat, "%s %c", f, h[0]);
        field(5, f, 12); field(6, h, sizeof(h));
        if (f[0] && (h[0]=='E' || h[0]=='W') && !h[1])
            sprintf(gGps.lon, "%s %c", f, h[0]);
        if (!gGps.lat[0] || !gGps.lon[0]) gGps.valid = 'V';
        const bool hasDate = field(9, f, sizeof(f)) >= 6;
        if (hasDate)
            split3(gGps.date, f, '/');
        reportedFix = gGps.valid == 'A';
        lastFixReport = lastRmc;
        gGps.sentences++;
        // The GPS page consumes NMEA too, while the main scheduler is paused.
        if (reportedFix && hasTime && hasDate)
            sync_clock();
    } else if (memcmp(type, "GGA", 3) == 0) {
        field(6, f, sizeof(f)); /* GGA fix quality, zero means lost */
        reportedFix = f[0] >= '1' && f[0] <= '5' && !f[1];
        lastFixReport = SCHEDULER_GetTick10ms();
        field(7, gGps.sats, sizeof(gGps.sats));
        field(9, gGps.alt, sizeof(gGps.alt));
        gGps.sentences++;
    }
}

static void feed(uint8_t c)
{
    if (c == '$') gLineLen = 0;
    if (c == '\r' || c == '\n') {
        if (gLineLen) {
            gLine[gLineLen] = 0;
            parse_line();
        }
        gLineLen = 0;
        return;
    }
    if (gLineLen < sizeof(gLine) - 1)
        gLine[gLineLen++] = (char)c;
}

#ifdef ENABLE_K10_ZH
#include "ui/k10_zh.h"
static bool details_page;
#endif

static void draw(bool on)
{
    char s[36];
    UI_DisplayClear();
    (void)on;
#ifdef ENABLE_K10_ZH
    if (!LCD_IS_ENGLISH) {
    UI_StatusClear();
    sprintf(s, "GPS %s   < >   %s", gSetting_k10_gps ? "ON" : "PAGE", details_page ? "2/2" : "1/2");
    GUI_DisplaySmallest(s, 2, 1, true, true);
    ST7565_BlitStatusLine();
    const bool fix = K10_GPS_HasFix();
    if (details_page) {
        ZH_Draw(LCD_STR("GPS details", "定位详情"), 0, 127, 0, 6);
        sprintf(s, "UTC %s %s", gGps.time[0] ? gGps.time : "--:--:--", gGps.date);
        ZH_Draw(s, 1, 0, 14, 6);
        sprintf(s, "NMEA %u   SI4732 %s", (unsigned)gGps.sentences, gSi ? "+" : "-");
        ZH_Draw(s, 1, 0, 28, 6);
        ZH_Draw(gSetting_k10_gps ? LCD_STR("* GPS OFF   EXIT", "*关闭定位  EXIT") : LCD_STR("* GPS ON   EXIT", "*开启定位  EXIT"), 0, 127, 43, 6);
    } else {
        ZH_Draw(fix ? LCD_STR("GPS fix", "已定位") : LCD_STR("No GPS fix", "未定位"), 0, 127, 0, 6);
        sprintf(s, LCD_STR("Lat  %s", "纬度  %s"), fix && gGps.lat[0] ? gGps.lat : "-");
        ZH_Draw(s, 2, 0, 14, 6);
        sprintf(s, LCD_STR("Lon  %s", "经度  %s"), fix && gGps.lon[0] ? gGps.lon : "-");
        ZH_Draw(s, 2, 0, 28, 6);
        sprintf(s, LCD_STR("Alt %sm", "海拔 %sm"), gGps.alt[0] ? gGps.alt : "-");
        ZH_Draw(s, 2, 0, 43, 6);
        sprintf(s, LCD_STR("S %s", "星 %s"), gGps.sats[0] ? gGps.sats : "-");
        ZH_Draw(s, 95, 0, 43, 6);
    }
        ST7565_BlitFullScreen();
        return;
    }
#endif
    sprintf(s, "GPS %s  %s", gSetting_k10_gps ? LCD_STR("ON", "开") : LCD_STR("PAGE", "查看"),
            K10_GPS_HasFix() ? LCD_STR("FIX", "已定位") : (gGps.sentences ? LCD_STR("NO FIX", "未定位") : "--"));
    UI_PrintStringSmallBold(s, 0, 0, 0);
    sprintf(s, "UTC %s %s", gGps.time[0] ? gGps.time : "--:--:--", gGps.date);
    UI_PrintStringSmallNormal(s, 0, 0, 1);
    sprintf(s, LCD_STR("LAT %s", "纬度 %s"), K10_GPS_HasFix() && gGps.lat[0] ? gGps.lat : "-");
    UI_PrintStringSmallNormal(s, 0, 0, 2);
    sprintf(s, LCD_STR("LON %s", "经度 %s"), K10_GPS_HasFix() && gGps.lon[0] ? gGps.lon : "-");
    UI_PrintStringSmallNormal(s, 0, 0, 3);
    sprintf(s, LCD_STR("ALT %sm SAT %s", "海拔 %sm 星数 %s"), gGps.alt[0] ? gGps.alt : "-", gGps.sats[0] ? gGps.sats : "-");
    UI_PrintStringSmallNormal(s, 0, 0, 4);
    sprintf(s, "NMEA %u  SI4732 %s", (unsigned)gGps.sentences, gSi ? LCD_STR("YES", "有") : LCD_STR("NO", "无"));
    UI_PrintStringSmallNormal(s, 0, 0, 5);
    UI_PrintStringSmallNormal(gSetting_k10_gps ? LCD_STR("* GPS OFF  EXIT", "* 关闭定位 EXIT") : LCD_STR("* GPS ON   EXIT", "* 开启定位 EXIT"), 0, 0, 6);

    ST7565_BlitFullScreen();
}

/* ---- background service: the "GPS" setting keeps the module on ---- */
static uint8_t bootTicks;
static bool    gApplied;        /* hardware state currently applied */
static uint8_t gRd;             /* our read index in the USART1 RX DMA ring */

static void apply(bool on)
{
    if (on == gApplied)
        return;
    gApplied = on;
    bootTicks = on ? 100 : 0;
    gUpdateStatus = true;
    K10_GpsPower(on);
    UART_SetBaudRate(on ? 9600 : 38400);     /* GPS 9600 / K-port programming 38400 */
    gRd = (uint8_t)(sizeof(UART_DMA_Buffer) - LL_DMA_GetDataLength(DMA1, GPS_DMA_CHANNEL));
    if (on) {
        reportedFix = false;
        memset(&gGps, 0, sizeof(gGps));
        gLineLen = 0;
    }
}

static void drain(void)
{
    const uint8_t wr = (uint8_t)(sizeof(UART_DMA_Buffer) - LL_DMA_GetDataLength(DMA1, GPS_DMA_CHANNEL));
    while (gRd != wr)
        feed(UART_DMA_Buffer[gRd++]);
}

void K10_GPS_SetEnabled(bool on)
{
    gSetting_k10_gps = on;
    apply(on);
}

K10_GpsState K10_GPS_State(void)
{
    if (!gApplied) return GPS_OFF;
    if (!gGps.sentences) return GPS_STARTING;
    return reportedFix && SCHEDULER_GetTick10ms() - lastFixReport < 1500 ? GPS_LOCKED : GPS_SEARCHING;
}

bool K10_GPS_HasFix(void)
{
    return gApplied && reportedFix && gGps.valid == 'A' && SCHEDULER_GetTick10ms() - lastRmc < 1500;
}

/* APRS position "ddmm.mmN" / "dddmm.mmE" from the last RMC (fix only) */
bool K10_GPS_AprsPos(char lat[9], char lon[10])
{
    if (!K10_GPS_HasFix() || strlen(gGps.lat) < 9 || strlen(gGps.lon) < 10)
        return false;
    /* gGps.lat = "ddmm.mmmm N", gGps.lon = "dddmm.mmmm E" */
    memcpy(lat, gGps.lat, 7);  lat[7] = gGps.lat[strlen(gGps.lat) - 1];  lat[8] = 0;
    memcpy(lon, gGps.lon, 8);  lon[8] = gGps.lon[strlen(gGps.lon) - 1];  lon[9] = 0;
    return lat[4] == '.' && lon[5] == '.';
}

/* own position in microdegrees (fix only) */
bool K10_GPS_Pos(int32_t *lat_ude, int32_t *lon_ude)
{
    char la[9], lo[10];
    if (!K10_GPS_AprsPos(la, lo))
        return false;
    return K10_GPS_ParseAprs(la, lo, lat_ude, lon_ude);
}

/* "ddmm.mmN" / "dddmm.mmE" -> microdegrees */
bool K10_GPS_ParseAprs(const char *la, const char *lo, int32_t *lat_ude, int32_t *lon_ude)
{
    if (la[4] != '.' || lo[5] != '.' || (la[7] != 'N' && la[7] != 'S') || (lo[8] != 'E' && lo[8] != 'W'))
        return false;
    for (unsigned i = 0; i < 8; i++) {
        if (i < 7 && i != 4 && (la[i] < '0' || la[i] > '9')) return false;
        if (i != 5 && (lo[i] < '0' || lo[i] > '9')) return false;
    }
    if (la[2] > '5' || lo[3] > '5') return false;
    #define D(c) ((c) - '0')
    int32_t a = (D(la[0]) * 10 + D(la[1])) * 1000000 + ((D(la[2]) * 1000 + D(la[3]) * 100 + D(la[5]) * 10 + D(la[6])) * 10000) / 60;
    int32_t b = (D(lo[0]) * 100 + D(lo[1]) * 10 + D(lo[2])) * 1000000 + ((D(lo[3]) * 1000 + D(lo[4]) * 100 + D(lo[6]) * 10 + D(lo[7])) * 10000) / 60;
    #undef D
    if (a > 90000000 || b > 180000000) return false;
    *lat_ude = la[7] == 'S' ? -a : a;
    *lon_ude = lo[8] == 'W' ? -b : b;
    return true;
}

void K10_GPS_Service10ms(void)
{
#ifdef ENABLE_FEAT_F4HWN_SLEEP
    apply(pagePower || (gSetting_k10_gps && !gWakeUp));      /* follows the menu / side-key setting, off in deep sleep */
#else
    apply(pagePower || gSetting_k10_gps);      /* follows the menu / side-key setting */
#endif
    if (gApplied) {
        if (bootTicks && --bootTicks == 0) {
            static const char pcas[] = "$PCAS03,1,1,1,0,1,1,1,1*03\r\n";
            UART_Send(pcas, sizeof(pcas) - 1);
        }
        drain();
    }
    {   /* status-bar "G" icon: redraw when NMEA starts or the fix changes */
        static uint8_t shown = 0xFF;
        const uint8_t now = K10_GPS_State();
        if (now != shown) { shown = now; gUpdateStatus = true; }
    }
}

/* Status page. With the GPS setting off the module is powered only while the
 * page is open; '*' toggles the setting itself (saved). */
void K10_GPS_PagePower(bool on)
{
    pagePower = on;
    K10_GPS_Service10ms();
}

void K10_GPS_Page(void)
{
    KEY_Code_t last = KEYBOARD_Poll();       /* the key that opened us is still down */
    bool beacon_was = true, armed = false;   /* opened by a beacon-key press */
    uint8_t tick = 0;

#ifdef ENABLE_K10_ZH
    details_page = false;
#endif
    gSi = SI4732_Detect();
    K10_GPS_PagePower(true);
    draw(true);

    for (;;) {
        K10_GPS_Service10ms();
        SYSTEM_DelayMs(10);

        /* keys act on release */
        const KEY_Code_t key = KEYBOARD_Poll();
        const bool beacon = KEYBOARD_K10BeaconDown();
        if (key != last) {
            if (key == KEY_INVALID) {
                if (last == KEY_EXIT)
                    break;
#ifdef ENABLE_K10_ZH
                if (!LCD_IS_ENGLISH && (last == KEY_UP || last == KEY_DOWN)) {
                    details_page = !details_page;
                    draw(true);
                }
#endif
                if (last == KEY_STAR) {
                    gSetting_k10_gps = !gSetting_k10_gps;
                    SETTINGS_SaveSettings();
                    draw(true);
                }
            }
            last = key;
        }
        if (beacon_was && !beacon) {   /* beacon key released: the first one is the opening press */
            if (armed)
                break;
            armed = true;
        }
        beacon_was = beacon;

        if (++tick >= 50) {          /* redraw twice a second */
            tick = 0;
            draw(true);
        }
    }

    gUpdateStatus = true;
    K10_GPS_PagePower(false);         /* back to the saved setting */
}

/* ------------------------------------------------ position for the apps */
static bool    gPhoneValid;
static int32_t gPhoneLat, gPhoneLon;     /* microdegrees */

static int32_t ddmm_to_ude(uint32_t v)   /* ddmm.mmmm x 10000 -> microdegrees */
{
    return (int32_t)((v / 1000000u) * 1000000u + (v % 1000000u) * 10u / 6u);
}

void K10_GPS_SetPhonePos(uint32_t lat, char ns, uint32_t lon, char ew)
{
    if (lat > 90000000u || lon > 180000000u)
        return;
    gPhoneLat = ddmm_to_ude(lat);
    gPhoneLon = ddmm_to_ude(lon);
    if (ns == 'S') gPhoneLat = -gPhoneLat;
    if (ew == 'W') gPhoneLon = -gPhoneLon;
    gPhoneValid = true;
}

bool K10_GPS_AppPos(int32_t *lat_cas, int32_t *lon_cas)
{
    int32_t la, lo;
    if (!K10_GPS_Pos(&la, &lo)) {
        if (!gPhoneValid)
            return false;
        la = gPhoneLat;
        lo = gPhoneLon;
    }
    *lat_cas = la / 25 * 9 + (la % 25) * 9 / 25;   /* x 0.36 without overflow */
    *lon_cas = lo / 25 * 9 + (lo % 25) * 9 / 25;
    return true;
}
