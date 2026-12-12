// Exercise production UART parsing, gesture timing and stale frame expiry.
#include <assert.h>
#include <stdio.h>
#include "../stm32/ui.c"
uint16_t panel_fb[240*536], panel_fb2[240*536];
static uint32_t tick=0xffffff00;
static bool finger, valid=true;
static uint16_t tx=121;
bool touch_valid(void){return valid;}
static unsigned events;
static uint8_t last;
uint32_t HAL_GetTick(void){return tick;}
void display_enable(bool on){(void)on;}
void panel_set_brightness(uint8_t b){(void)b;}
void key_init(void){}
bool key_pressed(void){return false;}
bool panel_refresh_busy(void){return false;}
void panel_present(const void *p){(void)p;}
bool touch_read(uint16_t *x,uint16_t *y){*x=tx;*y=270;return finger;}
void call_action(uint32_t token,uint8_t action){
 assert(token==call_token); events++;last=action;
}
static void poll(bool down, unsigned ms){
 tick+=ms;finger=down;ui_poll();
}
static void feed(uint8_t phase,uint8_t nonce){
 uint8_t f[23]={'X','!','X','!',0,0,0,23,'C','A','L','L',0,0,0,1,phase,0,0,0,nonce,0,4};
 ui_packet(f,sizeof f);
}
int main(void){
 ui_init(true);synced=true;
 feed(1,0);assert(!call_phase);
 feed(1,1);poll(true,50);poll(true,1500);poll(false,50);
 assert(!events);
 poll(true,70);poll(false,100);poll(false,750);
 assert(!events);
 poll(true,60);poll(false,100);feed(1,1);poll(true,120);poll(false,100);
 assert(events==1 && last==1);
 poll(true,60);poll(true,1300);assert(events==1);
 feed(2,2);poll(true,50);poll(false,50);
 poll(true,60);poll(false,100);poll(true,120);poll(false,100);
 assert(events==1);
 // A cheek, stale tap, distant second contact or bad sample must not hang up.
 poll(true,60);poll(true,1300);poll(false,50);assert(events==1);
 feed(2,2);poll(true,60);poll(false,80);poll(true,800);poll(true,1300);
 poll(false,60);assert(events==1);
 feed(2,2);poll(true,60);poll(false,80);tx=20;poll(true,120);poll(true,1300);
 poll(false,60);assert(events==1);
 feed(2,2);poll(true,60);poll(false,80);poll(true,120);valid=false;poll(true,1200);
 valid=true;poll(true,1200);poll(false,50);assert(events==1);
 feed(2,2);poll(true,60);poll(false,80);poll(true,120);tx=121;poll(true,1200);
 poll(false,50);assert(events==1);
 poll(true,60);poll(false,80);poll(true,120);feed(2,2);poll(true,1190);assert(events==1);
 poll(true,50);assert(events==2 && last==2);
 feed(1,3);poll(false,50);poll(true,100);poll(true,1250);
 assert(events==3 && last==2);
 feed(1,4);poll(false,50);poll(true,100);poll(false,100);
 feed(1,5);poll(false,50);poll(true,100);poll(false,100);
 assert(events==3);poll(false,4100);assert(!call_phase);
 feed(2,6);feed(0,0);assert(!call_phase);
 uint8_t id[41]={'X','!','X','!',0,0,0,39,'C','A','L','L',0,0,0,1,1,0,0,0,7,0,0};
 memcpy(id+23,"+123456789012345",16);
 ui_packet(id,39);assert(!strcmp(caller,"+123456789012345"));
 feed(1,7);assert(!caller[0]);
 id[23]='1';ui_packet(id,39);assert(!caller[0]);
 id[7]=24;id[23]='P';ui_packet(id,24);assert(!strcmp(caller,"P"));
 id[23]='+';ui_packet(id,24);assert(!caller[0]);
 id[23]='9';ui_packet(id,24);poll(false,4100);assert(!caller[0]);
 ui_packet(id,24);feed(2,8);assert(!caller[0]);
 feed(3,9);poll(false,50);poll(true,50);poll(true,1350);poll(false,50);
 assert(events==3);
 poll(true,70);poll(false,100);poll(true,150);poll(true,1250);
 assert(events==4 && last==2);
 puts("PASS incoming double tap, held contact, decline, end, token change and expiry");
}
