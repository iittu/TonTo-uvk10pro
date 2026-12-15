#pragma once

/* LCD_TEXT selects the build's display geometry. LCD_STR selects live text. */
#ifdef ENABLE_K10_ZH
#define LCD_TEXT(english, chinese) LCD_STR(english, chinese)
#ifdef APP_K10
#define LCD_IS_ENGLISH (*A->ui_english)
#else
#include <stdint.h>
extern uint8_t gK10English, gK10EnglishPreference;
void ZH_RefreshLanguage(void);
#define LCD_IS_ENGLISH gK10English
#endif
#define LCD_STR(english, chinese) (LCD_IS_ENGLISH ? (english) : (chinese))
#include "k10_label_keys.h"
#define LCD_LABEL(id, english, chinese) K10_KEY_##id
#else
#define LCD_IS_ENGLISH 1
#define LCD_TEXT(english, chinese) english
#define LCD_STR(english, chinese) english
#define LCD_LABEL(id, english, chinese) english
#endif

/* Use only for tables of LCD_LABEL keys (or empty entries). The destination
 * buffer still needs the full decoded size for both languages. */
#if defined(ENABLE_K10_ZH) && !defined(ENABLE_FEAT_F4HWN_FW_ASSETS)
#define LCD_LABEL_STORAGE(size) 3u  /* two-byte key plus NUL */
#else
#define LCD_LABEL_STORAGE(size) (size)
#endif
