// vt_record.m - macOS zero-copy recording probe.
//
// The renderer reads every frame back to the CPU and pipes it into ffmpeg.
// On an M4 that fixed cost (~10 ms/frame) is what makes light scenes lose to
// Cairo, which never leaves CPU memory.  The way out is to hand the rendered
// image straight to the media engine:
//
//     Vulkan swapchain image -> MTLTexture -> CVPixelBuffer -> VideoToolbox
//
// This file is the first step, not the recorder yet.  It answers the two
// questions the integration depends on, in one call:
//
//   1. Can the swapchain image be exported as an IOSurface-backed MTLTexture?
//      If yes, VideoToolbox can read it without a CPU copy or a Metal blit.
//      If no, the zero-copy path needs a GPU blit into a texture we own.
//   2. How fast does the macOS media engine encode 1080p BGRA on this machine?
//      That is the ceiling the recorder would get, independent of Vulkan.
//
// Vulkan_VTProbe() prints the answers to stderr and returns a bitmask:
//   1 = vkExportMetalObjectsEXT is available and returned a texture
//   2 = that texture has an IOSurface
//   4 = at least one hardware H.264 encoder is listed
//   8 = the synthetic 60-frame encode completed
//
// Nothing here runs unless Python calls the export; the default recorder is
// untouched.

#import <AVFoundation/AVFoundation.h>
#import <CoreVideo/CoreVideo.h>
#import <Metal/Metal.h>
#import <VideoToolbox/VideoToolbox.h>
#import <IOSurface/IOSurface.h>

#include <stdio.h>
#include <string.h>
// MacTypes.h already defines Rect/Circle; rename OUR type tokens exactly as
// platform_mac.m does before pulling the shared headers in.
#define Rect ManimRect
#define Circle ManimCircle
#include "vulkan_core.h"
#undef Rect
#undef Circle

#if __has_include(<vulkan/vulkan_beta.h>)
#include <vulkan/vulkan_beta.h>
#endif

// Older SDKs ship VK_EXT_metal_objects in vulkan_beta.h; if it is missing,
// declare the two structs with their stable sType values.  MoltenVK is the
// only implementation this build targets (macOS).
#if !defined(VK_EXT_metal_objects)
typedef struct VkExportMetalTextureInfoEXT {
    VkStructureType sType;
    const void *pNext;
    VkImage image;
    VkBufferView bufferView;
    VkImageView imageView;
    uint32_t plane;
    void *mtlTexture;
} VkExportMetalTextureInfoEXT;

typedef struct VkExportMetalObjectsInfoEXT {
    VkStructureType sType;
    const void *pNext;
} VkExportMetalObjectsInfoEXT;

#define VK_STRUCTURE_TYPE_EXPORT_METAL_OBJECTS_INFO_EXT ((VkStructureType)1000311000)
#define VK_STRUCTURE_TYPE_EXPORT_METAL_TEXTURE_INFO_EXT ((VkStructureType)1000311001)
#endif

typedef void (*RTM_ExportMetalObjects)(VkDevice, VkExportMetalObjectsInfoEXT *);

static id<MTLTexture> rtm_export_swapchain_texture(void) {
    if (!g_dev || !g_swapchain_imgs || g_swapchain_img_count == 0) return nil;
    RTM_ExportMetalObjects fn =
        (RTM_ExportMetalObjects)vkGetDeviceProcAddr(g_dev, "vkExportMetalObjectsEXT");
    if (!fn) return nil;

    VkExportMetalTextureInfoEXT tex;
    memset(&tex, 0, sizeof(tex));
    tex.sType = VK_STRUCTURE_TYPE_EXPORT_METAL_TEXTURE_INFO_EXT;
    tex.image = g_swapchain_imgs[g_last_img_idx];

    VkExportMetalObjectsInfoEXT info;
    memset(&info, 0, sizeof(info));
    info.sType = VK_STRUCTURE_TYPE_EXPORT_METAL_OBJECTS_INFO_EXT;
    info.pNext = &tex;

    fn(g_dev, &info);
    return (id<MTLTexture>)tex.mtlTexture;
}

