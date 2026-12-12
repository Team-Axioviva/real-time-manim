#ifndef RTM_BUDGET_H
#define RTM_BUDGET_H

#include <stdint.h>

/*
 * Per-frame work budgets, derived from the swapchain size (RESOLUTION_PLAN.md
 * S4).  The renderer itself has never been resolution bound: every primitive is
 * projected through ToNDC and the extent is queried from the surface.  What was
 * fixed is how much CPU work one frame may submit before a pool overflows.
 * Those overflow checks are SILENT (`PushVertex` returns 0 and the primitive is
 * dropped), so at 2160p a dense Surface lost its fills past the 1080p cap.
 *
 * The historical 1080p constants are kept verbatim as the floor.  At or below
 * 1920x1080 the derived value is exactly that constant, so every 1080p frame is
 * bit-for-bit what it always was (the four bench scenes never reach the vertex
 * cap: their measured per-frame high-water is < 0.6 M vertices).  Above 1080p:
 *
 *     pixels     = W*H  (2 073 600 at 1920x1080)
 *     vertices   = 4 194 304                            if pixels <= 2 073 600
 *                  max(4 194 304, ceil(2.5 * pixels))   otherwise
 *     strip pts  = max(2 097 152, ceil(2 097 152 * pixels / 2 073 600))
 *     bezier seg = max(  393 216, ceil(  393 216 * pixels / 2 073 600))
 *     shapes     = max(    4 096, ceil(    4 096 * pixels / 2 073 600))
 *     draw cmds  = max(   65 536, ceil(   65 536 * pixels / 2 073 600))
 *
 * 2.5 vertices per surface pixel is measured, not guessed: the 9 800-face
 * `scripts/bench/surface_rtm.py` needs 4.89 M vertices at 1080p (2.36/px),
 * 8.12 M at 1440p (2.20/px) and 17.12 M at 2160p (2.06/px).  Above 1080p the
 * 2.5/px cap therefore leaves 13-21 % headroom over the measured need.  At
 * 1080p the historical constant is kept verbatim (2.02/px), which still clips
 * that particular 9 800-face scene exactly as it did before -- deliberately,
 * because raising it would change 1080p output.  Any surface that *fits* at
 * 1080p (<= 4.19 M) needs <= 4.1x at 2160p, i.e. <= 17.2 M, comfortably inside
 * the 20.7 M derived cap.  The vertex cap is the only one a dense fill reaches;
 * the strip/segment pools are scene-complexity bound and the measured 1080p
 * high-water is ~78 k / ~33 k against 2.10 M / 393 k, so the area-scaled values
 * are deliberately generous.
 *
 * Memory accounting, the required 2160p case (the vertex and ring values are
 * the ones actually derived there; the strip/segment/shape/command pools are
 * the area-scaled values).  "CPU" is the tessellator scratch array, "GPU" the
 * host-visible upload buffer of the same size:
 *
 *   vertices   20 736 000 * 7 floats * 4 B = 553.8 MiB CPU + 553.8 MiB GPU
 *   strips      8 388 608 points * 12 B     =  96.0 MiB
 *   beziers     1 572 864 segs   * 32 B     =  48.0 MiB
 *   shapes         16 384 * ~820 B          =  12.8 MiB (seven typed pools)
 *   draw cmds     262 144 * 12 B            =   3.0 MiB
 *   readback    8 slots * W*H*4             = 253.1 MiB (256 MiB ring budget)
 *                                      total ~1.49 GiB at 2160p
 *
 * Hard ceilings (so 8K cannot ask for 16x the memory): vertices 20 971 520
 * (560 MiB CPU + 560 MiB GPU), strips 16 777 216 points (192 MiB), segments
 * 4 194 304 (128 MiB), shapes 65 536, draw commands 1 048 576.  Above 4K the
 * vertex ceiling binds; a Surface denser than the cap allows could then clip,
 * but 2160p -- the required target -- is fully covered.
 *
 * Every allocation is checked.  If a pool cannot grow, the budget is pinned to
 * the capacity that actually exists and a `[RTM budgets]` warning is printed,
 * so an out-of-memory machine degrades to "the old 1080p cap" instead of
 * writing out of bounds.  The derived 2160p vertex cap (20.74 M) is above the
 * measured worst case (17.12 M), so the required target cannot reach a cap in
 * the first place; the silent `PushVertex` overflow can only happen for a
 * scene denser than that documented case, or after an OOM pin -- and both are
 * reported at init rather than discovered as a missing half-shape.  Nothing
 * here changes the render pipeline, the NDC projection or the emitted pixels
 * other than allowing more of them.
 */

