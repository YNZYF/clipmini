#!/usr/bin/env bash
set -euo pipefail
ROOT=$PWD/heif-build
mkdir -p "$ROOT"/{sources,win,dist,corresponding}
PREFIX=$ROOT/win
cd "$ROOT/sources"
clone_at(){
 git init -q "$3";git -C "$3" fetch -q --depth 1 "$1" "$2";git -C "$3" checkout -q --detach FETCH_HEAD
 test "$(git -C "$3" rev-parse HEAD)" = "$2"
 git -C "$3" archive --format tar.gz --prefix="$3/" "$2" > "$ROOT/corresponding/$3.tar.gz"
}
clone_at https://github.com/strukturag/libde265.git 7ba65889d3d6d8a0d99b5360b028243ba843be3a libde265
clone_at https://github.com/strukturag/libheif.git 12a259a5882dd99d45ec5fc77e296a3b620d1e2e libheif
cat > "$ROOT/mingw.cmake" <<EOF
set(CMAKE_SYSTEM_NAME Windows)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_C_COMPILER x86_64-w64-mingw32-gcc-posix)
set(CMAKE_CXX_COMPILER x86_64-w64-mingw32-g++-posix)
set(CMAKE_RC_COMPILER x86_64-w64-mingw32-windres)
set(CMAKE_FIND_ROOT_PATH "$PREFIX" /usr/x86_64-w64-mingw32)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
EOF
common=(-DCMAKE_TOOLCHAIN_FILE="$ROOT/mingw.cmake" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" -DBUILD_SHARED_LIBS=ON -DCMAKE_SHARED_LINKER_FLAGS="-static-libgcc -static-libstdc++")
cmake -S libde265 -B "$ROOT/de265-obj" "${common[@]}" -DENABLE_SDL=OFF -DENABLE_ENCODER=OFF -DENABLE_DECODER=OFF
cmake --build "$ROOT/de265-obj" --parallel "$(nproc)"
cmake --install "$ROOT/de265-obj"
export PKG_CONFIG_LIBDIR="$PREFIX/lib/pkgconfig"
export PKG_CONFIG_PATH="$PKG_CONFIG_LIBDIR"
cmake -S libheif -B "$ROOT/heif-obj" "${common[@]}" -DCMAKE_PREFIX_PATH="$PREFIX" \
  -DWITH_LIBDE265=ON -DWITH_LIBDE265_PLUGIN=OFF -DENABLE_PLUGIN_LOADING=OFF \
  -DWITH_X265=OFF -DWITH_KVAZAAR=OFF -DWITH_X264=OFF -DWITH_OpenH264_DECODER=OFF \
  -DWITH_AOM_DECODER=OFF -DWITH_AOM_ENCODER=OFF -DWITH_DAV1D=OFF -DWITH_SvtEnc=OFF -DWITH_RAV1E=OFF \
  -DWITH_LIBSHARPYUV=OFF -DWITH_EXAMPLES=OFF -DBUILD_TESTING=OFF -DWITH_FFMPEG_DECODER=OFF
cmake --build "$ROOT/heif-obj" --parallel "$(nproc)"
cmake --install "$ROOT/heif-obj"
find "$PREFIX/bin" -type f -name '*.dll' -exec cp {} "$ROOT/dist/" \;
test "$(find "$ROOT/dist" -name '*heif*.dll' | wc -l)" -gt 0
test "$(find "$ROOT/dist" -name '*de265*.dll' | wc -l)" -gt 0
if find "$ROOT/dist" -iname '*265*' | grep -qi x265;then echo 'Unexpected encoder';exit 1;fi
# The decoder-only shared libraries are replaceable, with full corresponding sources provided.
cp libde265/COPYING "$ROOT/dist/libde265-LICENSE.txt"
cp libheif/COPYING "$ROOT/dist/libheif-LICENSE.txt"
cp "$GITHUB_WORKSPACE/scripts/build_readonly_heif.sh" "$ROOT/corresponding/"
cp "$ROOT/mingw.cmake" "$ROOT/corresponding/"
cp "$ROOT/heif-obj/CMakeCache.txt" "$ROOT/corresponding/libheif-config.txt"
cp "$ROOT/de265-obj/CMakeCache.txt" "$ROOT/corresponding/libde265-config.txt"
# libstdc++/libgcc are linked with the GCC runtime exception; winpthread is a separate permissive runtime if referenced.
for f in "$ROOT/dist/"*.dll;do x86_64-w64-mingw32-strip --strip-unneeded "$f";done
if x86_64-w64-mingw32-objdump -p "$ROOT/dist/"*.dll | grep -qi 'DLL Name: libwinpthread-1.dll';then
 cp "$(x86_64-w64-mingw32-gcc-posix -print-file-name=libwinpthread-1.dll)" "$ROOT/dist/"
fi
cat > "$ROOT/dist/SOURCES.txt" <<'TXT'
libheif LGPL 3.0+: https://github.com/strukturag/libheif/tree/12a259a5882dd99d45ec5fc77e296a3b620d1e2e
libde265 LGPL 3.0+: https://github.com/strukturag/libde265/tree/7ba65889d3d6d8a0d99b5360b028243ba843be3a
Decoder only, plugin loading and GPL x265/x264 encoders deliberately disabled. GCC runtime exception and MinGW-w64 winpthread permissive terms apply to their runtimes.
TXT
python3 - "$ROOT/dist" <<'PY'
import pathlib,hashlib,json,sys
r=pathlib.Path(sys.argv[1])
m={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in r.iterdir() if p.is_file()}
(r/'manifest.json').write_text(json.dumps(m,indent=2))
print("HEIF decoder bytes:",sum(p.stat().st_size for p in r.iterdir() if p.is_file()))
PY
