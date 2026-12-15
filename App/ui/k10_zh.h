#pragma once
#include <stdbool.h>
#include <stdint.h>

bool ZH_IsPair(const uint8_t *p);
bool ZH_HasText(const char *text);
unsigned ZH_Width(const char *text, unsigned ascii_pitch);
unsigned ZH_WidthSmall(const char *text, unsigned ascii_pitch);
void ZH_Draw(const char *text, unsigned x, unsigned end, unsigned y, unsigned ascii_pitch);
void ZH_DrawSmall(const char *text, unsigned x, unsigned end, unsigned y, unsigned ascii_pitch);
