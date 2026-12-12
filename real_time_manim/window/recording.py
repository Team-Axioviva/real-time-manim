"""Screenshots and video capture.

Pixels come from the Vulkan swapchain readback (`screenshot`, the fast-record
pipe and the live `start_record` capture); the BMP headers below are what the
fallback path parses when a DLL has no raw readback export."""

import ctypes
import glob
import os
import queue
import sys
import time
import shutil
import subprocess
import tempfile
import threading

from .._ffmpeg import capture, read_capture, require as require_ffmpeg
from ..output_format import DEFAULT_FPS, check_format, fps_warning


# A synchronous write only blocks once ffmpeg's pipe is full, and by then the
# cost is the encoder itself (Linux, 1080p60, x264 -preset fast: ~9 ms/frame).
# Rendering the next frame could overlap that; macOS measured ~1.2 ms of pipe
# write, where a copy + thread would only add overhead, so the recorder enables
# this adaptively after it has seen the pipe stall (see
# ``RecordingMixin._note_fast_pipe_write``).
_PIPE_ASYNC_MIN_FRAMES = 5       # ignore first frames: they fill an empty pipe
_PIPE_ASYNC_AVG_SECONDS = 0.0025 # 2.5 ms/frame of write time means encode-bound


class _AsyncPipeWriter:
    """Feed ffmpeg from one background thread, preserving frame order.

    The frame loop hands a private copy of each frame to this writer instead
    of writing to ``ffmpeg.stdin`` itself, so the GPU draw, the readback and
    the Python animation work for frame k+1 run while x264 encodes frame k.
    The same bytes still reach the same encoder in the same order, so the
    output is byte-identical to the synchronous path -- only the wall clock
    changes.  A two-frame queue caps the extra memory at ~17 MB.
    """

    def __init__(self, write):
        self._write = write
        self._queue = queue.Queue(maxsize=2)
        self._error = None
        self._closed = False
        self._thread = threading.Thread(
            target=self._run, name="rtm-ffmpeg-writer", daemon=True)
        self._thread.start()

    def _run(self):
        while True:
            data = self._queue.get()
            if data is None:
                return
            try:
                self._write(data)
            except BaseException as exc:       # noqa: BLE001 - re-raised by caller
                self._error = exc
                return

    def write(self, data):
        if self._error is not None:
            raise self._error
        # bytes(memoryview) copies; bytes objects pass through unchanged.  The
        # readback buffer is reused by the next frame, so a borrowed view must
        # not escape to another thread.
        payload = bytes(data)
        while True:
            try:
                self._queue.put(payload, timeout=0.5)
                return
            except queue.Full:
                if self._error is not None:
                    raise self._error
                if not self._thread.is_alive():
                    raise RuntimeError(
                        "the frame writer stopped before the encoder pipe did")

    def close(self):
        if self._closed:
            return
        self._closed = True
        while True:
            try:
                self._queue.put(None, timeout=0.5)
                break
            except queue.Full:
                if not self._thread.is_alive():
                    break
        self._thread.join()
        if self._error is not None:
            raise self._error


def check_pipe_destination(path):
    """Reject destinations ffmpeg cannot infer an output format for.

    The fast-record pipe suppresses ffmpeg's stderr, so an extension-less path
    ("out") or a directory used to surface as ``BrokenPipeError: [Errno 32]
    Broken pipe`` from the first frame write -- the actual reason ("Unable to
    find a suitable output format", "Is a directory") never reached the caller.
    """
    if os.path.isdir(path):
        raise IsADirectoryError(
            "output path is a directory: %r -- pass a video file such as "
            "'output.mp4' (a directory is only valid with segment=...)" % path
        )
    if not os.path.splitext(path)[1]:
        raise ValueError(
            "output path has no file extension: %r -- ffmpeg picks the "
            "container from it; pass e.g. 'output.mp4'" % path
        )


class BITMAPINFOHEADER(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("biSize", ctypes.c_uint32),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", ctypes.c_uint16),
        ("biBitCount", ctypes.c_uint16),
        ("biCompression", ctypes.c_uint32),
        ("biSizeImage", ctypes.c_uint32),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", ctypes.c_uint32),
        ("biClrImportant", ctypes.c_uint32),
    ]

class BITMAPFILEHEADER(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("bfType", ctypes.c_uint16),
        ("bfSize", ctypes.c_uint32),
        ("bfReserved1", ctypes.c_uint16),
        ("bfReserved2", ctypes.c_uint16),
        ("bfOffBits", ctypes.c_uint32),
    ]


def bmp_extent(path):
    """``(width, height)`` from a BMP file header (height is never negative).

    The live recorder needs the *captured* pixel size, not the requested one:
    on macOS a visible window is screen-clamped and Retina-backed, so its
    swapchain can be 3420x1924 while RTM's contract says 1920x1080.  Reading
    the first frame's header is the only size that is guaranteed to match the
    frames ffmpeg is about to decode.
    """
    with open(path, "rb") as fh:
        head = fh.read(26)
    if len(head) < 26 or head[:2] != b"BM":
        raise ValueError("not a BMP file: %r" % path)
    width = int.from_bytes(head[18:22], "little", signed=True)
    height = int.from_bytes(head[22:26], "little", signed=True)
    return width, abs(height)


# Encoders that take a CRF-like quality number instead of a bitrate.  The
# 0-51 scale is x264's; NVENC's CQ, VAAPI's QP and QSV's global_quality are
# close enough that one knob is honest ("lower is better, ~18 looks lossless
# enough for animation").
_QUALITY_FLAG = {
    "libx264": "crf",
    "libx264rgb": "crf",
    "h264_nvenc": "cq",
    "hevc_nvenc": "cq",
    "av1_nvenc": "cq",
    "h264_vaapi": "qp",
    "hevc_vaapi": "qp",
    "h264_qsv": "global_quality",
    "hevc_qsv": "global_quality",
}

# Encoders whose frames must already live on the GPU (ffmpeg needs
# ``-vaapi_device`` plus a ``hwupload`` filter).
_VAAPI_ENCODERS = frozenset({"h264_vaapi", "hevc_vaapi", "vp9_vaapi",
                             "av1_vaapi"})

# Encoders that understand x264's ``-preset`` names.
_PRESET_ENCODERS = frozenset({"libx264", "libx264rgb", "h264_nvenc",
                              "hevc_nvenc", "av1_nvenc"})

_DEFAULT_CRF = 18
_DEFAULT_PRESET = "fast"
_DEFAULT_BITRATE = "12M"


def _env(name):
    return (os.environ.get(name) or "").strip()


def detect_vaapi_device():
    """The first DRM render node, or ``None`` when the machine has none."""
    try:
        nodes = sorted(glob.glob("/dev/dri/renderD*"))
    except OSError:                      # unreadable /dev/dri
        nodes = []
    return nodes[0] if nodes else None


def resolve_encoder(encoder=None, crf=None, preset=None, bitrate=None,
                    vaapi_device=None):
    """Resolve the encoder settings: keyword wins, then the environment.

    The defaults reproduce the published x264 ``-crf 18 -preset fast``
    command exactly.  ``RTM_VIDEO_ENCODER`` / ``RTM_VIDEO_CRF`` /
    ``RTM_VIDEO_PRESET`` / ``RTM_VIDEO_BITRATE`` / ``RTM_VAAPI_DEVICE`` are the
    environment form, so a parallel worker (another process) and a script that
    just sets an env var use the same knobs.

    ``crf`` is reported as 18 when nobody asked for a number, with
    ``crf_explicit`` recording whether it was chosen: hardware encoders keep
    their existing default (a ``12M`` bitrate) unless a quality number was
    actually requested.  Returns a dict with the validated values.
    """
    name = (encoder or _env("RTM_VIDEO_ENCODER") or "libx264").strip().lower()
    explicit_crf = crf is not None or bool(_env("RTM_VIDEO_CRF"))
    if crf is None:
        raw_crf = _env("RTM_VIDEO_CRF")
        crf = int(raw_crf) if raw_crf else _DEFAULT_CRF
    try:
        crf = int(crf)
    except (TypeError, ValueError):
        raise ValueError("crf must be an integer 0-51, got %r" % (crf,)) from None
    if not 0 <= crf <= 51:
        raise ValueError("crf must be between 0 and 51, got %r" % (crf,))
    preset = (preset or _env("RTM_VIDEO_PRESET") or _DEFAULT_PRESET).strip()
    bitrate = (bitrate or _env("RTM_VIDEO_BITRATE") or "").strip() or None
    if explicit_crf and name not in _QUALITY_FLAG:
        raise ValueError(
            "%r has no CRF-style quality option; pass bitrate=... instead "
            "(or use encoder='libx264' / 'h264_vaapi' / 'h264_nvenc')."
            % name)
    if name in _VAAPI_ENCODERS:
        vaapi_device = (vaapi_device or _env("RTM_VAAPI_DEVICE")
                        or detect_vaapi_device())
        if not vaapi_device:
            raise ValueError(
                "%s needs a VAAPI render node, but none was found under "
                "/dev/dri.  Set RTM_VAAPI_DEVICE=/dev/dri/renderD128 (or pass "
                "vaapi_device=...) or record with encoder='libx264'." % name)
    return {
        "encoder": name,
        "crf": crf,
        "crf_explicit": explicit_crf,
        "preset": preset,
        "bitrate": bitrate,
        "vaapi_device": vaapi_device,
    }


