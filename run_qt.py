import sys

if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--conversion-worker":
        from clipmini_qt.conversion.worker import run
        raise SystemExit(run(sys.argv[2:]))
    from clipmini_qt.__main__ import main
    raise SystemExit(main())
