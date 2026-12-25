#include <gtk/gtk.h>
#include <gio/gdesktopappinfo.h>
#include <libxfce4panel/libxfce4panel.h>
#include <libxfce4windowing/libxfce4windowing.h>
#include <libxfce4windowingui/libxfce4windowingui.h>
#include <string.h>

#define TASK_GAP 3
#define TASK_ICON_SIZE 18
#define TASK_MIN_W 56
#define TASK_MAX_W 260
#define ICON_ONLY_ENTER_W 58.0
#define ICON_ONLY_EXIT_W 64.0
#define ICON_ONLY_BTN_MAX 34
#define ICON_ONLY_BTN_MIN 24

typedef struct _SmartTaskBox SmartTaskBox;
typedef struct _SmartTaskBoxClass SmartTaskBoxClass;

typedef struct {
    SmartTaskBox *box;
    XfwWindow *win;
    GtkWidget *btn;
    GtkWidget *hbox;
    GtkWidget *img;
    GtkWidget *lbl;
    gint nat_w;
    gint alloc_w;
} SmartTaskItem;

struct _SmartTaskBox {
    GtkContainer parent;
    XfcePanelPlugin *plugin;
    XfwScreen *screen;
    GList *items;
    gboolean icon_only;
};

struct _SmartTaskBoxClass {
    GtkContainerClass parent_class;
};

G_DEFINE_TYPE(SmartTaskBox, smart_task_box, GTK_TYPE_CONTAINER)

static void smart_task_box_update_visibility(SmartTaskBox *box);
static void smart_task_box_update_states(SmartTaskBox *box);

static SmartTaskItem *
find_item_by_window(SmartTaskBox *box, XfwWindow *win)
{
    for (GList *l = box->items; l != NULL; l = l->next) {
        SmartTaskItem *it = (SmartTaskItem *)l->data;
        if (it->win == win)
            return it;
    }
    return NULL;
}

static void
update_item_icon(SmartTaskItem *it)
{
    gint scale = gtk_widget_get_scale_factor(it->img);
    if (scale < 1) scale = 1;
    GdkPixbuf *pb = xfw_window_get_icon(it->win, TASK_ICON_SIZE, scale);
    if (pb != NULL) {
        cairo_surface_t *surf = gdk_cairo_surface_create_from_pixbuf(pb, scale, NULL);
        gtk_image_set_from_surface(GTK_IMAGE(it->img), surf);
        cairo_surface_destroy(surf);
    } else {
        gtk_image_set_from_icon_name(GTK_IMAGE(it->img), "application-x-executable", GTK_ICON_SIZE_MENU);
        gtk_image_set_pixel_size(GTK_IMAGE(it->img), TASK_ICON_SIZE);
    }
}

static void
update_item_title(SmartTaskItem *it)
{
    const gchar *name = xfw_window_get_name(it->win);
    if (!name) name = "";
    gtk_label_set_text(GTK_LABEL(it->lbl), name);
    gtk_widget_set_tooltip_text(it->btn, name);

    PangoLayout *layout = gtk_widget_create_pango_layout(it->lbl, name);
    gint text_w = 0;
    pango_layout_get_pixel_size(layout, &text_w, NULL);
    g_object_unref(layout);

    it->nat_w = CLAMP(8 + TASK_ICON_SIZE + 6 + text_w + 10, TASK_MIN_W, TASK_MAX_W);
    gtk_widget_queue_resize(GTK_WIDGET(it->box));
}

static void
update_item_state_classes(SmartTaskItem *it)
{
    GtkStyleContext *ctx = gtk_widget_get_style_context(it->btn);
    if (xfw_window_is_active(it->win))
        gtk_style_context_add_class(ctx, "active-win");
    else
        gtk_style_context_remove_class(ctx, "active-win");

    if (xfw_window_is_minimized(it->win))
        gtk_style_context_add_class(ctx, "minimized-win");
    else
        gtk_style_context_remove_class(ctx, "minimized-win");

    if (xfw_window_is_urgent(it->win))
        gtk_style_context_add_class(ctx, "urgent-win");
    else
        gtk_style_context_remove_class(ctx, "urgent-win");
}

static gboolean
should_show_window(SmartTaskBox *box, XfwWindow *win)
{
    if (!win || xfw_window_is_skip_tasklist(win))
        return FALSE;
    XfwWorkspace *ws = NULL;
    XfwWorkspaceManager *wm = xfw_screen_get_workspace_manager(box->screen);
    if (wm != NULL) {
        GList *groups = xfw_workspace_manager_list_workspace_groups(wm);
        if (groups != NULL)
            ws = xfw_workspace_group_get_active_workspace(XFW_WORKSPACE_GROUP(groups->data));
    }
    if (ws == NULL || xfw_window_is_pinned(win))
        return TRUE;
    return xfw_window_is_on_workspace(win, ws);
}