// One synthetic 60-frame encode with the settings a recorder would use.  The
// pixel buffers are filled by memset, so the number is "fill + convert +
// encode", which is the recorder's per-frame budget minus Vulkan and the
// readback it removes.
static int rtm_synthetic_encode(double *ms_per_frame) {
    int w = 1920, h = 1080, fps = 60, frames = 60, bitrate = 12000000;
    NSString *path = [NSTemporaryDirectory()
        stringByAppendingPathComponent:@"rtm_vt_probe.mp4"];
    [[NSFileManager defaultManager] removeItemAtPath:path error:NULL];
    NSError *err = nil;

    AVAssetWriter *writer = [[AVAssetWriter alloc] initWithURL:[NSURL fileURLWithPath:path]
                                                     fileType:AVFileTypeMPEG4
                                                        error:&err];
    if (!writer) {
        fprintf(stderr, "[vt] AVAssetWriter: %s\n",
                err ? [[err localizedDescription] UTF8String] : "?");
        return 0;
    }
    NSDictionary *settings = @{
        AVVideoCodecKey: AVVideoCodecTypeH264,
        AVVideoWidthKey: @(w),
        AVVideoHeightKey: @(h),
        AVVideoCompressionPropertiesKey: @{
            AVVideoAverageBitRateKey: @(bitrate),
            AVVideoMaxKeyFrameIntervalKey: @(fps * 2),
            AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
        },
        // The default x264 pipe writes full-range H.264; AVAssetWriter's
        // hardware path is limited-range and tags it here, so a decoder
        // expands it back.  Verify colours against the pipe before shipping.
        AVVideoColorPropertiesKey: @{
            AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2,
            AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2,
            AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2,
        },
    };
    AVAssetWriterInput *input =
        [[AVAssetWriterInput alloc] initWithMediaType:AVMediaTypeVideo
                                       outputSettings:settings];
    input.expectsMediaDataInRealTime = NO;
    NSDictionary *attrs = @{
        (id)kCVPixelBufferPixelFormatTypeKey: @(kCVPixelFormatType_32BGRA),
        (id)kCVPixelBufferWidthKey: @(w),
        (id)kCVPixelBufferHeightKey: @(h),
        (id)kCVPixelBufferIOSurfacePropertiesKey: @{},
        (id)kCVPixelBufferMetalCompatibilityKey: @YES,
    };
    AVAssetWriterInputPixelBufferAdaptor *adaptor =
        [[AVAssetWriterInputPixelBufferAdaptor alloc]
            initWithAssetWriterInput:input
            sourcePixelBufferAttributes:attrs];
    [writer addInput:input];
    if (![writer startWriting]) {
        fprintf(stderr, "[vt] startWriting: %s\n",
                [[[writer error] localizedDescription] UTF8String]);
        [adaptor release];
        [input release];
        [writer release];
        return 0;
    }
    [writer startSessionAtSourceTime:kCMTimeZero];

    NSDate *started = [NSDate date];
    int encoded = 0;
    for (int i = 0; i < frames; i++) {
        CVPixelBufferRef pb = NULL;
        if (CVPixelBufferPoolCreatePixelBuffer(NULL, adaptor.pixelBufferPool, &pb)
                != kCVReturnSuccess || !pb) break;
        CVPixelBufferLockBaseAddress(pb, 0);
        memset(CVPixelBufferGetBaseAddress(pb), 16 + (i * 7) % 200,
               CVPixelBufferGetDataSize(pb));
        CVPixelBufferUnlockBaseAddress(pb, 0);

        int waited = 0;
        while (!input.readyForMoreMediaData && waited < 10000) {
            usleep(200);
            waited++;
        }
        BOOL ok = [adaptor appendPixelBuffer:pb
                         withPresentationTime:CMTimeMake(i, fps)];
        CVPixelBufferRelease(pb);
        if (!ok) break;
        encoded++;
    }
    [input markAsFinished];
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    [writer finishWritingWithCompletionHandler:^{
        dispatch_semaphore_signal(done);
    }];
    dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW,
                                               30 * NSEC_PER_SEC));
    double elapsed = -[started timeIntervalSinceNow];
    *ms_per_frame = encoded ? elapsed / encoded * 1000.0 : 0.0;
    fprintf(stderr, "[vt] synthetic encode: %d frames in %.2f s (%.1f ms/frame) status=%ld\n",
            encoded, elapsed, *ms_per_frame, (long)writer.status);
    [[NSFileManager defaultManager] removeItemAtPath:path error:NULL];
    [adaptor release];
    [input release];
    [writer release];
    return encoded == frames;
}