def _double_rate(rate):
    """``12M`` -> ``24M`` for x264-style ``-bufsize`` (one second at 2x)."""
    text = str(rate).strip()
    if text and text[-1] in "kKmM":
        try:
            return "%g%s" % (2.0 * float(text[:-1]), text[-1])
        except ValueError:
            pass
    return text


def _rate_args(rate):
    return ["-b:v", rate, "-maxrate", rate, "-bufsize", _double_rate(rate)]


def encoder_pipeline(encoder=None, crf=None, preset=None, bitrate=None,
                     vaapi_device=None):
    """The encoder half of the ffmpeg argv.

    Returns ``(before_input, filter_tail, codec_args, software_frames)``:

    * ``before_input`` -- device flags that must appear *before* ``-i``
      (``-vaapi_device``);
    * ``filter_tail`` -- the colour/upload chain for this encoder, or ``None``
      for the default ``scale=out_range=pc`` software path;
    * ``codec_args`` -- ``-c:v`` plus quality/rate flags;
    * ``software_frames`` -- whether ffmpeg should be told ``-pix_fmt yuv420p``
      (hardware encoders take VAAPI surfaces instead).

    Defaults are unchanged on purpose: an argument-free call is
    ``libx264 -crf 18 -preset fast``; a non-x264 encoder without an explicit
    ``crf`` keeps the old ``-b:v 12M`` rate control.
    """
    s = resolve_encoder(encoder, crf, preset, bitrate, vaapi_device)
    name = s["encoder"]
    crf = s["crf"]
    explicit_quality = s["crf_explicit"] and not s["bitrate"]
    before_input = []
    filter_tail = None
    software_frames = True
    codec_args = ["-c:v", name]

    if name in _VAAPI_ENCODERS:
        # The colour conversion stays in swscale (VAAPI cannot upload BGRA);
        # the encode itself runs on the GPU.  ``scale=out_range=pc`` keeps the
        # full-range frames the colour checks are measured against.
        before_input = ["-vaapi_device", s["vaapi_device"]]
        filter_tail = "scale=out_range=pc,format=nv12,hwupload"
        software_frames = False
        if explicit_quality:
            codec_args += ["-qp", str(crf)]
        else:
            codec_args += _rate_args(s["bitrate"] or _DEFAULT_BITRATE)
        return before_input, filter_tail, codec_args, software_frames

    if name in ("libx264", "libx264rgb"):
        if s["bitrate"]:
            codec_args += _rate_args(s["bitrate"]) + ["-preset", s["preset"]]
        else:
            codec_args += ["-crf", str(crf), "-preset", s["preset"]]
        return before_input, filter_tail, codec_args, software_frames

    if name in _QUALITY_FLAG and explicit_quality:
        # NVENC/QSV: ``-cq`` / ``-global_quality`` is the CRF-shaped knob.
        codec_args += ["-" + _QUALITY_FLAG[name], str(crf)]
        if name in _PRESET_ENCODERS:
            codec_args += ["-preset", s["preset"]]
        return before_input, filter_tail, codec_args, software_frames

    rate = s["bitrate"] or _DEFAULT_BITRATE
    codec_args += _rate_args(rate)
    return before_input, filter_tail, codec_args, software_frames


def fast_pipe_ffmpeg_args(width, height, fps, pix_fmt, out_path, threads=None,
                          video_filter=None, encoder=None, crf=None,
                          preset=None, bitrate=None, vaapi_device=None):
    """The ffmpeg argv that encodes a raw frame pipe (fast record, single piped).

    Shared by the live ``enable_fast_record`` pipe and the frame-parallel
    workers (``real_time_manim._record_worker``) so both halves of a split
    record produce frames with identical encoder settings -- otherwise the
    concatenated segments would not match the single-pass output.

    ``threads`` caps the *encoder's* thread pool.  x264 defaults to ~1.5x the
    core count, and several workers each doing that oversubscribes the machine:
    4 concurrent workers measured 17.3 ms/frame with their encoders against
    8.0 ms/frame with exactly the same loops and no encoder.  A single-process
    record leaves it None, so its command -- and its bitstream -- is unchanged.

    ``-vf scale=out_range=pc`` / ``-color_range pc`` keep the frames full-range:
    the default limited-range conversion scales Y by 219/255 and swscale
    truncates where manim's own encoder rounds, which decoded flat #808080 one
    level low and, through the chroma round trip, shifted flat scenes by
    (-4,-2,-5) RGB -- just outside tolerance.

    ``video_filter`` replaces that filter chain when the input is not already
    the output size.  The live recorder passes a ``scale=<w>:<h>`` prefix for
    the window's own format (a visible macOS window is Retina-backed, so its
    framebuffer is larger than the requested output); the range fix is still
    appended after it.

    ``encoder`` / ``crf`` / ``preset`` / ``bitrate`` / ``vaapi_device`` select
    the codec; see :func:`resolve_encoder`.  Every one of them defaults to the
    environment, then to x264 ``-crf 18 -preset fast``, so an argument-free call
    is byte-for-byte the command the published numbers were recorded with.
    """
    before_input, filter_tail, codec_args, software_frames = encoder_pipeline(
        encoder, crf, preset, bitrate, vaapi_device)
    filters = []
    if video_filter:
        filters.append(video_filter.rstrip(","))
    filters.append(filter_tail or "scale=out_range=pc")
    args = ["ffmpeg", "-y"] + before_input + [
        "-f", "rawvideo", "-pixel_format", pix_fmt,
        "-video_size", "%dx%d" % (width, height),
        "-framerate", str(fps),
        "-i", "-",
    ]
    if software_frames:
        args += ["-pix_fmt", "yuv420p"]
    args += ["-vf", ",".join(filters), "-color_range", "pc"]
    args += codec_args
    if threads is not None:
        args += ["-threads", str(int(threads))]
    args.append(out_path)
    return args


