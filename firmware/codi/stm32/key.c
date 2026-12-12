// SPDX-License-Identifier: GPL-2.0-only
// Read only. No drive on the companion line or reset on long press.
#include "board.h"
void key_init(void)
{
    __HAL_RCC_GPIOC_CLK_ENABLE();
    GPIO_InitTypeDef key = {
        .Pin = GPIO_PIN_13, .Mode = GPIO_MODE_INPUT, .Pull = GPIO_NOPULL
    };
    HAL_GPIO_Init(GPIOC, &key);
}

bool key_pressed(void)
{
    return HAL_GPIO_ReadPin(GPIOC, GPIO_PIN_13) == GPIO_PIN_SET;
}
