#define _POSIX_C_SOURCE 200809L
/* The panel inside the game's window (src/pc/platform/panel.c) and the
 * controller: the press that chose the menu item that opened a panel is not
 * a press in it, and after it the pad drives the panel (Panel_Pad) -- the
 * Mods window's own, or the Controls window's as the keys it stands for.
 * The windows are stand-ins: what they do with a press is their tests'.
 * R3 (the bar) and L3 (Turbo) are not the panel's, so they reach nothing. */
#include "pc/compat/fs.h"
#include "pc/debug/log.h"
#include "pc/platform/controls_runtime.h"
#include "pc/platform/panel.h"
#include "scratch.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

/* --- the windows the panel draws and feeds --------------------------- */
static int mods_inits, mods_pads, mods_events, mods_ticks, mods_grabs;
static int mods_pad_last;   /* the bits ModsWindow_Pad was given */
static int mods_want_close; /* the window says it closes */
static int controls_inits, controls_keys, controls_ticks;
static int controls_last_key, controls_last_down, controls_last_mods, controls_pad_mode = -1;
static int controls_should_close;

void ModsWindow_Init(void) { mods_inits++; }
void ModsWindow_Resize(int width, int height) { (void)width, (void)height; }
void ModsWindow_Draw(MenuCanvas *canvas) { (void)canvas; }
int ModsWindow_Event(const MenuEvent *event) { (void)event, mods_events++; return 0; }
int ModsWindow_Redraws(const MenuEvent *event) { (void)event; return 0; }
int ModsWindow_RequestClose(void) { return 0; }
int ModsWindow_TextFocus(void) { return 0; }
int ModsWindow_Tick(void) { return mods_ticks++, 0; }
int ModsWindow_Grabs(int x, int y) { (void)x, (void)y; return mods_grabs++, 0; }
void ModsWindow_Drag(int x, int y, int dy) { (void)x, (void)y, (void)dy; }
int ModsWindow_Locate(int id, int *x, int *y) { return (void)id, (void)x, (void)y, 0; }
int ModsWindow_Pad(uint16_t pressed)
{
    mods_pads++;
    mods_pad_last = pressed;
    return mods_want_close;
}

void ControlsWindow_Init(void) { controls_inits++; }
void ControlsWindow_Draw(MenuCanvas *canvas) { (void)canvas; }
void ControlsWindow_Event(const MenuEvent *event) { (void)event; }
void ControlsWindow_Key(int key, int down, int repeat, int modifiers)
{
    (void)repeat;
    controls_keys++;
    controls_last_key = key;
    controls_last_down = down;
    controls_last_mods = modifiers;
}
void ControlsWindow_Pad(int on) { controls_pad_mode = on; }
void ControlsWindow_Tick(void) { controls_ticks++; }
void ControlsWindow_RequestClose(void) {}
int ControlsWindow_ShouldClose(void) { return controls_should_close; }
int ControlsWindow_Locate(int id, int *x, int *y) { return (void)id, (void)x, (void)y, 0; }
void ControlsWindow_Drag(int x, int y, int dy) { (void)x, (void)y, (void)dy; }

int Log_Enabled(LogChannel channel) { (void)channel; return 0; }
int Log_Wanted(LogChannel channel) { (void)channel; return 0; }
void Log_Printf(LogChannel channel, const char *format, ...) { (void)channel, (void)format; }

/* The menu's finger target (panel.c's tap slop): a mouse, so none. */
int Menu_TouchTarget(void) { return 0; }

/* The runtime holds the pad; Panel_Open drains what it took. A press is put
 * there as controls_runtime_test.c puts one: a connected controller, its
 * South button (Cross) down, and an update. */
static void connect_pad(void)
{
    ControllerDevice *device = ControlsRuntime_Device(0);
    device->connected = 1;
    snprintf(device->identity, sizeof(device->identity), "test:pad");
    device->threshold = 1.0f / 3;
    ControlsRuntime_Update();
    assert(ControlsRuntime_Assigned(ControlsRuntime_Config(), 0) == 0);
}
static void press_cross(void)
{
    ControllerDevice *device = ControlsRuntime_Device(0);
    device->snapshot.buttons_down = 1u << (CTRL_BTN_SOUTH - 1);
    ControlsRuntime_Update();
    /* While a panel shows the runtime holds the game's input back (its Block),
     * so its pad state reads empty; the presses Panel_Open drains are still
     * collected, which is what the pump offers the panel. */
    if (!ControlsRuntime_Blocked())
        assert(ControlsRuntime_Pad(0) == CTRL_DEST_CROSS);
}
/* The player lets go, and the pump takes what is left: two updates, because a
 * key let go between them is one update's tap, and the runtime's gate opens
 * on the neutral one after it. */
