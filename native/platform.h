#ifndef PLATFORM_H
#define PLATFORM_H

#include "rtm_export.h"

#ifdef __cplusplus
extern "C" {
#endif

RTM_EXPORT int Vulkan_Init(int w, int h);
// Same as Vulkan_Init, but the window is created WITHOUT being shown, so
// offline work (frame export, fast record) never pops a window up.  Use
// Vulkan_SetWindowVisible(1) later to reveal it.
RTM_EXPORT int Vulkan_InitEx(int w, int h, int hidden);
// Show/hide the window after creation (SW_SHOW / SW_HIDE).
RTM_EXPORT void Vulkan_SetWindowVisible(int visible);
// Present without waiting for the display (1) or with vsync (0).  Offline
// records use 1: FIFO would cap them at the refresh rate.
RTM_EXPORT void Vulkan_SetUnpaced(int unpaced);
RTM_EXPORT int Vulkan_Tick(void);
// Arm the next drawn frame to copy itself into the readback staging buffer
// (before present, while the image is still ours).  Call before the tick that
// draws the frame you want; then SaveScreenshot/SaveScreenshotRaw can read it.
// Returns the ring slot the pixels will land in (>= 0), or -1 when there is no
// frame to read -- pass it to SaveScreenshotSlotBGRA to read that exact frame
// later, which is how a record loop hides the GPU wait.
RTM_EXPORT int Vulkan_RequestReadback(void);
// Report the swapchain extent the next readback will produce (the authoritative
// size for a SaveScreenshotRaw buffer).  Returns 0 when nothing is initialised.
RTM_EXPORT int Vulkan_GetReadbackSize(int *w, int *h);
RTM_EXPORT void Vulkan_Shutdown(void);

RTM_EXPORT void AddRect(float x, float y, float hw, float hh, float rot, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha);
// Emit a whole run of stroke-only circles: the fill discs, then the outline
// strips (with the stroke-layer split) grouped by segment count.  `sx`/`sy`
// are screen pixels, `radii_px` the on-screen radius, `width_px` the stroke
// band in pixels and {stroke,fill}_rgb/al* the per-circle colour.  Mirrors
// window/paint.py::_send_circle_batch exactly; returns how many were sent.
RTM_EXPORT int AddCircleRun(int count,
                            const double *sx, const double *sy,
                            const double *radii_px, const double *width_px,
                            const int *stroke_rgb,
                            const double *stroke_alpha,
                            const int *fill_rgb, const double *fill_alpha);

RTM_EXPORT void AddCircle(float x, float y, float radius, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha);
RTM_EXPORT void AddLine(float x1, float y1, float x2, float y2, int width, int r, int g, int b, float alpha);
RTM_EXPORT void AddEllipse(float x, float y, float rx, float ry, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, float stroke_progress, float alpha);
RTM_EXPORT void AddPolygon(float x, float y, int r, int g, int b, int border_r, int border_g, int border_b, float border_width, int vert_count, const float* verts, float stroke_progress, float alpha, int close_path);
RTM_EXPORT void AddDashedLine(float x1, float y1, float x2, float y2, int width, int r, int g, int b, float dash_length, float gap_length, float alpha);
RTM_EXPORT void AddPoint(float x, float y, int r, int g, int b, float alpha, float radius);
// Emit a run of fill-only bezier paths (one AddBezierPath each, same
// order).  pointers[i] -> counts[i] screen-space points, stride 3.
RTM_EXPORT void AddBezierRun(
    int count, const void *const *world_points, const int *counts,
    const float *scale, const float *ax, const float *ay,
    const float *offx, const float *offy, const float *bdy,
    const double *const *fill_rows, const int *fill_n,
    const double *const *stroke_rows, const int *stroke_n,
    const float *alpha);

RTM_EXPORT void AddBezierPath(const float *points, int num_points, int sr, int sg, int sb, float stroke_width, int fr, int fg, int fb, float fill_opacity, float progress, int show_stroke, int show_fill, float alpha, int fr2, int fg2, int fb2, float gx1, float gy1, float gx2, float gy2);
// Textured quad: ``rgba`` (w*h*4 bytes) is uploaded once under ``token`` and
// reused for later frames; ``xy8`` holds the four corners in window pixels, in
// top-left, top-right, bottom-right, bottom-left order.
RTM_EXPORT void AddImageQuad(unsigned long long token, unsigned long long digest, const unsigned char *rgba, int w, int h, const float *xy8, float opacity);

// Depth-tested mesh: x,y,z,r,g,b,a per vertex, already in NDC.  The indexed
// variant uses 4 vertices + 6 uint32 indices per quad instead of 6 vertices.
RTM_EXPORT void AddMesh(int vertex_count, const float *verts);
RTM_EXPORT void AddMeshIndexed(int vertex_count, const float *verts,
                                          int index_count,
                                          const unsigned int *indices);

// Lit mesh: x,y,z,nx,ny,nz,r,g,b,a per vertex, normals in camera space.
RTM_EXPORT void AddMeshLit(int vertex_count, const float *verts);
RTM_EXPORT void AddMeshIndexedLit(int vertex_count,
                                             const float *verts,
                                             int index_count,
                                             const unsigned int *indices);
// Camera-space light + material for the lit mesh pipeline.
RTM_EXPORT void SetMeshLight(float dx, float dy, float dz,
                                        float ambient, float diffuse,
                                        float specular, float shininess);

// Depth of the paint unit currently being submitted (0 nearest, 1 farthest).
// It is recorded with each queued primitive and used by the depth test against
// the mesh; 0 keeps 2D overlays on top.
RTM_EXPORT void SetPaintDepth(float z);

// Offscreen bloom + tonemap.  `enabled` 0 restores the untouched scene path.
// tonemap: 0 none, 1 aces, 2 reinhard.
RTM_EXPORT void SetPost(int enabled, float threshold, float knee,
                                   float strength, float exposure,
                                   float radius, int tonemap);

// Background colour used to clear the frame (linear RGB 0..1); scenes with a
// custom `camera.background_color` publish theirs each frame.
RTM_EXPORT void SetBackgroundColor(float r, float g, float b);
RTM_EXPORT void ClearShapes(void);
RTM_EXPORT int SaveScreenshot(const char *path);

// SaveScreenshotRaw fills a caller-provided buffer with raw BGR pixels (no
// 54-byte BMP header, no disk I/O).  ``out_cap`` is the buffer's size in BYTES
// and is mandatory: the swapchain extent can shrink under us (the user drags
// the window smaller), and the old two-argument form trusted the caller's
// win_w/win_h and wrote rowBytes*h bytes straight past the end of a buffer
// sized for the OLD extent.  Returns 1 on success and sets *out_size to the
// number of bytes written.
RTM_EXPORT int SaveScreenshotRaw(unsigned char *out, int out_cap, int *out_size);

// Same readback, raw BGRA and no colour conversion (see platform.c).
RTM_EXPORT int SaveScreenshotRawBGRA(unsigned char *out, int out_cap, int *out_size);

// Read the ring slot Vulkan_RequestReadback returned, waiting for THAT slot's
// copy (see platform.c: SS_SLOTS).  Returns 0 when the slot holds no completed
// copy.  Optional export: a build that lacks it keeps the immediate
// SaveScreenshotRawBGRA path.
RTM_EXPORT int SaveScreenshotSlotBGRA(int slot, unsigned char *out,
                                                 int out_cap, int *out_size);

#if defined(__APPLE__)
// macOS only: probe whether the rendered image can go to VideoToolbox
// without a CPU readback (vt_record.m; run scripts/probe_mac_vt.py).
RTM_EXPORT int Vulkan_VTProbe(void);

// Opt-in recorder (RTM_MAC_VT=1): the swapchain image is blitted on the GPU
// into an AVAssetWriter pixel buffer, so no 1080p readback and no ffmpeg pipe.
RTM_EXPORT int Vulkan_VTStart(const char *path, int width, int height,
                              int fps, int bitrate);
RTM_EXPORT int Vulkan_VTCapture(int frame_index);
RTM_EXPORT int Vulkan_VTFinish(void);
#endif

// Rendered polyline: up to MAX_STRIP_POINTS vertices, copied verbatim.  Exposed
// for the text/line-strip senders; silently truncates above the cap (see
// draw_line.c).
RTM_EXPORT void AddLineStrip(const float *points, const float *alphas,
                                        int num_points, int width,
                                        int r, int g, int b, float alpha);

// Exact-width variant: the quad is `width` pixels, not `width + 1`, so
// sub-pixel widths rasterise at the requested coverage instead of being
// truncated to the integer API's core+edge layers.
RTM_EXPORT void AddLineStripF(const float *points, const float *alphas,
                                         int num_points, float width,
                                         int r, int g, int b, float alpha);

// One call for a whole batch of strips that share a point count (a run of
// circles, a row of glyphs).  `points` is strip_count * num_points * 2 floats;
// entry `i` draws strip `strip_indices[i]` at `widths[i]` / rgba
// `rgbs[3i..3i+2]` / `alphas[i]` -- the same strips may be drawn several
// times, which is how the fractional-width core+edge layers are emitted.
// Equivalent to looping AddLineStrip over the same arguments, minus one
// Python/ctypes crossing per strip (~4 ms on an 800-circle frame).
RTM_EXPORT void AddLineStrips(int count, const float *points, int num_points,
                              const int *strip_indices, const int *widths,
                              const int *rgbs, const float *alphas);

// Fill-only circle batch (the stroke goes through AddLineStrips).  `xy` is
// count*2 floats; the rest are per-circle arrays.  One crossing instead of one
// per circle (~2 ms on an 800-circle frame).
// In-place 2D rotation of `count` xyz points about their bounding-box centre
// (the leaf fast path of Mobject.rotate).  `m00..m11` are the upper-left 2x2
// of a Z-axis rotation, so z is untouched.  Doing the min/max/dot/add in one
// C loop removes ~10 us of numpy call overhead per mobject.
RTM_EXPORT void RotatePointsAboutCenter(double *pts, int count,
                                        double m00, double m01,
                                        double m10, double m11);

// Classify a (n, pts_per, 3) double run as circles in one call; fills
// out_valid/out_cx/out_cy/out_r (all n long) and returns how many are
// circles.  See window/paint.py::_send_circle_batch.
RTM_EXPORT int ClassifyCircleRun(const double *pts, int n, int pts_per,
                                 unsigned char *out_valid,
                                 double *out_cx, double *out_cy,
                                 double *out_r);

RTM_EXPORT void AddCircles(int count, const float *xy, const float *radius,
                           const int *rgbs, const float *alphas);

#ifdef __cplusplus
}
#endif

#endif