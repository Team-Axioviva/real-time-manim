#include "vulkan_core.h"
#include "vulkan_texture.h"
#include "vulkan_post.h"
#include "draw_common.h"
#include "rtm_budget.h"
#include "mesh_shaders.h"
#include "mesh_lit_shaders.h"
#include "rtm_export.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#ifndef _WIN32
#include <strings.h>          /* strcasecmp */
#endif

#define VK_CHECK(call) do { \
    VkResult _result = (call); \
    if (_result != VK_SUCCESS) { \
        fprintf(stderr, "[Vulkan ERROR] %s returned %d\n", #call, _result); \
    } \
} while(0)

VkInstance g_inst = VK_NULL_HANDLE;

VkPhysicalDevice g_phys_dev = VK_NULL_HANDLE;

VkDevice g_dev = VK_NULL_HANDLE;

VkQueue g_gfx_queue = VK_NULL_HANDLE;

VkQueue g_present_queue = VK_NULL_HANDLE;

VkSurfaceKHR g_surface = VK_NULL_HANDLE;

VkSwapchainKHR g_swapchain = VK_NULL_HANDLE;

VkFormat g_swapchain_fmt;

VkExtent2D g_swapchain_ext;

/* Live per-frame budgets (rtm_budget.h).  Initialised to the 1080p floor so a
   headless probe that calls the tessellator before any swapchain exists still
   has valid caps; RtmBudgetsApply replaces them at init and on resize. */
RtmBudgets g_rtm_budgets = {
    1920u, 1080u, RTM_PIXELS_1080P,
    RTM_VERTICES_FLOOR, RTM_STRIP_POOL_FLOOR, RTM_BEZIER_SEG_POOL_FLOOR,
    RTM_SHAPES_FLOOR, RTM_DRAW_CMDS_FLOOR, RTM_READBACK_SLOTS_MIN,
    0u, 0u, 0u, 0u, 0u
};

VkImage *g_swapchain_imgs = NULL;

VkImageView *g_swapchain_img_views = NULL;

uint32_t g_swapchain_img_count = 0;

VkRenderPass g_render_pass = VK_NULL_HANDLE;

VkFramebuffer *g_framebuffers = NULL;

/* Multisampled colour target each frame renders into; the render pass resolves
   it into the swapchain image (see CreateRenderPass). */
VkImage g_msaa_img = VK_NULL_HANDLE;
VkDeviceMemory g_msaa_mem = VK_NULL_HANDLE;
VkImageView g_msaa_view = VK_NULL_HANDLE;

VkPipelineLayout g_pipeline_layout = VK_NULL_HANDLE;

VkPipeline g_pipeline = VK_NULL_HANDLE;

VkCommandPool g_cmd_pool = VK_NULL_HANDLE;

VkCommandBuffer *g_cmd_bufs = NULL;

uint32_t g_cmd_buf_count = 0;

VkSemaphore *g_img_avail_sems = NULL;

VkSemaphore *g_render_done_sems = NULL;

VkFence *g_in_flight_fences = NULL;

/* How many entries `g_img_avail_sems` / `g_render_done_sems` /
   `g_in_flight_fences` / `g_cmd_bufs` actually hold.  These four are sized from
   the swapchain's image count, and `CreateSwapchain` is free to return a
   DIFFERENT count on a rebuild (the spec allows the implementation to pick its
   own, and drivers do change it when the window changes display or is
   maximised).  `RecreateSwapchain` used to rebuild only the framebuffers and
   image views, so a rebuild that grew the image count left `g_current_frame`
   walking off the end of the semaphore/fence/command-buffer arrays -- see
   `EnsurePerFrameObjects`. */
uint32_t g_per_frame_count = 0;

VkBuffer g_vert_buf = VK_NULL_HANDLE;

VkDeviceMemory g_vert_buf_mem = VK_NULL_HANDLE;

VkBuffer g_mesh_vert_buf = VK_NULL_HANDLE;

VkDeviceMemory g_mesh_vert_buf_mem = VK_NULL_HANDLE;

VkBuffer g_mesh_index_buf = VK_NULL_HANDLE;

VkDeviceMemory g_mesh_index_buf_mem = VK_NULL_HANDLE;

VkPipeline g_mesh_pipeline = VK_NULL_HANDLE;

VkPipeline g_mesh_lit_pipeline = VK_NULL_HANDLE;

VkPipelineLayout g_mesh_lit_layout = VK_NULL_HANDLE;

VkImage g_depth_img = VK_NULL_HANDLE;

VkDeviceMemory g_depth_mem = VK_NULL_HANDLE;

VkImageView g_depth_view = VK_NULL_HANDLE;

#ifdef _WIN32
HWND g_hwnd = NULL;

HINSTANCE g_hinst = NULL;
#elif defined(__APPLE__)
void *g_metal_layer = NULL;

uint32_t g_last_img_idx = 0;

int g_readback_requested = 0;
int g_readback_available = 0;
uint32_t g_readback_fence_idx = 0;
VkBuffer g_readback_buf = VK_NULL_HANDLE;
VkDeviceMemory g_readback_mem = VK_NULL_HANDLE;
void *g_readback_map = NULL;
#else /* __linux__ */
#include <xcb/xcb.h>
// vulkan.h does not pull in the platform surface headers; VkXcbSurfaceCreateInfoKHR,
// vkCreateXcbSurfaceKHR and VK_KHR_XCB_SURFACE_EXTENSION_NAME live here.
#include <vulkan/vulkan_xcb.h>
xcb_connection_t *g_xcb_conn = NULL;
xcb_window_t g_xcb_win = 0;
int g_xcb_w = 0;
int g_xcb_h = 0;
#endif

bool g_is_ready = false;

/* MSAA_SAMPLE_COUNT is a COMPILE-TIME request (shared_types.h), but the device
   has the last word: `vkCreateImage`/`vkCreateRenderPass`/`vkCreateGraphics-
   Pipeline` all fail if the requested count is not in
   `framebufferColorSampleCounts`.  Integrated and virtualised GPUs commonly top
   out at 4 or 2, so honouring the literal 8 there meant no renderer at all
   instead of slightly softer edges.  Resolved once by ResolveMSAASamples. */
VkSampleCountFlagBits g_msaa_samples = (VkSampleCountFlagBits)MSAA_SAMPLE_COUNT;

uint32_t g_current_frame = 0;

bool g_framebuffer_resized = false;

/* Present pacing.  FIFO is the interactive default (no tearing, and it paces a
   live play to the display), but it also CAPS an offline record to the refresh
   rate: measured, an *empty* scene took 6.88 ms/frame in `tick` while a 40-shape
   scene took 0.31 ms there with the same ~8.2 ms total -- i.e. every frame was
   waiting on the display (8.33 ms = 120 Hz), which also hid every CPU
   optimisation and explained why splitting a record across processes bought
   nothing.  A hidden window has nothing to pace for, so it presents unpaced.
   Changing this flag recreates the swapchain on the next tick. */
int g_unpaced_present = 0;

#include "paint_shaders.h"


VkShaderModule CreateShaderModule(const uint32_t *code, size_t size) {

    VkShaderModuleCreateInfo ci = {0};

    ci.sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO;

    ci.codeSize = size;

    ci.pCode = code;

    VkShaderModule mod;

    VK_CHECK(vkCreateShaderModule(g_dev, &ci, NULL, &mod));

    return mod;

}

uint32_t FindMemoryType(uint32_t type_filter, VkMemoryPropertyFlags props) {

    VkPhysicalDeviceMemoryProperties mem_props;

    vkGetPhysicalDeviceMemoryProperties(g_phys_dev, &mem_props);

    for (uint32_t i = 0; i < mem_props.memoryTypeCount; i++) {

        if ((type_filter & (1 << i)) && 

            (mem_props.memoryTypes[i].propertyFlags & props) == props) {

            return i;

        }

    }

    fprintf(stderr, "Failed to find suitable memory type!\n");

    /* NOT exit(): this runs inside a DLL loaded by the Python interpreter, so
       exit() tears down the whole process -- no traceback, no flush of stdout,
       and any caller's try/except is bypassed.  UINT32_MAX is not a legal
       memory-type index, so every consumer below fails its allocation and
       reports instead of killing the host. */
    return UINT32_MAX;

}

void CreateBuffer(VkDeviceSize size, VkBufferUsageFlags usage,

                  VkMemoryPropertyFlags props, VkBuffer *buf, VkDeviceMemory *mem) {

    VkBufferCreateInfo bi = {0};

    bi.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO;

    bi.size = size;

    bi.usage = usage;

    bi.sharingMode = VK_SHARING_MODE_EXCLUSIVE;

    VK_CHECK(vkCreateBuffer(g_dev, &bi, NULL, buf));

    VkMemoryRequirements mr;

    vkGetBufferMemoryRequirements(g_dev, *buf, &mr);

    VkMemoryAllocateInfo ai = {0};

    ai.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;

    ai.allocationSize = mr.size;

    ai.memoryTypeIndex = FindMemoryType(mr.memoryTypeBits, props);

    VK_CHECK(vkAllocateMemory(g_dev, &ai, NULL, mem));

    VK_CHECK(vkBindBufferMemory(g_dev, *buf, *mem, 0));

}

