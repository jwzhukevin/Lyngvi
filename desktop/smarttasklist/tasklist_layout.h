#ifndef SMARTTASKLIST_LAYOUT_H
#define SMARTTASKLIST_LAYOUT_H

#include <string.h>

typedef enum {
    SMART_LAYOUT_HUG = 0,
    SMART_LAYOUT_COMPRESS = 1,
    SMART_LAYOUT_ICON_ONLY = 2
} SmartLayoutMode;

static inline const char *
smart_layout_mode_name(SmartLayoutMode mode)
{
    if (mode == SMART_LAYOUT_ICON_ONLY)
        return "icon_only";
    if (mode == SMART_LAYOUT_COMPRESS)
        return "compress";
    return "hug";
}

static inline int
smart_task_clamp_int(int v, int lo, int hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static inline int
smart_task_sum_capped(const int *nat_w, int n, int cap)
{
    int total = 0;
    for (int i = 0; i < n; i++)
        total += (nat_w[i] < cap) ? nat_w[i] : cap;
    return total;
}

static inline void
smart_task_compress_widths(const int *nat_w, int n, int avail, int min_w, int max_w, int *out_w)
{
    int lo = min_w;
    int hi = max_w;
    int best = min_w;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (smart_task_sum_capped(nat_w, n, mid) <= avail) {
            best = mid;
            lo = mid + 1;
        } else {
            hi = mid - 1;
        }
    }
    int used = 0;
    for (int i = 0; i < n; i++) {
        out_w[i] = (nat_w[i] < best) ? nat_w[i] : best;
        used += out_w[i];
    }
    int rem = avail - used;
    for (int i = 0; i < n && rem > 0; i++) {
        if (out_w[i] < nat_w[i]) {
            out_w[i]++;
            rem--;
        }
    }
}

static inline int
smart_task_update_icon_only(int current, double per_btn, int enter_w, int exit_w)
{
    if (!current)
        return (per_btn < (double)enter_w) ? 1 : 0;
    return (per_btn >= (double)exit_w) ? 0 : 1;
}

static inline int
smart_task_sum_array(const int *arr, int n)
{
    int total = 0;
    for (int i = 0; i < n; i++)
        total += arr[i];
    return total;
}

static inline void
smart_task_fill_const(int *out_w, int n, int val)
{
    for (int i = 0; i < n; i++)
        out_w[i] = val;
}

static inline SmartLayoutMode
smart_task_compute_layout(const int *nat_w,
                          int n,
                          int box_w,
                          int gap,
                          int icon_enter_w,
                          int icon_exit_w,
                          int icon_min_w,
                          int icon_max_w,
                          int compress_min_w,
                          int max_w,
                          int *icon_only_io,
                          int *out_w,
                          int *out_avail)
{
    if (n <= 0) {
        *icon_only_io = 0;
        *out_avail = (box_w > 0) ? box_w : 0;
        return SMART_LAYOUT_HUG;
    }

    int gaps = (n - 1) * gap;
    int avail = box_w - gaps;
    if (avail < 0)
        avail = 0;
    *out_avail = avail;

    *icon_only_io = smart_task_update_icon_only(
        *icon_only_io, (double)avail / (double)n, icon_enter_w, icon_exit_w);
    if (*icon_only_io) {
        int bw = smart_task_clamp_int(avail / n, icon_min_w, icon_max_w);
        smart_task_fill_const(out_w, n, bw);
        return SMART_LAYOUT_ICON_ONLY;
    }
    if (smart_task_sum_array(nat_w, n) <= avail) {
        for (int i = 0; i < n; i++)
            out_w[i] = nat_w[i];
        return SMART_LAYOUT_HUG;
    }
    smart_task_compress_widths(nat_w, n, avail, compress_min_w, max_w, out_w);
    return SMART_LAYOUT_COMPRESS;
}

static inline int
smart_task_next_index(int count, int active_idx, int step)
{
    if (count <= 0)
        return -1;
    if (step > 0)
        return (active_idx + 1) % count;
    if (step < 0)
        return (active_idx <= 0) ? (count - 1) : (active_idx - 1);
    return smart_task_clamp_int(active_idx, 0, count - 1);
}

static inline const char *
smart_task_normalize_desktop_id(const char *low_id)
{
    static const struct {
        const char *alias;
        const char *canonical;
    } table[] = {
        { "antigravity", "antigravity-ide" },
        { "antigravity-ide", "antigravity-ide" },
        { "google-chrome", "google-chrome" },
        { "google-chrome-stable", "google-chrome" },
        { "claude", "com.anthropic.Claude" },
        { "claude-desktop", "com.anthropic.Claude" },
        { "xfce4-terminal", "xfce4-terminal" },
        { "thunar", "thunar" },
    };
    if (low_id == NULL || low_id[0] == '\0')
        return NULL;
    for (size_t i = 0; i < sizeof(table) / sizeof(table[0]); i++) {
        if (strcmp(low_id, table[i].alias) == 0)
            return table[i].canonical;
    }
    return low_id;
}

#endif
