"""Bounded, local document-text extraction and simple reflowed OOXML/EPUB output.
No macros, external relationships or rendering engines are invoked."""
import html,re,zipfile,posixpath,hashlib
from pathlib import Path
from urllib.parse import unquote
from .doc_adapter import read_text,safe_html,MAX_TEXT
from .registry import extension

def local(tag):return tag.rsplit("}",1)[-1]
def xml(raw):
    from defusedxml.ElementTree import fromstring
    return fromstring(raw)
def safe_member(base,href):
    href=unquote(str(href).split("#",1)[0])
    if not href or ":" in href or "\\" in href or href.startswith("/"):raise ValueError("文档含外部或危险资源")
    dest=posixpath.normpath(posixpath.join(posixpath.dirname(base),href))
    if dest==".." or dest.startswith("../"):raise ValueError("文档路径越界")
    return dest
def extract_package(path,kind,cancel):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>50000 or sum(i.file_size for i in infos)>512*1024**2:raise ValueError("办公文件解压体积超出安全限制")
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError("文档包含重复资源")
        size=0
        def read(n):
            nonlocal size
            cancel();info=z.getinfo(n);size+=info.file_size
            if size>MAX_TEXT or info.flag_bits&1:raise ValueError("正文超出 32 MiB 或加密")
            return z.read(n)
        if kind in ("docx","docm"):
            docs=["word/document.xml"];tag="p"
            def value(p):return "".join(x.text or "" for x in p.iter() if local(x.tag)=="t")
        elif kind in ("pptx","pptm"):
            present=xml(read("ppt/presentation.xml"));rels=xml(read("ppt/_rels/presentation.xml.rels"))
            lookup={e.attrib.get("Id"):e.attrib.get("Target") for e in rels if e.attrib.get("TargetMode")!="External"}
            docs=[]
            for e in present.iter():
                if local(e.tag)=="sldId":
                    ident=next((v for k,v in e.attrib.items() if k.endswith("}id")),None)
                    if ident in lookup:docs.append(safe_member("ppt/presentation.xml",lookup[ident]))
            tag="p"
            def value(p):return "".join(x.text or "" for x in p.iter() if local(x.tag)=="t")
        elif kind in ("odt","odp"):
            docs=["content.xml"];tag="p"
            def value(p):return "".join(p.itertext())
        elif kind=="hwpx":
            docs=sorted((v for v in names if re.fullmatch(r"Contents/section\d+\.xml",v,re.I)),key=lambda n:int(re.search(r"(\d+)\.xml$",n).group(1)))
            tag="p"
            def value(p):return "".join(x.text or "" for x in p.iter() if local(x.tag)=="t")
        elif kind=="epub":
            container=xml(read("META-INF/container.xml"))
            opf=next((e.attrib.get("full-path") for e in container.iter() if local(e.tag)=="rootfile"),None)
            if not opf or opf.startswith("/") or ".." in opf.split("/") or ":" in opf or "\\" in opf:raise ValueError("EPUB 目录无效")
            pkg=xml(read(opf));manifest={e.attrib.get("id"):e.attrib.get("href") for e in pkg.iter() if local(e.tag)=="item" and e.attrib.get("media-type") in ("application/xhtml+xml","text/html")}
            docs=[safe_member(opf,manifest[e.attrib.get("idref")]) for e in pkg.iter() if local(e.tag)=="itemref" and e.attrib.get("idref") in manifest]
            if not docs:raise ValueError("EPUB 没有可读取的正文")
            if "META-INF/encryption.xml" in names:raise ValueError("加密 EPUB 不支持正文转换")
            return "\n\n".join(safe_html(read(n).decode("utf-8-sig")).get_text("\n",strip=True) for n in docs)
        else:raise ValueError("不支持该正文格式")
        result=[]
        for n in docs:
            e=xml(read(n))
            for p in e.iter():
                if local(p.tag)==tag:
                    line=value(p)
                    if line.strip():result.append(line)
            if kind in ("pptx","pptm","odp"):result.append("")
        return "\n".join(result)

