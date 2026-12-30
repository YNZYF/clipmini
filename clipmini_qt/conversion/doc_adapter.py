"""Local PDF, text and structured data adapters. Never evaluate formulas, fetch URLs or expand XML entities."""
import csv
import html
import io
import json
import math
import re
from pathlib import Path

MAX_TEXT=32*1024*1024
MAX_NODES=400000

def read_text(p):
    if Path(p).stat().st_size>MAX_TEXT:raise ValueError("文本或数据文件超过 32 MiB，请分批转换")
    data=Path(p).read_bytes()
    if len(data)>MAX_TEXT:raise ValueError("文本或数据文件超过 32 MiB，请分批转换")
    if data.startswith((b"\xff\xfe",b"\xfe\xff")):return data.decode("utf-16")
    try:return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:return data.decode("gb18030")
        except UnicodeDecodeError:raise ValueError("无法识别文本编码，请先保存为 UTF-8")

def pages(spec,count):
    if not count:return []
    s=str(spec or "").strip()
    if not s:return list(range(count))
    out=[]
    for token in re.split(r"[,，;；\s]+",s):
        if not token:continue
        m=re.fullmatch(r"(\d+)(?:-(\d+))?",token)
        if not m:raise ValueError("页码格式示例：1-3,5")
        a=int(m[1]);b=int(m[2] or a)
        if a<1 or b<a or b>count:raise ValueError("页码超出文档范围")
        out.extend(range(a-1,b))
    return list(dict.fromkeys(out))

def pdf_reader(p):
    from pypdf import PdfReader
    r=PdfReader(str(p),strict=False)
    if r.is_encrypted:raise ValueError("加密 PDF 请先在本机解除密码")
    return r

def pdf_input(p,settings,cancel):
    from .registry import extension
    if extension(p)=="pdf":return pdf_reader(p)
    from .image_adapter import frames,rgb
    im,_,_=frames(p,settings,True,cancel)
    data=io.BytesIO();images=[rgb(x) for x in im];images[0].save(data,"PDF",save_all=True,append_images=images[1:])
    data.seek(0)
    from pypdf import PdfReader
    return PdfReader(data)