static void
smart_task_box_update_visibility(SmartTaskBox *box)
{
    for (GList *l = box->items; l != NULL; l = l->next) {
        SmartTaskItem *it = (SmartTaskItem *)l->data;
        if (should_show_window(box, it->win))
            gtk_widget_show(it->btn);
        else
            gtk_widget_hide(it->btn);
    }
    gtk_widget_queue_resize(GTK_WIDGET(box));
}

static void
smart_task_box_update_states(SmartTaskBox *box)
{
    for (GList *l = box->items; l != NULL; l = l->next)
        update_item_state_classes((SmartTaskItem *)l->data);
}

static GDesktopAppInfo *
try_desktop_id(const gchar *id)
{
    if (!id || !*id) return NULL;
    gchar *low = g_ascii_strdown(id, -1);
    const gchar *mapped = low;
    if (g_strcmp0(low, "antigravity") == 0 || g_strcmp0(low, "antigravity-ide") == 0)
        mapped = "antigravity-ide";
    else if (g_strcmp0(low, "google-chrome") == 0 || g_strcmp0(low, "google-chrome-stable") == 0)
        mapped = "google-chrome";
    else if (g_strcmp0(low, "claude") == 0 || g_strcmp0(low, "claude-desktop") == 0)
        mapped = "claude-desktop";
    else if (g_strcmp0(low, "xfce4-terminal") == 0)
        mapped = "xfce4-terminal";
    else if (g_strcmp0(low, "thunar") == 0)
        mapped = "thunar";

    gchar *desk = g_str_has_suffix(mapped, ".desktop")
        ? g_strdup(mapped)
        : g_strdup_printf("%s.desktop", mapped);
    GDesktopAppInfo *info = g_desktop_app_info_new(desk);
    g_free(desk);
    if (!info && g_strcmp0(mapped, id) != 0) {
        desk = g_strdup_printf("%s.desktop", id);
        info = g_desktop_app_info_new(desk);
        g_free(desk);
    }
    g_free(low);
    return info;
}

static GDesktopAppInfo *
find_app_info_for_window(XfwWindow *win)
{
    XfwApplication *app = xfw_window_get_application(win);
    if (app != NULL) {
        GDesktopAppInfo *info = try_desktop_id(xfw_application_get_class_id(app));
        if (info) return info;
    }
    const gchar *const *cids = xfw_window_get_class_ids(win);
    if (cids != NULL) {
        for (int i = 0; cids[i] != NULL; i++) {
            GDesktopAppInfo *info = try_desktop_id(cids[i]);
            if (info) return info;
        }
    }
    return NULL;
}

static void
on_launch_new_instance(GtkMenuItem *mi G_GNUC_UNUSED, gpointer user_data)
{
    GDesktopAppInfo *info = G_DESKTOP_APP_INFO(user_data);
    if (info != NULL)
        g_app_info_launch(G_APP_INFO(info), NULL, NULL, NULL);
}

static void
on_app_info_notify(gpointer data, GClosure *closure G_GNUC_UNUSED)
{
    if (data != NULL)
        g_object_unref(data);
}

typedef struct {
    GtkWidget *menu;
    guint timer_id;
} MenuDestroyCtx;

static gboolean
destroy_menu_deferred(gpointer user_data)
{
    MenuDestroyCtx *ctx = (MenuDestroyCtx *)user_data;
    ctx->timer_id = 0;
    if (ctx->menu != NULL) {
        GtkWidget *m = ctx->menu;
        ctx->menu = NULL;
        gtk_widget_destroy(m);
    }
    return G_SOURCE_REMOVE;
}

static void
on_menu_destroyed_cb(GtkWidget *menu G_GNUC_UNUSED, gpointer user_data)
{
    MenuDestroyCtx *ctx = (MenuDestroyCtx *)user_data;
    ctx->menu = NULL;
    if (ctx->timer_id != 0) {
        g_source_remove(ctx->timer_id);
        ctx->timer_id = 0;
    }
    g_free(ctx);
}

static void
on_menu_deactivate(GtkWidget *menu, gpointer user_data)
{
    MenuDestroyCtx *ctx = (MenuDestroyCtx *)user_data;
    if (ctx->timer_id == 0 && ctx->menu == menu) {
        /* Defer destruction so GTK3 finishes firing activate on the clicked item first. */
        ctx->timer_id = g_timeout_add(300, destroy_menu_deferred, ctx);
    }
}

static GtkWidget *
make_action_item(const gchar *label, const gchar *icon_name, gboolean sensitive)
{
    G_GNUC_BEGIN_IGNORE_DEPRECATIONS
    GtkWidget *mi = gtk_image_menu_item_new_with_label(label);
    GtkWidget *ic = gtk_image_new_from_icon_name(icon_name, GTK_ICON_SIZE_MENU);
    gtk_image_set_pixel_size(GTK_IMAGE(ic), 16);
    gtk_widget_show(ic);
    gtk_image_menu_item_set_image(GTK_IMAGE_MENU_ITEM(mi), ic);
    gtk_image_menu_item_set_always_show_image(GTK_IMAGE_MENU_ITEM(mi), TRUE);
    G_GNUC_END_IGNORE_DEPRECATIONS
    gtk_widget_set_sensitive(mi, sensitive);
    gtk_widget_show(mi);
    return mi;
}

