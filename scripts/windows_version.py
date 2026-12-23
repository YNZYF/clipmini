"""Write the current release metadata for PyInstaller."""
from pathlib import Path

version = Path("VERSION").read_text(encoding="utf-8").strip()
numbers = (*map(int, version.split(".")), 0)
name = f"轻延-v{version}-Windows-x64.exe"
Path("build").mkdir(exist_ok=True)
Path("build/version.txt").write_text(f"""
VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers},
    mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
  kids=[StringFileInfo([StringTable('080404B0', [
    StringStruct('FileDescription', '轻延'),
    StringStruct('ProductName', '轻延'),
    StringStruct('OriginalFilename', '{name}'),
    StringStruct('ProductVersion', '{version}'),
    StringStruct('FileVersion', '{version}')
  ])]), VarFileInfo([VarStruct('Translation',[2052,1200])])]
)
""", encoding="utf-8")
