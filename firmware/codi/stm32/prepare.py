"""Apply to a fresh pinned Starlight checkout. Does not communicate with hardware."""
from pathlib import Path
import shutil, subprocess, sys
root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
ref='13904f672c9ac769fce47b2728481b22c34e77cb'
def git(*args):
    return subprocess.check_output(['git','-C',root,*args],text=True).strip()
if git('rev-parse','HEAD') != ref or git('status','--porcelain'):
    raise SystemExit('Expected clean Starlight source at '+ref)
if any(line[0] in '-+U' for line in subprocess.check_output(['git','-C',root,'submodule','status'],text=True).splitlines()):
    raise SystemExit('Check pinned submodules')
def edit(path,old,new):
    p=root/path
    s=p.read_text()
    if s.count(old)!=1:
        raise SystemExit('Unexpected source in '+path)
    p.write_text(s.replace(old,new))
# Distinguish a verified release from a read failure or a second finger.
edit('src/touch.c','static bool pressed;', '''static bool pressed;
static bool valid_touch;
bool touch_valid(void) { return valid_touch; }''')
edit('src/touch.c','if (present && (irq_seen || pressed)) {',
     'valid_touch = present;\n\tif (present && (irq_seen || pressed)) {\n\t\tvalid_touch = false;')
edit('src/touch.c','if (n >= 1 && n <= 2 && rd(0x03, p, 4)) {',
     'if (n == 1 && rd(0x03, p, 4)) {\n\t\t\t\tvalid_touch = true;')
edit('src/touch.c','pressed = false;', 'valid_touch = n == 0;\n\t\t\t\tpressed = !valid_touch;')
edit('inc/board.h','void link_init(void);','bool touch_valid(void);\nvoid link_init(void);')
edit('src/main.c','cleanup_after_bootloader();','supervisor_capture();\n\tcleanup_after_bootloader();')
edit('src/main.c','lv_timer_handler();','supervisor_poll();\n\t\tif (!supervisor_degraded()) ui_poll();\n\t\t__WFI();')
edit('src/main.c','panel_init();\n\tpanel_set_brightness(0x80);\n\tbool touch_ok = touch_init();\n\tui_init(touch_ok);',
     'supervisor_start();\n\tif (!supervisor_degraded()) {\n\t\tpanel_init();\n'
     '\t\tpanel_set_brightness(0);\n\t\tbool touch_ok = touch_init();\n\t\tui_init(touch_ok);\n\t}\n\tlink_announce();')
edit('src/panel.c','if (HAL_DSI_Refresh(&hdsi) != HAL_OK)\n\t\trefresh_busy = false;',
     'if (HAL_DSI_Refresh(&hdsi) != HAL_OK)\n\t\tfatal();')
edit('Makefile','stm32l4xx_hal_uart.c','stm32l4xx_hal_iwdg.c stm32l4xx_hal_uart.c')
edit('inc/board.h','void link_init(void);',
     'void link_init(void);\nvoid call_action(uint32_t, uint8_t);\nvoid link_announce(void);\nvoid supervisor_capture(void);\n'
     'void supervisor_start(void);\nbool supervisor_degraded(void);\nvoid supervisor_poll(void);\nvoid display_enable(bool);')
edit('inc/board.h','void ui_bench_start(uint32_t seconds);','uint8_t ui_companion(void);\nvoid ui_packet(const uint8_t *, unsigned);\nvoid ui_poll(void);\nvoid key_init(void);\nbool key_pressed(void);\nvoid route_packet(uint32_t, const uint8_t *, uint32_t);')
p=root/'src/link.c'
s=p.read_text()
s=s[:s.index('static void handle(')]+'''void call_action(uint32_t token, uint8_t action)
{
    uint8_t ack[5];
    put32(ack,token);
    ack[4]=action;
    send(0x43414c4c,ack,sizeof(ack));
}

void link_announce(void)
{
    send_string(2,supervisor_degraded() ? "CODI:Cosmarchy-safe" : "CODI:Cosmarchy-dev");
}

static void handle(uint32_t cmd, const uint8_t *payload, uint32_t len)
{
    static const uint8_t ver[2] = {0,1};
    if (cmd == 0) send(3,ver,sizeof(ver));
    else if (cmd == 1) link_announce();
    else if (cmd == 144) route_packet(get32(frame+12),payload,len);
    else if (!supervisor_degraded()) {
        ui_packet(frame,len+16);
        if (cmd == 0x434f4449 && len == 12 && get32(frame+12) == 1 &&
            get32(payload) == 0x4f524254 && payload[4] == 3) {
            uint8_t ack[] = {'P','E','T',ui_companion()};
            send(cmd,ack,sizeof(ack));
        }
        if (cmd == 121 && len == 12 && get32(frame+12) == 1 &&
            get32(payload) == 1 && get32(payload+4) == 0 && get32(payload+8) == 1) {
            static const uint8_t orbit[] = {'O','R','B','T',3};
            send(130,NULL,0);
            send(0x43414c4c,(const uint8_t *)"V2",2);
            send(0x434f4449,orbit,sizeof(orbit));

            send(7,NULL,0);
            send(41,NULL,0);
        }
    }
}

'''+s[s.index('/* Collect bytes'):]
p.write_text(s)
edit('Makefile','-DSTM32L4R9xx','-DCODI_PORTRAIT -DSTM32L4R9xx')
edit('Makefile','$(shell find $(LVGL)/src -name \x27*.c\x27)','')
shutil.copy(here/'ui.c',root/'src/ui.c')
shutil.copy(here.parent/'codi.c',root/'src/codi.c')
shutil.copy(here.parent/'codi.h',root/'inc/codi.h')
shutil.copy(here/'route.c',root/'src/route.c')
shutil.copy(here/'key.c',root/'src/key.c')
shutil.copy(here/'supervisor.c',root/'src/supervisor.c')
