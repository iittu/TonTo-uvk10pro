/* Olafi FFSK overlay tools. SPDX-License-Identifier: Apache-2.0 */
#ifndef PAGER_FSK_H
#define PAGER_FSK_H
#include "../app_api.h"

enum {
    FSK_TX_DONE = 0x8000u,
    FSK_RX_DONE = 0x2000u,
    FSK_RX_FIFO = 0x1000u,
    FSK_RX_SYNC = 0x0002u
};

static inline uint16_t olafi_irq(const app_api_t *api)
{
    if (!(api->bk_read(0x0c) & 1u))
        return 0;
    api->bk_write(0x02, 0);
    return api->bk_read(0x02);
}

static inline void olafi_fsk_stop(const app_api_t *api)
{
    api->bk_write(0x59, 0);
    api->bk_write(0x58, 0);
    api->bk_write(0x70, 0);
    api->bk_write(0x3f, 0);
    api->bk_write(0x02, 0);
}

#endif
