// SPDX-License-Identifier: GPL-2.0-only
// In Orbit on the Starlight board layer. No extra full-screen allocation.
#include <string.h>
#include "board.h"
#include "codi.h"

_Static_assert(PANEL_WIDTH == 240 && PANEL_HEIGHT == 536, "unexpected AMOLED geometry");
static Status host;
static bool visible, touch_enabled, was_down, reacting, synced;
static uint32_t lit_at, reaction_at, last_frame, clock_at, last_touch;
static uint32_t timeout_ms = 30000, default_ms = 30000, animation_at;
static uint16_t *next;
static bool local_wake, key_raw, key_stable, armed;
static uint32_t key_since;

static uint32_t call_token, call_at, down_at, tapped_at;
static char caller[17];

static void read_caller(const uint8_t *p, unsigned n)
{
    memset(caller,0,sizeof caller);
    if (!n || n>16) return;
    if (n==1 && *p=='P') { caller[0]='P'; return; }
    unsigned first=(*p=='+');
    if (n==first || n-first>15) return;
    for (unsigned i=first;i<n;i++)
        if (p[i]<'0' || p[i]>'9') return;
    memcpy(caller,p,n);
}

static unsigned call_phase, seconds;
static bool released, tap, sent, tracking, second;
static uint16_t tap_x, tap_y;

static bool nearby(uint16_t x, uint16_t y)
{
    int dx=(int)x-tap_x, dy=(int)y-tap_y;
    return dx>=-56 && dx<=56 && dy>=-56 && dy<=56;
}

static void call_touch(bool down, uint16_t x, uint16_t y, uint32_t now)
{
    if (sent) return;
    if (!touch_valid()) {
        released=tracking=tap=second=false;
        return;
    }
    if (!released) { released = !down; return; }
    if (tap && now-tapped_at>650) tap=false;
    if (down && !tracking) {
        second=tap && now-tapped_at>=70 && nearby(x,y);
        tap=false;
        tracking=true;
        tap_x=x;
        tap_y=y;
        down_at=now;
    }
    if (down && !nearby(x,y)) {
        released=tracking=tap=second=false;
        return;
    }
    if (down && (call_phase==1 || second) && now-down_at>=1200) {
        call_action(call_token,2);
        sent=true;
    } else if (!down && tracking) {
        tracking=false;
        if (now-down_at>=40 && now-down_at<=350) {
            if (second && call_phase==1) {
                call_action(call_token,1);
                sent=true;
            } else if (!second) {
                tapped_at=now;
                tap=true;
            }
        }
        second=false;
    }
}

// The host owns open-lid buttons. Only a closed-lid v2/v3 reply delegates wake.
static void poll_key(uint32_t now)
{
    bool down = key_pressed();
    if (down != key_raw) {
        key_raw = down;
        key_since = now;
    }
    if (now - key_since < 35) return;
    if (!down) armed = local_wake;
    if (down && !key_stable && armed && local_wake && synced) {
        lit_at = now;
        if (!visible) animation_at = now;
        visible = true;
        timeout_ms = 30000;
        armed = false;
    }
    key_stable = down;
}

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0]<<24 | (uint32_t)p[1]<<16 | (uint32_t)p[2]<<8 | p[3];
}

void ui_init(bool touch_ok)
{
    key_init();
    next = panel_fb;
    touch_enabled = touch_ok;
    panel_set_brightness(0);
    display_enable(false);
}

uint8_t ui_companion(void) { return host.companion; }

void ui_packet(const uint8_t *frame, unsigned len)
{
    if (len < 16) return;
    uint32_t now = HAL_GetTick();
    if (accept_frame(&host, frame, len)) {
        if (frame[11] == 8 && frame[39] < 60) {
            clock_at = now - 1000u * frame[39];
            synced = true;
        }
        return;
    }
    if (word(frame) != 0x58215821 || word(frame+4) != len || word(frame+12) != 1) return;
    uint32_t cmd = word(frame+8);
    if (cmd == 0x43414c4c && len>=23 && frame[16]<=3) {
        unsigned phase=frame[16];
        uint32_t token=word(frame+17);
        if (phase && !token) return;
        if (phase != call_phase || token != call_token || now-call_at>=4000) {
            released=tap=tracking=second=sent=reacting=false;
            was_down=true;
        }
        read_caller(frame+23,phase==1 ? len-23 : 0);
        call_phase=phase;
        call_token=token;
        seconds=(frame[21]<<8)|frame[22];
        call_at=now;
    } else if (cmd == 131 && len == 20) {
        uint32_t ms = word(frame+16);
        if (ms >= 3000 && ms <= 60000) timeout_ms = default_ms = ms;
    } else if (cmd == 0x434f4449 && ((len == 27 && frame[20] == 2) ||
               (len == 28 && frame[20] == 3 && frame[27] <= COSMORCA)) &&
               word(frame+16) == 0x4f524254 &&
               frame[26] <= 1 && frame[21] <= 1 && word(frame+22) <= 60000) {
        if (len == 28 && host.companion != frame[27]) {
            host.companion = frame[27];
            animation_at = now;
        }
        local_wake = frame[26] != 0;
        host.charging = frame[21];
        timeout_ms = word(frame+22);
    } else if (cmd == 121 && len == 28 && word(frame+16) == 1 && word(frame+24) == 1) {
        uint32_t action = word(frame+20);
        if (action == 7 || action == 0) local_wake = armed = false;
        if (action == 7) {
            visible = reacting = false;
        } else if (action == 0) {
            if (!visible) animation_at = now;
            timeout_ms = default_ms;
            visible = true;
            lit_at = now;
        }
    }
}

void ui_poll(void)
{
    static bool lit;
    uint32_t now = HAL_GetTick();
    if (synced && now - clock_at >= 60000u) {
        uint32_t minutes = (now - clock_at) / 60000u;
        clock_at += minutes * 60000u;
        host.hour = (host.hour + (host.minute + minutes) / 60u) % 24;
        host.minute = (host.minute + minutes) % 60;
    }
    if (visible && now - lit_at >= timeout_ms) visible = reacting = false;
    if (local_wake) poll_key(now);
    if (call_phase && now-call_at >= 4000) { call_phase=0; memset(caller,0,sizeof caller); }
    bool show = visible || call_phase;
    if (show && touch_enabled && now - last_touch >= 25) {
        uint16_t x, y;
        bool down = touch_read(&x, &y);
        if (call_phase) call_touch(down,x,y,now);
        else if (down && !was_down && visible) {
            reaction_at = now;
            reacting = true;
        }
        was_down = down;
        last_touch = now;
    }
    if (panel_refresh_busy()) return;
    if (!show || !synced) {
        if (lit) {
            panel_set_brightness(0);
            display_enable(false);
            was_down = false;
        }
        lit = false;
        return;
    }
    if (lit && now - last_frame < 42) return;
    last_frame = now;
    if (reacting && now - reaction_at >= 1000) reacting = false;
    int scene = (timeout_ms - (now - lit_at) <= 2500) ? SLEEP : host.charging ? CHARGE : IDLE;
    if (call_phase)
        render_call(next,&host,call_phase,seconds,now/42,tracking && (call_phase==1 || second) ? now-down_at : 0,caller);
    else render_reaction(next, &host, scene, ((now-animation_at)%2500000u)*24/1000,
                         reacting ? now-reaction_at : 1000);
    if (!lit) {
        display_enable(true);
        panel_set_brightness(0x60);
    }
    lit = true;
    panel_present(next);
    next = (next == panel_fb) ? panel_fb2 : panel_fb;
}