static int CreateInstance(void) {

    VkApplicationInfo app_info = {0};

    app_info.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO;

    app_info.pApplicationName = "Real Time Manim";

    app_info.applicationVersion = VK_MAKE_VERSION(1, 0, 0);

    app_info.pEngineName = "No Engine";

    app_info.engineVersion = VK_MAKE_VERSION(1, 0, 0);

    app_info.apiVersion = VK_API_VERSION_1_0;

#ifdef _WIN32
    const char *extensions[] = {

        VK_KHR_SURFACE_EXTENSION_NAME,

        VK_KHR_WIN32_SURFACE_EXTENSION_NAME

    };

    VkInstanceCreateInfo ci = {0};

    ci.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;

    ci.pApplicationInfo = &app_info;

    ci.enabledExtensionCount = 2;

    ci.ppEnabledExtensionNames = extensions;

    VkResult create_res = vkCreateInstance(&ci, NULL, &g_inst);

    if (create_res != VK_SUCCESS) {

        fprintf(stderr, "Failed to create Vulkan instance! (VkResult %d)\n",
                (int)create_res);

        return 0;

    }
#elif defined(__APPLE__)
    const char *extensions[] = {

        VK_KHR_SURFACE_EXTENSION_NAME,

        VK_EXT_METAL_SURFACE_EXTENSION_NAME

    };

    VkInstanceCreateInfo ci = {0};

    ci.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;

    ci.pApplicationInfo = &app_info;

    ci.enabledExtensionCount = 2;

    ci.ppEnabledExtensionNames = extensions;

    // MoltenVK is a portability implementation: without this flag the
    // loader hides it and vkEnumeratePhysicalDevices returns nothing.
    ci.flags |= VK_INSTANCE_CREATE_ENUMERATE_PORTABILITY_BIT_KHR;

    if (vkCreateInstance(&ci, NULL, &g_inst) != VK_SUCCESS) {

        fprintf(stderr, "Failed to create Vulkan instance!\n");

        return 0;

    }
#else /* __linux__ */
    const char *extensions[] = {

        VK_KHR_SURFACE_EXTENSION_NAME,

        VK_KHR_XCB_SURFACE_EXTENSION_NAME

    };

    VkInstanceCreateInfo ci = {0};

    ci.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;

    ci.pApplicationInfo = &app_info;

    ci.enabledExtensionCount = 2;

    ci.ppEnabledExtensionNames = extensions;

    VkResult create_res = vkCreateInstance(&ci, NULL, &g_inst);

    if (create_res != VK_SUCCESS) {

        fprintf(stderr, "Failed to create Vulkan instance! (VkResult %d)\n",
                (int)create_res);

        // -9 is VK_ERROR_EXTENSION_NOT_PRESENT: the loader cannot offer
        // VK_KHR_xcb_surface when no Vulkan driver (ICD) is installed, which is
        // the usual cause on a machine without a GPU/driver.
        uint32_t ext_count = 0;

        vkEnumerateInstanceExtensionProperties(NULL, &ext_count, NULL);

        int has_xcb = 0;

        if (ext_count) {

            VkExtensionProperties *props =
                (VkExtensionProperties *)malloc(sizeof(*props) * ext_count);

            if (props &&
                vkEnumerateInstanceExtensionProperties(NULL, &ext_count, props)
                    == VK_SUCCESS) {

                for (uint32_t i = 0; i < ext_count; i++) {

                    if (strcmp(props[i].extensionName, "VK_KHR_xcb_surface") == 0)
                        has_xcb = 1;

                }

            }

            free(props);

        }

        fprintf(stderr, "  %u instance extension(s) available; "
                        "VK_KHR_xcb_surface=%s\n", ext_count,
                has_xcb ? "yes" : "NO");

        return 0;

    }
#endif

    return 1;
}

static int CreateSurface(void) {

#ifdef _WIN32
    VkWin32SurfaceCreateInfoKHR ci = {0};

    ci.sType = VK_STRUCTURE_TYPE_WIN32_SURFACE_CREATE_INFO_KHR;

    ci.hinstance = g_hinst;

    ci.hwnd = g_hwnd;

    if (vkCreateWin32SurfaceKHR(g_inst, &ci, NULL, &g_surface) != VK_SUCCESS) {

        fprintf(stderr, "Failed to create Win32 surface!\n");

        return 0;

    }
#elif defined(__APPLE__)
    VkMetalSurfaceCreateInfoEXT ci = {0};

    ci.sType = VK_STRUCTURE_TYPE_METAL_SURFACE_CREATE_INFO_EXT;

    ci.pLayer = (const CAMetalLayer *)g_metal_layer;

    if (vkCreateMetalSurfaceEXT(g_inst, &ci, NULL, &g_surface) != VK_SUCCESS) {

        fprintf(stderr, "Failed to create Metal surface!\n");

        return 0;

    }
#else /* __linux__ */
    VkXcbSurfaceCreateInfoKHR ci = {0};

    ci.sType = VK_STRUCTURE_TYPE_XCB_SURFACE_CREATE_INFO_KHR;

    ci.connection = g_xcb_conn;

    ci.window = g_xcb_win;

    if (vkCreateXcbSurfaceKHR(g_inst, &ci, NULL, &g_surface) != VK_SUCCESS) {

        fprintf(stderr, "Failed to create XCB surface!\n");

        return 0;

    }
#endif
    return 1;
}

/* ------------------------------------------------------------------------
   GPU selection
   ------------------------------------------------------------------------
   `RTM_VULKAN_DEVICE` picks the physical device.  `MLWindow(device=...)`,
   `fast_record_scene(device=...)` and `FrameServer(device=...)` set the same
   variable, so the spec is one thing everywhere:

     unset / "" / "auto"    a discrete GPU when there is one, otherwise the
                            device with the most device-local memory.  Taking
                            `devs[0]` used to be fine on single-GPU machines,
                            but a hybrid desktop enumerates the integrated GPU
                            first and every offline record silently ran on it.
     "0", "1", ...          index in `vkEnumeratePhysicalDevices` order
     "discrete" / "integrated" / "virtual" / "cpu"
                            the biggest device of that type
     anything else          case-insensitive substring of `deviceName`
                            ("5080", "nvidia", "radeon", ...)

   A spec that matches nothing is an error: the available devices are listed
   on stderr and init fails, because a benchmark that silently ran on the
   wrong GPU is worse than one that did not run. */
static int SpecCaseCmp(const char *a, const char *b) {
#ifdef _WIN32
    return _stricmp(a, b);
#else
    return strcasecmp(a, b);
#endif
}

static int SpecContains(const char *haystack, const char *needle) {
    size_t n = strlen(needle);
    if (n == 0) return 1;
    for (const char *p = haystack; *p; p++) {
        size_t i = 0;
        while (i < n && p[i]
               && tolower((unsigned char)p[i]) == tolower((unsigned char)needle[i])) {
            i++;
        }
        if (i == n) return 1;
    }
    return 0;
}

static const char *DeviceTypeName(VkPhysicalDeviceType type) {
    switch (type) {
        case VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU: return "discrete";
        case VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU: return "integrated";
        case VK_PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU: return "virtual";
        case VK_PHYSICAL_DEVICE_TYPE_CPU: return "cpu";
        default: return "other";
    }
}

static int DeviceTypeRank(VkPhysicalDeviceType type) {
    switch (type) {
        case VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU: return 4;
        case VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU: return 3;
        case VK_PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU: return 2;
        case VK_PHYSICAL_DEVICE_TYPE_CPU: return 1;
        default: return 0;
    }
}

static uint64_t DeviceLocalBytes(VkPhysicalDevice dev) {
    VkPhysicalDeviceMemoryProperties mem;
    vkGetPhysicalDeviceMemoryProperties(dev, &mem);
    uint64_t largest = 0;
    for (uint32_t i = 0; i < mem.memoryHeapCount; i++) {
        if ((mem.memoryHeaps[i].flags & VK_MEMORY_HEAP_DEVICE_LOCAL_BIT)
                && mem.memoryHeaps[i].size > largest) {
            largest = mem.memoryHeaps[i].size;
        }
    }
    return largest;
}

RTM_EXPORT void RotatePointsAboutCenter(double *pts, int count,
                                        double m00, double m01,
                                        double m10, double m11) {
    if (pts == NULL || count <= 0) return;

    double minx = pts[0], maxx = pts[0];
    double miny = pts[1], maxy = pts[1];
    for (int i = 1; i < count; i++) {
        double x = pts[i * 3], y = pts[i * 3 + 1];
        if (x < minx) minx = x;
        if (x > maxx) maxx = x;
        if (y < miny) miny = y;
        if (y > maxy) maxy = y;
    }
    double cx = (minx + maxx) * 0.5;
    double cy = (miny + maxy) * 0.5;

    /* Same rounding as numpy's `points @ rot.T` on this build: BLAS seeds
       the dot with the first product and fuses the rest, i.e. one rounding
       less than `a * b + c * d`.  The Python side probes the result against
       numpy at startup and drops the helper if a platform's BLAS orders the
       sum differently, so pixels can never move. */
    for (int i = 0; i < count; i++) {
        double dx = pts[i * 3] - cx;
        double dy = pts[i * 3 + 1] - cy;
        pts[i * 3] = fma(dy, m01, dx * m00) + cx;
        pts[i * 3 + 1] = fma(dy, m11, dx * m10) + cy;
    }
}

static int PickPhysicalDevice(void) {

    uint32_t count = 0;

    vkEnumeratePhysicalDevices(g_inst, &count, NULL);

    /* NOT exit(): see FindMemoryType.  `Render_Init` propagates this and
       `Vulkan_InitEx` answers 0, which Python raises as a catchable
       RuntimeError ("Vulkan_Init failed") instead of killing the process. */
    if (count == 0) { fprintf(stderr, "No GPU found!\n"); return 0; }

    VkPhysicalDevice *devs = malloc(sizeof(VkPhysicalDevice) * count);

    if (!devs) { fprintf(stderr, "Out of memory picking a GPU!\n"); return 0; }

    vkEnumeratePhysicalDevices(g_inst, &count, devs);

    const char *env_spec = getenv("RTM_VULKAN_DEVICE");
    if (env_spec == NULL) env_spec = "";
    while (*env_spec == ' ' || *env_spec == '\t') env_spec++;
    size_t spec_len = strlen(env_spec);
    while (spec_len > 0 && (env_spec[spec_len - 1] == ' '
                            || env_spec[spec_len - 1] == '\t')) {
        spec_len--;
    }
    char spec[128];
    size_t copy = spec_len < sizeof(spec) - 1 ? spec_len : sizeof(spec) - 1;
    memcpy(spec, env_spec, copy);
    spec[copy] = '\0';

    int chosen = -1;

    if (spec[0] == '\0' || SpecCaseCmp(spec, "auto") == 0) {
        int best_rank = -1;
        uint64_t best_mem = 0;
        for (uint32_t i = 0; i < count; i++) {
            VkPhysicalDeviceProperties props;
            vkGetPhysicalDeviceProperties(devs[i], &props);
            int rank = DeviceTypeRank(props.deviceType);
            uint64_t mem = DeviceLocalBytes(devs[i]);
            if (rank > best_rank || (rank == best_rank && mem > best_mem)) {
                best_rank = rank;
                best_mem = mem;
                chosen = (int)i;
            }
        }
    } else {
        char *end = NULL;
        long index = strtol(spec, &end, 10);
        int is_type = 0;
        VkPhysicalDeviceType wanted = VK_PHYSICAL_DEVICE_TYPE_OTHER;
        if (end != spec && end != NULL && *end == '\0') {
            if (index >= 0 && index < (long)count) chosen = (int)index;
        } else if (SpecCaseCmp(spec, "discrete") == 0) {
            wanted = VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU;
            is_type = 1;
        } else if (SpecCaseCmp(spec, "integrated") == 0) {
            wanted = VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU;
            is_type = 1;
        } else if (SpecCaseCmp(spec, "virtual") == 0) {
            wanted = VK_PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU;
            is_type = 1;
        } else if (SpecCaseCmp(spec, "cpu") == 0) {
            wanted = VK_PHYSICAL_DEVICE_TYPE_CPU;
            is_type = 1;
        }

        if (chosen < 0) {
            uint64_t best_mem = 0;
            for (uint32_t i = 0; i < count; i++) {
                VkPhysicalDeviceProperties props;
                vkGetPhysicalDeviceProperties(devs[i], &props);
                int match = is_type ? (props.deviceType == wanted)
                                    : SpecContains(props.deviceName, spec);
                if (!match) continue;
                uint64_t mem = DeviceLocalBytes(devs[i]);
                if (chosen < 0 || mem > best_mem) {
                    chosen = (int)i;
                    best_mem = mem;
                }
            }
        }
    }

    if (chosen < 0) {
        fprintf(stderr, "[rtm] RTM_VULKAN_DEVICE='%s' matched no GPU. Available:\n",
                spec);
        for (uint32_t i = 0; i < count; i++) {
            VkPhysicalDeviceProperties props;
            vkGetPhysicalDeviceProperties(devs[i], &props);
            fprintf(stderr, "[rtm]   %u: %s (%s)\n", i, props.deviceName,
                    DeviceTypeName(props.deviceType));
        }
        free(devs);
        return 0;
    }

    VkPhysicalDeviceProperties chosen_props;
    vkGetPhysicalDeviceProperties(devs[chosen], &chosen_props);
    g_phys_dev = devs[chosen];
    fprintf(stderr, "[rtm] Vulkan device %d/%u: %s (%s, %llu MB)%s\n",
            chosen, count, chosen_props.deviceName,
            DeviceTypeName(chosen_props.deviceType),
            (unsigned long long)(DeviceLocalBytes(devs[chosen]) / (1024 * 1024)),
            spec[0] == '\0' ? " [auto]" : "");

    free(devs);

    return 1;
}

