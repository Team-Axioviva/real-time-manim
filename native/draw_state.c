/*
 * The queued-primitive lists shared by the Windows and Linux backends.
 *
 * Every Add* call stores its parameters in a pool and pushes one command that
 * records the pool index and the current paint depth; DrawState_Render() hands
 * the whole batch to the renderer and presents a frame.  platform.c and
 * platform_linux.c used to carry identical copies of this (platform_mac.m still
 * has its own), which meant three places to keep in step.
 */
#include "draw_state.h"

#include "draw_common.h"
#include "draw_internal.h"
#include "platform.h"
#include "rtm_export.h"
#include "shared_types.h"
#include "vulkan_post.h"
#include "vulkan_render.h"
#include "vulkan_texture.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static Rect g_rects_floor[RTM_SHAPES_FLOOR];
static Rect *g_rects = g_rects_floor;
static int g_rect_count = 0;
static Circle g_circles_floor[RTM_SHAPES_FLOOR];
static Circle *g_circles = g_circles_floor;
static int g_circle_count = 0;
static LineObj g_lines_floor[RTM_SHAPES_FLOOR];
static LineObj *g_lines = g_lines_floor;
static int g_line_count = 0;
static EllipseObj g_ellipses_floor[RTM_SHAPES_FLOOR];
static EllipseObj *g_ellipses = g_ellipses_floor;
static int g_ellipse_count = 0;
static PolygonObj g_polygons_floor[RTM_SHAPES_FLOOR];
static PolygonObj *g_polygons = g_polygons_floor;
static int g_polygon_count = 0;
static DashedLineObj g_dashed_lines_floor[RTM_SHAPES_FLOOR];
static DashedLineObj *g_dashed_lines = g_dashed_lines_floor;
static int g_dashed_line_count = 0;
static PointObj g_points_floor[RTM_SHAPES_FLOOR];
static PointObj *g_points = g_points_floor;
static int g_point_count = 0;
static uint32_t g_shapes_capacity = RTM_SHAPES_FLOOR;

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
static DrawCmd g_draw_cmds_floor[RTM_DRAW_CMDS_FLOOR];
static DrawCmd *g_draw_cmds = g_draw_cmds_floor;
static uint32_t g_draw_cmds_capacity = RTM_DRAW_CMDS_FLOOR;
static int g_draw_cmd_count = 0;

/* Grow a typed shape pool only when the derived budget needs more room.  The
   seven allocations are all-or-nothing: on failure the old pointers stay valid
   and the budget is pinned to the capacity that exists.  A 1080p run never
   reaches this (budget == floor). */
static int GrowShapePools(uint32_t want) {
    Rect *rects = (Rect *)malloc(sizeof(Rect) * want);
    Circle *circles = (Circle *)malloc(sizeof(Circle) * want);
    LineObj *lines = (LineObj *)malloc(sizeof(LineObj) * want);
    EllipseObj *ellipses = (EllipseObj *)malloc(sizeof(EllipseObj) * want);
    PolygonObj *polygons = (PolygonObj *)malloc(sizeof(PolygonObj) * want);
    DashedLineObj *dashed = (DashedLineObj *)malloc(sizeof(DashedLineObj) * want);
    PointObj *points = (PointObj *)malloc(sizeof(PointObj) * want);
    if (!rects || !circles || !lines || !ellipses || !polygons || !dashed ||
        !points) {
        free(rects); free(circles); free(lines); free(ellipses);
        free(polygons); free(dashed); free(points);
        return 0;
    }
    if (g_rects != g_rects_floor) free(g_rects);
    if (g_circles != g_circles_floor) free(g_circles);
    if (g_lines != g_lines_floor) free(g_lines);
    if (g_ellipses != g_ellipses_floor) free(g_ellipses);
    if (g_polygons != g_polygons_floor) free(g_polygons);
    if (g_dashed_lines != g_dashed_lines_floor) free(g_dashed_lines);
    if (g_points != g_points_floor) free(g_points);
    g_rects = rects; g_circles = circles; g_lines = lines;
    g_ellipses = ellipses; g_polygons = polygons;
    g_dashed_lines = dashed; g_points = points;
    g_shapes_capacity = want;
    return 1;
}

