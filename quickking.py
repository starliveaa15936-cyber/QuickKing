# QuickKing 快捷王 — 快捷片語貼上＋截圖＋錄影工具
# Copyright (C) 2026 QuickKing contributors
#
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even
# the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public
# License for more details. You should have received a copy of the GNU General Public License along with
# this program (LICENSE). If not, see <https://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-only

"""
QuickKing 快捷王 — 快捷片語貼上＋截圖＋錄影工具（Windows 版 v1.6，前身為 QuickPaste）

功能：
  - 系統匣常駐，雙擊圖示開啟「設定」視窗（片語、截圖／錄影快捷鍵）
  - 片語匯入／匯出：匯出全部或單一群組；匯入可合併（同名群組合併、重複略過）或取代
  - 開機自動啟動（預設開啟，系統匣右鍵可切換）；同時只會執行一個
  - 片語管理：新增／刪除／排序群組與片語，點一下快捷鍵欄位後直接按組合鍵錄製
  - 自訂快捷鍵（例如 Ctrl+1）→ 跳出片語選單 → 選擇後貼到原本的視窗
  - 片語選單可直接打字搜尋所有群組（標題、內容、群組名稱）；另有「搜尋全部片語」快捷鍵
  - 設定視窗分成片語／截圖／錄影分頁，可搜尋片語；被其他程式佔用的快捷鍵會標紅
  - 同一組只有一條片語時，按快捷鍵直接貼上
  - 主鍵盤數字列與數字鍵盤分開（Ctrl+1 vs Ctrl+Num1）
  - 快捷鍵由 Windows 直接註冊（RegisterHotKey），不會被系統移除；被其他程式佔用時會提示
  - 快捷鍵不會再傳給前景程式（例如瀏覽器的 Ctrl+1 不會切換分頁）
  - 貼上前等修飾鍵放開；貼上後自動還原剪貼簿，片語不會留在 Win+V 剪貼簿歷程
  - 錯誤記錄檔 quickking.log（系統匣右鍵可開啟）
  - 區域截圖（預設 Ctrl+Shift+X）：拖曳框選後自動複製到剪貼簿，並開啟截圖編輯視窗
  - 截圖編輯（物件式）：矩形／橢圓／箭頭／畫筆／螢光筆／馬賽克／文字，畫完可移動、調整大小、改樣式、刪除
  - 截圖分頁：所有截圖在同一個編輯視窗，各自一個分頁；「疊加到分頁」可把一張直接蓋到另一張上
  - 疊加圖片：疊加到分頁／Ctrl+V／插入檔案／拖放，可移動、等比縮放、調透明度、置頂置底
  - 螢幕錄影（預設 Ctrl+Shift+R）：先選「區域」或「整個螢幕」，可選麥克風／電腦聲音，可暫停，
    滑鼠點擊顯示波紋，攝影機畫中畫；錄完可預覽、剪頭去尾，存成 MP4 或 GIF
  - 文字辨識：RapidOCR（PP-OCRv6，離線，繁體中文準確）為主，Windows 內建 OCR 為備用
  - 捲動截圖：自動捲動並拼接成長圖

需求：Python 3.10+
安裝：pip install PyQt6 soundcard numpy imageio-ffmpeg rapidocr onnxruntime winrt-runtime winrt-Windows.Media.Ocr
      winrt-Windows.Globalization winrt-Windows.Graphics.Imaging winrt-Windows.Storage.Streams
      winrt-Windows.Foundation winrt-Windows.Foundation.Collections
錄影用的 FFmpeg 由 imageio-ffmpeg 提供；也可改放 ffmpeg.exe 在 quickking.py 同一個資料夾
執行：pythonw quickking.py（或 python quickking.py）
設定：同資料夾下的 snippets.json（第一次執行會自動產生空白設定，片語在設定視窗新增）
"""

import copy
import ctypes
import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from collections import deque
from ctypes import wintypes
from dataclasses import dataclass, field
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import (QUrl, QByteArray, QDateTime, QEvent, QMimeData, QObject, QPoint, QPointF, QRect, QRectF, QSize,
                          QStandardPaths, Qt, QTimer, pyqtSignal)
from PyQt6.QtGui import (QAction, QActionGroup, QColor, QCursor, QFont, QFontMetrics, QGuiApplication, QIcon, QImage,
                         QKeySequence, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap, QPolygonF,
                         QShortcut, QTextCursor, QTransform)
from PyQt6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox,
                             QProgressDialog, QRadioButton, QSlider, QFileDialog, QFormLayout, QGraphicsItem, QGridLayout, QGroupBox,
                             QInputDialog, QStyleOptionGraphicsItem,
                             QGraphicsScene, QGraphicsTextItem, QGraphicsView, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton,
                             QStyle, QStyledItemDelegate,
                             QSpinBox, QSplitter, QSystemTrayIcon, QTabWidget, QToolButton, QToolTip,
                             QVBoxLayout, QWidget)

APP_NAME = "QuickKing"                  # 內部識別用：開機啟動項目、防重複執行、資料夾名稱
APP_TITLE = "QuickKing 快捷王"          # 顯示給使用者看的名稱
LEGACY_NAME = "QuickPaste"              # 舊版名稱：第一次啟動時沿用它的設定、移除它的開機啟動
APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
VERSION = "1.6"

log = logging.getLogger(APP_NAME)
LOG_PATH: Path | None = None


def _writable_dir() -> Path:
    """記錄檔放在程式資料夾；沒有寫入權限時改放 %LOCALAPPDATA%\\QuickKing"""
    candidates = [APP_DIR, Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME]
    for d in candidates:
        try:
            d.mkdir(parents=True, exist_ok=True)
            probe = d / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return d
        except OSError:
            continue
    return Path(tempfile.gettempdir())


