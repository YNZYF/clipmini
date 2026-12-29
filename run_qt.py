import sys

def main():
    if len(sys.argv)>1 and sys.argv[1]=="--conversion-worker":
        from clipmini_qt.conversion.worker import run
        return run(sys.argv[2:])
    from clipmini_qt.__main__ import main as launch
    return launch()

if __name__=="__main__":
    raise SystemExit(main())