void RtmResizeShapePools(void) {
    uint32_t shapes = g_rtm_budgets.max_shapes;
    if (shapes > g_shapes_capacity && !GrowShapePools(shapes)) {
        g_rtm_budgets.max_shapes = g_shapes_capacity;
        fprintf(stderr, "[RTM budgets] shape pools: cannot allocate %u entries; "
                        "keeping %u\n", shapes, g_shapes_capacity);
    }
    uint32_t cmds = g_rtm_budgets.max_draw_cmds;
    if (cmds > g_draw_cmds_capacity) {
        DrawCmd *fresh = (DrawCmd *)malloc(sizeof(DrawCmd) * cmds);
        if (fresh == NULL) {
            g_rtm_budgets.max_draw_cmds = g_draw_cmds_capacity;
            fprintf(stderr, "[RTM budgets] draw cmds: cannot allocate %u "
                            "entries; keeping %u\n", cmds,
                            g_draw_cmds_capacity);
        } else {
            if (g_draw_cmds != g_draw_cmds_floor) free(g_draw_cmds);
            g_draw_cmds = fresh;
            g_draw_cmds_capacity = cmds;
        }
    }
}

void RtmReleaseShapePools(void) {
    if (g_rects != g_rects_floor) free(g_rects);
    if (g_circles != g_circles_floor) free(g_circles);
    if (g_lines != g_lines_floor) free(g_lines);
    if (g_ellipses != g_ellipses_floor) free(g_ellipses);
    if (g_polygons != g_polygons_floor) free(g_polygons);
    if (g_dashed_lines != g_dashed_lines_floor) free(g_dashed_lines);
    if (g_points != g_points_floor) free(g_points);
    g_rects = g_rects_floor; g_circles = g_circles_floor;
    g_lines = g_lines_floor; g_ellipses = g_ellipses_floor;
    g_polygons = g_polygons_floor; g_dashed_lines = g_dashed_lines_floor;
    g_points = g_points_floor;
    g_shapes_capacity = RTM_SHAPES_FLOOR;
    if (g_draw_cmds != g_draw_cmds_floor) free(g_draw_cmds);
    g_draw_cmds = g_draw_cmds_floor;
    g_draw_cmds_capacity = RTM_DRAW_CMDS_FLOOR;
    g_draw_cmd_count = 0;
}

void DrawCmd_Push(int type, int index) {
    if (g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ type, index, g_paint_z };
    }
}
RTM_EXPORT void AddRect(float x, float y, float hw, float hh, float rot, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha) {
    if (g_rect_count < g_rtm_budgets.max_shapes && g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
        g_rects[g_rect_count] = (Rect){ x, y, hw, hh, rot, r, g, b, border_r, border_g, border_b, border_width, stroke_progress, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_RECT, g_rect_count, g_paint_z };
        g_rect_count++;
    }
}

RTM_EXPORT void AddCircle(float x, float y, float radius, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha) {
    if (g_circle_count < g_rtm_budgets.max_shapes && g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
        g_circles[g_circle_count] = (Circle){ x, y, radius, r, g, b, border_r, border_g, border_b, border_width, stroke_progress, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_CIRCLE, g_circle_count, g_paint_z };
        g_circle_count++;
    }
}


/* Classify a run of points as circles, in one call.
 *
 * `_send_circle_batch` (window/paint.py) decides per frame whether a run of
 * mobjects is stroke-only Circles: closed, equal-radius anchors, and the cubic
 * control points on the same circle.  That test sampled every Bezier's
 * midpoint in numpy -- ~2-3 ms per 800-circle frame -- for a property that only
 * depends on the *shape*.  Doing the same arithmetic in C removes the numpy
 * temporaries (the run is 800 x 192 x 3 doubles).
 *
 * Mirrors the numpy formulation exactly (min/max over the anchor points, the
 * same tolerances) and returns, per mobject, 1 when it is a circle plus the
 * centre and radius the caller needs.  `pts` is (n, pts_per, 3) double.
 */
