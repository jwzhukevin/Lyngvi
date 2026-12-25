#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "../desktop/smarttasklist/tasklist_layout.h"

static void
test_empty_and_mode_names(void)
{
    int icon_only = 1;
    int avail = -1;
    int out_w[1] = { 0 };
    SmartLayoutMode m = smart_task_compute_layout(
        NULL, 0, 500, 4, 88, 108, 28, 36, 44, 260, &icon_only, out_w, &avail);
    assert(m == SMART_LAYOUT_HUG);
    assert(icon_only == 0);
    assert(avail == 500);

    /* Negative box width clamps avail to 0 */
    icon_only = 1;
    avail = -1;
    m = smart_task_compute_layout(
        NULL, 0, -20, 4, 88, 108, 28, 36, 44, 260, &icon_only, out_w, &avail);
    assert(m == SMART_LAYOUT_HUG);
    assert(icon_only == 0);
    assert(avail == 0);

    assert(strcmp(smart_layout_mode_name(SMART_LAYOUT_HUG), "hug") == 0);
    assert(strcmp(smart_layout_mode_name(SMART_LAYOUT_COMPRESS), "compress") == 0);
    assert(strcmp(smart_layout_mode_name(SMART_LAYOUT_ICON_ONLY), "icon_only") == 0);
}

static void
test_hug_mode(void)
{
    int nat[3] = { 120, 180, 100 };
    int out[3] = { 0 };
    int icon_only = 0;
    int avail = 0;
    /* Exact boundary: sum_nat = 400, gaps = 8, box_w = 408 -> avail = 400 */
    SmartLayoutMode m = smart_task_compute_layout(
        nat, 3, 408, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_HUG);
    assert(icon_only == 0);
    assert(avail == 400);
    assert(out[0] == 120 && out[1] == 180 && out[2] == 100);
}

static void
test_compress_mode_water_filling(void)
{
    int nat[3] = { 90, 260, 260 };
    int out[3] = { 0 };
    int icon_only = 0;
    int avail = 0;
    /* avail = 398 - 8 = 390, per_btn = 130 >= 88 -> COMPRESS */
    /* short button keeps 90, remaining 300 split 150/150 */
    SmartLayoutMode m = smart_task_compute_layout(
        nat, 3, 398, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_COMPRESS);
    assert(icon_only == 0);
    assert(avail == 390);
    assert(out[0] == 90);
    assert(out[1] == 150);
    assert(out[2] == 150);
    assert(out[0] + out[1] + out[2] == avail);

    /* Remainder distribution: avail = 391 -> first capped button gets +1 */
    m = smart_task_compute_layout(
        nat, 3, 399, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_COMPRESS);
    assert(out[0] == 90);
    assert(out[1] == 151);
    assert(out[2] == 150);
    assert(out[0] + out[1] + out[2] == 391);
}

static void
test_icon_only_hysteresis_and_clamp(void)
{
    int nat[3] = { 200, 200, 200 };
    int out[3] = { 0 };
    int icon_only = 0;
    int avail = 0;

    /* Exact boundary: per_btn = 88 (NOT < 88) -> stays COMPRESS, does NOT enter icon_only */
    SmartLayoutMode mb = smart_task_compute_layout(
        nat, 3, 264 + 8, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(mb == SMART_LAYOUT_COMPRESS);
    assert(icon_only == 0);
    assert(out[0] == 88 && out[1] == 88 && out[2] == 88);

    /* per_btn = 87 (< 88) -> enter icon_only, bw clamped to ICON_ONLY_BTN_MAX (36) */
    SmartLayoutMode m = smart_task_compute_layout(
        nat, 3, 261 + 8, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_ICON_ONLY);
    assert(icon_only == 1);
    assert(out[0] == 36 && out[1] == 36 && out[2] == 36);

    /* Deadband: per_btn = 100 (88 <= 100 < 108) -> stays icon_only */
    m = smart_task_compute_layout(
        nat, 3, 300 + 8, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_ICON_ONLY);
    assert(icon_only == 1);

    /* Exact exit boundary: per_btn = 108 (>= 108) -> exits icon_only to COMPRESS */
    m = smart_task_compute_layout(
        nat, 3, 324 + 8, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_COMPRESS);
    assert(icon_only == 0);
    assert(out[0] == 108 && out[1] == 108 && out[2] == 108);

    /* Very narrow width clamps to ICON_ONLY_BTN_MIN (28) */
    m = smart_task_compute_layout(
        nat, 3, 10, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_ICON_ONLY);
    assert(avail == 2);
    assert(out[0] == 28 && out[1] == 28 && out[2] == 28);

    /* avail = 1 must NOT be clamped to 0 */
    m = smart_task_compute_layout(
        nat, 3, 9, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(avail == 1);

    /* Extreme narrow box_w < gaps clamps avail to 0 */
    m = smart_task_compute_layout(
        nat, 3, 2, 4, 88, 108, 28, 36, 44, 260, &icon_only, out, &avail);
    assert(m == SMART_LAYOUT_ICON_ONLY);
    assert(avail == 0);
    assert(out[0] == 28);
}

static void
test_scroll_next_index(void)
{
    assert(smart_task_next_index(0, 0, 1) == -1);
    assert(smart_task_next_index(-3, 0, -1) == -1);

    /* Forward wrap and no active window */
    assert(smart_task_next_index(3, -1, 1) == 0);
    assert(smart_task_next_index(3, 0, 1) == 1);
    assert(smart_task_next_index(3, 1, 1) == 2);
    assert(smart_task_next_index(3, 2, 1) == 0);

    /* Backward wrap and no active window */
    assert(smart_task_next_index(3, -1, -1) == 2);
    assert(smart_task_next_index(3, 0, -1) == 2);
    assert(smart_task_next_index(3, 1, -1) == 0);
    assert(smart_task_next_index(3, 2, -1) == 1);

    /* Zero step clamps */
    assert(smart_task_next_index(3, 1, 0) == 1);
    assert(smart_task_next_index(3, -1, 0) == 0);
    assert(smart_task_next_index(3, 9, 0) == 2);

    /* Single window */
    assert(smart_task_next_index(1, 0, 1) == 0);
    assert(smart_task_next_index(1, 0, -1) == 0);
}

static void
test_normalize_desktop_id(void)
{
    assert(smart_task_normalize_desktop_id(NULL) == NULL);
    assert(smart_task_normalize_desktop_id("") == NULL);
    assert(strcmp(smart_task_normalize_desktop_id("claude"), "com.anthropic.Claude") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("claude-desktop"), "com.anthropic.Claude") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("antigravity"), "antigravity-ide") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("antigravity-ide"), "antigravity-ide") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("google-chrome-stable"), "google-chrome") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("google-chrome"), "google-chrome") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("xfce4-terminal"), "xfce4-terminal") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("thunar"), "thunar") == 0);
    assert(strcmp(smart_task_normalize_desktop_id("my-custom-app"), "my-custom-app") == 0);
}

int
main(void)
{
    test_empty_and_mode_names();
    test_hug_mode();
    test_compress_mode_water_filling();
    test_icon_only_hysteresis_and_clamp();
    test_scroll_next_index();
    test_normalize_desktop_id();
    printf("ALL C TASKLIST LAYOUT TESTS PASSED\n");
    return 0;
}