int Vulkan_VTProbe(void) {
    int mask = 0;

    id<MTLTexture> tex = rtm_export_swapchain_texture();
    if (tex) {
        mask |= 1;
        IOSurfaceRef surface = tex.iosurface;
        fprintf(stderr,
                "[vt] exported swapchain texture: %lux%lu fmt=%lu iosurface=%s\n",
                (unsigned long)tex.width, (unsigned long)tex.height,
                (unsigned long)tex.pixelFormat, surface ? "yes" : "no");
        if (surface) {
            mask |= 2;
            fprintf(stderr, "[vt] IOSurface %zux%zu bytesPerRow=%zu\n",
                    IOSurfaceGetWidth(surface), IOSurfaceGetHeight(surface),
                    IOSurfaceGetBytesPerRow(surface));
        }
    } else {
        fprintf(stderr, "[vt] swapchain texture export unavailable "
                        "(VK_EXT_metal_objects not enabled?)\n");
    }

    CFArrayRef list = NULL;
    if (VTCopyVideoEncoderList(NULL, &list) == 0 && list) {
        CFIndex n = CFArrayGetCount(list);
        for (CFIndex i = 0; i < n; i++) {
            NSDictionary *enc = (NSDictionary *)CFArrayGetValueAtIndex(list, i);
            NSNumber *hw = [enc objectForKey:(id)kVTVideoEncoderList_IsHardwareAccelerated];
            NSString *name = [enc objectForKey:(id)kVTVideoEncoderList_EncoderName];
            if (hw.boolValue) {
                mask |= 4;
                fprintf(stderr, "[vt] hardware encoder: %s\n", [name UTF8String]);
            }
        }
        CFRelease(list);
    }

    double ms = 0;
    if (rtm_synthetic_encode(&ms)) mask |= 8;
    return mask;
}

// ---------------------------------------------------------------------------
// Recorder: encode the swapchain image without a CPU readback.
//
// Method A: the exported drawable is IOSurface-backed, so the recorder wraps
// that IOSurface in a CVPixelBuffer and lets VideoToolbox read it directly --
// no Metal blit, no per-frame queue stall.  The wrapper is appended one
// capture later, by which time the swapchain has not yet reused the image.
// The drawable's sRGB ICC profile is dropped and the buffer is pinned to
// BT.709 (see VTCapture): left alone, VT would apply an sRGB -> 709 transfer
// and saturated colours come out ~8 levels darker than the x264 pipe.
// ---------------------------------------------------------------------------

static AVAssetWriter *g_vt_writer = nil;
static AVAssetWriterInput *g_vt_input = nil;
static AVAssetWriterInputPixelBufferAdaptor *g_vt_adaptor = nil;
static int g_vt_w = 0, g_vt_h = 0, g_vt_fps = 60;

// A retained copy of the last captured pixel buffer, used by the frozen-wait
// repeat.  Declared here because VTStart resets it.
static CVPixelBufferRef g_vt_last_pb = NULL;

