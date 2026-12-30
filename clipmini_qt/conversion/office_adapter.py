"""Optional, independently installed local office engines. Never import/open Office on desktop startup."""
from pathlib import Path
import os,shutil,tempfile,zipfile,re,hashlib,json
from xml.etree.ElementTree import Element,SubElement,ElementTree
from .registry import local_file,extension,OFFICE_ACTIONS,OFFICE_CALC,OFFICE_IMPRESS,SHEETS,PRESENTATIONS,HWP_ACTIONS
from .tools import run_program

MAX_OFFICE=128*1024**2
MAX_EXPANDED=512*1024**2
# Exact official rhwp v0.9.3 x64 executables, obtained from upstream SHA-pinned archives.
RHWP_DIGESTS={"nt":"2dbc20c86fdf8aa2f7b1309fa197eab79d226c55a30ba8f414955a06cb67c0e7",
              "posix":"988340af8f5ac4f5419340e1f905e4766d5583e0a14951d7a5a0eacc4b4b25db"}
def rhwp_env(parent):
    env=dict(os.environ)
    env["RHWP_WEBFONT_OFFLINE"]="1"
    env["RHWP_WEBFONT_CACHE"]=str(parent/"offline-font-cache")
    # Offline switch is the documented v0.9.3 policy; proxy is a second precaution.
    for k in ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","http_proxy","https_proxy","all_proxy"):env[k]="http://127.0.0.1:9"
    env["NO_PROXY"]="";env["no_proxy"]=""
    return env

def check_rhwp(exe):
    with Path(exe).open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!=RHWP_DIGESTS.get(os.name):raise ValueError("请选择官方 rhwp v0.9.3 Windows x64（哈希未匹配），不运行未知引擎")


def engine_path(settings,name):
    """Probe explicit user-selected or conventional installation files, not shell search on Windows."""
    explicit=settings.get("office_path" if name=="office" else "rhwp_path","")
    names=("soffice.com","soffice.exe") if os.name=="nt" and name=="office" else ("rhwp.exe",) if os.name=="nt" else ("soffice",) if name=="office" else ("rhwp",)
    if explicit:
        p=Path(explicit)
        if p.name.casefold() not in names or not local_file(p):return None
        if name=="office" and os.name=="nt" and local_file(p.with_name("soffice.com")):return str(p.with_name("soffice.com"))
        return str(p)
    roots=[]
    if os.name=="nt":
        for key in ("ProgramFiles","ProgramFiles(x86)","ProgramW6432"):
            if os.environ.get(key):roots.append(Path(os.environ[key]))
        if os.environ.get("LOCALAPPDATA"):roots.append(Path(os.environ["LOCALAPPDATA"])/"Programs")
        sub=Path("LibreOffice")/"program" if name=="office" else Path("rhwp")
        for root in roots:
            for n in names:
                p=root/sub/n
                if local_file(p):return str(p)
    else:
        # POSIX is for local dev/test; do not search a current-directory entry.
        path=shutil.which(names[0])
        if path:
            p=Path(path).resolve()
            if local_file(p):return str(p)
    return None

def available(settings):
    return bool(engine_path(settings,"office")),bool(engine_path(settings,"rhwp"))

def office_profile(directory):
    # LibreOffice public configuration schema: explicitly deny macros and link updates.
    # New per-job profile, no trusted user paths, no user profile or extension inheritance.
    ns="http://openoffice.org/2001/registry"
    from xml.etree.ElementTree import register_namespace
    register_namespace("oor",ns)
    s="/org.openoffice.Office.Common/Security/Scripting"
    values=[(s,"MacroSecurityLevel","3"),(s,"DisableMacrosExecution","true"),(s,"SecureURL",""),(s,"BlockUntrustedRefererLinks","true"),
            ("/org.openoffice.Office.Writer/Content/Update","Link","2"),
            ("/org.openoffice.Office.Calc/Content/Update","Link","1"),
            ("/org.openoffice.Office.Writer/Filter/Import/VBA","Executable","false"),
            ("/org.openoffice.Office.Calc/Filter/Import/VBA","Executable","false"),
            ("/org.openoffice.Inet/Settings","ooInetProxyType","2"),
            ("/org.openoffice.Inet/Settings","ooInetHTTPProxyName","127.0.0.1"),
            ("/org.openoffice.Inet/Settings","ooInetHTTPProxyPort","9"),
            ("/org.openoffice.Inet/Settings","ooInetHTTPSProxyName","127.0.0.1"),
            ("/org.openoffice.Inet/Settings","ooInetHTTPSProxyPort","9"),
            ("/org.openoffice.Inet/Settings","ooInetNoProxy","")]
    root=Element("{"+ns+"}items")
    for group,key,value in values:
        el=SubElement(root,"item",{"{"+ns+"}path":group})
        prop=SubElement(el,"prop",{"{"+ns+"}name":key,"{"+ns+"}op":"fuse"})
        if key=="SecureURL":prop.set("{"+ns+"}type","oor:string-list")
        SubElement(prop,"value").text=value
    f=directory/"user"/"registrymodifications.xcu";f.parent.mkdir(parents=True)
    ElementTree(root).write(f,encoding="utf-8",xml_declaration=True)