def pdf(paths,action,out,settings,cancel,progress):
    from pypdf import PdfWriter
    path=paths[0]
    if action=="pdf_merge":
        writer=PdfWriter();refs=[]
        for i,p in enumerate(paths):
            cancel();r=pdf_input(p,settings,cancel);refs.append(r);writer.append(r);progress((i+1)*85//len(paths))
        cancel();writer.write(str(out));progress(100);return []
    if action=="pdf_compress":
        reader=pdf_reader(path);writer=PdfWriter(clone_from=reader)
        sel=pages(settings.get("pages"),len(writer.pages))
        for n,i in enumerate(sel):
            cancel();writer.pages[i].compress_content_streams();progress((n+1)*80//max(1,len(sel)))
        if hasattr(writer,"compress_identical_objects"):writer.compress_identical_objects(remove_duplicates=True,remove_unreferenced=True)
        writer.write(str(out));progress(100)
        return ["已无损优化，但该文件本身已压缩，大小未减少"] if Path(out).stat().st_size>=Path(path).stat().st_size else []
    if action=="pdf_split":
        reader=pdf_reader(path);sel=pages(settings.get("pages"),len(reader.pages))
        for n,i in enumerate(sel):
            cancel();w=PdfWriter();w.add_page(reader.pages[i]);w.write(str(Path(out)/f"第 {i+1:04d} 页.pdf"))
            progress((n+1)*100//len(sel))
        return []
    if action in ("pdf_png","pdf_jpg"):
        import pypdfium2 as pdfium
        dpi=max(72,min(600,int(settings.get("dpi",144))))
        doc=pdfium.PdfDocument(str(path));sel=pages(settings.get("pages"),len(doc))
        try:
            for n,i in enumerate(sel):
                cancel();page=doc[i]
                try:
                    w,h=page.get_size()
                    if (w*dpi/72)*(h*dpi/72)>80_000_000:raise ValueError("PDF 页面像素过大，请降低 DPI")
                    bit=page.render(scale=dpi/72)
                    try:
                        im=bit.to_pil().copy()
                        ext="png" if action=="pdf_png" else "jpg"
                        if ext=="jpg":im=im.convert("RGB")
                        im.save(Path(out)/f"第 {i+1:04d} 页.{ext}",dpi=(dpi,dpi),quality=int(settings.get("quality",80)))
                    finally:bit.close()
                finally:page.close()
                progress((n+1)*100//len(sel))
        finally:doc.close()
        return []
    raise ValueError("未知 PDF 操作")

def safe_html(text):
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(text,"html.parser")
    for element in soup(["script","style","iframe","object","embed","link","meta","base"]):element.decompose()
    for element in soup.find_all(True):
        for k in tuple(element.attrs):
            if k.lower().startswith("on") or k in ("srcset","style","formaction"):element.attrs.pop(k,None)
            elif k in ("href","src") and not str(element.attrs[k]).startswith("#"):element.attrs.pop(k,None)
    return soup

def text_convert(path,action,out):
    from .registry import extension
    source=extension(path);text=read_text(path)
    if source=="md":
        import markdown
        rendered=markdown.markdown(text,extensions=["tables","fenced_code"])
    elif source=="html":rendered=text
    else:rendered="<pre>"+html.escape(text)+"</pre>"
    soup=safe_html(rendered)
    if action=="html":result='<!doctype html>\n<meta charset="utf-8">\n'+str(soup)
    elif action=="txt":result=soup.get_text("\n",strip=False)
    elif action=="md":
        from markdownify import markdownify
        result=markdownify(str(soup),heading_style="ATX")
    else:raise ValueError("不支持的文字格式")
    Path(out).write_text(result,encoding="utf-8")
    return ["文本格式转换不保证原始版式完全一致"]

def normalize(value):
    from datetime import date,datetime,time
    budget=[MAX_NODES]
    active=set()
    def visit(v,depth):
        budget[0]-=1
        if budget[0]<0 or depth>64:raise ValueError("结构过于复杂或包含递归引用")
        if v is None or isinstance(v,(str,bool,int)):return v
        if isinstance(v,float):
            if not math.isfinite(v):raise ValueError("不支持非有限数值")
            return v
        if isinstance(v,(date,datetime,time)):return v.isoformat()
        if isinstance(v,(dict,list,tuple)):
            ident=id(v)
            if ident in active:raise ValueError("拒绝循环引用")
            active.add(ident)
            try:
                if isinstance(v,dict):
                    out={}
                    for k,n in v.items():
                        key=str(k)
                        if key in out:raise ValueError("数据键转换后发生冲突")
                        out[key]=visit(n,depth+1)
                    return out
                return [visit(n,depth+1) for n in v]
            finally:active.remove(ident)
        raise ValueError("不支持此数据类型")
    return visit(value,0)

def unique_headers(values):
    keys=[]
    for i,v in enumerate(values):
        base=str(v).strip() if v is not None and str(v).strip() else f"列{i+1}"
        key=base;n=2
        while key in keys:key=f"{base}_{n}";n+=1
        keys.append(key)
    return keys

def row_records(rows):
    it=iter(rows)
    keys=unique_headers(next(it,[]));out=[]
    for row in it:
        if len(row)>len(keys):
            for i in range(len(keys),len(row)):
                k=f"列{i+1}"
                while k in keys:k+="_"
                keys.append(k)
        out.append(dict(zip(keys,row)))
        if len(out)*max(1,len(keys))>MAX_NODES:raise ValueError("表格数据超过 40 万单元格，请分批转换")
    return out

def xml_decode(path):
    from defusedxml.ElementTree import fromstring
    root=fromstring(read_text(path))
    def own(node,depth=0):
        if depth>64:raise ValueError("XML 嵌套层数过深")
        kind=node.attrib.get("type")
        if kind=="object":return {e.attrib["key"]:own(e,depth+1) for e in node}
        if kind=="array":return [own(e,depth+1) for e in node]
        if kind=="string":return node.text or ""
        if kind=="null":return None
        if kind=="boolean":return node.text=="true"
        if kind=="number":return json.loads(node.text or "0")
        raise ValueError("无法解析数据 XML")
    def natural(node,depth=0):
        if depth>64:raise ValueError("XML 嵌套层数过深")
        return {"tag":node.tag,"attributes":dict(node.attrib),"text":node.text or "","children":[natural(e,depth+1) for e in node]}
    return own(root) if root.tag=="qingyan-data" and "type" in root.attrib else natural(root)

def data_read(path,settings):
    from .registry import extension
    kind=extension(path);warnings=[]
    if kind=="tsv":
        result=row_records(csv.reader(io.StringIO(read_text(path),newline=""),delimiter="\t"))
    elif kind=="csv":
        text=read_text(path)
        try:dialect=csv.Sniffer().sniff(text[:8192],delimiters=",;\t")
        except csv.Error:dialect=csv.excel
        result=row_records(csv.reader(io.StringIO(text,newline=""),dialect))
    elif kind in ("xlsx","xlsm"):
        import openpyxl
        # Read workbook, not formulas or hyperlinks over the network.
        import zipfile
        with zipfile.ZipFile(path) as archive:
            rows=archive.infolist()
            if len(rows)>50000 or sum(i.file_size for i in rows)>512*1024**2:raise ValueError("XLSX 解压体积超出安全限制")
        wb=openpyxl.load_workbook(path,read_only=True,data_only=False,keep_links=False)
        try:
            sheet=str(settings.get("sheet") or "")
            if sheet and sheet not in wb.sheetnames:raise ValueError("没有指定的工作表")
            if sheet:result=row_records(wb[sheet].iter_rows(values_only=True))
            else:
                names=wb.sheetnames
                if len(names)==1:result=row_records(wb[names[0]].iter_rows(values_only=True))
                else:result={n:row_records(wb[n].iter_rows(values_only=True)) for n in names};warnings.append("保留所有工作表；转 CSV 请指定单一工作表")
        finally:wb.close()
    elif kind=="json":
        result=json.loads(read_text(path),parse_constant=lambda _:(_ for _ in ()).throw(ValueError("非法非有限数值")))
    elif kind=="jsonl":
        result=[json.loads(line,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("非法非有限数值"))) for line in read_text(path).splitlines() if line.strip()]
    elif kind=="yaml":
        import yaml
        result=yaml.safe_load(read_text(path))
    elif kind=="toml":
        import tomllib
        result=tomllib.loads(read_text(path))
    elif kind=="xml":result=xml_decode(path)
    else:raise ValueError("未知数据格式")
    return normalize(result),warnings

def table(data):
    if isinstance(data,dict):data=[data]
    if not isinstance(data,list):data=[{"value":data}]
    records=[v if isinstance(v,dict) else {"value":v} for v in data]
    keys=list(dict.fromkeys(k for row in records for k in row))
    def value(v):
        if isinstance(v,(dict,list)):return json.dumps(v,ensure_ascii=False,separators=(",",":"))
        return v
    return keys,[[value(r.get(k)) for k in keys] for r in records]

def data_write(data,action,out,settings):
    warnings=[]
    if action=="json":Path(out).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    elif action=="jsonl":
        records=data if isinstance(data,list) else [data]
        Path(out).write_text("".join(json.dumps(row,ensure_ascii=False,allow_nan=False)+"\n" for row in records),encoding="utf-8")
    elif action=="yaml":
        import yaml
        Path(out).write_text(yaml.safe_dump(data,allow_unicode=True,sort_keys=False),encoding="utf-8")
    elif action=="toml":
        import tomli_w
        d=data if isinstance(data,dict) else {"items":data}
        try:Path(out).write_bytes(tomli_w.dumps(d).encode())
        except (TypeError,ValueError):raise ValueError("TOML 不能表示这些空值或混合数据，请选择 JSON/YAML")
    elif action=="xml":
        from xml.etree.ElementTree import Element,SubElement,ElementTree
        def encode(node,v):
            if isinstance(v,dict):
                node.set("type","object")
                for k,item in v.items():encode(SubElement(node,"entry",key=k),item)
            elif isinstance(v,list):
                node.set("type","array")
                for item in v:encode(SubElement(node,"item"),item)
            else:
                node.set("type","null" if v is None else "boolean" if isinstance(v,bool) else "number" if isinstance(v,(int,float)) else "string")
                if v is not None:node.text=("true" if v else "false") if isinstance(v,bool) else str(v)
        root=Element("qingyan-data");encode(root,data);ElementTree(root).write(out,encoding="utf-8",xml_declaration=True)
    elif action in ("csv","tsv","xlsx"):
        nested=isinstance(data,dict) and data and all(isinstance(v,list) and all(isinstance(r,dict) for r in v) for v in data.values())
        if action in ("csv","tsv"):
            if nested and len(data)>1:raise ValueError("CSV/TSV 仅支持一个工作表，请在设置中指定工作表")
            if nested:data=next(iter(data.values()))
            keys,rows=table(data)
            with open(out,"w",encoding="utf-8-sig",newline="") as f:
                w=csv.writer(f,delimiter="\t" if action=="tsv" else ",")
                # Prevent spreadsheet formula execution when a CSV is later opened.
                def safe(v):
                    if isinstance(v,str) and v.lstrip(" \t\r\n").startswith(("=","+","-","@")):return "'"+v
                    return v
                w.writerow([safe(k) for k in keys]);w.writerows([[safe(v) for v in row] for row in rows])
            warnings.append("嵌套值以 JSON 文本保存；公式样式文本加引号保护")
        else:
            import openpyxl
            wb=openpyxl.Workbook(write_only=True)
            groups=data.items() if nested else [("数据",data)]
            for name,group in groups:
                title=re.sub(r"[\[\]:*?/\\]","_",str(name))[:31] or "数据"
                base=title;n=2
                while title in wb.sheetnames:title=base[:28]+str(n);n+=1
                ws=wb.create_sheet(title)
                keys,rows=table(group)
                if len(keys)>16384 or len(rows)>1048575:raise ValueError("超出 XLSX 行列限制")
                for row in [keys]+rows:
                    line=[]
                    for v in row:
                        cell=openpyxl.cell.WriteOnlyCell(ws,value=v)
                        if isinstance(v,str):cell.data_type="s"
                        line.append(cell)
                    ws.append(line)
            wb.save(out);warnings.append("公式作为文本保留；嵌套值以 JSON 文本保存")
    else:raise ValueError("未知数据输出格式")
    return warnings
