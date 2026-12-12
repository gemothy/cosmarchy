#pragma once
#include <stdint.h>
enum { IDLE, CHARGE, MESSAGE, SLEEP };
enum { CAT, COSMORCA };
typedef struct {int hour,minute,level,charging,companion;} Status;
int accept_frame(Status *, const uint8_t *, unsigned);
void render(uint16_t *pixels, const Status *, int scene, unsigned tick);