static void
on_act_minimize(GtkMenuItem *mi G_GNUC_UNUSED, gpointer user_data)
{
    XfwWindow *win = XFW_WINDOW(user_data);
    gboolean is_min = xfw_window_is_minimized(win);
    xfw_window_set_minimized(win, !is_min, NULL);
    if (is_min) {
        XfwScreen *scr = xfw_window_get_screen(win);
        GList *seats = scr ? xfw_screen_get_seats(scr) : NULL;
        XfwSeat *seat = seats ? XFW_SEAT(seats->data) : NULL;
        xfw_window_activate(win, seat, gtk_get_current_event_time(), NULL);
    }
}

static void
on_act_maximize(GtkMenuItem *mi G_GNUC_UNUSED, gpointer user_data)
{
    XfwWindow *win = XFW_WINDOW(user_data);
    xfw_window_set_maximized(win, !xfw_window_is_maximized(win), NULL);
}

static void
on_act_move(GtkMenuItem *mi G_GNUC_UNUSED, gpointer user_data)
{
    XfwWindow *win = XFW_WINDOW(user_data);
    XfwScreen *scr = xfw_window_get_screen(win);
    GList *seats = scr ? xfw_screen_get_seats(scr) : NULL;
    XfwSeat *seat = seats ? XFW_SEAT(seats->data) : NULL;
    xfw_window_activate(win, seat, gtk_get_current_event_time(), NULL);
    xfw_window_start_move(win, NULL);
}

static void
on_act_resize(GtkMenuItem *mi G_GNUC_UNUSED, gpointer user_data)
{
    XfwWindow *win = XFW_WINDOW(user_data);
    XfwScreen *scr = xfw_window_get_screen(win);
    GList *seats = scr ? xfw_screen_get_seats(scr) : NULL;
    XfwSeat *seat = seats ? XFW_SEAT(seats->data) : NULL;
    xfw_window_activate(win, seat, gtk_get_current_event_time(), NULL);
    xfw_window_start_resize(win, NULL);
}

static void
on_act_above_toggled(GtkCheckMenuItem *mi, gpointer user_data)
{
    XfwWindow *win = XFW_WINDOW(user_data);
    xfw_window_set_above(win, gtk_check_menu_item_get_active(mi), NULL);
}

static void
on_act_pin_toggled(GtkCheckMenuItem *mi, gpointer user_data)
{
    if (!gtk_check_menu_item_get_active(mi))
        return;
    XfwWindow *win = XFW_WINDOW(user_data);
    xfw_window_set_pinned(win, TRUE, NULL);
}

static void
on_act_unpin_toggled(GtkCheckMenuItem *mi, gpointer user_data)
{
    if (!gtk_check_menu_item_get_active(mi))
        return;
    XfwWindow *win = XFW_WINDOW(user_data);
    xfw_window_set_pinned(win, FALSE, NULL);
}

static void
on_act_move_to_ws(GtkMenuItem *mi, gpointer user_data)
{
    XfwWindow *win = XFW_WINDOW(user_data);
    XfwWorkspace *ws = XFW_WORKSPACE(g_object_get_data(G_OBJECT(mi), "target-ws"));
    if (ws != NULL)
        xfw_window_move_to_workspace(win, ws, NULL);
}

static void
on_act_close(GtkMenuItem *mi G_GNUC_UNUSED, gpointer user_data)
{
    XfwWindow *win = XFW_WINDOW(user_data);
    xfw_window_close(win, gtk_get_current_event_time(), NULL);
}

