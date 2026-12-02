#!/bin/bash
# Builds the RGD-probe librghook variants for the car (ARMv7, QNX 6.5) without the project's macOS clang/ld.lld setup.
#
#   tools/amap/build.sh [source-root]
#
# source-root defaults to "." (this repository's src/, the committed tree). Pass
# third_party/bmw-evo-id6-carplay-advanced-6wb to build the locally patched 1.5.6 fork instead.
# Prefers the official clang + ld.lld (same as build.sh); ZIG=/path/to/zig forces zig instead.
# Outputs into tools/amap/out/ (git-ignored) and prints the sha256 of every file.
set -e
cd "$(dirname "$0")/../.."
SRC=${1:-.}
OUT=tools/amap/out
rm -rf "$OUT"
mkdir -p "$OUT/stubs"
CF="-target arm-freestanding-eabi -mcpu=cortex_a15 -mfloat-abi=softfp -ffreestanding -fPIC -Os -mno-unaligned-access -fno-exceptions -fno-rtti -nostdlib -Wno-everything"
if [ -n "$ZIG" ]; then
  CC="$ZIG cc"
  LLD="$ZIG ld.lld"
elif command -v clang >/dev/null 2>&1 && command -v ld.lld >/dev/null 2>&1; then
  CF="-target armv7-none-eabi -march=armv7-a -mfloat-abi=soft -ffreestanding -fPIC -Os -mno-unaligned-access -fno-exceptions -fno-rtti -nostdlib -Wno-everything"
  CC=clang
  LLD=ld.lld
elif command -v zig >/dev/null 2>&1; then
  CC="zig cc"
  LLD="zig ld.lld"
else
  echo "no compiler: set ZIG=/path/to/zig or install clang + ld.lld" >&2
  exit 1
fi
# QNX flags as in build.sh; zig's triple differs, the object is the same ARM EABI5 ELF
$CC $CF -c -x c /dev/null -o "$OUT/stubs/empty.o"
$LLD -shared -soname libc.so.3 -o "$OUT/stubs/libc.so.3" "$OUT/stubs/empty.o"
LIBS=(-L"$OUT/stubs" -l:libc.so.3)
LD=($LLD -shared -z max-page-size=4096 -z common-page-size=4096 -z norelro -z noseparate-code --no-rosegment --hash-style=sysv --no-eh-frame-hdr --allow-shlib-undefined)
$CC $CF -Wno-incompatible-library-redeclaration -Wno-builtin-requires-header -c "$SRC/src/rghook.c" -o "$OUT/rghook.o"
$CC $CF -c "$SRC/src/rgkombi.cpp" -o "$OUT/rgkombi.o"
$CC $CF -c "$SRC/src/rghud.cpp" -o "$OUT/rghud.o"
"${LD[@]}" -soname librghook.so -o "$OUT/librghook.so" "$OUT/rghook.o" "${LIBS[@]}"
for v in kombi most both; do
  case $v in
    kombi) D=(-DRGHOOK_KOMBI); O=("$OUT/rgkombi.o") ;;
    most)  D=(-DRGHOOK_MOST);  O=("$OUT/rghud.o") ;;
    both)  D=(-DRGHOOK_KOMBI -DRGHOOK_MOST); O=("$OUT/rgkombi.o" "$OUT/rghud.o") ;;
  esac
  $CC $CF "${D[@]}" -Wno-incompatible-library-redeclaration -Wno-builtin-requires-header -c "$SRC/src/rghook.c" -o "$OUT/rghook-$v.o"
  "${LD[@]}" --allow-multiple-definition -soname librghook.so -o "$OUT/librghook-$v.so" "$OUT/rghook-$v.o" "${O[@]}" "${LIBS[@]}"
done
for f in "$OUT"/*.so; do
  printf '%s  %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$f"
done
