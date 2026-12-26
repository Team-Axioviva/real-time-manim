#!/usr/bin/env bash
# build_manylinux.sh -- build the PyPI-ready manylinux wheel in the official
# PyPA manylinux_2_28 container.
#
# The host build (native/build_linux.sh) links against the host toolchain and
# leaves a wheel tagged plain `linux_x86_64`, which PyPI rejects, and whose
# bundled binaries may require a newer glibc than manylinux allows.  This
# script compiles from the tracked source tree inside
# `quay.io/pypa/manylinux_2_28_x86_64` (glibc 2.28), builds the wheel there and
# runs `auditwheel repair --exclude libvulkan --exclude libxcb`, retagging the
# wheel `manylinux_2_17_x86_64` / `manylinux2014_x86_64` (glibc >= 2.17).
#
# libvulkan and libxcb stay system dependencies (the documented Linux runtime
# needs: libvulkan1 + libxcb1).  They are NOT vendored: bundling an older
# libvulkan/libxcb inside the wheel puts two libxcb copies in one process
# (the bundled one for the Vulkan loader, the distro's for the GPU driver) and
# a newer system libxcb (e.g. 1.17 on Arch/NixOS) crashes the XCB WSI path.
#
# Needs Docker (or Podman available as `docker`) and network access to pull the
# image / install the container's build packages.  Output:
#   dist/manylinux/real_time_manim-<version>-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
#
# Usage:
#   native/build_manylinux.sh [--out DIR] [--image IMAGE] [--python cp311-cp311]
#
# Environment overrides:
#   RTM_MANYLINUX_IMAGE   default quay.io/pypa/manylinux_2_28_x86_64
#   RTM_MANYLINUX_PYTHON  default cp311-cp311 (interpreter used to build wheel)
#   RTM_MANYLINUX_DOCKER_ARGS  extra `docker run` flags (e.g. a local proxy)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"

OUT="${ROOT}/dist/manylinux"
IMAGE="${RTM_MANYLINUX_IMAGE:-quay.io/pypa/manylinux_2_28_x86_64}"
PYTHON="${RTM_MANYLINUX_PYTHON:-cp311-cp311}"

# Optional extra `docker run` flags (e.g. a local proxy/mirror):
#   RTM_MANYLINUX_DOCKER_ARGS="--network host -e HTTPS_PROXY=http://127.0.0.1:7890"
EXTRA_DOCKER_ARGS=()
if [ -n "${RTM_MANYLINUX_DOCKER_ARGS:-}" ]; then
    read -r -a EXTRA_DOCKER_ARGS <<< "$RTM_MANYLINUX_DOCKER_ARGS"
fi

while [ "$#" -gt 0 ]; do
    case "$1" in
        --out) OUT="$2"; shift 2 ;;
        --image) IMAGE="$2"; shift 2 ;;
        --python) PYTHON="$2"; shift 2 ;;
        -h|--help)
            sed -n '2,28p' "$0" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *) echo "unknown argument: $1" >&2; exit 2 ;;
    esac
done

if ! command -v docker >/dev/null 2>&1; then
    echo "docker (or podman symlinked as docker) not found in PATH" >&2
    exit 2
fi

mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Archive only the tracked files the wheel build needs; the wiki videos are
# hundreds of MB and are not read by setup.py.  Keeping this explicit also
# means the wheel is built from committed source (HEAD), not from dirty
# working-tree leftovers.
git -C "$ROOT" archive --format=tar HEAD -- \
    setup.py pyproject.toml LICENSE \
    readmes/PYPI_README.md \
    real_time_manim manim-stubs native \
    llms.txt llms-full.txt AGENTS.md \
    RTM-Wiki/agent > "$TMP/src.tar"

echo "[manylinux] image:  $IMAGE"
echo "[manylinux] python: /opt/python/$PYTHON/bin"
echo "[manylinux] out:    $OUT"

docker run --rm -i "${EXTRA_DOCKER_ARGS[@]}" \
    -e HOST_UID="$(id -u)" \
    -e HOST_GID="$(id -g)" \
    -e PYROOT="/opt/python/$PYTHON/bin" \
    -v "$TMP":/src:ro \
    -v "$OUT":/out \
    "$IMAGE" bash -s <<'CONTAINER'
set -euo pipefail

# Vulkan/XCB development headers from the container distro (AlmaLinux 8,
# glibc 2.28), so vulkan_core.so stays within the manylinux_2_17 policy.
# The image already ships gcc/make/patchelf.
dnf install -y --setopt=install_weak_deps=False \
    vulkan-loader-devel libxcb-devel \
    >/tmp/dnf.log 2>&1 || { cat /tmp/dnf.log; exit 1; }

mkdir -p /work
tar -xf /src/src.tar -C /work
cd /work

# Build the native renderer against the container headers/libs and put it in
# the package directory (replaces the host-built .so from the archive).
bash native/build_linux.sh --install >/tmp/native.log 2>&1 || { cat /tmp/native.log; exit 1; }

# Build helpers for the py3-none wheel + auditwheel.
"$PYROOT/python" -m pip install -q --upgrade "setuptools>=68" wheel auditwheel

rm -rf /work/wheelhouse /work/build /work/real_time_manim.egg-info
mkdir -p /work/wheelhouse
"$PYROOT/python" setup.py bdist_wheel --plat-name linux_x86_64 \
    --dist-dir /work/wheelhouse >/tmp/wheel.log 2>&1 \
    || { tail -100 /tmp/wheel.log; exit 1; }

# Retag the linux_x86_64 wheel as manylinux_2_17/manylinux2014.  Keep
# libvulkan.so.1 and libxcb.so.1 external (system runtime requirements):
# vendoring them would load a second libxcb next to the distro copy used by
# the GPU driver and crash the XCB WSI path on newer systems.
"$PYROOT/python" -m auditwheel repair \
    --plat manylinux_2_17_x86_64 \
    --exclude "libvulkan.so.*" \
    --exclude "libxcb.so.*" \
    -w /out /work/wheelhouse/real_time_manim-*.whl

"$PYROOT/python" - <<'PY'
import glob, zipfile
wheels = glob.glob("/out/real_time_manim-*-manylinux*.whl")
assert len(wheels) == 1, wheels
z = zipfile.ZipFile(wheels[0])
assert z.testzip() is None
names = z.namelist()
assert not any(".libs/" in n for n in names), names
wheel_meta = z.read([n for n in names if n.endswith(".dist-info/WHEEL")][0]).decode()
print(wheel_meta, end="")
assert "Tag: py3-none-manylinux_2_17_x86_64" in wheel_meta
assert "Tag: py3-none-manylinux2014_x86_64" in wheel_meta
PY

chown -R "$HOST_UID:$HOST_GID" /out
CONTAINER

echo "[manylinux] built:"
ls -lh "$OUT"/real_time_manim-*-manylinux*.whl
