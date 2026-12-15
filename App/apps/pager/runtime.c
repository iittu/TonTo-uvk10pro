/* Freestanding memory operations used by the Olafi ARM overlays. */
#include <stddef.h>
void *memset(void *dest, int value, size_t size)
{
    unsigned char *out = dest;
    for (size_t i = 0; i < size; ++i) out[i] = (unsigned char)value;
    return dest;
}
void *memcpy(void *dest, const void *src, size_t size)
{
    unsigned char *out = dest;
    const unsigned char *in = src;
    for (size_t i = 0; i < size; ++i) out[i] = in[i];
    return dest;
}
