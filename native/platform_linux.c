/*
 * Linux backend: an X11 window through XCB, plus the shape command lists the
 * renderer replays.  This is the third platform implementation of the same
 * contract platform.c (Win32) and platform_mac.m (Cocoa) provide:
 *
 *   Vulkan_Init/InitEx  create the window (hidden on request) and let
 *                       vulkan_init.c build the VkSurfaceKHR from it
 *   Vulkan_Tick         pump X events, rebuild the swapchain on resize, draw
 *   Vulkan_Shutdown     tear the window down
 *
 * Wayland is out of scope for this file: it is reached through XWayland, which
 * every desktop distribution ships.  A machine without DISPLAY (a headless
 * server / container) cannot open a window at all, and Vulkan_InitEx reports
 * that instead of guessing.
 */
#include "platform.h"
#include "readback_common.h"
#include "rtm_export.h"
#include "vulkan_core.h"
#include "vulkan_post.h"
#include "vulkan_render.h"
#include "vulkan_texture.h"
#include "shared_types.h"
#include "draw_common.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <xcb/xcb.h>

#define RTM_WINDOW_TITLE "Real Time Manim"

static int g_hidden = 0;      /* created without mapping; see Vulkan_InitEx */
static int g_quit = 0;        /* WM_DELETE / DestroyNotify seen */
static xcb_atom_t g_wm_protocols = XCB_ATOM_NONE;
static xcb_atom_t g_wm_delete = XCB_ATOM_NONE;

/* ------------------------------------------------------------------ X11 bits */

static xcb_atom_t InternAtom(const char *name) {
    xcb_intern_atom_cookie_t cookie =
        xcb_intern_atom(g_xcb_conn, 0, (uint16_t)strlen(name), name);
    xcb_intern_atom_reply_t *reply =
        xcb_intern_atom_reply(g_xcb_conn, cookie, NULL);
    if (!reply) return XCB_ATOM_NONE;
    xcb_atom_t atom = reply->atom;
    free(reply);
    return atom;
}

static void SetStringProperty(xcb_atom_t prop, const char *value, int len) {
    xcb_change_property(g_xcb_conn, XCB_PROP_MODE_REPLACE, g_xcb_win, prop,
                        XCB_ATOM_STRING, 8, (uint32_t)len, value);
}

static Rect g_rects[MAX_SHAPES];
static int g_rect_count = 0;
static Circle g_circles[MAX_SHAPES];
static int g_circle_count = 0;
static LineObj g_lines[MAX_SHAPES];
static int g_line_count = 0;
static EllipseObj g_ellipses[MAX_SHAPES];
static int g_ellipse_count = 0;
static PolygonObj g_polygons[MAX_SHAPES];
static int g_polygon_count = 0;
static DashedLineObj g_dashed_lines[MAX_SHAPES];
static int g_dashed_line_count = 0;
static PointObj g_points[MAX_SHAPES];
static int g_point_count = 0;

#define CMD_RECT 0
#define CMD_CIRCLE 1
#define CMD_LINE 2
#define CMD_ELLIPSE 3
#define CMD_POLYGON 4
#define CMD_DASHED_LINE 5
#define CMD_POINT 7

/* One entry per submitted primitive now that the bezier fill and the
   line-strip stroke are replayed in place (draw_common.h).  A text-heavy
   frame alone pushes ~870 of them, and a dropped entry is a dropped shape. */
#define MAX_DRAW_CMDS 65536
static DrawCmd g_draw_cmds[MAX_DRAW_CMDS];
static int g_draw_cmd_count = 0;

void DrawCmd_Push(int type, int index) {
    if (g_draw_cmd_count < MAX_DRAW_CMDS) {
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ type, index, g_paint_z };
    }
}

/* --------------------------------------------------------------- window life */

RTM_EXPORT int Vulkan_Init(int w, int h) {
    return Vulkan_InitEx(w, h, 0);
}