static GtkWidget *
build_window_action_menu(SmartTaskItem *it)
{
    XfwWindow *win = it->win;
    GtkWidget *menu = gtk_menu_new();
    g_object_set_data_full(G_OBJECT(menu), "xfw-win", g_object_ref(win), g_object_unref);

    XfwWindowCapabilities caps = xfw_window_get_capabilities(win);
    gboolean is_min = xfw_window_is_minimized(win);
    gboolean is_max = xfw_window_is_maximized(win);
    gboolean is_above = xfw_window_is_above(win);
    gboolean is_pinned = xfw_window_is_pinned(win);

    /* Launch New Instance */
    GDesktopAppInfo *info = find_app_info_for_window(win);
    if (info != NULL) {
        GtkWidget *mi = make_action_item("Launch New Instance", "list-add-symbolic", TRUE);
        g_signal_connect_data(mi, "activate", G_CALLBACK(on_launch_new_instance),
                              info, on_app_info_notify, 0);
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi);
        GtkWidget *sep0 = gtk_separator_menu_item_new();
        gtk_widget_show(sep0);
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), sep0);
    }

    /* Minimize / Unminimize */
    gboolean can_min = is_min ? ((caps & XFW_WINDOW_CAPABILITIES_CAN_UNMINIMIZE) != 0)
                              : ((caps & XFW_WINDOW_CAPABILITIES_CAN_MINIMIZE) != 0);
    GtkWidget *mi_min = make_action_item(is_min ? "Unminimize" : "Minimize",
                                         "window-minimize-symbolic", can_min);
    g_signal_connect(mi_min, "activate", G_CALLBACK(on_act_minimize), win);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_min);

    /* Maximize / Unmaximize */
    gboolean can_max = is_max ? ((caps & XFW_WINDOW_CAPABILITIES_CAN_UNMAXIMIZE) != 0)
                              : ((caps & XFW_WINDOW_CAPABILITIES_CAN_MAXIMIZE) != 0);
    GtkWidget *mi_max = make_action_item(is_max ? "Unmaximize" : "Maximize",
                                         is_max ? "window-restore-symbolic" : "window-maximize-symbolic",
                                         can_max);
    g_signal_connect(mi_max, "activate", G_CALLBACK(on_act_maximize), win);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_max);

    /* Move */
    gboolean can_move = ((caps & XFW_WINDOW_CAPABILITIES_CAN_MOVE) != 0) && !is_max && !is_min;
    GtkWidget *mi_move = make_action_item("Move", "transform-move-symbolic", can_move);
    g_signal_connect(mi_move, "activate", G_CALLBACK(on_act_move), win);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_move);

    /* Resize */
    gboolean can_resize = ((caps & XFW_WINDOW_CAPABILITIES_CAN_RESIZE) != 0) && !is_max && !is_min;
    GtkWidget *mi_res = make_action_item("Resize", "gc-window-resize-symbolic", can_resize);
    g_signal_connect(mi_res, "activate", G_CALLBACK(on_act_resize), win);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_res);

    GtkWidget *sep1 = gtk_separator_menu_item_new();
    gtk_widget_show(sep1);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), sep1);

    /* Always on Top */
    GtkWidget *mi_above = gtk_check_menu_item_new_with_label("Always on Top");
    gtk_check_menu_item_set_active(GTK_CHECK_MENU_ITEM(mi_above), is_above);
    g_signal_connect(mi_above, "toggled", G_CALLBACK(on_act_above_toggled), win);
    gtk_widget_show(mi_above);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_above);

    /* Sticky / Workspace */
    GtkWidget *mi_pin = gtk_radio_menu_item_new_with_label(NULL, "Always on Visible Workspace");
    GtkWidget *mi_unpin = gtk_radio_menu_item_new_with_label_from_widget(
        GTK_RADIO_MENU_ITEM(mi_pin), "Only on This Workspace");
    gtk_check_menu_item_set_active(GTK_CHECK_MENU_ITEM(mi_pin), is_pinned);
    gtk_check_menu_item_set_active(GTK_CHECK_MENU_ITEM(mi_unpin), !is_pinned);
    g_signal_connect(mi_pin, "toggled", G_CALLBACK(on_act_pin_toggled), win);
    g_signal_connect(mi_unpin, "toggled", G_CALLBACK(on_act_unpin_toggled), win);
    gtk_widget_show(mi_pin);
    gtk_widget_show(mi_unpin);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_pin);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_unpin);

    /* Workspace moves */
    XfwWorkspace *cur_ws = xfw_window_get_workspace(win);
    XfwWorkspaceGroup *grp = cur_ws ? xfw_workspace_get_workspace_group(cur_ws) : NULL;
    GList *all_ws = grp ? xfw_workspace_group_list_workspaces(grp) : NULL;
    if (grp != NULL && g_list_length(all_ws) > 1 && !is_pinned && cur_ws != NULL) {
        const struct {
            XfwDirection dir;
            const gchar *label;
            const gchar *icon;
        } dirs[] = {
            { XFW_DIRECTION_LEFT,  "Move to Workspace Left",  "go-previous-symbolic" },
            { XFW_DIRECTION_RIGHT, "Move to Workspace Right", "go-next-symbolic" },
            { XFW_DIRECTION_UP,    "Move to Workspace Up",    "go-up-symbolic" },
            { XFW_DIRECTION_DOWN,  "Move to Workspace Down",  "go-down-symbolic" },
        };
        for (gsize i = 0; i < G_N_ELEMENTS(dirs); i++) {
            XfwWorkspace *nb = xfw_workspace_get_neighbor(cur_ws, dirs[i].dir);
            if (nb != NULL) {
                GtkWidget *mi_d = make_action_item(dirs[i].label, dirs[i].icon, TRUE);
                g_object_set_data_full(G_OBJECT(mi_d), "target-ws", g_object_ref(nb), g_object_unref);
                g_signal_connect(mi_d, "activate", G_CALLBACK(on_act_move_to_ws), win);
                gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_d);
            }
        }

        GtkWidget *mi_other = make_action_item("Move to Another Workspace", "view-grid-symbolic", TRUE);
        GtkWidget *sub = gtk_menu_new();
        for (GList *l = all_ws; l != NULL; l = l->next) {
            XfwWorkspace *tws = XFW_WORKSPACE(l->data);
            const gchar *wname = xfw_workspace_get_name(tws);
            gchar buf[64];
            if (wname == NULL || wname[0] == '\0') {
                g_snprintf(buf, sizeof(buf), "Workspace %u", xfw_workspace_get_number(tws) + 1);
                wname = buf;
            }
            GtkWidget *si = gtk_menu_item_new_with_label(wname);
            if (tws == cur_ws) {
                gtk_widget_set_sensitive(si, FALSE);
            } else {
                g_object_set_data_full(G_OBJECT(si), "target-ws", g_object_ref(tws), g_object_unref);
                g_signal_connect(si, "activate", G_CALLBACK(on_act_move_to_ws), win);
            }
            gtk_widget_show(si);
            gtk_menu_shell_append(GTK_MENU_SHELL(sub), si);
        }
        gtk_menu_item_set_submenu(GTK_MENU_ITEM(mi_other), sub);
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_other);
    }

    GtkWidget *sep2 = gtk_separator_menu_item_new();
    gtk_widget_show(sep2);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), sep2);

    /* Close */
    gboolean can_close = TRUE;
    GtkWidget *mi_close = make_action_item("Close", "window-close-symbolic", can_close);
    g_signal_connect(mi_close, "activate", G_CALLBACK(on_act_close), win);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), mi_close);

    return menu;
}