RTM_EXPORT int ClassifyCircleRun(const double *pts, int n, int pts_per,
                                 unsigned char *out_valid,
                                 double *out_cx, double *out_cy,
                                 double *out_r) {
    if (pts == NULL || n <= 0 || pts_per < 8) return 0;
    int valid_count = 0;
    for (int i = 0; i < n; i++) {
        const double *base = pts + (size_t)i * (size_t)pts_per * 3;
        double fx = base[0], fy = base[1];
        double lx = base[(pts_per - 1) * 3], ly = base[(pts_per - 1) * 3 + 1];
        int valid = (fabs(fx - lx) < 1e-3) && (fabs(fy - ly) < 1e-3);

        /* anchors: every 4th point (one per cubic), as numpy's [0::4] */
        double minx = base[0], maxx = base[0], miny = base[1], maxy = base[1];
        for (int k = 0; k < pts_per; k += 4) {
            double x = base[k * 3], y = base[k * 3 + 1];
            if (x < minx) minx = x;
            if (x > maxx) maxx = x;
            if (y < miny) miny = y;
            if (y > maxy) maxy = y;
        }
        double cx = (minx + maxx) * 0.5;
        double cy = (miny + maxy) * 0.5;

        double rmin = 1e30, rmax = 0.0;
        for (int k = 0; k < pts_per; k += 4) {
            double dx = base[k * 3] - cx;
            double dy = base[k * 3 + 1] - cy;
            double d = sqrt(dx * dx + dy * dy);
            if (d < rmin) rmin = d;
            if (d > rmax) rmax = d;
        }
        valid = valid && (rmin > 0.0) && (rmax <= rmin * 1.001);

        /* cubic midpoints at t = 0.25, 0.5, 0.75 must sit on that circle */
        if (valid) {
            static const double ts[3] = {0.25, 0.5, 0.75};
            for (int k = 0; valid && k + 3 < pts_per; k += 4) {
                const double *p0 = base + k * 3;
                const double *p1 = base + (k + 1) * 3;
                const double *p2 = base + (k + 2) * 3;
                const double *p3 = base + (k + 3) * 3;
                for (int j = 0; j < 3; j++) {
                    double t = ts[j], u = 1.0 - t;
                    double x = u * u * u * p0[0] + 3.0 * u * u * t * p1[0]
                             + 3.0 * u * t * t * p2[0] + t * t * t * p3[0];
                    double y = u * u * u * p0[1] + 3.0 * u * u * t * p1[1]
                             + 3.0 * u * t * t * p2[1] + t * t * t * p3[1];
                    double dx = x - cx, dy = y - cy;
                    double d = sqrt(dx * dx + dy * dy);
                    if (fabs(d - rmin) > rmin * 0.01) { valid = 0; break; }
                }
            }
        }

        out_valid[i] = (unsigned char)(valid ? 1 : 0);
        if (out_cx) out_cx[i] = cx;
        if (out_cy) out_cy[i] = cy;
        if (out_r) out_r[i] = rmin;
        valid_count += valid;
    }
    return valid_count;
}

RTM_EXPORT void AddCircles(int count, const float *xy, const float *radius,
                           const int *rgbs, const float *alphas) {
    if (xy == NULL || radius == NULL) return;
    for (int i = 0; i < count; i++) {
        if (g_circle_count >= g_rtm_budgets.max_shapes || g_draw_cmd_count >= g_rtm_budgets.max_draw_cmds) return;
        g_circles[g_circle_count] = (Circle){
            xy[i * 2], xy[i * 2 + 1], radius[i],
            rgbs ? rgbs[i * 3] : 255,
            rgbs ? rgbs[i * 3 + 1] : 255,
            rgbs ? rgbs[i * 3 + 2] : 255,
            0, 0, 0, 0.0f, 1.0f, alphas ? alphas[i] : 1.0f,
        };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_CIRCLE, g_circle_count, g_paint_z };
        g_circle_count++;
    }
}

