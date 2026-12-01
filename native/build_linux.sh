#!/usr/bin/env bash
# build_linux.sh -- build the Vulkan renderer as vulkan_core.so (X11/XCB).
#
# Equivalent of build.ps1 (Windows) and build_mac.sh (macOS).
#
#   native/build_linux.sh              # -> dist/release/vulkan_core.so
#   native/build_linux.sh debug        # -> dist/debug/vulkan_core.so
#   native/build_linux.sh --install    # also copy into real_time_manim/
#
# Needs a C compiler, the Vulkan loader headers and the XCB headers:
#   Debian/Ubuntu: sudo apt install build-essential libvulkan-dev libxcb1-dev
#   Fedora:        sudo dnf install gcc make vulkan-loader-devel libxcb-devel
#   Arch:          sudo pacman -S base-devel vulkan-headers libxcb
#
# The SPIR-V shaders are checked in as generated headers (native/shaders/*.h),
# so glslang/glslc is not needed here.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"

CONFIG="release"
INSTALL=0
for arg in "$@"; do
    case "$arg" in
        debug|release) CONFIG="$arg" ;;
        --install) INSTALL=1 ;;
        *) echo "unknown argument: $arg" >&2; exit 2 ;;
    esac
done

OUTDIR="$ROOT/dist/$CONFIG"
OBJDIR="$ROOT/build/$CONFIG-linux"
OUT="$OUTDIR/vulkan_core.so"
CC="${CC:-cc}"

mkdir -p "$OUTDIR" "$OBJDIR"

if [ "$CONFIG" = "debug" ]; then
    OPT="-O0 -g -DDEBUG"
else
    OPT="-O2 -DNDEBUG"
fi

CFLAGS="-std=gnu11 -fPIC -fvisibility=hidden -pthread -Wall $OPT -I$HERE"
LDLIBS="-lvulkan -lxcb -lm"

SOURCES=(
    platform_linux.c
    readback_common.c
    vulkan_init.c
    vulkan_draw.c
    vulkan_texture.c
    vulkan_post.c
    draw/draw_rect.c
    draw/draw_circle.c
    draw/draw_line.c
    draw/draw_ellipse.c
    draw/draw_polygon.c
    draw/draw_dashed_line.c
    draw/draw_point.c
    draw/draw_bezier.c
)

echo "[linux] $CC $CFLAGS"
for src in "${SOURCES[@]}"; do
    obj="$OBJDIR/${src//\//_}.o"
    echo "  cc $src"
    $CC $CFLAGS -c "$HERE/$src" -o "$obj"
done

echo "  ld $OUT"
$CC -shared -o "$OUT" "$OBJDIR"/*.o $LDLIBS

echo "[linux] built $OUT"
ls -l "$OUT"

if [ "$INSTALL" = "1" ]; then
    cp "$OUT" "$ROOT/real_time_manim/vulkan_core.so"
    echo "[linux] installed real_time_manim/vulkan_core.so"
fi