static gboolean
on_task_btn_press(GtkWidget *btn, GdkEventButton *ev, gpointer user_data)
{
    SmartTaskItem *it = (SmartTaskItem *)user_data;
    if (ev->type != GDK_BUTTON_PRESS)
        return FALSE;

    if (ev->button == 1) {
        if (xfw_window_is_active(it->win) && !xfw_window_is_minimized(it->win)) {
            xfw_window_set_minimized(it->win, TRUE, NULL);
        } else {
            if (xfw_window_is_minimized(it->win))
                xfw_window_set_minimized(it->win, FALSE, NULL);
            GList *seats = xfw_screen_get_seats(it->box->screen);
            XfwSeat *seat = seats ? XFW_SEAT(seats->data) : NULL;
            xfw_window_activate(it->win, seat, ev->time, NULL);
        }
        return TRUE;
    }

    if (ev->button == 3) {
        GtkWidget *menu = build_window_action_menu(it);
        if (menu != NULL) {
            MenuDestroyCtx *ctx = g_new0(MenuDestroyCtx, 1);
            ctx->menu = menu;
            xfce_panel_plugin_register_menu(it->box->plugin, GTK_MENU(menu));
            g_signal_connect(menu, "deactivate", G_CALLBACK(on_menu_deactivate), ctx);
            g_signal_connect(menu, "destroy", G_CALLBACK(on_menu_destroyed_cb), ctx);
            gtk_menu_popup_at_widget(GTK_MENU(menu), btn,
                                     GDK_GRAVITY_SOUTH_WEST, GDK_GRAVITY_NORTH_WEST,
                                     (GdkEvent *)ev);
        }
        return TRUE;
    }

    if (ev->button == 2) {
        xfw_window_close(it->win, ev->time, NULL);
        return TRUE;
    }
    return FALSE;
}

static gboolean
on_task_scroll(GtkWidget *w G_GNUC_UNUSED, GdkEventScroll *ev, gpointer user_data)
{
    SmartTaskBox *box = (SmartTaskBox *)user_data;
    gint step = 0;
    if (ev->direction == GDK_SCROLL_DOWN || ev->direction == GDK_SCROLL_RIGHT)
        step = 1;
    else if (ev->direction == GDK_SCROLL_UP || ev->direction == GDK_SCROLL_LEFT)
        step = -1;
    else if (ev->direction == GDK_SCROLL_SMOOTH) {
        if (ev->delta_y > 0.0 || ev->delta_x > 0.0)
            step = 1;
        else if (ev->delta_y < 0.0 || ev->delta_x < 0.0)
            step = -1;
    }
    if (step == 0)
        return FALSE;

    GPtrArray *vis = g_ptr_array_new();
    gint active_idx = -1;
    for (GList *l = box->items; l != NULL; l = l->next) {
        SmartTaskItem *it = (SmartTaskItem *)l->data;
        if (!gtk_widget_get_visible(it->btn)) continue;
        if (xfw_window_is_active(it->win))
            active_idx = (gint)vis->len;
        g_ptr_array_add(vis, it);
    }
    if (vis->len > 0) {
        gint next_idx = (step > 0)
            ? ((active_idx + 1) % (gint)vis->len)
            : ((active_idx <= 0) ? ((gint)vis->len - 1) : (active_idx - 1));
        SmartTaskItem *target = (SmartTaskItem *)g_ptr_array_index(vis, next_idx);
        if (xfw_window_is_minimized(target->win))
            xfw_window_set_minimized(target->win, FALSE, NULL);
        GList *seats = xfw_screen_get_seats(box->screen);
        XfwSeat *seat = seats ? XFW_SEAT(seats->data) : NULL;
        xfw_window_activate(target->win, seat, ev->time, NULL);
    }
    g_ptr_array_free(vis, TRUE);
    return TRUE;
}