/* 1920 * 1080: the reference surface the constants were measured on. */
#define RTM_PIXELS_1080P 2073600u

/* Floors = the historical constants (do not lower: 1080p output is a baseline). */
#define RTM_VERTICES_FLOOR 4194304u
#define RTM_STRIP_POOL_FLOOR 2097152u
#define RTM_BEZIER_SEG_POOL_FLOOR 393216u
#define RTM_SHAPES_FLOOR 4096u
#define RTM_DRAW_CMDS_FLOOR 65536u

/* CubicSeg is two float[4] (4 control points in x and y) = 32 bytes.  Kept
   here because the type itself is private to draw/draw_bezier.c. */
#define RTM_BEZIER_SEG_BYTES 32u

/* Ceilings: bounded worst-case host + GPU memory.  See the table above. */
#define RTM_VERTICES_CEILING 20971520u
#define RTM_STRIP_POOL_CEILING 16777216u
#define RTM_BEZIER_SEG_POOL_CEILING 4194304u
#define RTM_SHAPES_CEILING 65536u
#define RTM_DRAW_CMDS_CEILING 1048576u

/* Readback ring: staged frames are W*H*4 bytes each; keep the ring under
 * 256 MiB but never fewer than two slots (the record loop reads frame k after
 * frame k+1 was submitted).  At 1080p that is 8 slots / 63 MiB, at 2160p
 * 8 slots / 253 MiB, and even 8K stays at 2 slots / 253 MiB. */
#define RTM_READBACK_BUDGET_BYTES (256ull * 1024ull * 1024ull)
#define RTM_READBACK_SLOTS_MIN 2u
#define RTM_READBACK_SLOTS_MAX 8u

typedef struct {
    uint32_t width;
    uint32_t height;
    uint64_t pixels;

    uint32_t max_vertices;       /* per frame, all primitives */
    uint32_t strip_pool_points;  /* shared line-strip point pool */
    uint32_t bezier_seg_pool;    /* shared cubic segment pool */
    uint32_t max_shapes;         /* per primitive-type queue */
    uint32_t max_draw_cmds;      /* replay command list */
    uint32_t readback_slots;     /* staging ring depth */

    /* Live memory footprint of the bindings above (for the init log/tests). */
    uint64_t vertex_bytes;       /* CPU scratch; GPU mirror is the same size */
    uint64_t strip_pool_bytes;
    uint64_t bezier_seg_bytes;
    uint64_t shape_bytes;
    uint64_t readback_bytes;
} RtmBudgets;

extern RtmBudgets g_rtm_budgets;

/* Recompute every budget for a surface size and resize the pools that grew.
 * Called from CreateSwapchain (after the extent is final) and from the
 * headless RtmTest_SetSurfaceSize probe.  Safe to call repeatedly; pools only
 * ever grow and never shrink, so a resize back to 1080p keeps the larger
 * buffers but uses the 1080p cap. */
void RtmBudgetsApply(int width, int height);

/* Release the dynamic pools (a 1080p run keeps using the static floor arrays,
 * so this is where a 4K run's heap blocks go).  Called from Render_Cleanup. */
void RtmBudgetsRelease(void);

/* Implemented by the module that owns each pool. */
void RtmResizeVertexPool(void);
void RtmResizeStripPool(void);
void RtmResizeBezierPool(void);
void RtmResizeShapePools(void);
void RtmReleaseVertexPool(void);
void RtmReleaseStripPool(void);
void RtmReleaseBezierPool(void);
void RtmReleaseShapePools(void);

#endif /* RTM_BUDGET_H */
