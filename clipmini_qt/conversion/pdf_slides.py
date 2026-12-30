"""Build a visual slide per PDF page; each is a raster image, not editable text."""
from pathlib import Path
import zipfile
from xml.sax.saxutils import escape
from .doc_adapter import pages

def convert(path,out,settings,cancel,progress):
    import pypdfium2 as pdfium
    import io
    doc=pdfium.PdfDocument(str(path))
    try:
        chosen=pages(settings.get("pages"),len(doc))
        if not chosen or len(chosen)>100:raise ValueError("逐页幻灯片最多100页，请指定页码范围")
        dpi=max(72,min(200,int(settings.get("dpi",144))))
        first=doc[chosen[0]]
        try:w0,h0=first.get_size()
        finally:first.close()
        if min(w0,h0)<=0:raise ValueError("PDF 页面无效")
        scale=28/max(w0,h0);width,height=w0*scale,h0*scale
        declarations=('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                      'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
                      'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
                      'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
                      'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
                      'xmlns:xlink="http://www.w3.org/1999/xlink"')
        styles=f'<office:document-styles {declarations} office:version="1.2"><office:automatic-styles><style:page-layout style:name="pm1"><style:page-layout-properties fo:page-width="{width:.4f}cm" fo:page-height="{height:.4f}cm" fo:margin="0cm"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Default" style:page-layout-name="pm1"/></office:master-styles></office:document-styles>'
        manifest=['<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.presentation"/>','<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>','<manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>']
        slides=[];pixels=0
        with zipfile.ZipFile(out,"w") as z:
            z.writestr("mimetype","application/vnd.oasis.opendocument.presentation",compress_type=zipfile.ZIP_STORED)
            for i,pageno in enumerate(chosen):
                cancel();page=doc[pageno]
                try:
                    w,h=page.get_size();pix=(w*dpi/72)*(h*dpi/72);pixels+=pix
                    if min(w,h)<=0 or pix>40_000_000 or pixels>350_000_000:raise ValueError("PDF 幻灯片像素总量过大，请降低 DPI 或分批")
                    bit=page.render(scale=dpi/72)
                    try:
                        im=bit.to_pil().convert("RGB");buf=io.BytesIO();im.save(buf,"PNG")
                    finally:bit.close()
                finally:page.close()
                name=f"Pictures/page-{i+1:04d}.png";z.writestr(name,buf.getvalue(),compress_type=zipfile.ZIP_STORED)
                manifest.append(f'<manifest:file-entry manifest:full-path="{name}" manifest:media-type="image/png"/>')
                ratio=min(width/w,height/h);iw,ih=w*ratio,h*ratio
                x,y=(width-iw)/2,(height-ih)/2
                slides.append(f'<draw:page draw:name="Page {pageno+1}" draw:master-page-name="Default"><draw:frame svg:x="{x:.4f}cm" svg:y="{y:.4f}cm" svg:width="{iw:.4f}cm" svg:height="{ih:.4f}cm"><draw:image xlink:href="{name}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/></draw:frame></draw:page>')
                progress((i+1)*95//len(chosen))
            z.writestr("content.xml",f'<office:document-content {declarations} office:version="1.2"><office:body><office:presentation>{"".join(slides)}</office:presentation></office:body></office:document-content>',compress_type=zipfile.ZIP_DEFLATED)
            z.writestr("styles.xml",styles,compress_type=zipfile.ZIP_DEFLATED)
            z.writestr("META-INF/manifest.xml",'<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'+"".join(manifest)+'</manifest:manifest>',compress_type=zipfile.ZIP_DEFLATED)
    finally:doc.close()
    progress(100);return ["PDF每页作为一张幻灯片图片，保留视觉内容而非可编辑文字；混合尺寸页面居中适配"]