static void
on_win_name_changed(XfwWindow *win G_GNUC_UNUSED, gpointer user_data)
{
    update_item_title((SmartTaskItem *)user_data);
}

static void
on_win_icon_changed(XfwWindow *win G_GNUC_UNUSED, gpointer user_data)
{
    update_item_icon((SmartTaskItem *)user_data);
}

static void
on_win_state_changed(XfwWindow *win G_GNUC_UNUSED,
                     XfwWindowState changed_mask G_GNUC_UNUSED,
                     XfwWindowState new_state G_GNUC_UNUSED,
                     gpointer user_data)
{
    SmartTaskItem *it = (SmartTaskItem *)user_data;
    update_item_state_classes(it);
    smart_task_box_update_visibility(it->box);
}

static void
on_win_workspace_changed(XfwWindow *win G_GNUC_UNUSED, gpointer user_data)
{
    SmartTaskItem *it = (SmartTaskItem *)user_data;
    smart_task_box_update_visibility(it->box);
}

static void
add_window(SmartTaskBox *box, XfwWindow *win)
{
    if (!win || find_item_by_window(box, win) != NULL)
        return;

    SmartTaskItem *it = g_new0(SmartTaskItem, 1);
    it->box = box;
    it->win = win;
    it->btn = gtk_button_new();
    gtk_button_set_relief(GTK_BUTTON(it->btn), GTK_RELIEF_NONE);
    gtk_widget_set_can_focus(it->btn, FALSE);
    gtk_style_context_add_class(gtk_widget_get_style_context(it->btn), "smart-task-btn");
    gtk_widget_add_events(it->btn, GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);

    it->hbox = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    it->img = gtk_image_new();
    it->lbl = gtk_label_new("");
    gtk_label_set_ellipsize(GTK_LABEL(it->lbl), PANGO_ELLIPSIZE_END);
    gtk_label_set_xalign(GTK_LABEL(it->lbl), 0.0f);
    gtk_label_set_single_line_mode(GTK_LABEL(it->lbl), TRUE);

    gtk_box_pack_start(GTK_BOX(it->hbox), it->img, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(it->hbox), it->lbl, TRUE, TRUE, 0);
    gtk_container_add(GTK_CONTAINER(it->btn), it->hbox);
    gtk_widget_show_all(it->hbox);

    box->items = g_list_append(box->items, it);
    gtk_widget_set_parent(it->btn, GTK_WIDGET(box));

    g_signal_connect(it->btn, "button-press-event", G_CALLBACK(on_task_btn_press), it);
    g_signal_connect(it->btn, "scroll-event", G_CALLBACK(on_task_scroll), box);
    g_signal_connect_object(win, "name-changed", G_CALLBACK(on_win_name_changed), it->btn, 0);
    /* Connect using item pointer carefully, disconnect on win closed / remove */
    g_signal_handlers_disconnect_by_data(win, it->btn);

    g_signal_connect(win, "name-changed", G_CALLBACK(on_win_name_changed), it);
    g_signal_connect(win, "icon-changed", G_CALLBACK(on_win_icon_changed), it);
    g_signal_connect(win, "state-changed", G_CALLBACK(on_win_state_changed), it);
    g_signal_connect(win, "workspace-changed", G_CALLBACK(on_win_workspace_changed), it);

    update_item_icon(it);
    update_item_title(it);
    update_item_state_classes(it);
    if (should_show_window(box, win))
        gtk_widget_show(it->btn);
    else
        gtk_widget_hide(it->btn);
}

static void
remove_window(SmartTaskBox *box, XfwWindow *win)
{
    SmartTaskItem *it = find_item_by_window(box, win);
    if (!it) return;
    g_signal_handlers_disconnect_by_data(win, it);
    box->items = g_list_remove(box->items, it);
    gtk_widget_unparent(it->btn);
    g_free(it);
    gtk_widget_queue_resize(GTK_WIDGET(box));
}

static void
on_screen_window_opened(XfwScreen *screen G_GNUC_UNUSED, XfwWindow *win, gpointer user_data)
{
    add_window((SmartTaskBox *)user_data, win);
}

