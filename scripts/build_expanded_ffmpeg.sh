#!/usr/bin/env bash
set -euo pipefail
ROOT=$PWD/engine-build
PREFIX=$ROOT/win
CROSS=x86_64-w64-mingw32-
mkdir -p "$ROOT"/{sources,win,dist,corresponding}
cd "$ROOT/sources"
clone_at() {
  local repo=$1 rev=$2 name=$3
  git init -q "$name"
  git -C "$name" fetch -q --depth 1 "$repo" "$rev"
  git -C "$name" checkout -q --detach FETCH_HEAD
  test "$(git -C "$name" rev-parse HEAD)" = "$rev"
  git -C "$name" archive --format tar.gz --prefix="$name/" "$rev" > "$ROOT/corresponding/$name.tar.gz"
}
clone_at https://github.com/webmproject/libvpx.git d168454ecd099805c675d4a98c66f4891373302a libvpx
clone_at https://github.com/xiph/opus.git ddbe48383984d56acd9e1ab6a090c54ca6b735a6 opus
clone_at https://github.com/FFmpeg/FFmpeg.git 38b88335f99e76ed89ff3c93f877fdefce736c13 ffmpeg
curl -fsSL --retry 3 https://deb.debian.org/debian/pool/main/l/lame/lame_3.100.orig.tar.gz -o lame.tar.gz
echo 'ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e  lame.tar.gz' | sha256sum --check
cp lame.tar.gz "$ROOT/corresponding/"
tar xzf lame.tar.gz
(cd libvpx
 CROSS=$CROSS ./configure --target=x86_64-win64-gcc --prefix="$PREFIX" --disable-examples --disable-tools --disable-docs --disable-unit-tests --disable-webm-io --disable-libyuv --enable-vp8 --enable-vp9 --disable-shared --enable-static
 make -j"$(nproc)";make install)
(cd opus
 ./autogen.sh
 ./configure --host=x86_64-w64-mingw32 --prefix="$PREFIX" --disable-extra-programs --disable-doc --disable-shared --enable-static
 make -j"$(nproc)";make install)
(cd lame-3.100
 # Upstream 3.100's export list retains a deprecated symbol removed from this source.
 # Keep all implemented decoder/encoder exports; the stale lame_init_old symbol is unused by FFmpeg.
 sed -i '/^lame_init_old$/d' include/libmp3lame.sym
 ./configure --host=x86_64-w64-mingw32 --prefix="$PREFIX" --enable-shared --disable-static --disable-frontend
 make -j"$(nproc)";make install)
export PKG_CONFIG_LIBDIR="$PREFIX/lib/pkgconfig"
export PKG_CONFIG_PATH="$PKG_CONFIG_LIBDIR"
# LAME lacks a pkg-config file in some older releases; FFmpeg checks the library/header directly.
(cd ffmpeg
 ./configure --prefix="$PREFIX" --target-os=mingw32 --arch=x86_64 --cross-prefix="$CROSS" \
   --disable-gpl --disable-nonfree --disable-version3 --disable-doc --disable-debug \
   --disable-network --disable-autodetect --disable-avdevice \
   --disable-everything --disable-programs --enable-ffmpeg --enable-ffprobe \
   --enable-shared --disable-static --enable-avcodec --enable-avformat --enable-avfilter \
   --enable-swscale --enable-swresample --enable-mediafoundation --enable-d3d11va --enable-dxva2 --enable-libvpx --enable-libopus --enable-libmp3lame \
   --enable-protocol=file,pipe --enable-demuxers --enable-decoders --enable-parsers \
   --enable-bsf=aac_adtstoasc,h264_mp4toannexb,hevc_mp4toannexb,extract_extradata,mpeg4_unpack_bframes,vp9_superframe \
   --enable-muxer=mp3,wav,flac,adts,ogg,ipod,mp4,mov,matroska,webm,avi,gif,image2,null,asf,flv,mpeg1system,mpegts,tgp,srt,aiff,ac3,opus \
   --enable-encoder=libmp3lame,libopus,libvpx_vp8,libvpx_vp9,mpeg4,aac,flac,pcm_s16le,gif,png,mjpeg,h264_mf,hevc_mf,wmv2,wmav2,flv,mpeg1video,mpeg2video,mp2,pcm_s16be,ac3,srt,subrip \
   --enable-filter=scale,format,aresample,aformat,fps,split,palettegen,paletteuse,transpose,hflip,vflip,anull,null,trim,atrim,setpts,asetpts,concat,pad,crop,volume,colorspace,hwdownload,hwupload,buffer,buffersink,abuffer,abuffersink,testsrc2,sine \
   --pkg-config=pkg-config --pkg-config-flags=--static --extra-cflags="-I$PREFIX/include -O2" --extra-ldflags="-L$PREFIX/lib"
 grep -F 'License: LGPL' ffbuild/config.log || true
 make -j"$(nproc)";make install
 cp config.h "$ROOT/corresponding/ffmpeg-config.h"
 cp COPYING.LGPLv2.1 "$ROOT/dist/FFmpeg-LGPL-2.1.txt")
cd "$ROOT"
find win/bin -maxdepth 1 -type f \( -name '*.dll' -o -name 'ffmpeg.exe' -o -name 'ffprobe.exe' \) -exec cp '{}' dist/ \;
test -f dist/ffmpeg.exe;test -f dist/ffprobe.exe
for f in dist/*.exe dist/*.dll;do "$CROSS"strip --strip-unneeded "$f";done
cp sources/libvpx/LICENSE dist/libvpx-LICENSE.txt
cp sources/libvpx/PATENTS dist/libvpx-PATENTS.txt
cp sources/opus/COPYING dist/opus-LICENSE.txt
cp sources/lame-3.100/COPYING dist/LAME-LGPL.txt
cp "$GITHUB_WORKSPACE/scripts/build_expanded_ffmpeg.sh" corresponding/
cat > dist/SOURCES.txt <<'TXT'
FFmpeg LGPL 2.1+ https://github.com/FFmpeg/FFmpeg/tree/38b88335f99e76ed89ff3c93f877fdefce736c13
LAME LGPL https://deb.debian.org/debian/pool/main/l/lame/lame_3.100.orig.tar.gz
libvpx BSD + additional patent grant https://github.com/webmproject/libvpx/tree/d168454ecd099805c675d4a98c66f4891373302a
Opus BSD https://github.com/xiph/opus/tree/ddbe48383984d56acd9e1ab6a090c54ca6b735a6
Corresponding upstream source archives, exact configuration and build recipe are included alongside this build.
No GPL or nonfree codecs, networking protocols or ffplay.
TXT
python3 - <<'PY'
import pathlib,hashlib,json
root=pathlib.Path('dist')
(root/'capabilities.json').write_text(json.dumps({"schema":1,"expanded_media":True,"video":["wmv","flv","mpg","ts","3gp"],"audio":["wma","aiff","ac3","opus"],"subtitle":"srt embedded text only"},indent=2))
files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir() if p.is_file()}
(root/'manifest.json').write_text(json.dumps(files,indent=2))
print("Curated engine bytes:",sum(p.stat().st_size for p in root.iterdir() if p.is_file()))
PY