/* ── A whole run of stroke-only Circles in one call ────────────────────────
 *
 * `_send_circle_batch` (window/paint.py) used to build, per frame and per
 * circle, the ring's vertices in numpy, look the stroke layers up in a dict
 * keyed on two rounded floats, collect four parallel Python lists and then
 * cross into native once per strip.  For 800 circles that is ~40k vertex
 * computations and ~2000 dict/round/append steps per frame -- all of it pure
 * arithmetic on (centre, radius, width, alpha).
 *
 * This entry does the whole run: the fill discs (exactly like AddCircles) and
 * the outline strips (exactly like a stream of AddLineStrip calls), including
 * `_stroke_layers`.  The Python side keeps what cannot be moved: reading the
 * per-mobject colour/width/opacity and projecting the centres.
 */

#define RUN_MAX_SEGS 2048
#define RUN_MAX_LAYERS 2

/* math.pi's exact value: the ring's vertices have to match
   `_unit_circle` (render/shapes/primitives.py) bit for bit, and MSVC
   only defines M_PI when _USE_MATH_DEFINES is set. */
static const double RUN_PI = 3.14159265358979323846;

/* _stroke_layers (render/shapes/stroke.py) ported verbatim: native draws a
   `width + 1` px quad, so an exact sub-pixel width is an integer core plus a
   fractional band whose alpha makes the composite land on `alpha` again. */
static int RunStrokeLayers(double px, double alpha, int *widths,
                           float *alphas) {
    if (!(px > 0.0)) return 0;
    double core_d = floor(px + 1e-6);
    int core = (int)core_d;
    double frac = px - core_d;
    if (core < 1) {
        widths[0] = 0;
        alphas[0] = (float)(alpha * (px < 1.0 ? px : 1.0));
        return 1;
    }
    if (frac > 0.01) {
        double band = alpha * (frac < 1.0 ? frac : 1.0);
        double rest = 1.0 - band;
        double inner = 1.0 - (1.0 - alpha) / (rest > 1e-6 ? rest : 1e-6);
        widths[0] = core;
        alphas[0] = (float)band;
        widths[1] = core - 1;
        alphas[1] = (float)(inner < 0.0 ? 0.0 : (inner > 1.0 ? 1.0 : inner));
        return 2;
    }
    widths[0] = core - 1;
    alphas[0] = (float)alpha;
    return 1;
}

/* curve_segments (render/util.py) for a full ring: 48 segments up to the
   default frame's radius, then sqrt growth so the sagitta stays constant. */
static int RunSegments(double radius_px) {
    int segs = 48;
    if (radius_px > 135.0) {
        segs = (int)ceil(48.0 * sqrt(radius_px / 135.0));
    }
    if (segs < 3) segs = 3;
    if (segs > RUN_MAX_SEGS) segs = RUN_MAX_SEGS;
    return segs;
}

static double g_run_c[RUN_MAX_SEGS + 1];
static double g_run_s[RUN_MAX_SEGS + 1];
static float g_run_xy[(RUN_MAX_SEGS + 1) * 2];