static void
on_screen_window_closed(XfwScreen *screen G_GNUC_UNUSED, XfwWindow *win, gpointer user_data)
{
    remove_window((SmartTaskBox *)user_data, win);
}

static void
on_screen_active_window_changed(XfwScreen *screen G_GNUC_UNUSED,
                                XfwWindow *prev G_GNUC_UNUSED,
                                gpointer user_data)
{
    smart_task_box_update_states((SmartTaskBox *)user_data);
}

static void
on_active_workspace_changed(XfwWorkspaceGroup *group G_GNUC_UNUSED,
                            XfwWorkspace *prev G_GNUC_UNUSED,
                            gpointer user_data)
{
    smart_task_box_update_visibility((SmartTaskBox *)user_data);
}

static void
smart_task_box_get_preferred_width(GtkWidget *w G_GNUC_UNUSED, gint *min_w, gint *nat_w)
{
    *min_w = 36;
    *nat_w = 36;
}

static void
smart_task_box_get_preferred_height(GtkWidget *w G_GNUC_UNUSED, gint *min_h, gint *nat_h)
{
    *min_h = 24;
    *nat_h = 30;
}

static void
write_state_json(const gchar *mode, gint box_w, gint avail, GPtrArray *vis)
{
    GString *s = g_string_new("{\"mode\":\"");
    g_string_append(s, mode);
    g_string_append_printf(s, "\",\"box_width\":%d,\"avail_width\":%d,\"buttons\":[", box_w, avail);
    for (guint i = 0; i < vis->len; i++) {
        SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
        const gchar *t = xfw_window_get_name(it->win);
        gchar *esc = g_strescape(t ? t : "", NULL);
        if (i > 0) g_string_append_c(s, ',');
        g_string_append_printf(s, "{\"title\":\"%s\",\"nat_w\":%d,\"alloc_w\":%d}",
                               esc, it->nat_w, it->alloc_w);
        g_free(esc);
    }
    g_string_append(s, "]}\n");
    g_file_set_contents("/tmp/smarttasklist-state.json", s->str, (gssize)s->len, NULL);
    g_string_free(s, TRUE);
}

static void
smart_task_box_size_allocate(GtkWidget *widget, GtkAllocation *alloc)
{
    SmartTaskBox *box = (SmartTaskBox *)widget;
    gtk_widget_set_allocation(widget, alloc);

    GPtrArray *vis = g_ptr_array_new();
    for (GList *l = box->items; l != NULL; l = l->next) {
        SmartTaskItem *it = (SmartTaskItem *)l->data;
        if (gtk_widget_get_visible(it->btn))
            g_ptr_array_add(vis, it);
    }

    guint n = vis->len;
    if (n == 0) {
        box->icon_only = FALSE;
        write_state_json("hug", alloc->width, alloc->width, vis);
        g_ptr_array_free(vis, TRUE);
        return;
    }

    gint gaps = (gint)(n - 1) * TASK_GAP;
    gint avail = MAX(0, alloc->width - gaps);
    gdouble per_btn = (gdouble)avail / (gdouble)n;

    if (!box->icon_only && per_btn < ICON_ONLY_ENTER_W)
        box->icon_only = TRUE;
    else if (box->icon_only && per_btn >= ICON_ONLY_EXIT_W)
        box->icon_only = FALSE;

    const gchar *mode = "hug";
    if (box->icon_only) {
        mode = "icon_only";
        gint bw = CLAMP(avail / (gint)n, ICON_ONLY_BTN_MIN, ICON_ONLY_BTN_MAX);
        for (guint i = 0; i < n; i++) {
            SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
            it->alloc_w = bw;
            gtk_widget_hide(it->lbl);
            gtk_widget_set_halign(it->hbox, GTK_ALIGN_CENTER);
            gtk_style_context_add_class(gtk_widget_get_style_context(it->btn), "icon-only");
        }
    } else {
        gint sum_nat = 0;
        for (guint i = 0; i < n; i++) {
            SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
            gtk_widget_show(it->lbl);
            gtk_widget_set_halign(it->hbox, GTK_ALIGN_FILL);
            gtk_style_context_remove_class(gtk_widget_get_style_context(it->btn), "icon-only");
            sum_nat += it->nat_w;
        }
        if (sum_nat <= avail) {
            mode = "hug";
            for (guint i = 0; i < n; i++) {
                SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
                it->alloc_w = it->nat_w;
            }
        } else {
            mode = "compress";
            gint lo = 44, hi = TASK_MAX_W, best = 44;
            while (lo <= hi) {
                gint mid = (lo + hi) / 2;
                gint s = 0;
                for (guint i = 0; i < n; i++) {
                    SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
                    s += MIN(it->nat_w, mid);
                }
                if (s <= avail) {
                    best = mid;
                    lo = mid + 1;
                } else {
                    hi = mid - 1;
                }
            }
            gint used = 0;
            for (guint i = 0; i < n; i++) {
                SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
                it->alloc_w = MIN(it->nat_w, best);
                used += it->alloc_w;
            }
            gint rem = avail - used;
            for (guint i = 0; i < n && rem > 0; i++) {
                SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
                if (it->alloc_w < it->nat_w) {
                    it->alloc_w++;
                    rem--;
                }
            }
        }
    }

    gint x = alloc->x;
    gint bh = MAX(1, alloc->height - 2);
    for (guint i = 0; i < n; i++) {
        SmartTaskItem *it = (SmartTaskItem *)g_ptr_array_index(vis, i);
        GtkAllocation ca = { x, alloc->y + 1, it->alloc_w, bh };
        gtk_widget_size_allocate(it->btn, &ca);
        x += it->alloc_w + TASK_GAP;
    }

    write_state_json(mode, alloc->width, avail, vis);
    g_ptr_array_free(vis, TRUE);
}

