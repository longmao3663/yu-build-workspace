# Isolated Yu Player build helper for this approved development root.
# Usage: source yuplayer-env.sh        (default: qa)
#        YU_PROFILE=full source yuplayer-env.sh
YU_DV_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
YU_PROFILE="${YU_PROFILE:-qa}"
YU_OUT_DIR="$YU_DV_ROOT/out/linux-x64/$YU_PROFILE"
YU_TOOLS="$YU_DV_ROOT/deps/toolchains/ui"
YU_SYSROOT="$YU_TOOLS/sysroot"
export PATH="$YU_TOOLS/flutter/bin:$YU_SYSROOT/usr/bin:$YU_DV_ROOT/deps/toolchains/host-tools/bin:$HOME/.local/bin:$PATH"
export CC="$YU_SYSROOT/usr/bin/clang-18"
export CXX="$YU_SYSROOT/usr/bin/clang++-18"
export LD_LIBRARY_PATH="$YU_SYSROOT/usr/lib/x86_64-linux-gnu:$YU_SYSROOT/usr/lib/llvm-18/lib:/usr/lib/llvm-18/lib"
export PKG_CONFIG_PATH="$YU_SYSROOT/usr/lib/x86_64-linux-gnu/pkgconfig:$YU_SYSROOT/usr/share/pkgconfig:/usr/lib/x86_64-linux-gnu/pkgconfig:/usr/share/pkgconfig"
export PKG_CONFIG_SYSROOT_DIR="$YU_SYSROOT"
export LIBRARY_PATH="$YU_SYSROOT/usr/lib/x86_64-linux-gnu"
export FLY_PERF_MPV_DIR="$YU_OUT_DIR/stage/embedded"
export FLY_HDR210_VULKAN_RUNTIME="$YU_OUT_DIR/stage/native"
export FLY_MPV_PROFILE="cb1-dv-$YU_PROFILE"
export FLY_PERF_MPV_SOURCE_DIR="$YU_DV_ROOT/src/mpv"
export CMAKE_BUILD_PARALLEL_LEVEL=2
export PUB_CACHE="$YU_DV_ROOT/deps/pub-cache"
export TMPDIR="$YU_OUT_DIR/tmp"
mkdir -p "$TMPDIR"
export FLUTTER_SUPPRESS_ANALYTICS=true DART_SUPPRESS_ANALYTICS=true CI=true