static void CreateLogicalDevice(void) {

    float prio = 1.0f;

    VkDeviceQueueCreateInfo qci = {0};

    qci.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO;

    qci.queueFamilyIndex = 0;

    qci.queueCount = 1;

    qci.pQueuePriorities = &prio;

#ifdef _WIN32
    const char *exts[] = { VK_KHR_SWAPCHAIN_EXTENSION_NAME };

    VkDeviceCreateInfo dci = {0};

    dci.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;

    dci.queueCreateInfoCount = 1;

    dci.pQueueCreateInfos = &qci;

    dci.enabledExtensionCount = 1;

    dci.ppEnabledExtensionNames = exts;
#elif defined(__APPLE__)
    // VK_EXT_metal_objects lets vt_record.m hand the rendered swapchain image
    // to VideoToolbox without a CPU readback.  It is optional: enable it only
    // when MoltenVK lists it, because an unknown extension fails device
    // creation outright.
    const char *exts[3] = { VK_KHR_SWAPCHAIN_EXTENSION_NAME,
                            "VK_KHR_portability_subset", NULL };

    uint32_t enabled_ext_count = 2;

    {
        uint32_t available = 0;

        if (vkEnumerateDeviceExtensionProperties(g_phys_dev, NULL, &available, NULL)
                == VK_SUCCESS && available > 0) {
            VkExtensionProperties *props =
                (VkExtensionProperties *)calloc(available, sizeof(*props));

            if (props && vkEnumerateDeviceExtensionProperties(
                    g_phys_dev, NULL, &available, props) == VK_SUCCESS) {
                for (uint32_t i = 0; i < available; i++) {
                    if (strcmp(props[i].extensionName,
                               "VK_EXT_metal_objects") == 0) {
                        exts[enabled_ext_count++] = "VK_EXT_metal_objects";
                        break;
                    }
                }
            }
            free(props);
        }
    }

    VkDeviceCreateInfo dci = {0};

    dci.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;

    dci.queueCreateInfoCount = 1;

    dci.pQueueCreateInfos = &qci;

    dci.enabledExtensionCount = enabled_ext_count;

    dci.ppEnabledExtensionNames = exts;
#else /* __linux__ */
    const char *exts[] = { VK_KHR_SWAPCHAIN_EXTENSION_NAME };

    VkDeviceCreateInfo dci = {0};

    dci.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;

    dci.queueCreateInfoCount = 1;

    dci.pQueueCreateInfos = &qci;

    dci.enabledExtensionCount = 1;

    dci.ppEnabledExtensionNames = exts;
#endif

    vkCreateDevice(g_phys_dev, &dci, NULL, &g_dev);

    vkGetDeviceQueue(g_dev, 0, 0, &g_gfx_queue);

    vkGetDeviceQueue(g_dev, 0, 0, &g_present_queue);

}

// Which present mode to ask for.  FIFO (vsync) is the interactive default, but
// for an offline/hidden window it is pure loss: the driver paces every present
// to the display, which caps a record at the refresh rate and hides all the CPU
// work behind it.  IMMEDIATE never blocks; MAILBOX still queues the newest image
// but does not wait for a vblank.  Both are optional in the spec, so the
// supported list decides, and FIFO is the fallback.
static VkPresentModeKHR ChoosePresentMode(void) {
    if (!g_unpaced_present) return VK_PRESENT_MODE_FIFO_KHR;
    uint32_t count = 0;
    if (vkGetPhysicalDeviceSurfacePresentModesKHR(g_phys_dev, g_surface,
                                                  &count, NULL) != VK_SUCCESS
            || count == 0) {
        return VK_PRESENT_MODE_FIFO_KHR;
    }
    VkPresentModeKHR *modes = (VkPresentModeKHR *)malloc(sizeof(*modes) * count);
    if (modes == NULL) return VK_PRESENT_MODE_FIFO_KHR;
    VkPresentModeKHR chosen = VK_PRESENT_MODE_FIFO_KHR;
    if (vkGetPhysicalDeviceSurfacePresentModesKHR(g_phys_dev, g_surface, &count,
                                                  modes) == VK_SUCCESS) {
        for (uint32_t i = 0; i < count; i++) {
            if (modes[i] == VK_PRESENT_MODE_IMMEDIATE_KHR) {
                chosen = VK_PRESENT_MODE_IMMEDIATE_KHR;
                break;
            }
            if (modes[i] == VK_PRESENT_MODE_MAILBOX_KHR) {
                chosen = VK_PRESENT_MODE_MAILBOX_KHR;   // keep looking for IMMEDIATE
            }
        }
    }
    free(modes);
    return chosen;
}

/* Last vertex cap we logged, so a live resize prints one line per new budget
   instead of one per swapchain recreate. */
static uint32_t g_budget_logged_vertices = 0;

/* --- per-frame budgets ----------------------------------------------------
   See rtm_budget.h for the formulas, the measured 2.5 vertices/pixel constant
   and the full memory table.  Everything below is pure arithmetic plus pool
   resizing; it never touches the render pipeline. */

/* Area-scaled budget for a pool that is not measured per pixel (strips,
   segments, shape queues): exactly `base` at or below 1080p, otherwise
   base * W*H / 1080p, clamped to `ceiling`. */
static uint32_t BudgetScale(uint32_t base, uint64_t pixels, uint32_t ceiling) {
    if (pixels <= RTM_PIXELS_1080P) return base;
    uint64_t scaled = ((uint64_t)base * pixels + RTM_PIXELS_1080P - 1)
                    / RTM_PIXELS_1080P;
    if (scaled < base) scaled = base;
    if (scaled > ceiling) scaled = ceiling;
    return (uint32_t)scaled;
}

/* Measured fill cost (2.5 vertices per surface pixel).  At/below 1080p the
   historical constant is returned verbatim so the 1080p output -- and its
   clipping behaviour -- is bit-for-bit unchanged. */
static uint32_t VertexBudget(uint64_t pixels) {
    if (pixels <= RTM_PIXELS_1080P) return RTM_VERTICES_FLOOR;
    uint64_t scaled = (pixels * 5u + 1u) / 2u;    /* ceil(2.5 * pixels) */
    if (scaled < RTM_VERTICES_FLOOR) scaled = RTM_VERTICES_FLOOR;
    if (scaled > RTM_VERTICES_CEILING) scaled = RTM_VERTICES_CEILING;
    return (uint32_t)scaled;
}