RTM_EXPORT int AddCircleRun(
    int count,
    const double *sx, const double *sy, const double *radii_px,
    const double *width_px,
    const int *stroke_rgb, const double *stroke_alpha,
    const int *fill_rgb, const double *fill_alpha)
{
    if (count <= 0 || sx == NULL || sy == NULL || radii_px == NULL) return 0;

    /* Fills first, in submission order: the Python sender pushes the whole
       run of discs before any outline (AddCircles then the strip groups). */
    for (int i = 0; i < count; i++) {
        if (g_circle_count >= g_rtm_budgets.max_shapes || g_draw_cmd_count >= g_rtm_budgets.max_draw_cmds)
            return i;
        g_circles[g_circle_count] = (Circle){
            (float)sx[i], (float)sy[i], (float)radii_px[i],
            fill_rgb ? fill_rgb[i * 3] : 255,
            fill_rgb ? fill_rgb[i * 3 + 1] : 255,
            fill_rgb ? fill_rgb[i * 3 + 2] : 255,
            0, 0, 0, 0.0f, 1.0f, fill_alpha ? (float)fill_alpha[i] : 1.0f,
        };
        g_draw_cmds[g_draw_cmd_count++] =
            (DrawCmd){ CMD_CIRCLE, g_circle_count, g_paint_z };
        g_circle_count++;
    }

    int *segs = (int *)malloc(sizeof(int) * (size_t)count);
    if (segs == NULL) return count;
    for (int i = 0; i < count; i++) segs[i] = RunSegments(radii_px[i]);

    /* Outlines grouped by segment count, groups in first-appearance order:
       that is the dict the Python sender built, which is also the order the
       strips were submitted in (so overlapping rings keep their layering). */
    for (int i = 0; i < count; i++) {
        int want = segs[i];
        int first = 1;
        for (int k = 0; k < i; k++) {
            if (segs[k] == want) { first = 0; break; }
        }
        if (!first) continue;
        for (int j = 0; j <= want; j++) {
            double a = 2.0 * RUN_PI * (double)j / (double)want;
            g_run_c[j] = cos(a);
            g_run_s[j] = sin(a);
        }
        int n_pts = want + 1;
        for (int k = i; k < count; k++) {
            if (segs[k] != want) continue;
            double x = sx[k], y = sy[k], r = radii_px[k];
            for (int j = 0; j < n_pts; j++) {
                g_run_xy[j * 2] = (float)(x + g_run_c[j] * r);
                g_run_xy[j * 2 + 1] = (float)(y - g_run_s[j] * r);
            }
            int widths[RUN_MAX_LAYERS];
            float alphas[RUN_MAX_LAYERS];
            int n_layers = RunStrokeLayers(
                width_px ? width_px[k] : 1.0,
                stroke_alpha ? stroke_alpha[k] : 1.0, widths, alphas);
            int cr = stroke_rgb ? stroke_rgb[k * 3] : 255;
            int cg = stroke_rgb ? stroke_rgb[k * 3 + 1] : 255;
            int cb = stroke_rgb ? stroke_rgb[k * 3 + 2] : 255;
            for (int l = 0; l < n_layers; l++) {
                AddLineStripImpl(g_run_xy, NULL, n_pts, (float)widths[l], 0,
                                 cr, cg, cb, alphas[l]);
            }
        }
    }
    free(segs);
    return count;
}

/* A Surface is thousands of 16-point cells and each used to cost one Python
   walk through `_send_vmobject` (colour resolution, per-face projection,
   stroke decode, mitre repair) before two ctypes calls.  The per-face work is
   identical in shape, so the Python sender now prepares the whole run with
   numpy and this loop replays it: one AddBezierPath and one AddLineStrip per
   face, in submission order, so the caps (MAX_BEZIER_PATHS, MAX_LINE_STRIPS)
   and every earlier/later shape keep exactly the layering the per-face calls
   produced.  The fill must stay on AddBezierPath: its scanline rasteriser and
   two-stop gradient are what the pixels were measured against (an AddPolygon
   fan is a different rasteriser and a flat colour).

   `paths` is count*16 screen points, stride 3; `stroke_xy` is
   count*stroke_stride points, stride 2, of which `stroke_n` are used.  Every
   outline vertex of a face carries the same alpha, which is what the per-face
   ctypes alphas array held.  `depths` is the per-unit paint depth the queue
   would have published. */