def check_package(path):
    """Reject external data-bearing relationships and active links before conversion.
    Source is never extracted into the original directory."""
    from defusedxml.ElementTree import fromstring
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>50000 or sum(x.file_size for x in infos)>MAX_EXPANDED:
            raise ValueError("办公文件解压体积超过安全上限")
        for member in infos:
            n=member.filename.casefold()
            if member.flag_bits&1:raise ValueError("加密办公文件请先在本机解除密码")
            if n.endswith(".rels") or n in ("content.xml","settings.xml"):
                if member.file_size>32*1024**2:raise ValueError("办公关系表过大")
                el=fromstring(z.read(member))
                for e in el.iter():
                    if e.attrib.get("TargetMode","").casefold()=="external":
                        if not e.attrib.get("Type","").endswith("/hyperlink"):raise ValueError("文档含外部数据或链接对象，请先断开链接")
                    for k,v in e.attrib.items():
                        if k.endswith("}href") and ("://" in v or v.startswith(("file:","//","\\\\"))):
                            if e.tag.split("}")[-1]!="a":raise ValueError("文档含外部资源")
                        if k.endswith("}formula") and re.search(r"\b(?:WEBSERVICE|DDE|RTD|HYPERLINK)\s*\(",v,re.I):raise ValueError("拒绝外部数据公式")
            elif n.startswith("xl/worksheets/") and n.endswith(".xml"):
                if member.file_size>32*1024**2:raise ValueError("工作表过大")
                el=fromstring(z.read(member))
                for e in el.iter():
                    if e.tag.split("}")[-1]=="f" and re.search(r"\b(?:WEBSERVICE|DDE|RTD|HYPERLINK)\s*\(|\[[^\]]+\]",e.text or "",re.I):raise ValueError("拒绝外部数据公式")
            elif n.startswith(("xl/externallinks/","xl/querytables/","xl/connections.xml")):
                raise ValueError("文档含外部数据连接，请先断开")
    return True

def office_filter(kind,action):
    target=OFFICE_ACTIONS[action]
    family="calc" if kind in SHEETS else "impress" if kind in PRESENTATIONS else "writer"
    if target=="pdf":return "pdf",f"pdf:{family}_pdf_Export"
    filters={"doc":"MS Word 97","docx":"MS Word 2007 XML","odt":"writer8","rtf":"Rich Text Format","txt":"Text (encoded):UTF8",
             "xls":"MS Excel 97","xlsx":"Calc MS Excel 2007 XML","ods":"calc8",
             "ppt":"MS PowerPoint 97","pptx":"Impress MS PowerPoint 2007 XML","odp":"impress8",
             "csv":"Text - txt - csv (StarCalc):44,34,76","tsv":"Text - txt - csv (StarCalc):9,34,76"}
    ext="csv" if target=="tsv" else target
    return ext,ext+":"+filters[target]

