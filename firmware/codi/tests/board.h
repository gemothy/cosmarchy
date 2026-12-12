#pragma once
#include <stdint.h>
#include <stdbool.h>
#define PANEL_WIDTH 240
#define PANEL_HEIGHT 536
extern uint16_t panel_fb[], panel_fb2[];
uint32_t HAL_GetTick(void);
void panel_set_brightness(uint8_t);
bool panel_refresh_busy(void);
void panel_present(const void *);
bool touch_read(uint16_t *, uint16_t *);
void key_init(void);
bool key_pressed(void);
void display_enable(bool);
void call_action(uint32_t, uint8_t);
bool touch_valid(void);
