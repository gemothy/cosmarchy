// Exercise the actual UI scheduler with Linux frames and a simulated panel.
#include <assert.h>
#include <stdio.h>
#include "../stm32/ui.c"

uint16_t panel_fb[240*536], panel_fb2[240*536];
static uint32_t tick;
static bool bright, pressed, key, enabled = true;
void display_enable(bool on) { assert(!bright && on != enabled); enabled = on; }
void key_init(void) {}
bool key_pressed(void) { return key; }
static unsigned draws;
uint32_t HAL_GetTick(void) { return tick; }
void panel_set_brightness(uint8_t b) { bright = b != 0; }
bool panel_refresh_busy(void) { return false; }
void panel_present(const void *p) { assert(p == panel_fb || p == panel_fb2); draws++; }
bool touch_valid(void){ return true; }
bool touch_read(uint16_t *x, uint16_t *y) { *x = *y = 1; return pressed; }

int main(void) {
    ui_init(true);
    uint8_t packet[256];
    int op;
    unsigned checks = 0;
    while ((op = getchar()) != EOF) {
        if (op == 'C') {
            int wanted = getchar();
            assert(ui_companion() == wanted);
            // Reject a truncated v3 frame and an out-of-range selection.
            uint8_t invalid[28]={'X','!','X','!',0,0,0,28,'C','O','D','I',
                                 0,0,0,1,'O','R','B','T',3,1,0,0,0,30,0,2};
            ui_packet(invalid,28);
            invalid[7] = 27;
            ui_packet(invalid,27);
            assert(ui_companion() == wanted);
        } else if (op == 'P') {
            assert(fread(packet,1,16,stdin)==16);
            uint32_t n = word(packet+4);
            assert(n >= 16 && n <= sizeof packet);
            assert(fread(packet+16,1,n-16,stdin) == n-16);
            ui_packet(packet,n);
        } else {
            assert(op == 'T' && fread(packet,1,8,stdin)==8);
            tick = word(packet);
            pressed = packet[4]&1;
            key = packet[4]&2;
            ui_poll();
            assert(bright == packet[5] && enabled == bright);
            assert(host.charging == packet[6]);
            assert(reacting == packet[7]);
            checks++;
        }
    }
    assert(draws > 100 && checks > 100);
    printf("%u timing checks, %u frames presented\n",checks,draws);
}
void call_action(uint32_t token, uint8_t action) { (void)token; (void)action; assert(0); }
