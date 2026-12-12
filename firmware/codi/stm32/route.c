// SPDX-License-Identifier: GPL-2.0-only
// Right connector data switch only. VBUS and role belong to the Linux driver.
#include "board.h"

static void select_line(uint16_t pin, GPIO_PinState level)
{
    GPIO_InitTypeDef config = {
        .Pin = pin, .Mode = GPIO_MODE_OUTPUT_PP, .Pull = GPIO_NOPULL,
        .Speed = GPIO_SPEED_FREQ_VERY_HIGH
    };
    HAL_GPIO_Init(GPIOC, &config);
    HAL_Delay(2);
    HAL_GPIO_WritePin(GPIOC, pin, level);
}

// Called by the main UART loop, never the ISR. Session 1 carries a BE u16.
void route_packet(uint32_t session, const uint8_t *data, uint32_t len)
{
    if (session != 1 || len != 2 || data[0] || data[1] > 2) return;
    __HAL_RCC_GPIOC_CLK_ENABLE();
    if (data[1]) {
        select_line(GPIO_PIN_0, GPIO_PIN_SET);
    } else {
        select_line(GPIO_PIN_0, GPIO_PIN_RESET);
        HAL_Delay(2);
        select_line(GPIO_PIN_1, GPIO_PIN_RESET);
    }
}