RTM_EXPORT int Vulkan_InitEx(int w, int h, int hidden) {
    if (Render_IsReady() || g_xcb_win) {
        Vulkan_Shutdown();
    }
    g_unpaced_present = hidden ? 1 : 0;
    g_hidden = hidden ? 1 : 0;
    g_quit = 0;

    g_xcb_conn = xcb_connect(NULL, NULL);
    if (!g_xcb_conn || xcb_connection_has_error(g_xcb_conn)) {
        fprintf(stderr,
                "[FATAL] cannot open an X11 display (DISPLAY=%s). real-time-manim "
                "needs a desktop session; on a headless machine run it under "
                "Xvfb or use a machine with a display.\n",
                getenv("DISPLAY") ? getenv("DISPLAY") : "(unset)");
        if (g_xcb_conn) { xcb_disconnect(g_xcb_conn); g_xcb_conn = NULL; }
        return 0;
    }

    xcb_screen_t *screen =
        xcb_setup_roots_iterator(xcb_get_setup(g_xcb_conn)).data;
    if (!screen) {
        fprintf(stderr, "[FATAL] X11 display has no screen\n");
        xcb_disconnect(g_xcb_conn);
        g_xcb_conn = NULL;
        return 0;
    }

    g_xcb_win = xcb_generate_id(g_xcb_conn);
    uint32_t mask = XCB_CW_BACK_PIXEL | XCB_CW_EVENT_MASK;
    uint32_t values[2] = {
        screen->black_pixel,
        XCB_EVENT_MASK_STRUCTURE_NOTIFY | XCB_EVENT_MASK_EXPOSURE |
            XCB_EVENT_MASK_KEY_PRESS,
    };
    xcb_create_window(g_xcb_conn, XCB_COPY_FROM_PARENT, g_xcb_win, screen->root,
                      0, 0, (uint16_t)w, (uint16_t)h, 0,
                      XCB_WINDOW_CLASS_INPUT_OUTPUT, screen->root_visual,
                      mask, values);

    SetStringProperty(XCB_ATOM_WM_NAME, RTM_WINDOW_TITLE,
                      (int)strlen(RTM_WINDOW_TITLE));
    /* WM_CLASS is "instance\0class\0"; window/win32.py's find_video_hwnd()
       equivalent on X11 matches this, and desktops group the window by it. */
    static const char wm_class[] = RTM_WINDOW_TITLE "\0" RTM_WINDOW_TITLE;
    SetStringProperty(XCB_ATOM_WM_CLASS, wm_class, (int)sizeof(wm_class) - 1);

    g_wm_protocols = InternAtom("WM_PROTOCOLS");
    g_wm_delete = InternAtom("WM_DELETE_WINDOW");
    if (g_wm_protocols != XCB_ATOM_NONE && g_wm_delete != XCB_ATOM_NONE) {
        xcb_change_property(g_xcb_conn, XCB_PROP_MODE_REPLACE, g_xcb_win,
                            g_wm_protocols, XCB_ATOM_ATOM, 32, 1, &g_wm_delete);
    }

    Render_Init(g_xcb_conn, g_xcb_win, w, h);
    if (!Render_IsReady()) {
        fprintf(stderr, "[ERROR] Vulkan renderer failed to initialize\n");
        xcb_destroy_window(g_xcb_conn, g_xcb_win);
        g_xcb_win = 0;
        xcb_disconnect(g_xcb_conn);
        g_xcb_conn = NULL;
        return 0;
    }

    g_xcb_w = w;
    g_xcb_h = h;
    if (!hidden) {
        xcb_map_window(g_xcb_conn, g_xcb_win);
    }
    xcb_flush(g_xcb_conn);
    return 1;
}

RTM_EXPORT void Vulkan_SetWindowVisible(int visible) {
    if (!g_xcb_conn || !g_xcb_win) return;
    if (visible) {
        xcb_map_window(g_xcb_conn, g_xcb_win);
        g_hidden = 0;
    } else {
        xcb_unmap_window(g_xcb_conn, g_xcb_win);
        g_hidden = 1;
    }
    xcb_flush(g_xcb_conn);
}

RTM_EXPORT void Vulkan_SetUnpaced(int unpaced) {
    int want = unpaced ? 1 : 0;
    if (g_unpaced_present == want) return;
    g_unpaced_present = want;
    if (g_is_ready && g_swapchain) g_framebuffer_resized = true;
}