void RtmBudgetsApply(int width, int height) {
    if (width <= 0 || height <= 0) return;

    uint64_t pixels = (uint64_t)(uint32_t)width * (uint64_t)(uint32_t)height;
    g_rtm_budgets.width = (uint32_t)width;
    g_rtm_budgets.height = (uint32_t)height;
    g_rtm_budgets.pixels = pixels;

    g_rtm_budgets.max_vertices = VertexBudget(pixels);
    g_rtm_budgets.strip_pool_points =
        BudgetScale(RTM_STRIP_POOL_FLOOR, pixels, RTM_STRIP_POOL_CEILING);
    g_rtm_budgets.bezier_seg_pool =
        BudgetScale(RTM_BEZIER_SEG_POOL_FLOOR, pixels, RTM_BEZIER_SEG_POOL_CEILING);
    g_rtm_budgets.max_shapes =
        BudgetScale(RTM_SHAPES_FLOOR, pixels, RTM_SHAPES_CEILING);
    g_rtm_budgets.max_draw_cmds =
        BudgetScale(RTM_DRAW_CMDS_FLOOR, pixels, RTM_DRAW_CMDS_CEILING);

    uint64_t slot_bytes = pixels * 4u;
    uint64_t slots = slot_bytes ? RTM_READBACK_BUDGET_BYTES / slot_bytes
                                : RTM_READBACK_SLOTS_MIN;
    if (slots < RTM_READBACK_SLOTS_MIN) slots = RTM_READBACK_SLOTS_MIN;
    if (slots > RTM_READBACK_SLOTS_MAX) slots = RTM_READBACK_SLOTS_MAX;
    g_rtm_budgets.readback_slots = (uint32_t)slots;

    /* Grow only; a shrink keeps the larger buffers (safe and cheap) but the
       caps above are what the hot loops enforce.  A failed allocation pins
       the cap to the capacity that exists (see each resizer). */
    RtmResizeVertexPool();
    RtmResizeStripPool();
    RtmResizeBezierPool();
#ifndef __APPLE__
    /* macOS keeps its own typed pools in platform_mac.m. */
    RtmResizeShapePools();
#endif

    g_rtm_budgets.vertex_bytes = (uint64_t)g_rtm_budgets.max_vertices * 7u * 4u;
    g_rtm_budgets.strip_pool_bytes =
        (uint64_t)g_rtm_budgets.strip_pool_points * 3u * 4u;
    g_rtm_budgets.bezier_seg_bytes =
        (uint64_t)g_rtm_budgets.bezier_seg_pool * RTM_BEZIER_SEG_BYTES;
    /* PolygonObj dominates the seven typed queues (see rtm_budget.h). */
    g_rtm_budgets.shape_bytes =
        (uint64_t)g_rtm_budgets.max_shapes * sizeof(PolygonObj) +
        (uint64_t)g_rtm_budgets.max_shapes * 256u;
    g_rtm_budgets.readback_bytes =
        slot_bytes * (uint64_t)g_rtm_budgets.readback_slots;

    /* Log only when the budget actually grows beyond 1080p: 1080p runs stay
       silent (and identical), 4K runs get one line recording the memory. */
    if (g_rtm_budgets.max_vertices != RTM_VERTICES_FLOOR &&
        g_rtm_budgets.max_vertices != g_budget_logged_vertices) {
        g_budget_logged_vertices = g_rtm_budgets.max_vertices;
        fprintf(stderr,
                "[RTM budgets] %dx%d: vertices %u (%.0f MiB CPU + GPU), "
                "strips %u, bezier %u, shapes %u, cmds %u, "
                "readback %u slots (%.0f MiB)\n",
                width, height, g_rtm_budgets.max_vertices,
                (double)g_rtm_budgets.vertex_bytes / (1024.0 * 1024.0),
                g_rtm_budgets.strip_pool_points, g_rtm_budgets.bezier_seg_pool,
                g_rtm_budgets.max_shapes, g_rtm_budgets.max_draw_cmds,
                g_rtm_budgets.readback_slots,
                (double)g_rtm_budgets.readback_bytes / (1024.0 * 1024.0));
    }
}

void RtmBudgetsRelease(void) {
    RtmReleaseVertexPool();
    RtmReleaseStripPool();
    RtmReleaseBezierPool();
#ifndef __APPLE__
    RtmReleaseShapePools();
#endif
    g_rtm_budgets.width = 1920u;
    g_rtm_budgets.height = 1080u;
    g_rtm_budgets.pixels = RTM_PIXELS_1080P;
    g_rtm_budgets.max_vertices = RTM_VERTICES_FLOOR;
    g_rtm_budgets.strip_pool_points = RTM_STRIP_POOL_FLOOR;
    g_rtm_budgets.bezier_seg_pool = RTM_BEZIER_SEG_POOL_FLOOR;
    g_rtm_budgets.max_shapes = RTM_SHAPES_FLOOR;
    g_rtm_budgets.max_draw_cmds = RTM_DRAW_CMDS_FLOOR;
    g_rtm_budgets.readback_slots = RTM_READBACK_SLOTS_MIN;
    g_rtm_budgets.vertex_bytes = 0;
    g_rtm_budgets.strip_pool_bytes = 0;
    g_rtm_budgets.bezier_seg_bytes = 0;
    g_rtm_budgets.shape_bytes = 0;
    g_rtm_budgets.readback_bytes = 0;
    g_budget_logged_vertices = 0;
}

void CreateSwapchain(void) {

    VkSwapchainCreateInfoKHR sci = {0};

    sci.sType = VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR;

    sci.surface = g_surface;

    sci.minImageCount = 2;

    sci.imageFormat = VK_FORMAT_B8G8R8A8_UNORM;

    sci.imageColorSpace = VK_COLOR_SPACE_SRGB_NONLINEAR_KHR;

    sci.imageExtent = g_swapchain_ext;

    sci.imageArrayLayers = 1;

    // The readback path (Platform_RecordReadbackCopy / CopySwapchainImageToBuffer)
    // copies the swapchain image with vkCmdCopyImageToBuffer, so TRANSFER_SRC is
    // required on EVERY platform -- omitting it on Windows was a spec violation
    // (VUID-vkCmdCopyImageToBuffer-image-01995/01996) that worked only because
    // drivers do not enforce it.  Mask against what the surface actually
    // supports: an unsupported usage bit makes swapchain creation fail outright.
    sci.imageUsage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT;
    {
        VkSurfaceCapabilitiesKHR caps;
        if (vkGetPhysicalDeviceSurfaceCapabilitiesKHR(g_phys_dev, g_surface, &caps) == VK_SUCCESS) {
            sci.imageUsage &= caps.supportedUsageFlags;

            // The extent and image count are not ours to choose: the spec
            // requires `imageExtent` to lie inside
            // [minImageExtent, maxImageExtent] and `minImageCount` to be at
            // least `minImageCount` (VUID-VkSwapchainCreateInfoKHR-imageExtent-
            // 01274 / -minImageCount-01272), and creation FAILS otherwise.
            // `g_swapchain_ext` is the client rect, which under Windows DPI
            // scaling can exceed what the surface allows, so clamp it here
            // rather than let vkCreateSwapchainKHR reject it.  A
            // `currentExtent` that is not UINT32_MAX pins the size outright.
            if (caps.currentExtent.width != UINT32_MAX) {
                sci.imageExtent.width  = caps.currentExtent.width;
                sci.imageExtent.height = caps.currentExtent.height;
            } else {
                if (sci.imageExtent.width  < caps.minImageExtent.width)
                    sci.imageExtent.width = caps.minImageExtent.width;
                if (sci.imageExtent.width  > caps.maxImageExtent.width)
                    sci.imageExtent.width = caps.maxImageExtent.width;
                if (sci.imageExtent.height < caps.minImageExtent.height)
                    sci.imageExtent.height = caps.minImageExtent.height;
                if (sci.imageExtent.height > caps.maxImageExtent.height)
                    sci.imageExtent.height = caps.maxImageExtent.height;
            }
            // Keep the swapchain's stored extent in step with what was
            // actually created: every projection (ToNDC) and the readback
            // buffer size are derived from `g_swapchain_ext`.
            g_swapchain_ext = sci.imageExtent;

            if (caps.minImageCount > 0 && sci.minImageCount < caps.minImageCount)
                sci.minImageCount = caps.minImageCount;
            if (caps.maxImageCount > 0 && sci.minImageCount > caps.maxImageCount)
                sci.minImageCount = caps.maxImageCount;
        }
    }

    sci.imageSharingMode = VK_SHARING_MODE_EXCLUSIVE;

    sci.preTransform = VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR;

    sci.compositeAlpha = VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR;

    sci.presentMode = ChoosePresentMode();

    sci.clipped = VK_TRUE;

    VK_CHECK(vkCreateSwapchainKHR(g_dev, &sci, NULL, &g_swapchain));

    /* The extent above is final (it was clamped to the surface capabilities),
       so this is the authoritative size for the CPU-side budgets.  Must run
       before CreateVertexBuffer sizes the upload buffer. */
    RtmBudgetsApply((int)g_swapchain_ext.width, (int)g_swapchain_ext.height);

    g_swapchain_fmt = VK_FORMAT_B8G8R8A8_UNORM;

    vkGetSwapchainImagesKHR(g_dev, g_swapchain, &g_swapchain_img_count, NULL);

    g_swapchain_imgs = malloc(sizeof(VkImage) * g_swapchain_img_count);

    vkGetSwapchainImagesKHR(g_dev, g_swapchain, &g_swapchain_img_count, g_swapchain_imgs);

}

void CreateImageViews(void) {

    g_swapchain_img_views = malloc(sizeof(VkImageView) * g_swapchain_img_count);

    for (uint32_t i = 0; i < g_swapchain_img_count; i++) {

        VkImageViewCreateInfo vci = {0};

        vci.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO;

        vci.image = g_swapchain_imgs[i];

        vci.viewType = VK_IMAGE_VIEW_TYPE_2D;

        vci.format = g_swapchain_fmt;

        vci.subresourceRange.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT;

        vci.subresourceRange.baseMipLevel = 0;

        vci.subresourceRange.levelCount = 1;

        vci.subresourceRange.baseArrayLayer = 0;

        vci.subresourceRange.layerCount = 1;

        vkCreateImageView(g_dev, &vci, NULL, &g_swapchain_img_views[i]);

    }

}

static void CreateRenderPass(void) {

    /* Attachment 0 is the multisampled colour target, attachment 1 is the
       swapchain image it resolves into.  Rendering into a 4x target and letting
       the hardware resolve gives every edge -- line, polygon, glyph box -- the
       antialiasing manim's Cairo renderer has always had.  The resolve target
       keeps finalLayout PRESENT_SRC_KHR, so present and readback are unchanged. */
    VkAttachmentDescription att = {0};

    att.format = g_swapchain_fmt;

    att.samples = g_msaa_samples;

    att.loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR;

    att.storeOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;

    att.stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE;

    att.stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;

    att.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;

    att.finalLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;

    VkAttachmentDescription resolve = att;
    resolve.samples = VK_SAMPLE_COUNT_1_BIT;
    resolve.loadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE;
    resolve.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
    resolve.finalLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;

    /* Attachment 2: depth target for the optional triangle-mesh path.  The
       legacy painter pipeline disables depth testing, so it still draws in
       exact submission order; mesh pipelines use this attachment for real
       per-pixel occlusion. */
    VkAttachmentDescription depth = {0};
    depth.format = VK_FORMAT_D32_SFLOAT;
    depth.samples = g_msaa_samples;
    depth.loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR;
    depth.storeOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
    depth.stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE;
    depth.stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
    depth.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;
    depth.finalLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;

    VkAttachmentDescription atts[3] = { att, resolve, depth };

    VkAttachmentReference ref = {0};

    ref.attachment = 0;

    ref.layout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;

    VkAttachmentReference resolve_ref = {0};

    resolve_ref.attachment = 1;

    resolve_ref.layout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;

    VkAttachmentReference depth_ref = {0};

    depth_ref.attachment = 2;

    depth_ref.layout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;

    VkSubpassDescription sub = {0};

    sub.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS;

    sub.colorAttachmentCount = 1;

    sub.pColorAttachments = &ref;

    sub.pResolveAttachments = &resolve_ref;

    sub.pDepthStencilAttachment = &depth_ref;

    VkSubpassDependency dep = {0};

    dep.srcSubpass = VK_SUBPASS_EXTERNAL;

    dep.dstSubpass = 0;

    dep.srcStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT
                     | VK_PIPELINE_STAGE_EARLY_FRAGMENT_TESTS_BIT;

    dep.dstStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT
                     | VK_PIPELINE_STAGE_EARLY_FRAGMENT_TESTS_BIT
                     | VK_PIPELINE_STAGE_LATE_FRAGMENT_TESTS_BIT;

    dep.dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT
                      | VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT;

    VkRenderPassCreateInfo rpci = {0};

    rpci.sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO;

    rpci.attachmentCount = 3;

    rpci.pAttachments = atts;

    rpci.subpassCount = 1;

    rpci.pSubpasses = &sub;

    rpci.dependencyCount = 1;

    rpci.pDependencies = &dep;

    vkCreateRenderPass(g_dev, &rpci, NULL, &g_render_pass);

}

