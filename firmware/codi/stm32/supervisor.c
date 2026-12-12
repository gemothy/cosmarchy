// SPDX-License-Identifier: GPL-2.0-only
#include "board.h"

// After a watchdog reset leave the display path quiescent until a fresh reset.
// Capture the reason before RCC or HAL initialization can clear it.
static bool degraded, waiting, stalled;
static uint32_t busy_since, last_feed;
static IWDG_HandleTypeDef timer;

bool supervisor_degraded(void) { return degraded; }

void supervisor_capture(void)
{
    degraded = __HAL_RCC_GET_FLAG(RCC_FLAG_IWDGRST) != 0;
    __HAL_RCC_CLEAR_RESET_FLAGS();
}

void supervisor_start(void)
{
    timer.Instance = IWDG;
    timer.Init.Prescaler = IWDG_PRESCALER_64;
    timer.Init.Reload = 3999; // nominal 8 s at 32 kHz
    timer.Init.Window = IWDG_WINDOW_DISABLE;
    if (HAL_IWDG_Init(&timer) != HAL_OK) fatal();
    last_feed = HAL_GetTick();
}

// Run after link_poll and *before* ui_poll can queue another transfer.
// Never refresh from an interrupt. A wedged UI must not look alive.
void supervisor_poll(void)
{
    uint32_t now = HAL_GetTick();
    if (stalled) return;
    if (!degraded && panel_refresh_busy()) {
        if (!waiting) busy_since = now;
        waiting = true;
        if (now - busy_since >= 500) {
            stalled = true;
            return;
        }
    } else {
        waiting = false;
    }
    if (now - last_feed >= 250) {
        if (HAL_IWDG_Refresh(&timer) != HAL_OK) fatal();
        last_feed = now;
    }
}

void display_enable(bool enable)
{
    if (HAL_DSI_ShortWrite(&hdsi, 0, DSI_DCS_SHORT_PKT_WRITE_P0,
                           enable ? 0x29 : 0x28, 0) != HAL_OK)
        fatal();
}