RTM_EXPORT int Vulkan_Tick(void) {
    if (!g_xcb_conn || !g_xcb_win) return 0;

    xcb_generic_event_t *ev;
    while ((ev = xcb_poll_for_event(g_xcb_conn)) != NULL) {
        switch (ev->response_type & ~0x80) {
        case XCB_CLIENT_MESSAGE: {
            xcb_client_message_event_t *cm = (xcb_client_message_event_t *)ev;
            if (cm->data.data32[0] == g_wm_delete) g_quit = 1;
            break;
        }
        case XCB_DESTROY_NOTIFY:
            g_quit = 1;
            break;
        case XCB_CONFIGURE_NOTIFY: {
            xcb_configure_notify_event_t *ce = (xcb_configure_notify_event_t *)ev;
            if (ce->width > 0 && ce->height > 0 &&
                (ce->width != g_xcb_w || ce->height != g_xcb_h)) {
                g_xcb_w = ce->width;
                g_xcb_h = ce->height;
                g_framebuffer_resized = true;
            }
            break;
        }
        default:
            break;
        }
        free(ev);
    }
    if (g_quit) return 0;

    if (g_framebuffer_resized) {
        g_framebuffer_resized = false;
        RecreateSwapchain();
    }
    Render_DrawScene(
        g_rects, g_rect_count,
        g_circles, g_circle_count,
        g_lines, g_line_count,
        g_ellipses, g_ellipse_count,
        g_polygons, g_polygon_count,
        g_dashed_lines, g_dashed_line_count,
        g_points, g_point_count,
        g_draw_cmds, g_draw_cmd_count
    );
    Render_DrawFrame(g_vertex_count);
    return (g_xcb_w << 16) | (g_xcb_h & 0xFFFF);
}

RTM_EXPORT void Vulkan_Shutdown(void) {
    Readback_Shutdown();
    Render_Cleanup();
    if (g_xcb_win && g_xcb_conn) {
        xcb_destroy_window(g_xcb_conn, g_xcb_win);
    }
    g_xcb_win = 0;
    if (g_xcb_conn) {
        xcb_flush(g_xcb_conn);
        xcb_disconnect(g_xcb_conn);
        g_xcb_conn = NULL;
    }
    g_quit = 0;
}

/* ------------------------------------------------- shape/mesh submission API */
/* Identical bodies to platform.c's; the three platform files each own a copy
   (platform_mac.m does the same). */
RTM_EXPORT void AddRect(float x, float y, float hw, float hh, float rot, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha) {
    if (g_rect_count < MAX_SHAPES && g_draw_cmd_count < MAX_DRAW_CMDS) {
        g_rects[g_rect_count] = (Rect){ x, y, hw, hh, rot, r, g, b, border_r, border_g, border_b, border_width, stroke_progress, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_RECT, g_rect_count, g_paint_z };
        g_rect_count++;
    }
}

RTM_EXPORT void AddCircle(float x, float y, float radius, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha) {
    if (g_circle_count < MAX_SHAPES && g_draw_cmd_count < MAX_DRAW_CMDS) {
        g_circles[g_circle_count] = (Circle){ x, y, radius, r, g, b, border_r, border_g, border_b, border_width, stroke_progress, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_CIRCLE, g_circle_count, g_paint_z };
        g_circle_count++;
    }
}

RTM_EXPORT void AddLine(float x1, float y1, float x2, float y2, int width, int r, int g, int b, float alpha) {
    if (g_line_count < MAX_SHAPES && g_draw_cmd_count < MAX_DRAW_CMDS) {
        g_lines[g_line_count] = (LineObj){ x1, y1, x2, y2, width, r, g, b, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_LINE, g_line_count, g_paint_z };
        g_line_count++;
    }
}

RTM_EXPORT void AddEllipse(float x, float y, float rx, float ry, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha) {
    if (g_ellipse_count < MAX_SHAPES && g_draw_cmd_count < MAX_DRAW_CMDS) {
        g_ellipses[g_ellipse_count] = (EllipseObj){ x, y, rx, ry, r, g, b, border_r, border_g, border_b, border_width, stroke_progress, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_ELLIPSE, g_ellipse_count, g_paint_z };
        g_ellipse_count++;
    }
}