static void CreateGraphicsPipeline(void) {

    VkShaderModule vs = CreateShaderModule(paint_vert_spv, sizeof(paint_vert_spv));

    VkShaderModule fs = CreateShaderModule(paint_frag_spv, sizeof(paint_frag_spv));

    VkPipelineShaderStageCreateInfo stages[2] = {{0}};

    stages[0].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;

    stages[0].stage = VK_SHADER_STAGE_VERTEX_BIT;

    stages[0].module = vs;

    stages[0].pName = "main";

    stages[1].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;

    stages[1].stage = VK_SHADER_STAGE_FRAGMENT_BIT;

    stages[1].module = fs;

    stages[1].pName = "main";

    VkVertexInputBindingDescription bind_desc = {0};

    bind_desc.binding = 0;

    bind_desc.stride = sizeof(float) * 7;

    bind_desc.inputRate = VK_VERTEX_INPUT_RATE_VERTEX;

    VkVertexInputAttributeDescription attr_descs[4] = {{0}};

    attr_descs[0].location = 0;

    attr_descs[0].binding = 0;

    attr_descs[0].format = VK_FORMAT_R32G32_SFLOAT;

    attr_descs[0].offset = 0;

    attr_descs[1].location = 1;

    attr_descs[1].binding = 0;

    attr_descs[1].format = VK_FORMAT_R32_SFLOAT;

    attr_descs[1].offset = sizeof(float) * 2;

    attr_descs[2].location = 2;

    attr_descs[2].binding = 0;

    attr_descs[2].format = VK_FORMAT_R32G32B32_SFLOAT;

    attr_descs[2].offset = sizeof(float) * 3;

    attr_descs[3].location = 3;

    attr_descs[3].binding = 0;

    attr_descs[3].format = VK_FORMAT_R32_SFLOAT;

    attr_descs[3].offset = sizeof(float) * 6;

    VkPipelineVertexInputStateCreateInfo vi = {0};

    vi.sType = VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO;

    vi.vertexBindingDescriptionCount = 1;

    vi.pVertexBindingDescriptions = &bind_desc;

    vi.vertexAttributeDescriptionCount = 4;

    vi.pVertexAttributeDescriptions = attr_descs;

    VkPipelineInputAssemblyStateCreateInfo ia = {0};

    ia.sType = VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO;

    ia.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;

    VkPipelineViewportStateCreateInfo vps = {0};

    vps.sType = VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO;

    vps.viewportCount = 1;

    vps.scissorCount = 1;

    VkPipelineRasterizationStateCreateInfo rs = {0};

    rs.sType = VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO;

    rs.polygonMode = VK_POLYGON_MODE_FILL;

    rs.cullMode = VK_CULL_MODE_NONE;

    rs.frontFace = VK_FRONT_FACE_CLOCKWISE;

    rs.lineWidth = 1.0f;

    VkPipelineMultisampleStateCreateInfo ms = {0};

    ms.sType = VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO;

    ms.rasterizationSamples = g_msaa_samples;

    VkPipelineColorBlendAttachmentState cba = {0};

    cba.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT | 

                         VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT;

    cba.blendEnable = VK_TRUE;

    cba.srcColorBlendFactor = VK_BLEND_FACTOR_SRC_ALPHA;

    cba.dstColorBlendFactor = VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA;

    cba.colorBlendOp = VK_BLEND_OP_ADD;

    cba.srcAlphaBlendFactor = VK_BLEND_FACTOR_ONE;

    cba.dstAlphaBlendFactor = VK_BLEND_FACTOR_ZERO;

    cba.alphaBlendOp = VK_BLEND_OP_ADD;

    VkPipelineColorBlendStateCreateInfo cb = {0};

    cb.sType = VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO;

    cb.attachmentCount = 1;

    cb.pAttachments = &cba;

    VkPipelineLayoutCreateInfo plci = {0};

    plci.sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO;

    vkCreatePipelineLayout(g_dev, &plci, NULL, &g_pipeline_layout);

    VkPipelineDepthStencilStateCreateInfo depth_state = {0};
    depth_state.sType = VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO;
    depth_state.depthTestEnable = VK_TRUE;
    depth_state.depthWriteEnable = VK_FALSE;
    depth_state.depthCompareOp = VK_COMPARE_OP_LESS_OR_EQUAL;
    depth_state.depthBoundsTestEnable = VK_FALSE;
    depth_state.stencilTestEnable = VK_FALSE;

    VkGraphicsPipelineCreateInfo pci = {0};

    pci.sType = VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO;

    pci.stageCount = 2;

    pci.pStages = stages;

    pci.pVertexInputState = &vi;

    pci.pInputAssemblyState = &ia;

    pci.pViewportState = &vps;

    pci.pRasterizationState = &rs;

    pci.pMultisampleState = &ms;

    pci.pColorBlendState = &cb;
    pci.pDepthStencilState = &depth_state;

    VkDynamicState dynamic_states[] = { VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR };
    VkPipelineDynamicStateCreateInfo ds = {0};
    ds.sType = VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO;
    ds.dynamicStateCount = 2;
    ds.pDynamicStates = dynamic_states;
    pci.pDynamicState = &ds;

    pci.layout = g_pipeline_layout;

    pci.renderPass = g_render_pass;

    vkCreateGraphicsPipelines(g_dev, VK_NULL_HANDLE, 1, &pci, NULL, &g_pipeline);

    vkDestroyShaderModule(g_dev, vs, NULL);

    vkDestroyShaderModule(g_dev, fs, NULL);

}

static void CreateMeshPipeline(void) {

    VkShaderModule vs = CreateShaderModule(mesh_vert_spv, sizeof(mesh_vert_spv));
    VkShaderModule fs = CreateShaderModule(mesh_frag_spv, sizeof(mesh_frag_spv));

    VkPipelineShaderStageCreateInfo stages[2] = {{0}};
    stages[0].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    stages[0].stage = VK_SHADER_STAGE_VERTEX_BIT;
    stages[0].module = vs;
    stages[0].pName = "main";
    stages[1].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    stages[1].stage = VK_SHADER_STAGE_FRAGMENT_BIT;
    stages[1].module = fs;
    stages[1].pName = "main";

    VkVertexInputBindingDescription bind_desc = {0};
    bind_desc.binding = 0;
    bind_desc.stride = sizeof(float) * 7;
    bind_desc.inputRate = VK_VERTEX_INPUT_RATE_VERTEX;

    VkVertexInputAttributeDescription attrs[3] = {{0}};
    attrs[0].location = 0;
    attrs[0].binding = 0;
    attrs[0].format = VK_FORMAT_R32G32_SFLOAT;
    attrs[0].offset = sizeof(float) * 0;
    attrs[1].location = 1;
    attrs[1].binding = 0;
    attrs[1].format = VK_FORMAT_R32_SFLOAT;
    attrs[1].offset = sizeof(float) * 2;
    attrs[2].location = 2;
    attrs[2].binding = 0;
    attrs[2].format = VK_FORMAT_R32G32B32A32_SFLOAT;
    attrs[2].offset = sizeof(float) * 3;

    VkPipelineVertexInputStateCreateInfo vi = {0};
    vi.sType = VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO;
    vi.vertexBindingDescriptionCount = 1;
    vi.pVertexBindingDescriptions = &bind_desc;
    vi.vertexAttributeDescriptionCount = 3;
    vi.pVertexAttributeDescriptions = attrs;

    VkPipelineInputAssemblyStateCreateInfo ia = {0};
    ia.sType = VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO;
    ia.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;

    VkPipelineViewportStateCreateInfo vps = {0};
    vps.sType = VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO;
    vps.viewportCount = 1;
    vps.scissorCount = 1;

    VkPipelineRasterizationStateCreateInfo rs = {0};
    rs.sType = VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO;
    rs.polygonMode = VK_POLYGON_MODE_FILL;
    rs.cullMode = VK_CULL_MODE_NONE;
    rs.frontFace = VK_FRONT_FACE_CLOCKWISE;
    rs.lineWidth = 1.0f;

    VkPipelineMultisampleStateCreateInfo ms = {0};
    ms.sType = VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO;
    ms.rasterizationSamples = g_msaa_samples;

    VkPipelineDepthStencilStateCreateInfo ds = {0};
    ds.sType = VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO;
    ds.depthTestEnable = VK_TRUE;
    ds.depthWriteEnable = VK_TRUE;
    ds.depthCompareOp = VK_COMPARE_OP_LESS_OR_EQUAL;
    ds.depthBoundsTestEnable = VK_FALSE;
    ds.stencilTestEnable = VK_FALSE;

    VkPipelineColorBlendAttachmentState cba = {0};
    cba.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT |
                         VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT;
    cba.blendEnable = VK_TRUE;
    cba.srcColorBlendFactor = VK_BLEND_FACTOR_SRC_ALPHA;
    cba.dstColorBlendFactor = VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA;
    cba.colorBlendOp = VK_BLEND_OP_ADD;
    cba.srcAlphaBlendFactor = VK_BLEND_FACTOR_ONE;
    cba.dstAlphaBlendFactor = VK_BLEND_FACTOR_ZERO;
    cba.alphaBlendOp = VK_BLEND_OP_ADD;

    VkPipelineColorBlendStateCreateInfo cb = {0};
    cb.sType = VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO;
    cb.attachmentCount = 1;
    cb.pAttachments = &cba;

    VkDynamicState dynamic_states[] = {
        VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR
    };
    VkPipelineDynamicStateCreateInfo dyn = {0};
    dyn.sType = VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO;
    dyn.dynamicStateCount = 2;
    dyn.pDynamicStates = dynamic_states;

    VkGraphicsPipelineCreateInfo pci = {0};
    pci.sType = VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO;
    pci.stageCount = 2;
    pci.pStages = stages;
    pci.pVertexInputState = &vi;
    pci.pInputAssemblyState = &ia;
    pci.pViewportState = &vps;
    pci.pRasterizationState = &rs;
    pci.pMultisampleState = &ms;
    pci.pDepthStencilState = &ds;
    pci.pColorBlendState = &cb;
    pci.pDynamicState = &dyn;
    pci.layout = g_pipeline_layout;
    pci.renderPass = g_render_pass;

    VK_CHECK(vkCreateGraphicsPipelines(g_dev, VK_NULL_HANDLE, 1, &pci, NULL,
                                       &g_mesh_pipeline));

    vkDestroyShaderModule(g_dev, vs, NULL);
    vkDestroyShaderModule(g_dev, fs, NULL);
}