def plain_text(path,cancel=lambda:None):
    path=Path(path);kind=extension(path);cancel()
    if path.stat().st_size>128*1024**2:raise ValueError("正文来源文件超过 128 MiB")
    if kind=="pdf":
        from .doc_adapter import pdf_reader
        r=pdf_reader(path)
        if len(r.pages)>2000:raise ValueError("PDF 超过 2000 页，请分批")
        lines=[];size=0
        for page in r.pages:
            cancel();text=page.extract_text() or "";size+=len(text)
            if size>MAX_TEXT:raise ValueError("提取正文超过安全上限")
            lines.append(text)
        data="\n\n".join(lines)
        if not data.strip():raise ValueError("此 PDF 没有可提取文字层，暂不支持 OCR")
    elif kind in ("docx","docm","pptx","pptm","odt","odp","hwpx","epub"):
        data=extract_package(path,kind,cancel)
    elif kind=="fb2":
        root=xml(read_text(path));data="\n".join("".join(p.itertext()) for p in root.iter() if local(p.tag)=="p")
    elif kind=="md":
        import markdown
        data=safe_html(markdown.markdown(read_text(path),extensions=["tables","fenced_code"])).get_text("\n",strip=True)
    elif kind=="html":data=safe_html(read_text(path)).get_text("\n",strip=True)
    elif kind=="txt":data=read_text(path)
    else:raise ValueError("该格式需要其他文档引擎")
    if len(data.encode("utf8"))>MAX_TEXT:raise ValueError("正文超过 32 MiB")
    if not data.strip():raise ValueError("文档没有可提取正文")
    return data

def write_docx(text,out):
    """Minimal standard OOXML document with editable plain paragraphs; deliberately no fidelity claim."""
    from xml.etree.ElementTree import Element,SubElement,tostring,register_namespace
    w="http://schemas.openxmlformats.org/wordprocessingml/2006/main";register_namespace("w",w)
    doc=Element("{"+w+"}document");body=SubElement(doc,"{"+w+"}body")
    for row in text.splitlines():
        p=SubElement(body,"{"+w+"}p");r=SubElement(p,"{"+w+"}r")
        t=SubElement(r,"{"+w+"}t",{"{http://www.w3.org/XML/1998/namespace}space":"preserve"})
        t.text="".join(c for c in row if ord(c)>=32 or c=="\t")
    SubElement(body,"{"+w+"}sectPr")
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",tostring(doc,encoding="utf-8",xml_declaration=True))

def write_epub(text,out,title):
    # Reflowable EPUB 3 with one XHTML document, manifest and navigation.
    uid="urn:sha256:"+hashlib.sha256(text.encode()).hexdigest();t=html.escape(title)
    body="".join("<p>"+html.escape(row)+"</p>" for row in text.splitlines())
    namespace='xmlns="http://www.w3.org/1999/xhtml"'
    with zipfile.ZipFile(out,"w") as z:
        z.writestr("mimetype","application/epub+zip",compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml",'<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf",f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="book-id">{uid}</dc:identifier><dc:title>{t}</dc:title><dc:language>zh</dc:language><meta property="dcterms:modified">2026-01-01T00:00:00Z</meta></metadata><manifest><item id="content" href="body.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest><spine><itemref idref="content"/></spine></package>',compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/body.xhtml",f'<html {namespace}><head><title>{t}</title></head><body>{body}</body></html>',compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml",f'<html {namespace} xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body><nav epub:type="toc"><ol><li><a href="body.xhtml">{t}</a></li></ol></nav></body></html>',compress_type=zipfile.ZIP_DEFLATED)

def convert(path,action,out,cancel,progress):
    data=plain_text(path,cancel);cancel()
    if action=="docx_text":write_docx(data,out)
    elif action=="epub":write_epub(data,out,Path(path).stem)
    elif action in ("pdf_text","txt","md"):Path(out).write_text(data,encoding="utf-8")
    elif action=="html":Path(out).write_text('<!doctype html><meta charset="utf-8">'+"".join("<p>"+html.escape(line)+"</p>" for line in data.splitlines()),encoding="utf-8")
    else:raise ValueError("未知正文导出目标")
    progress(100);return ["仅正文重排，不保证原版式、图表或图片；PDF 仅识别已有文字层"]