int Vulkan_VTStart(const char *path, int width, int height, int fps, int bitrate) {
    if (g_vt_writer) return 0;
    if (!path || width <= 0 || height <= 0) return 0;
    if (g_vt_last_pb) {
        CVPixelBufferRelease(g_vt_last_pb);
        g_vt_last_pb = NULL;
    }
    if (!rtm_export_swapchain_texture()) return 0;   // no Metal interop here

    @autoreleasepool {
        NSString *p = [NSString stringWithUTF8String:path];
        NSError *err = nil;
        AVAssetWriter *writer =
            [[AVAssetWriter alloc] initWithURL:[NSURL fileURLWithPath:p]
                                      fileType:AVFileTypeMPEG4
                                         error:&err];
        if (!writer) {
            fprintf(stderr, "[vt] writer: %s\n",
                    err ? [[err localizedDescription] UTF8String] : "?");
            return 0;
        }
        NSDictionary *settings = @{
            AVVideoCodecKey: AVVideoCodecTypeH264,
            AVVideoWidthKey: @(width),
            AVVideoHeightKey: @(height),
            AVVideoCompressionPropertiesKey: @{
                AVVideoAverageBitRateKey: @(bitrate),
                AVVideoMaxKeyFrameIntervalKey: @(fps * 2),
                AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
            },
            AVVideoColorPropertiesKey: @{
                AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2,
                AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2,
                AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2,
            },
        };
        AVAssetWriterInput *input =
            [[AVAssetWriterInput alloc] initWithMediaType:AVMediaTypeVideo
                                           outputSettings:settings];
        input.expectsMediaDataInRealTime = NO;
        NSDictionary *attrs = @{
            (id)kCVPixelBufferPixelFormatTypeKey: @(kCVPixelFormatType_32BGRA),
            (id)kCVPixelBufferWidthKey: @(width),
            (id)kCVPixelBufferHeightKey: @(height),
            (id)kCVPixelBufferIOSurfacePropertiesKey: @{},
            (id)kCVPixelBufferMetalCompatibilityKey: @YES,
        };
        AVAssetWriterInputPixelBufferAdaptor *adaptor =
            [[AVAssetWriterInputPixelBufferAdaptor alloc]
                initWithAssetWriterInput:input
                sourcePixelBufferAttributes:attrs];
        [writer addInput:input];
        if (![writer startWriting]) {
            fprintf(stderr, "[vt] startWriting: %s\n",
                    [[[writer error] localizedDescription] UTF8String]);
            [adaptor release];
            [input release];
            [writer release];
            return 0;
        }
        [writer startSessionAtSourceTime:kCMTimeZero];

        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        if (!device) {
            fprintf(stderr, "[vt] no Metal device\n");
            [writer cancelWriting];
            [adaptor release];
            [input release];
            [writer release];
            return 0;
        }
        (void)device;
        g_vt_writer = writer;
        g_vt_input = input;
        g_vt_adaptor = adaptor;
        g_vt_w = width;
        g_vt_h = height;
        g_vt_fps = fps;
        fprintf(stderr, "[vt] method A: wrapping swapchain IOSurfaces directly "
                        "(%u swapchain images)\n", g_swapchain_img_count);
        fprintf(stderr, "[vt] recording %dx%d @ %d fps -> %s\n",
                width, height, fps, path);
        return 1;
    }
}

// One frame whose swapchain IOSurface is wrapped in a CVPixelBuffer but not
// appended yet.  Method A: VideoToolbox reads the drawable's IOSurface
// directly, so there is nothing to blit and nothing to own but the wrapper.
typedef struct {
    CVPixelBufferRef pb;
    int index;
} VTFrame;

#define VT_SLOTS 3
static VTFrame g_vt_frames[VT_SLOTS];
static int g_vt_frame_count = 0;
static int rtm_append_frame(VTFrame *f) {
    if (!f->pb) return 0;
    int waited = 0;
    while (!g_vt_input.readyForMoreMediaData && waited < 10000) {
        usleep(200);
        waited++;
    }
    BOOL ok = [g_vt_adaptor appendPixelBuffer:f->pb
                           withPresentationTime:CMTimeMake(f->index, g_vt_fps)];
    CVPixelBufferRelease(f->pb);
    memset(f, 0, sizeof(*f));
    return ok ? 1 : 0;
}

static int rtm_drain_frames(void) {
    int ok = 1;
    for (int i = 0; i < g_vt_frame_count; i++) {
        ok &= rtm_append_frame(&g_vt_frames[i]);
    }
    g_vt_frame_count = 0;
    return ok;
}

