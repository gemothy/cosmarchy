#include <assert.h>
#include <string.h>
#include "board.h"
typedef struct { unsigned Pin, Mode, Pull, Speed; } GPIO_InitTypeDef;
typedef enum { GPIO_PIN_RESET, GPIO_PIN_SET } GPIO_PinState;
enum {GPIOC=3, GPIO_PIN_0=1, GPIO_PIN_1=2, GPIO_MODE_OUTPUT_PP=1, GPIO_NOPULL=0, GPIO_SPEED_FREQ_VERY_HIGH=3};
static char logbuf[64];
static unsigned cursor;
static void record(char op) { assert(cursor < sizeof(logbuf)-1); logbuf[cursor++] = op; }
#define __HAL_RCC_GPIOC_CLK_ENABLE() record('C')
static void HAL_GPIO_Init(int port, GPIO_InitTypeDef *cfg) {
    assert(port==GPIOC && cfg->Mode==1 && cfg->Pull==0 && cfg->Speed==3);
    assert(cfg->Pin==1 || cfg->Pin==2);
    record(cfg->Pin==1?'A':'B');
}
static void HAL_Delay(int ms) { assert(ms==2); record('.'); }
static void HAL_GPIO_WritePin(int port,int pin,GPIO_PinState level) {
    assert(port==GPIOC && (pin==1 || pin==2));
    assert(logbuf[cursor-2]==(pin==1?'A':'B'));
    record(level?'H':'L');
}
#include "../stm32/route.c"
int main(void) {
    uint8_t data[]={0,2};
    route_packet(0,data,2);
    route_packet(1,data,1);
    route_packet(1,data,3);
    for (unsigned i=3;i<=255;i++) { data[1]=i; route_packet(1,data,2); }
    data[0]=1; data[1]=0; route_packet(1,data,2);
    assert(cursor==0);
    data[0]=0;
    route_packet(1,data,2);
    data[1]=2; route_packet(1,data,2);
    data[1]=1; route_packet(1,data,2);
    assert(strcmp(logbuf,"CA.L.B.LCA.HCA.H")==0);
}
