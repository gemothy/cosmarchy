// Test the same supervisor code against a synthetic HAL, including tick wrap.
#include <assert.h>
#include <stdlib.h>
#include "board.h"

typedef struct {
    int Instance;
    struct { int Prescaler, Reload, Window; } Init;
} IWDG_HandleTypeDef;
enum { IWDG=1, IWDG_WINDOW_DISABLE=4095, IWDG_PRESCALER_64=64, HAL_OK=0,
       DSI_DCS_SHORT_PKT_WRITE_P0=5 };
static uint32_t now;
static bool blocked, reset;
static int feeds, hdsi, display;
#define __HAL_RCC_GET_FLAG(x) reset
#define __HAL_RCC_CLEAR_RESET_FLAGS() (reset=false)
uint32_t HAL_GetTick(void) { return now; }
bool panel_refresh_busy(void) { return blocked; }
static void fatal(void) { abort(); }
static int HAL_IWDG_Init(IWDG_HandleTypeDef *t) {
    assert(t->Instance==IWDG && t->Init.Window==4095);
    assert(t->Init.Prescaler==64 && t->Init.Reload==3999);
    return HAL_OK;
}
static int HAL_IWDG_Refresh(IWDG_HandleTypeDef *t) {
    assert(t->Instance==IWDG);
    feeds++;
    return HAL_OK;
}
static int HAL_DSI_ShortWrite(int *handle,int channel,int type,int reg,int value) {
    assert(handle==&hdsi && channel==0 && type==5 && value==0);
    display=reg;
    return HAL_OK;
}
#include "../stm32/supervisor.c"
int main(int argc, char **argv) {
    (void)argv;
    reset = argc==2;
    now = UINT32_MAX-310;
    supervisor_capture();
    assert(!reset && supervisor_degraded()==(argc==2));
    supervisor_start();
    if (argc==1) {
        display_enable(false); assert(display==0x28);
        display_enable(true); assert(display==0x29);
    }
    blocked=true;
    for (unsigned i=0;i<=499;i++,now++) supervisor_poll();
    assert(feeds==1);
    blocked=false;
    supervisor_poll();
    assert(feeds==2);
    blocked=true;
    for (unsigned i=0;i<=1000;i++,now++) supervisor_poll();
    assert(feeds==(argc==2?6:3));
    blocked=false;
    now+=1000;
    supervisor_poll();
    assert(feeds==(argc==2?7:3));
}