def encoder_threads(jobs, cpus=None):
    """Threads to give EACH worker's encoder when ``jobs`` of them run at once.

    The workers are CPU-bound while rendering, so the encoders must not take the
    whole machine: one core per worker is left for the frame loop and the rest
    are shared out.  A single worker (the default path) gets None -- x264's own
    auto setting -- so its output is untouched.
    """
    jobs = max(1, int(jobs))
    if jobs < 2:
        return None
    cpus = int(cpus if cpus is not None else (os.cpu_count() or 4))
    return max(1, min(8, (cpus - jobs) // jobs))


class RecordingMixin:

    def screenshot(self, path):
        # The native side opens the file through the ANSI C runtime, so the
        # path has to arrive in the system codepage.  UTF-8 bytes came back as
        # mojibake ("cn_name_中文.bmp" landed as "cn_name_涓枃.bmp") and a
        # non-ASCII directory failed outright (SaveScreenshot returned 0, so
        # fast-record's segment/BMP mode silently wrote zero frames).
        if isinstance(path, str):
            if sys.platform == "win32":
                try:
                    path_bytes = path.encode('mbcs')
                except UnicodeEncodeError:
                    path_bytes = path.encode('utf-8')
            else:
                path_bytes = path.encode('utf-8')
        else:
            path_bytes = path
        return self.dll.SaveScreenshot(path_bytes)

    def request_readback(self):
        """Arm the next drawn frame to copy itself for readback.

        Must be called *before* the tick that draws the frame you want.  A
        presented swapchain image is owned by the presentation engine, so
        copying it afterwards returns undefined pixels; the engine copies the
        frame while it still owns it instead.

        The DLL answers with the ring slot the pixels will land in (newer
        builds); it is remembered as ``_readback_slot`` so a deferred reader
        (``_capture_screenshot_to_pipe``) can pick them up later without
        waiting for the GPU.
        """
        fn = getattr(self.dll, 'Vulkan_RequestReadback', None)
        if fn is not None:
            self._readback_slot = int(fn())


    def enable_fast_record(self, path, fps=None, segment=None, hidden=True,
                           count_only=False, pipe_segment=False,
                           encoder=None, crf=None, preset=None, bitrate=None,
                           threads=None, vaapi_device=None):
        """Enable fast offline recording.

        Args:
            path: Output path (MP4 file for pipe mode, directory for BMP mode)
            fps: Frame rate; ``None`` uses this window's rate (``MLWindow``'s
                ``fps=`` argument, or 60 by default)
            segment: (start_frame, end_frame) for multi-segment BMP mode,
                     None for single-process pipe mode
            hidden: Hide the Vulkan window
            count_only: Only count frames — no capture, no GPU rendering
            encoder / crf / preset / bitrate / threads / vaapi_device:
                Codec settings for the ffmpeg pipe (see
                :func:`resolve_encoder`).  All default to the environment and
                then to x264 ``-crf 18 -preset fast``.
        """
        self._encoder_options = {
            "encoder": encoder, "crf": crf, "preset": preset,
            "bitrate": bitrate, "threads": threads,
            "vaapi_device": vaapi_device,
        }
        self._fast_record = True
        self._vt_mode = False
        self._fast_record_path = os.path.abspath(path) if path else ""
        if fps is None:
            fps = getattr(self, "fps", DEFAULT_FPS)
        # The window's own size is already validated; this validates a rate the
        # caller asked the encoder for (and prints the untested-rate notice
        # once -- the window printed the size notice when it was built).
        _w, _h, fps, _warnings = check_format(
            getattr(self, "output_w", self.win_w),
            getattr(self, "output_h", self.win_h), fps)
        if fps != getattr(self, "fps", DEFAULT_FPS):
            notice = fps_warning(fps)
            if notice:
                print(notice)
        # The rate goes to the encoder and to the frame grid (`play()` derives
        # its per-play frame count from `_fast_record_fps`), so a 30 fps record
        # emits 30 frames per second of scene time and the mp4 keeps its
        # duration.  Live playback uses `self.fps` the same way, which is why
        # the window's rate has to be set before the scene runs.
        self._fast_record_fps = fps
        self._fast_record_segment = segment
        self._fast_record_frame_idx = 0
        self._fast_record_count_only = count_only
        # Deferred-readback state (see _fast_capture_via_slots): the ring slot
        # whose pixels are still to be written out.
        self._fast_slot_pending = None
        self._fast_raw_buf = None
        self._readback_slot = None
        # Pipe pacing: a frame written synchronously only costs wall-clock time
        # once the encoder cannot keep up; then a writer thread takes over.
        self._fast_pipe_writer = None
        self._fast_pipe_write_avg = 0.0
        self._fast_pipe_write_n = 0
        # A visible macOS window is screen-clamped and Retina-backed: its
        # framebuffer is 3420x1924 while this pipe tells ffmpeg 1920x1080, so
        # every raw readback failed the size check and the recording came out
        # 0 bytes (fast_record_scene(hidden=False) only).  Pin the drawable to
        # the output size exactly like the live recorder does; hidden windows
        # are already exact and skip this.
        self._pin_capture_drawable()
        w, h = self.win_w, self.win_h

        # A window manager may hand back a different drawable size than the one
        # we asked for -- a tiling WM ignores the request outright (measured
        # 1419x1713 for a 1920x1080 window).  The fast pipe is told one exact
        # ``-video_size``, so record at the drawable's real size and let ffmpeg
        # scale it to the requested output, exactly like the live recorder's
        # ``scale=`` filter.  Without this every readback failed the size check,
        # the encoder never got a frame, and the mp4 came out 0 bytes (#164).
        out_w, out_h = w, h
        cap_w, cap_h = self._capture_extent()
        video_filter = None
        if (cap_w, cap_h) != (out_w, out_h):
            video_filter = "scale=%d:%d:flags=lanczos,setsar=1" % (out_w, out_h)
            w, h = cap_w, cap_h

        # Hide window for faster rendering (no compositing)
        if hidden and sys.platform == "win32":
            # `as _wintypes`: a bare `import ctypes.wintypes` would bind the
            # local name ``ctypes`` for this whole function and shadow the
            # module import above on platforms that skip this branch.
            import ctypes.wintypes as _wintypes  # noqa: F401
            user32 = ctypes.windll.user32
            hwnd = user32.FindWindowW(None, "Real Time Manim")
            if hwnd:
                user32.ShowWindow(hwnd, 0)  # SW_HIDE

        if count_only:
            self._fast_record_pipe_mode = False
        elif segment is not None and not pipe_segment:
            # BMP mode is the public shape of `segment=`; the frame-parallel
            # recorder asks for a PIPE segment instead, so a worker streams its
            # own window straight to its mp4 (no BMP round trip).
            # BMP mode: each frame saved via SaveScreenshot (no pipe overhead)
            if (cap_w, cap_h) != (out_w, out_h):
                # Segment mode hands raw BMPs to the caller; rescaling them
                # behind their back would be worse than refusing.
                raise RuntimeError(
                    "BMP segment export needs the drawable to match the "
                    "requested %dx%d, but the window manager gave %dx%d; "
                    "close the window or record with hidden=True"
                    % (out_w, out_h, cap_w, cap_h))
            os.makedirs(self._fast_record_path, exist_ok=True)
            self._fast_record_pipe_mode = False
            print(f"[FastRecord] BMP mode {segment} -> {path}/")
        elif self._start_vt_record(out_w, out_h, fps, hidden):
            # macOS media engine: the frame never reaches the CPU.  This is the
            # macOS default; `RTM_MAC_VT=0` falls back to the x264 pipe below.
            pass
        else:
            self._open_fast_pipe(w, h, fps, video_filter)

    def _open_fast_pipe(self, w, h, fps, video_filter=None):
        """Start (or restart) the x264 pipe at ``w x h`` raw pixels per frame.

        ``w``/``h`` are the *capture* size.  When the window manager gave the
        window a different size than requested, the caller passes the drawable
        size here and a ``scale=`` filter for the requested output (issue
        #164: the pipe used to be told the requested size, every readback
        failed the size check, and the mp4 came out 0 bytes).
        """
        # Pipe mode: SaveScreenshot → parse BMP → pipe BGR to ffmpeg
        check_pipe_destination(self._fast_record_path)
        require_ffmpeg("ffmpeg", "record %r" % self._fast_record_path)
        self._fast_record_pipe_mode = True
        self._fast_frames_written = 0
        self._fast_w = w
        self._fast_h = h
        self._fast_row_size = w * 3
        self._fast_row_padded = ((w * 3 + 3) // 4) * 4
        # Newer DLLs hand back the raw BGRA framebuffer with no per-pixel
        # conversion (`SaveScreenshotRawBGRA`); ffmpeg eats bgra directly and
        # drops the alpha, so the per-pixel BGRA->BGR loop disappears.  The
        # BMP route stays as the fallback for a DLL without that export (and
        # for macOS).  The bare `raw_bgra` alias is what
        # the binding checker can see, hence the explicit argtypes.
        raw_bgra = getattr(self.dll, "SaveScreenshotRawBGRA", None)
        if raw_bgra is not None:
            raw_bgra.restype = ctypes.c_int
            raw_bgra.argtypes = [
                ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int,
                ctypes.POINTER(ctypes.c_int)]
        self._fast_raw_bgra = raw_bgra
        # And the ring-slot reader, which lets the record loop read frame k
        # only after frame k+1 was submitted -- hiding the GPU fence wait
        # (~2 ms of an ~8 ms frame).  Same bare-alias form as above.
        slot_bgra = getattr(self.dll, "SaveScreenshotSlotBGRA", None)
        if slot_bgra is not None:
            slot_bgra.restype = ctypes.c_int
            slot_bgra.argtypes = [
                ctypes.c_int, ctypes.POINTER(ctypes.c_ubyte),
                ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
        self._fast_slot_bgra = slot_bgra
        pix_fmt = "bgra" if self._fast_raw_bgra else "bgr24"
        ffmpeg_cmd = fast_pipe_ffmpeg_args(w, h, fps, pix_fmt,
                                           self._fast_record_path,
                                           video_filter=video_filter,
                                           **self._encoder_kwargs())
        self._ffmpeg_log = capture()
        try:
            self._ffmpeg = subprocess.Popen(
                ffmpeg_cmd, stdin=subprocess.PIPE, stderr=self._ffmpeg_log)
        except FileNotFoundError:
            self._ffmpeg_log.close()
            self._ffmpeg_log = None
            raise
        self._fast_tmp_bmp = os.path.join(tempfile.gettempdir(),
            f"manim_fast_{os.getpid()}_{id(self)}.bmp")
        # A record must not be paced by the display (see _set_unpaced).
        self._set_unpaced(True)
        if self._no_present_enabled(getattr(self, "hidden", False)):
            self._set_no_present(True)
        if video_filter:
            print(f"[FastRecord] Pipe: drawable {w}x{h} -> "
                  f"{self.output_w}x{self.output_h} @ {fps} fps ({pix_fmt}) "
                  f"-> {self._fast_record_path}")
        else:
            print(f"[FastRecord] Pipe: {w}x{h} @ {fps} fps ({pix_fmt}) "
                  f"-> {self._fast_record_path}")

    def _align_fast_capture_size(self):
        """Re-open the pipe when the drawable turns out to be another size.

        ``Vulkan_GetReadbackSize`` reports the requested size until the first
        present, so ``enable_fast_record`` cannot know that a tiling window
        manager resized the window (measured 1419x1713 for 1920x1080).  Once
        the real size is known -- before any frame was written -- restart the
        encoder at that size with a ``scale=`` filter to the requested output.
        Returns False when the size changed after frames were already piped:
        ``-video_size`` cannot change mid-stream, so those frames are dropped
        rather than sheared.
        """
        if not getattr(self, "_fast_record_pipe_mode", False):
            return True
        extent = self._capture_extent()
        if extent == (self._fast_w, self._fast_h):
            return True
        if getattr(self, "_fast_frames_written", 0):
            return False
        out_w = int(getattr(self, "output_w", extent[0]))
        out_h = int(getattr(self, "output_h", extent[1]))
        video_filter = None
        if extent != (out_w, out_h):
            video_filter = "scale=%d:%d:flags=lanczos,setsar=1" % (out_w, out_h)
        self._fast_raw_buf = None
        self._close_fast_pipe()
        self._open_fast_pipe(extent[0], extent[1],
                             getattr(self, "_fast_record_fps", 60),
                             video_filter)
        return True

    def _close_fast_pipe(self):
        """Stop the encoder without finishing the file (re-open path only)."""
        proc = getattr(self, "_ffmpeg", None)
        log = getattr(self, "_ffmpeg_log", None)
        self._ffmpeg = None
        self._ffmpeg_log = None
        if proc is not None:
            try:
                if proc.stdin is not None:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        if log is not None:
            try:
                log.close()
            except Exception:
                pass

    @staticmethod
    def _no_present_enabled(hidden):
        """Hidden recording skips present by default on macOS only.

        The M4 report measured 6-9 ms/frame in the hidden-window present; X11
        and Windows measured near-zero, where holding one image and waiting
        for its fence is not a win.  ``RTM_NO_PRESENT=1``/``0`` overrides.
        """
        if not hidden:
            return False
        value = os.environ.get("RTM_NO_PRESENT")
        if value is None:
            return sys.platform == "darwin"
        return value != "0"

    def _set_no_present(self, enabled):
        """Skip the swapchain present while the window is hidden.

        A hidden fast record never shows its frames; presenting them is pure
        cost (MoltenVK measured 6-9 ms/frame on the M4, 0.5-5 ms on X11).  The
        native side acquires one swapchain image and reuses it, so readback and
        VT capture still see every frame.  ``RTM_NO_PRESENT=0`` opts out.
        """
        fn = getattr(self.dll, "Vulkan_SetNoPresent", None)
        if fn is None:
            return False
        fn.restype = None
        fn.argtypes = [ctypes.c_int]
        fn(1 if enabled else 0)
        return True

    def _set_unpaced(self, unpaced):
        """Let (or stop) the window present without waiting for the display.

        Called with True while a record is running and for any hidden window: a
        record must never be capped by the refresh rate (measured: an *empty*
        scene spent 6.9 ms of an 8.3 ms frame waiting on the display).  A visible
        window goes back to vsync so live playback stays tear-free and paced.
        """
        unpaced_fn = getattr(self.dll, "Vulkan_SetUnpaced", None)
        if unpaced_fn is not None:
            unpaced_fn.restype = None
            unpaced_fn.argtypes = [ctypes.c_int]
            unpaced_fn(1 if unpaced else 0)

    def set_visible(self, visible=True):
        """Show or hide the window after it was created.

        Used to build a window hidden (offline frame export / fast record) and
        only reveal it when a human is meant to watch (FrameServer.show_frame).
        """
        visible = bool(visible)
        fn = getattr(self.dll, 'Vulkan_SetWindowVisible', None)
        if fn is not None:
            fn(1 if visible else 0)
        elif sys.platform == "win32":
            # Older DLL without the export: hide/show by window title.
            user32 = ctypes.windll.user32
            hwnd = user32.FindWindowW(None, "Real Time Manim")
            if hwnd:
                user32.ShowWindow(hwnd, 5 if visible else 0)  # SW_SHOW / SW_HIDE
        self.hidden = not visible
        # A hidden window has nothing to pace for, a visible one does.
        self._set_unpaced(not visible)

    def __enter__(self):
        """``with MLWindow(...) as win:`` -- close on leaving the block."""
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def close(self):
        if getattr(self, '_closed', False):
            return                    # idempotent: second close is a no-op
        if getattr(self, '_defer_close', False):
            return                    # keep the window alive for on-demand frames

        failure = None
        try:
            # Stop a live recorder first: its thread reads the swapchain and
            # writes to ffmpeg, so Vulkan must not be shut down underneath it.
            if getattr(self, '_recording', False):
                self.stop_record()
            # A manual enable_fast_record() has the same ordering rule.  The
            # helper path already finished before close(), so this is a no-op.
            if getattr(self, '_fast_record', False):
                self._finish_fast_record()
        except Exception as exc:      # noqa: BLE001 - re-raised after cleanup
            failure = exc
        finally:
            self._unregister()
            try:
                self.dll.Vulkan_Shutdown()
            finally:
                self._closed = True
            # The published camera dies with its window.  `sync` republishes
            # it per frame, but a pure-Python probe that runs after the scene
            # is done (or another window's first frame) would otherwise still
            # project through a closed window's viewport -- a rotated or
            # zoomed frame silently transposing screen mapping for everything
            # that funnels through `manim_to_screen`.
            try:
                from real_time_manim.camera_state import set_viewport
                set_viewport(None)
            except Exception:              # pragma: no cover - bookkeeping
                pass
            # Same rule for the frame size: the window owned this aspect, so
            # leaving config.frame_width behind would give every later
            # pure-Python probe (or the next window's first frame) the wrong
            # scale.  No GPU work, safe even when shutdown raised above.
            try:
                from real_time_manim.output_format import restore_frame_config
                restore_frame_config(getattr(self, '_previous_frame_config', None))
            except Exception:              # pragma: no cover - bookkeeping
                pass
        if failure is not None:
            raise failure

    def _unregister(self):
        """Drop this window from the class registry.

        Every constructed MLWindow registers itself there; without this a process
        that opens many windows (batch runs, harnesses) keeps them all alive.
        Pure bookkeeping -- safe to call in any state, no GPU involved.
        """
        reg = type(self)._registry
        while self in reg:
            reg.remove(self)

    def _capture_screenshot_to_pipe(self):
        """Copy the frame the recorder just drew into ffmpeg's stdin.

        Three routes, all ending in tightly packed rows at ``self._fast_w``:

        * ``SaveScreenshotSlotBGRA`` (newest DLL): one frame behind, so the GPU
          fence wait disappears -- see :meth:`_fast_capture_via_slots`.
        * ``SaveScreenshotRawBGRA`` (newer DLL): the raw framebuffer, one memcpy
          right after the draw, piped verbatim as ``bgra``.
        * ``SaveScreenshot`` (fallback): a BMP on disk, read back and de-padded
          into ``bgr24``.

        Returns the bytes handed to ffmpeg (``None`` when nothing was written,
        e.g. the slot route still had a frame in flight).  Callers that only
        need the side effect may keep ignoring it; the frozen-wait repeat uses
        :meth:`_read_frame_bytes` instead, because a parked slot would make the
        next play encode the same frame twice.
        """
        if getattr(self, '_fast_slot_bgra', None) is not None:
            return self._fast_capture_via_slots()
        if self._fast_raw_bgra is not None:
            return self._capture_raw_bgra_to_pipe()
        return self._capture_bmp_to_pipe()

    @staticmethod
    def _vt_enabled():
        """VideoToolbox is the macOS default; ``RTM_MAC_VT=0`` opts out.

        It was opt-in while the recorder was being verified.  Round 3 on an M4
        (tag ``mac-vt-r3-verified``) measured text 10 / static 8 ms/frame
        against CE's 10 / 8, the decoded framemd5 is deterministic, and every
        failure path (a build without ``Vulkan_VTStart``, no hardware encoder)
        returns False and falls back to the x264 pipe -- so the media engine is
        the better default.  ``RTM_MAC_VT=0`` forces the pipe; any other value
        (or none) leaves it on.
        """
        if sys.platform != "darwin":
            return False
        return (os.environ.get("RTM_MAC_VT") or "").strip() != "0"

    def _start_vt_record(self, w, h, fps, hidden=True):
        """Try the macOS zero-copy recorder; return False to use the pipe.

        The macOS default (``RTM_MAC_VT=0`` opts out): the frame is blitted on
        the GPU into an AVAssetWriter pixel buffer and encoded by the media
        engine, so no 1080p readback and no ffmpeg pipe.  Every failure path
        returns False and the caller falls through to the x264 pipe.

        ``hidden`` gates the no-present shortcut exactly like the pipe path: a
        window the user is watching must keep presenting every frame.
        """
        if not self._vt_enabled():
            return False
        vt_start = getattr(self.dll, "Vulkan_VTStart", None)
        if vt_start is None:
            print("[FastRecord] this build has no Vulkan_VTStart; using the "
                  "x264 pipe (set RTM_MAC_VT=0 to silence this)")
            return False
        vt_start.restype = ctypes.c_int
        vt_start.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int,
                             ctypes.c_int, ctypes.c_int]
        # AVAssetWriter refuses to start on an existing file ("Cannot Save",
        # -11823) and `overwrite=True` only skips fast_record_scene's own
        # guard -- the pipe relies on `ffmpeg -y` for this.
        try:
            os.unlink(self._fast_record_path)
        except FileNotFoundError:
            pass
        bitrate = int(os.environ.get("RTM_VT_BITRATE", "12000000"))
        if not vt_start(os.fsencode(self._fast_record_path), w, h, fps, bitrate):
            print("[FastRecord] VideoToolbox unavailable; using the x264 pipe")
            return False
        self._vt_mode = True
        self._vt_has_frame = False
        self._fast_record_pipe_mode = False
        self._set_unpaced(True)
        if self._no_present_enabled(hidden):
            self._set_no_present(True)
        print(f"[FastRecord] VideoToolbox: {w}x{h} @ {fps} fps -> "
              f"{self._fast_record_path}")
        return True

    def _capture_fast_frame(self):
        """Capture one frame through whichever fast-record path is active."""
        if getattr(self, "_vt_mode", False):
            vt_capture = getattr(self.dll, "Vulkan_VTCapture", None)
            if vt_capture is None:
                raise RuntimeError("Vulkan_VTCapture is missing from this build")
            vt_capture.restype = ctypes.c_int
            vt_capture.argtypes = [ctypes.c_int]
            if not vt_capture(int(self._fast_record_frame_idx)):
                raise RuntimeError(
                    "VideoToolbox capture failed at frame %d"
                    % self._fast_record_frame_idx)
            self._vt_has_frame = True
            return None
        return self._capture_screenshot_to_pipe()

    def _vt_repeat(self):
        """Append the last captured frame again (a frozen wait cannot change).

        The pipe path repeats `frozen_bytes`; VT used to re-render and capture
        every frame of a frozen hold (measured 10.2 vs 3.9 ms/frame).
        """
        repeat = getattr(self.dll, "Vulkan_VTRepeat", None)
        if repeat is None:
            raise RuntimeError("Vulkan_VTRepeat is missing from this build")
        repeat.restype = ctypes.c_int
        repeat.argtypes = [ctypes.c_int]
        if not repeat(int(self._fast_record_frame_idx)):
            raise RuntimeError(
                "VideoToolbox repeat failed at frame %d"
                % self._fast_record_frame_idx)

    def _finish_vt_record(self):
        """Close the AVAssetWriter file and restore the live window state."""
        self._vt_mode = False
        self._vt_has_frame = False
        failure = None
        try:
            finish = getattr(self.dll, "Vulkan_VTFinish", None)
            if finish is None or not finish():
                failure = "VideoToolbox did not finish the file"
        except Exception as exc:                 # noqa: BLE001 - reported below
            failure = str(exc) or type(exc).__name__
        self._fast_record = False
        self._restore_capture_drawable()
        self._set_no_present(False)
        self._set_unpaced(bool(getattr(self, "hidden", True)))
        if failure:
            raise RuntimeError("fast record failed for %r: %s"
                               % (self._fast_record_path, failure))
        sz = os.path.getsize(self._fast_record_path) / 1024
        print(f"[FastRecord] Saved: {self._fast_record_path} "
              f"({self._fast_record_frame_idx} frames, {sz:.0f} KB)")

    def _pipe_write(self, data, proc=None, path=None, log=None):
        """Write raw pixels to ffmpeg, translating a dead encoder pipe.

        ``Popen(stderr=DEVNULL)`` used to make a bad destination ("out", a
        directory, a read-only folder) look like an unrelated ``BrokenPipeError``
        on the first frame.  The encoder's stderr is now captured and attached
        to a message that says what actually went wrong.

        ``proc`` / ``path`` / ``log`` default to the fast-record encoder; the
        live recorder passes its own so both paths share the same diagnosis.
        Only the fast-record pipe is ever handed to the background writer: the
        live recorder keeps its own synchronous stream.
        """
        own_pipe = proc is None and path is None and log is None
        writer = getattr(self, '_fast_pipe_writer', None)
        if own_pipe and writer is not None:
            writer.write(data)
            return
        if proc is None:
            proc = self._ffmpeg
        if path is None:
            path = self._fast_record_path
        if log is None:
            log = getattr(self, "_ffmpeg_log", None)
        started = time.perf_counter() if own_pipe else 0.0
        try:
            proc.stdin.write(data)
        except (BrokenPipeError, ValueError) as exc:
            detail = read_capture(log)
            raise RuntimeError(
                "ffmpeg stopped reading frames for %r (%s). The destination "
                "must be a writable file whose extension names a video "
                "container (e.g. .mp4).%s"
                % (path, exc,
                   (" ffmpeg said: " + detail) if detail else "")
            ) from exc
        if own_pipe:
            self._fast_frames_written = getattr(self, "_fast_frames_written", 0) + 1
            self._note_fast_pipe_write(time.perf_counter() - started)

    def _note_fast_pipe_write(self, seconds):
        """Switch to the threaded writer once the pipe is encode-bound.

        A write that returns quickly means ffmpeg drained it while we were
        rendering, so serializing the two costs nothing and a thread would only
        add a copy.  A sustained multi-millisecond write means the frame loop is
        waiting for x264; from there on the writer thread overlaps them.
        """
        if (getattr(self, '_fast_pipe_writer', None) is not None
                or not getattr(self, '_fast_record_pipe_mode', False)):
            return
        n = getattr(self, '_fast_pipe_write_n', 0) + 1
        self._fast_pipe_write_n = n
        avg = getattr(self, '_fast_pipe_write_avg', 0.0)
        self._fast_pipe_write_avg = (
            seconds if n == 1 else avg * 0.8 + seconds * 0.2)
        if n >= _PIPE_ASYNC_MIN_FRAMES and avg > _PIPE_ASYNC_AVG_SECONDS:
            self._start_fast_pipe_writer()

    def _start_fast_pipe_writer(self):
        if (getattr(self, '_fast_pipe_writer', None) is not None
                or not getattr(self, '_fast_record_pipe_mode', False)):
            return
        proc = getattr(self, '_ffmpeg', None)
        if proc is None:
            return
        self._fast_pipe_writer = _AsyncPipeWriter(
            lambda data: self._pipe_write(
                data, proc=proc, path=self._fast_record_path,
                log=getattr(self, '_ffmpeg_log', None)))

    def _fast_capture_via_slots(self):
        """Queue this frame and write out the previous one.

        Reading a frame right after drawing it blocks the CPU on the GPU fence
        (measured ~2 ms of an ~8 ms 1080p frame).  Doing the *next* frame's work
        first -- evaluate, upload, submit -- leaves the GPU that long to finish,
        so by the time the slot is read the wait is over.  The staging ring
        carries at least two slots (the depth is derived from the surface size
        at init: 8 at 1080p, 2..8 at higher sizes -- see
        native/readback_common.c) precisely so the newer frame's copy cannot
        land on pixels nobody has read yet.
        """
        if not self._align_fast_capture_size():
            return None
        prev = self._fast_slot_pending
        wrote = None
        if prev is not None:
            wrote = self._fast_write_slot(prev)
        slot = getattr(self, '_readback_slot', None)
        self._fast_slot_pending = slot if (slot is not None and slot >= 0) else None
        # A memoryview into the shared readback buffer: callers that keep it
        # must copy it before the next capture reuses the buffer.
        return wrote

    def _fast_write_slot(self, slot):
        """Encode one buffered frame from the readback ring (see the DLL)."""
        w, h = self._fast_w, self._fast_h
        need = w * h * 4
        buf = self._fast_raw_buf
        if buf is None or len(buf) < need:
            buf = (ctypes.c_ubyte * need)()
            self._fast_raw_buf = buf
        out_size = ctypes.c_int(need)
        if not self._fast_slot_bgra(slot, buf, need, ctypes.byref(out_size)):
            # That slot holds no completed copy: the frame that would have
            # serviced it was skipped (resize / window gone).  Dropping it keeps
            # the stream's rows consistent with -video_size.
            return None
        if out_size.value != need:
            return None
        data = memoryview(buf)[:need]
        self._pipe_write(data)
        # Borrowed view into `_fast_raw_buf`; the frozen-wait path copies it.
        return data

    def _fast_drain_slot(self):
        """Write the last buffered frame (nothing follows it to hide behind)."""
        prev = getattr(self, '_fast_slot_pending', None)
        if prev is not None:
            self._fast_write_slot(prev)
            self._fast_slot_pending = None

    def _read_raw_bgra_bytes(self):
        """Copy the raw framebuffer into ``_fast_raw_buf`` (no pipe write).

        Returns a borrowed ``memoryview`` (the buffer is reused next frame) or
        ``None`` when no frame is available.
        """
        w, h = self._fast_w, self._fast_h
        need = w * h * 4
        buf = getattr(self, '_fast_raw_buf', None)
        if buf is None or len(buf) < need:
            buf = (ctypes.c_ubyte * need)()
            self._fast_raw_buf = buf
        out_size = ctypes.c_int(need)
        if not self._fast_raw_bgra(buf, need, ctypes.byref(out_size)):
            return None                 # no frame present yet (or size changed)
        # A window resized mid-record would change the row layout under ffmpeg's
        # fixed -video_size: drop the frame instead of shearing the rest.
        if out_size.value != need:
            return None
        return memoryview(buf)[:need]

    def _read_frame_bytes(self):
        """Capture the frame the recorder just drew, without piping it.

        Used by the frozen-wait path, which encodes the same picture for every
        frame of the hold.  It bypasses the readback-slot ring on purpose: a
        parked slot would be flushed again by the next play, duplicating a
        frame and shifting the rest of the video by one.
        """
        if self._fast_raw_bgra is not None:
            data = self._read_raw_bgra_bytes()
            return None if data is None else bytes(data)
        return self._read_bmp_bytes()

    def _capture_raw_bgra_to_pipe(self):
        if not self._align_fast_capture_size():
            return None
        data = self._read_raw_bgra_bytes()
        if data is None:
            return None
        self._pipe_write(data)
        # Borrowed view into `_fast_raw_buf`; the frozen-wait path copies it.
        return data

    def _read_bmp_bytes(self):
        """SaveScreenshot → parse BMP → tightly packed BGR rows (no pipe write).

        BMP rows are padded to a 4-byte boundary ((w*3 + 3) & ~3 == 2564 bytes
        at 854 px wide), but ffmpeg's ``bgr24`` with ``-video_size w x h`` expects
        tightly packed rows.  Piping the payload verbatim therefore lands every
        row 2 bytes late, which shears the picture horizontally by ~0.67 px per
        row -- a vertical line comes out as a diagonal.  The padding has to be
        stripped here (this is what _fast_row_padded exists for).
        """
        tmp = self._fast_tmp_bmp
        self.dll.SaveScreenshot(tmp.encode('utf-8'))
        with open(tmp, 'rb') as f:
            f.seek(54)
            data = f.read()

        row_size = self._fast_row_size                 # w * 3, what ffmpeg wants
        padded = self._fast_row_padded                 # what the BMP carries

        # ffmpeg's -video_size is fixed for the whole stream, so a BMP whose
        # size changed under us (the window was resized mid-record) cannot be
        # fed in: every following row would land at the wrong offset and shear
        # the picture for the rest of the video.  Drop the frame instead.
        # The dimensions live in the 54-byte header we seeked past, so re-read
        # it rather than trusting a cached value.
        with open(tmp, 'rb') as f:
            hdr = f.read(54)
        bmp_w = int.from_bytes(hdr[18:22], 'little', signed=True)
        bmp_h = abs(int.from_bytes(hdr[22:26], 'little', signed=True))
        if bmp_w != self._fast_w or bmp_h != self._fast_h:
            return None
        if padded == row_size:
            return data

        height = self._fast_h
        try:
            import numpy as np
            rows = np.frombuffer(data, dtype=np.uint8, count=padded * height)
            return rows.reshape(height, padded)[:, :row_size].tobytes()
        except Exception:                              # numpy unavailable
            out = bytearray(row_size * height)
            for y in range(height):
                src = y * padded
                out[y * row_size:(y + 1) * row_size] = data[src:src + row_size]
            return bytes(out)

    def _capture_bmp_to_pipe(self):
        """SaveScreenshot → parse BMP → pipe tightly packed BGR to ffmpeg."""
        if not self._align_fast_capture_size():
            return None
        packed = self._read_bmp_bytes()
        if packed is None:
            return None
        self._pipe_write(packed)
        return packed

    def _finish_fast_record(self):
        """Finish recording: close the ffmpeg pipe or report the BMP count.

        A failed encode is raised, not printed: ``fast_record_scene`` used to
        report success (``files: []``) after swallowing the error here.
        """
        if not self._fast_record:
            return
        if getattr(self, "_vt_mode", False):
            self._finish_vt_record()
            return
        failure = None
        try:
            if getattr(self, '_fast_record_count_only', False):
                print(f"[FastRecord] Count: {self._fast_record_frame_idx} frames")
            elif getattr(self, '_fast_record_pipe_mode', False):
                try:
                    self._fast_drain_slot()      # the frame nobody follows
                    writer = getattr(self, '_fast_pipe_writer', None)
                    self._fast_pipe_writer = None
                    if writer is not None:
                        writer.close()           # join before closing stdin
                    self._ffmpeg.stdin.close()
                    code = self._ffmpeg.wait()
                    if code:
                        failure = "ffmpeg exited with status %d" % code
                except (BrokenPipeError, ValueError) as exc:
                    failure = "the encoder pipe closed early (%s)" % exc
                except Exception as exc:          # noqa: BLE001 - reported below
                    failure = str(exc) or type(exc).__name__
                try:
                    os.unlink(self._fast_tmp_bmp)
                except OSError:
                    pass
                if failure is None:
                    sz = os.path.getsize(self._fast_record_path) / 1024
                    print(f"[FastRecord] Saved: {self._fast_record_path} "
                          f"({self._fast_record_frame_idx} frames, {sz:.0f} KB)")
            else:
                bmps = [f for f in os.listdir(self._fast_record_path)
                        if f.endswith('.bmp')]
                if not bmps:
                    failure = ("BMP segment mode wrote no frames to %r"
                               % self._fast_record_path)
                else:
                    first = os.path.join(self._fast_record_path, sorted(bmps)[0])
                    try:
                        w, h = bmp_extent(first)
                    except (OSError, ValueError) as exc:
                        failure = "cannot read the first BMP frame: %s" % exc
                    else:
                        expected = (getattr(self, "output_w", self.win_w),
                                    getattr(self, "output_h", self.win_h))
                        if (w, h) != expected:
                            failure = (
                                "BMP segment mode wrote %dx%d frames, expected "
                                "%dx%d" % (w, h, expected[0], expected[1]))
                        else:
                            print(f"[FastRecord] BMP: {len(bmps)} frames in "
                                  f"{self._fast_record_path}")
        finally:
            self._fast_record = False
            # A failed play can leave the writer thread running; join it before
            # the window (and the encoder's stdin) are torn down.
            writer = getattr(self, '_fast_pipe_writer', None)
            self._fast_pipe_writer = None
            if writer is not None:
                try:
                    writer.close()
                except Exception:          # noqa: BLE001 - failure reported above
                    pass
            # Undo the recording-size pin before the window goes back to live
            # playback (a visible window returns to its Retina backing scale).
            self._restore_capture_drawable()
            # Back to what the window's visibility wants: hidden stays unpaced,
            # a window someone is watching goes back to vsync.
            self._set_no_present(False)
            self._set_unpaced(bool(getattr(self, 'hidden', True)))
            log = getattr(self, "_ffmpeg_log", None)
            detail = read_capture(log)
            if log is not None:
                try:
                    log.close()
                except OSError:
                    pass
                self._ffmpeg_log = None
            self._ffmpeg_error = detail
        if failure:
            detail = getattr(self, "_ffmpeg_error", "")
            raise RuntimeError(
                "fast record failed for %r: %s.%s"
                % (self._fast_record_path, failure,
                   (" ffmpeg said: " + detail) if detail else "")
            )

    def _capture_extent(self):
        """The drawable size the readback will hand back, or ``(win_w, win_h)``.

        The window manager has the last word on a visible window, so the size
        the renderer draws into is not necessarily the size the caller asked
        for.  Asking the native side (rather than trusting ``win_w/win_h``) is
        what lets :meth:`enable_fast_record` record at the real size and scale
        it back to the requested one.
        """
        fn = getattr(self.dll, "Vulkan_GetReadbackSize", None)
        if fn is None:
            return int(self.win_w), int(self.win_h)
        fn.restype = ctypes.c_int
        fn.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
        w = ctypes.c_int(0)
        h = ctypes.c_int(0)
        if fn(ctypes.byref(w), ctypes.byref(h)) and w.value > 0 and h.value > 0:
            return int(w.value), int(h.value)
        return int(self.win_w), int(self.win_h)

    def _pin_capture_drawable(self):
        """Render the visible window at exactly the requested output size.

        macOS clamps an oversized window to the screen and backs it with a 2x
        layer, so a requested 1920x1080 window produces a 3420x1924 framebuffer
        on a 1710x962-point screen.  Capturing that means reading back and
        downscaling 6.6 MP per frame, which is both slower than real-time and a
        round trip away from the video the caller asked for.  The native export
        pins the layer's drawable to the output size (the compositor scales the
        1080p image up to the Retina backing store) and rebuilds the swapchain
        *now*, so frame 0 is already the right size.

        A hidden window is already exactly the requested size at 1x; a DLL
        without the export keeps the old capture-then-scale behaviour.
        """
        self._capture_drawable_pinned = False
        fn = getattr(self.dll, "Vulkan_SetDrawableSize", None)
        if fn is None or getattr(self, "hidden", False):
            return
        # The requested output, not the WM's current tile size (see
        # `output_w/h` in CoreMixin.__init__).
        target_w = getattr(self, "output_w", self.win_w)
        target_h = getattr(self, "output_h", self.win_h)
        fn.restype = ctypes.c_int
        fn.argtypes = [ctypes.c_int, ctypes.c_int]
        self._capture_drawable_pinned = bool(fn(target_w, target_h))
        if self._capture_drawable_pinned:
            # The rebuild is synchronous: the swapchain (and every following
            # tick) is exactly this size, even if the window had been shown at
            # its native Retina size before this call.
            self.win_w = target_w
            self.win_h = target_h

    def _restore_capture_drawable(self):
        """Undo `_pin_capture_drawable` (next tick returns to Retina/1x)."""
        if not getattr(self, "_capture_drawable_pinned", False):
            return
        self._capture_drawable_pinned = False
        fn = getattr(self.dll, "Vulkan_SetDrawableSize", None)
        if fn is not None:
            fn.restype = ctypes.c_int
            fn.argtypes = [ctypes.c_int, ctypes.c_int]
            fn(0, 0)

    def _encoder_kwargs(self):
        """The codec settings stored by ``enable_fast_record``/``start_record``."""
        return dict(getattr(self, "_encoder_options", None) or {})

    def start_record(self, path="output.mp4", fps=None, *,
                     encoder=None, crf=None, preset=None, bitrate=None,
                     threads=None, vaapi_device=None):
        if self._recording:
            return
        self._encoder_options = {
            "encoder": encoder, "crf": crf, "preset": preset,
            "bitrate": bitrate, "threads": threads,
            "vaapi_device": vaapi_device,
        }
        self._record_path = os.path.abspath(path)
        check_pipe_destination(self._record_path)
        require_ffmpeg("ffmpeg", "record %r" % self._record_path)
        if fps is None:
            fps = getattr(self, "fps", DEFAULT_FPS)
        _w, _h, fps, _warnings = check_format(
            getattr(self, "output_w", self.win_w),
            getattr(self, "output_h", self.win_h), fps)
        if fps != getattr(self, "fps", DEFAULT_FPS):
            notice = fps_warning(fps)
            if notice:
                print(notice)
        self._record_fps = fps
        self._record_frame_idx = 0
        self._record_dropped = 0
        self._record_start_time = time.time()
        self._recording = True
        # Pin the live drawable to RTM's one output size while recording (see
        # `_pin_capture_drawable`).  This is what keeps the capture real-time:
        # the on-screen window is screen-clamped and Retina-backed, so without
        # it every frame is 3420x1924 and has to be downscaled by ffmpeg.
        self._pin_capture_drawable()
        # Frame-exact live capture (see `_capture_frame`): the render thread
        # reads the framebuffer it just drew and pipes it straight to ffmpeg.
        # The old background BMP worker polls the framebuffer on its own clock,
        # so a 1.5 s play at 60 fps produced ~85 frames and ffmpeg padded the
        # gap by repeating frames -- the video ran 1.65 s instead of 1.50 s.
        self._record_raw_bgra = None
        self._record_ffmpeg = None
        self._record_ffmpeg_log = None
        self._record_ffmpeg_error = ""
        self._record_raw_buf = None
        self._record_capture_size = None
        self._record_free = None
        self._record_pending = None
        self._record_writer = None
        self._record_write_error = None
        raw = getattr(self.dll, "SaveScreenshotRawBGRA", None)
        if raw is not None:
            raw.restype = ctypes.c_int
            raw.argtypes = [
                ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int,
                ctypes.POINTER(ctypes.c_int)]
            self._record_raw_bgra = raw
            print(f"[Record] Recording to {self._record_path} at {fps} fps")
            return
        # Fallback for a DLL without the raw readback export: the old
        # wall-clock BMP worker, encoded on stop.
        self._record_dir = tempfile.mkdtemp(prefix="manim_record_")
        self._record_stop_event = threading.Event()
        self._record_thread = threading.Thread(target=self._record_worker, daemon=True)
        self._record_thread.start()
        print(f"[Record] Recording to {self._record_path} at {fps} fps")

    def _start_record_pipe(self, w, h):
        """Start the live ffmpeg encoder once the captured size is known.

        A visible macOS window is screen-clamped and Retina-backed, so its
        framebuffer is not the requested output size (on a 1920x1080-point
        window at 2x it is 3420x1924).  The encoder scales the live capture
        back to the window's own format; the fast-record path already runs at
        exactly that size and needs no resize.

        The encoder write runs on its own thread over a small ring of reusable
        pixel buffers.  Writing 26 MB per frame straight into ffmpeg's stdin
        cost ~8 ms of a 16.7 ms frame on the render thread, which pushed a
        1.5 s scene to 1.9 s (the frames were right, but playback was not
        real-time).  The ring is bounded, so the render thread blocks only when
        the encoder is genuinely behind -- never silently drops a frame.
        """
        # The output is the requested size, not the (possibly resized/Retina)
        # drawable this capture came from.
        target_w = getattr(self, "output_w", self.win_w)
        target_h = getattr(self, "output_h", self.win_h)
        video_filter = None
        if (w, h) != (target_w, target_h):
            video_filter = (f"scale={target_w}:{target_h}:flags=lanczos,"
                            f"setsar=1")
        cmd = fast_pipe_ffmpeg_args(w, h, self._record_fps, "bgra",
                                    self._record_path,
                                    video_filter=video_filter,
                                    **self._encoder_kwargs())
        self._record_ffmpeg_log = capture()
        try:
            self._record_ffmpeg = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stderr=self._record_ffmpeg_log)
        except FileNotFoundError:
            self._record_ffmpeg_log.close()
            self._record_ffmpeg_log = None
            raise
        self._record_capture_size = (w, h)
        need = w * h * 4
        # Three slots: the frame being written, the one just captured, and one
        # the render thread can fill while the encoder drains.  Any more would
        # just add ~26 MB per slot without buying headroom (the encoder is
        # ~2x faster than 60 fps).
        self._record_free = queue.Queue()
        for _ in range(3):
            self._record_free.put((ctypes.c_ubyte * need)())
        self._record_pending = queue.Queue()
        self._record_write_error = None
        self._record_writer = threading.Thread(
            target=self._record_writer_loop, daemon=True)
        self._record_writer.start()

    def _record_writer_loop(self):
        """Drain captured frames into ffmpeg's stdin, off the render thread."""
        while True:
            item = self._record_pending.get()
            if item is None:
                return
            buf, need = item
            if self._record_write_error is None:
                try:
                    self._pipe_write(memoryview(buf)[:need],
                                     proc=self._record_ffmpeg,
                                     path=self._record_path,
                                     log=self._record_ffmpeg_log)
                except Exception as exc:      # noqa: BLE001 - raised on stop
                    self._record_write_error = exc
            # Always hand the slot back: the render thread may be waiting on
            # it, and an encoder failure must not deadlock the scene.
            self._record_free.put(buf)

    def _record_worker(self):
        # Fallback live capture for a DLL without SaveScreenshotRawBGRA: write
        # one BMP per polled frame, encoded on stop.  This is a wall-clock
        # sampler, not frame-exact -- the raw path in `_capture_frame` is the
        # one `record_scene` uses on a current DLL.
        #
        # Captures the Vulkan framebuffer directly via SaveScreenshot (real
        # readback), NOT the composited screen. This is immune to window
        # occlusion/scaling that would corrupt a screen-based capture.
        # On macOS SaveScreenshot is two-phase (arm → next frame copies),
        # so only advance the frame index when a BMP was actually written —
        # gaps in the file sequence would otherwise truncate ffmpeg's input.
        interval = 1.0 / self._record_fps
        next_slot = time.time()
        while not self._record_stop_event.is_set():
            try:
                path = os.path.join(self._record_dir, f"frame_{self._record_frame_idx:06d}.bmp")
                if self.screenshot(path):
                    self._record_frame_idx += 1
                    # pace writes at the nominal fps; poll aggressively
                    # between the arm and read phases (two-phase readback)
                    next_slot += interval
                    wait = next_slot - time.time()
                    if wait > 0:
                        self._record_stop_event.wait(wait)
                    continue
            except Exception:
                pass
            # arm cycle: retry shortly — each capture needs one arm + one read
            self._record_stop_event.wait(0.004)
        self._record_thread = None

    def stop_record(self):
        if not self._recording:
            return
        self._recording = False
        self._restore_capture_drawable()
        if getattr(self, "_record_raw_bgra", None) is not None:
            self._finish_live_pipe()
            return
        self._record_stop_event.set()
        if self._record_thread:
            self._record_thread.join(timeout=2.0)
            self._record_thread = None
        frame_dir = self._record_dir
        output = self._record_path
        total = self._record_frame_idx
        duration = time.time() - getattr(self, '_record_start_time', time.time())
        # Use actual capture fps as input framerate so video duration
        # matches wall-clock scene time — avoids speed-up from slow GDI.
        fps = max(total / duration, 1.0) if duration > 0 else float(self._record_fps)
        print(f"[Record] Captured {total} frames in {duration:.1f}s "
              f"({fps:.1f} fps), encoding to {output} ...")
        if total == 0:
            print("[Record] No frames captured, aborting.")
            if os.path.isdir(frame_dir):
                shutil.rmtree(frame_dir, ignore_errors=True)
            return

        # A visible macOS window is screen-clamped and Retina-backed, so its
        # framebuffer is not the requested size (on a 1920x1080-point window at
        # 2x it is 3420x1924); a tiling WM may also resize the window after it
        # opens.  Scale the live capture back to the requested format instead of
        # leaking the desktop's backing/tile size into the MP4.
        target_w = getattr(self, "output_w", self.win_w)
        target_h = getattr(self, "output_h", self.win_h)
        captured_w = captured_h = 0
        try:
            first = sorted(f for f in os.listdir(frame_dir)
                           if f.endswith(".bmp"))[0]
            captured_w, captured_h = bmp_extent(os.path.join(frame_dir, first))
        except (OSError, IndexError, ValueError):
            pass
        if (captured_w, captured_h) == (target_w, target_h):
            video_filter = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
        else:
            video_filter = (f"scale={target_w}:{target_h}:flags=lanczos,"
                            f"setsar=1")

        pattern = os.path.join(frame_dir, "frame_%06d.bmp")
        # Same codec settings as the piped paths (see `encoder_pipeline`), so
        # `fast_record_scene(..., encoder=...)` / `record_scene(...,
        # encoder=...)` behave the same on a DLL that only has BMP readback.
        options = {k: v for k, v in self._encoder_kwargs().items()
                   if k != "threads"}
        before_input, filter_tail, codec_args, software_frames = (
            encoder_pipeline(**options))
        if filter_tail:
            video_filter = video_filter.rstrip(",") + "," + filter_tail
        cmd = ["ffmpeg", "-y"] + before_input + [
            "-framerate", str(fps),
            "-i", pattern,
            "-r", str(self._record_fps),
        ]
        if software_frames:
            cmd += ["-pix_fmt", "yuv420p"]
        cmd += ["-vf", video_filter]
        cmd += codec_args
        threads = self._encoder_kwargs().get("threads")
        if threads is not None:
            cmd += ["-threads", str(int(threads))]
        cmd.append(output)
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            print(f"[Record] Saved: {output}")
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                "ffmpeg is required to encode %r but was not found on PATH. "
                "Install it and re-run. The captured frames are in: %s"
                % (output, frame_dir)
            ) from exc
        except subprocess.CalledProcessError as e:
            print(f"[Record] ffmpeg failed: {e.stderr.decode(errors='replace')}")
            print(f"[Record] Frames are in: {frame_dir}")
            return
        if os.path.isdir(frame_dir):
            shutil.rmtree(frame_dir, ignore_errors=True)


    def _finish_live_pipe(self):
        """Close the live encoder and report what it wrote.

        The live pipe encodes while the scene runs, so unlike the BMP fallback
        there is no post-pass to hide behind: an encoder failure has to be
        raised here or ``record_scene`` returns success for a truncated file.
        """
        output = self._record_path
        total = self._record_frame_idx
        dropped = getattr(self, "_record_dropped", 0)
        duration = time.time() - getattr(self, "_record_start_time", time.time())
        print(f"[Record] Captured {total} frames in {duration:.1f}s, saving at "
              f"{self._record_fps} fps to {output} ...")
        proc = getattr(self, "_record_ffmpeg", None)
        log = getattr(self, "_record_ffmpeg_log", None)
        failure = None
        writer = getattr(self, "_record_writer", None)
        if writer is not None:
            self._record_pending.put(None)
            writer.join(timeout=15.0)
            if writer.is_alive():
                failure = "the encoder writer did not finish"
                if proc is not None:
                    try:
                        proc.kill()
                    except OSError:
                        pass
            self._record_writer = None
        write_error = getattr(self, "_record_write_error", None)
        if failure is None and write_error is not None:
            failure = str(write_error) or type(write_error).__name__
        if proc is not None:
            try:
                proc.stdin.close()
                code = proc.wait()
                if code:
                    failure = failure or ("ffmpeg exited with status %d" % code)
            except (BrokenPipeError, ValueError) as exc:
                failure = failure or ("the encoder pipe closed early (%s)" % exc)
            except Exception as exc:          # noqa: BLE001 - reported below
                failure = failure or (str(exc) or type(exc).__name__)
        elif failure is None:
            failure = "no frames were captured"
        detail = read_capture(log)
        if log is not None:
            try:
                log.close()
            except OSError:
                pass
        self._record_ffmpeg = None
        self._record_ffmpeg_log = None
        self._record_ffmpeg_error = detail
        if failure:
            raise RuntimeError(
                "live record failed for %r: %s.%s"
                % (output, failure,
                   (" ffmpeg said: " + detail) if detail else "")
            )
        if dropped:
            print(f"[Record] Dropped {dropped} frame(s) that could not be read "
                  f"back (resized or closed mid-record).")
        print(f"[Record] Saved: {output}")

    def _capture_frame(self):
        """Capture the frame the render loop just presented (live record).

        Runs on the render thread immediately after ``tick()``, once per
        rendered frame, so the recording is frame-exact: a 1.0 s ``play`` at
        60 fps contributes exactly 60 frames, whether or not the machine keeps
        up.  The previous background worker polled ``SaveScreenshot`` on its
        own clock and wrote a BMP per frame; at Retina size that cost more than
        a 16.7 ms frame, so ~15% of frames were never captured and ffmpeg
        padded the gaps by repeating neighbours (1.65 s of video for a 1.50 s
        scene).  Raw readback into a recycled buffer removes both the disk
        round-trip and the sampling error; the encoder write is handed to
        ``_record_writer_loop`` so it does not eat the frame budget.

        Falls back to a no-op when the DLL has no ``SaveScreenshotRawBGRA``:
        ``start_record`` then runs the BMP worker instead.
        """
        if not getattr(self, "_recording", False):
            return
        raw = getattr(self, "_record_raw_bgra", None)
        if raw is None:
            return                    # the background BMP worker owns capture
        w, h = int(self.win_w), int(self.win_h)
        if w <= 0 or h <= 0:
            return
        if self._record_ffmpeg is None:
            self._start_record_pipe(w, h)
        elif (w, h) != self._record_capture_size:
            # A resize changes the row layout under ffmpeg's fixed
            # -video_size: drop the frame instead of shearing the rest.
            self._record_dropped += 1
            return
        need = w * h * 4
        buf = self._record_free.get()
        out_size = ctypes.c_int(need)
        if not raw(buf, need, ctypes.byref(out_size)):
            # No completed readback: the frame was not armed (or the window
            # went away between the draw and this call).
            self._record_free.put(buf)
            self._record_dropped += 1
            return
        if out_size.value != need:
            self._record_free.put(buf)
            self._record_dropped += 1
            return
        self._record_pending.put((buf, need))
        self._record_frame_idx += 1