static void CreateMeshLitPipeline(void) {
    VkPushConstantRange range = {0};
    range.stageFlags = VK_SHADER_STAGE_FRAGMENT_BIT;
    range.offset = 0;
    range.size = sizeof(float) * 8;

    VkPipelineLayoutCreateInfo plci = {0};
    plci.sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO;
    plci.pushConstantRangeCount = 1;
    plci.pPushConstantRanges = &range;
    VK_CHECK(vkCreatePipelineLayout(g_dev, &plci, NULL, &g_mesh_lit_layout));

    VkShaderModule vs = CreateShaderModule(mesh_lit_vert_spv,
                                           sizeof(mesh_lit_vert_spv));
    VkShaderModule fs = CreateShaderModule(mesh_lit_frag_spv,
                                           sizeof(mesh_lit_frag_spv));

    VkPipelineShaderStageCreateInfo stages[2] = {{0}};
    stages[0].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    stages[0].stage = VK_SHADER_STAGE_VERTEX_BIT;
    stages[0].module = vs;
    stages[0].pName = "main";
    stages[1].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    stages[1].stage = VK_SHADER_STAGE_FRAGMENT_BIT;
    stages[1].module = fs;
    stages[1].pName = "main";

    VkVertexInputBindingDescription bind_desc = {0};
    bind_desc.binding = 0;
    bind_desc.stride = sizeof(float) * MESH_LIT_FLOATS;
    bind_desc.inputRate = VK_VERTEX_INPUT_RATE_VERTEX;

    VkVertexInputAttributeDescription attrs[3] = {{0}};
    attrs[0].location = 0;
    attrs[0].binding = 0;
    attrs[0].format = VK_FORMAT_R32G32B32_SFLOAT;
    attrs[0].offset = sizeof(float) * 0;
    attrs[1].location = 1;
    attrs[1].binding = 0;
    attrs[1].format = VK_FORMAT_R32G32B32_SFLOAT;
    attrs[1].offset = sizeof(float) * 3;
    attrs[2].location = 2;
    attrs[2].binding = 0;
    attrs[2].format = VK_FORMAT_R32G32B32A32_SFLOAT;
    attrs[2].offset = sizeof(float) * 6;

    VkPipelineVertexInputStateCreateInfo vi = {0};
    vi.sType = VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO;
    vi.vertexBindingDescriptionCount = 1;
    vi.pVertexBindingDescriptions = &bind_desc;
    vi.vertexAttributeDescriptionCount = 3;
    vi.pVertexAttributeDescriptions = attrs;

    VkPipelineInputAssemblyStateCreateInfo ia = {0};
    ia.sType = VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO;
    ia.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;

    VkPipelineViewportStateCreateInfo vps = {0};
    vps.sType = VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO;
    vps.viewportCount = 1;
    vps.scissorCount = 1;

    VkPipelineRasterizationStateCreateInfo rs = {0};
    rs.sType = VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO;
    rs.polygonMode = VK_POLYGON_MODE_FILL;
    rs.cullMode = VK_CULL_MODE_NONE;
    rs.frontFace = VK_FRONT_FACE_CLOCKWISE;
    rs.lineWidth = 1.0f;

    VkPipelineMultisampleStateCreateInfo ms = {0};
    ms.sType = VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO;
    ms.rasterizationSamples = g_msaa_samples;

    VkPipelineDepthStencilStateCreateInfo ds = {0};
    ds.sType = VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO;
    ds.depthTestEnable = VK_TRUE;
    ds.depthWriteEnable = VK_TRUE;
    ds.depthCompareOp = VK_COMPARE_OP_LESS_OR_EQUAL;
    ds.depthBoundsTestEnable = VK_FALSE;
    ds.stencilTestEnable = VK_FALSE;

    VkPipelineColorBlendAttachmentState cba = {0};
    cba.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT |
                         VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT;
    cba.blendEnable = VK_TRUE;
    cba.srcColorBlendFactor = VK_BLEND_FACTOR_SRC_ALPHA;
    cba.dstColorBlendFactor = VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA;
    cba.colorBlendOp = VK_BLEND_OP_ADD;
    cba.srcAlphaBlendFactor = VK_BLEND_FACTOR_ONE;
    cba.dstAlphaBlendFactor = VK_BLEND_FACTOR_ZERO;
    cba.alphaBlendOp = VK_BLEND_OP_ADD;

    VkPipelineColorBlendStateCreateInfo cb = {0};
    cb.sType = VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO;
    cb.attachmentCount = 1;
    cb.pAttachments = &cba;

    VkDynamicState dynamic_states[] = {
        VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR
    };
    VkPipelineDynamicStateCreateInfo dyn = {0};
    dyn.sType = VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO;
    dyn.dynamicStateCount = 2;
    dyn.pDynamicStates = dynamic_states;

    VkGraphicsPipelineCreateInfo pci = {0};
    pci.sType = VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO;
    pci.stageCount = 2;
    pci.pStages = stages;
    pci.pVertexInputState = &vi;
    pci.pInputAssemblyState = &ia;
    pci.pViewportState = &vps;
    pci.pRasterizationState = &rs;
    pci.pMultisampleState = &ms;
    pci.pDepthStencilState = &ds;
    pci.pColorBlendState = &cb;
    pci.pDynamicState = &dyn;
    pci.layout = g_mesh_lit_layout;
    pci.renderPass = g_render_pass;

    VK_CHECK(vkCreateGraphicsPipelines(g_dev, VK_NULL_HANDLE, 1, &pci, NULL,
                                       &g_mesh_lit_pipeline));

    vkDestroyShaderModule(g_dev, vs, NULL);
    vkDestroyShaderModule(g_dev, fs, NULL);
}