RTM_EXPORT void AddPolygon(float x, float y, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, int vert_count, const float* verts, float stroke_progress, float alpha, int close_path) {
    /* The upper bound alone was not enough: a NEGATIVE vert_count passed it
       (it is < MAX_POLYGON_VERTS) and then fed
       memcpy(dst, verts, sizeof(float) * vert_count * 2) a value that
       promotes to a ~4 GB size_t -- a guaranteed crash.  A polygon also
       cannot be drawn with fewer than 3 vertices. */
    if (verts == NULL) return;
    if (vert_count < 3 || vert_count > MAX_POLYGON_VERTS) return;
    if (g_polygon_count < MAX_SHAPES && g_draw_cmd_count < MAX_DRAW_CMDS) {
        PolygonObj* p = &g_polygons[g_polygon_count];
        p->x = x; p->y = y;
        p->r = r; p->g = g; p->b = b;
        p->border_r = border_r; p->border_g = border_g; p->border_b = border_b;
        p->border_width = border_width;
        p->vert_count = vert_count;
        p->stroke_progress = stroke_progress;
        p->alpha = alpha;
        p->close_path = close_path;
        memcpy(p->verts, verts, sizeof(float) * vert_count * 2);
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_POLYGON, g_polygon_count, g_paint_z };
        g_polygon_count++;
    }
}

/* Depth-tested triangle batch.  Vertex layout: x, y, z, r, g, b, a.
   Coordinates are already in NDC; z is in [0, 1] and smaller is nearer. */
RTM_EXPORT void AddMesh(int vertex_count, const float *verts) {
    if (verts == NULL || vertex_count <= 0) return;
    if (vertex_count > MAX_MESH_VERTS) vertex_count = MAX_MESH_VERTS;
    memcpy(g_mesh_vertices, verts, sizeof(float) * 7 * vertex_count);
    g_mesh_vertex_count = (uint32_t)vertex_count;
    g_mesh_lit_count = 0;
    g_mesh_index_count = 0;
}

RTM_EXPORT void AddMeshLit(int vertex_count, const float *verts) {
    if (verts == NULL || vertex_count <= 0) return;
    if (vertex_count > MAX_MESH_VERTS) vertex_count = MAX_MESH_VERTS;
    memcpy(g_mesh_lit_vertices, verts,
           sizeof(float) * MESH_LIT_FLOATS * vertex_count);
    g_mesh_lit_count = (uint32_t)vertex_count;
    g_mesh_vertex_count = 0;
    g_mesh_index_count = 0;
}

RTM_EXPORT void AddMeshIndexedLit(int vertex_count,
                                             const float *verts,
                                             int index_count,
                                             const unsigned int *indices) {
    if (verts == NULL || vertex_count <= 0
            || indices == NULL || index_count < 3) return;
    if (vertex_count > MAX_MESH_VERTS) vertex_count = MAX_MESH_VERTS;
    index_count -= index_count % 3;
    if (index_count > MAX_MESH_INDICES) index_count = MAX_MESH_INDICES;
    memcpy(g_mesh_lit_vertices, verts,
           sizeof(float) * MESH_LIT_FLOATS * vertex_count);
    memcpy(g_mesh_indices, indices, sizeof(unsigned int) * index_count);
    g_mesh_lit_count = (uint32_t)vertex_count;
    g_mesh_vertex_count = 0;
    g_mesh_index_count = (uint32_t)index_count;
}

RTM_EXPORT void SetMeshLight(float dx, float dy, float dz,
                                        float ambient, float diffuse,
                                        float specular, float shininess) {
    g_mesh_light[0] = dx;
    g_mesh_light[1] = dy;
    g_mesh_light[2] = dz;
    g_mesh_light[3] = ambient < 0.0f ? 0.0f : ambient;
    g_mesh_material[0] = diffuse < 0.0f ? 0.0f : diffuse;
    g_mesh_material[1] = specular < 0.0f ? 0.0f : specular;
    g_mesh_material[2] = shininess < 1.0f ? 1.0f : shininess;
}