int Vulkan_VTCapture(int frame_index) {
    if (!g_vt_adaptor) return 0;

    @autoreleasepool {
        // Method A: append the previous frame first -- its draw has long
        // completed, and the swapchain has not reused its image yet.
        if (g_vt_frame_count > 0) {
            if (!rtm_append_frame(&g_vt_frames[0])) return 0;
            g_vt_frame_count = 0;
        }

        id<MTLTexture> src = rtm_export_swapchain_texture();
        if (!src || (int)src.width != g_vt_w || (int)src.height != g_vt_h) {
            return 0;
        }
        IOSurfaceRef surface = src.iosurface;
        if (!surface) return 0;          // cannot zero-copy this drawable

        CVPixelBufferRef pb = NULL;
        if (CVPixelBufferCreateWithIOSurface(kCFAllocatorDefault, surface,
                                             NULL, &pb) != kCVReturnSuccess
                || !pb) {
            return 0;                    // fall back to Method B
        }
        // The drawable IOSurface carries the layer's sRGB ICC profile.  Left
        // alone, VT applies an sRGB -> 709 transfer to the source and
        // saturated colours come out ~8 levels darker than the x264 pipe
        // (measured: static-row MAD 4.6, saturated-pixel signed delta -8).
        // The writer converts BGRA -> 709 itself, exactly like the adaptor's
        // pooled buffers, so declare the source 709 and drop the ICC profile.
        CVBufferRemoveAttachment(pb, kCVImageBufferCGColorSpaceKey);
        CVBufferSetAttachment(pb, kCVImageBufferColorPrimariesKey,
                              kCVImageBufferColorPrimaries_ITU_R_709_2,
                              kCVAttachmentMode_ShouldPropagate);
        CVBufferSetAttachment(pb, kCVImageBufferTransferFunctionKey,
                              kCVImageBufferTransferFunction_ITU_R_709_2,
                              kCVAttachmentMode_ShouldPropagate);
        CVBufferSetAttachment(pb, kCVImageBufferYCbCrMatrixKey,
                              kCVImageBufferYCbCrMatrix_ITU_R_709_2,
                              kCVAttachmentMode_ShouldPropagate);

        if (g_vt_last_pb) CVPixelBufferRelease(g_vt_last_pb);
        CVPixelBufferRetain(pb);
        g_vt_last_pb = pb;

        VTFrame *f = &g_vt_frames[g_vt_frame_count++];
        f->pb = pb;
        f->index = frame_index;
        return 1;
    }
}

int Vulkan_VTRepeat(int frame_index) {
    if (!g_vt_adaptor || !g_vt_last_pb) return 0;
    @autoreleasepool {
        CVPixelBufferRetain(g_vt_last_pb);
        VTFrame f = {0};
        f.pb = g_vt_last_pb;
        f.index = frame_index;
        return rtm_append_frame(&f);
    }
}

int Vulkan_VTFinish(void) {
    if (!g_vt_writer) return 0;

    int ok = 0;
    @autoreleasepool {
        // The last pending frame is still mapped to a drawable; make sure its
        // draw (and therefore its present) is done before VT reads it.  One
        // queue wait for the whole recording, not one per frame.
        if (g_gfx_queue) vkQueueWaitIdle(g_gfx_queue);
        rtm_drain_frames();              // the frames still in flight
        if (g_vt_last_pb) {
            CVPixelBufferRelease(g_vt_last_pb);
            g_vt_last_pb = NULL;
        }
        [g_vt_input markAsFinished];
        dispatch_semaphore_t done = dispatch_semaphore_create(0);
        [g_vt_writer finishWritingWithCompletionHandler:^{
            dispatch_semaphore_signal(done);
        }];
        dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW,
                                                   60 * NSEC_PER_SEC));
        ok = (g_vt_writer.status == AVAssetWriterStatusCompleted);
        if (!ok) {
            fprintf(stderr, "[vt] finish: %s\n",
                    [[[g_vt_writer error] localizedDescription] UTF8String]);
        }
        [g_vt_adaptor release];
        g_vt_adaptor = nil;
        [g_vt_input release];
        g_vt_input = nil;
        [g_vt_writer release];
        g_vt_writer = nil;
    }
    return ok;
}
