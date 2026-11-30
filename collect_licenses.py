# QuickKing 快捷王
# Copyright (C) 2026 QuickKing contributors
# SPDX-License-Identifier: GPL-3.0-only
"""打包後收集授權條款（由 build.bat 呼叫）：
把 QuickKing 的 LICENSE、THIRD-PARTY-NOTICES.md，以及實際被打包進去的每個元件的授權檔，
複製到 dist\\QuickKing\\licenses\\，對外散布時就附上了所有必要的授權聲明。

用法：python collect_licenses.py <build 資料夾> <dist 資料夾> <ffmpeg.exe>
要收錄哪些套件，是從 PyInstaller 這次的分析結果（PYZ-00.toc）與 dist 內容推算的，元件增減時會自動跟著變。"""

import importlib.metadata as md
import re
import shutil
import subprocess
import sys
from pathlib import Path

LICENSE_NAMES = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.IGNORECASE)


def bundled_distributions(build_dir: Path, dist_dir: Path) -> set[str]:
    pkg2dist = md.packages_distributions()
    names = set()
    toc = build_dir / "PYZ-00.toc"
    if toc.exists():
        names |= set(re.findall(r"\('([A-Za-z0-9_]+)(?:\.[^']*)?',", toc.read_text(encoding="utf-8")))
    internal = dist_dir / "_internal"
    if internal.exists():
        names |= {p.name.split(".")[0] for p in internal.iterdir()}
    dists = {d for n in names for d in pkg2dist.get(n, [])}
    if (internal / "PyQt6" / "Qt6").exists():
        dists.add("PyQt6-Qt6")                      # Qt 本體的 DLL（套件裡沒有可 import 的模組）
    return dists


def license_files(dist: md.Distribution) -> list[Path]:
    """優先用 .dist-info 裡的授權檔；沒有的話（例如 onnxruntime）改找套件資料夾第一層的 LICENSE、ThirdPartyNotices"""
    in_meta, in_package = [], []
    for f in dist.files or []:
        rel = Path(str(f))
        if not (LICENSE_NAMES.search(rel.name) or rel.name.lower().startswith("thirdpartynotices")):
            continue
        p = Path(dist.locate_file(f))
        if not p.is_file():
            continue
        if ".dist-info" in str(f):
            in_meta.append(p)
        elif len(rel.parts) <= 2:
            in_package.append(p)
    return in_meta or in_package


def main() -> int:
    build_dir, dist_dir, ffmpeg = Path(sys.argv[1]), Path(sys.argv[2]), str(Path(sys.argv[3]).resolve())
    root = Path(__file__).resolve().parent
    out = dist_dir / "licenses"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for name in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
        shutil.copyfile(root / name, dist_dir / name)

    missing = []
    for name in sorted(bundled_distributions(build_dir, dist_dir), key=str.lower):
        try:
            dist = md.distribution(name)
        except md.PackageNotFoundError:
            continue
        files = license_files(dist)
        folder = out / f"{dist.metadata['Name']}-{dist.version}"
        folder.mkdir(exist_ok=True)
        lic = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
        (folder / "LICENSE-SUMMARY.txt").write_text(
            f"{dist.metadata['Name']} {dist.version}\n授權：{lic.strip()[:200] or '見授權檔'}\n"
            f"網址：{dist.metadata.get('Home-page') or ''}\n", encoding="utf-8")
        for f in files:
            shutil.copyfile(f, folder / f.name)
        if not files:
            missing.append(name)

    # Python 本身
    py_license = Path(sys.base_prefix) / "LICENSE.txt"
    if py_license.exists():
        (out / "Python").mkdir(exist_ok=True)
        shutil.copyfile(py_license, out / "Python" / "LICENSE.txt")

    # FFmpeg（GPL：附上授權條款，以及這個版本的原始碼取得方式）
    ff = out / "FFmpeg"
    ff.mkdir(exist_ok=True)
    flags = dict(capture_output=True, text=True, encoding="utf-8", errors="ignore",
                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    (ff / "LICENSE.txt").write_text(subprocess.run([ffmpeg, "-hide_banner", "-L"], **flags).stdout, encoding="utf-8")
    version = subprocess.run([ffmpeg, "-hide_banner", "-version"], **flags).stdout
    first = version.splitlines()[0] if version else "ffmpeg"
    m = re.search(r"ffmpeg version (\d+(?:\.\d+)*)", first)
    tarball = f"https://ffmpeg.org/releases/ffmpeg-{m.group(1)}.tar.xz" if m else "https://ffmpeg.org/download.html"
    (ff / "SOURCE.txt").write_text(
        f"{first}\n\n"
        "ffmpeg.exe 以 GNU GPL v3 授權（含 libx264、libx265 等 GPL 元件），QuickKing 以命令列呼叫它。\n"
        f"這個版本的 FFmpeg 原始碼：{tarball}\n"
        "這份執行檔的建置來源與其中各函式庫的原始碼連結：https://www.gyan.dev/ffmpeg/builds/\n\n"
        "完整建置設定：\n" + version, encoding="utf-8")

    print(f"      Licenses collected: {sum(1 for _ in out.iterdir())} components -> {out}")
    if missing:
        print("      (no license file shipped in package metadata: " + ", ".join(missing) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