def office_convert(path,action,out,settings,cancel,progress):
    exe=engine_path(settings,"office")
    if not exe:raise ValueError("需要本机安装 LibreOffice；请在转换设置中选择可信的 soffice.exe")
    path=Path(path);kind=extension(path)
    if path.stat().st_size>MAX_OFFICE:raise ValueError("办公文件超过 128 MiB，请分批")
    with tempfile.TemporaryDirectory(prefix="QY-office-") as tmp:
        root=Path(tmp);output=root/"output";output.mkdir()
        profile=root/"isolated-profile";office_profile(profile)
        if kind in ("docx","docm","xlsx","xlsm","pptx","pptm","odt","ods","odp"):check_package(path)
        cancel()
        source=root/("source."+kind)
        if kind in ("csv","tsv"):
            from .doc_adapter import data_read,data_write
            data,_=data_read(path,settings);source=root/"source.xlsx"
            data_write(data,"xlsx",source,settings);kind="xlsx"
        elif action=="pdf_pptx_images":
            from .pdf_slides import convert
            source=root/"source.odp";convert(path,source,settings,cancel,lambda n:progress(n//2));kind="odp"
        elif kind in ("txt","md","html"):
            from .text_packages import plain_text
            from .doc_adapter import read_text,safe_html
            if kind=="html":
                safe=safe_html(read_text(path))
                source.write_text('<!doctype html><meta charset="utf-8">'+str(safe),encoding="utf8")
            elif kind=="md":
                import markdown
                source=root/"source.html";source.write_text('<!doctype html><meta charset="utf-8">'+str(safe_html(markdown.markdown(read_text(path)))),encoding="utf8");kind="html"
            else:
                source=root/"source.txt";source.write_text(read_text(path),encoding="utf8");kind="txt"
        else:shutil.copyfile(path,source)
        target,filter_spec=office_filter(kind,action)
        args=[exe,"-env:UserInstallation="+profile.as_uri(),"--headless","--nologo","--nodefault","--norestore","--nofirststartwizard"]
        if kind=="txt":args.append("--infilter=Text (encoded):UTF8")
        args+=["--convert-to",filter_spec,"--outdir",str(output),str(source)]
        run_program(args,cancel,lambda x:progress(min(95,x)),cwd=root,timeout=180,env=rhwp_env(root))
        cancel();produced=output/(source.stem+"."+target)
        if not produced.is_file() or not produced.stat().st_size:raise ValueError("LibreOffice 未生成有效结果；可能为受保护或不支持的文档")
        if target=="pdf":
            from .doc_adapter import pdf_reader
            if not len(pdf_reader(produced).pages):raise ValueError("PDF 无有效页面")
        if target in ("docx","xlsx","pptx","odt","ods","odp"):
            with zipfile.ZipFile(produced) as z:
                if z.testzip() is not None:raise ValueError("办公输出包损坏")
        if target=="csv":
            # Text that looks like a formula must not execute when the exported table is opened.
            import csv
            with produced.open(encoding="utf-8-sig",newline="") as f:
                rows=csv.reader(f,delimiter="\t" if action=="office_tsv" else ",")
                with Path(out).open("w",encoding="utf-8-sig",newline="") as g:
                    w=csv.writer(g,delimiter="\t" if action=="office_tsv" else ",")
                    for row in rows:
                        cancel();w.writerow(["'"+v if v.lstrip().startswith(("=","+","-","@")) else v for v in row])
        else:shutil.copyfile(produced,out)
        progress(100)
    return (["PDF 每页为一张幻灯片图片，非可编辑文字"] if action=="pdf_pptx_images" else ["本机 LibreOffice 转换；复杂版式、字体、动画、宏和外部链接可能变化/不保留"])+(["仅导出首个工作表"] if action in ("office_csv","office_tsv") else [])

def rhwp_convert(path,action,out,settings,cancel,progress):
    exe=engine_path(settings,"rhwp")
    if not exe:raise ValueError("需要本机 rhwp 0.9.3 CLI，请在转换设置中选择可信的 rhwp 程序")
    check_rhwp(exe)
    path=Path(path)
    if path.stat().st_size>MAX_OFFICE:raise ValueError("韩文办公文件超过 128 MiB")
    if extension(path)=="hwpx":check_package(path)
    with tempfile.TemporaryDirectory(prefix="QY-hwp-") as tmp:
        parent=Path(tmp);src=parent/("source."+extension(path));shutil.copyfile(path,src)
        dest=parent/("result."+HWP_ACTIONS[action])
        # Narrow fixed commands only, no MCP, scripts, network or document-derived arguments.
        if action=="hwp_pdf":cmd=[exe,"export-pdf",str(src),"-o",str(dest)]
        elif action=="hwp_to_hwpx":cmd=[exe,"export-hwpx",str(src),str(dest),"--verify","--verify-pages"]
        elif action=="hwpx_to_hwp":cmd=[exe,"convert",str(src),str(dest),"--verify","--verify-pages"]
        elif action in ("pdf_hwpx","pdf_hwp"):
            # Official PDF import requires a separate engine confinement mode;
            # never bypass it. Here we explicitly extract existing PDF text and
            # use the scaffold API to create a NEW editable text-only document.
            from .text_packages import plain_text
            data=plain_text(src,cancel)
            paragraphs=data.splitlines()
            if len(paragraphs)>20000:raise ValueError("PDF 正文段落过多，请拆分")
            spec=parent/"text.json"
            spec.write_text(json.dumps({"version":"1","title":path.stem,"blocks":[{"type":"paragraph","text":v} for v in paragraphs]},ensure_ascii=False),encoding="utf8")
            hwpx=dest if action=="pdf_hwpx" else parent/"body.hwpx"
            create=[exe,"scaffold",str(spec),"-o",str(hwpx)]
            if action=="pdf_hwpx":cmd=create
            else:
                run_program(create,cancel,lambda n:progress(n//2),cwd=parent,timeout=180,env=rhwp_env(parent))
                cmd=[exe,"convert",str(hwpx),str(dest),"--verify","--verify-pages"]
        else:raise ValueError("未知韩文文档转换操作")
        run_program(cmd,cancel,lambda n:progress(min(n,95)),cwd=parent,timeout=180,env=rhwp_env(parent))
        cancel()
        if not dest.is_file() or not dest.stat().st_size:raise ValueError("rhwp 未生成结果")
        if action=="hwp_pdf":
            from .doc_adapter import pdf_reader
            if not len(pdf_reader(dest).pages):raise ValueError("PDF 无有效页面")
        elif action in ("hwp_to_hwpx","pdf_hwpx"):
            with zipfile.ZipFile(dest) as z:
                if not any(n.startswith("Contents/section") for n in z.namelist()) or z.testzip():raise ValueError("HWPX 输出无效")
        else:
            with dest.open("rb") as f:
                if f.read(8)!=b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":raise ValueError("HWP 输出无效")
        shutil.copyfile(dest,out);progress(100)
    return ["本机 rhwp 离线渲染/互转；字体和复杂排版仍可能变化"] + (["仅 PDF 已有文字层重排为可编辑文档，不是 OCR 或完整原版还原"] if action in ("pdf_hwpx","pdf_hwp") else [])
