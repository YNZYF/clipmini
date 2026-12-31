"""Paired exact local search/recovery benchmark. Synthetic data; no uploads here."""
import sys,time,json,statistics
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path.cwd();sys.path.insert(0,str(ROOT))
from PySide6.QtWidgets import QApplication
from clipmini_qt.store import Store,Workspace
from clipmini_qt.controller import Controller
from clipmini_qt.diagnostics import configure
from scripts.qy47_nav_profile import seed
from scripts.qy53_lean_profile import private_ws,stats

def run(fn,n):
    durations=[];last=None
    for _ in range(n):
        before=time.perf_counter();last=fn();durations.append((time.perf_counter()-before)*1000)
    return stats(durations),last

def main():
    app=QApplication.instance() or QApplication([]);app.setQuitOnLastWindowClosed(False)
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        d=Path(tmp);store=Store(d/"store.sqlite",d/"none");work=Workspace(store);seed(store,work,d)
        history=list(store.data["history"])
        for i in range(40):history[i]=("合成长文片段 "*1800)+f" QY-MATCH-TAIL-{i:02}"
        store.commit(dict(store.data,history=history))
        controller=Controller(work,d,configure(d));controller.poll.stop();controller.cloud.pair=None
        f=controller.tools
        before=private_ws()
        a,cold=run(lambda:f.versions(""),1)
        b,warm=run(lambda:f.versions(""),15)
        c,historical=run(lambda:f.versions("自然换行"),15)
        dstat,results=run(lambda:f.search("QY-MATCH-TAIL","剪贴板"),15)
        assert len(cold)==len(warm)==len(historical)==150
        assert len(results)==40
        assert {f.resultText("剪贴板",r["value"]) for r in results}==set(history[:40])
        payload=len(json.dumps(results,ensure_ascii=False).encode())
        result=dict(candidate=(ROOT/"clipmini_qt/qml/SearchPreview.qml").exists(),cold_recovery=a,warm_recovery=b,full_history_search=c,long_clip_search=dstat,search_payload_bytes=payload,full_clip_chars=sum(map(len,history[:40])),private_before=before,private_after=private_ws())
        Path(sys.argv[1]).resolve().write_text(json.dumps(result,indent=2),encoding="utf8")
        print("SEARCH-RECOVERY "+json.dumps(result,ensure_ascii=False),flush=True)
        controller.conversion.stop();controller.services.stop();controller.desktop.stop();controller.desktopPins.beginShutdown()
        controller.poll.stop();controller.draftTimer.stop();controller.stopCleanup()
        controller.clipboard.dataChanged.disconnect(controller.capture)
        controller.tools._temp.cleanup();store.close()
        for handler in controller.log.handlers[:]:handler.close();controller.log.removeHandler(handler)
if __name__=="__main__":main()