static void CreateMSAATarget(void) {
    VkImageCreateInfo ici = {0};
    ici.sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO;
    ici.imageType = VK_IMAGE_TYPE_2D;
    ici.format = g_swapchain_fmt;
    ici.extent = (VkExtent3D){ g_swapchain_ext.width, g_swapchain_ext.height, 1 };
    ici.mipLevels = 1;
    ici.arrayLayers = 1;
    ici.samples = g_msaa_samples;
    ici.tiling = VK_IMAGE_TILING_OPTIMAL;
    ici.usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT;
    ici.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    ici.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;

    VK_CHECK(vkCreateImage(g_dev, &ici, NULL, &g_msaa_img));

    VkMemoryRequirements mr;
    vkGetImageMemoryRequirements(g_dev, g_msaa_img, &mr);

    VkMemoryAllocateInfo mai = {0};
    mai.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;
    mai.allocationSize = mr.size;
    mai.memoryTypeIndex = FindMemoryType(mr.memoryTypeBits,
                                         VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
    VK_CHECK(vkAllocateMemory(g_dev, &mai, NULL, &g_msaa_mem));
    VK_CHECK(vkBindImageMemory(g_dev, g_msaa_img, g_msaa_mem, 0));

    VkImageViewCreateInfo vci = {0};
    vci.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO;
    vci.image = g_msaa_img;
    vci.viewType = VK_IMAGE_VIEW_TYPE_2D;
    vci.format = g_swapchain_fmt;
    vci.subresourceRange.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT;
    vci.subresourceRange.levelCount = 1;
    vci.subresourceRange.layerCount = 1;
    VK_CHECK(vkCreateImageView(g_dev, &vci, NULL, &g_msaa_view));

    VkImageCreateInfo dici = {0};
    dici.sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO;
    dici.imageType = VK_IMAGE_TYPE_2D;
    dici.format = VK_FORMAT_D32_SFLOAT;
    dici.extent = (VkExtent3D){ g_swapchain_ext.width, g_swapchain_ext.height, 1 };
    dici.mipLevels = 1;
    dici.arrayLayers = 1;
    dici.samples = g_msaa_samples;
    dici.tiling = VK_IMAGE_TILING_OPTIMAL;
    dici.usage = VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT;
    dici.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    dici.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;
    VK_CHECK(vkCreateImage(g_dev, &dici, NULL, &g_depth_img));

    VkMemoryRequirements dmr;
    vkGetImageMemoryRequirements(g_dev, g_depth_img, &dmr);
    VkMemoryAllocateInfo dmai = {0};
    dmai.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;
    dmai.allocationSize = dmr.size;
    dmai.memoryTypeIndex = FindMemoryType(dmr.memoryTypeBits,
                                          VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
    VK_CHECK(vkAllocateMemory(g_dev, &dmai, NULL, &g_depth_mem));
    VK_CHECK(vkBindImageMemory(g_dev, g_depth_img, g_depth_mem, 0));

    VkImageViewCreateInfo dvi = {0};
    dvi.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO;
    dvi.image = g_depth_img;
    dvi.viewType = VK_IMAGE_VIEW_TYPE_2D;
    dvi.format = VK_FORMAT_D32_SFLOAT;
    dvi.subresourceRange.aspectMask = VK_IMAGE_ASPECT_DEPTH_BIT;
    dvi.subresourceRange.levelCount = 1;
    dvi.subresourceRange.layerCount = 1;
    VK_CHECK(vkCreateImageView(g_dev, &dvi, NULL, &g_depth_view));

}

void CreateFramebuffers(void) {

    CreateMSAATarget();

    g_framebuffers = malloc(sizeof(VkFramebuffer) * g_swapchain_img_count);

    for (uint32_t i = 0; i < g_swapchain_img_count; i++) {

        VkFramebufferCreateInfo fci = {0};

        fci.sType = VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO;

        fci.renderPass = g_render_pass;

        /* Attachment order must match CreateRenderPass: multisampled colour,
           resolve target, then the depth target. */
        VkImageView views[3] = {
            g_msaa_view, g_swapchain_img_views[i], g_depth_view
        };

        fci.attachmentCount = 3;

        fci.pAttachments = views;

        fci.width = g_swapchain_ext.width;

        fci.height = g_swapchain_ext.height;

        fci.layers = 1;

        vkCreateFramebuffer(g_dev, &fci, NULL, &g_framebuffers[i]);

    }

}

static void CreateCommandPool(void) {

    VkCommandPoolCreateInfo cpci = {0};

    cpci.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO;

    cpci.queueFamilyIndex = 0;

    cpci.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;

    vkCreateCommandPool(g_dev, &cpci, NULL, &g_cmd_pool);

}

static void CreateCommandBuffers(void) {

    g_cmd_buf_count = g_swapchain_img_count;

    g_cmd_bufs = malloc(sizeof(VkCommandBuffer) * g_cmd_buf_count);

    VkCommandBufferAllocateInfo ai = {0};

    ai.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO;

    ai.commandPool = g_cmd_pool;

    ai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;

    ai.commandBufferCount = g_cmd_buf_count;

    vkAllocateCommandBuffers(g_dev, &ai, g_cmd_bufs);

    g_per_frame_count = g_cmd_buf_count;

}

static void CreateSyncObjects(void) {

    g_img_avail_sems = malloc(sizeof(VkSemaphore) * g_swapchain_img_count);

    g_render_done_sems = malloc(sizeof(VkSemaphore) * g_swapchain_img_count);

    g_in_flight_fences = malloc(sizeof(VkFence) * g_swapchain_img_count);

    VkSemaphoreCreateInfo sci = {0};

    sci.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO;

    VkFenceCreateInfo fci = {0};

    fci.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO;

    fci.flags = VK_FENCE_CREATE_SIGNALED_BIT;

    for (uint32_t i = 0; i < g_swapchain_img_count; i++) {

        vkCreateSemaphore(g_dev, &sci, NULL, &g_img_avail_sems[i]);

        vkCreateSemaphore(g_dev, &sci, NULL, &g_render_done_sems[i]);

        vkCreateFence(g_dev, &fci, NULL, &g_in_flight_fences[i]);

    }

    g_per_frame_count = g_swapchain_img_count;

}

/* Tear down and rebuild the four per-frame arrays to match `g_swapchain_img_count`.

   `RecreateSwapchain` rebuilds the framebuffers and image views against the
   count the new swapchain reports, but these arrays were sized from the count
   the ORIGINAL swapchain reported.  A rebuild whose image count grew then left
   `g_current_frame = (g_current_frame + 1) % g_swapchain_img_count` indexing
   past the end of the semaphore, fence and command-buffer arrays -- an
   out-of-bounds read of an uninitialised handle fed straight into
   `vkWaitForFences` / `vkQueueSubmit`.  Called only when the count really
   changed, so the common resize path does no extra work. */
static void EnsurePerFrameObjects(void) {

    if (g_per_frame_count == g_swapchain_img_count) return;

    for (uint32_t i = 0; i < g_per_frame_count; i++) {

        vkDestroySemaphore(g_dev, g_img_avail_sems[i], NULL);

        vkDestroySemaphore(g_dev, g_render_done_sems[i], NULL);

        vkDestroyFence(g_dev, g_in_flight_fences[i], NULL);

    }

    free(g_img_avail_sems);

    free(g_render_done_sems);

    free(g_in_flight_fences);

    g_img_avail_sems = NULL;

    g_render_done_sems = NULL;

    g_in_flight_fences = NULL;

    vkFreeCommandBuffers(g_dev, g_cmd_pool, g_cmd_buf_count, g_cmd_bufs);

    free(g_cmd_bufs);

    g_cmd_bufs = NULL;

    CreateCommandBuffers();

    CreateSyncObjects();

}

/* Vertex count the current g_vert_buf was created for (see
   EnsureVertexBufferCapacity). */
static uint32_t g_vert_buf_vertices = 0;

static void CreateVertexBuffer(void) {

    VkDeviceSize buf_size = sizeof(float) * 7 * g_rtm_budgets.max_vertices;

    CreateBuffer(buf_size, VK_BUFFER_USAGE_VERTEX_BUFFER_BIT,

                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,

                 &g_vert_buf, &g_vert_buf_mem);

    g_vert_buf_vertices = g_rtm_budgets.max_vertices;
    /* One mapping for the process: PushVertex then writes the frame's vertices
       straight into it instead of filling the CPU array and copying the whole
       thing here every frame (measured 2.0 of 14.8 ms/frame on an 800-circle
       scene).  The memory is HOST_COHERENT, so no flush is needed;
       Render_DrawScene takes the fence wait that protects the write. */
    {
        void *mapped = NULL;
        if (vkMapMemory(g_dev, g_vert_buf_mem, 0, buf_size, 0, &mapped)
                == VK_SUCCESS && mapped != NULL) {
            g_vertex_target = (float *)mapped;
        }
    }

    VkDeviceSize mesh_size = sizeof(float) * MESH_LIT_FLOATS * MAX_MESH_VERTS;
    CreateBuffer(mesh_size, VK_BUFFER_USAGE_VERTEX_BUFFER_BIT,
                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,
                 &g_mesh_vert_buf, &g_mesh_vert_buf_mem);

    VkDeviceSize mesh_index_size = sizeof(unsigned int) * MAX_MESH_INDICES;
    CreateBuffer(mesh_index_size, VK_BUFFER_USAGE_INDEX_BUFFER_BIT,
                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,
                 &g_mesh_index_buf, &g_mesh_index_buf_mem);

}

/* A live window resize can derive a larger vertex budget (RecreateSwapchain ->
   CreateSwapchain -> RtmBudgetsApply), so the GPU upload buffer has to grow with
   it.  Shrinking is skipped: keeping the larger buffer is safe and avoids a
   reallocation if the user drags the window back.  Called only while the device
   is idle (RecreateSwapchain waits first) and after CreateVertexBuffer for the
   initial allocation. */
static void EnsureVertexBufferCapacity(void) {
    if (g_vert_buf != VK_NULL_HANDLE &&
        g_vert_buf_vertices >= g_rtm_budgets.max_vertices) return;
    if (g_vert_buf != VK_NULL_HANDLE) {
        /* Drop the mapping first: g_vertex_target would otherwise point into
           memory that is about to be freed, and every PushVertex of the next
           frame writes through it. */
        if (g_vert_buf_mem != VK_NULL_HANDLE && g_vertex_target != g_vertices) {
            vkUnmapMemory(g_dev, g_vert_buf_mem);
            g_vertex_target = g_vertices;
        }
        vkDestroyBuffer(g_dev, g_vert_buf, NULL);
        vkFreeMemory(g_dev, g_vert_buf_mem, NULL);
        g_vert_buf = VK_NULL_HANDLE;
        g_vert_buf_mem = VK_NULL_HANDLE;
        g_vert_buf_vertices = 0;
    }
    VkDeviceSize buf_size = sizeof(float) * 7 * g_rtm_budgets.max_vertices;
    CreateBuffer(buf_size, VK_BUFFER_USAGE_VERTEX_BUFFER_BIT,
                 VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,
                 &g_vert_buf, &g_vert_buf_mem);
    g_vert_buf_vertices = g_rtm_budgets.max_vertices;
    {
        void *mapped = NULL;
        if (vkMapMemory(g_dev, g_vert_buf_mem, 0, buf_size, 0, &mapped)
                == VK_SUCCESS && mapped != NULL) {
            g_vertex_target = (float *)mapped;
        }
    }
}

void update_mesh_vertex_buffer(const void *data, VkDeviceSize size) {
    if (g_mesh_vert_buf == VK_NULL_HANDLE || size == 0) return;
    Render_WaitAllInFlight();
    void *mapped_data;
    vkMapMemory(g_dev, g_mesh_vert_buf_mem, 0, size, 0, &mapped_data);
    memcpy(mapped_data, data, size);
    vkUnmapMemory(g_dev, g_mesh_vert_buf_mem);
}

void update_mesh_lit_vertex_buffer(const void *data, VkDeviceSize size) {
    if (g_mesh_vert_buf == VK_NULL_HANDLE || size == 0) return;
    Render_WaitAllInFlight();
    void *mapped_data;
    vkMapMemory(g_dev, g_mesh_vert_buf_mem, 0, size, 0, &mapped_data);
    memcpy(mapped_data, data, size);
    vkUnmapMemory(g_dev, g_mesh_vert_buf_mem);
}

void update_mesh_index_buffer(const void *data, VkDeviceSize size) {
    if (g_mesh_index_buf == VK_NULL_HANDLE || size == 0) return;
    Render_WaitAllInFlight();
    void *mapped_data;
    vkMapMemory(g_dev, g_mesh_index_buf_mem, 0, size, 0, &mapped_data);
    memcpy(mapped_data, data, size);
    vkUnmapMemory(g_dev, g_mesh_index_buf_mem);
}

/* Clamp the requested MSAA count to what this device can actually render.

   `framebufferColorSampleCounts` is the set the render pass, the MSAA image and
   the pipeline all have to agree with.  Sample counts are powers of two, so
   walk down from the request to the largest supported one.  1 is always legal,
   so the loop terminates with a working (if unantialiased) renderer rather than
   a device that refuses to create the pipeline at all. */
static void ResolveMSAASamples(void) {

    VkPhysicalDeviceProperties props;

    vkGetPhysicalDeviceProperties(g_phys_dev, &props);

    VkSampleCountFlags supported = props.limits.framebufferColorSampleCounts;

    int want = MSAA_SAMPLE_COUNT;

    while (want > 1 && !(supported & (VkSampleCountFlags)want)) want >>= 1;

    if (want < 1) want = 1;

    g_msaa_samples = (VkSampleCountFlagBits)want;

    if (want != MSAA_SAMPLE_COUNT) {

        fprintf(stderr,

                "[Vulkan] MSAA %dx unsupported by this device (supports 0x%x); "

                "using %dx instead\n",

                MSAA_SAMPLE_COUNT, (unsigned)supported, want);

    }

}

#ifdef _WIN32
void Render_Init(HWND hwnd, int width, int height, HINSTANCE hinst) {

    g_hwnd = hwnd;

    g_hinst = hinst;

    g_swapchain_ext = (VkExtent2D){(uint32_t)width, (uint32_t)height};
#elif defined(__APPLE__)
void Render_Init(void *metal_layer, int width, int height) {

    g_metal_layer = metal_layer;

    // The swapchain must track the CAMetalLayer's PHYSICAL pixel size
    // (drawableSize), not the requested point size.
    Mac_GetDrawableSize(&width, &height);

    g_swapchain_ext = (VkExtent2D){(uint32_t)width, (uint32_t)height};
#else /* __linux__ */
void Render_Init(xcb_connection_t *conn, xcb_window_t win, int width, int height) {

    g_xcb_conn = conn;

    g_xcb_win = win;

    g_xcb_w = width;

    g_xcb_h = height;

    g_swapchain_ext = (VkExtent2D){(uint32_t)width, (uint32_t)height};
#endif

    /* Each step answers 0 on failure and we stop there, leaving `g_is_ready`
       false.  `Vulkan_InitEx` already checks `Render_IsReady()` and answers 0,
       which Python turns into a catchable `RuntimeError` -- so a machine with
       no GPU or no Vulkan loader now raises instead of the DLL calling
       exit(-1) and tearing the interpreter down with no traceback. */
    if (!CreateInstance()) return;

    if (!CreateSurface()) return;

    if (!PickPhysicalDevice()) return;

    /* Before anything reads MSAA_SAMPLE_COUNT: the device may not support it. */
    ResolveMSAASamples();

    CreateLogicalDevice();

    CreateSwapchain();

    CreateImageViews();

    CreateRenderPass();

    CreateGraphicsPipeline();

    CreateMeshPipeline();

    CreateMeshLitPipeline();

    CreateFramebuffers();

    Post_Init();

    CreateCommandPool();

    CreateCommandBuffers();

    CreateSyncObjects();

    CreateVertexBuffer();

    Tex_CreateResources();

    g_is_ready = true;

}

int Render_IsReady(void) {

    return g_is_ready ? 1 : 0;

}

void Render_WaitAllInFlight(void) {
    /* The host-visible vertex buffers are SHARED by every frame in flight, and
       both writers below run from Render_DrawScene -- i.e. BEFORE
       Render_DrawFrame waits for this slot's fence.  With 2+ swapchain images
       the PREVIOUS frame's command buffer was still reading those bytes while
       we overwrite them, which the spec forbids and which showed up as torn
       geometry on heavy scenes.

       Waiting for every in-flight fence is what costs us the CPU/GPU overlap,
       but it is the only correct thing to do with a single shared buffer: a
       per-frame ring buffer would need img_count * 100 MB of host memory.  At
       the 60 fps target the GPU frame is well inside the 16.6 ms budget, so
       the stall is not on the critical path. */
    if (g_in_flight_fences != NULL && g_swapchain_img_count > 0) {
        vkWaitForFences(g_dev, g_swapchain_img_count, g_in_flight_fences,
                        VK_TRUE, UINT64_MAX);
    }
}

void update_vertex_buffer(const void *data, VkDeviceSize size) {
    if (g_vertex_target != g_vertices && data == (const void *)g_vertices) {
        /* Already written into the mapping, and Render_DrawScene took the
           fence wait before the first PushVertex. */
        return;
    }

    Render_WaitAllInFlight();

    void *mapped_data;

    vkMapMemory(g_dev, g_vert_buf_mem, 0, size, 0, &mapped_data);

    memcpy(mapped_data, data, size);

    vkUnmapMemory(g_dev, g_vert_buf_mem);

}

void Vert_Unmap(void) {
    if (g_vert_buf_mem != VK_NULL_HANDLE && g_vertex_target != g_vertices) {
        vkUnmapMemory(g_dev, g_vert_buf_mem);
        g_vertex_target = g_vertices;
    }
}

void CleanupSwapchain(void) {
    /* Post framebuffers reference the swapchain image views, so they have to
       go first.  Post_Cleanup is a no-op when post never initialised. */
    Post_Cleanup();

    for (uint32_t i = 0; i < g_swapchain_img_count; i++) {
        vkDestroyFramebuffer(g_dev, g_framebuffers[i], NULL);
    }
    free(g_framebuffers);

    for (uint32_t i = 0; i < g_swapchain_img_count; i++) {
        vkDestroyImageView(g_dev, g_swapchain_img_views[i], NULL);
    }
    free(g_swapchain_img_views);
    free(g_swapchain_imgs);

    if (g_msaa_view != VK_NULL_HANDLE) {
        vkDestroyImageView(g_dev, g_msaa_view, NULL);
        g_msaa_view = VK_NULL_HANDLE;
    }
    if (g_msaa_img != VK_NULL_HANDLE) {
        vkDestroyImage(g_dev, g_msaa_img, NULL);
        g_msaa_img = VK_NULL_HANDLE;
    }
    if (g_msaa_mem != VK_NULL_HANDLE) {
        vkFreeMemory(g_dev, g_msaa_mem, NULL);
        g_msaa_mem = VK_NULL_HANDLE;
    }

    if (g_depth_view != VK_NULL_HANDLE) {
        vkDestroyImageView(g_dev, g_depth_view, NULL);
        g_depth_view = VK_NULL_HANDLE;
    }
    if (g_depth_img != VK_NULL_HANDLE) {
        vkDestroyImage(g_dev, g_depth_img, NULL);
        g_depth_img = VK_NULL_HANDLE;
    }
    if (g_depth_mem != VK_NULL_HANDLE) {
        vkFreeMemory(g_dev, g_depth_mem, NULL);
        g_depth_mem = VK_NULL_HANDLE;
    }

    vkDestroySwapchainKHR(g_dev, g_swapchain, NULL);
}

void RecreateSwapchain(void) {
    int width = 0, height = 0;
#ifdef _WIN32
    RECT rect;
    if (GetClientRect(g_hwnd, &rect)) {
        width = rect.right - rect.left;
        height = rect.bottom - rect.top;
    }
#elif defined(__APPLE__)
    Mac_GetDrawableSize(&width, &height);
#else /* __linux__ */
    width = g_xcb_w;
    height = g_xcb_h;
#endif
    if (width == 0 || height == 0) return;

#ifdef __APPLE__
    // Cancel pending reads FIRST.  A reader that already passed its
    // available check is holding the busy flag and will read the OLD
    // extent+buffer pair — still intact at this point, so it is safe;
    // Mac_CreateReadbackBuffer below waits it out.
    __atomic_store_n(&g_readback_requested, 0, __ATOMIC_SEQ_CST);
    __atomic_store_n(&g_readback_available, 0, __ATOMIC_SEQ_CST);
#endif

    vkDeviceWaitIdle(g_dev);

#ifdef __APPLE__
    // Wait out any in-flight CPU read (it finishes on the old pair because
    // the extent has not been touched yet), then replace the staging buffer.
    Mac_CreateReadbackBuffer((uint32_t)width, (uint32_t)height);
#endif

    CleanupSwapchain();

    g_swapchain_ext = (VkExtent2D){(uint32_t)width, (uint32_t)height};
    CreateSwapchain();
    /* CreateSwapchain re-derives the budgets; grow the upload buffer with them
       if the new extent needs more vertices. */
    EnsureVertexBufferCapacity();
    CreateImageViews();
    CreateFramebuffers();
    Post_Init();
    /* The new swapchain is allowed to report a different image count than the
       one these were sized from, so realign the per-frame arrays (no-op when
       the count is unchanged, which is the usual case). */
    EnsurePerFrameObjects();
    if (g_current_frame >= g_swapchain_img_count) g_current_frame = 0;
}

void Render_Cleanup(void) {

    if (!g_is_ready) return;

    Vert_Unmap();
    vkDeviceWaitIdle(g_dev);

    CleanupSwapchain();

    /* Destroy exactly as many as were allocated: `g_per_frame_count` is the
       size of these arrays, and `g_swapchain_img_count` is what the last
       swapchain reported -- they can differ if a rebuild was interrupted. */
    for (uint32_t i = 0; i < g_per_frame_count; i++) {
        vkDestroySemaphore(g_dev, g_img_avail_sems[i], NULL);
        vkDestroySemaphore(g_dev, g_render_done_sems[i], NULL);
        vkDestroyFence(g_dev, g_in_flight_fences[i], NULL);
    }
    free(g_img_avail_sems);
    free(g_render_done_sems);
    free(g_in_flight_fences);

    vkFreeCommandBuffers(g_dev, g_cmd_pool, g_cmd_buf_count, g_cmd_bufs);
    free(g_cmd_bufs);
    vkDestroyCommandPool(g_dev, g_cmd_pool, NULL);

    Tex_DestroyResources();

    vkDestroyPipeline(g_dev, g_pipeline, NULL);
    if (g_mesh_lit_pipeline != VK_NULL_HANDLE) {
        vkDestroyPipeline(g_dev, g_mesh_lit_pipeline, NULL);
        g_mesh_lit_pipeline = VK_NULL_HANDLE;
    }
    if (g_mesh_pipeline != VK_NULL_HANDLE) {
        vkDestroyPipeline(g_dev, g_mesh_pipeline, NULL);
        g_mesh_pipeline = VK_NULL_HANDLE;
    }
    if (g_mesh_lit_layout != VK_NULL_HANDLE) {
        vkDestroyPipelineLayout(g_dev, g_mesh_lit_layout, NULL);
        g_mesh_lit_layout = VK_NULL_HANDLE;
    }
    vkDestroyPipelineLayout(g_dev, g_pipeline_layout, NULL);
    vkDestroyRenderPass(g_dev, g_render_pass, NULL);

    vkDestroyBuffer(g_dev, g_vert_buf, NULL);
    vkFreeMemory(g_dev, g_vert_buf_mem, NULL);
    g_vert_buf = VK_NULL_HANDLE;
    g_vert_buf_mem = VK_NULL_HANDLE;
    g_vert_buf_vertices = 0;
    vkDestroyBuffer(g_dev, g_mesh_vert_buf, NULL);
    vkFreeMemory(g_dev, g_mesh_vert_buf_mem, NULL);
    vkDestroyBuffer(g_dev, g_mesh_index_buf, NULL);
    vkFreeMemory(g_dev, g_mesh_index_buf_mem, NULL);

    /* Drop any heap pools a >1080p surface installed; the 1080p static floors
       are never freed.  Safe here: vkDeviceWaitIdle ran at the top and the
       renderer's own buffers are already gone. */
    RtmBudgetsRelease();

    vkDestroySurfaceKHR(g_inst, g_surface, NULL);
    vkDestroyDevice(g_dev, NULL);
    vkDestroyInstance(g_inst, NULL);

    g_is_ready = false;
}