def setup_logging() -> None:
    """寫入 quickking.log（最多 1MB × 4 份）；沒被攔到的例外也記下來，而且不會讓程式直接當掉"""
    global LOG_PATH
    LOG_PATH = _writable_dir() / "quickking.log"
    handler = RotatingFileHandler(LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(threadName)s: %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)

    def excepthook(exc_type, exc, tb):
        log.error("未處理的例外", exc_info=(exc_type, exc, tb))

    def thread_excepthook(args):
        name = args.thread.name if args.thread else "?"
        log.error(f"執行緒 {name} 發生未處理的例外", exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = excepthook
    threading.excepthook = thread_excepthook


def _config_path() -> Path:
    """設定檔放在程式資料夾；裝在 Program Files 之類沒有寫入權限的地方時，改放 %LOCALAPPDATA%\\QuickKing，
    並把程式資料夾裡原本的 snippets.json 複製過去當起點（否則改了設定也存不起來）"""
    local = APP_DIR / "snippets.json"
    folder = _writable_dir()
    if folder == APP_DIR:
        return local
    target = folder / "snippets.json"
    if not target.exists() and local.exists():
        try:
            shutil.copyfile(local, target)
        except OSError:
            pass
    return target


CONFIG_PATH = _config_path()

DEFAULT_SCREENSHOT_HOTKEY = "ctrl+shift+x"
DEFAULT_RECORD_HOTKEY = "ctrl+shift+r"
ACTION_SCREENSHOT = "screenshot"
ACTION_RECORD = "record"
ACTION_DELAY_SHOT = "delay_screenshot"
ACTION_OCR = "ocr"
ACTION_SCROLL_SHOT = "scroll_screenshot"
ACTION_SEARCH = "search_snippets"
DELAY_CHOICES = (3, 5, 10)

DEFAULT_CONFIG = {
    "version": 1,
    "settings": {"screenshot_hotkey": DEFAULT_SCREENSHOT_HOTKEY, "record_hotkey": DEFAULT_RECORD_HOTKEY},
    "groups": [],      # 不內建任何片語，第一次執行時由使用者在設定視窗自己新增
}


# ─────────────────────────── 快捷鍵定義 ───────────────────────────

MODIFIER_ALIASES = {"ctrl": "ctrl", "control": "ctrl", "shift": "shift", "alt": "alt", "win": "win"}
MODIFIER_ORDER = ["ctrl", "shift", "alt", "win"]
MODIFIER_VKS = {0x10, 0x11, 0x12, 0x14, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}


def _build_key_table() -> dict[str, int]:
    """按鍵名稱 → Windows 虛擬鍵碼（VK）"""
    table: dict[str, int] = {}
    for d in range(10):
        table[str(d)] = 0x30 + d          # 主鍵盤上方數字列
        table[f"num{d}"] = 0x60 + d       # 右側數字鍵盤
    for i in range(26):
        table[chr(ord("a") + i)] = 0x41 + i
    for n in range(1, 25):
        table[f"f{n}"] = 0x6F + n
    table.update({
        "space": 0x20, "tab": 0x09, "enter": 0x0D,
        "`": 0xC0, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, "\\": 0xDC,
        ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF,
    })
    return table


KEY_TABLE = _build_key_table()
VK_TO_NAME = {vk: name for name, vk in KEY_TABLE.items()}


def is_function_key(name: str) -> bool:
    """F1~F24 才可以不搭修飾鍵（注意字母 F 本身不算，否則單按 F 就會被全域攔截）"""
    return re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", name) is not None


@dataclass(frozen=True)
class Hotkey:
    mods: frozenset
    vk: int
    label: str = field(compare=False)


def parse_hotkey(text: str) -> Hotkey:
    parts = [p.strip().lower() for p in str(text).split("+")]
    if any(not p for p in parts):
        raise ValueError(f"快捷鍵格式錯誤：「{text}」")
    *mod_parts, key = parts

    mods = set()
    for m in mod_parts:
        if m not in MODIFIER_ALIASES:
            raise ValueError(f"快捷鍵「{text}」中有未知的修飾鍵「{m}」（可用：ctrl / shift / alt / win）")
        mods.add(MODIFIER_ALIASES[m])

    if key not in KEY_TABLE:
        raise ValueError(f"快捷鍵「{text}」中有不支援的按鍵「{key}」")
    if not mods and not is_function_key(key):
        raise ValueError(f"快捷鍵「{text}」至少要搭配一個修飾鍵（F1~F24 除外）")

    return Hotkey(frozenset(mods), KEY_TABLE[key], text)


def format_hotkey(text: str) -> str:
    """ctrl+num1 → Ctrl+Num1（顯示用）"""
    if not text:
        return ""
    return "+".join(p.strip().capitalize() for p in text.split("+"))


# ─────────────────────────── 設定檔 ───────────────────────────

@dataclass
class Snippet:
    title: str
    text: str


@dataclass
class Group:
    name: str
    hotkey: Hotkey
    items: list[Snippet]


@dataclass
class Config:
    groups: list[Group]
    screenshot: Hotkey | None   # None = 停用截圖
    record: Hotkey | None       # None = 停用錄影
    autostart: bool = True
    delay_shot: Hotkey | None = None   # 延遲截圖（預設不設定）
    delay_seconds: int = 3
    ocr: Hotkey | None = None          # 文字辨識（預設不設定）
    scroll_shot: Hotkey | None = None  # 捲動截圖（預設不設定）
    search: Hotkey | None = None       # 搜尋全部片語（預設不設定）


def auto_title(text: str, limit: int = 30) -> str:
    stripped = text.strip()
    first = stripped.splitlines()[0] if stripped else ""
    return first if len(first) <= limit else first[:limit] + "…"


CAMERA_POSITIONS = {"br": ("右下", "main_w-overlay_w-16:main_h-overlay_h-16"),
                    "bl": ("左下", "16:main_h-overlay_h-16"),
                    "tr": ("右上", "main_w-overlay_w-16:16"),
                    "tl": ("左上", "16:16")}


def _clamp_int(value, low: int, high: int, default: int) -> int:
    try:
        return min(high, max(low, int(value)))
    except (TypeError, ValueError):
        return default


def normalize_raw(data) -> dict:
    """把 JSON 內容整理成固定結構：
    {"version", "settings": {"screenshot_hotkey", "record_hotkey"},
     "groups": [{"name","hotkey","items":[{"title","text"}]}]}"""
    raw_settings = data.get("settings") if isinstance(data, dict) else None
    raw_settings = raw_settings if isinstance(raw_settings, dict) else {}
    settings = {
        "screenshot_hotkey": str(raw_settings.get("screenshot_hotkey", DEFAULT_SCREENSHOT_HOTKEY) or ""),
        "record_hotkey": str(raw_settings.get("record_hotkey", DEFAULT_RECORD_HOTKEY) or ""),
        "autostart": bool(raw_settings.get("autostart", True)),
        "delay_screenshot_hotkey": str(raw_settings.get("delay_screenshot_hotkey", "") or ""),
        "screenshot_delay": _clamp_int(raw_settings.get("screenshot_delay", 3), 1, 30, 3),
        "record_mic": bool(raw_settings.get("record_mic", True)),
        "record_system": bool(raw_settings.get("record_system", True)),
        "record_clicks": bool(raw_settings.get("record_clicks", True)),
        "record_mic_device": str(raw_settings.get("record_mic_device", "") or ""),
        "ocr_hotkey": str(raw_settings.get("ocr_hotkey", "") or ""),
        "scroll_hotkey": str(raw_settings.get("scroll_hotkey", "") or ""),
        "search_hotkey": str(raw_settings.get("search_hotkey", "") or ""),
        "camera_device": str(raw_settings.get("camera_device", "") or ""),
        "camera_position": raw_settings.get("camera_position", "br")
        if raw_settings.get("camera_position") in CAMERA_POSITIONS else "br",
        "camera_size": _clamp_int(raw_settings.get("camera_size", 25), 10, 50, 25),
    }

    groups = []
    raw_groups = data.get("groups", []) if isinstance(data, dict) else []
    for g in raw_groups:
        if not isinstance(g, dict):
            continue
        items = []
        for it in g.get("items", []):
            if isinstance(it, str):
                it = {"text": it}
            if isinstance(it, dict):
                items.append({"title": str(it.get("title") or ""), "text": str(it.get("text") or "")})
        groups.append({"name": str(g.get("name") or ""), "hotkey": str(g.get("hotkey") or ""), "items": items})
    return {"version": 1, "settings": settings, "groups": groups}


def read_raw(path: Path) -> dict:
    if not path.exists():
        path.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise ValueError(f"snippets.json 格式錯誤（第 {e.lineno} 行）：{e.msg}") from e
    return normalize_raw(data)


def write_raw(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(normalize_raw(data), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def parse_config(data: dict) -> Config:
    data = normalize_raw(data)
    groups: list[Group] = []
    seen: dict[tuple, str] = {}   # (mods, vk) → 使用者看得懂的名稱，用來檢查重複

    def system_hotkey(setting: str, label: str) -> Hotkey | None:
        if not data["settings"][setting]:
            return None
        hk = parse_hotkey(data["settings"][setting])
        key = (hk.mods, hk.vk)
        if key in seen:
            raise ValueError(f"快捷鍵「{format_hotkey(hk.label)}」重複：{seen[key]}與{label}")
        seen[key] = label
        return hk

    screenshot = system_hotkey("screenshot_hotkey", "截圖功能")
    record = system_hotkey("record_hotkey", "錄影功能")
    delay_shot = system_hotkey("delay_screenshot_hotkey", "延遲截圖功能")
    ocr = system_hotkey("ocr_hotkey", "文字辨識功能")
    scroll_shot = system_hotkey("scroll_hotkey", "捲動截圖功能")
    search = system_hotkey("search_hotkey", "搜尋片語功能")

    for i, g in enumerate(data["groups"], start=1):
        name = g["name"] or f"群組 {i}"
        if not g["hotkey"]:
            raise ValueError(f"群組「{name}」還沒有設定快捷鍵")
        hk = parse_hotkey(g["hotkey"])

        key = (hk.mods, hk.vk)
        if key in seen:
            raise ValueError(f"快捷鍵「{format_hotkey(hk.label)}」重複：{seen[key]}與群組「{name}」")
        seen[key] = f"群組「{name}」"

        items = [Snippet(title=it["title"] or auto_title(it["text"]), text=it["text"])
                 for it in g["items"] if it["text"]]
        if items:
            groups.append(Group(name, hk, items))

    return Config(groups, screenshot, record, data["settings"]["autostart"], delay_shot,
                  data["settings"]["screenshot_delay"], ocr, scroll_shot, search)


def load_config(path: Path) -> Config:
    return parse_config(read_raw(path))


EXPORT_TYPE = "quickpaste-snippets"     # 沿用舊值：新舊版本匯出的片語檔可以互相匯入


def _hotkey_key(text: str) -> tuple | None:
    try:
        hk = parse_hotkey(text)
    except ValueError:
        return None
    return (hk.mods, hk.vk)


def merge_snippet_groups(existing: list[dict], incoming: list[dict], settings: dict,
                         replace: bool) -> tuple[list[dict], dict]:
    """把匯入的群組併入現有群組。
    replace=True：取代全部群組；False：合併（同名群組把新片語加進去，內容相同的略過）。
    新加入的群組若快捷鍵格式錯誤，或與現有群組／截圖／錄影衝突，會清空快捷鍵並列在 cleared。"""
    result = [] if replace else copy.deepcopy(existing)
    used = {k for k in (_hotkey_key(settings.get(s, "")) for s, _ in SYSTEM_HOTKEYS) if k}
    used |= {k for k in (_hotkey_key(g["hotkey"]) for g in result) if k}
    by_name = {g["name"]: g for g in result if g["name"]}
    stats = {"added_groups": 0, "merged_groups": 0, "added_items": 0, "skipped_items": 0, "cleared": []}

    for g in copy.deepcopy(incoming):
        items = [it for it in g["items"] if it["text"]]
        target = by_name.get(g["name"]) if g["name"] else None
        if target is not None:
            known = {it["text"] for it in target["items"]}
            for it in items:
                if it["text"] in known:
                    stats["skipped_items"] += 1
                else:
                    target["items"].append(it)
                    known.add(it["text"])
                    stats["added_items"] += 1
            stats["merged_groups"] += 1
            continue

        key = _hotkey_key(g["hotkey"]) if g["hotkey"] else None
        if g["hotkey"] and (key is None or key in used):
            stats["cleared"].append(g["name"] or "（未命名）")
            g["hotkey"] = ""
        elif key:
            used.add(key)
        g["items"] = items
        result.append(g)
        if g["name"]:
            by_name[g["name"]] = g
        stats["added_groups"] += 1
        stats["added_items"] += len(items)

    return result, stats


# ─────────────────────────── Windows 系統層 ───────────────────────────

WM_HOTKEY = 0x0312
MOD_FLAGS = {"alt": 0x0001, "ctrl": 0x0002, "shift": 0x0004, "win": 0x0008}
MOD_NOREPEAT = 0x4000                       # 按住不放不會連續觸發
VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN, VK_V = 0x10, 0x11, 0x12, 0x5B, 0x5C, 0x56
HELD_MODIFIER_VKS = (0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, VK_LWIN, VK_RWIN)   # 左右 Shift/Ctrl/Alt、Win
CLIPBOARD_RESTORE_MS = 1000                 # 貼上後多久還原原本的剪貼簿
VK_DUMMY = 0xE8                             # 未定義的按鍵：放開 Alt/Win 前先按一下，避免叫出選單列或開始功能表
INPUT_KEYBOARD, KEYEVENTF_KEYUP = 1, 0x0002


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command() -> str:
    """開機時要執行的指令：打包版直接執行 exe；原始碼版用 pythonw（不會跳出黑色視窗）"""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return f'"{pythonw if pythonw.exists() else exe}" "{Path(__file__).resolve()}"'


def read_run_value(name: str) -> str | None:
    """讀取目前使用者某個開機啟動項目的指令；沒有時回傳 None"""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            return str(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return None


def delete_run_value(name: str) -> None:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except OSError:
        pass


def _run_target_dir(cmd: str) -> Path | None:
    """開機啟動指令 → 程式所在資料夾。打包版："...\\QuickPaste.exe"；原始碼版："pythonw.exe" "...\\quickpaste.py" """
    quoted = re.findall(r'"([^"]+)"', cmd)
    target = quoted[-1] if quoted else (cmd.strip().split(" ")[0] if cmd.strip() else "")
    return Path(target).parent if target else None


def legacy_config_candidates(run_cmd: str | None) -> list[Path]:
    """舊版 QuickPaste 的設定檔可能在：開機啟動指向的程式資料夾、%LOCALAPPDATA%\\QuickPaste、隔壁的 QuickPaste 資料夾"""
    folders = []
    if run_cmd:
        d = _run_target_dir(run_cmd)
        if d is not None:
            folders.append(d)
    folders.append(Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / LEGACY_NAME)
    folders.append(APP_DIR.parent / LEGACY_NAME)
    seen, result = set(), []
    for f in folders:
        p = f / "snippets.json"
        if str(p).lower() not in seen:
            seen.add(str(p).lower())
            result.append(p)
    return result


def migrate_from_legacy(config_path: Path, run_cmd: str | None) -> Path | None:
    """從 QuickPaste 升級：沿用舊版的片語設定。回傳沿用的舊設定檔路徑（沒有沿用時回傳 None）。
    - 新設定檔還不存在 → 直接複製舊的
    - 舊版還設著開機啟動（代表這台電腦一直在用舊版），而舊設定比較新、內容不同 → 新的先備份成 .bak 再換成舊的
      （打包時 build.bat 可能放進一份比較舊的 snippets.json）"""
    try:
        target = config_path.resolve()
        candidates = legacy_config_candidates(run_cmd)
        if any(c.resolve() == target for c in candidates):   # 新版就裝在舊版資料夾：設定檔本來就是同一份，不用搬
            return None
        for src in candidates:
            if not src.exists():
                continue
            if config_path.exists():
                if run_cmd is None or src.stat().st_mtime <= config_path.stat().st_mtime \
                        or src.read_bytes() == config_path.read_bytes():
                    return None
                shutil.copy2(config_path, config_path.with_suffix(".json.bak"))
            config_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, config_path)
            return src
    except OSError as e:
        log.warning(f"沿用舊版設定失敗：{e}")
    return None


def set_autostart(enabled: bool) -> None:
    """寫入／移除目前使用者的開機啟動項目（不需要系統管理員權限）。
    每次啟動都會重寫，所以資料夾搬家後路徑也會自動更新。"""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass


_INSTANCE_MUTEX = None


def acquire_single_instance() -> str:
    """用具名 Mutex 確保同一個使用者只執行一個。回傳 "ok"、"running"（已在執行）或 "legacy"（舊版 QuickPaste 執行中）。
    同時佔住舊版的 Mutex：新舊版不會同時執行、互搶快捷鍵（之後再開舊版，它會說「已經在執行中」）"""
    global _INSTANCE_MUTEX
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k32.CreateMutexW.restype = wintypes.HANDLE
    mine = k32.CreateMutexW(None, False, f"Local\\{APP_NAME}_SingleInstance")
    if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS
        return "running"
    legacy = k32.CreateMutexW(None, False, f"Local\\{LEGACY_NAME}_SingleInstance")
    if ctypes.get_last_error() == 183:
        return "legacy"
    _INSTANCE_MUTEX = (mine, legacy)
    return "ok"


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


class Win32:
    def __init__(self):
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32")
        u = self.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.SetForegroundWindow.restype = wintypes.BOOL
        u.BringWindowToTop.argtypes = [wintypes.HWND]
        u.IsWindow.argtypes = [wintypes.HWND]
        u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        u.GetWindowThreadProcessId.restype = wintypes.DWORD
        u.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
        u.GetAsyncKeyState.argtypes = [ctypes.c_int]
        u.GetAsyncKeyState.restype = ctypes.c_short
        u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        u.MonitorFromWindow.restype = wintypes.HMONITOR
        u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
        u.GetMonitorInfoW.restype = wintypes.BOOL
        u.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
        u.SetWindowDisplayAffinity.restype = wintypes.BOOL
        u.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        u.RegisterHotKey.restype = wintypes.BOOL
        u.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        u.UnregisterHotKey.restype = wintypes.BOOL
        u.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        u.SendInput.restype = wintypes.UINT
        u.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
        u.MapVirtualKeyW.restype = wintypes.UINT
        self.kernel32.GetCurrentThreadId.restype = wintypes.DWORD

    # ---- 全域快捷鍵 ----
    def register_hotkey(self, hwnd, hotkey_id: int, mods: frozenset, vk: int) -> bool:
        flags = MOD_NOREPEAT
        for m in mods:
            flags |= MOD_FLAGS[m]
        return bool(self.user32.RegisterHotKey(hwnd, hotkey_id, flags, vk))

    def unregister_hotkey(self, hwnd, hotkey_id: int) -> None:
        self.user32.UnregisterHotKey(hwnd, hotkey_id)

    # ---- 模擬按鍵 ----
    def send_keys(self, events: list[tuple[int, bool]]) -> None:
        """events：[(虛擬鍵碼, 是否為放開), ...]，一次送出（中間不會被其他輸入插隊）"""
        arr = (INPUT * len(events))()
        for i, (vk, up) in enumerate(events):
            arr[i].type = INPUT_KEYBOARD
            arr[i].u.ki = KEYBDINPUT(vk, self.user32.MapVirtualKeyW(vk, 0), KEYEVENTF_KEYUP if up else 0, 0, 0)
        if self.user32.SendInput(len(events), arr, ctypes.sizeof(INPUT)) != len(events):
            raise OSError(f"SendInput 失敗（錯誤碼 {ctypes.get_last_error()}）")

    def send_wheel(self, notches: int) -> None:
        """往下捲 notches 格（負數往上），送給滑鼠所在的視窗"""
        arr = (INPUT * 1)()
        arr[0].type = 0                                         # INPUT_MOUSE
        arr[0].u.mi = MOUSEINPUT(0, 0, (-120 * notches) & 0xFFFFFFFF, 0x0800, 0, 0)   # MOUSEEVENTF_WHEEL
        self.user32.SendInput(1, arr, ctypes.sizeof(INPUT))

    def send_ctrl_v(self) -> None:
        self.send_keys([(VK_CONTROL, False), (VK_V, False), (VK_V, True), (VK_CONTROL, True)])

    def button_down(self, vk: int) -> bool:
        return self._down(vk)

    def held_modifiers(self) -> list[int]:
        return [vk for vk in HELD_MODIFIER_VKS if self._down(vk)]

    def release_keys(self, vks: list[int]) -> None:
        if vks:
            self.send_keys([(VK_DUMMY, False), (VK_DUMMY, True)] + [(vk, True) for vk in vks])

    # ---- 視窗列舉（截圖時自動偵測視窗用）----
    def list_windows(self) -> list[tuple]:
        """目前看得到的最上層視窗，由上到下排列，回傳實際像素範圍 (left, top, right, bottom)。
        略過本程式、最小化、被隱藏（cloaked）以及滑鼠可穿透的視窗。"""
        u = self.user32
        dwm = ctypes.WinDLL("dwmapi")
        dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        dwm.DwmGetWindowAttribute.restype = ctypes.c_long
        enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        u.EnumWindows.argtypes = [enum_proc, wintypes.LPARAM]
        u.IsWindowVisible.argtypes = [wintypes.HWND]
        u.IsIconic.argtypes = [wintypes.HWND]
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = wintypes.LONG
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        my_pid = os.getpid()
        rects: list[tuple] = []

        def callback(hwnd, _lparam):
            try:
                if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
                    return True
                if u.GetWindowLongW(hwnd, -20) & 0x20:            # WS_EX_TRANSPARENT
                    return True
                pid = wintypes.DWORD()
                u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == my_pid:
                    return True
                cloaked = wintypes.DWORD()
                if dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4) == 0 and cloaked.value:
                    return True
                r = wintypes.RECT()                                # 9 = DWMWA_EXTENDED_FRAME_BOUNDS（不含陰影）
                if dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
                    if not u.GetWindowRect(hwnd, ctypes.byref(r)):
                        return True
                if r.right - r.left >= 8 and r.bottom - r.top >= 8:
                    rects.append((r.left, r.top, r.right, r.bottom))
            except Exception:
                pass
            return True

        u.EnumWindows(enum_proc(callback), 0)
        return rects

    # ---- 螢幕 ----
    def monitor_rect(self, hwnd) -> tuple | None:
        """視窗所在螢幕的實際像素範圍 (left, top, right, bottom)，座標系與 FFmpeg gdigrab 相同"""
        hmon = self.user32.MonitorFromWindow(hwnd, 2)   # MONITOR_DEFAULTTONEAREST
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not hmon or not self.user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            return None
        r = info.rcMonitor
        return (r.left, r.top, r.right, r.bottom)

    def exclude_from_capture(self, hwnd) -> None:
        """讓視窗不會出現在截圖／錄影中（Windows 10 2004 以上）"""
        try:
            self.user32.SetWindowDisplayAffinity(hwnd, 0x11)   # WDA_EXCLUDEFROMCAPTURE
        except Exception:
            pass

    def foreground(self):
        return self.user32.GetForegroundWindow()

    def _down(self, vk: int) -> bool:
        return bool(self.user32.GetAsyncKeyState(vk) & 0x8000)

    def activate(self, hwnd) -> None:
        """把指定視窗拉到前景。背景程式直接呼叫 SetForegroundWindow 會被 Windows 擋，
        所以先把輸入佇列掛到目前前景視窗的執行緒上再切換。"""
        u = self.user32
        if not hwnd or not u.IsWindow(hwnd):
            return
        fg = u.GetForegroundWindow()
        if fg == hwnd:
            return
        cur_tid = self.kernel32.GetCurrentThreadId()
        fg_tid = u.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = bool(fg_tid) and fg_tid != cur_tid and bool(u.AttachThreadInput(fg_tid, cur_tid, True))
        try:
            u.BringWindowToTop(hwnd)
            if not u.SetForegroundWindow(hwnd):
                # 被 Windows 的「防止搶焦點」擋下（視窗只會在工作列閃爍）：
                # 先送一個沒有作用的按鍵，讓本程式成為「最後收到輸入」的程式，再試一次
                try:
                    self.send_keys([(VK_DUMMY, False), (VK_DUMMY, True)])
                except OSError:
                    pass
                u.SetForegroundWindow(hwnd)
        finally:
            if attached:
                u.AttachThreadInput(fg_tid, cur_tid, False)


class HotkeyManager(QWidget):
    """用 Windows RegisterHotKey 註冊全域快捷鍵。
    由系統比對按鍵並把 WM_HOTKEY 送到這個隱形視窗，不受 Python 忙碌影響，也不會被系統移除。"""

    triggered = pyqtSignal(object, object)   # (Group 或動作名稱, 按下時的前景視窗 hwnd)
    recovered = pyqtSignal(list)             # 之前被佔用、重試後註冊成功的快捷鍵說明

    RETRY_MS = 10_000                        # 被佔用的快捷鍵每 10 秒重試一次

    def __init__(self, win: Win32):
        super().__init__(None, Qt.WindowType.Tool)
        self.win = win
        self.busy = False                     # 片語選單、截圖選取進行中時忽略觸發
        self._recording = False
        self._bindings: dict[tuple, object] = {}
        self._labels: dict[tuple, str] = {}
        self._ids: dict[int, object] = {}
        self._pending: dict[int, tuple] = {}  # 註冊失敗、等待重試的快捷鍵：id → ((mods, vk), target)
        self._hwnd = int(self.winId())        # 建立原生視窗（不顯示）
        # 開機時很多程式同時啟動，快捷鍵可能被別的程式先搶走或暫時佔用 → 定時重試，搶回來就能用
        self._retry_timer = QTimer(self)
        self._retry_timer.setInterval(self.RETRY_MS)
        self._retry_timer.timeout.connect(self._retry_pending)

    def set_bindings(self, bindings: dict[tuple, object], labels: dict[tuple, str]) -> list[str]:
        """bindings：(mods, vk) → Group 或動作名稱。回傳註冊失敗（被其他程式佔用）的說明清單"""
        self._bindings = dict(bindings)
        self._labels = dict(labels)
        return [] if self._recording else self._register_all()

    def _register_all(self) -> list[str]:
        self._unregister_all()
        failed = []
        for hotkey_id, ((mods, vk), target) in enumerate(self._bindings.items(), start=1):
            if self.win.register_hotkey(self._hwnd, hotkey_id, mods, vk):
                self._ids[hotkey_id] = target
            else:
                failed.append(self._labels.get((mods, vk), "?"))
                self._pending[hotkey_id] = ((mods, vk), target)
        if failed:
            log.warning("快捷鍵註冊失敗（可能被其他程式佔用），之後會自動重試：" + "、".join(failed))
            self._retry_timer.start()
        return failed

    def pending_keys(self) -> set:
        """目前被其他程式佔用、還在等待重試的快捷鍵 (mods, vk)"""
        return {key for key, _target in self._pending.values()}

    def _retry_pending(self) -> None:
        if self._recording or not self._pending:
            self._retry_timer.stop()
            return
        ok = []
        for hotkey_id, ((mods, vk), target) in list(self._pending.items()):
            if self.win.register_hotkey(self._hwnd, hotkey_id, mods, vk):
                self._ids[hotkey_id] = target
                del self._pending[hotkey_id]
                ok.append(self._labels.get((mods, vk), "?"))
        if ok:
            log.info("快捷鍵重試後註冊成功：" + "、".join(ok))
            self.recovered.emit(ok)
        if not self._pending:
            self._retry_timer.stop()

    def _unregister_all(self) -> None:
        for hotkey_id in list(self._ids):
            self.win.unregister_hotkey(self._hwnd, hotkey_id)
        self._ids.clear()
        self._pending.clear()
        self._retry_timer.stop()

    @property
    def recording(self) -> bool:
        return self._recording

    @recording.setter
    def recording(self, on: bool) -> None:
        """設定視窗錄製快捷鍵時先全部解除註冊，按鍵才會傳到錄製欄位"""
        if on == self._recording:
            return
        self._recording = on
        if on:
            self._unregister_all()
        else:
            self._register_all()

    def stop(self) -> None:
        self._unregister_all()

    def nativeEvent(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                target = self._ids.get(int(msg.wParam))
                if target is not None and not self.busy:
                    hwnd = self.win.foreground()
                    # 交給事件迴圈處理，不在原生訊息處理中直接開選單
                    QTimer.singleShot(0, lambda t=target, h=hwnd: self.triggered.emit(t, h))
                return True, 0
        return False, 0


def mark_no_history(md: QMimeData) -> QMimeData:
    """標記這筆剪貼簿內容不要進入 Windows 剪貼簿歷程（Win+V）與雲端剪貼簿"""
    zero = QByteArray(b"\x00\x00\x00\x00")
    for fmt in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory",
                "CanUploadToCloudClipboard"):
        md.setData(f'application/x-qt-windows-mime;value="{fmt}"', zero)
    return md


# ─────────────────────────── 區域選取（截圖／錄影共用） ───────────────────────────

def logical_to_pixels(r: QRect, dpr: float) -> QRect:
    """邏輯座標 → 實際像素（處理 125%、150% 等縮放）"""
    return QRect(round(r.x() * dpr), round(r.y() * dpr), round(r.width() * dpr), round(r.height() * dpr))


@dataclass
class ScreenPiece:
    """選取範圍落在某一個螢幕上的部分"""
    pix: QPixmap            # 該螢幕凍結的畫面
    rect: QRect             # 該螢幕內的邏輯座標
    dpr: float              # 該螢幕的縮放倍率
    monitor: tuple | None   # 該螢幕的實際像素範圍 (left, top, right, bottom)
    screen_geo: QRect       # 該螢幕在桌面上的邏輯座標範圍

    def physical(self) -> QRect:
        """這一塊在整個桌面上的實際像素位置（FFmpeg gdigrab 用的座標）"""
        px = logical_to_pixels(self.rect, self.dpr)
        if self.monitor:
            left, top = self.monitor[0], self.monitor[1]
            if self.rect == QRect(0, 0, self.screen_geo.width(), self.screen_geo.height()):
                return QRect(left, top, self.monitor[2] - left, self.monitor[3] - top)   # 整個螢幕：用實際大小
        else:
            left, top = round(self.screen_geo.x() * self.dpr), round(self.screen_geo.y() * self.dpr)
        return px.translated(left, top)


@dataclass
class PickResult:
    pix: QPixmap            # 主要螢幕（佔最多面積的那個）的凍結畫面
    rect: QRect             # 主要螢幕內的選取範圍（邏輯座標）
    dpr: float              # 主要螢幕的縮放倍率
    screen_geo: QRect       # 主要螢幕在桌面上的邏輯座標範圍
    monitor: tuple | None   # 主要螢幕的實際像素範圍
    pieces: list = field(default_factory=list)   # 跨螢幕時每個螢幕各一塊（單一螢幕時只有一塊）
    global_rect: QRect | None = None             # 選取範圍在桌面上的邏輯座標

    @property
    def is_full(self) -> bool:
        return len(self.pieces) <= 1 and self.rect == QRect(0, 0, self.screen_geo.width(), self.screen_geo.height())

    @property
    def multi_screen(self) -> bool:
        return len(self.pieces) > 1

    @property
    def area(self) -> QRect:
        return QRect(self.global_rect) if self.global_rect is not None else self.rect.translated(self.screen_geo.topLeft())

    def _pieces(self) -> list[ScreenPiece]:
        return self.pieces or [ScreenPiece(self.pix, self.rect, self.dpr, self.monitor, self.screen_geo)]

    def physical_rect(self) -> QRect:
        rect = QRect()
        for piece in self._pieces():
            rect = rect.united(piece.physical())
        return rect

    def image(self) -> QImage:
        """選取範圍的截圖（實際像素）。跨螢幕時依各螢幕實際排列位置拼成一張，螢幕之間的空隙填黑色"""
        pieces = self._pieces()
        if len(pieces) == 1:
            p = pieces[0]
            img = p.pix.copy(logical_to_pixels(p.rect, p.dpr)).toImage()
        else:
            bounds = self.physical_rect()
            img = QImage(bounds.size(), QImage.Format.Format_ARGB32)
            img.fill(QColor("black"))
            painter = QPainter(img)
            for p in pieces:
                crop = p.pix.copy(logical_to_pixels(p.rect, p.dpr)).toImage()
                crop.setDevicePixelRatio(1.0)
                pos = p.physical().topLeft() - bounds.topLeft()
                painter.drawImage(pos, crop)
            painter.end()
        img = img.convertToFormat(QImage.Format.Format_ARGB32)
        img.setDevicePixelRatio(1.0)
        return img


MAG_CELLS = 15       # 放大鏡顯示的像素格數（奇數，中間那格是游標）
MAG_ZOOM = 8         # 每個像素放大倍數


class SnipOverlay(QWidget):
    """蓋在單一螢幕上的凍結畫面。選取狀態由 RegionPicker 統一管理（所有螢幕共用），
    這裡只負責把落在本螢幕的部分畫出來，並把滑鼠、鍵盤事件交給 RegionPicker。"""

    def __init__(self, picker: "RegionPicker", geometry: QRect, pixmap: QPixmap, hint: str):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setGeometry(geometry)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.picker = picker
        self.geo = QRect(geometry)
        self.pix = pixmap
        self.image = pixmap.toImage()          # 放大鏡取色用
        self.dpr = pixmap.devicePixelRatio()
        self.dimmed = QPixmap(pixmap)          # 先做好變暗的版本，重繪時直接貼上
        p = QPainter(self.dimmed)
        p.fillRect(QRectF(0, 0, pixmap.width() / self.dpr, pixmap.height() / self.dpr), QColor(0, 0, 0, 110))
        p.end()
        self.hint = hint
        self.monitor: tuple | None = None
        self.windows: list[QRect] = []         # 視窗範圍（桌面邏輯座標，不裁切，可以跨螢幕），由上到下

    # ---- 座標 ----
    def to_local(self, r: QRect) -> QRect:
        return r.translated(-self.geo.topLeft())

    def local_part(self, r: QRect | None) -> QRect | None:
        if r is None:
            return None
        part = self.to_local(r).intersected(QRect(0, 0, self.geo.width(), self.geo.height()))
        return part if part.width() > 0 and part.height() > 0 else None

    def set_windows(self, physical: list[tuple]) -> None:
        """把視窗的實際像素範圍，用本螢幕的對應關係換算成桌面邏輯座標"""
        self.windows = []
        if not self.monitor:
            return
        left, top = self.monitor[0], self.monitor[1]
        for l, t, r, b in physical:
            rect = QRect(round((l - left) / self.dpr), round((t - top) / self.dpr),
                         round((r - l) / self.dpr), round((b - t) / self.dpr)).translated(self.geo.topLeft())
            if rect.intersects(self.geo) and rect.width() >= 8 and rect.height() >= 8:
                self.windows.append(rect)

    def window_at(self, global_pos: QPoint) -> QRect | None:
        for r in self.windows:
            if r.contains(global_pos):
                return r
        return None

    # ---- 放大鏡 ----
    def mag_rect(self) -> QRect | None:
        """放大鏡的範圍（本螢幕的區域座標）；游標不在本螢幕時不顯示"""
        cursor = self.picker.cursor
        if cursor is None or not self.geo.contains(cursor):
            return None
        local = cursor - self.geo.topLeft()
        size = MAG_CELLS * MAG_ZOOM
        w, h = size + 2, size + 44
        x, y = local.x() + 24, local.y() + 24
        if x + w > self.width():
            x = local.x() - 24 - w
        if y + h > self.height():
            y = local.y() - 24 - h
        return QRect(x, y, w, h)

    def _draw_magnifier(self, p: QPainter) -> None:
        box = self.mag_rect()
        if box is None:
            return
        local = self.picker.cursor - self.geo.topLeft()
        size = MAG_CELLS * MAG_ZOOM
        cx, cy = round(local.x() * self.dpr), round(local.y() * self.dpr)
        half = MAG_CELLS // 2
        view = QRect(box.x() + 1, box.y() + 1, size, size)
        p.fillRect(box, QColor(20, 20, 20, 235))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRectF(view), self.image, QRectF(cx - half, cy - half, MAG_CELLS, MAG_CELLS))
        p.fillRect(QRect(view.x(), view.y() + half * MAG_ZOOM, size, MAG_ZOOM), QColor(37, 99, 235, 60))
        p.fillRect(QRect(view.x() + half * MAG_ZOOM, view.y(), MAG_ZOOM, size), QColor(37, 99, 235, 60))
        p.setPen(QPen(QColor("white"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRect(view.x() + half * MAG_ZOOM, view.y() + half * MAG_ZOOM, MAG_ZOOM - 1, MAG_ZOOM - 1))
        p.setPen(QPen(QColor("#555"), 1))
        p.drawRect(box.adjusted(0, 0, -1, -1))
        color = self.image.pixelColor(min(max(cx, 0), self.image.width() - 1),
                                      min(max(cy, 0), self.image.height() - 1))
        p.setPen(QColor("white"))
        p.drawText(QRect(box.x() + 6, view.bottom() + 4, size, 18), Qt.AlignmentFlag.AlignLeft, f"X {cx}   Y {cy}")
        p.fillRect(QRect(box.x() + 6, view.bottom() + 24, 12, 12), color)
        p.drawText(QRect(box.x() + 24, view.bottom() + 22, size, 18), Qt.AlignmentFlag.AlignLeft,
                   color.name().upper())

    # ---- 繪製 ----
    def paintEvent(self, e):
        p = QPainter(self)
        p.setClipRect(e.rect())
        p.drawPixmap(self.rect(), self.dimmed)
        p.setFont(QFont("Microsoft JhengHei UI", 10))

        active = self.picker.active_rect()
        part = self.local_part(active)
        if part is not None:
            p.drawPixmap(part, self.pix, logical_to_pixels(part, self.dpr))      # 選取區顯示原本亮度
            p.setPen(QPen(QColor("#2563eb"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.to_local(active).adjusted(0, 0, -1, -1))           # 框線超出本螢幕的部分自然被裁掉
            if self.picker.label_owner(active) is self:     # 尺寸標籤只畫在一個螢幕上
                size = self.picker.pixel_size(active)
                label = f"{size.width()} × {size.height()}"
                if self.picker.showing_window():
                    label += "　點一下選取這個視窗"
                corner = part.topLeft()
                self._draw_label(p, label, corner + QPoint(0, -26) if corner.y() > 30 else corner + QPoint(4, 4))
        if self.picker.origin is None:         # 操作提示放在下方，避免和視窗的尺寸標籤重疊
            w = p.fontMetrics().horizontalAdvance(self.hint) + 16
            self._draw_label(p, self.hint, QPoint((self.width() - w) // 2, self.height() - 46))
        self._draw_magnifier(p)
        p.end()

    @staticmethod
    def _draw_label(p: QPainter, text: str, pos: QPoint) -> None:
        w = p.fontMetrics().horizontalAdvance(text) + 16
        box = QRect(pos.x(), pos.y(), w, 22)
        p.fillRect(box, QColor(0, 0, 0, 190))
        p.setPen(QColor("white"))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    # ---- 事件交給 RegionPicker ----
    @staticmethod
    def _global(e) -> QPoint:
        return e.globalPosition().toPoint()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self.picker.cancel()
        elif e.button() == Qt.MouseButton.LeftButton:
            self.picker.press(self._global(e))

    def mouseMoveEvent(self, e):
        self.picker.move(self._global(e), self)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.picker.release(self._global(e), self)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.picker.cancel()
        elif e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_F):
            self.picker.select_screen(self)


class RegionPicker(QObject):
    """先把每個螢幕拍下來（同時記下所有視窗的位置），再在每個螢幕各蓋一層選取畫面。
    選取範圍用桌面座標統一管理，可以從一個螢幕拖到另一個螢幕。"""

    picked = pyqtSignal(object)  # PickResult，取消時為 None

    def __init__(self, win: Win32):
        super().__init__()
        self.win = win
        self.overlays: list[SnipOverlay] = []
        self.allow_full = False
        self.origin: QPoint | None = None      # 以下都是桌面邏輯座標
        self.current: QPoint | None = None
        self.cursor: QPoint | None = None
        self.hover: QRect | None = None
        self._last_dirty: list[QRect] = []

    # ---- 開始 ----
    def start(self, hint: str, allow_full: bool) -> None:
        if self.overlays:
            return
        self.allow_full = allow_full
        self.origin = self.current = self.hover = None
        self.cursor = QCursor.pos()
        self._last_dirty = []
        try:
            windows = self.win.list_windows() if hasattr(self.win, "list_windows") else []
        except Exception:
            log.exception("列舉視窗失敗")
            windows = []
        shots = [(s.geometry(), s.grabWindow(0)) for s in QGuiApplication.screens()]

        focus = None
        for geo, pix in shots:
            if pix.isNull():
                continue
            ov = SnipOverlay(self, geo, pix, hint)
            self.overlays.append(ov)
            ov.show()
            ov.monitor = self.win.monitor_rect(int(ov.winId()))
            ov.set_windows(windows)
            if geo.contains(self.cursor):
                focus = ov

        if not self.overlays:
            self.picked.emit(None)
            return
        focus = focus or self.overlays[0]
        self.hover = focus.window_at(self.cursor)
        self._refresh()
        self.win.activate(int(focus.winId()))   # 讓 Esc / Enter 能被收到
        focus.raise_()
        focus.activateWindow()
        focus.setFocus()

    # ---- 狀態 ----
    def selection(self) -> QRect | None:
        if self.origin is None or self.current is None:
            return None
        a, b = self.origin, self.current
        return QRect(min(a.x(), b.x()), min(a.y(), b.y()), abs(a.x() - b.x()), abs(a.y() - b.y()))

    def dragging(self) -> bool:
        sel = self.selection()
        return sel is not None and (sel.width() >= 4 or sel.height() >= 4)

    def active_rect(self) -> QRect | None:
        """目前要顯示的範圍：拖曳中的選取，否則是游標下的視窗"""
        return self.selection() if self.dragging() else self.hover

    def showing_window(self) -> bool:
        return not self.dragging() and self.hover is not None

    def overlay_at(self, pos: QPoint) -> SnipOverlay | None:
        for ov in self.overlays:
            if ov.geo.contains(pos):
                return ov
        return None

    def label_owner(self, rect: QRect) -> SnipOverlay | None:
        """選取範圍左上角所在的螢幕；左上角落在螢幕之間的空隙時，改用範圍中心所在的螢幕"""
        return self.overlay_at(rect.topLeft()) or self.overlay_at(rect.center()) or \
            next((o for o in self.overlays if o.local_part(rect) is not None), None)

    def pixel_size(self, rect: QRect) -> QSize:
        result = self._build(rect)
        return result.physical_rect().size() if result else QSize(0, 0)

    # ---- 重繪：只更新有變動的區域 ----
    def _dirty_rects(self) -> list[QRect]:
        rects = []
        active = self.active_rect()
        if active is not None:
            rects.append(active.adjusted(-4, -32, 220, 32))
        for ov in self.overlays:
            mag = ov.mag_rect()
            if mag is not None:
                rects.append(mag.translated(ov.geo.topLeft()))
        return rects

    def _refresh(self) -> None:
        new = self._dirty_rects()
        for ov in self.overlays:
            for r in self._last_dirty + new:
                local = ov.local_part(r)
                if local is not None:
                    ov.update(local)
        self._last_dirty = new

    def _repaint_all(self) -> None:
        for ov in self.overlays:
            ov.update()
        self._last_dirty = self._dirty_rects()

    # ---- 滑鼠 ----
    def press(self, pos: QPoint) -> None:
        self.origin = self.current = QPoint(pos)
        self._repaint_all()                     # 提示文字消失

    def move(self, pos: QPoint, source: SnipOverlay) -> None:
        self.cursor = QPoint(pos)
        if self.origin is not None:
            self.current = QPoint(pos)
        else:
            ov = self.overlay_at(pos) or source
            self.hover = ov.window_at(pos)
        self._refresh()

    def release(self, pos: QPoint, source: SnipOverlay) -> None:
        if self.origin is None:
            return
        self.current = QPoint(pos)
        sel = self.selection()
        if sel.width() < 4 and sel.height() < 4:     # 只是點一下：選取游標下的視窗
            ov = self.overlay_at(pos) or source
            target = ov.window_at(pos)
            self.origin = self.current = None
            if target is not None:
                self._finish(target)
            else:
                self._repaint_all()
            return
        if sel.width() < 4 or sel.height() < 4:      # 太扁不算，重新拖曳
            self.origin = self.current = None
            self._repaint_all()
            return
        self._finish(sel)

    def select_screen(self, ov: SnipOverlay) -> None:
        if self.allow_full:
            self._finish(QRect(ov.geo))

    def cancel(self) -> None:
        self._close()
        self.picked.emit(None)

    # ---- 結果 ----
    def _build(self, rect: QRect) -> PickResult | None:
        pieces = []
        for ov in self.overlays:
            local = ov.local_part(rect)
            if local is not None:
                pieces.append(ScreenPiece(ov.pix, local, ov.dpr, ov.monitor, QRect(ov.geo)))
        if not pieces:
            return None
        main = max(pieces, key=lambda p: p.rect.width() * p.rect.height())
        return PickResult(main.pix, main.rect, main.dpr, main.screen_geo, main.monitor,
                          pieces if len(pieces) > 1 else [], QRect(rect))

    def _finish(self, rect: QRect) -> None:
        if not self.overlays:
            return
        result = self._build(rect)
        self._close()
        self.picked.emit(result)

    def _close(self) -> None:
        overlays, self.overlays = self.overlays, []
        for o in overlays:
            o.close()


# ─────────────────────────── 截圖編輯 ───────────────────────────

TOOLS = [("select", "選取"), ("rect", "矩形"), ("ellipse", "橢圓"), ("arrow", "箭頭"), ("pen", "畫筆"),
         ("highlight", "螢光筆"), ("mosaic", "馬賽克"), ("text", "文字"), ("step", "編號"), ("crop", "裁切")]
RECT_KINDS = ("rect", "ellipse", "highlight", "mosaic")
PRESET_COLORS = ["#e53935", "#1e88e5", "#43a047", "#fdd835", "#000000", "#ffffff"]
HANDLE_PX = 8                       # 控制點在螢幕上的大小（不隨縮放改變）
SELECT_COLOR = QColor("#2563eb")


def _view_scale(item: QGraphicsItem) -> float:
    sc = item.scene()
    if sc is not None and sc.views():
        return sc.views()[0].transform().m11() or 1.0
    return 1.0


def _pixelate(base: QImage, rect: QRect, block: int) -> QImage | None:
    r = rect.intersected(base.rect())
    if r.width() < 1 or r.height() < 1:
        return None
    small = base.copy(r).scaled(max(1, r.width() // block), max(1, r.height() // block),
                                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    return small.scaled(r.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)


def _stroke(path: QPainterPath, width: float) -> QPainterPath:
    st = QPainterPathStroker()
    st.setWidth(width)
    st.setCapStyle(Qt.PenCapStyle.RoundCap)
    return st.createStroke(path)


class AnnotItem(QGraphicsItem):
    """可選取、移動、用控制點調整的標註物件。子類別提供 content_rect / handle_points / move_handle / draw。"""

    kind = ""

    def __init__(self, color: QColor, width: int):
        super().__init__()
        self.color = QColor(color)
        self.width = width
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setAcceptHoverEvents(True)
        self._drag_handle: int | None = None

    # ---- 子類別實作 ----
    def content_rect(self) -> QRectF:
        return QRectF()

    def handle_points(self) -> list[QPointF]:
        return []

    def move_handle(self, idx: int, pt: QPointF) -> None:
        pass

    def begin_handle(self, idx: int) -> None:
        pass

    def set_drag(self, cur: QPointF) -> None:
        """建立時拖曳中：cur 為相對於起點的位置"""

    def finish_drag(self) -> None:
        pass

    def hit_path(self) -> QPainterPath:
        """選取工具時可以抓的範圍（整個物件）"""
        path = QPainterPath()
        path.addRect(self.content_rect().normalized())
        return path

    def grab_path(self) -> QPainterPath:
        """繪圖工具時可以抓的範圍；預設與 hit_path 相同，區域型物件只抓邊緣，內部留給畫新東西"""
        return self.hit_path()

    def draw(self, p: QPainter) -> None:
        pass

    def extra_margin(self) -> float:
        return self.width / 2

    def state_extra(self) -> dict:
        return {}

    def show_box(self) -> bool:
        return True

    # ---- 共用 ----
    def set_style(self, color: QColor | None = None, width: int | None = None) -> None:
        self.prepareGeometryChange()
        if color is not None:
            self.color = QColor(color)
        if width is not None:
            self.width = width
        self.update()

    def refresh_geometry(self) -> None:
        self.prepareGeometryChange()

    def _handle_size(self) -> float:
        return HANDLE_PX / _view_scale(self)

    def _handle_rects(self) -> list[QRectF]:
        s = self._handle_size()
        return [QRectF(pt.x() - s / 2, pt.y() - s / 2, s, s) for pt in self.handle_points()]

    def _handle_at(self, pos: QPointF) -> int | None:
        if not self.isSelected():
            return None
        pad = 3 / _view_scale(self)
        for i, r in enumerate(self._handle_rects()):
            if r.adjusted(-pad, -pad, pad, pad).contains(pos):
                return i
        return None

    def boundingRect(self) -> QRectF:
        m = self.extra_margin() + self._handle_size()
        return self.content_rect().normalized().adjusted(-m, -m, m, m)

    def shape(self) -> QPainterPath:
        sc = self.scene()
        # 選取工具，或這個物件正被選取（例如剛畫好）→ 整個範圍都抓得到，在框內拖曳就是移動它（Snipaste 的做法）；
        # 沒被選取時，繪圖工具只抓邊緣，框內留給疊畫新的框
        whole = self.isSelected() or (sc is not None and getattr(sc, "tool", "") == "select")
        path = self.hit_path() if whole else self.grab_path()
        if self.isSelected():
            for r in self._handle_rects():
                path.addRect(r)
        return path

    def paint(self, p: QPainter, _opt, _w=None) -> None:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.draw(p)
        sc = self.scene()
        if self.isSelected() and not (sc is not None and getattr(sc, "exporting", 0)):
            if self.show_box():
                pen = QPen(SELECT_COLOR, 1, Qt.PenStyle.DashLine)
                pen.setCosmetic(True)
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(self.content_rect().normalized())
            hp = QPen(SELECT_COLOR, 1)
            hp.setCosmetic(True)
            p.setPen(hp)
            p.setBrush(QColor("white"))
            for r in self._handle_rects():
                p.drawRect(r)

    def hoverMoveEvent(self, e):
        # 只有滑鼠在可抓範圍（shape）內才會收到，所以這裡一律顯示「可移動」游標
        if self._handle_at(e.pos()) is not None:
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        super().hoverMoveEvent(e)

    def hoverLeaveEvent(self, e):
        self.unsetCursor()
        super().hoverLeaveEvent(e)

    def mousePressEvent(self, e):
        idx = self._handle_at(e.pos())
        if idx is not None and e.button() == Qt.MouseButton.LeftButton:
            self._drag_handle = idx
            self.begin_handle(idx)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_handle is not None:
            self.prepareGeometryChange()
            self.move_handle(self._drag_handle, e.pos())
            self.update()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._drag_handle is not None:
            self._drag_handle = None
            self.finish_drag()
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def to_state(self) -> dict:
        state = {"kind": self.kind, "x": self.pos().x(), "y": self.pos().y(),
                 "color": self.color.name(QColor.NameFormat.HexArgb), "width": self.width}
        state.update(self.state_extra())
        return state


class RectItem(AnnotItem):
    """矩形、橢圓、螢光筆、馬賽克：都以一個矩形範圍定義，8 個控制點調整大小。"""

    def __init__(self, kind: str, color: QColor, width: int, rect: QRectF | None = None):
        super().__init__(color, width)
        self.kind = kind
        self.r = QRectF(rect) if rect is not None else QRectF()

    def content_rect(self) -> QRectF:
        return self.r

    def set_drag(self, cur: QPointF) -> None:
        self.prepareGeometryChange()
        self.r = QRectF(QPointF(0, 0), cur).normalized()

    def finish_drag(self) -> None:
        self.prepareGeometryChange()
        self.r = self.r.normalized()

    def handle_points(self) -> list[QPointF]:
        r = self.r.normalized()
        c = r.center()
        return [r.topLeft(), QPointF(c.x(), r.top()), r.topRight(), QPointF(r.right(), c.y()),
                r.bottomRight(), QPointF(c.x(), r.bottom()), r.bottomLeft(), QPointF(r.left(), c.y())]

    def move_handle(self, idx: int, pt: QPointF) -> None:
        left, top, right, bottom = self.r.left(), self.r.top(), self.r.right(), self.r.bottom()
        if idx in (0, 6, 7):
            left = pt.x()
        if idx in (2, 3, 4):
            right = pt.x()
        if idx in (0, 1, 2):
            top = pt.y()
        if idx in (4, 5, 6):
            bottom = pt.y()
        self.r = QRectF(QPointF(left, top), QPointF(right, bottom))

    def draw(self, p: QPainter) -> None:
        r = self.r.normalized()
        if self.kind in ("rect", "ellipse"):
            p.setPen(QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r) if self.kind == "rect" else p.drawEllipse(r)
        elif self.kind == "highlight":
            c = QColor(self.color)
            c.setAlpha(90)
            p.fillRect(r, c)
        elif self.kind == "mosaic":
            sc = self.scene()
            if sc is None:
                return
            scene_rect = self.mapRectToScene(r).toRect().intersected(sc.base.rect())
            below = sc.composite_below(self, scene_rect)
            if below is None:
                return
            img = _pixelate(below, below.rect(), max(6, self.width * 3))
            if img is not None:
                p.drawImage(self.mapRectFromScene(QRectF(scene_rect)), img)

    def extra_margin(self) -> float:
        return self.width / 2 if self.kind in ("rect", "ellipse") else 0

    def grab_path(self) -> QPainterPath:
        r = self.r.normalized()
        outline = QPainterPath()
        if self.kind == "ellipse":
            outline.addEllipse(r)
        else:
            outline.addRect(r)
        line = self.width if self.kind in ("rect", "ellipse") else 0
        return _stroke(outline, line + 12 / _view_scale(self))   # 邊緣約 12 像素寬都抓得到

    def state_extra(self) -> dict:
        r = self.r.normalized()
        return {"r": [r.x(), r.y(), r.width(), r.height()]}


class ImageItem(RectItem):
    """疊加在截圖上的圖片：四角等比縮放、四邊自由拉伸，可調透明度。圖片本體存在 scene.images。"""

    CORNERS = (0, 2, 4, 6)
    OPPOSITE = {0: 4, 2: 6, 4: 0, 6: 2}

    def __init__(self, img_id: int, rect: QRectF, opacity: int = 100):
        super().__init__("image", QColor("black"), 1, rect)
        self.img_id = img_id
        self.opacity_pct = opacity
        self._press_rect = QRectF()

    def set_style(self, color: QColor | None = None, width: int | None = None) -> None:
        pass   # 顏色、粗細對圖片無效

    def set_opacity(self, pct: int) -> None:
        self.opacity_pct = pct
        self.update()

    def extra_margin(self) -> float:
        return 0

    def begin_handle(self, idx: int) -> None:
        self._press_rect = self.r.normalized()

    def move_handle(self, idx: int, pt: QPointF) -> None:
        if idx not in self.CORNERS or self._press_rect.isEmpty():
            super().move_handle(idx, pt)
            return
        corners = [self._press_rect.topLeft(), None, self._press_rect.topRight(), None,
                   self._press_rect.bottomRight(), None, self._press_rect.bottomLeft()]
        anchor = corners[self.OPPOSITE[idx]]
        ratio = self._press_rect.width() / self._press_rect.height()
        dx, dy = pt.x() - anchor.x(), pt.y() - anchor.y()
        w = max(abs(dx), abs(dy) * ratio, 8.0)
        h = w / ratio
        sx = 1 if dx >= 0 else -1
        sy = 1 if dy >= 0 else -1
        self.r = QRectF(anchor, QPointF(anchor.x() + sx * w, anchor.y() + sy * h))

    def draw(self, p: QPainter) -> None:
        sc = self.scene()
        img = sc.images.get(self.img_id) if sc is not None else None
        if img is None:
            return
        p.save()
        p.setOpacity(self.opacity_pct / 100)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(self.r.normalized(), img)
        p.restore()

    def state_extra(self) -> dict:
        state = super().state_extra()
        state.update({"img": self.img_id, "opacity": self.opacity_pct})
        return state


class StepItem(AnnotItem):
    """步驟編號 ①②③：實心圓＋數字。大小跟著「粗細」，雙擊可改數字。"""

    kind = "step"

    def __init__(self, color: QColor, width: int, number: int):
        super().__init__(color, width)
        self.number = number

    def _radius(self) -> float:
        return 10 + self.width * 3

    def content_rect(self) -> QRectF:
        r = self._radius()
        return QRectF(-r, -r, 2 * r, 2 * r)

    def extra_margin(self) -> float:
        return 2

    def hit_path(self) -> QPainterPath:
        path = QPainterPath()
        path.addEllipse(self.content_rect())
        return path

    def draw(self, p: QPainter) -> None:
        rect = self.content_rect()
        p.setPen(QPen(QColor("white"), 2))
        p.setBrush(self.color)
        p.drawEllipse(rect)
        font = QFont("Microsoft JhengHei UI")
        font.setBold(True)
        font.setPixelSize(max(10, round(self._radius() * (1.1 if self.number < 10 else 0.85))))
        p.setFont(font)
        p.setPen(QColor("black") if self.color.lightness() > 170 else QColor("white"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(self.number))

    def mouseDoubleClickEvent(self, e):
        n, ok = QInputDialog.getInt(None, "步驟編號", "編號：", self.number, 1, 999)
        if ok and n != self.number:
            self.number = n
            self.update()
            sc = self.scene()
            if sc is not None:
                sc.commit()

    def state_extra(self) -> dict:
        return {"n": self.number}


class CropOverlay(QGraphicsItem):
    """裁切工具：範圍外變暗，顯示尺寸與操作提示。不是標註物件，不會被存進復原紀錄。"""

    def __init__(self):
        super().__init__()
        self.rect = QRectF()
        self.setZValue(1e9)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def boundingRect(self) -> QRectF:
        sc = self.scene()
        return sc.sceneRect() if sc is not None else QRectF()

    def set_rect(self, rect: QRectF) -> None:
        self.rect = QRectF(rect)
        self.update()

    def paint(self, p: QPainter, _opt, _w=None) -> None:
        outer = self.boundingRect()
        shade = QPainterPath()
        shade.addRect(outer)
        inner = QPainterPath()
        inner.addRect(self.rect)
        p.fillPath(shade.subtracted(inner), QColor(0, 0, 0, 140))
        pen = QPen(QColor("white"), 1, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(self.rect)

        scale = _view_scale(self)
        font = QFont("Microsoft JhengHei UI")
        font.setPixelSize(max(1, round(12 / scale)))
        p.setFont(font)
        text = f"{round(self.rect.width())} × {round(self.rect.height())}　Enter 或雙擊套用裁切　Esc 取消"
        w = p.fontMetrics().horizontalAdvance(text) + 12 / scale
        h = 20 / scale
        y = self.rect.top() - h - 4 / scale if self.rect.top() > h + 8 / scale else self.rect.top() + 4 / scale
        box = QRectF(self.rect.left(), y, w, h)
        p.fillRect(box, QColor(0, 0, 0, 200))
        p.setPen(QColor("white"))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)


class ArrowItem(AnnotItem):
    kind = "arrow"

    def __init__(self, color: QColor, width: int, p1: QPointF | None = None, p2: QPointF | None = None):
        super().__init__(color, width)
        self.p1 = QPointF(p1) if p1 is not None else QPointF(0, 0)
        self.p2 = QPointF(p2) if p2 is not None else QPointF(0, 0)

    def _head(self) -> float:
        return max(12.0, self.width * 4.0)

    def content_rect(self) -> QRectF:
        return QRectF(self.p1, self.p2).normalized()

    def extra_margin(self) -> float:
        return self._head()

    def show_box(self) -> bool:
        return False

    def set_drag(self, cur: QPointF) -> None:
        self.prepareGeometryChange()
        self.p2 = QPointF(cur)

    def handle_points(self) -> list[QPointF]:
        return [self.p1, self.p2]

    def move_handle(self, idx: int, pt: QPointF) -> None:
        if idx == 0:
            self.p1 = QPointF(pt)
        else:
            self.p2 = QPointF(pt)

    def hit_path(self) -> QPainterPath:
        path = QPainterPath(self.p1)
        path.lineTo(self.p2)
        return _stroke(path, max(self.width, 10 / _view_scale(self)) + 4)

    def draw(self, p: QPainter) -> None:
        a, b = self.p1, self.p2
        dx, dy = b.x() - a.x(), b.y() - a.y()
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1:
            return
        ux, uy = dx / length, dy / length
        head = min(length, self._head())
        base_pt = QPointF(b.x() - ux * head, b.y() - uy * head)
        half = head * 0.5
        left = QPointF(base_pt.x() - uy * half, base_pt.y() + ux * half)
        right = QPointF(base_pt.x() + uy * half, base_pt.y() - ux * half)
        p.setPen(QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(a, base_pt)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.color)
        p.drawPolygon(QPolygonF([b, left, right]))

    def state_extra(self) -> dict:
        return {"p1": [self.p1.x(), self.p1.y()], "p2": [self.p2.x(), self.p2.y()]}


class PenItem(AnnotItem):
    kind = "pen"

    def __init__(self, color: QColor, width: int, points: list | None = None):
        super().__init__(color, width)
        self.points = [QPointF(pt) for pt in points] if points else [QPointF(0, 0)]

    def content_rect(self) -> QRectF:
        return QPolygonF(self.points).boundingRect()

    def set_drag(self, cur: QPointF) -> None:
        self.prepareGeometryChange()
        self.points.append(QPointF(cur))

    def _path(self) -> QPainterPath:
        path = QPainterPath(self.points[0])
        for pt in self.points[1:]:
            path.lineTo(pt)
        return path

    def hit_path(self) -> QPainterPath:
        return _stroke(self._path(), max(self.width, 10 / _view_scale(self)) + 4)

    def draw(self, p: QPainter) -> None:
        p.setPen(QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(self._path())

    def state_extra(self) -> dict:
        return {"pts": [[pt.x(), pt.y()] for pt in self.points]}


class TextItem(QGraphicsTextItem):
    """文字物件：建立時直接在圖上輸入；雙擊可再修改；可移動。"""

    kind = "text"

    def __init__(self, color: QColor, width: int, text: str = ""):
        super().__init__(text)
        self.color = QColor(color)
        self.width = width
        self.on_edit_done = None
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemIsMovable
                      | QGraphicsItem.GraphicsItemFlag.ItemIsFocusable)
        self.setAcceptHoverEvents(True)
        self._apply_style()

    def _apply_style(self) -> None:
        font = QFont("Microsoft JhengHei UI")
        font.setPixelSize(max(12, self.width * 6))
        font.setBold(True)
        self.setFont(font)
        self.setDefaultTextColor(self.color)

    def set_style(self, color: QColor | None = None, width: int | None = None) -> None:
        if color is not None:
            self.color = QColor(color)
        if width is not None:
            self.width = width
        self._apply_style()

    def refresh_geometry(self) -> None:
        pass

    @property
    def editing(self) -> bool:
        return self.textInteractionFlags() != Qt.TextInteractionFlag.NoTextInteraction

    def start_edit(self) -> None:
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.setTextCursor(cursor)

    def hoverEnterEvent(self, e):
        if not self.editing:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        super().hoverEnterEvent(e)

    def hoverLeaveEvent(self, e):
        self.unsetCursor()
        super().hoverLeaveEvent(e)

    def mouseDoubleClickEvent(self, e):
        if not self.editing:
            self.unsetCursor()
            self.start_edit()
        super().mouseDoubleClickEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.clearFocus()
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if self.editing:
            self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            cursor = self.textCursor()
            cursor.clearSelection()
            self.setTextCursor(cursor)
            if self.on_edit_done:
                self.on_edit_done(self)

    def to_state(self) -> dict:
        return {"kind": self.kind, "x": self.pos().x(), "y": self.pos().y(), "text": self.toPlainText(),
                "color": self.color.name(QColor.NameFormat.HexArgb), "width": self.width}


ANNOT_TYPES = (AnnotItem, TextItem)


def item_from_state(s: dict):
    color, width, kind = QColor(s["color"]), int(s["width"]), s["kind"]
    if kind == "image":
        item = ImageItem(s["img"], QRectF(*s["r"]), s.get("opacity", 100))
    elif kind == "step":
        item = StepItem(color, width, int(s.get("n", 1)))
    elif kind in RECT_KINDS:
        item = RectItem(kind, color, width, QRectF(*s["r"]))
    elif kind == "arrow":
        item = ArrowItem(color, width, QPointF(*s["p1"]), QPointF(*s["p2"]))
    elif kind == "pen":
        item = PenItem(color, width, [QPointF(*pt) for pt in s["pts"]])
    else:
        item = TextItem(color, width, s.get("text", ""))
    item.setPos(s["x"], s["y"])
    return item


class ShotScene(QGraphicsScene):
    """截圖底圖 + 標註物件。建立物件、選取移動都在這裡處理；每次變更後呼叫 on_commit 記錄復原點。"""

    image_inserted = pyqtSignal()
    base_changed = pyqtSignal()     # 裁切後底圖尺寸改變
    shape_finished = pyqtSignal(str)   # 拖曳畫完一個物件（參數：物件種類）

    def __init__(self, base: QImage, on_commit):
        super().__init__(QRectF(base.rect()))
        self.base = base
        self.tool = "rect"
        self.color = QColor(PRESET_COLORS[0])
        self.width = 3
        self.restoring = False
        self._on_commit = on_commit
        self._drawing: AnnotItem | None = None
        self._start = QPointF()
        self._z = 0
        self.images: dict[int, QImage] = {}   # 疊加圖片本體（復原時不會遺失）
        self.bases: dict[int, QImage] = {1: base}   # 每次裁切產生的底圖（復原時切回去）
        self.base_id = 1
        self.exporting = 0                    # >0 時物件不畫選取框（匯出、馬賽克合成用）
        self._version = 0                     # 內容一有變動就 +1，馬賽克用來判斷快取是否過期
        self._mosaic_cache: dict[int, tuple] = {}
        self.bg = self.addPixmap(QPixmap.fromImage(base))
        self.bg.setZValue(-1e9)
        self.crop_overlay: CropOverlay | None = None
        self._crop_start: QPointF | None = None

    def commit(self) -> None:
        self._version += 1
        self._on_commit()

    # ---- 物件管理 ----
    def annotations(self) -> list:
        return sorted((i for i in self.items() if isinstance(i, ANNOT_TYPES)), key=lambda i: i.zValue())

    def add_annotation(self, item) -> None:
        self._z += 1
        item.setZValue(self._z)
        self.addItem(item)
        if isinstance(item, TextItem):
            item.on_edit_done = self._text_done

    def _text_done(self, item: TextItem) -> None:
        if self.restoring:
            return
        if not item.toPlainText().strip():
            self.removeItem(item)
        self.commit()

    def editing_text(self) -> TextItem | None:
        fi = self.focusItem()
        return fi if isinstance(fi, TextItem) and fi.editing else None

    def selected_annotations(self) -> list:
        return [i for i in self.selectedItems() if isinstance(i, ANNOT_TYPES)]

    def delete_selected(self) -> None:
        items = self.selected_annotations()
        for i in items:
            self.removeItem(i)
        if items:
            self.commit()

    def apply_style(self, color: QColor | None = None, width: int | None = None) -> None:
        items = self.selected_annotations()
        for i in items:
            i.set_style(color, width)
        if items:
            self.commit()

    def refresh_geometry(self) -> None:
        for i in self.annotations():
            i.refresh_geometry()

    def insert_image(self, img: QImage, center: QPointF) -> ImageItem:
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(1.0)
        img_id = len(self.images) + 1
        self.images[img_id] = img
        # 比截圖大的話先縮到截圖的 80% 以內，之後可再自己拉大
        scale = min(1.0, self.base.width() * 0.8 / img.width(), self.base.height() * 0.8 / img.height())
        w, h = img.width() * scale, img.height() * scale
        item = ImageItem(img_id, QRectF(0, 0, w, h))
        item.setPos(center - QPointF(w / 2, h / 2))
        self.add_annotation(item)
        self.clearSelection()
        item.setSelected(True)
        self.commit()
        self.image_inserted.emit()
        return item

    def apply_opacity(self, pct: int) -> None:
        items = [i for i in self.selected_annotations() if isinstance(i, ImageItem)]
        for i in items:
            i.set_opacity(pct)
        if items:
            self.commit()

    def reorder_selected(self, to_front: bool) -> None:
        items = self.selected_annotations()
        if not items:
            return
        others = [i for i in self.annotations() if i not in items]
        ordered = others + items if to_front else items + others
        for z, i in enumerate(ordered, start=1):
            i.setZValue(z)
        self._z = len(ordered)
        self.commit()

    def snapshot(self) -> dict:
        return {"base": self.base_id, "items": [i.to_state() for i in self.annotations()]}

    def restore(self, state: dict) -> None:
        self.restoring = True
        try:
            self.clear_crop()
            self.clearFocus()
            for i in self.annotations():
                self.removeItem(i)
            if state["base"] != self.base_id:
                self._set_base(state["base"])
            for s in state["items"]:
                self.add_annotation(item_from_state(s))
            self._version += 1
        finally:
            self.restoring = False

    # ---- 馬賽克：取得某物件下方所有內容合成後的畫面 ----
    def composite_below(self, item, rect: QRect) -> QImage | None:
        if rect.width() < 1 or rect.height() < 1:
            return None
        key = (rect.x(), rect.y(), rect.width(), rect.height(), item.zValue(), self._version, self.base_id)
        cached = self._mosaic_cache.get(id(item))
        if cached is not None and cached[0] == key:
            return cached[1]

        img = QImage(rect.size(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(-rect.x(), -rect.y())
        p.drawImage(QRectF(rect), self.base, QRectF(rect))
        opt = QStyleOptionGraphicsItem()
        self.exporting += 1
        try:
            for other in self.annotations():
                if other.zValue() >= item.zValue():
                    break
                if not other.sceneBoundingRect().intersects(QRectF(rect)):
                    continue
                p.save()
                p.setTransform(other.sceneTransform(), True)
                opt.exposedRect = other.boundingRect()
                other.paint(p, opt, None)
                p.restore()
        finally:
            self.exporting -= 1
            p.end()
        self._mosaic_cache[id(item)] = (key, img)
        return img

    # ---- 步驟編號 ----
    def next_step_number(self) -> int:
        numbers = [i.number for i in self.annotations() if isinstance(i, StepItem)]
        return max(numbers, default=0) + 1

    # ---- 裁切 ----
    @property
    def crop_rect(self) -> QRectF | None:
        return self.crop_overlay.rect if self.crop_overlay is not None else None

    def _set_crop(self, rect: QRectF) -> None:
        if self.crop_overlay is None:
            self.crop_overlay = CropOverlay()
            self.addItem(self.crop_overlay)
        self.crop_overlay.set_rect(rect.intersected(self.sceneRect()))

    def clear_crop(self) -> None:
        if self.crop_overlay is not None:
            self.removeItem(self.crop_overlay)
            self.crop_overlay = None
        self._crop_start = None

    def _set_base(self, base_id: int) -> None:
        self.base_id = base_id
        self.base = self.bases[base_id]
        self.bg.setPixmap(QPixmap.fromImage(self.base))
        self.setSceneRect(QRectF(self.base.rect()))
        self.base_changed.emit()

    def apply_crop(self) -> None:
        rect = self.crop_rect
        self.clear_crop()
        if rect is None:
            return
        r = rect.toAlignedRect().intersected(self.base.rect())
        if r.width() < 2 or r.height() < 2:
            return
        new_id = max(self.bases) + 1
        self.bases[new_id] = self.base.copy(r)
        offset = QPointF(r.topLeft())
        for i in self.annotations():           # 物件跟著底圖一起位移
            i.setPos(i.pos() - offset)
        self._set_base(new_id)
        self.commit()

    def render_image(self) -> QImage:
        editing = self.editing_text()
        if editing is not None:
            editing.clearFocus()
        self.clear_crop()
        selected = self.selectedItems()
        self.clearSelection()
        img = QImage(self.base.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self.render(p, QRectF(img.rect()), QRectF(self.base.rect()))
        p.end()
        for i in selected:
            i.setSelected(True)
        return img

    # ---- 滑鼠 ----
    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(e)
            return
        pos = e.scenePos()

        editing = self.editing_text()
        if editing is not None and not editing.sceneBoundingRect().contains(pos):
            editing.clearFocus()          # 點文字外面：先結束輸入，不新增物件
            e.accept()
            return

        if self.tool == "crop":           # 裁切工具：不管點到什麼都是重新拉範圍
            self.clearSelection()
            self._crop_start = pos
            self._set_crop(QRectF(pos, pos))
            e.accept()
            return

        under = [i for i in self.items(pos) if isinstance(i, ANNOT_TYPES)]
        top = under[0] if under else None

        # 點到物件 → 交給物件處理（選取、拖曳、拉控制點）；不論目前是哪個工具都一樣。
        # 唯一例外：文字工具點到「還沒選取」的文字 → 直接進入編輯
        text_edit_click = self.tool == "text" and isinstance(top, TextItem) and not top.isSelected()
        if self.tool == "select" or (top is not None and not text_edit_click):
            super().mousePressEvent(e)
            return

        if self.tool == "step":
            self.clearSelection()
            item = StepItem(self.color, self.width, self.next_step_number())
            item.setPos(pos)
            self.add_annotation(item)
            item.setSelected(True)
            self.commit()
            e.accept()
            return

        if self.tool == "text":
            self.clearSelection()
            if isinstance(top, TextItem):
                top.setSelected(True)
                top.start_edit()
            else:
                item = TextItem(self.color, self.width)
                item.setPos(pos)
                self.add_annotation(item)
                item.setSelected(True)
                item.start_edit()
            e.accept()
            return

        self.clearSelection()
        if self.tool in RECT_KINDS:
            item = RectItem(self.tool, self.color, self.width)
        elif self.tool == "arrow":
            item = ArrowItem(self.color, self.width)
        else:
            item = PenItem(self.color, self.width)
        item.setPos(pos)
        self.add_annotation(item)
        self._drawing = item
        self._start = pos
        e.accept()

    def mouseMoveEvent(self, e):
        if e.buttons() != Qt.MouseButton.NoButton:
            self._version += 1            # 拖曳中內容在變，馬賽克要即時重算
        if self._crop_start is not None:
            self._set_crop(QRectF(self._crop_start, e.scenePos()).normalized())
            return
        if self._drawing is not None:
            self._drawing.set_drag(e.scenePos() - self._start)
            return
        super().mouseMoveEvent(e)

    def mouseDoubleClickEvent(self, e):
        if self.tool == "crop" and self.crop_rect is not None and self.crop_rect.contains(e.scenePos()):
            self.apply_crop()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def mouseReleaseEvent(self, e):
        if self._crop_start is not None:
            self._crop_start = None
            r = self.crop_rect
            if r is None or r.width() < 3 or r.height() < 3:
                self.clear_crop()
            return
        if self._drawing is not None:
            item, self._drawing = self._drawing, None
            r = item.content_rect().normalized()
            if r.width() < 3 and r.height() < 3:      # 只是點一下，不建立物件
                self.removeItem(item)
            else:
                item.finish_drag()
                item.setSelected(True)                # 畫完直接是選取狀態，可以馬上調整
                self.commit()
                self.shape_finished.emit(item.kind)
            return
        super().mouseReleaseEvent(e)
        self.commit()                             # 移動或調整大小後記錄（沒變就不記）


IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")


def image_from_mime(md) -> QImage | None:
    """從剪貼簿或拖放內容取出圖片：圖片資料，或圖片檔案"""
    if md is None:
        return None
    if md.hasImage():
        img = QImage(md.imageData())
        if not img.isNull():
            return img
    if md.hasUrls():
        for url in md.urls():
            path = url.toLocalFile()
            if path and Path(path).suffix.lower() in IMAGE_SUFFIXES:
                img = QImage(path)
                if not img.isNull():
                    return img
    return None


class ShotView(QGraphicsView):
    def __init__(self, scene: ShotScene, zoom: float):
        super().__init__(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setBackgroundBrush(QColor("#3a3a3a"))
        self.setTransform(QTransform.fromScale(zoom, zoom))
        self.setAcceptDrops(True)

    def zoom(self) -> float:
        return self.transform().m11()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            factor = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
            z = min(max(self.zoom() * factor, 0.1), 8.0)
            self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
            self.setTransform(QTransform.fromScale(z, z))
            self.scene().refresh_geometry()
            return
        super().wheelEvent(e)

    def dragEnterEvent(self, e):
        if image_from_mime(e.mimeData()) is not None:
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction()

    def dropEvent(self, e):
        img = image_from_mime(e.mimeData())
        if img is not None:
            self.scene().insert_image(img, self.mapToScene(e.position().toPoint()))
            e.acceptProposedAction()

    def keyPressEvent(self, e):
        sc = self.scene()
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and sc.crop_rect is not None:
            sc.apply_crop()
            return
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and sc.editing_text() is None:
            sc.delete_selected()
            return
        super().keyPressEvent(e)


class PinWindow(QWidget):
    """釘選到螢幕：浮在最上層的截圖小視窗。拖曳移動、滾輪縮放、Ctrl+滾輪調透明度、雙擊或 Esc 關閉。"""

    _open: list = []   # 保留參考，避免被回收

    def __init__(self, image: QImage, zoom: float):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.image = image
        self.pix = QPixmap.fromImage(image)
        self.base_zoom = zoom
        self.scale = 1.0
        self._drag: QPoint | None = None
        self.setToolTip("拖曳移動｜滾輪縮放｜Ctrl+滾輪 透明度｜雙擊或 Esc 關閉｜右鍵更多")
        self._apply_size()
        PinWindow._open.append(self)
        self.destroyed.connect(lambda _=None, w=self: PinWindow._open.remove(w) if w in PinWindow._open else None)

    def _apply_size(self) -> None:
        s = self.base_zoom * self.scale
        self.resize(max(24, round(self.pix.width() * s)) + 2, max(24, round(self.pix.height() * s)) + 2)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(self.rect().adjusted(1, 1, -1, -1), self.pix)
        p.setPen(QPen(QColor("#2563eb"), 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.pos()
        elif e.button() == Qt.MouseButton.RightButton:
            menu = QMenu(self)
            menu.addAction("複製", lambda: QGuiApplication.clipboard().setImage(self.image))
            menu.addAction("原始大小", lambda: self._zoom_to(1.0))
            menu.addSeparator()
            menu.addAction("關閉", self.close)
            menu.exec(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _e):
        self._drag = None

    def mouseDoubleClickEvent(self, _e):
        self.close()

    def wheelEvent(self, e):
        up = e.angleDelta().y() > 0
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.setWindowOpacity(min(1.0, max(0.2, self.windowOpacity() + (0.1 if up else -0.1))))
        else:
            self._zoom_to(min(5.0, max(0.1, self.scale * (1.1 if up else 1 / 1.1))))

    def _zoom_to(self, scale: float) -> None:
        self.scale = scale
        self._apply_size()
        self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close()
        elif e.matches(QKeySequence.StandardKey.Copy):
            QGuiApplication.clipboard().setImage(self.image)


class ShotPage(QWidget):
    """一個分頁 = 一張截圖：畫布、標註物件、復原紀錄。"""

    changed = pyqtSignal()   # 內容或未儲存狀態改變（更新分頁標題用）
    _counter = 0

    def __init__(self, image: QImage, dpr: float):
        super().__init__()
        ShotPage._counter += 1
        self.number = ShotPage._counter
        self.dirty = False
        self._restoring = False

        self.scene = ShotScene(image, self.commit)
        self.scene.setParent(self)    # 跟著分頁一起釋放
        self._history: list[dict] = [self.scene.snapshot()]
        self._hist_idx = 0
        self.zoom = 1.0 / dpr if dpr > 0 else 1.0
        self.view = ShotView(self.scene, self.zoom)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)

    def name(self) -> str:
        return f"截圖 {self.number}"

    def title(self) -> str:
        return self.name() + (" *" if self.has_unsaved() else "")

    @property
    def image_size(self) -> QSize:
        return self.scene.base.size()

    def has_unsaved(self) -> bool:
        return self.dirty and self._history[self._hist_idx] != self._history[0]

    def mark_clean(self) -> None:
        self.dirty = False
        self.changed.emit()

    def view_center(self) -> QPointF:
        return self.view.mapToScene(self.view.viewport().rect().center())

    # ---- 復原 ----
    def commit(self) -> None:
        if self._restoring or self.scene.restoring:
            return
        state = self.scene.snapshot()
        if state == self._history[self._hist_idx]:
            return
        del self._history[self._hist_idx + 1:]
        self._history.append(state)
        self._hist_idx += 1
        self.dirty = True
        self.changed.emit()

    def _restore(self, idx: int) -> None:
        self._restoring = True
        try:
            self._hist_idx = idx
            self.scene.restore(self._history[idx])
        finally:
            self._restoring = False
        self.dirty = True
        self.changed.emit()

    def undo(self) -> None:
        editing = self.scene.editing_text()
        if editing is not None:
            editing.clearFocus()
        if self._hist_idx > 0:
            self._restore(self._hist_idx - 1)

    def redo(self) -> None:
        if self._hist_idx < len(self._history) - 1:
            self._restore(self._hist_idx + 1)


class ShotEditor(QMainWindow):
    """截圖編輯視窗：每張截圖一個分頁，工具列共用；可把目前分頁疊加到其他分頁。"""

    last_dir = ""   # 同一次執行中記住上次儲存的資料夾

    def __init__(self):
        super().__init__(None)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("截圖編輯")
        self.tool = "rect"
        self.color = QColor(PRESET_COLORS[0])
        self.width = 3

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(lambda i: self.close_page(self.tabs.widget(i)))
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self.tabs)

        # ── 第一排：工具、顏色、粗細 ──
        tb = self.addToolBar("工具")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        tools = QActionGroup(self)
        self._tool_actions: dict[str, QAction] = {}
        for key, label in TOOLS:
            act = QAction(label, self, checkable=True)
            act.triggered.connect(lambda _c=False, k=key: self.set_tool(k))
            tools.addAction(act)
            tb.addAction(act)
            self._tool_actions[key] = act
            if key == self.tool:
                act.setChecked(True)
        tb.addSeparator()

        colors = QActionGroup(self)
        for hex_color in PRESET_COLORS:
            act = QAction(self._swatch(QColor(hex_color)), "", self, checkable=True)
            act.setToolTip(hex_color)
            act.triggered.connect(lambda _c=False, h=hex_color: self.set_color(QColor(h)))
            colors.addAction(act)
            tb.addAction(act)
            # 工具列整體是「只顯示文字」，色塊沒有文字會變成空白按鈕 → 色塊按鈕單獨改成只顯示圖示
            tb.widgetForAction(act).setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            if hex_color == PRESET_COLORS[0]:
                act.setChecked(True)
        self._custom_color = QAction("其他顏色…", self, checkable=True)
        self._custom_color.triggered.connect(self._pick_color)
        colors.addAction(self._custom_color)
        tb.addAction(self._custom_color)
        tb.widgetForAction(self._custom_color).setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        tb.addSeparator()

        tb.addWidget(QLabel(" 粗細 "))
        self.width_spin = QSpinBox()
        self.width_spin.setRange(1, 20)
        self.width_spin.setValue(self.width)
        self.width_spin.setToolTip("線條粗細；文字大小與馬賽克格子也會跟著變（有選取物件時直接套用）")
        self.width_spin.valueChanged.connect(self.set_width)
        tb.addWidget(self.width_spin)

        # ── 第二排：圖片、排列、編輯、輸出 ──
        self.addToolBarBreak()
        tb = self.addToolBar("操作")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        overlay_btn = QToolButton()
        overlay_btn.setText("疊加到分頁 ▾")
        overlay_btn.setToolTip("把目前這張（含標註）疊到另一個分頁上，變成可移動、縮放的圖片")
        overlay_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.overlay_menu = QMenu(overlay_btn)
        self.overlay_menu.aboutToShow.connect(self._fill_overlay_menu)
        overlay_btn.setMenu(self.overlay_menu)
        tb.addWidget(overlay_btn)

        paste = QAction("貼上圖片", self)
        paste.setShortcut(QKeySequence.StandardKey.Paste)
        paste.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        paste.setToolTip("把剪貼簿裡的圖片疊到目前分頁（Ctrl+V）")
        paste.triggered.connect(self.paste_image)
        tb.addAction(paste)
        insert = QAction("插入圖片檔…", self)
        insert.setToolTip("選擇圖片檔疊到目前分頁（也可以直接把圖片檔拖進來）")
        insert.triggered.connect(self.insert_image_file)
        tb.addAction(insert)

        tb.addWidget(QLabel(" 透明度 "))
        self.opacity_spin = QSpinBox()
        self.opacity_spin.setRange(10, 100)
        self.opacity_spin.setSingleStep(10)
        self.opacity_spin.setSuffix("%")
        self.opacity_spin.setValue(100)
        self.opacity_spin.setToolTip("選取疊上去的圖片後調整")
        self.opacity_spin.valueChanged.connect(lambda v: self.page() and self.page().scene.apply_opacity(v))
        tb.addWidget(self.opacity_spin)
        tb.addSeparator()

        for label, tip, slot in [
            ("置頂", "把選取的物件移到最上層", lambda: self.page() and self.page().scene.reorder_selected(True)),
            ("置底", "把選取的物件移到最下層（仍在截圖上方）",
             lambda: self.page() and self.page().scene.reorder_selected(False)),
            ("刪除", "刪除選取的物件（Delete）", lambda: self.page() and self.page().scene.delete_selected()),
        ]:
            act = QAction(label, self)
            act.setToolTip(tip)
            act.triggered.connect(slot)
            tb.addAction(act)
        tb.addSeparator()

        for label, shortcut, slot, tip in [
            ("復原", QKeySequence(QKeySequence.StandardKey.Undo), self.undo, ""),
            ("重做", QKeySequence(QKeySequence.StandardKey.Redo), self.redo, ""),
            ("複製", QKeySequence(QKeySequence.StandardKey.Copy), self.copy, "複製到剪貼簿"),
            ("儲存…", QKeySequence(QKeySequence.StandardKey.Save), self.save, "選擇位置與檔名儲存"),
            ("快速存檔", QKeySequence("Ctrl+Shift+S"), self.quick_save, "直接存成 PNG 到上次的資料夾，不跳視窗"),
            ("釘選", QKeySequence("Ctrl+T"), self.pin, "把目前這張變成浮在最上層的小視窗"),
            ("擷取文字", QKeySequence("Ctrl+Shift+O"), self.extract_text,
             "辨識圖中的文字；用裁切工具框出範圍時只辨識框內"),
        ]:
            act = QAction(label, self)
            act.setShortcut(shortcut)
            act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            act.setToolTip(f"{tip or label}（{act.shortcut().toString()}）")
            act.triggered.connect(slot)
            tb.addAction(act)

        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self._on_escape)
        QShortcut(QKeySequence("Ctrl+Tab"), self, lambda: self._step_tab(1))
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, lambda: self._step_tab(-1))
        self.statusBar().showMessage("截圖會加到新分頁｜「疊加到分頁」把這張蓋到另一張上｜物件可拖曳、拉控制點調整｜"
                                     "雙擊文字可修改｜Ctrl+Tab 切換分頁")

    @staticmethod
    def _swatch(color: QColor) -> QIcon:
        pm = QPixmap(18, 18)
        pm.fill(color)
        p = QPainter(pm)
        p.setPen(QColor("#888888"))
        p.drawRect(0, 0, 17, 17)
        p.end()
        return QIcon(pm)

    # ---- 分頁 ----
    def page(self) -> ShotPage | None:
        w = self.tabs.currentWidget()
        return w if isinstance(w, ShotPage) else None

    def pages(self) -> list[ShotPage]:
        return [self.tabs.widget(i) for i in range(self.tabs.count())]

    def add_page(self, image: QImage, dpr: float) -> ShotPage:
        page = ShotPage(image, dpr)
        page.changed.connect(lambda p=page: self._update_tab_title(p))
        page.scene.selectionChanged.connect(self._sync_controls)
        page.scene.image_inserted.connect(lambda: self.set_tool("select"))   # 疊上圖片後方便直接整張拖
        page.scene.shape_finished.connect(self._on_shape_finished)
        page.scene.base_changed.connect(lambda p=page: self._on_base_changed(p))
        first = self.tabs.count() == 0
        idx = self.tabs.addTab(page, page.title())
        self.tabs.setTabToolTip(idx, f"{image.width()} × {image.height()}")
        self._apply_settings(page)
        self.tabs.setCurrentIndex(idx)
        if first:
            self._fit_window(page)
        return page

    def _fit_window(self, page: ShotPage) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()
        w = min(max(round(page.image_size.width() * page.zoom) + 40, 900), int(avail.width() * 0.9))
        h = min(round(page.image_size.height() * page.zoom) + 170, int(avail.height() * 0.9))
        self.resize(w, max(h, 360))
        self.move(avail.center() - self.rect().center())

    def _update_tab_title(self, page: ShotPage) -> None:
        idx = self.tabs.indexOf(page)
        if idx >= 0:
            self.tabs.setTabText(idx, page.title())

    def _apply_settings(self, page: ShotPage) -> None:
        sc = page.scene
        sc.tool, sc.color, sc.width = self.tool, QColor(self.color), self.width
        if self.tool == "select":
            page.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
            page.view.viewport().setCursor(Qt.CursorShape.ArrowCursor)
        else:
            page.view.setDragMode(QGraphicsView.DragMode.NoDrag)
            page.view.viewport().setCursor(Qt.CursorShape.IBeamCursor if self.tool == "text"
                                           else Qt.CursorShape.CrossCursor)

    def _on_base_changed(self, page: ShotPage) -> None:
        idx = self.tabs.indexOf(page)
        if idx >= 0:
            self.tabs.setTabToolTip(idx, f"{page.image_size.width()} × {page.image_size.height()}")
        if page is self.page():
            self._on_tab_changed(idx)

    def _on_tab_changed(self, _idx: int) -> None:
        page = self.page()
        if page is not None:
            self._apply_settings(page)
            self.setWindowTitle(f"截圖編輯 — {page.name()}（{page.image_size.width()} × {page.image_size.height()}）")

    def _step_tab(self, step: int) -> None:
        n = self.tabs.count()
        if n:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + step) % n)

    # ---- 疊加到其他分頁 ----
    def _fill_overlay_menu(self) -> None:
        self.overlay_menu.clear()
        current = self.page()
        others = [p for p in self.pages() if p is not current]
        if not others:
            act = self.overlay_menu.addAction("（目前只有一個分頁，再截一張圖就會出現在這裡）")
            act.setEnabled(False)
            return
        for p in others:
            size = f"{p.image_size.width()}×{p.image_size.height()}"
            self.overlay_menu.addAction(f"疊加到「{p.name()}」（{size}）", lambda p=p: self.overlay_to(p))

    def overlay_to(self, target: ShotPage) -> None:
        source = self.page()
        if source is None or source is target:
            return
        img = source.scene.render_image()
        self.tabs.setCurrentWidget(target)
        target.scene.insert_image(img, target.view_center())
        self.statusBar().showMessage(f"已把「{source.name()}」疊到「{target.name()}」：拖曳移動，拉四個角等比縮放，"
                                     "可調透明度", 6000)

    # ---- 工具與樣式 ----
    TOOL_TIPS = {
        "step": "編號：在圖上點一下放一個編號，會自動遞增；雙擊編號可修改數字，「粗細」調整大小",
        "crop": "裁切：拖曳框出要保留的範圍，按 Enter 或雙擊範圍內套用，Esc 取消（可用復原還原）",
    }

    # 畫完一個就切回「選取」的工具（像 PowerPoint）：框、箭頭通常一次只畫一個，接著要移動或調整它。
    # 畫筆（一筆接一筆寫字）、編號（連續點 ①②③）、文字維持原工具。
    AUTO_SELECT_TOOLS = ("rect", "ellipse", "arrow", "highlight", "mosaic")

    def _on_shape_finished(self, kind: str) -> None:
        if self.tool in self.AUTO_SELECT_TOOLS and kind == self.tool:
            self.set_tool("select")
            self.statusBar().showMessage("已切換到「選取」：拖曳移動、拉控制點調整大小；要再畫請點工具列的工具", 5000)

    def set_tool(self, key: str) -> None:
        self.tool = key
        self._tool_actions[key].setChecked(True)
        for p in self.pages():
            if key != "crop":
                p.scene.clear_crop()
            self._apply_settings(p)
            for item in p.scene.annotations():   # 抓取範圍隨工具改變
                item.refresh_geometry()
        if key in self.TOOL_TIPS:
            self.statusBar().showMessage(self.TOOL_TIPS[key], 8000)

    def set_color(self, color: QColor) -> None:
        self.color = QColor(color)
        for p in self.pages():
            p.scene.color = QColor(color)
        if self.page():
            self.page().scene.apply_style(color=color)

    def set_width(self, value: int) -> None:
        self.width = value
        for p in self.pages():
            p.scene.width = value
        if self.page():
            self.page().scene.apply_style(width=value)

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(self.color, self, "選擇顏色")
        if c.isValid():
            self._custom_color.setIcon(self._swatch(c))
            self.set_color(c)

    def _sync_controls(self) -> None:
        """選到圖片時，透明度欄位顯示該圖片目前的值"""
        page = self.page()
        if page is None or self.sender() is not page.scene:
            return
        images = [i for i in page.scene.selected_annotations() if isinstance(i, ImageItem)]
        if images:
            self.opacity_spin.blockSignals(True)
            self.opacity_spin.setValue(images[0].opacity_pct)
            self.opacity_spin.blockSignals(False)

    # ---- 編輯 ----
    def undo(self) -> None:
        if self.page():
            self.page().undo()

    def redo(self) -> None:
        if self.page():
            self.page().redo()

    def paste_image(self) -> None:
        page = self.page()
        if page is None:
            return
        editing = page.scene.editing_text()
        if editing is not None:                       # 正在打字時，Ctrl+V 貼上文字
            editing.textCursor().insertText(QGuiApplication.clipboard().text())
            return
        img = image_from_mime(QGuiApplication.clipboard().mimeData())
        if img is None:
            self.statusBar().showMessage("剪貼簿裡沒有圖片", 3000)
            return
        page.scene.insert_image(img, page.view_center())
        self.statusBar().showMessage("已疊加圖片：拖曳移動，拉四個角等比縮放，可調透明度", 5000)

    def insert_image_file(self) -> None:
        page = self.page()
        if page is None:
            return
        folder = ShotEditor.last_dir or QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        path, _ = QFileDialog.getOpenFileName(self, "插入圖片", folder,
                                              "圖片 (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            QMessageBox.warning(self, "無法開啟", f"無法讀取圖片：{path}")
            return
        page.scene.insert_image(img, page.view_center())

    def _on_escape(self) -> None:
        page = self.page()
        if page is None:
            self.close()
            return
        editing = page.scene.editing_text()
        if page.scene.crop_rect is not None:
            page.scene.clear_crop()
        elif editing is not None:
            editing.clearFocus()
        elif page.scene.selected_annotations():
            page.scene.clearSelection()
        else:
            self.close_page(page)

    # ---- 輸出 ----
    def copy(self) -> None:
        page = self.page()
        if page is None:
            return
        editing = page.scene.editing_text()
        if editing is not None and editing.textCursor().hasSelection():   # 正在編輯文字時，Ctrl+C 複製選取的文字
            QGuiApplication.clipboard().setText(editing.textCursor().selectedText())
            return
        QGuiApplication.clipboard().setImage(page.scene.render_image())
        page.mark_clean()
        self.statusBar().showMessage(f"已把「{page.name()}」複製到剪貼簿", 3000)

    @staticmethod
    def default_folder() -> Path:
        folder = Path(ShotEditor.last_dir) if ShotEditor.last_dir else \
            Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)) / APP_NAME
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def quick_save(self) -> None:
        page = self.page()
        if page is None:
            return
        folder = self.default_folder()
        stamp = QDateTime.currentDateTime().toString("yyyyMMdd_HHmmss")
        path = folder / f"截圖_{stamp}.png"
        n = 2
        while path.exists():                       # 同一秒存兩次不會互相覆蓋
            path = folder / f"截圖_{stamp}_{n}.png"
            n += 1
        if not page.scene.render_image().save(str(path), "PNG"):
            QMessageBox.warning(self, "儲存失敗", f"無法寫入：{path}")
            log.warning(f"快速存檔失敗：{path}")
            return
        page.mark_clean()
        self.statusBar().showMessage(f"已快速存檔：{path}", 6000)

    def extract_text(self) -> None:
        page = self.page()
        if page is None:
            return
        crop = QRectF(page.scene.crop_rect) if page.scene.crop_rect is not None else None
        full = page.scene.render_image()
        img = full if crop is None else full.copy(crop.toAlignedRect().intersected(full.rect()))
        start_ocr(self, img)

    def pin(self) -> None:
        page = self.page()
        if page is None:
            return
        win = PinWindow(page.scene.render_image(), page.zoom)
        center = self.geometry().center()
        win.move(center.x() - win.width() // 2 + 40, center.y() - win.height() // 2 + 40)
        win.show()
        win.raise_()
        win.activateWindow()         # 讓 Esc、Ctrl+C 由釘選視窗接收
        self.statusBar().showMessage("已釘選：拖曳移動、滾輪縮放、Ctrl+滾輪 透明度、雙擊或 Esc 關閉", 6000)

    def save(self) -> bool:
        page = self.page()
        if page is None:
            return False
        folder = ShotEditor.last_dir or str(
            Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)) / APP_NAME)
        Path(folder).mkdir(parents=True, exist_ok=True)
        name = "截圖_" + QDateTime.currentDateTime().toString("yyyyMMdd_HHmmss") + ".png"
        path, chosen = QFileDialog.getSaveFileName(self, f"儲存「{page.name()}」", str(Path(folder) / name),
                                                   "PNG 圖片 (*.png);;JPEG 圖片 (*.jpg *.jpeg)")
        if not path:
            return False
        p = Path(path)
        if p.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            p = p.with_suffix(".jpg" if "JPEG" in chosen else ".png")
        is_jpg = p.suffix.lower() in (".jpg", ".jpeg")

        img = page.scene.render_image()
        if is_jpg:
            img = img.convertToFormat(QImage.Format.Format_RGB32)
        if not img.save(str(p), "JPG" if is_jpg else "PNG", 92 if is_jpg else -1):
            QMessageBox.warning(self, "儲存失敗", f"無法寫入：{p}")
            return False

        ShotEditor.last_dir = str(p.parent)
        page.mark_clean()
        self.statusBar().showMessage(f"已儲存：{p}", 5000)
        return True

    # ---- 關閉 ----
    def _confirm_page(self, page: ShotPage) -> bool:
        """有未複製／未儲存的標註時詢問；回傳 True 表示可以關閉這個分頁"""
        editing = page.scene.editing_text()
        if editing is not None:
            editing.clearFocus()
        if not page.has_unsaved():
            return True
        self.tabs.setCurrentWidget(page)
        box = QMessageBox(QMessageBox.Icon.Question, "尚未複製或儲存",
                          f"「{page.name()}」標註過還沒複製或儲存，要怎麼處理？", parent=self)
        copy_btn = box.addButton("複製後關閉", QMessageBox.ButtonRole.AcceptRole)
        save_btn = box.addButton("儲存…", QMessageBox.ButtonRole.AcceptRole)
        discard_btn = box.addButton("直接關閉", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is copy_btn:
            self.copy()
            return True
        if clicked is save_btn:
            return self.save()
        return clicked is discard_btn

    def close_page(self, page: ShotPage | None) -> None:
        if page is None or not self._confirm_page(page):
            return
        self.tabs.removeTab(self.tabs.indexOf(page))
        page.deleteLater()
        if self.tabs.count() == 0:
            self.close()

    def closeEvent(self, e):
        for page in self.pages():
            if not self._confirm_page(page):
                e.ignore()
                return
        e.accept()


# ─────────────────────────── 螢幕錄影 ───────────────────────────

AUDIO_RATE = 48000
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def find_ffmpeg() -> str | None:
    """依序找：程式旁邊的 ffmpeg.exe → 系統 PATH → pip 安裝的 imageio-ffmpeg 內附版本"""
    for candidate in (APP_DIR / "ffmpeg.exe", APP_DIR / "ffmpeg" / "bin" / "ffmpeg.exe"):
        if candidate.exists():
            return str(candidate)
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def audio_available() -> bool:
    return all(importlib.util.find_spec(m) is not None for m in ("soundcard", "numpy"))


_SOUNDCARD_LOCK = threading.Lock()


def _load_soundcard():
    """載入 soundcard。它第一次載入時會自己初始化「這條執行緒」的 COM，
    如果事先已經初始化過，它會把 Windows 回傳的「已初始化」誤判成錯誤（Error 0x100000001），
    所以：載入一定要在 CoInitializeEx 之前，而且同一時間只能有一條執行緒在載入。"""
    with _SOUNDCARD_LOCK:
        import soundcard
        return soundcard


class MicLister(QObject):
    """在背景執行緒列出麥克風名稱（soundcard 不能在 Qt 主執行緒使用）"""

    done = pyqtSignal(list, str)   # (名稱清單, 錯誤訊息)

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        ole32 = None
        try:
            sc = _load_soundcard()
            if sys.platform == "win32":
                hr = ctypes.windll.ole32.CoInitializeEx(None, 0)
                if hr in (0, 1):
                    ole32 = ctypes.windll.ole32
            names = [m.name for m in sc.all_microphones(include_loopback=False)]
            self.done.emit(names, "")
        except Exception as e:
            self.done.emit([], str(e))
        finally:
            if ole32:
                ole32.CoUninitialize()


class AudioTrack(threading.Thread):
    """在背景錄一路聲音到 WAV，並記錄開始時間（用來和畫面對齊）。
    kind = "mic"（預設麥克風）或 "loopback"（預設喇叭正在播放的聲音）"""

    def __init__(self, label: str, kind: str, path: Path, device_name: str = ""):
        super().__init__(daemon=True)
        self.label = label
        self.kind = kind
        self.path = path
        self.device_name = device_name          # 指定的麥克風名稱；空字串＝系統預設
        self.stop_event = threading.Event()
        self.start_time: float | None = None   # 第一個樣本的時間（epoch 秒）
        self.frames = 0
        self.error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.start_time is not None and self.frames > 0

    def run(self) -> None:
        ole32 = None
        try:
            sc = _load_soundcard()
            import numpy as np

            # soundcard 只會初始化「載入它的那條」執行緒；其他執行緒要自己初始化 COM。
            # 回傳 0（成功）或 1（這條執行緒已初始化過）都要配對一次 CoUninitialize。
            if sys.platform == "win32":
                hr = ctypes.windll.ole32.CoInitializeEx(None, 0)   # COINIT_MULTITHREADED
                if hr in (0, 1):
                    ole32 = ctypes.windll.ole32

            if self.kind == "mic":
                device, channels = None, 1
                if self.device_name:
                    try:
                        device = sc.get_microphone(self.device_name)
                    except Exception:
                        log.warning(f"找不到指定的麥克風「{self.device_name}」，改用系統預設")
                device = device or sc.default_microphone()
            else:
                device = sc.get_microphone(id=str(sc.default_speaker().id), include_loopback=True)
                channels = 2

            with wave.open(str(self.path), "wb") as wf:
                wf.setnchannels(channels)
                wf.setsampwidth(2)
                wf.setframerate(AUDIO_RATE)
                with device.recorder(samplerate=AUDIO_RATE, channels=channels) as rec:
                    while not self.stop_event.is_set():
                        data = rec.record(numframes=None)
                        now = time.time()
                        n = len(data)
                        if n == 0:
                            time.sleep(0.005)
                            continue
                        if self.start_time is None:
                            self.start_time = now - n / AUDIO_RATE
                        # 裝置在沒聲音時可能不送資料，依實際經過時間補靜音，避免聲音越來越超前
                        gap = int((now - self.start_time) * AUDIO_RATE) - (self.frames + n)
                        if gap > AUDIO_RATE // 5:
                            wf.writeframes(np.zeros((gap, channels), dtype=np.int16).tobytes())
                            self.frames += gap
                        pcm = (np.clip(data.reshape(-1, channels), -1.0, 1.0) * 32767).astype(np.int16)
                        wf.writeframes(pcm.tobytes())
                        self.frames += n
        except Exception as e:
            self.error = f"{self.label}：{e}"
        finally:
            if ole32:
                ole32.CoUninitialize()


# ── 錄影的擷取與編碼方式 ──
# 優先：DDA（Desktop Duplication，由顯示卡擷取畫面）＋顯示卡硬體編碼。實測 1080p：
#   舊方式 GDI 擷取＋CPU 編碼只有約 19 fps；DDA＋Intel 顯示卡編碼可達完整 30 fps，CPU 用量少約 87%。
# 每台電腦的顯示卡不同，第一次使用時依序試 Intel → NVIDIA → AMD → CPU，用第一個能動的；
# 錄影範圍跨兩個螢幕、或 DDA 無法啟動時，自動退回原本的 GDI 擷取＋CPU 編碼。

ENCODER_ARGS = {
    "h264_qsv": ["-c:v", "h264_qsv", "-global_quality", "23"],
    "h264_nvenc": ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "23"],
    "h264_amf": ["-c:v", "h264_amf", "-rc", "cqp", "-qp_i", "23", "-qp_p", "23"],
    "libx264": ["-c:v", "libx264", "-preset", "superfast", "-crf", "23"],
}
ENCODER_LABELS = {"h264_qsv": "Intel 顯示卡", "h264_nvenc": "NVIDIA 顯示卡", "h264_amf": "AMD 顯示卡",
                  "libx264": "CPU"}
GDI_CAPTURE = {"dda": False, "encoder": "libx264"}


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class _DXGI_OUTPUT_DESC(ctypes.Structure):
    _fields_ = [("DeviceName", wintypes.WCHAR * 32), ("DesktopCoordinates", wintypes.RECT),
                ("AttachedToDesktop", wintypes.BOOL), ("Rotation", wintypes.UINT), ("Monitor", wintypes.HMONITOR)]


def _com(obj, index: int, *argtypes):
    """呼叫 COM 物件 vtable 上第 index 個方法"""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtbl[index])


def dxgi_outputs() -> list[tuple[int, tuple]]:
    """FFmpeg ddagrab 的 output_idx → 該螢幕的實際像素範圍 (left, top, right, bottom)。
    ddagrab 用第一張顯示卡的輸出順序，跟 Windows 的 DISPLAY1/2 編號不一定相同（實測這台就是相反），
    所以向 DirectX 查每個輸出的桌面座標來對應。"""
    iid = _GUID(0x770AAE78, 0xF26F, 0x4DBA, (ctypes.c_ubyte * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87))
    dxgi = ctypes.WinDLL("dxgi")
    dxgi.CreateDXGIFactory1.argtypes = [ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]
    dxgi.CreateDXGIFactory1.restype = ctypes.c_long
    factory = ctypes.c_void_p()
    if dxgi.CreateDXGIFactory1(ctypes.byref(iid), ctypes.byref(factory)) < 0:
        return []
    result = []
    try:
        adapter = ctypes.c_void_p()
        if _com(factory, 7, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p))(factory, 0, ctypes.byref(adapter)) < 0:
            return []
        try:
            i = 0
            while True:
                out = ctypes.c_void_p()
                if _com(adapter, 7, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p))(adapter, i, ctypes.byref(out)) < 0:
                    break
                desc = _DXGI_OUTPUT_DESC()
                _com(out, 7, ctypes.POINTER(_DXGI_OUTPUT_DESC))(out, ctypes.byref(desc))
                _com(out, 2)(out)                          # Release
                r = desc.DesktopCoordinates
                if desc.AttachedToDesktop:
                    result.append((i, (r.left, r.top, r.right, r.bottom)))
                i += 1
        finally:
            _com(adapter, 2)(adapter)
    finally:
        _com(factory, 2)(factory)
    return result


def dda_output_for(x: int, y: int, w: int, h: int) -> tuple[int, int, int] | None:
    """錄影範圍完全在某個 DDA 輸出內 → (output_idx, 輸出內的 x, y)；跨螢幕或查不到時回傳 None"""
    try:
        outputs = dxgi_outputs()
    except Exception:
        log.exception("查詢 DXGI 輸出失敗")
        return None
    for idx, (left, top, right, bottom) in outputs:
        if left <= x and top <= y and x + w <= right and y + h <= bottom:
            return idx, x - left, y - top
    return None


def dda_video_filter(encoder: str) -> str:
    """ddagrab 之後接到編碼器的濾鏡。Intel 可以直接在顯示卡上轉交（不經過系統記憶體，最省 CPU）"""
    if encoder == "h264_qsv":
        return "hwmap=derive_device=qsv,format=qsv"
    return "hwdownload,format=bgra,format=" + ("yuv420p" if encoder == "libx264" else "nv12")


_REC_CAPTURE: dict | None = None
_REC_CAPTURE_LOCK = threading.Lock()


def recording_capture(ffmpeg: str) -> dict:
    """決定錄影方式（結果會記住）：{"dda": 是否用 DDA, "encoder": 編碼器}。第一次呼叫約 1～3 秒，請在背景執行"""
    global _REC_CAPTURE
    with _REC_CAPTURE_LOCK:
        if _REC_CAPTURE is not None:
            return _REC_CAPTURE
        result = dict(GDI_CAPTURE)
        try:
            outputs = dxgi_outputs()
        except Exception:
            outputs = []
        if outputs:
            idx = outputs[0][0]
            for enc in ("h264_qsv", "h264_nvenc", "h264_amf", "libx264"):
                cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                       f"ddagrab=output_idx={idx}:framerate=30:video_size=320x240",
                       "-vf", dda_video_filter(enc), *ENCODER_ARGS[enc], "-frames:v", "5", "-f", "null", "-"]
                try:
                    ok = subprocess.run(cmd, capture_output=True, timeout=15, creationflags=NO_WINDOW).returncode == 0
                except (OSError, subprocess.TimeoutExpired):
                    ok = False
                if ok:
                    result = {"dda": True, "encoder": enc}
                    break
        log.info(f"錄影方式：{'DDA 擷取' if result['dda'] else 'GDI 擷取'}＋{ENCODER_LABELS[result['encoder']]}編碼")
        _REC_CAPTURE = result
        return result


def mark_dda_broken() -> None:
    """DDA 實際錄影時無法啟動 → 這次執行期間都改用 GDI＋CPU"""
    global _REC_CAPTURE
    with _REC_CAPTURE_LOCK:
        _REC_CAPTURE = dict(GDI_CAPTURE)


class _Segment:
    """暫停會把錄影切成好幾段；每段有自己的 FFmpeg 程序與聲音檔，停止後再接起來。"""

    def __init__(self, index: int, folder: Path):
        self.index = index
        self.video = folder / f"video_{index}.mkv"
        self.proc: subprocess.Popen | None = None
        self.tracks: list[AudioTrack] = []
        self.video_start: float | None = None   # 第一格畫面的時間（epoch 秒，從 FFmpeg 輸出讀取）
        self.log: deque = deque(maxlen=40)
        self.stopper: threading.Thread | None = None

    def last_log(self, n: int = 8) -> str:
        return "\n".join(list(self.log)[-n:])


class Recorder(QObject):
    """FFmpeg 錄畫面 + 可選的麥克風／電腦聲音；支援暫停（分段），停止後合併成一個 MP4（暫存資料夾內）。"""

    failed = pyqtSignal(str)
    finished = pyqtSignal(str, str)   # (暫存 MP4 路徑, 警告訊息)

    def __init__(self, ffmpeg: str, x: int, y: int, w: int, h: int,
                 mic: bool = True, system: bool = True, mic_device: str = "",
                 camera: str = "", camera_pos: str = "br", camera_size: int = 25,
                 capture: dict | None = None):
        super().__init__()
        self.ffmpeg = ffmpeg
        self.region = (x, y, w, h)
        capture = capture or GDI_CAPTURE
        # DDA 只能擷取單一螢幕：範圍跨螢幕時這次用 GDI；硬體編碼器只用在 DDA（GDI 本身就是瓶頸）
        self.dda_output = dda_output_for(x, y, w, h) if capture["dda"] else None
        self.encoder = capture["encoder"] if self.dda_output is not None else "libx264"
        self.mic_device = mic_device
        self.camera = camera                    # 攝影機名稱；空字串＝不疊攝影機
        self.camera_pos = camera_pos if camera_pos in CAMERA_POSITIONS else "br"
        self.camera_size = camera_size
        self.notes: list[str] = []              # 錄影過程中的警告（最後一起顯示）
        self.want_audio = mic or system
        self.audio_missing = self.want_audio and not audio_available()
        self.audio_kinds = [] if self.audio_missing else \
            [k for k, on in (("mic", mic), ("loopback", system)) if on]
        self.tmp: Path | None = None
        self.segments: list[_Segment] = []
        self.paused = False
        self.stopping = False
        self._accum = 0.0                       # 之前各段累積的錄影秒數
        self._active_since: float | None = None

    @property
    def with_audio(self) -> bool:
        return bool(self.audio_kinds)

    def elapsed(self) -> float:
        running = time.monotonic() - self._active_since if self._active_since else 0.0
        return self._accum + running

    # ---- 指令 ----
    @property
    def method(self) -> str:
        """給記錄檔看的錄影方式說明"""
        return f"{'DDA' if self.dda_output is not None else 'GDI'}＋{ENCODER_LABELS[self.encoder]}"

    def video_cmd(self, out: Path) -> list[str]:
        x, y, w, h = self.region
        cmd = [self.ffmpeg, "-y", "-hide_banner"]
        if self.dda_output is not None:
            idx, ox, oy = self.dda_output
            # 用系統時間當時間戳記：輸入資訊的 start 才會是實際時間，聲音才能對齊畫面（跟 GDI 相同）
            cmd += ["-use_wallclock_as_timestamps", "1", "-f", "lavfi", "-i",
                    f"ddagrab=output_idx={idx}:framerate=30:offset_x={ox}:offset_y={oy}:video_size={w}x{h}:draw_mouse=1"]
            screen = "[0:v]hwdownload,format=bgra,setpts=PTS-STARTPTS[screen]"
        else:
            cmd += ["-f", "gdigrab", "-framerate", "30", "-draw_mouse", "1",
                    "-offset_x", str(x), "-offset_y", str(y), "-video_size", f"{w}x{h}", "-i", "desktop"]
            screen = "[0:v]setpts=PTS-STARTPTS[screen]"
        fmt = "yuv420p" if self.encoder == "libx264" else "nv12"
        if self.camera:
            # 兩個來源的時間基準不同，各自從 0 開始再疊合；攝影機斷掉時畫面照錄
            cam_w = max(80, round(w * self.camera_size / 100)) // 2 * 2
            pos = CAMERA_POSITIONS[self.camera_pos][1]
            cmd += ["-f", "dshow", "-rtbufsize", "100M", "-i", f"video={self.camera}",
                    "-filter_complex",
                    f"{screen};[1:v]setpts=PTS-STARTPTS,scale={cam_w}:-2[cam];"
                    f"[screen][cam]overlay={pos}:eof_action=pass,format={fmt}[v]",
                    "-map", "[v]"]
        elif self.dda_output is not None:
            cmd += ["-vf", dda_video_filter(self.encoder)]
        else:
            cmd += ["-pix_fmt", "yuv420p"]
        return cmd + ENCODER_ARGS[self.encoder] + [str(out)]

    def mux_cmd(self, video: Path, audio: list[AudioTrack], out: Path,
                video_start: float | None = None, silent: bool = False) -> list[str]:
        """合併一段畫面與聲音。silent=True 時若沒有聲音檔，補一條靜音音軌（讓每段格式一致才能接起來）"""
        cmd = [self.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video)]
        for t in audio:
            cmd += ["-i", str(t.path)]
        if not audio and silent:
            cmd += ["-f", "lavfi", "-i", f"anullsrc=r={AUDIO_RATE}:cl=stereo",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest"]
        elif not audio:
            cmd += ["-map", "0:v", "-c:v", "copy"]
        else:
            chains, labels = [], []
            for i, t in enumerate(audio, start=1):
                offset = (t.start_time - video_start) if video_start else 0.0
                chain = f"[{i}:a]aformat=sample_rates={AUDIO_RATE}:channel_layouts=stereo"
                if offset > 0.001:     # 聲音比畫面晚開始 → 前面補靜音
                    chain += f",adelay=delays={round(offset * 1000)}:all=1"
                elif offset < -0.001:  # 聲音比畫面早開始 → 剪掉多的
                    chain += f",atrim=start={-offset:.3f},asetpts=PTS-STARTPTS"
                chains.append(f"{chain}[a{i}]")
                labels.append(f"[a{i}]")
            # 最後接 apad：聲音比畫面短時補靜音，搭配 -shortest → 長度一律以畫面為準，不會把影片結尾裁掉
            if len(audio) == 1:
                graph = chains[0].replace("[a1]", "") + ",apad[aout]"
            else:
                graph = ";".join(chains) + ";" + "".join(labels) + \
                        f"amix=inputs={len(audio)}:duration=longest:normalize=0,apad[aout]"
            cmd += ["-filter_complex", graph, "-map", "0:v", "-map", "[aout]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest"]
        return cmd + ["-movflags", "+faststart", str(out)]

    def concat_cmd(self, list_file: Path, out: Path) -> list[str]:
        return [self.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                "-i", str(list_file), "-c", "copy", "-movflags", "+faststart", str(out)]

    # ---- 錄影流程 ----
    def start(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="quickking_rec_"))
        self._start_segment()

    def _start_segment(self) -> None:
        seg = _Segment(len(self.segments), self.tmp)
        labels = {"mic": "麥克風", "loopback": "電腦聲音"}
        for kind in self.audio_kinds:
            t = AudioTrack(labels[kind], kind, self.tmp / f"{kind}_{seg.index}.wav",
                           self.mic_device if kind == "mic" else "")
            seg.tracks.append(t)
            t.start()
        seg.proc = subprocess.Popen(self.video_cmd(seg.video), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        threading.Thread(target=self._read_log, args=(seg,), daemon=True).start()
        self.segments.append(seg)
        self._active_since = time.monotonic()
        QTimer.singleShot(1500, lambda s=seg: self._check_alive(s))

    @staticmethod
    def _read_log(seg: _Segment) -> None:
        for raw in iter(seg.proc.stderr.readline, b""):
            for part in raw.decode("utf-8", "ignore").split("\r"):
                part = part.strip()
                if not part:
                    continue
                seg.log.append(part)
                if seg.video_start is None:
                    m = re.search(r"start:\s*([0-9]+\.[0-9]+)", part)
                    if m:
                        seg.video_start = float(m.group(1))

    def _check_alive(self, seg: _Segment) -> None:
        """FFmpeg 一開始就結束 → 錄影失敗（例如範圍超出螢幕、找不到擷取裝置）"""
        if self.stopping or seg.proc is None or seg.proc.poll() is None or seg.stopper is not None:
            return
        if self.dda_output is not None:          # DDA／硬體編碼這台電腦用不了 → 改回 GDI＋CPU 重錄這一段
            log.warning(f"{self.method} 無法開始錄影，改用 GDI 擷取＋CPU 編碼：\n{seg.last_log()}")
            self.dda_output = None
            self.encoder = "libx264"
            mark_dda_broken()
            self._stop_tracks(seg)
            self.segments.remove(seg)
            self._start_segment()
            return
        if self.camera:                          # 多半是攝影機打不開（被其他程式佔用）→ 不含攝影機重錄這一段
            log.warning(f"攝影機「{self.camera}」無法開啟，改為不含攝影機：\n{seg.last_log()}")
            self.notes.append(f"攝影機「{self.camera}」無法開啟（可能被其他程式使用中），這段錄影不含攝影機畫面")
            self.camera = ""
            self._stop_tracks(seg)
            self.segments.remove(seg)
            self._start_segment()
            return
        self.stopping = True
        self._active_since = None
        for s in self.segments:
            self._stop_tracks(s)
        shutil.rmtree(self.tmp, ignore_errors=True)
        self.failed.emit(f"FFmpeg 無法開始錄影：\n{seg.last_log()}")

    @staticmethod
    def _stop_tracks(seg: _Segment) -> None:
        for t in seg.tracks:
            t.stop_event.set()
        for t in seg.tracks:
            t.join(timeout=3)

    def _stop_segment(self, seg: _Segment) -> None:
        try:
            try:
                seg.proc.stdin.write(b"q")      # 讓 FFmpeg 正常收尾，影片才不會損壞
                seg.proc.stdin.flush()
                seg.proc.stdin.close()
            except OSError:
                pass
            try:
                seg.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                seg.proc.kill()
                seg.proc.wait()
        finally:
            self._stop_tracks(seg)

    def _end_current_segment(self) -> None:
        if self._active_since is not None:
            self._accum += time.monotonic() - self._active_since
            self._active_since = None
        seg = self.segments[-1]
        if seg.stopper is None:
            seg.stopper = threading.Thread(target=self._stop_segment, args=(seg,), daemon=True)
            seg.stopper.start()

    def pause(self) -> None:
        if self.paused or self.stopping:
            return
        self.paused = True
        self._end_current_segment()

    def resume(self) -> None:
        if not self.paused or self.stopping:
            return
        self.paused = False
        self._start_segment()

    def stop(self) -> None:
        if self.stopping:
            return
        self.stopping = True
        if not self.paused:
            self._end_current_segment()
        threading.Thread(target=self._finalize, daemon=True).start()

    def _run(self, cmd: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW)

    def _finalize(self) -> None:
        try:
            for seg in self.segments:
                if seg.stopper is not None:
                    seg.stopper.join(timeout=40)

            warnings: list[str] = []
            parts: list[Path] = []
            for seg in self.segments:
                if not seg.video.exists() or seg.video.stat().st_size == 0:
                    continue
                for t in seg.tracks:
                    if t.error and t.error not in warnings:
                        warnings.append(t.error)
                audio = [t for t in seg.tracks if t.ok]
                part = self.tmp / f"part_{seg.index}.mp4"
                r = self._run(self.mux_cmd(seg.video, audio, part, seg.video_start, silent=self.with_audio))
                if r.returncode != 0 and audio:
                    if "聲音合併失敗，只保留畫面" not in warnings:
                        warnings.append("聲音合併失敗，只保留畫面")
                    r = self._run(self.mux_cmd(seg.video, [], part, seg.video_start, silent=self.with_audio))
                if r.returncode != 0:
                    raise RuntimeError("影片輸出失敗：" + r.stderr.decode("utf-8", "ignore")[-500:])
                parts.append(part)

            if not parts:
                last = self.segments[-1].last_log() if self.segments else ""
                raise RuntimeError(f"沒有錄到畫面：\n{last}")

            out = self.tmp / "output.mp4"
            if len(parts) == 1:
                parts[0].replace(out)
            else:                                   # 把暫停前後的各段接起來
                list_file = self.tmp / "parts.txt"
                list_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
                r = self._run(self.concat_cmd(list_file, out))
                if r.returncode != 0:
                    raise RuntimeError("影片段落合併失敗：" + r.stderr.decode("utf-8", "ignore")[-500:])
            if self.audio_missing:
                warnings.append("未安裝 soundcard / numpy，這次只錄畫面")
            warnings.extend(n for n in self.notes if n not in warnings)
            self.finished.emit(str(out), "\n".join(warnings))
        except Exception as e:
            log.exception("錄影輸出失敗")
            shutil.rmtree(self.tmp, ignore_errors=True)
            self.failed.emit(str(e))


class RecordingFrame(QWidget):
    """錄影範圍外圍的紅框（暫停時變灰色虛線）；滑鼠可穿透，且不會被錄進影片。"""

    def __init__(self, area: QRect, full: bool, win: Win32):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        margin = 0 if full else 4
        self.setGeometry(area.adjusted(-margin, -margin, margin, margin))
        self._win = win
        self.paused = False

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._win.exclude_from_capture(int(self.winId()))

    def paintEvent(self, _e):
        p = QPainter(self)
        if self.paused:
            p.setPen(QPen(QColor("#9e9e9e"), 3, Qt.PenStyle.DashLine))
        else:
            p.setPen(QPen(QColor("#e53935"), 3))
        p.drawRect(self.rect().adjusted(1, 1, -2, -2))
        p.end()


class RecordingBar(QWidget):
    """錄影中的小控制條：計時、暫停／繼續、停止。"""

    stop_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()

    def __init__(self, area: QRect, screen_geo: QRect, recorder: Recorder, hotkey_label: str, win: Win32):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setObjectName("recbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet("""
            #recbar { background: #202020; border: 1px solid #555; border-radius: 6px; }
            QLabel { color: white; font-size: 13px; }
            QPushButton { color: white; border: none; border-radius: 4px; padding: 4px 12px; }
            QPushButton#pause { background: #424242; }
            QPushButton#pause:hover { background: #616161; }
            QPushButton#stop { background: #e53935; }
            QPushButton#stop:hover { background: #c62828; }
        """)
        self._recorder = recorder
        self._win = win
        self.label = QLabel()
        self.label.setMinimumWidth(130)
        self.pause_btn = QPushButton()
        self.pause_btn.setObjectName("pause")
        self.pause_btn.clicked.connect(self.pause_clicked.emit)
        stop = QPushButton("■ 停止")
        stop.setObjectName("stop")
        stop.setToolTip(f"或再按一次 {hotkey_label}" if hotkey_label else "")
        stop.clicked.connect(self.stop_clicked.emit)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 6, 6)
        lay.addWidget(self.label)
        lay.addWidget(self.pause_btn)
        lay.addWidget(stop)
        self.refresh()
        self.adjustSize()

        # 放在錄影範圍下方；放不下就放上方；都放不下就放在範圍內右上角
        x = min(max(area.right() - self.width(), screen_geo.left()), screen_geo.right() - self.width())
        y = area.bottom() + 10
        if y + self.height() > screen_geo.bottom():
            y = area.top() - self.height() - 10
            if y < screen_geo.top():
                y = area.top() + 10
        self.move(x, y)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(500)

    def refresh(self) -> None:
        s = int(self._recorder.elapsed())
        clock = f"{s // 60:02d}:{s % 60:02d}"
        if self._recorder.paused:
            self.label.setText(f"<span style='color:#bdbdbd'>❚❚</span> 已暫停　{clock}")
            self.pause_btn.setText("▶ 繼續")
        else:
            self.label.setText(f"<span style='color:#ff5252'>●</span> 錄影中　{clock}")
            self.pause_btn.setText("❚❚ 暫停")

    def showEvent(self, e):
        super().showEvent(e)
        self._win.exclude_from_capture(int(self.winId()))


class ClickRipple(QWidget):
    """滑鼠點擊位置的擴散波紋。會被錄進影片（這就是它的用途），滑鼠可穿透、不搶焦點。"""

    SIZE = 90
    DURATION = 0.45

    def __init__(self, center: QPoint, color: QColor):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        half = self.SIZE // 2
        self.setGeometry(center.x() - half, center.y() - half, self.SIZE, self.SIZE)
        self.color = QColor(color)
        self._t0 = time.monotonic()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._step)
        self.timer.start(16)

    def progress(self) -> float:
        return min(1.0, (time.monotonic() - self._t0) / self.DURATION)

    def _step(self) -> None:
        if self.progress() >= 1.0:
            self.timer.stop()
            self.close()
        else:
            self.update()

    def paintEvent(self, _e):
        t = self.progress()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QColor(self.color)
        c.setAlphaF(max(0.0, 0.9 * (1 - t)))
        radius = 8 + 32 * t
        center = QPointF(self.SIZE / 2, self.SIZE / 2)
        p.setPen(QPen(c, 4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(center, radius, radius)
        if t < 0.35:                                  # 剛按下時中間有一個實心點
            dot = QColor(self.color)
            dot.setAlphaF(0.6 * (1 - t / 0.35))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(dot)
            p.drawEllipse(center, 7, 7)
        p.end()


class ClickEffects(QObject):
    """錄影時每 15ms 讀一次滑鼠按鍵狀態，偵測到按下就在游標位置放一個波紋。
    用讀取狀態的方式而不是掛滑鼠監聽，不會影響快捷鍵與系統穩定性。"""

    BUTTONS = ((0x01, QColor("#ff9800")), (0x02, QColor("#2196f3")))   # 左鍵橘色、右鍵藍色

    def __init__(self, win: Win32, area: QRect):
        super().__init__()
        self.win = win
        self.area = QRect(area)
        self._prev = {vk: False for vk, _ in self.BUTTONS}
        self.ripples: list[ClickRipple] = []     # 保留參考，否則波紋視窗一建立就被回收
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)

    def start(self) -> None:
        self._prev = {vk: self.win.button_down(vk) for vk, _ in self.BUTTONS}   # 已經按著的不算新的點擊
        self.timer.start(15)

    def stop(self) -> None:
        self.timer.stop()

    def _poll(self) -> None:
        for vk, color in self.BUTTONS:
            down = self.win.button_down(vk)
            if down and not self._prev[vk]:
                pos = QCursor.pos()
                if self.area.contains(pos):
                    ripple = ClickRipple(pos, color)
                    self.ripples.append(ripple)
                    ripple.destroyed.connect(lambda _=None, r=ripple: self.ripples.remove(r)
                                             if r in self.ripples else None)
                    ripple.show()
            self._prev[vk] = down


class CountdownBadge(QWidget):
    """延遲截圖的倒數。不搶焦點、滑鼠可穿透，所以倒數期間可以去打開下拉選單；也不會被截進圖裡。"""

    finished = pyqtSignal()

    def __init__(self, seconds: int, win: Win32):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._win = win
        self.left = seconds
        self.resize(150, 56)
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.move(geo.right() - self.width() - 24, geo.top() + 24)      # 右上角，不擋到要截的東西
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)

    def showEvent(self, e):
        super().showEvent(e)
        self._win.exclude_from_capture(int(self.winId()))

    def _tick(self) -> None:
        self.left -= 1
        if self.left <= 0:
            self.timer.stop()
            self.hide()
            QTimer.singleShot(80, self._done)    # 等倒數消失後再截
        else:
            self.update()

    def _done(self) -> None:
        self.close()
        self.finished.emit()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(20, 20, 20, 220))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(self.rect()), 10, 10)
        p.setPen(QColor("white"))
        font = QFont("Microsoft JhengHei UI")
        font.setPixelSize(15)
        p.setFont(font)
        p.drawText(self.rect().adjusted(14, 0, -60, 0),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "延遲截圖")
        font.setPixelSize(30)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#60a5fa"))
        p.drawText(self.rect().adjusted(0, 0, -16, 0),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, str(self.left))
        p.end()


class RecordModeChooser(QWidget):
    """按下錄影快捷鍵後先出現的面板：選「區域」或「整個螢幕」。"""

    chosen = pyqtSignal(object, object)   # ("region" 或 QScreen 或 None, 選項 dict)

    def __init__(self, options: dict | None = None):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setObjectName("chooser")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setStyleSheet("""
            #chooser { background: #202020; border: 1px solid #555; border-radius: 8px; }
            QLabel { color: white; }
            QLabel#title { font-size: 15px; font-weight: bold; }
            QLabel#hint { color: #aaa; font-size: 11px; }
            QPushButton { background: #333; color: white; border: 1px solid #555; border-radius: 5px;
                          padding: 9px 16px; font-size: 13px; text-align: left; }
            QPushButton:hover, QPushButton:focus { background: #2563eb; border-color: #2563eb; }
            QPushButton#cancel { background: transparent; color: #bbb; text-align: center; }
            QCheckBox { color: white; font-size: 13px; spacing: 6px; }
            QCheckBox:disabled { color: #777; }
        """)
        options = options or {}
        self._done = False
        self._was_active = False
        self.screens = QGuiApplication.screens()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(8)
        title = QLabel("● 螢幕錄影")
        title.setObjectName("title")
        lay.addWidget(title)

        opts = QHBoxLayout()
        self.mic_box = QCheckBox("麥克風")
        self.sys_box = QCheckBox("電腦聲音")
        self.click_box = QCheckBox("點擊效果")
        self.cam_box = QCheckBox("攝影機")
        self.cam_box.setChecked(False)          # 攝影機每次都預設關閉，不沿用上次的選擇，避免不小心把自己錄進去
        self.cam_box.setToolTip("在畫面角落疊上攝影機畫面；位置、大小與使用哪台攝影機在設定視窗調整")
        self.mic_box.setChecked(options.get("mic", True))
        self.sys_box.setChecked(options.get("system", True))
        self.click_box.setChecked(options.get("clicks", True))
        self.click_box.setToolTip("點擊滑鼠時在游標位置顯示波紋，會錄進影片")
        if not audio_available():
            for box in (self.mic_box, self.sys_box):
                box.setEnabled(False)
                box.setChecked(False)
                box.setToolTip("未安裝 soundcard / numpy，無法錄聲音")
        for box in (self.mic_box, self.sys_box, self.click_box, self.cam_box):
            box.setFocusPolicy(Qt.FocusPolicy.NoFocus)      # 不搶走按鈕的鍵盤焦點
            opts.addWidget(box)
        opts.addStretch(1)
        lay.addLayout(opts)

        region = QPushButton("1　選擇區域錄影（接著拖曳框選範圍）")
        region.clicked.connect(lambda: self._finish("region"))
        lay.addWidget(region)
        for i, s in enumerate(self.screens, start=2):
            size = s.size() * s.devicePixelRatio()
            label = "整個螢幕" if len(self.screens) == 1 else f"整個螢幕 {i - 1}"
            btn = QPushButton(f"{i}　{label}（{size.width()} × {size.height()}）")
            btn.clicked.connect(lambda _c=False, sc=s: self._finish(sc))
            lay.addWidget(btn)

        cancel = QPushButton("取消（Esc）")
        cancel.setObjectName("cancel")
        cancel.clicked.connect(lambda: self._finish(None))
        lay.addWidget(cancel)
        hint = QLabel("可直接按數字鍵選擇")
        hint.setObjectName("hint")
        lay.addWidget(hint)

        self.adjustSize()
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.move(screen.availableGeometry().center() - self.rect().center())
        region.setFocus()

    def keyPressEvent(self, e):
        key = e.key()
        if key == Qt.Key.Key_Escape:
            self._finish(None)
        elif key == Qt.Key.Key_1:
            self._finish("region")
        elif Qt.Key.Key_2 <= key <= Qt.Key.Key_9 and key - Qt.Key.Key_2 < len(self.screens):
            self._finish(self.screens[key - Qt.Key.Key_2])
        else:
            super().keyPressEvent(e)

    def changeEvent(self, e):
        if e.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                self._was_active = True
            elif self._was_active:      # 點到別的地方 → 視同取消
                self._finish(None)
        super().changeEvent(e)

    def options(self) -> dict:
        return {"mic": self.mic_box.isChecked(), "system": self.sys_box.isChecked(),
                "clicks": self.click_box.isChecked(), "camera": self.cam_box.isChecked()}

    def _finish(self, choice) -> None:
        if self._done:
            return
        self._done = True
        opts = self.options()
        self.close()
        self.chosen.emit(choice, opts)


# ─────────────────────────── 背景工作 ───────────────────────────

class Job(QObject):
    """在背景執行緒跑一個函式，完成後在主執行緒回呼 callback(結果, 例外)。"""

    done = pyqtSignal(object, object)
    _running: set = set()        # 保留參考，避免工作還沒做完就被回收

    def __init__(self, fn, *args):
        super().__init__()
        self.fn = fn
        self.args = args

    def start(self, callback) -> None:
        Job._running.add(self)

        def finish(result, error):
            Job._running.discard(self)
            callback(result, error)

        self.done.connect(finish)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            self.done.emit(self.fn(*self.args), None)
        except Exception as e:
            self.done.emit(None, e)


def run_with_progress(parent, text: str, fn, args: tuple, callback) -> None:
    """顯示「處理中」視窗並在背景執行 fn(*args)，完成後關閉視窗再回呼"""
    dlg = QProgressDialog(text, None, 0, 0, parent)
    dlg.setWindowTitle(APP_NAME)
    dlg.setWindowModality(Qt.WindowModality.ApplicationModal)
    dlg.setMinimumDuration(0)
    dlg.show()

    def done(result, error):
        dlg.close()
        callback(result, error)

    Job(fn, *args).start(done)


def run_ffmpeg(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore")[-600:])


# ─────────────────────────── 文字辨識 ───────────────────────────
# 主要引擎：RapidOCR（PP-OCRv6 模型，安裝檔內附、離線執行，簡繁中文、英數混排都準確）
# 備用引擎：Windows 內建 OCR（不用額外安裝，但中文準確度較差）

OCR_ENGINES = {"rapid": "RapidOCR", "windows": "Windows 內建"}
OCR_LANG_HELP = ("找不到可用的中文文字辨識。\n\n請到 Windows「設定 → 時間與語言 → 語言與地區」，"
                 "在「中文（繁體，台灣）」的「語言選項」中安裝「光學字元辨識」後再試一次。")


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def ocr_engine_available(engine: str) -> bool:
    if engine == "rapid":                      # RapidOCR 3.x 不會自動附帶 onnxruntime，兩個都要有
        return _has_module("rapidocr") and _has_module("onnxruntime")
    return _has_module("winrt.windows.media.ocr")


def ocr_available() -> bool:
    return any(ocr_engine_available(e) for e in OCR_ENGINES)


def _is_cjk(ch: str) -> bool:
    return ord(ch) >= 0x2E80          # 中日韓文字、全形標點


def join_ocr_words(words: list[str]) -> str:
    """Windows OCR 會在每個中文字之間插空白；只在「兩邊都不是中文」時保留空白"""
    out = ""
    for w in words:
        w = w.strip()
        if not w:
            continue
        if out and not _is_cjk(out[-1]) and not _is_cjk(w[0]):
            out += " "
        out += w
    return out


def group_ocr_lines(items: list[tuple]) -> str:
    """items：[(四個角座標, 文字), ...]。把同一列的文字片段（垂直方向重疊一半以上）合併成一行，由左到右排列"""
    boxes = []
    for box, text in items:
        ys = [pt[1] for pt in box]
        xs = [pt[0] for pt in box]
        if text and text.strip():
            boxes.append((min(ys), max(ys), min(xs), text.strip()))
    boxes.sort(key=lambda b: (b[0] + b[1]) / 2)
    lines: list[list] = []
    for top, bottom, left, text in boxes:
        for line in lines:
            l_top, l_bottom = line[0], line[1]
            overlap = min(bottom, l_bottom) - max(top, l_top)
            if overlap > 0.5 * min(bottom - top, l_bottom - l_top):
                line[0], line[1] = min(top, l_top), max(bottom, l_bottom)
                line[2].append((left, text))
                break
        else:
            lines.append([top, bottom, [(left, text)]])
    return "\n".join("  ".join(t for _l, t in sorted(line[2])) for line in lines)


_RAPID_ENGINE = None
_RAPID_LOCK = threading.Lock()


def _rapid_engine():
    """第一次使用時才載入模型（約數秒），之後留在記憶體重複使用"""
    global _RAPID_ENGINE
    if _RAPID_ENGINE is None:
        from rapidocr import RapidOCR
        _RAPID_ENGINE = RapidOCR(params={"Global.log_level": "error"})
    return _RAPID_ENGINE


def _qimage_to_bgr(img: QImage):
    import numpy as np
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    arr = np.frombuffer(img.constBits().asstring(img.sizeInBytes()), dtype=np.uint8)
    arr = arr.reshape(img.height(), img.bytesPerLine())[:, :img.width() * 3].reshape(img.height(), img.width(), 3)
    return arr[:, :, ::-1].copy()


def _ocr_rapid(img: QImage) -> str:
    with _RAPID_LOCK:
        result = _rapid_engine()(_qimage_to_bgr(img))
    boxes = getattr(result, "boxes", None)
    texts = getattr(result, "txts", None)
    if boxes is None or texts is None:
        return ""
    return group_ocr_lines([(list(map(tuple, box)), text) for box, text in zip(boxes, texts)])


def _ocr_windows(img: QImage) -> str:
    import asyncio
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    engine = None
    for tag in ("zh-Hant-TW", "zh-TW", "zh-Hant"):
        try:
            lang = Language(tag)
            if OcrEngine.is_language_supported(lang):
                engine = OcrEngine.try_create_from_language(lang)
                break
        except Exception:
            continue
    engine = engine or OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise RuntimeError(OCR_LANG_HELP)

    limit = OcrEngine.max_image_dimension
    if img.height() < 1200 and max(img.width(), img.height()) * 2 <= limit:      # 螢幕字小，放大兩倍辨識率較好
        img = img.scaled(img.width() * 2, img.height() * 2, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    if max(img.width(), img.height()) > limit:
        img = img.scaled(limit, limit, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)     # 記憶體排列即 BGRA

    writer = DataWriter()
    writer.write_bytes(bytes(img.constBits().asstring(img.sizeInBytes())))
    bitmap = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8,
                                                    img.width(), img.height(), BitmapAlphaMode.PREMULTIPLIED)

    async def recognize():
        return await engine.recognize_async(bitmap)

    result = asyncio.run(recognize())
    lines = [join_ocr_words([w.text for w in line.words]) for line in result.lines]
    return "\n".join(line for line in lines if line.strip())


def ocr_image(img: QImage, engine: str = "auto") -> tuple[str, str, str]:
    """在背景執行緒呼叫。回傳 (文字, 實際使用的引擎, 備註)。
    engine="auto"：先用 RapidOCR，沒安裝或出錯時自動改用 Windows 內建"""
    order = [engine] if engine != "auto" else ["rapid", "windows"]
    note, last_error = "", None
    for name in order:
        if not ocr_engine_available(name):
            continue
        try:
            text = _ocr_rapid(img) if name == "rapid" else _ocr_windows(img)
            return text, name, note
        except Exception as e:
            log.warning(f"文字辨識（{OCR_ENGINES[name]}）失敗：{e}")
            last_error = e
            note = f"{OCR_ENGINES[name]} 引擎發生錯誤，已改用其他引擎"
    raise last_error or RuntimeError("沒有可用的文字辨識引擎")


class OcrResultDialog(QDialog):
    def __init__(self, text: str, engine: str, note: str, img: QImage, parent=None):
        super().__init__(parent)
        self.setWindowTitle("文字辨識結果")
        self.resize(560, 400)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.img = img
        self.engine = engine
        lay = QVBoxLayout(self)
        self.tip = QLabel()
        lay.addWidget(self.tip)
        self.edit = QPlainTextEdit()
        lay.addWidget(self.edit, 1)
        row = QHBoxLayout()
        self.switch_btn = QPushButton()
        self.switch_btn.clicked.connect(self._switch_engine)
        row.addWidget(self.switch_btn)
        row.addStretch(1)
        copy = QPushButton("複製並關閉")
        copy.setDefault(True)
        copy.clicked.connect(self._copy)
        close = QPushButton("關閉")
        close.clicked.connect(self.reject)
        row.addWidget(copy)
        row.addWidget(close)
        lay.addLayout(row)
        self._show(text, engine, note)

    def _other(self) -> str:
        return "windows" if self.engine == "rapid" else "rapid"

    def _show(self, text: str, engine: str, note: str) -> None:
        self.engine = engine
        self.edit.setPlainText(text)
        status = "辨識結果可以直接修改，按「複製並關閉」放進剪貼簿" if text else "沒有辨識到文字"
        extra = f"　<span style='color:#e65100'>{note}</span>" if note else ""
        self.tip.setText(f"{status}<br><span style='color:#888'>辨識引擎：{OCR_ENGINES[engine]}</span>{extra}")
        other = self._other()
        self.switch_btn.setText(f"改用 {OCR_ENGINES[other]} 重新辨識")
        self.switch_btn.setEnabled(ocr_engine_available(other))
        if not ocr_engine_available(other):
            self.switch_btn.setToolTip("這個版本沒有包含此引擎")

    def _switch_engine(self) -> None:
        other = self._other()

        def done(result, error):
            if error is not None:
                QMessageBox.warning(self, "文字辨識失敗", str(error))
                return
            text, used, note = result
            self._show(text, used, note)

        run_with_progress(self, "辨識文字中…", ocr_image, (self.img, other), done)

    def _copy(self) -> None:
        cursor = self.edit.textCursor()
        text = cursor.selectedText().replace("\u2029", "\n") if cursor.hasSelection() else self.edit.toPlainText()
        QGuiApplication.clipboard().setText(text)
        self.accept()


def start_ocr(parent, img: QImage) -> None:
    """辨識圖片中的文字並顯示結果（截圖編輯器與快捷鍵共用）"""
    if not ocr_available():
        QMessageBox.warning(parent, APP_NAME, "這個版本沒有包含文字辨識元件。\n\n原始碼版請執行：\npip install rapidocr onnxruntime")
        return
    first_use = _RAPID_ENGINE is None and ocr_engine_available("rapid")
    image = img.copy()

    def done(result, error):
        if error is not None:
            log.warning(f"文字辨識失敗：{error}")
            QMessageBox.warning(parent, "文字辨識失敗", str(error))
            return
        text, engine, note = result
        OcrResultDialog(text or "", engine, note, image, parent).exec()

    text = "辨識文字中…（第一次使用需要載入辨識模型，請稍候幾秒）" if first_use else "辨識文字中…"
    run_with_progress(parent, text, ocr_image, (image,), done)


# ─────────────────────────── 捲動截圖 ───────────────────────────

class ScrollStitcher:
    """把捲動過程中的每一張畫面接成一張長圖。

    1. 每次捲動後，用「有變化的列與欄」找出這次捲了幾個像素（樣板比對）。
    2. 前幾次捲動的畫面先暫存：只有在「每一次」捲動都保持不動的上下區塊，才算固定的標題列、底部輸入框
       （空白內容不可能每次都剛好停在同一個位置），左右也排除固定不動的欄（側邊欄）。
    3. 決定好固定區塊後，把每次新捲出來的幾列依序接到下面，最後再補上底部固定區塊。"""

    MAX_HEIGHT = 30000
    BUFFER = 4                          # 用前幾張畫面判斷固定區塊

    def __init__(self):
        self.frames: list[QImage] = []  # 判斷固定區塊前暫存的畫面
        self.grays: list = []
        self.shifts: list[int] = []
        self.strips: list[QImage] = []
        self.last_img: QImage | None = None
        self.last_gray = None
        self.top = self.bottom = None
        self.cols = None
        self.height = 0
        self.last_error = 0.0
        self.last_shift: int | None = None

    @property
    def first_img(self) -> QImage | None:
        return self.frames[0] if self.frames else (self.strips[0] if self.strips else None)

    @staticmethod
    def gray(img: QImage):
        import numpy as np
        g = img.convertToFormat(QImage.Format.Format_Grayscale8)
        arr = np.frombuffer(g.constBits().asstring(g.sizeInBytes()), dtype=np.uint8)
        return arr.reshape(g.height(), g.bytesPerLine())[:, :g.width()].copy()

    def add(self, img: QImage, expected: float | None = None) -> tuple[str, int]:
        """回傳 ("first"|"added"|"same"|"nomatch"|"size", 位移像素)。
        expected：預期的捲動距離（像素），畫面本身無法分辨位移時用來判斷，沒給就用上一次的位移"""
        self._expected = expected if expected else self.last_shift
        import numpy as np
        g = self.gray(img)
        prev = self.last_gray if self.top is not None else (self.grays[-1] if self.grays else None)
        if prev is None:
            self.frames, self.grays = [img], [g]
            self.height = img.height()
            return "first", 0
        if g.shape != prev.shape:
            return "size", 0
        diff = g != prev
        diff_rows = np.any(diff, axis=1)
        if not diff_rows.any():
            return "same", 0

        if self.top is None:                       # 還在判斷固定區塊：用這次有變化的範圍找位移
            r0 = int(np.argmax(diff_rows))
            r1 = len(diff_rows) - int(np.argmax(diff_rows[::-1]))
            cols = np.where(np.any(diff, axis=0))[0]
            shift = self._find_shift(prev, g, r0, r1, cols[::max(1, len(cols) // 160)])
            if shift is None:
                return "nomatch", 0
            self.last_shift = shift
            self.frames.append(img)
            self.grays.append(g)
            self.shifts.append(shift)
            self.height += shift
            if len(self.frames) >= self.BUFFER:
                self._finalize_bands()
            return "added", shift

        top, end = self.top, g.shape[0] - self.bottom
        shift = self._find_shift(prev, g, top, end, self.cols)
        if shift is None:
            return "nomatch", 0
        self.last_shift = shift
        self.strips.append(img.copy(0, end - shift, img.width(), shift))
        self.height += shift
        self.last_img, self.last_gray = img, g
        return "added", shift

    def _finalize_bands(self) -> None:
        import numpy as np
        pairs = list(zip(self.grays, self.grays[1:]))
        h, w = self.grays[0].shape
        dynamic = np.zeros(w, dtype=bool)
        for a, b in pairs:
            dynamic |= np.any(a != b, axis=0)
        cols = np.where(dynamic)[0] if dynamic.any() else np.arange(w)
        limit = h // 3
        tops, bottoms = [], []
        for a, b in pairs:
            same = np.all(a[:, cols] == b[:, cols], axis=1)
            t = 0
            while t < limit and same[t]:
                t += 1
            bt = 0
            while bt < limit and same[h - 1 - bt]:
                bt += 1
            tops.append(t)
            bottoms.append(bt)
        self.top, self.bottom = (min(tops), min(bottoms)) if pairs else (0, 0)
        self.cols = cols[::max(1, len(cols) // 160)]

        end = h - self.bottom
        first = self.frames[0]
        self.strips = [first.copy(0, 0, first.width(), end)]
        for img, shift in zip(self.frames[1:], self.shifts):
            self.strips.append(img.copy(0, end - shift, img.width(), shift))
        self.last_img, self.last_gray = self.frames[-1], self.grays[-1]
        self.frames, self.grays = [], []

    def _find_shift(self, prev, cur, top: int, end: int, cols) -> int | None:
        import numpy as np
        mid = end - top
        if mid < 30 or len(cols) == 0:
            return None
        a = prev[top:end][:, cols].astype(np.int16)
        b = cur[top:end][:, cols].astype(np.int16)
        k = max(16, min(120, mid // 4))
        # 從新畫面上方挑一段「變化最多」的列當樣板：避開整段空白，也留下最大的可比對捲動距離
        search = max(1, min(mid // 4, mid - k - 1))
        variation = np.convolve(b.std(axis=1), np.ones(k), "valid")[:search]
        t0 = int(np.argmax(variation))
        template = b[t0:t0 + k]
        errors = [(d, float(np.abs(a[t0 + d:t0 + d + k] - template).mean())) for d in range(1, mid - k - t0 + 1)]
        if not errors:
            return None
        lowest = min(e for _d, e in errors)
        if lowest > 3.0:
            self.last_error = lowest
            return None
        # 重複的表格列會讓好幾個位移的樣板都吻合 → 對每個候選位移比對「整段重疊區域」，選整體最吻合的
        candidates = [(d, float(np.abs(a[d:] - b[:mid - d]).mean())) for d, e in errors if e <= lowest + 0.5]
        best_full = min(f for _d, f in candidates)
        if best_full > 3.0:
            self.last_error = best_full
            return None
        ties = [d for d, f in candidates if f <= best_full + 0.05]
        expected = getattr(self, "_expected", None)
        # 整段都吻合的位移不只一個（例如一整片長得一樣的表格）→ 選最接近預期捲動距離的。
        # 滾輪只可能少捲（捲到底、頁面限制），不會比預期多捲，所以優先考慮不超過預期的候選
        shift = ties[0]
        if expected and len(ties) > 1:
            not_over = [d for d in ties if d <= expected + 2]        # 每格捲動像素是量出來的，容許 2px 誤差
            shift = min(not_over or ties, key=lambda d: abs(d - expected))
        if len(ties) > 1:
            log.info(f"捲動截圖：{len(ties)} 個位移都吻合 {ties[:8]}，預期 {expected}，採用 {shift}")
        self.last_error = best_full
        return shift

    def result(self) -> QImage:
        if self.top is None:
            if len(self.frames) == 1:
                return self.frames[0]
            self._finalize_bands()
        parts = list(self.strips)
        h = self.last_img.height()
        if self.bottom:
            parts.append(self.last_img.copy(0, h - self.bottom, self.last_img.width(), self.bottom))
        out = QImage(parts[0].width(), sum(p.height() for p in parts), QImage.Format.Format_ARGB32)
        painter = QPainter(out)
        y = 0
        for part in parts:
            painter.drawImage(0, y, part)
            y += part.height()
        painter.end()
        return out


class ScrollCaptureBar(QWidget):
    done_clicked = pyqtSignal()

    def __init__(self, area: QRect, screen_geo: QRect, win: Win32):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setObjectName("scrollbar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet("""
            #scrollbar { background: #202020; border: 1px solid #555; border-radius: 6px; }
            QLabel { color: white; font-size: 13px; }
            QPushButton { background: #2563eb; color: white; border: none; border-radius: 4px; padding: 4px 14px; }
        """)
        self._win = win
        self.label = QLabel("捲動截圖中…")
        hint = QLabel("滑鼠移出範圍會暫停")
        hint.setStyleSheet("color:#aaa; font-size:11px;")
        btn = QPushButton("完成")
        btn.clicked.connect(self.done_clicked.emit)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 6, 6)
        lay.addWidget(self.label)
        lay.addWidget(hint)
        lay.addWidget(btn)
        self.adjustSize()
        x = min(max(area.right() - self.width(), screen_geo.left()), screen_geo.right() - self.width())
        y = area.bottom() + 10
        if y + self.height() > screen_geo.bottom():
            y = area.top() - self.height() - 10
            if y < screen_geo.top():
                y = area.top() + 10
        self.move(x, y)

    def set_status(self, text: str) -> None:
        self.label.setText(text)
        self.adjustSize()

    def showEvent(self, e):
        super().showEvent(e)
        self._win.exclude_from_capture(int(self.winId()))


class ScrollCaptureSession(QObject):
    """自動捲動 → 等畫面穩定 → 截圖 → 拼接，重複到捲到底、使用者按完成或達到長度上限。"""

    finished = pyqtSignal(object, float, str)   # (長圖 QImage 或 None, 縮放倍率, 結束原因)

    MAX_STEPS = 150

    def __init__(self, win: Win32, res: PickResult):
        super().__init__()
        self.win = win
        self.res = res
        self.screen = next((s for s in QGuiApplication.screens() if s.geometry() == res.screen_geo),
                           QGuiApplication.primaryScreen())
        self.area = res.rect.translated(res.screen_geo.topLeft())       # 桌面上的邏輯座標
        self.stitcher = ScrollStitcher()
        self.notches = 3                     # 每次捲動的滾輪格數，會依實際位移自動調整
        self.per_notch: float | None = None  # 量到的每格捲動像素
        self.steps = 0
        self.same = 0
        self.failures = 0
        self.recovering = False
        self.stopped = False
        self.frame = RecordingFrame(self.area, res.is_full, win)
        self.bar = ScrollCaptureBar(self.area, res.screen_geo, win)
        self.bar.done_clicked.connect(lambda: self._finish("手動完成"))

    def start(self) -> None:
        self.frame.show()
        self.bar.show()
        QCursor.setPos(self.area.center())
        log.info(f"捲動截圖開始：範圍 {self.res.rect}，縮放 {self.res.dpr}")
        QTimer.singleShot(250, lambda: self._grab_stable(self._on_frame))

    def _grab(self) -> QImage:
        pix = self.screen.grabWindow(0)
        return pix.copy(logical_to_pixels(self.res.rect, pix.devicePixelRatio())).toImage()

    def _grab_stable(self, callback, prev: QImage | None = None, tries: int = 0) -> None:
        """連續兩次畫面一樣才算穩定（網頁平滑捲動、載入中時會一直變）"""
        if self.stopped:
            return
        img = self._grab()
        if prev is not None and (img == prev or tries >= 8):
            callback(img)
            return
        QTimer.singleShot(90, lambda: self._grab_stable(callback, img, tries + 1))

    def _on_frame(self, img: QImage) -> None:
        if self.stopped:
            return
        expected = self.notches * self.per_notch if self.per_notch else None
        status, shift = self.stitcher.add(img, expected)
        log.info(f"捲動截圖 第 {self.steps} 步：{status}，位移 {shift}px，滾輪 {self.notches} 格，"
                 f"比對誤差 {self.stitcher.last_error:.2f}，固定區塊 上{self.stitcher.top}/下{self.stitcher.bottom}")
        if status == "added":
            self.same = 0
            self.recovering = False
            middle = img.height() - (self.stitcher.top or 0) - (self.stitcher.bottom or 0)
            self.per_notch = shift / self.notches
            self.notches = min(15, max(1, round(middle * 0.5 / self.per_notch)))
        elif status == "same":
            if self.recovering:                       # 剛往回捲，畫面回到原位是正常的
                self.recovering = False
            else:
                self.same += 1
                if self.same >= 2:
                    return self._finish("已捲到底")
        elif status == "nomatch":
            self.failures += 1
            if self.failures > 3 or self.notches == 1:
                return self._finish("畫面比對不上，已停止（可能有動畫、浮動元素或捲動時才載入的內容）")
            self.win.send_wheel(-self.notches)        # 捲太多導致沒有重疊 → 捲回去改小一點再試
            self.notches = max(1, self.notches // 2)
            self.recovering = True
            QTimer.singleShot(200, lambda: self._grab_stable(self._on_frame))
            return
        elif status == "size":
            return self._finish("畫面大小改變，已停止")

        self.steps += 1
        self.bar.set_status(f"捲動截圖中…　{self.stitcher.height} px")
        if self.stitcher.height >= ScrollStitcher.MAX_HEIGHT or self.steps >= self.MAX_STEPS:
            return self._finish("已達長度上限")
        self._scroll_when_inside()

    def _scroll_when_inside(self) -> None:
        if self.stopped:
            return
        if not self.area.contains(QCursor.pos()):     # 使用者把滑鼠移出去（例如要按完成）→ 暫停
            QTimer.singleShot(200, self._scroll_when_inside)
            return
        self.win.send_wheel(self.notches)
        QTimer.singleShot(150, lambda: self._grab_stable(self._on_frame))

    def _finish(self, reason: str) -> None:
        if self.stopped:
            return
        self.stopped = True
        for w in (self.frame, self.bar):
            w.close()
            w.deleteLater()
        log.info(f"捲動截圖結束：{reason}，總高度 {self.stitcher.height}px，共 {self.steps} 步")
        img = self.stitcher.result() if self.stitcher.first_img is not None else None
        self.finished.emit(img, self.res.dpr, reason)


# ─────────────────────────── 錄影：攝影機、預覽剪輯、GIF ───────────────────────────

def list_cameras(ffmpeg: str) -> list[str]:
    """用 FFmpeg 列出 DirectShow 攝影機名稱（支援新舊兩種輸出格式）"""
    r = subprocess.run([ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                       capture_output=True, creationflags=NO_WINDOW)
    names, section = [], None
    for line in r.stderr.decode("utf-8", "ignore").splitlines():
        if "DirectShow video devices" in line:
            section = "video"
            continue
        if "DirectShow audio devices" in line:
            section = "audio"
            continue
        if "Alternative name" in line:
            continue
        m = re.search(r'"([^"]+)"(?:\s*\((video|audio|none)\))?', line)
        if m and (m.group(2) == "video" or (m.group(2) is None and section == "video")):
            if m.group(1) not in names:
                names.append(m.group(1))
    return names


def probe_duration(ffmpeg: str, path: Path) -> float:
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], capture_output=True, creationflags=NO_WINDOW)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr.decode("utf-8", "ignore"))
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def trim_cmd(ffmpeg: str, src: Path, dest: Path, start: float, duration: float) -> list[str]:
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.3f}", "-i", str(src),
            "-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "superfast", "-crf", "23", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(dest)]


def gif_cmd(ffmpeg: str, src: Path, dest: Path, start: float, duration: float, fps: int, width: int) -> list[str]:
    scale = f",scale='min({width},iw)':-2:flags=lanczos" if width else ""
    graph = (f"fps={fps}{scale},split[a][b];[a]palettegen=stats_mode=diff[p];"
             f"[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}",
            "-i", str(src), "-vf", graph, "-loop", "0", str(dest)]


def _fmt_time(sec: float) -> str:
    sec = max(0.0, sec)
    return f"{int(sec // 60):02d}:{sec % 60:04.1f}"


class RecordSaveDialog(QDialog):
    """錄影結束後：預覽、設定開始／結束時間（剪頭去尾）、選擇存成 MP4 或 GIF。"""

    GIF_WIDTHS = [("原尺寸", 0), ("960 px", 960), ("720 px", 720), ("480 px", 480)]

    def __init__(self, video: Path, ffmpeg: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("錄影完成 — 預覽與剪輯")
        self.resize(860, 640)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.choice = "discard"
        self.duration = probe_duration(ffmpeg, video)
        self.player = None
        lay = QVBoxLayout(self)

        try:
            from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
            from PyQt6.QtMultimediaWidgets import QVideoWidget
            self.video_widget = QVideoWidget()
            self.player = QMediaPlayer(self)
            self.audio_out = QAudioOutput(self)
            self.player.setAudioOutput(self.audio_out)
            self.player.setVideoOutput(self.video_widget)
            self.player.setSource(QUrl.fromLocalFile(str(video)))
            self.player.positionChanged.connect(self._on_position)
            self.player.durationChanged.connect(self._on_duration)
            lay.addWidget(self.video_widget, 1)
        except Exception as e:
            log.warning(f"無法建立影片預覽：{e}")
            self.player = None
            lay.addWidget(QLabel("（這台電腦無法預覽影片，仍可設定剪輯時間後儲存）"), 1)

        # 播放列
        play_row = QHBoxLayout()
        self.play_btn = QPushButton("▶ 播放")
        self.play_btn.clicked.connect(self._toggle_play)
        self.play_btn.setEnabled(self.player is not None)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, int(self.duration * 1000))
        self.slider.sliderMoved.connect(lambda ms: self.player and self.player.setPosition(ms))
        self.time_label = QLabel(f"00:00.0 / {_fmt_time(self.duration)}")
        play_row.addWidget(self.play_btn)
        play_row.addWidget(self.slider, 1)
        play_row.addWidget(self.time_label)
        lay.addLayout(play_row)

        # 剪輯範圍
        trim = QGroupBox("剪輯（保留的範圍）")
        grid = QGridLayout(trim)
        top = max(self.duration, 0.1) if self.duration else 36000.0
        self.start_spin, self.end_spin = QDoubleSpinBox(), QDoubleSpinBox()
        for spin in (self.start_spin, self.end_spin):
            spin.setDecimals(1)
            spin.setSingleStep(0.1)
            spin.setRange(0.0, top)
            spin.setSuffix(" 秒")
        self.end_spin.setValue(top)
        set_start, set_end = QPushButton("設為目前位置"), QPushButton("設為目前位置")
        set_start.clicked.connect(lambda: self.start_spin.setValue(self._current()))
        set_end.clicked.connect(lambda: self.end_spin.setValue(self._current()))
        set_start.setEnabled(self.player is not None)
        set_end.setEnabled(self.player is not None)
        self.kept_label = QLabel()
        grid.addWidget(QLabel("開始"), 0, 0)
        grid.addWidget(self.start_spin, 0, 1)
        grid.addWidget(set_start, 0, 2)
        grid.addWidget(QLabel("　結束"), 0, 3)
        grid.addWidget(self.end_spin, 0, 4)
        grid.addWidget(set_end, 0, 5)
        grid.addWidget(self.kept_label, 0, 6)
        grid.setColumnStretch(6, 1)
        lay.addWidget(trim)

        # 格式
        fmt = QGroupBox("存成")
        frow = QHBoxLayout(fmt)
        self.mp4_radio, self.gif_radio = QRadioButton("MP4 影片"), QRadioButton("GIF 動圖（沒有聲音）")
        self.mp4_radio.setChecked(True)
        self.fps_combo = QComboBox()
        for fps in (10, 15, 20):
            self.fps_combo.addItem(f"{fps} 張／秒", fps)
        self.fps_combo.setCurrentIndex(1)
        self.width_combo = QComboBox()
        for label, w in self.GIF_WIDTHS:
            self.width_combo.addItem(label, w)
        self.width_combo.setCurrentIndex(1)
        frow.addWidget(self.mp4_radio)
        frow.addWidget(self.gif_radio)
        frow.addSpacing(12)
        frow.addWidget(QLabel("GIF："))
        frow.addWidget(self.fps_combo)
        frow.addWidget(self.width_combo)
        frow.addStretch(1)
        lay.addWidget(fmt)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        save = QPushButton("儲存…")
        save.setDefault(True)
        save.clicked.connect(self._save)
        discard = QPushButton("不儲存")
        discard.clicked.connect(self._discard)
        buttons.addWidget(save)
        buttons.addWidget(discard)
        lay.addLayout(buttons)

        # 所有元件都建立好之後才連接，避免建立途中就觸發更新
        for spin in (self.start_spin, self.end_spin):
            spin.valueChanged.connect(self._update_kept)
        self.gif_radio.toggled.connect(self._update_kept)
        self._update_kept()

    # ---- 播放 ----
    def _current(self) -> float:
        return self.player.position() / 1000 if self.player else 0.0

    def _toggle_play(self) -> None:
        from PyQt6.QtMultimedia import QMediaPlayer
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play_btn.setText("▶ 播放")
        else:
            self.player.play()
            self.play_btn.setText("❚❚ 暫停")

    def _on_position(self, ms: int) -> None:
        if not self.slider.isSliderDown():
            self.slider.setValue(ms)
        self.time_label.setText(f"{_fmt_time(ms / 1000)} / {_fmt_time(self.duration)}")

    def _on_duration(self, ms: int) -> None:
        if ms > 0 and not self.duration:
            self.duration = ms / 1000
            for spin in (self.start_spin, self.end_spin):
                spin.setRange(0.0, self.duration)
            self.end_spin.setValue(self.duration)
        self.slider.setRange(0, ms)

    # ---- 範圍 ----
    @property
    def start(self) -> float:
        return self.start_spin.value()

    @property
    def end(self) -> float:
        return self.end_spin.value()

    @property
    def trimmed(self) -> bool:
        return self.start > 0.05 or (self.duration > 0 and self.end < self.duration - 0.05)

    @property
    def fmt(self) -> str:
        return "gif" if self.gif_radio.isChecked() else "mp4"

    def _update_kept(self) -> None:
        kept = self.end - self.start
        text = f"保留 {kept:.1f} 秒" if kept > 0 else "<span style='color:#e53935'>結束要晚於開始</span>"
        if self.gif_radio.isChecked() and kept > 30:
            text += "<span style='color:#e65100'>（GIF 太長檔案會很大）</span>"
        self.kept_label.setText(text)

    def _save(self) -> None:
        if self.end - self.start < 0.2:
            QMessageBox.warning(self, APP_NAME, "保留的長度太短，請調整開始與結束時間。")
            return
        self.choice = "save"
        self.accept()

    def _discard(self) -> None:
        self.reject()

    def reject(self) -> None:
        """「不儲存」、右上角 ✕、Esc 都走這裡：先確認，避免一不小心就把整段錄影刪掉"""
        if QMessageBox.question(self, "放棄錄影", "不儲存的話這段錄影會被刪除，確定嗎？") == QMessageBox.StandardButton.Yes:
            self.choice = "discard"
            super().reject()

    def release(self) -> None:
        """關閉播放器並放開檔案（Windows 上檔案被開著時無法搬移或刪除）"""
        if self.player is not None:
            self.player.stop()
            self.player.setSource(QUrl())


# ─────────────────────────── 片語管理視窗 ───────────────────────────

class HotkeyEdit(QLineEdit):
    """點一下後直接按下組合鍵來錄製快捷鍵；按 Backspace / Delete 清除。"""

    changed = pyqtSignal(str)
    recording = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setPlaceholderText("點這裡，然後按下想要的組合鍵（例如 Ctrl+1）")
        self._value = ""
        self._warning = ""

    def set_warning(self, msg: str) -> None:
        """msg 非空時顯示紅框與提示（例如被其他程式佔用）"""
        self._warning = msg
        self.setToolTip(msg)
        if not self.hasFocus():
            self._apply_style()

    def _apply_style(self) -> None:
        if self.hasFocus():
            self.setStyleSheet("QLineEdit { border: 2px solid #2563eb; border-radius: 5px; padding: 4px; }")
        elif self._warning:
            self.setStyleSheet("QLineEdit { border: 2px solid #dc2626; border-radius: 5px; padding: 4px;"
                               " background: #fef2f2; }")
        else:
            self.setStyleSheet("")

    def value(self) -> str:
        return self._value

    def set_hotkey(self, value: str) -> None:
        self._value = value
        self.setText(format_hotkey(value))

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self._apply_style()
        self.recording.emit(True)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self._apply_style()
        self.recording.emit(False)

    def event(self, e):
        if e.type() == QEvent.Type.ShortcutOverride:   # 錄製時不觸發視窗的其他快捷鍵
            e.accept()
            return True
        if e.type() == QEvent.Type.KeyPress:
            self._record(e)
            return True
        return super().event(e)

    def _hint(self, msg: str) -> None:
        QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()), msg, self)

    def _record(self, e) -> None:
        vk = e.nativeVirtualKey()
        if vk in MODIFIER_VKS:
            return

        m = e.modifiers()
        mods = []
        if m & Qt.KeyboardModifier.ControlModifier:
            mods.append("ctrl")
        if m & Qt.KeyboardModifier.ShiftModifier:
            mods.append("shift")
        if m & Qt.KeyboardModifier.AltModifier:
            mods.append("alt")
        if m & Qt.KeyboardModifier.MetaModifier:
            mods.append("win")

        if not mods and vk in (0x08, 0x2E):   # Backspace / Delete 清除
            self.set_hotkey("")
            self.changed.emit("")
            return

        name = VK_TO_NAME.get(vk)
        if name is None:
            self._hint("不支援這個按鍵，請改用數字、英文字母、F1~F24 或常用符號鍵")
            return
        if not mods and not is_function_key(name):
            self._hint("需要搭配 Ctrl / Shift / Alt / Win（F1~F24 可單獨使用）")
            return

        value = "+".join(mods + [name])
        self.set_hotkey(value)
        self.changed.emit(value)


def snippet_matches(terms: list[str], *fields: str) -> bool:
    """每個關鍵字都要出現在標題、內容或群組名稱其中之一（不分大小寫）"""
    blob = "\n".join(fields).lower()
    return all(t in blob for t in terms)


def snippet_preview(text: str, limit: int = 80) -> str:
    one_line = " ".join(text.split())
    return one_line if len(one_line) <= limit else one_line[:limit] + "…"


class SnippetDelegate(QStyledItemDelegate):
    """片語選單的一列（單行、精簡）：編號、標題、灰色的內容預覽，其他群組的結果在右邊標群組名稱"""

    ROW_H = 28

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), self.ROW_H)

    def paint(self, p: QPainter, option, index) -> None:
        d = index.data(Qt.ItemDataRole.UserRole) or {}
        r = option.rect.adjusted(2, 1, -2, -1)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            p.setBrush(QColor("#2563eb"))
        elif option.state & QStyle.StateFlag.State_MouseOver:
            p.setBrush(QColor("#2f2f2f"))
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(r), 4, 4)

        x = r.left() + 6
        if d.get("num"):
            nf = QFont(option.font)
            nf.setPixelSize(11)
            p.setFont(nf)
            p.setPen(QColor("#bfdbfe" if selected else "#737373"))
            p.drawText(QRectF(x, r.top(), 12, r.height()), Qt.AlignmentFlag.AlignCenter, d["num"])
            x += 18

        right = r.right() - 6
        tag = d.get("group", "")
        if tag:
            tf = QFont(option.font)
            tf.setPixelSize(11)
            p.setFont(tf)
            fm = QFontMetrics(tf)
            tag = fm.elidedText(tag, Qt.TextElideMode.ElideRight, 80)
            tw = fm.horizontalAdvance(tag)
            p.setPen(QColor("#dbeafe" if selected else "#8b8b8b"))
            p.drawText(QRectF(right - tw, r.top(), tw, r.height()), Qt.AlignmentFlag.AlignVCenter, tag)
            right -= tw + 8

        title_f = QFont(option.font)
        title_f.setPixelSize(13)
        p.setFont(title_f)
        tfm = QFontMetrics(title_f)
        title = tfm.elidedText(d.get("title", ""), Qt.TextElideMode.ElideRight, int(right - x))
        p.setPen(QColor("white"))
        p.drawText(QRectF(x, r.top(), right - x, r.height()), Qt.AlignmentFlag.AlignVCenter, title)
        x += tfm.horizontalAdvance(title) + 8

        preview = d.get("preview", "")
        if preview and right - x > 30:                  # 標題後面剩下的空間放內容預覽
            pf = QFont(option.font)
            pf.setPixelSize(12)
            p.setFont(pf)
            p.setPen(QColor("#c7d7fe" if selected else "#7c7c7c"))
            preview = QFontMetrics(pf).elidedText(preview, Qt.TextElideMode.ElideRight, int(right - x))
            p.drawText(QRectF(x, r.top(), right - x, r.height()), Qt.AlignmentFlag.AlignVCenter, preview)
        p.restore()


class SnippetPicker(QDialog):
    """按下群組快捷鍵後出現的片語選單：可以直接打字搜尋（搜尋範圍包含所有群組）。
    ↑↓ 選擇、Enter 貼上、Esc 取消；還沒輸入文字時可直接按 1~9、0 選前 10 條。
    group=None 時一開始就列出所有群組的片語（「搜尋全部片語」快捷鍵）。"""

    MAX_ROWS = 10

    def __init__(self, groups: list[Group], group: Group | None, win: Win32):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setObjectName("picker")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet("""
            #picker { background: #1f1f1f; border: 1px solid #3f3f46; border-radius: 8px; }
            QLabel#scope { color: #8b8b8b; font-size: 11px; }
            QLabel#empty { color: #8b8b8b; font-size: 12px; }
            QLineEdit { background: #2a2a2a; color: white; border: 1px solid #3f3f46; border-radius: 5px;
                        padding: 3px 6px; font-size: 13px; selection-background-color: #2563eb; }
            QLineEdit:focus { border-color: #2563eb; }
            QListWidget { background: transparent; border: none; outline: none; }
        """)
        self.win = win
        self.groups = [g for g in groups if g.items]
        self.group = group
        self.chosen: Snippet | None = None
        self._was_active = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(5, 5, 5, 5)
        lay.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.search = QLineEdit()
        self.search.setPlaceholderText(f"{group.name}　打字搜尋…" if group else "搜尋全部片語…")
        self.search.setToolTip("打字搜尋所有群組｜↑↓ 選擇｜Enter 貼上｜還沒打字時 1~0 直接選｜Esc 取消")
        self.search.textChanged.connect(self._populate)
        self.search.installEventFilter(self)
        top.addWidget(self.search, 1)
        self.scope = QLabel()
        self.scope.setObjectName("scope")
        top.addWidget(self.scope)
        lay.addLayout(top)

        self.list = QListWidget()
        self.list.setItemDelegate(SnippetDelegate(self.list))
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)        # 鍵盤一直留在搜尋框
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemClicked.connect(lambda item: self._choose(item))
        lay.addWidget(self.list)
        self.empty = QLabel("找不到符合的片語")
        self.empty.setObjectName("empty")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setMinimumHeight(28)
        lay.addWidget(self.empty)

        self.setFixedWidth(340)
        self._populate()

    # ---- 內容 ----
    @staticmethod
    def _preview(sn: Snippet) -> str:
        text = " ".join(sn.text.split())
        head = sn.title.rstrip("…")
        if head and text.startswith(head):              # 標題就是內容開頭 → 只預覽後面的部分
            text = text[len(head):].lstrip(" ，,。.：:")
        return snippet_preview(text, 60)

    def _rows(self, terms: list[str]) -> list[tuple]:
        """(群組, 片語) 清單：目前群組的排前面，其他群組接在後面"""
        ordered = ([self.group] if self.group else []) + [g for g in self.groups if g is not self.group]
        if not terms:
            ordered = [self.group] if self.group else ordered
        return [(g, sn) for g in ordered for sn in g.items
                if not terms or snippet_matches(terms, sn.title, sn.text, g.name)]

    def _populate(self) -> None:
        terms = self.search.text().lower().split()
        rows = self._rows(terms)
        self.list.clear()
        for i, (g, sn) in enumerate(rows):
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, {
                "num": str((i + 1) % 10) if i < 10 and not terms else "",
                "title": sn.title, "preview": self._preview(sn),
                "group": g.name if (self.group is None or g is not self.group) else "",
                "snippet": sn})
            item.setToolTip(sn.text[:500])
            self.list.addItem(item)
        if rows:
            self.list.setCurrentRow(0)
        self.empty.setVisible(not rows)
        self.list.setVisible(bool(rows))
        self.scope.setText(f"{len(rows)} 條" if terms else "")
        visible = max(1, min(len(rows), self.MAX_ROWS))
        self.list.setFixedHeight(visible * SnippetDelegate.ROW_H + 2)
        self.adjustSize()
        self._keep_on_screen()

    # ---- 選擇 ----
    def _choose(self, item) -> None:
        if item is None:
            return
        self.chosen = item.data(Qt.ItemDataRole.UserRole)["snippet"]
        self.accept()

    def _move(self, step: int) -> None:
        n = self.list.count()
        if n:
            self.list.setCurrentRow(max(0, min(n - 1, self.list.currentRow() + step)))

    def eventFilter(self, obj, e):
        if obj is self.search and e.type() == QEvent.Type.KeyPress:
            key, mods = e.key(), e.modifiers()
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Tab):
                self._move(1)
                return True
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Backtab):
                self._move(-1)
                return True
            if key in (Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                self._move(self.MAX_ROWS if key == Qt.Key.Key_PageDown else -self.MAX_ROWS)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._choose(self.list.currentItem())
                return True
            if key == Qt.Key.Key_Escape:
                if self.search.text():
                    self.search.clear()
                else:
                    self.reject()
                return True
            # 還沒輸入任何文字時，數字鍵直接選（跟原本的選單一樣）；輸入文字之後數字就是搜尋內容
            if not self.search.text() and Qt.Key.Key_0 <= key <= Qt.Key.Key_9 \
                    and not mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
                idx = 9 if key == Qt.Key.Key_0 else key - Qt.Key.Key_1
                if idx < self.list.count():
                    self._choose(self.list.item(idx))
                return True
        return super().eventFilter(obj, e)

    # ---- 視窗 ----
    def place_near(self, pos: QPoint) -> None:
        self._anchor = QPoint(pos)
        self.move(pos + QPoint(4, 4))
        self._keep_on_screen()

    def _keep_on_screen(self) -> None:
        anchor = getattr(self, "_anchor", None)
        if anchor is None:
            return
        screen = QGuiApplication.screenAt(anchor) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()
        x = min(max(anchor.x() + 4, avail.left()), avail.right() - self.width())
        y = anchor.y() + 4
        if y + self.height() > avail.bottom():               # 下面放不下就往上開
            y = max(avail.top(), anchor.y() - 4 - self.height())
        self.move(x, y)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._activate)

    def _activate(self) -> None:
        self.win.activate(int(self.winId()))      # 讓輸入法與鍵盤直接打在搜尋框
        self.raise_()
        self.activateWindow()
        self.search.setFocus()

    def changeEvent(self, e):
        if e.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                self._was_active = True
            elif self._was_active and self.isVisible():   # 點到別的地方 → 視同取消
                self.reject()
        super().changeEvent(e)


SETTINGS_QSS = """
QWidget#settings { background: #f5f6f8; }
QTabWidget::pane { border: 1px solid #e1e4e8; border-radius: 8px; background: white; top: -1px; }
QTabBar::tab { padding: 8px 20px; color: #555; border: none; border-bottom: 2px solid transparent;
               font-size: 13px; background: transparent; }
QTabBar::tab:selected { color: #2563eb; border-bottom: 2px solid #2563eb; font-weight: bold; }
QTabBar::tab:hover { color: #1d4ed8; }
QListWidget { border: 1px solid #e3e6ea; border-radius: 6px; background: white; padding: 3px; outline: none; }
QListWidget::item { padding: 6px 6px; border-radius: 4px; }
QListWidget::item:selected { background: #e8f0fe; color: #1d4ed8; }
QListWidget::item:hover:!selected { background: #f3f4f6; }
QLineEdit, QPlainTextEdit { border: 1px solid #d5d9de; border-radius: 5px; padding: 5px; background: white; }
QLineEdit:focus, QPlainTextEdit:focus { border: 1px solid #2563eb; }
QLineEdit:disabled, QPlainTextEdit:disabled { background: #f3f4f6; }
QPushButton { border: 1px solid #d5d9de; border-radius: 5px; padding: 5px 12px; background: white; }
QPushButton:hover { background: #f0f3f7; }
QPushButton:disabled { color: #aaa; }
QPushButton#primary { background: #2563eb; color: white; border: none; font-weight: bold; padding: 6px 18px; }
QPushButton#primary:hover { background: #1d4ed8; }
QLabel#section { font-weight: bold; color: #222; font-size: 13px; }
QLabel#hint { color: #888; font-size: 11px; }
QLabel#warn { color: #b91c1c; font-size: 12px; }
"""


SYSTEM_HOTKEYS = [("search_hotkey", "搜尋全部片語"), ("screenshot_hotkey", "截圖"), ("delay_screenshot_hotkey", "延遲截圖"), ("scroll_hotkey", "捲動截圖"),
                  ("ocr_hotkey", "文字辨識"), ("record_hotkey", "錄影")]


class EditorWindow(QWidget):
    recording = pyqtSignal(bool)   # 任一快捷鍵欄位正在錄製（期間要暫停全域快捷鍵）

    OCCUPIED_MSG = "這組快捷鍵被其他程式佔用，目前按了沒反應（程式會每 10 秒自動重試）。建議換一組。"

    def __init__(self, data: dict, on_save, occupied=None):
        super().__init__(None, Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName("settings")
        self.setStyleSheet(SETTINGS_QSS)
        self.resize(1040, 680)
        self.data = data
        self.on_save = on_save
        self._occupied_fn = occupied or (lambda: set())
        self._occupied: set = set()
        self._loading = False
        self._dirty = False
        self._terms: list[str] = []
        self._update_title()

        def section(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setObjectName("section")
            return lbl

        def hint(text: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setObjectName("hint")
            lbl.setWordWrap(True)
            return lbl

        # ════════ 分頁 1：片語 ════════
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜尋片語：標題、內容或群組名稱（Ctrl+F）")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._on_search)
        self.search_info = QLabel()
        self.search_info.setObjectName("hint")
        search_row = QHBoxLayout()
        search_row.addWidget(self.search_edit, 1)
        search_row.addWidget(self.search_info)

        # 左欄：群組
        self.group_list = QListWidget()
        g_add, g_del = QPushButton("＋ 新增群組"), QPushButton("刪除")
        g_up, g_down = QPushButton("↑"), QPushButton("↓")
        g_up.setToolTip("上移")
        g_down.setToolTip("下移")
        g_add.clicked.connect(self.add_group)
        g_del.clicked.connect(self.delete_group)
        g_up.clicked.connect(lambda: self.move_group(-1))
        g_down.clicked.connect(lambda: self.move_group(1))
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(section("群組"))
        lv.addWidget(self.group_list, 1)
        gb = QHBoxLayout()
        gb.addWidget(g_add, 1)
        for b in (g_del, g_up, g_down):
            gb.addWidget(b)
        lv.addLayout(gb)

        # 中欄：群組設定＋片語清單
        self.name_edit = QLineEdit()
        self.hotkey_edit = HotkeyEdit()
        hk_clear = QPushButton("清除")
        hk_clear.clicked.connect(self._clear_hotkey)
        hk_row = QHBoxLayout()
        hk_row.addWidget(self.hotkey_edit, 1)
        hk_row.addWidget(hk_clear)
        form = QFormLayout()
        form.addRow("群組名稱", self.name_edit)
        form.addRow("快捷鍵", hk_row)

        self.item_list = QListWidget()
        i_add, i_del = QPushButton("＋ 新增片語"), QPushButton("刪除")
        i_up, i_down = QPushButton("↑"), QPushButton("↓")
        i_up.setToolTip("上移")
        i_down.setToolTip("下移")
        i_add.clicked.connect(self.add_item)
        i_del.clicked.connect(self.delete_item)
        i_up.clicked.connect(lambda: self.move_item(-1))
        i_down.clicked.connect(lambda: self.move_item(1))
        self.group_panel = QWidget()
        mv = QVBoxLayout(self.group_panel)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.addWidget(section("群組設定"))
        mv.addLayout(form)
        mv.addSpacing(6)
        mv.addWidget(section("片語"))
        mv.addWidget(hint("選單中依此順序排列，前 10 條可直接按 1~9、0 選擇；只有一條時按快捷鍵直接貼上"))
        mv.addWidget(self.item_list, 1)
        ib = QHBoxLayout()
        ib.addWidget(i_add, 1)
        for b in (i_del, i_up, i_down):
            ib.addWidget(b)
        mv.addLayout(ib)

        # 右欄：片語內容
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("選填，留空會用內容的第一行當標題")
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText("要貼上的內容，可以多行")
        self.count_label = QLabel()
        self.count_label.setObjectName("hint")
        self.item_panel = QWidget()
        ip = QVBoxLayout(self.item_panel)
        ip.setContentsMargins(0, 0, 0, 0)
        ip.addWidget(section("標題（顯示在選單上）"))
        ip.addWidget(self.title_edit)
        ip.addSpacing(6)
        ip.addWidget(section("內容"))
        ip.addWidget(self.text_edit, 1)
        ip.addWidget(self.count_label, 0, Qt.AlignmentFlag.AlignRight)

        columns = QSplitter(Qt.Orientation.Horizontal)
        columns.setChildrenCollapsible(False)
        for w in (left, self.group_panel, self.item_panel):
            columns.addWidget(w)
        columns.setSizes([220, 330, 450])

        self.system_edits: dict[str, HotkeyEdit] = {}

        def hotkey_row(key: str, label: str) -> QHBoxLayout:
            edit = HotkeyEdit()
            edit.setPlaceholderText("未設定（停用）— 點這裡後按組合鍵")
            edit.set_hotkey(self.data["settings"].get(key, ""))
            edit.changed.connect(lambda v, k=key: self._on_system_hotkey(k, v))
            clear = QPushButton("清除")
            clear.setToolTip(f"清除後{label}功能停用")
            clear.clicked.connect(lambda _c=False, k=key, e=edit: (e.set_hotkey(""), self._on_system_hotkey(k, "")))
            self.system_edits[key] = edit
            row = QHBoxLayout()
            row.addWidget(edit, 1)
            row.addWidget(clear)
            return row

        search_form = QFormLayout()
        search_form.addRow("搜尋全部片語", hotkey_row("search_hotkey", "搜尋全部片語"))

        snip_tab = QWidget()
        sv = QVBoxLayout(snip_tab)
        sv.setContentsMargins(14, 14, 14, 10)
        sv.addLayout(search_row)
        sv.addWidget(columns, 1)
        sv.addLayout(search_form)
        sv.addWidget(hint("按下群組快捷鍵後，選單上方可以直接打字搜尋所有群組的片語；"
                          "「搜尋全部片語」快捷鍵則是一開始就列出全部片語。"))

        # ════════ 分頁 2：截圖 ════════
        shot_tab = QWidget()
        sf = QFormLayout(shot_tab)
        sf.setContentsMargins(18, 18, 18, 18)
        sf.setVerticalSpacing(12)
        sf.addRow(section("快捷鍵"))
        sf.addRow("截圖", hotkey_row("screenshot_hotkey", "截圖"))
        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(1, 30)
        self.delay_spin.setSuffix(" 秒")
        self.delay_spin.setValue(self.data["settings"]["screenshot_delay"])
        self.delay_spin.setToolTip("按延遲截圖快捷鍵後，倒數幾秒才截圖")
        self.delay_spin.valueChanged.connect(self._on_delay_changed)
        delay_row = hotkey_row("delay_screenshot_hotkey", "延遲截圖")
        delay_row.addSpacing(12)
        delay_row.addWidget(QLabel("倒數"))
        delay_row.addWidget(self.delay_spin)
        sf.addRow("延遲截圖", delay_row)
        sf.addRow("捲動截圖", hotkey_row("scroll_hotkey", "捲動截圖"))
        sf.addRow("文字辨識", hotkey_row("ocr_hotkey", "文字辨識"))
        sf.addRow(hint("框選時：拖曳選範圍、點一下選整個視窗、Enter 選整個螢幕、Esc 或右鍵取消。"
                       "截好的圖會自動複製到剪貼簿，並開啟編輯視窗。"))

        # ════════ 分頁 3：錄影 ════════
        rec_tab = QWidget()
        rf = QFormLayout(rec_tab)
        rf.setContentsMargins(18, 18, 18, 18)
        rf.setVerticalSpacing(12)
        rf.addRow(section("快捷鍵"))
        rf.addRow("錄影", hotkey_row("record_hotkey", "錄影"))
        rf.addRow(section("裝置"))
        self.mic_combo = QComboBox()
        self.mic_combo.addItem("系統預設", "")
        saved_mic = self.data["settings"]["record_mic_device"]
        if saved_mic:
            self.mic_combo.addItem(saved_mic, saved_mic)
            self.mic_combo.setCurrentIndex(1)
        self.mic_combo.setToolTip("錄影時使用的麥克風；是否錄麥克風在按下錄影時的面板勾選")
        self.mic_combo.currentIndexChanged.connect(self._on_mic_changed)
        rf.addRow("麥克風", self.mic_combo)

        self.cam_combo = QComboBox()
        self.cam_combo.addItem("自動選擇", "")
        saved_cam = self.data["settings"]["camera_device"]
        if saved_cam:
            self.cam_combo.addItem(saved_cam, saved_cam)
            self.cam_combo.setCurrentIndex(1)
        self.cam_combo.setToolTip("在錄影面板勾選「攝影機」時要用哪一台；沒勾選就不會開啟攝影機")
        self.cam_combo.currentIndexChanged.connect(
            lambda _i: self._set_setting("camera_device", self.cam_combo.currentData() or ""))
        rf.addRow("攝影機", self.cam_combo)
        self.cam_pos = QComboBox()
        for key, (label, _expr) in CAMERA_POSITIONS.items():
            self.cam_pos.addItem(label, key)
        self.cam_pos.setCurrentIndex(max(0, self.cam_pos.findData(self.data["settings"]["camera_position"])))
        self.cam_pos.currentIndexChanged.connect(lambda _i: self._set_setting("camera_position", self.cam_pos.currentData()))
        self.cam_size = QSpinBox()
        self.cam_size.setRange(10, 50)
        self.cam_size.setSuffix(" %")
        self.cam_size.setValue(self.data["settings"]["camera_size"])
        self.cam_size.setToolTip("攝影機畫面寬度佔錄影畫面寬度的比例")
        self.cam_size.valueChanged.connect(lambda v: self._set_setting("camera_size", v))
        cam_row = QHBoxLayout()
        cam_row.addWidget(QLabel("位置"))
        cam_row.addWidget(self.cam_pos)
        cam_row.addSpacing(12)
        cam_row.addWidget(QLabel("大小"))
        cam_row.addWidget(self.cam_size)
        cam_row.addStretch(1)
        rf.addRow("攝影機畫面", cam_row)
        rf.addRow(hint("攝影機每次錄影預設不開啟，要在錄影面板勾選「攝影機」才會使用。"
                       "麥克風、電腦聲音、點擊效果也在錄影面板勾選。"))
        ffmpeg = find_ffmpeg()
        if ffmpeg:
            Job(list_cameras, ffmpeg).start(self._on_cameras_listed)
        if audio_available():
            self._mic_lister = MicLister()
            self._mic_lister.done.connect(self._on_mics_listed)
            self._mic_lister.start()

        self.tabs = QTabWidget()
        self.tabs.addTab(snip_tab, "片語")
        self.tabs.addTab(shot_tab, "截圖")
        self.tabs.addTab(rec_tab, "錄影")
        self.tabs.setDocumentMode(False)

        # ── 被佔用的快捷鍵提示 ──
        self.warn_label = QLabel()
        self.warn_label.setObjectName("warn")
        self.warn_label.setWordWrap(True)
        self.warn_label.hide()

        # ── 底部 ──
        save_btn, close_btn = QPushButton("儲存並套用"), QPushButton("關閉")
        save_btn.setObjectName("primary")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self.save)
        close_btn.clicked.connect(self.close)
        import_btn, export_btn = QPushButton("匯入…"), QPushButton("匯出…")
        import_btn.setToolTip("從 .json 檔匯入片語（可合併或取代）")
        export_btn.setToolTip("把片語群組匯出成 .json 檔，給同事匯入")
        import_btn.clicked.connect(self.import_snippets)
        export_btn.clicked.connect(self.export_snippets)
        bottom = QHBoxLayout()
        bottom.addWidget(import_btn)
        bottom.addWidget(export_btn)
        bottom.addStretch(1)
        bottom.addWidget(save_btn)
        bottom.addWidget(close_btn)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.addWidget(self.tabs, 1)
        root.addWidget(self.warn_label)
        root.addLayout(bottom)

        for edit in [self.hotkey_edit, *self.system_edits.values()]:
            edit.recording.connect(self.recording.emit)
            edit.recording.connect(lambda on: None if on else QTimer.singleShot(300, self._refresh_occupied))

        QShortcut(QKeySequence.StandardKey.Save, self, self.save)
        QShortcut(QKeySequence.StandardKey.Find, self, self._focus_search)

        # ── 訊號 ──
        self.group_list.currentRowChanged.connect(self._on_group_selected)
        self.item_list.currentRowChanged.connect(self._on_item_selected)
        self.name_edit.textEdited.connect(self._on_name)
        self.hotkey_edit.changed.connect(self._on_hotkey)
        self.title_edit.textEdited.connect(self._on_title)
        self.text_edit.textChanged.connect(self._on_text)

        self._occupied = self._occupied_fn()
        self._refresh_groups(0 if self.data["groups"] else -1)
        self._refresh_occupied()

    # ---- 狀態 ----
    def _update_title(self) -> None:
        self.setWindowTitle(f"{APP_TITLE} 設定{' *' if self._dirty else ''}")

    def _mark_dirty(self) -> None:
        if not self._dirty:
            self._dirty = True
            self._update_title()

    def _group(self):
        r = self.group_list.currentRow()
        return self.data["groups"][r] if 0 <= r < len(self.data["groups"]) else None

    def _item(self):
        g = self._group()
        r = self.item_list.currentRow()
        return g["items"][r] if g and 0 <= r < len(g["items"]) else None

    def _group_label(self, g: dict) -> str:
        hk = format_hotkey(g["hotkey"]) or "（未設定）"
        warn = "⚠ " if _hotkey_key(g["hotkey"]) in self._occupied else ""
        return f"{warn}{hk}　{g['name'] or '（未命名）'}　({len(g['items'])})"

    # ---- 被其他程式佔用的快捷鍵 ----
    def _refresh_occupied(self) -> None:
        """依目前註冊狀態，把被佔用的快捷鍵欄位標紅，並在下方列出"""
        try:
            if any(e.hasFocus() for e in [self.hotkey_edit, *self.system_edits.values()]):
                return                     # 錄製中所有快捷鍵都暫時解除，看不出誰被佔用
        except RuntimeError:
            return
        self._occupied = self._occupied_fn()
        names = []
        for key, edit in self.system_edits.items():
            bad = _hotkey_key(edit.value()) in self._occupied
            edit.set_warning(self.OCCUPIED_MSG if bad else "")
            if bad:
                names.append(f"{format_hotkey(edit.value())}（{dict(SYSTEM_HOTKEYS)[key]}）")
        for g in self.data["groups"]:
            if _hotkey_key(g["hotkey"]) in self._occupied:
                names.append(f"{format_hotkey(g['hotkey'])}（{g['name'] or '未命名'}）")
        g = self._group()
        self.hotkey_edit.set_warning(self.OCCUPIED_MSG if g and _hotkey_key(g["hotkey"]) in self._occupied else "")
        for r, grp in enumerate(self.data["groups"]):
            self.group_list.item(r).setText(self._group_label(grp))
        self.warn_label.setText("⚠ 以下快捷鍵被其他程式佔用，目前按了沒反應（會自動重試）："
                                + "、".join(names) if names else "")
        self.warn_label.setVisible(bool(names))

    @staticmethod
    def _item_label(it: dict) -> str:
        return it["title"] or auto_title(it["text"]) or "（空白）"

    # ---- 清單刷新 ----
    def _refresh_groups(self, select: int) -> None:
        self.group_list.blockSignals(True)
        self.group_list.clear()
        for g in self.data["groups"]:
            self.group_list.addItem(self._group_label(g))
        self.group_list.setCurrentRow(select)
        self._apply_group_filter()
        self.group_list.blockSignals(False)
        self._on_group_selected(self.group_list.currentRow())

    def _refresh_items(self, select: int) -> None:
        g = self._group()
        self.item_list.blockSignals(True)
        self.item_list.clear()
        if g:
            for it in g["items"]:
                self.item_list.addItem(self._item_label(it))
        self.item_list.setCurrentRow(select)
        self._apply_item_filter()
        self.item_list.blockSignals(False)
        self._on_item_selected(self.item_list.currentRow())

    def _update_group_label(self) -> None:
        g, r = self._group(), self.group_list.currentRow()
        if g:
            self.group_list.item(r).setText(self._group_label(g))

    def _update_item_label(self) -> None:
        it, r = self._item(), self.item_list.currentRow()
        if it:
            self.item_list.item(r).setText(self._item_label(it))

    # ---- 搜尋 ----
    def _focus_search(self) -> None:
        self.tabs.setCurrentIndex(0)
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def _item_matches(self, g: dict, it: dict) -> bool:
        return not self._terms or snippet_matches(self._terms, it["title"], it["text"], g["name"])

    def _on_search(self, text: str) -> None:
        self._terms = text.lower().split()
        self.group_list.blockSignals(True)
        self._apply_group_filter()
        self.group_list.blockSignals(False)
        self._on_group_selected(self.group_list.currentRow())
        total = sum(self._item_matches(g, it) for g in self.data["groups"] for it in g["items"])
        self.search_info.setText(f"找到 {total} 條" if self._terms else "")

    def _apply_group_filter(self) -> None:
        """隱藏沒有符合片語的群組；目前選的群組被隱藏時改選第一個符合的"""
        first_visible = -1
        for r, g in enumerate(self.data["groups"]):
            hidden = bool(self._terms) and not any(self._item_matches(g, it) for it in g["items"]) \
                and not snippet_matches(self._terms, g["name"])
            self.group_list.setRowHidden(r, hidden)
            if not hidden and first_visible < 0:
                first_visible = r
        cur = self.group_list.currentRow()
        if cur < 0 or self.group_list.isRowHidden(cur):
            self.group_list.setCurrentRow(first_visible)

    def _apply_item_filter(self) -> None:
        g = self._group()
        if not g:
            return
        first_visible = -1
        for r, it in enumerate(g["items"]):
            hidden = not self._item_matches(g, it)
            self.item_list.setRowHidden(r, hidden)
            if not hidden and first_visible < 0:
                first_visible = r
        cur = self.item_list.currentRow()
        if cur < 0 or self.item_list.isRowHidden(cur):
            self.item_list.setCurrentRow(first_visible)

    def _clear_search(self) -> None:
        if self.search_edit.text():
            self.search_edit.clear()

    # ---- 選取 ----
    def _on_group_selected(self, _row: int) -> None:
        g = self._group()
        self.group_panel.setEnabled(g is not None)
        self._loading = True
        self.name_edit.setText(g["name"] if g else "")
        self.hotkey_edit.set_hotkey(g["hotkey"] if g else "")
        self.hotkey_edit.set_warning(self.OCCUPIED_MSG if g and _hotkey_key(g["hotkey"]) in self._occupied else "")
        self._loading = False
        self._refresh_items(0 if g and g["items"] else -1)

    def _on_item_selected(self, _row: int) -> None:
        it = self._item()
        self.item_panel.setEnabled(it is not None)
        self._loading = True
        self.title_edit.setText(it["title"] if it else "")
        self.text_edit.setPlainText(it["text"] if it else "")
        self._loading = False
        self._update_count()

    def _update_count(self) -> None:
        text = self.text_edit.toPlainText()
        self.count_label.setText(f"{len(text)} 字・{text.count(chr(10)) + 1} 行" if text else "")

    # ---- 欄位編輯 ----
    def _on_name(self, text: str) -> None:
        g = self._group()
        if g:
            g["name"] = text
            self._update_group_label()
            self._mark_dirty()

    def _on_hotkey(self, value: str) -> None:
        g = self._group()
        if g:
            g["hotkey"] = value
            self._update_group_label()
            self._mark_dirty()

    def _on_mics_listed(self, names: list, error: str) -> None:
        try:
            current = self.mic_combo.currentData()
        except RuntimeError:          # 視窗已關閉
            return
        if error:
            self.mic_combo.setToolTip(f"無法列出麥克風：{error}")
            return
        self.mic_combo.blockSignals(True)
        self.mic_combo.clear()
        self.mic_combo.addItem("系統預設", "")
        for name in names:
            self.mic_combo.addItem(name, name)
        if current and current not in names:                # 之前選的麥克風現在沒接
            self.mic_combo.addItem(f"{current}（未連接）", current)
        idx = self.mic_combo.findData(current)
        self.mic_combo.setCurrentIndex(max(0, idx))
        self.mic_combo.blockSignals(False)

    def _set_setting(self, key: str, value) -> None:
        self.data["settings"][key] = value
        self._mark_dirty()

    def _on_cameras_listed(self, names, error) -> None:
        try:
            current = self.cam_combo.currentData()
        except RuntimeError:          # 視窗已關閉
            return
        if error is not None:
            self.cam_combo.setToolTip(f"無法列出攝影機：{error}")
            return
        self.cam_combo.blockSignals(True)
        self.cam_combo.clear()
        self.cam_combo.addItem("自動選擇" if names else "（沒有偵測到攝影機）", "")
        for name in names:
            self.cam_combo.addItem(name, name)
        if current and current not in names:
            self.cam_combo.addItem(f"{current}（未連接）", current)
        self.cam_combo.setCurrentIndex(max(0, self.cam_combo.findData(current)))
        self.cam_combo.blockSignals(False)

    def _on_mic_changed(self, _idx: int) -> None:
        self.data["settings"]["record_mic_device"] = self.mic_combo.currentData() or ""
        self._mark_dirty()

    def _on_delay_changed(self, value: int) -> None:
        self.data["settings"]["screenshot_delay"] = value
        self._mark_dirty()

    def _on_system_hotkey(self, key: str, value: str) -> None:
        self.data["settings"][key] = value
        self._mark_dirty()

    def _clear_hotkey(self) -> None:
        self.hotkey_edit.set_hotkey("")
        self._on_hotkey("")

    def _on_title(self, text: str) -> None:
        it = self._item()
        if it:
            it["title"] = text
            self._update_item_label()
            self._mark_dirty()

    def _on_text(self) -> None:
        if self._loading:
            return
        it = self._item()
        if it:
            it["text"] = self.text_edit.toPlainText()
            self._update_item_label()
            self._update_count()
            self._mark_dirty()

    # ---- 群組操作 ----
    def add_group(self) -> None:
        self._clear_search()
        self.data["groups"].append({"name": "新群組", "hotkey": "", "items": []})
        self._refresh_groups(len(self.data["groups"]) - 1)
        self._mark_dirty()
        self.name_edit.setFocus()
        self.name_edit.selectAll()

    def delete_group(self) -> None:
        g, r = self._group(), self.group_list.currentRow()
        if not g:
            return
        if QMessageBox.question(self, "刪除群組", f"確定要刪除群組「{g['name'] or '（未命名）'}」和裡面的所有片語？") \
                != QMessageBox.StandardButton.Yes:
            return
        self.data["groups"].pop(r)
        self._refresh_groups(min(r, len(self.data["groups"]) - 1))
        self._mark_dirty()

    def move_group(self, step: int) -> None:
        r, groups = self.group_list.currentRow(), self.data["groups"]
        t = r + step
        if r < 0 or not 0 <= t < len(groups):
            return
        groups[r], groups[t] = groups[t], groups[r]
        self._refresh_groups(t)
        self._mark_dirty()

    # ---- 片語操作 ----
    def add_item(self) -> None:
        g = self._group()
        if not g:
            return
        self._clear_search()
        g["items"].append({"title": "", "text": ""})
        self._refresh_items(len(g["items"]) - 1)
        self._update_group_label()
        self._mark_dirty()
        self.text_edit.setFocus()

    def delete_item(self) -> None:
        g, it, r = self._group(), self._item(), self.item_list.currentRow()
        if not it:
            return
        if it["text"] and QMessageBox.question(self, "刪除片語", f"確定要刪除「{self._item_label(it)}」？") \
                != QMessageBox.StandardButton.Yes:
            return
        g["items"].pop(r)
        self._refresh_items(min(r, len(g["items"]) - 1))
        self._update_group_label()
        self._mark_dirty()

    def move_item(self, step: int) -> None:
        g, r = self._group(), self.item_list.currentRow()
        if not g:
            return
        t = r + step
        if r < 0 or not 0 <= t < len(g["items"]):
            return
        g["items"][r], g["items"][t] = g["items"][t], g["items"][r]
        self._refresh_items(t)
        self._mark_dirty()

    # ---- 匯入 / 匯出 ----
    @staticmethod
    def _documents_dir() -> str:
        return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)

    def export_snippets(self) -> None:
        groups = self.data["groups"]
        if not groups:
            QMessageBox.information(self, "匯出", "目前沒有任何片語群組可以匯出。")
            return

        chosen = groups
        current = self._group()
        if current is not None and len(groups) > 1:
            box = QMessageBox(QMessageBox.Icon.Question, "匯出", "要匯出哪些群組？", parent=self)
            all_btn = box.addButton(f"全部群組（{len(groups)} 組）", QMessageBox.ButtonRole.AcceptRole)
            one_btn = box.addButton(f"只匯出「{current['name'] or '（未命名）'}」", QMessageBox.ButtonRole.AcceptRole)
            box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is one_btn:
                chosen = [current]
            elif box.clickedButton() is not all_btn:
                return

        name = f"QuickKing片語_{QDateTime.currentDateTime().toString('yyyyMMdd')}.json"
        path, _ = QFileDialog.getSaveFileName(self, "匯出片語", str(Path(self._documents_dir()) / name),
                                              "QuickKing 片語 (*.json)")
        if not path:
            return
        dest = Path(path) if Path(path).suffix.lower() == ".json" else Path(path).with_suffix(".json")
        payload = {"version": 1, "type": EXPORT_TYPE, "groups": normalize_raw({"groups": chosen})["groups"]}
        try:
            dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            QMessageBox.warning(self, "匯出失敗", f"無法寫入：{dest}\n{e}")
            return
        count = sum(len(g["items"]) for g in payload["groups"])
        QMessageBox.information(self, "匯出完成", f"已匯出 {len(payload['groups'])} 組、{count} 條片語到：\n{dest}")

    def import_snippets(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "匯入片語", self._documents_dir(), "QuickKing 片語 (*.json)")
        if not path:
            return
        try:
            incoming = normalize_raw(json.loads(Path(path).read_text(encoding="utf-8-sig")))["groups"]
        except (OSError, json.JSONDecodeError) as e:
            QMessageBox.warning(self, "匯入失敗", f"無法讀取這個檔案：\n{e}")
            return
        incoming = [g for g in incoming if any(it["text"] for it in g["items"])]
        if not incoming:
            QMessageBox.warning(self, "匯入失敗", "這個檔案裡沒有任何片語。")
            return

        total = sum(len(g["items"]) for g in incoming)
        box = QMessageBox(QMessageBox.Icon.Question, "匯入片語",
                          f"檔案中有 {len(incoming)} 組、{total} 條片語，要怎麼匯入？\n\n"
                          "合併：同名群組會加入新片語（內容相同的略過），其他群組新增在後面。\n"
                          "取代：清掉目前所有片語群組，換成檔案裡的。", parent=self)
        merge_btn = box.addButton("合併到現有片語", QMessageBox.ButtonRole.AcceptRole)
        replace_btn = box.addButton("取代全部群組", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked not in (merge_btn, replace_btn):
            return

        groups, stats = merge_snippet_groups(self.data["groups"], incoming, self.data["settings"],
                                             replace=clicked is replace_btn)
        self.data["groups"] = groups
        self._refresh_groups(0 if groups else -1)
        self._mark_dirty()

        lines = [f"新增 {stats['added_groups']} 組、合併 {stats['merged_groups']} 組（同名群組），"
                 f"共加入 {stats['added_items']} 條片語。"]
        if stats["skipped_items"]:
            lines.append(f"略過 {stats['skipped_items']} 條內容重複的片語。")
        if stats["cleared"]:
            lines.append("\n以下群組的快捷鍵與現有設定重複或格式錯誤，已清空，請重新設定：\n"
                         + "、".join(stats["cleared"]))
        lines.append("\n確認沒問題後，請按「儲存並套用」才會生效。")
        QMessageBox.information(self, "匯入完成", "\n".join(lines))

    # ---- 儲存 / 關閉 ----
    def save(self) -> bool:
        try:
            parse_config(self.data)
        except ValueError as e:
            QMessageBox.warning(self, "無法儲存", str(e))
            return False
        try:
            self.on_save(copy.deepcopy(self.data))
        except OSError as e:
            QMessageBox.warning(self, "無法儲存", f"寫入設定檔失敗：{e}")
            return False
        self._dirty = False
        self._update_title()
        QTimer.singleShot(200, self._refresh_occupied)
        return True

    def closeEvent(self, e):
        if self._dirty:
            ret = QMessageBox.question(
                self, "尚未儲存", "有修改還沒儲存，要先儲存嗎？",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if ret == QMessageBox.StandardButton.Cancel or (
                    ret == QMessageBox.StandardButton.Save and not self.save()):
                e.ignore()
                return
        e.accept()


# ─────────────────────────── 主程式 ───────────────────────────

def make_tray_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#2563eb"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 12, 12)
    p.setPen(QColor("white"))
    p.setFont(QFont("Segoe UI", 30, QFont.Weight.Bold))
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "Q")
    p.end()
    return QIcon(pm)


class QuickKingApp(QObject):
    def __init__(self, qapp: QApplication):
        super().__init__()
        self.qapp = qapp
        self.win = Win32()
        self.groups: list[Group] = []
        self.editor: EditorWindow | None = None

        self.hotkeys = HotkeyManager(self.win)
        self.hotkeys.triggered.connect(self.on_trigger)
        self.hotkeys.recovered.connect(
            lambda names: self.notify(APP_NAME, "快捷鍵已恢復可用：\n" + "\n".join(names),
                                      QSystemTrayIcon.MessageIcon.Information, 3000))

        self.picker = RegionPicker(self.win)
        self.picker.picked.connect(self._on_picked)
        self._pick_purpose = ""
        self.screenshot_hotkey: Hotkey | None = None
        self.record_hotkey: Hotkey | None = None
        self.delay_hotkey: Hotkey | None = None
        self.delay_seconds = 3
        self.ocr_hotkey: Hotkey | None = None
        self.scroll_hotkey: Hotkey | None = None
        self.search_hotkey: Hotkey | None = None
        self._countdown: CountdownBadge | None = None
        self._rec_opts = {"mic": True, "system": True, "clicks": True, "camera": False}
        self._scroll_session: ScrollCaptureSession | None = None
        self.click_fx: ClickEffects | None = None
        self.shot_window: ShotEditor | None = None

        self.recorder: Recorder | None = None
        self.rec_frame: RecordingFrame | None = None
        self.rec_bar: RecordingBar | None = None
        self._last_video_dir = ""
        self.autostart = True

        self.tray = QSystemTrayIcon(make_tray_icon())
        self.tray.setToolTip(f"{APP_TITLE}｜片語・截圖・錄影（雙擊開啟設定）")
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

        self.reload(quiet=True)      # 開機時不跳「已載入」通知
        QTimer.singleShot(3000, self._prewarm_editor)
        QTimer.singleShot(10000, self._prepare_recording)

    def _prepare_recording(self) -> None:
        """在背景先試出這台電腦能用的錄影方式（約 1～3 秒），按下錄影時就不用等"""
        ffmpeg = find_ffmpeg()
        if ffmpeg:
            Job(recording_capture, ffmpeg).start(lambda _r, e: e and log.warning(f"偵測錄影方式失敗：{e}"))

    def _prewarm_editor(self) -> None:
        """第一次顯示截圖編輯視窗時，Windows 要建立原生視窗、載入樣式與字型（實測約 0.8 秒，
        截圖後編輯視窗會晚出現）。啟動後先在背景把這些準備好（不會顯示任何視窗），之後只要約 0.06 秒。"""
        if self.shot_window is not None:
            return
        if self.hotkeys.busy:                     # 使用者正在框選或選片語 → 晚點再做，不要卡住畫面
            QTimer.singleShot(2000, self._prewarm_editor)
            return
        try:
            warm = ShotEditor()
            warm.winId()
            warm.grab()
            warm.deleteLater()
        except Exception:
            log.exception("截圖編輯視窗暖機失敗（不影響使用）")

    # ---- 通知 ----
    def notify(self, title: str, msg: str,
               icon: QSystemTrayIcon.MessageIcon = QSystemTrayIcon.MessageIcon.Information, msecs: int = 4000) -> None:
        if icon in (QSystemTrayIcon.MessageIcon.Warning, QSystemTrayIcon.MessageIcon.Critical):
            log.warning(f"{title}｜{msg}")
        self.tray.showMessage(title, msg, icon, msecs)

    # ---- 設定 ----
    def reload(self, quiet: bool = False) -> None:
        try:
            cfg = load_config(CONFIG_PATH)
        except Exception as e:
            self.notify(f"{APP_NAME}：設定檔錯誤", str(e), QSystemTrayIcon.MessageIcon.Critical)
            if not self.groups:
                self._rebuild_tray_menu()
            return
        self.groups = cfg.groups
        self.screenshot_hotkey = cfg.screenshot
        self.record_hotkey = cfg.record
        self.delay_hotkey = cfg.delay_shot
        self.delay_seconds = cfg.delay_seconds
        self.ocr_hotkey = cfg.ocr
        self.scroll_hotkey = cfg.scroll_shot
        self.search_hotkey = cfg.search
        self._apply_autostart(cfg.autostart)

        bindings: dict[tuple, object] = {}
        labels: dict[tuple, str] = {}
        for g in cfg.groups:
            key = (g.hotkey.mods, g.hotkey.vk)
            bindings[key], labels[key] = g, f"{format_hotkey(g.hotkey.label)}（{g.name}）"
        for hk, action, name in ((cfg.screenshot, ACTION_SCREENSHOT, "截圖"), (cfg.record, ACTION_RECORD, "錄影"),
                                 (cfg.delay_shot, ACTION_DELAY_SHOT, "延遲截圖"), (cfg.ocr, ACTION_OCR, "文字辨識"),
                                 (cfg.scroll_shot, ACTION_SCROLL_SHOT, "捲動截圖"),
                                 (cfg.search, ACTION_SEARCH, "搜尋片語")):
            if hk:
                key = (hk.mods, hk.vk)
                bindings[key], labels[key] = action, f"{format_hotkey(hk.label)}（{name}）"
        failed = self.hotkeys.set_bindings(bindings, labels)

        self._rebuild_tray_menu()
        if failed:
            self.notify(f"{APP_NAME}：部分快捷鍵無法使用",
                        "以下快捷鍵被其他程式佔用，會每 10 秒自動重試；一直不行的話請到設定換一個：\n"
                        + "\n".join(failed),
                        QSystemTrayIcon.MessageIcon.Warning, 8000)
        elif not quiet:
            self.notify(APP_NAME, f"已載入 {len(cfg.groups)} 組快捷鍵", QSystemTrayIcon.MessageIcon.Information, 2000)

    APP_OWNED_SETTINGS = ("autostart", "record_mic", "record_system", "record_clicks")

    def _save_config(self, data: dict) -> None:
        # 這幾項由系統匣、錄影面板修改，設定視窗不會動到 → 以檔案目前的值為準，避免被舊資料蓋掉
        try:
            current = read_raw(CONFIG_PATH)["settings"]
            for key in self.APP_OWNED_SETTINGS:
                data["settings"][key] = current[key]
        except (ValueError, OSError):
            pass
        data["settings"]["autostart"] = self.autostart
        write_raw(CONFIG_PATH, data)
        self.reload()

    def _settings(self) -> dict:
        try:
            return read_raw(CONFIG_PATH)["settings"]
        except (ValueError, OSError):
            return normalize_raw({})["settings"]

    def _update_settings(self, **values) -> None:
        try:
            data = read_raw(CONFIG_PATH)
            data["settings"].update(values)
            write_raw(CONFIG_PATH, data)
        except (ValueError, OSError) as e:
            log.warning(f"儲存設定失敗：{e}")

    def _apply_autostart(self, enabled: bool) -> None:
        self.autostart = enabled
        try:
            set_autostart(enabled)
        except OSError as e:
            self.notify(f"{APP_NAME}：無法設定開機啟動", str(e), QSystemTrayIcon.MessageIcon.Warning)

    def toggle_autostart(self, enabled: bool) -> None:
        try:
            data = read_raw(CONFIG_PATH)
            data["settings"]["autostart"] = enabled
            write_raw(CONFIG_PATH, data)
        except (ValueError, OSError) as e:
            self.notify(f"{APP_NAME}：設定檔錯誤", str(e), QSystemTrayIcon.MessageIcon.Critical)
            self._rebuild_tray_menu()
            return
        self._apply_autostart(enabled)
        self.notify(APP_NAME, "已開啟開機自動啟動" if enabled else "已關閉開機自動啟動",
                              QSystemTrayIcon.MessageIcon.Information, 2000)

    def _rebuild_tray_menu(self) -> None:
        menu = QMenu()
        menu.addAction("設定（片語／快捷鍵）…", self.open_editor)
        menu.addAction("搜尋片語…" + (f"（{format_hotkey(self.search_hotkey.label)}）" if self.search_hotkey else ""),
                       lambda: QTimer.singleShot(200, lambda: self.pick_snippet(None, self.win.foreground())))
        shot_label = f"截圖（{format_hotkey(self.screenshot_hotkey.label)}）" if self.screenshot_hotkey else "截圖"
        menu.addAction(shot_label, lambda: QTimer.singleShot(300, self.start_screenshot))  # 等選單收起再截
        delay_menu = menu.addMenu("延遲截圖" + (f"（{format_hotkey(self.delay_hotkey.label)}）"
                                               if self.delay_hotkey else ""))
        for sec in sorted(set(DELAY_CHOICES) | {self.delay_seconds}):
            delay_menu.addAction(f"{sec} 秒後截圖", lambda s=sec: self.start_delayed_screenshot(s))
        menu.addAction("捲動截圖" + (f"（{format_hotkey(self.scroll_hotkey.label)}）" if self.scroll_hotkey else ""),
                       lambda: QTimer.singleShot(300, self.start_scroll_capture))
        menu.addAction("文字辨識" + (f"（{format_hotkey(self.ocr_hotkey.label)}）" if self.ocr_hotkey else ""),
                       lambda: QTimer.singleShot(300, self.start_ocr_pick))
        if self.recorder is not None and not self.recorder.stopping:
            menu.addAction("▶ 繼續錄影" if self.recorder.paused else "❚❚ 暫停錄影", self.toggle_pause)
            menu.addAction("■ 停止錄影", self.stop_recording)
        else:
            rec_label = f"錄影（{format_hotkey(self.record_hotkey.label)}）" if self.record_hotkey else "錄影"
            menu.addAction(rec_label, lambda: QTimer.singleShot(300, self.toggle_recording))
        menu.addSeparator()
        for g in self.groups:
            act = QAction(f"{format_hotkey(g.hotkey.label)}　{g.name}（{len(g.items)}）", menu)
            act.setEnabled(False)
            menu.addAction(act)
        if self.groups:
            menu.addSeparator()
        auto = menu.addAction("開機自動啟動")
        auto.setCheckable(True)
        auto.setChecked(self.autostart)
        auto.toggled.connect(self.toggle_autostart)
        menu.addAction("重新載入設定", self.reload)
        menu.addAction("開啟記錄檔", self.open_log)
        menu.addAction("結束", self.quit)
        # 這個函式常在「舊選單的項目被點下」的訊號處理中被呼叫（重新載入、暫停錄影…），
        # 直接丟掉舊選單會在它自己的訊號還沒跑完時就被刪除 → 可能閃退。改成交給 Qt 稍後刪除。
        old = getattr(self, "_tray_menu", None)
        self._tray_menu = menu  # 保留參考，避免被回收
        self.tray.setContextMenu(menu)
        self._retired_menus = [m for m in getattr(self, "_retired_menus", []) if not sip.isdeleted(m)]
        if old is not None:
            self._retired_menus.append(old)
            old.deleteLater()

    def open_log(self) -> None:
        if LOG_PATH is not None and LOG_PATH.exists():
            os.startfile(LOG_PATH)
        else:
            self.notify(APP_NAME, "目前還沒有記錄檔", QSystemTrayIcon.MessageIcon.Information, 2000)

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.open_editor()

    # ---- 片語管理視窗 ----
    def open_editor(self) -> None:
        if self.editor is not None:
            self.editor.showNormal()
            self.editor.raise_()
            self.editor.activateWindow()
            return
        try:
            data = read_raw(CONFIG_PATH)
        except ValueError as e:
            QMessageBox.critical(None, APP_NAME, f"{e}\n\n請先修正 snippets.json 再開啟片語管理。")
            return
        self.editor = EditorWindow(data, self._save_config, occupied=self.hotkeys.pending_keys)
        self.editor.recording.connect(self._set_recording)
        self.editor.destroyed.connect(self._on_editor_closed)
        self.editor.show()
        self.editor.raise_()
        self.editor.activateWindow()

    def _set_recording(self, on: bool) -> None:
        self.hotkeys.recording = on

    def _on_editor_closed(self) -> None:
        self.editor = None
        self.hotkeys.recording = False

    # ---- 快捷鍵觸發 ----
    def on_trigger(self, target, hwnd) -> None:
        if self.hotkeys.busy:
            return
        if target == ACTION_SCREENSHOT:
            self.start_screenshot()
        elif target == ACTION_DELAY_SHOT:
            self.start_delayed_screenshot()
        elif target == ACTION_OCR:
            self.start_ocr_pick()
        elif target == ACTION_SCROLL_SHOT:
            self.start_scroll_capture()
        elif target == ACTION_RECORD:
            self.toggle_recording()
        elif target == ACTION_SEARCH:
            self.pick_snippet(None, hwnd)
        elif isinstance(target, Group):
            self.on_group(target, hwnd)

    def on_group(self, group: Group, target) -> None:
        if len(group.items) == 1:
            self.paste(group.items[0].text, target)
            return
        self.pick_snippet(group, target)

    def pick_snippet(self, group: Group | None, target) -> None:
        """顯示可搜尋的片語選單；group=None 時列出所有群組。選好後貼到原本的視窗"""
        if not any(g.items for g in self.groups):
            self.notify(APP_TITLE, "還沒有任何片語，請先在設定視窗新增", QSystemTrayIcon.MessageIcon.Information, 3000)
            return
        if self.hotkeys.busy:
            return
        self.hotkeys.busy = True
        try:
            picker = SnippetPicker(self.groups, group, self.win)
            picker.place_near(QCursor.pos())
            picker.exec()
            chosen = picker.chosen
            picker.deleteLater()
        finally:
            self.hotkeys.busy = False
        if chosen is None:
            self.win.activate(target)  # 取消時把焦點還給原視窗
            return
        self.paste(chosen.text, target)

    # ---- 區域選取（截圖／錄影共用）----
    def _start_pick(self, purpose: str, hint: str, allow_full: bool) -> None:
        if self.hotkeys.busy:
            return
        self.hotkeys.busy = True
        self._pick_purpose = purpose
        try:
            self.picker.start(hint, allow_full)
        except Exception as e:
            self.hotkeys.busy = False
            self.notify(f"{APP_NAME}：無法開始選取", str(e), QSystemTrayIcon.MessageIcon.Warning)

    def _on_picked(self, res: PickResult | None) -> None:
        self.hotkeys.busy = False
        if res is None:
            return
        if self._pick_purpose == "record":
            self._start_recording(res)
            return
        if self._pick_purpose == "scroll":
            if res.multi_screen:
                self.notify(APP_NAME, "捲動截圖只能在單一螢幕內框選，請重新選取", QSystemTrayIcon.MessageIcon.Warning, 4000)
                return
            QTimer.singleShot(200, lambda: self._run_scroll_capture(res))   # 等選取畫面消失
            return
        img = res.image()
        if self._pick_purpose == "ocr":
            start_ocr(None, img)
            return
        self._open_shot_editor(img, res.dpr)

    # ---- 文字辨識 ----
    def start_ocr_pick(self) -> None:
        self._start_pick("ocr", "拖曳選取要辨識文字的範圍　點一下選取整個視窗　Enter 整個螢幕　Esc / 右鍵取消", allow_full=True)

    # ---- 捲動截圖 ----
    def start_scroll_capture(self) -> None:
        if importlib.util.find_spec("numpy") is None:
            QMessageBox.warning(None, APP_NAME, "捲動截圖需要 numpy，請執行：pip install numpy")
            return
        self._start_pick("scroll", "框選要捲動截圖的範圍（網頁內容、聊天紀錄區）　點一下選取整個視窗　Esc 取消",
                         allow_full=False)

    def _run_scroll_capture(self, res: PickResult) -> None:
        self.hotkeys.busy = True
        session = ScrollCaptureSession(self.win, res)
        self._scroll_session = session
        session.finished.connect(self._on_scroll_done)
        session.start()

    def _on_scroll_done(self, img, dpr: float, reason: str) -> None:
        self._scroll_session = None
        self.hotkeys.busy = False
        if img is None:
            return
        img = img.convertToFormat(QImage.Format.Format_ARGB32)
        img.setDevicePixelRatio(1.0)
        self._open_shot_editor(img, dpr)
        icon = QSystemTrayIcon.MessageIcon.Warning if "比對不上" in reason or "改變" in reason \
            else QSystemTrayIcon.MessageIcon.Information
        self.notify(f"{APP_NAME}：捲動截圖完成", f"{reason}，長度 {img.height()} px", icon, 4000)

    # ---- 截圖 ----
    def start_screenshot(self) -> None:
        self._start_pick("screenshot", "拖曳選取截圖範圍　點一下選取整個視窗　Enter 整個螢幕　Esc / 右鍵取消", allow_full=True)

    def start_delayed_screenshot(self, seconds: int | None = None) -> None:
        if self.hotkeys.busy or self._countdown is not None:
            return
        self.hotkeys.busy = True
        self._countdown = CountdownBadge(seconds or self.delay_seconds, self.win)
        self._countdown.finished.connect(self._on_countdown_done)
        self._countdown.show()

    def _on_countdown_done(self) -> None:
        self._countdown = None
        self.hotkeys.busy = False
        self.start_screenshot()

    def _open_shot_editor(self, image: QImage, dpr: float) -> None:
        if self.shot_window is None:                  # 所有截圖共用一個編輯視窗，每張一個分頁
            self.shot_window = ShotEditor()
            self.shot_window.destroyed.connect(self._on_shot_window_closed)
        editor = self.shot_window
        editor.add_page(image, dpr)
        if editor.isMinimized():
            editor.showNormal()
        editor.show()
        self._bring_to_front(editor)
        # 原圖放進剪貼簿（不編輯也能直接貼）。等編輯視窗先畫出來再放：開著 Win+V 剪貼簿歷程時，
        # Windows 會立刻要圖片資料，轉換大圖會卡住畫面，編輯視窗就會晚好一陣子才出現
        QTimer.singleShot(250, lambda img=image: QGuiApplication.clipboard().setImage(img))

    def _bring_to_front(self, w: QWidget, tries: int = 0) -> None:
        """選取畫面剛關掉時，Windows 可能把焦點交回原本的視窗，或擋下搶焦點（只在工作列閃）→ 確認並重試幾次"""
        if sip.isdeleted(w) or not w.isVisible() or (tries > 0 and w.isActiveWindow()):
            return
        self.win.activate(int(w.winId()))
        w.raise_()
        w.activateWindow()
        if tries < 3:
            QTimer.singleShot(120, lambda: self._bring_to_front(w, tries + 1))

    def _on_shot_window_closed(self) -> None:
        self.shot_window = None

    # ---- 錄影 ----
    def toggle_recording(self) -> None:
        if self.recorder is not None:
            if self.recorder.stopping:
                self.notify(APP_NAME, "上一段錄影還在處理中，請稍候",
                                      QSystemTrayIcon.MessageIcon.Information, 2000)
            else:
                self.stop_recording()
            return
        if not find_ffmpeg():
            log.warning(f"找不到 FFmpeg（已檢查 {APP_DIR / 'ffmpeg.exe'}）")
            if getattr(sys, "frozen", False):          # 打包版：同事的電腦沒有 Python，不能叫他 pip install
                msg = (f"找不到錄影元件 ffmpeg.exe，無法錄影。\n\n它應該放在：\n{APP_DIR / 'ffmpeg.exe'}\n\n"
                       "可能是複製資料夾時漏掉了，或被防毒軟體移除。請向提供 QuickKing 的人"
                       "重新取得完整的資料夾；如果是被防毒軟體移除，請到「Windows 安全性 → 保護歷程記錄」還原。")
            else:
                msg = ("找不到 FFmpeg，無法錄影。\n\n請在命令提示字元執行：\npip install imageio-ffmpeg\n\n"
                       "安裝完成後重新啟動 QuickKing 即可。")
            QMessageBox.warning(None, APP_NAME, msg)
            return
        if self.hotkeys.busy:
            return
        self.hotkeys.busy = True
        s = self._settings()
        chooser = RecordModeChooser({"mic": s["record_mic"], "system": s["record_system"],
                                     "clicks": s["record_clicks"]})
        chooser.chosen.connect(self._on_record_mode)
        chooser.show()
        self.win.activate(int(chooser.winId()))
        chooser.raise_()
        chooser.activateWindow()

    def _on_record_mode(self, choice, opts: dict) -> None:
        self.hotkeys.busy = False
        if choice is None:
            return
        self._rec_opts = opts
        self._update_settings(record_mic=opts["mic"], record_system=opts["system"], record_clicks=opts["clicks"])
        if isinstance(choice, str):     # "region"：等面板消失後再凍結畫面讓使用者框選
            QTimer.singleShot(150, lambda: self._start_pick("record", "拖曳選取錄影範圍　點一下選取整個視窗　Esc / 右鍵取消",
                                                            allow_full=False))
        else:
            self._start_recording(self._full_screen_pick(choice))

    def _full_screen_pick(self, screen) -> PickResult:
        geo = screen.geometry()
        probe = QWidget(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)   # 用來問 Windows 這是哪個螢幕
        probe.setGeometry(QRect(geo.center(), QSize(1, 1)))
        monitor = self.win.monitor_rect(int(probe.winId()))
        probe.deleteLater()
        return PickResult(QPixmap(), QRect(0, 0, geo.width(), geo.height()), screen.devicePixelRatio(),
                          QRect(geo), monitor)

    def _start_recording(self, res: PickResult) -> None:
        phys = res.physical_rect()                # 實際像素範圍，跨螢幕時是各螢幕部分的聯集
        left, top = phys.x(), phys.y()
        px = QRect(0, 0, phys.width(), phys.height())
        w, h = px.width() // 2 * 2, px.height() // 2 * 2    # H.264 需要偶數寬高
        if w < 16 or h < 16:
            self.notify(APP_NAME, "錄影範圍太小", QSystemTrayIcon.MessageIcon.Warning, 2000)
            return

        opts = self._rec_opts
        s = self._settings()
        camera, cam_note = "", ""
        if opts.get("camera"):
            camera = s["camera_device"]
            if not camera:
                found = list_cameras(find_ffmpeg())
                camera = found[0] if found else ""
                if not found:
                    cam_note = "沒有偵測到攝影機，這次不含攝影機畫面"
        try:
            capture = recording_capture(find_ffmpeg())      # 通常啟動後已在背景偵測好，這裡直接取用
        except Exception:
            log.exception("偵測錄影方式失敗，改用 GDI＋CPU")
            capture = GDI_CAPTURE
        rec = Recorder(find_ffmpeg(), left + px.x(), top + px.y(), w, h, mic=opts["mic"], system=opts["system"],
                       mic_device=s["record_mic_device"], camera=camera, camera_pos=s["camera_position"],
                       camera_size=s["camera_size"], capture=capture)
        if cam_note:
            rec.notes.append(cam_note)
        log.info(f"開始錄影：{w}x{h} @ ({left + px.x()}, {top + px.y()})，方式={rec.method}，聲音={rec.audio_kinds}，"
                 f"點擊效果={opts['clicks']}，攝影機={camera or '無'}")
        rec.failed.connect(self._on_record_failed)
        rec.finished.connect(self._on_record_finished)
        self.recorder = rec
        try:
            rec.start()
        except Exception as e:
            self._on_record_failed(f"無法啟動 FFmpeg：{e}")
            return

        area = res.area
        self.rec_frame = RecordingFrame(area, res.is_full, self.win)
        self.rec_frame.show()
        hk = format_hotkey(self.record_hotkey.label) if self.record_hotkey else ""
        self.rec_bar = RecordingBar(area, res.screen_geo, rec, hk, self.win)
        self.rec_bar.stop_clicked.connect(self.stop_recording)
        self.rec_bar.pause_clicked.connect(self.toggle_pause)
        self.rec_bar.show()
        if opts["clicks"]:
            self.click_fx = ClickEffects(self.win, area)
            self.click_fx.start()
        self._rebuild_tray_menu()

        if rec.audio_missing:
            self.notify(APP_NAME, "未安裝 soundcard / numpy，這次只錄畫面\n（pip install soundcard numpy）",
                                  QSystemTrayIcon.MessageIcon.Warning, 4000)

    def toggle_pause(self) -> None:
        rec = self.recorder
        if rec is None or rec.stopping:
            return
        if rec.paused:
            rec.resume()
            if self.click_fx:
                self.click_fx.start()
        else:
            rec.pause()
            if self.click_fx:
                self.click_fx.stop()
        if self.rec_frame:
            self.rec_frame.set_paused(rec.paused)
        if self.rec_bar:
            self.rec_bar.refresh()
        self._rebuild_tray_menu()

    def stop_recording(self) -> None:
        if self.recorder is None or self.recorder.stopping:
            return
        self.recorder.stop()
        self._close_recording_ui()
        self._rebuild_tray_menu()
        self.notify(APP_NAME, "錄影處理中…", QSystemTrayIcon.MessageIcon.Information, 2000)

    def _close_recording_ui(self) -> None:
        if self.click_fx is not None:
            self.click_fx.stop()
            self.click_fx = None
        for w in (self.rec_frame, self.rec_bar):
            if w is not None:
                w.close()
                w.deleteLater()
        self.rec_frame = self.rec_bar = None

    def _on_record_failed(self, msg: str) -> None:
        log.warning(f"錄影失敗：{msg}")
        self._close_recording_ui()
        self.recorder = None
        self._rebuild_tray_menu()
        QMessageBox.warning(None, f"{APP_NAME}：錄影失敗", msg)

    def _on_record_finished(self, path: str, warning: str) -> None:
        self.recorder = None
        self._rebuild_tray_menu()
        if warning:
            self.notify(f"{APP_NAME}：錄影完成（有警告）", warning, QSystemTrayIcon.MessageIcon.Warning, 5000)
        self._save_recording(Path(path))

    def _save_recording(self, src: Path) -> None:
        """錄影結束：先預覽與剪輯，再選擇存成 MP4 或 GIF"""
        ffmpeg = find_ffmpeg()
        dlg = RecordSaveDialog(src, ffmpeg)
        dlg.exec()
        dlg.release()
        if dlg.choice != "save":
            shutil.rmtree(src.parent, ignore_errors=True)
            return

        ext, label = (".gif", "GIF 動圖 (*.gif)") if dlg.fmt == "gif" else (".mp4", "MP4 影片 (*.mp4)")
        folder = self._last_video_dir or str(
            Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)) / APP_NAME)
        Path(folder).mkdir(parents=True, exist_ok=True)
        default = Path(folder) / ("錄影_" + QDateTime.currentDateTime().toString("yyyyMMdd_HHmmss") + ext)
        dest_str, _ = QFileDialog.getSaveFileName(None, "儲存錄影", str(default), label)
        if not dest_str:
            self._save_recording(src)               # 取消選位置 → 回到預覽視窗
            return
        dest = Path(dest_str) if Path(dest_str).suffix.lower() == ext else Path(dest_str).with_suffix(ext)
        duration = dlg.end - dlg.start

        if dlg.fmt == "mp4" and not dlg.trimmed:
            try:
                shutil.move(str(src), str(dest))
            except OSError as e:
                QMessageBox.warning(None, "儲存失敗", f"無法寫入：{dest}\n{e}")
                self._save_recording(src)
                return
            self._recording_saved(src, dest)
            return

        if dlg.fmt == "gif":
            cmd = gif_cmd(ffmpeg, src, dest, dlg.start, duration, dlg.fps_combo.currentData(),
                          dlg.width_combo.currentData())
            text = "轉成 GIF 中…"
        else:
            cmd = trim_cmd(ffmpeg, src, dest, dlg.start, duration)
            text = "剪輯影片中…"

        def done(_result, error):
            if error is not None:
                log.warning(f"錄影輸出失敗：{error}")
                QMessageBox.warning(None, "儲存失敗", str(error))
                self._save_recording(src)
                return
            self._recording_saved(src, dest)

        run_with_progress(None, text, run_ffmpeg, (cmd,), done)

    def _recording_saved(self, src: Path, dest: Path) -> None:
        self._last_video_dir = str(dest.parent)
        size_mb = dest.stat().st_size / 1024 / 1024 if dest.exists() else 0
        self.notify(APP_NAME, f"錄影已儲存（{size_mb:.1f} MB）：{dest}", QSystemTrayIcon.MessageIcon.Information, 4000)
        shutil.rmtree(src.parent, ignore_errors=True)

    # ---- 貼上 ----
    def paste(self, text: str, target) -> None:
        self.win.activate(target)
        backup = self._backup_clipboard()
        md = QMimeData()
        md.setText(text)
        QGuiApplication.clipboard().setMimeData(mark_no_history(md))
        self._when_modifiers_released(lambda: self._send_ctrl_v(text, backup), time.monotonic())

    def _when_modifiers_released(self, callback, started: float) -> None:
        """等使用者放開 Ctrl / Shift / Alt / Win 再貼上，否則 Ctrl+V 可能變成 Ctrl+Shift+V 之類的組合。
        至少等 60ms 讓焦點切換完成；超過 0.8 秒還按著就主動放開。"""
        held = self.win.held_modifiers()
        waited = time.monotonic() - started
        if waited >= 0.06 and not held:
            callback()
        elif waited >= 0.8:
            log.info(f"修飾鍵一直沒放開，主動釋放：{[hex(vk) for vk in held]}")
            self.win.release_keys(held)
            callback()
        else:
            QTimer.singleShot(15, lambda: self._when_modifiers_released(callback, started))

    def _send_ctrl_v(self, text: str, backup) -> None:
        try:
            self.win.send_ctrl_v()
        except OSError as e:
            log.warning(f"送出 Ctrl+V 失敗：{e}")
        # 等久一點再還原：遠端桌面、忙碌中的瀏覽器可能過一陣子才讀剪貼簿，太早還原會貼成舊內容
        QTimer.singleShot(CLIPBOARD_RESTORE_MS, lambda: self._restore_clipboard(text, backup))

    def _backup_clipboard(self) -> QMimeData | None:
        md = QGuiApplication.clipboard().mimeData()
        if md is None:
            return None
        backup = QMimeData()
        for fmt in md.formats():
            try:
                backup.setData(fmt, md.data(fmt))
            except Exception:
                pass
        if md.hasImage():
            backup.setImageData(md.imageData())
        return backup

    def _restore_clipboard(self, pasted_text: str, backup) -> None:
        cb = QGuiApplication.clipboard()
        def norm(s: str) -> str:       # Windows 剪貼簿會把換行統一成 \r\n，比較前先統一
            return s.replace("\r\n", "\n")
        if norm(cb.text()) != norm(pasted_text):   # 這段期間使用者自己複製了別的東西，就不要覆蓋
            return
        if backup is None:
            cb.clear()
        else:
            cb.setMimeData(mark_no_history(backup))   # 還原時也不要在剪貼簿歷程多一筆

    def quit(self) -> None:
        if self.recorder is not None:
            self.notify(APP_NAME, "錄影中或處理中，請先停止錄影並完成儲存",
                                  QSystemTrayIcon.MessageIcon.Warning, 3000)
            return
        if self.editor is not None and not self.editor.close():
            return
        if self.shot_window is not None and not self.shot_window.close():   # 有未儲存的標註時會先詢問
            return
        self.hotkeys.stop()
        self.tray.hide()
        self.qapp.quit()


def main() -> None:
    if sys.platform != "win32":
        sys.exit("目前版本僅支援 Windows")
    setup_logging()
    log.info(f"啟動 {APP_NAME} v{VERSION}（{'打包版' if getattr(sys, 'frozen', False) else '原始碼'}）")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(make_tray_icon())
    instance = acquire_single_instance()
    if instance == "running":
        QMessageBox.information(None, APP_TITLE, f"{APP_TITLE} 已經在執行中了。\n\n請到右下角系統匣找藍色的 Q 圖示。")
        sys.exit(0)
    if instance == "legacy":
        QMessageBox.information(None, APP_TITLE,
                                f"舊版 {LEGACY_NAME} 還在執行中。\n\n請先在右下角系統匣的藍色 Q 圖示按右鍵 →「結束」，"
                                f"再重新開啟 {APP_TITLE}。\n（新版會自動沿用舊版的片語設定）")
        sys.exit(0)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        sys.exit("找不到系統匣")
    # 從 QuickPaste 升級：沿用舊設定，並移除舊版的開機啟動（否則開機會兩個一起開）
    legacy_run = read_run_value(LEGACY_NAME)
    migrated = migrate_from_legacy(CONFIG_PATH, legacy_run)
    if migrated is not None:
        log.info(f"已沿用舊版 {LEGACY_NAME} 的設定：{migrated}")
    if legacy_run is not None:
        delete_run_value(LEGACY_NAME)
        log.info(f"已移除舊版 {LEGACY_NAME} 的開機啟動：{legacy_run}")
    king = QuickKingApp(app)
    if migrated is not None:
        king.notify(APP_TITLE, f"已從 {LEGACY_NAME} 升級，沿用原本的片語設定",
                    QSystemTrayIcon.MessageIcon.Information, 5000)
    code = app.exec()
    log.info("結束")
    sys.exit(code)


if __name__ == "__main__":
    main()