RTM_EXPORT void SetPaintDepth(float z) {
    g_paint_z = z < 0.0f ? 0.0f : (z > 1.0f ? 1.0f : z);
}

RTM_EXPORT void AddMeshIndexed(int vertex_count, const float *verts,
                                          int index_count,
                                          const unsigned int *indices) {
    if (verts == NULL || vertex_count <= 0
            || indices == NULL || index_count < 3) return;
    if (vertex_count > MAX_MESH_VERTS) vertex_count = MAX_MESH_VERTS;
    index_count -= index_count % 3;
    if (index_count > MAX_MESH_INDICES) index_count = MAX_MESH_INDICES;
    memcpy(g_mesh_vertices, verts, sizeof(float) * 7 * vertex_count);
    memcpy(g_mesh_indices, indices, sizeof(unsigned int) * index_count);
    g_mesh_vertex_count = (uint32_t)vertex_count;
    g_mesh_lit_count = 0;
    g_mesh_index_count = (uint32_t)index_count;
}

RTM_EXPORT void AddDashedLine(float x1, float y1, float x2, float y2, int width, int r, int g, int b, float dash_length, float gap_length, float alpha) {
    /* The dash loop advances by dash_length/gap_length each step, so a pair of
       non-positive lengths leaves `pos` where it was and spins forever with the
       CPU pinned (Python's own guards do not cover every caller, e.g. a grow
       animation that scales the dash to 0 mid-flight). */
    if (!(dash_length > 0.0f) || !(gap_length > 0.0f)) return;
    if (g_dashed_line_count < MAX_SHAPES && g_draw_cmd_count < MAX_DRAW_CMDS) {
        g_dashed_lines[g_dashed_line_count] = (DashedLineObj){ x1, y1, x2, y2, width, r, g, b, dash_length, gap_length, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_DASHED_LINE, g_dashed_line_count, g_paint_z };
        g_dashed_line_count++;
    }
}

RTM_EXPORT void AddPoint(float x, float y, int r, int g, int b, float alpha, float radius) {
    if (g_point_count < MAX_SHAPES && g_draw_cmd_count < MAX_DRAW_CMDS) {
        g_points[g_point_count] = (PointObj){ x, y, r, g, b, alpha, radius };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_POINT, g_point_count, g_paint_z };
        g_point_count++;
    }
}

RTM_EXPORT void AddImageQuad(unsigned long long token, unsigned long long digest, const unsigned char *rgba, int w, int h, const float *xy8, float opacity) {
    if (g_image_quad_count >= MAX_IMAGE_QUADS || g_draw_cmd_count >= MAX_DRAW_CMDS) return;
    if (rgba == NULL || xy8 == NULL || w <= 0 || h <= 0) return;
    if (Tex_Ensure(token, digest, rgba, w, h) < 0) return;         // upload failed / table full
    ImageQuad *q = &g_image_quads[g_image_quad_count];
    q->token = token;
    q->opacity = opacity;
    for (int i = 0; i < 8; i++) q->xy[i] = xy8[i];
    g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_IMAGE, g_image_quad_count, g_paint_z };
    g_image_quad_count++;
}

RTM_EXPORT void SetBackgroundColor(float r, float g, float b) {
    Render_SetBackgroundColor(r, g, b);
}

RTM_EXPORT void SetPost(int enabled, float threshold, float knee,
                                   float strength, float exposure,
                                   float radius, int tonemap) {
    Post_Set(enabled, threshold, knee, strength, exposure, radius, tonemap);
}

RTM_EXPORT void ClearShapes(void) {
    g_rect_count = 0;
    g_circle_count = 0;
    g_line_count = 0;
    g_ellipse_count = 0;
    g_polygon_count = 0;
    g_dashed_line_count = 0;
    g_point_count = 0;
    g_image_quad_count = 0;
    g_draw_cmd_count = 0;
    g_mesh_vertex_count = 0;
    g_mesh_lit_count = 0;
    g_mesh_index_count = 0;
    g_paint_z = 0.0f;
}
