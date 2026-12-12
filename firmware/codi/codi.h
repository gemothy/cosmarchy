#pragma once
#include <stdint.h>
enum { IDLE, CHARGE, PLAY, SLEEP };
enum { CAT, COSMORCA };
typedef struct {int hour,minute,level,charging,companion;} Status;
int accept_frame(Status *, const uint8_t *, unsigned);
void render(uint16_t *pixels, const Status *, int scene, unsigned tick);
void render_call(uint16_t *,const Status *,unsigned phase,unsigned seconds,unsigned tick,unsigned hold,const char *caller);
void render_reaction(uint16_t *,const Status *,int scene,unsigned tick,unsigned elapsed_ms);
