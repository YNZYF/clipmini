"""Read-only LGPL libheif/libde265 binding; no HEVC encoder and no external plugins."""
import ctypes as C
import os
import sys
from pathlib import Path

class Error(C.Structure):
    _fields_=[("code",C.c_int),("subcode",C.c_int),("message",C.c_char_p)]

def decode(path,all_frames,max_pixels,max_total,cancel):
    from PIL import Image
    from .tools import verified_folder
    if Path(path).stat().st_size>256*1024*1024:raise ValueError("HEIC 文件超出 256 MiB 安全限制")
    if os.name!="nt" and not getattr(sys,"frozen",False):
        # On Linux use the actual developer-installed LGPL libheif API, not Pillow-HEIF binaries.
        import ctypes.util
        soname=ctypes.util.find_library("heif")
        if not soname:raise ValueError("未找到本机 HEIC 解码器")
        lib=C.CDLL(soname);scope=None
    else:
        folder=verified_folder("heif")
        names=[p for p in folder.glob("*.dll") if "heif" in p.stem.lower()]
        if len(names)!=1:raise ValueError("HEIC 解码库不完整")
        scope=os.add_dll_directory(str(folder));lib=C.CDLL(str(names[0]))
    P=C.c_void_p;I=C.c_int;U=C.c_uint32;S=C.c_size_t
    def bind(name,result,*args):
        f=getattr(lib,name);f.restype=result;f.argtypes=list(args);return f
    def check(e):
        if e.code:raise ValueError(f"HEIC 解码失败（{e.code}/{e.subcode}）")
    init=bind("heif_init",Error,P);deinit=bind("heif_deinit",None)
    alloc=bind("heif_context_alloc",P);free=bind("heif_context_free",None,P)
    read=bind("heif_context_read_from_memory_without_copy",Error,P,P,S,P)
    count=bind("heif_context_get_number_of_top_level_images",I,P)
    ids=bind("heif_context_get_list_of_top_level_image_IDs",I,P,C.POINTER(U),I)
    primary=bind("heif_context_get_primary_image_handle",Error,P,C.POINTER(P))
    handle_id=bind("heif_context_get_image_handle",Error,P,U,C.POINTER(P))
    width=bind("heif_image_handle_get_width",I,P);height=bind("heif_image_handle_get_height",I,P)
    handle_free=bind("heif_image_handle_release",None,P)
    decode_image=bind("heif_decode_image",Error,P,C.POINTER(P),I,I,P)
    free_image=bind("heif_image_release",None,P)
    im_width=bind("heif_image_get_width",I,P,I);im_height=bind("heif_image_get_height",I,P,I)
    modern=hasattr(lib,"heif_image_get_plane_readonly2")
    stride_type=S if modern else I
    plane=bind("heif_image_get_plane_readonly2" if modern else "heif_image_get_plane_readonly",P,P,I,C.POINTER(stride_type))
    data=Path(path).read_bytes();buffer=C.create_string_buffer(data)
    check(init(None));ctx=alloc();total=0;images=[]
    try:
        if not ctx:raise ValueError("无法初始化 HEIC 解码器")
        check(read(ctx,buffer,len(data),None));n=count(ctx)
        if not 0<n<=3000:raise ValueError("HEIC 图像数量无效或过大")
        values=(U*n)();ids(ctx,values,n)
        for j in range(n if all_frames else 1):
            cancel();h=P();im=P()
            try:
                check(handle_id(ctx,values[j],C.byref(h)) if all_frames else primary(ctx,C.byref(h)))
                w=width(h);hh=height(h)
                if w<1 or hh<1 or w*hh>max_pixels or total+w*hh>max_total:raise ValueError("HEIC 像素超出安全限制")
                check(decode_image(h,C.byref(im),1,11,None))
                w=im_width(im,10);hh=im_height(im,10)
                if w<1 or hh<1 or w*hh>max_pixels or total+w*hh>max_total:raise ValueError("HEIC 解码像素超出安全限制")
                stride=stride_type();ptr=plane(im,10,C.byref(stride))
                if not ptr or stride.value<w*4 or stride.value*hh>max_pixels*8:raise ValueError("HEIC 图像缓冲尺寸无效")
                images.append(Image.frombytes("RGBA",(w,hh),C.string_at(ptr,stride.value*hh),"raw","RGBA",stride.value,1))
                total+=w*hh
            finally:
                if im:free_image(im)
                if h:handle_free(h)
        return images,[100]*len(images),n
    finally:
        if ctx:free(ctx)
        deinit()
        if scope:scope.close()