static void
smart_task_box_forall(GtkContainer *container,
                      gboolean include_internals G_GNUC_UNUSED,
                      GtkCallback callback,
                      gpointer callback_data)
{
    SmartTaskBox *box = (SmartTaskBox *)container;
    GList *l = box->items;
    while (l != NULL) {
        GList *next = l->next;
        SmartTaskItem *it = (SmartTaskItem *)l->data;
        (*callback)(it->btn, callback_data);
        l = next;
    }
}

static void
smart_task_box_remove(GtkContainer *container, GtkWidget *widget)
{
    SmartTaskBox *box = (SmartTaskBox *)container;
    for (GList *l = box->items; l != NULL; l = l->next) {
        SmartTaskItem *it = (SmartTaskItem *)l->data;
        if (it->btn == widget) {
            remove_window(box, it->win);
            break;
        }
    }
}

static void
smart_task_box_destroy(GtkWidget *widget)
{
    SmartTaskBox *box = (SmartTaskBox *)widget;
    if (box->screen != NULL) {
        g_signal_handlers_disconnect_by_data(box->screen, box);
        XfwWorkspaceManager *wm = xfw_screen_get_workspace_manager(box->screen);
        if (wm != NULL) {
            for (GList *l = xfw_workspace_manager_list_workspace_groups(wm); l != NULL; l = l->next)
                g_signal_handlers_disconnect_by_data(l->data, box);
        }
    }
    while (box->items != NULL) {
        SmartTaskItem *it = (SmartTaskItem *)box->items->data;
        remove_window(box, it->win);
    }
    GTK_WIDGET_CLASS(smart_task_box_parent_class)->destroy(widget);
}

static void
smart_task_box_class_init(SmartTaskBoxClass *klass)
{
    GtkWidgetClass *wc = GTK_WIDGET_CLASS(klass);
    GtkContainerClass *cc = GTK_CONTAINER_CLASS(klass);
    wc->get_preferred_width = smart_task_box_get_preferred_width;
    wc->get_preferred_height = smart_task_box_get_preferred_height;
    wc->size_allocate = smart_task_box_size_allocate;
    wc->destroy = smart_task_box_destroy;
    cc->forall = smart_task_box_forall;
    cc->remove = smart_task_box_remove;
}

static void
smart_task_box_init(SmartTaskBox *box)
{
    gtk_widget_set_has_window(GTK_WIDGET(box), FALSE);
    box->items = NULL;
    box->icon_only = FALSE;
}

static void
smarttasklist_construct(XfcePanelPlugin *plugin)
{
    xfce_panel_plugin_set_expand(plugin, TRUE);

    SmartTaskBox *box = g_object_new(smart_task_box_get_type(), NULL);
    box->plugin = plugin;
    box->screen = xfw_screen_get_default();

    gtk_container_add(GTK_CONTAINER(plugin), GTK_WIDGET(box));
    gtk_widget_show(GTK_WIDGET(box));

    if (box->screen != NULL) {
        for (GList *l = xfw_screen_get_windows(box->screen); l != NULL; l = l->next)
            add_window(box, XFW_WINDOW(l->data));

        g_signal_connect(box->screen, "window-opened", G_CALLBACK(on_screen_window_opened), box);
        g_signal_connect(box->screen, "window-closed", G_CALLBACK(on_screen_window_closed), box);
        g_signal_connect(box->screen, "active-window-changed", G_CALLBACK(on_screen_active_window_changed), box);

        XfwWorkspaceManager *wm = xfw_screen_get_workspace_manager(box->screen);
        if (wm != NULL) {
            for (GList *l = xfw_workspace_manager_list_workspace_groups(wm); l != NULL; l = l->next)
                g_signal_connect(l->data, "active-workspace-changed", G_CALLBACK(on_active_workspace_changed), box);
        }
    }
}

XFCE_PANEL_PLUGIN_REGISTER(smarttasklist_construct)