RTM_EXPORT void AddFaceRun(
    int count, const float *paths,
    const float *depths,
    const float *stroke_xy, int stroke_stride, const int *stroke_n,
    const float *stroke_alpha, const int *stroke_rgb,
    const int *stroke_width,
    const int *fill_rgb, const int *fill_rgb2,
    const float *grad, const float *fill_alpha,
    const unsigned char *show_fill, const float *alpha)
{
    if (count <= 0 || paths == NULL) return;
    if (stroke_stride <= 0) stroke_stride = 5;
    for (int i = 0; i < count; i++) {
        /* Each cell carries the paint depth its queue unit would have set
           before painting, so a mesh behind it depth-tests exactly as the
           per-face calls did. */
        if (depths) g_paint_z = depths[i];
        int sr = stroke_rgb ? stroke_rgb[i * 3] : 255;
        int sg = stroke_rgb ? stroke_rgb[i * 3 + 1] : 255;
        int sb = stroke_rgb ? stroke_rgb[i * 3 + 2] : 255;
        int fr = fill_rgb ? fill_rgb[i * 3] : 255;
        int fg = fill_rgb ? fill_rgb[i * 3 + 1] : 255;
        int fb = fill_rgb ? fill_rgb[i * 3 + 2] : 255;
        int fr2 = fill_rgb2 ? fill_rgb2[i * 3] : fr;
        int fg2 = fill_rgb2 ? fill_rgb2[i * 3 + 1] : fg;
        int fb2 = fill_rgb2 ? fill_rgb2[i * 3 + 2] : fb;
        const float *g = grad ? grad + (size_t)i * 4 : NULL;
        AddBezierPath(paths + (size_t)i * 16 * 3, 16,
                      sr, sg, sb, 0.0f,
                      fr, fg, fb,
                      fill_alpha ? fill_alpha[i] : 1.0f,
                      1.0f, 0, show_fill ? (int)show_fill[i] : 1,
                      alpha ? alpha[i] : 1.0f,
                      fr2, fg2, fb2,
                      g ? g[0] : 0.0f, g ? g[1] : 0.0f,
                      g ? g[2] : 0.0f, g ? g[3] : 0.0f);
        int ns = stroke_n ? stroke_n[i] : 5;
        if (ns < 2 || stroke_xy == NULL) continue;
        if (ns > 1024) ns = 1024;
        float per_vertex[1024];
        float sa = stroke_alpha ? stroke_alpha[i] : 1.0f;
        for (int k = 0; k < ns; k++) per_vertex[k] = sa;
        AddLineStripImpl(
            stroke_xy + (size_t)i * (size_t)stroke_stride * 2,
            per_vertex, ns,
            stroke_width ? (float)stroke_width[i] : 0.0f,
            0, sr, sg, sb, 1.0f);
    }
}

RTM_EXPORT void AddLine(float x1, float y1, float x2, float y2, int width, int r, int g, int b, float alpha) {
    if (g_line_count < g_rtm_budgets.max_shapes && g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
        g_lines[g_line_count] = (LineObj){ x1, y1, x2, y2, width, r, g, b, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_LINE, g_line_count, g_paint_z };
        g_line_count++;
    }
}

RTM_EXPORT void AddEllipse(float x, float y, float rx, float ry, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha) {
    if (g_ellipse_count < g_rtm_budgets.max_shapes && g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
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
    if (g_polygon_count < g_rtm_budgets.max_shapes && g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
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
    if (g_dashed_line_count < g_rtm_budgets.max_shapes && g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
        g_dashed_lines[g_dashed_line_count] = (DashedLineObj){ x1, y1, x2, y2, width, r, g, b, dash_length, gap_length, alpha };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_DASHED_LINE, g_dashed_line_count, g_paint_z };
        g_dashed_line_count++;
    }
}

RTM_EXPORT void AddPoint(float x, float y, int r, int g, int b, float alpha, float radius) {
    if (g_point_count < g_rtm_budgets.max_shapes && g_draw_cmd_count < g_rtm_budgets.max_draw_cmds) {
        g_points[g_point_count] = (PointObj){ x, y, r, g, b, alpha, radius };
        g_draw_cmds[g_draw_cmd_count++] = (DrawCmd){ CMD_POINT, g_point_count, g_paint_z };
        g_point_count++;
    }
}

RTM_EXPORT void AddImageQuad(unsigned long long token, unsigned long long digest, const unsigned char *rgba, int w, int h, const float *xy8, float opacity) {
    if (g_image_quad_count >= MAX_IMAGE_QUADS || g_draw_cmd_count >= g_rtm_budgets.max_draw_cmds) return;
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

void DrawState_Render(void) {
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
}