static void release_pad(void)
{
    ControlsRuntime_Device(0)->snapshot.buttons_down = 0;
    ControlsRuntime_Update();
    ControlsRuntime_Update();
    ControlsRuntime_TakePadPresses();
}
int main(void)
{
    char dir[SCRATCH_MAX], path[SCRATCH_MAX + 64];
    assert(scratch_dir(dir, sizeof(dir), "memories-controls"));
    snprintf(path, sizeof(path), "%s/controls.txt", dir);
    assert(!setenv("MEMORIES_CONTROLS", path, 1));

    assert(!Panel_Shown());
    assert(!Panel_Pad(CTRL_DEST_CROSS)); /* nothing shows: nothing to drive */
    assert(controls_keys == 0 && mods_pads == 0);

    connect_pad();
    /* The press is there; opening the panel takes it, so the first widget
     * cannot take the press that chose the panel (the game polls its
     * controller after the event that opened the panel). */
    press_cross();
    assert(Panel_Open(PANEL_MODS));
    assert(Panel_Shown() == PANEL_MODS);
    assert(mods_inits == 1);
    assert(!ControlsRuntime_TakePadPresses()); /* drained */
    assert(ControlsRuntime_Blocked());          /* the game gets nothing behind it */

    /* R3 and L3 are not the panel's: it is not drawn again for them, and no
     * window hears of them. */
    assert(!Panel_Pad(CTRL_DEST_R3));
    assert(!Panel_Pad(CTRL_DEST_L3));
    assert(mods_pads == 0);

    /* The next press is the panel's, as the pump offers it (the runtime still
     * collects it while the panel holds the game's input back). */
    release_pad();
    press_cross();
    {
        uint16_t presses = ControlsRuntime_TakePadPresses();
        assert(presses == CTRL_DEST_CROSS);
        assert(Panel_Pad(presses) == 1);
    }
    assert(mods_pads == 1 && mods_pad_last == CTRL_DEST_CROSS);
    assert(Panel_Shown() == PANEL_MODS);
    assert(Panel_Tick() == 0 && mods_ticks == 1);

    /* The window says it closes (Close, or Apply with no changes): so does
     * the panel. */
    mods_want_close = 1;
    release_pad();
    press_cross();
    assert(Panel_Pad(ControlsRuntime_TakePadPresses()) == 1);
    assert(!Panel_Shown());
    mods_want_close = 0;

    /* The Controls panel: each pad button is the key it stands for, down and
     * up again, so the window's own keys move it. */
    assert(Panel_Open(PANEL_CONTROLS));
    assert(controls_inits == 1 && controls_pad_mode == -1);
    release_pad();
    press_cross();
    assert(Panel_Pad(ControlsRuntime_TakePadPresses()) == 1);
    assert(controls_pad_mode == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_ENTER && controls_last_down == 0);
    assert(controls_ticks == 1 && controls_last_mods == 0);
    controls_keys = 0;
    assert(Panel_Pad(CTRL_DEST_CIRCLE) == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_ESCAPE);
    controls_keys = 0;
    assert(Panel_Pad(CTRL_DEST_UP) == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_ARROW_UP);
    controls_keys = 0;
    assert(Panel_Pad(CTRL_DEST_DOWN) == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_ARROW_DOWN);
    controls_keys = 0;
    assert(Panel_Pad(CTRL_DEST_LEFT) == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_ARROW_LEFT);
    controls_keys = 0;
    assert(Panel_Pad(CTRL_DEST_RIGHT) == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_ARROW_RIGHT);
    controls_keys = 0;
    /* L1 steps back through the focus, as Shift+Tab does; R1 forward. */
    assert(Panel_Pad(CTRL_DEST_L1) == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_TAB && controls_last_mods == MENU_MOD_SHIFT);
    controls_keys = 0;
    assert(Panel_Pad(CTRL_DEST_R1) == 1);
    assert(controls_keys == 2 && controls_last_key == CTRL_KEY_TAB && controls_last_mods == 0);
    assert(Panel_Shown() == PANEL_CONTROLS);

    /* A key puts the keyboard's hints back (ControlsWindow_Pad(0)); the pad
     * sets them again. The key is let go as the pump's key-up would, so the
     * runtime is neutral and its gate can open after the panel closes. */
    {
        MenuEvent key = {0};
        key.type = MENU_EVENT_KEY_DOWN;
        Panel_Key(&key, CTRL_KEY_TAB, 0, 0);
        assert(controls_pad_mode == 0);
        key.type = MENU_EVENT_KEY_UP;
        Panel_Key(&key, CTRL_KEY_TAB, 0, 0);
        assert(Panel_Pad(CTRL_DEST_R1) == 1);
        assert(controls_pad_mode == 1);
    }

    /* The window closes itself (OK, or Cancel after a question): the panel
     * goes with it. */
    controls_should_close = 1;
    assert(Panel_Pad(CTRL_DEST_CIRCLE) == 1);
    assert(!Panel_Shown());
    controls_should_close = 0;

    /* Closing the panel gives the game its input back. */
    release_pad();
    assert(!ControlsRuntime_Blocked());

    /* A Key on a Mods panel is the window's alone; a finger's press is the
     * panel's own pointer path, not a pad press. */
    assert(Panel_Open(PANEL_MODS));
    {
        MenuEvent key = {0}, pointer = {0};
        key.type = MENU_EVENT_KEY_DOWN;
        key.key = MENU_KEY_DOWN;
        assert(Panel_Key(&key, 0, 0, 0) == 1);
        assert(mods_events == 1);
        pointer.type = MENU_EVENT_BUTTON_DOWN;
        pointer.button = 1;
        pointer.x = 10;
        pointer.y = 10;
        assert(Panel_Pointer(&pointer, 1) == 0);
        assert(mods_events == 1 && mods_grabs == 1);
    }
    Panel_Close();
    assert(!Panel_Shown());

    /* With nothing shown a press does nothing at all. */
    release_pad();
    press_cross();
    assert(!Panel_Pad(CTRL_DEST_CROSS));
    assert(mods_pads == 2);
    puts("panel: ok");
    return 0;
}
