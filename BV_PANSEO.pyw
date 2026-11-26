"""판서 녹화기 - 어느 모니터든 드래그로 영역 지정 -> 녹화 / 캡처, 마우스 포인트 효과
설치:  pip install PySide6 mss opencv-python numpy
실행:  python panseo.py
저장:  내 폴더\\Videos\\Panseo

================================================================================
 Copyright (c) 2026 BV_korea. All rights reserved.
 저작권 © 2026 BV_korea. 모든 권리 보유.


 Original creator / 원제작자: BV_korea  (https://www.youtube.com/@BV_korea)

 [KR] 이 프로그램과 소스 코드의 저작권은 제작자에게 있습니다.
   - 제작자의 서면 허락 없이 복제, 재배포, 판매, 수정, 변형, 역분석을 금지합니다.
   - 인공지능(AI) 도구·서비스를 이용해 이 코드를 분석, 수정, 재작성, 번역, 재생성하는 행위와
     AI 학습·평가용 데이터로 사용하는 행위를 금지합니다.
   - 제공된 그대로 설치하여 사용하는 것만 허용합니다. 저작권 표시를 지우거나 바꿀 수 없습니다.
 [EN] This program and its source code are protected by copyright.
   - Copying, redistribution, sale, modification, derivative works and reverse
     engineering are prohibited without the author's prior written permission.
   - Using any AI tool or service to analyze, modify, rewrite, translate or
     regenerate this code, or using it as AI training/evaluation data, is prohibited.
   - Use is permitted only as provided. Do not remove or alter this notice.
================================================================================
"""
import sys, os, time, ctypes, ctypes.wintypes, threading, datetime, shutil, tempfile, math, re, wave, subprocess
import numpy as np, cv2, mss
from PySide6.QtCore import Qt, QRect, QRectF, QPointF, QPoint, QSize, QTimer, Signal, QSettings, QObject, QEvent, QElapsedTimer
from PySide6.QtGui import QLinearGradient, QRegion, QPainter, QPen, QColor, QImage, QPainterPath, QFont, QPixmap, QBrush, QCursor, QIcon, QPolygonF, QFontMetrics
from PySide6.QtWidgets import (QSystemTrayIcon, QApplication, QWidget, QPushButton, QGridLayout, QHBoxLayout, QFileDialog, QMessageBox, QInputDialog, QFrame, QMenu, QComboBox,
                               QCheckBox, QLabel, QSlider, QSpinBox, QVBoxLayout, QBoxLayout, QSizePolicy)

WIN = sys.platform == "win32"
COPYRIGHT = "© 2026 BV_korea. All rights reserved."
NOTICE_SHORT = "무단 복제·재배포·수정·AI 분석/수정 금지"
LINK_URL, LINK_TEXT = "https://www.youtube.com/@BV_korea", "원제작자 · YouTube @BV_korea"  # 안내 링크 (설정창 맨 아래에 클릭 가능한 링크로 표시)
try: from PySide6.QtMultimedia import QMediaDevices, QAudioSource, QAudioFormat  # 마이크 녹음은 Qt 오디오로 (외부 패키지 불필요)
except Exception: QMediaDevices = QAudioSource = QAudioFormat = None
try: import pyaudiowpatch as pyaudio  # 컴퓨터 소리(루프백)·마이크 녹음용 (없으면 소리 녹음만 빠짐)
except Exception: pyaudio = None
try:
    import imageio_ffmpeg; FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()  # 영상+소리를 합치는 데 사용
except Exception: FFMPEG = None
OUT = os.path.join(os.path.expanduser("~"), "Videos", "Panseo")


def log_path(name):  # 오류 기록 파일은 저장 폴더(영상·캡처가 저장되는 곳)에 둠 - 찾기 쉽게. 안 되면 프로그램 폴더
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        d = str(QSettings("panseo", "rec").value("out", OUT)) or OUT; os.makedirs(d, exist_ok=True)
        t = os.path.join(d, name)
        with open(t, "a", encoding="utf-8"): pass
        return t
    except Exception: return os.path.join(here, name)
os.makedirs(OUT, exist_ok=True)
_ERR = [None]
def err_log():  # 오류보고서_년월일_시분초.log : 이번 실행에서 처음 오류가 난 시각으로 이름을 정하고, 같은 실행의 다음 오류는 같은 파일에 이어서 씀
    if _ERR[0] is None: _ERR[0] = log_path(time.strftime("오류보고서_%Y%m%d_%H%M%S.log"))
    return _ERR[0]


class Trace:
    """갑자기 죽어도 남는 동작 기록. 파일(panseo_trace.bin)에 mmap 으로 바로 써서 크래시 직전 상태가 보존됨.
    - 동작 기록(A): 막대 접기/펼치기, 녹화 시작/종료, 설정 변경, 2초마다 시스템 상태(핸들·메모리) 등 최근 400건
    - 이벤트 기록(E): 모든 창/위젯이 받은 마지막 이벤트 최근 600건 (크래시 직전 무슨 일이 있었는지)
    다음 실행 때 이전 실행이 정상 종료가 아니었으면 오류보고서_날짜_시간_직전동작.txt 로 풀어서 저장함."""
    SLOT, NA, NE = 160, 400, 600
    def __init__(self):
        self.ok = False; self.sa = self.se = 0; self.mm = None
        try:
            import mmap
            self.path = log_path("panseo_trace.bin"); self.dir = os.path.dirname(self.path)
            try: self.dump_prev()
            except Exception: pass
            size = self.SLOT * (self.NA + self.NE + 1)
            self.f = open(self.path, "w+b"); self.f.write(b"\0" * size); self.f.flush()
            self.mm = mmap.mmap(self.f.fileno(), size); self.head(); self.ok = True
        except Exception: self.ok = False
    state = "RUN"
    def head(self, state=None): self.mm[0:32] = f"{self.sa:<12d}{self.se:<12d}{(state or self.state):<8s}".encode()
    @staticmethod
    def stamp():
        t = time.time(); return time.strftime("%H:%M:%S", time.localtime(t)) + ".%03d" % (int(t * 1000) % 1000)
    def put(self, idx, seq, text):
        b = f"{seq} {self.stamp()} {text}".encode("utf-8", "replace")[:self.SLOT - 1]
        o = idx * self.SLOT; self.mm[o:o + self.SLOT] = b.ljust(self.SLOT, b"\0")
    def add(self, text):  # 동작 기록
        if not self.ok: return
        try: self.sa += 1; self.put(self.sa % self.NA + 1, self.sa, text); self.head()
        except Exception: self.ok = False
    last_ev, rep_n = None, 1
    def ev(self, text):  # 이벤트 기록 (헤더는 가끔만 갱신). 같은 이벤트가 연달아 오면 한 줄에 xN 으로 합침
        if not self.ok: return
        try:
            if text == self.last_ev:
                self.rep_n += 1; self.put(self.NA + self.se % self.NE + 1, self.se, "%s x%d" % (text, self.rep_n)); return
            self.last_ev, self.rep_n = text, 1
            self.se += 1; self.put(self.NA + self.se % self.NE + 1, self.se, text)
            if self.se % 16 == 0: self.head()
        except Exception: self.ok = False
    def clean(self):
        try:
            if self.ok: self.state = "CLEAN"; self.add("CLEAN EXIT"); self.head("CLEAN")
        except Exception: pass
    def dump_prev(self):
        if not os.path.exists(self.path): return
        raw = open(self.path, "rb").read()
        if len(raw) < self.SLOT * (self.NA + 2) or raw[:12].strip(b"\0 ") in (b"", b"0"): return
        state = raw[24:32].decode("ascii", "ignore").strip("\0 ")
        if state == "CLEAN": return
        def rows(a, b):
            out = []
            for i in range(a, b):
                t = raw[i * self.SLOT:(i + 1) * self.SLOT].split(b"\0")[0].decode("utf-8", "replace")
                if t and t.split(" ", 1)[0].isdigit(): out.append((int(t.split(" ", 1)[0]), t))
            return [t for _, t in sorted(out)]
        self.out = os.path.join(self.dir, time.strftime("오류보고서_%Y%m%d_%H%M%S_직전동작.txt"))
        with open(self.out, "w", encoding="utf-8") as f:
            f.write("# 이전 실행이 정상 종료되지 않았습니다 (상태: %s). 마지막 동작 / 이벤트 기록입니다.\n" % state)
            f.write("# [동작] 번호 시각 내용 (아래로 갈수록 최근)\n"); f.write("\n".join(rows(1, self.NA + 1)) + "\n\n")
            f.write("# [이벤트] 번호 시각 이벤트번호 객체 (아래로 갈수록 최근 = 크래시 직전)\n"); f.write("\n".join(rows(self.NA + 1, self.NA + self.NE + 1)) + "\n")


_TRACE = [None]


def trace(text):  # 동작 기록 남기기 (기록기가 없으면 아무것도 안 함)
    t = _TRACE[0]
    if t is not None: t.add(text)


def sys_stats():  # 핸들·메모리 상태: 오래 쓰면 쌓이는(누수) 문제를 찾기 위함
    try:
        u = ctypes.windll.user32; k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = ctypes.c_void_p; u.GetGuiResources.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        hh = k.GetCurrentProcess()
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("pf", ctypes.c_ulong), ("peak", ctypes.c_size_t), ("ws", ctypes.c_size_t), ("a", ctypes.c_size_t), ("b", ctypes.c_size_t),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("pm", ctypes.c_size_t), ("pk", ctypes.c_size_t)]
        pm = PMC(); pm.cb = ctypes.sizeof(pm); ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
        ctypes.windll.psapi.GetProcessMemoryInfo(hh, ctypes.byref(pm), pm.cb)
        return "gdi=%d user=%d mem=%dMB priv=%dMB thr=%d" % (u.GetGuiResources(hh, 0), u.GetGuiResources(hh, 1), pm.ws // 1048576, pm.pm // 1048576, threading.active_count())
    except Exception: return "stats?"


def cursor_pos():
    if not WIN:
        return None
    class PT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
    p = PT(); ctypes.windll.user32.GetCursorPos(ctypes.byref(p)); return p.x, p.y

def pressed(vk):  # 1=좌클릭, 2=우클릭
    return bool(WIN and ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)

HK_DEF = [("mode", "그리기 ↔ 마우스", 0x77), ("undo", "되돌리기", 0x76), ("redo", "다시 하기", 0x75), ("off", "판서 완전 끄기", 0x78),
          ("full", "전체 화면 캡처", 0x79), ("pause", "녹화 일시정지 / 계속", 0x7A)]
HK = {k: v for k, _, v in HK_DEF}  # 동작 -> 가상키 코드 (F1=0x70 ... F12=0x7B)
def hk(a): return "F%d" % (HK[a] - 0x6F)

RUN_KEY, APP_NAME = r"Software\Microsoft\Windows\CurrentVersion\Run", "BV_PANSEO"
def autorun_get():
    if not WIN: return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k: winreg.QueryValueEx(k, APP_NAME); return True
    except Exception: return False
def autorun_set(on):  # 윈도우 시작 시 자동 실행 등록/해제
    if not WIN: return
    import winreg
    exe = sys.executable
    if exe.lower().endswith("python.exe"): exe = exe[:-10] + "pythonw.exe"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on: winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, f'"{exe}" "{os.path.abspath(__file__)}"')
        else:
            try: winreg.DeleteValue(k, APP_NAME)
            except FileNotFoundError: pass

EXCL, _REG = True, []  # EXCL=True 이면 프로그램 창이 캡처/녹화에서 빠짐 (항상 켬: 녹화에 아무 창도 안 찍힘)

_CUR = {}
CUR_COL = None  # None = 선택한 펜 색을 따라감, 아니면 고정 색
CUR_SIZE = {"pen": 32, "marker": 32}  # 연필·형광펜 커서 크기(픽셀) - 설정창에서 따로 조절
def tool_cursor(kind, color):  # 연필·형광펜 모양 커서 (뾰족한 끝이 실제로 그려지는 점, 끝에 작은 점 표시)
    tipc = QColor(CUR_COL) if CUR_COL else QColor(color)  # 설정의 '커서 색'은 끝(심)만 고정, 몸통은 고른 색을 바로 따라감
    SZ = CUR_SIZE.get(kind, 32); key = (kind, color.name(), tipc.name(), SZ)
    if key in _CUR: return _CUR[key]
    S = SZ; k = S / 32.0; pm = QPixmap(S, S); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.scale(0.95 * k, 0.95 * k); p.translate(2.5, -2)  # 차트 위에서 가리지 않게 작게
    col = QColor(color); col.setAlpha(255)
    def poly(pts, fill, line=QColor(30, 30, 30)):
        p.setPen(QPen(line, 1.3)); p.setBrush(fill); p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
    BODY = [(11.2, 16.6), (15.4, 20.8), (28.1, 8.1), (23.9, 3.9)]; CAP = [(23.9, 3.9), (26.5, 1.3), (30.7, 5.5), (28.1, 8.1)]
    CONE = [(2, 30), (11.2, 16.6), (15.4, 20.8)]  # 길고 가는 원뿔 = 바늘처럼 뾰족한 끝
    if kind == "marker":  # 형광펜
        poly(BODY, col); poly(CAP, QColor(90, 90, 90))  # 몸통이 고른 색
        poly(CONE, tipc)
    else:  # 연필
        poly(BODY, col); poly(CAP, QColor(240, 130, 130))  # 몸통이 고른 색
        poly(CONE, QColor(235, 200, 150))
        poly([(2, 30), (4.3, 26.65), (5.35, 27.7)], tipc, tipc)  # 심(선택한 색)
    p.end()
    pm = QPixmap.fromImage(pm.toImage().mirrored(False, True))  # 일반 마우스 커서처럼 끝이 왼쪽 위, 몸통이 오른쪽 아래
    c = QCursor(pm, max(1, round(4 * k)), max(1, round(4 * k))); _CUR[key] = c; return c

def force_top(w):  # 다른 프로그램(전체화면·최상단 창) 위에서도 보이게 최상단으로 다시 올림
    if WIN:
        try: ctypes.windll.user32.SetWindowPos(int(w.winId()), -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0040)  # NOSIZE|NOMOVE|NOACTIVATE|SHOWWINDOW
        except Exception: pass

def restack(ws):  # 창들을 아래→위 순서로 한꺼번에(한 번에 적용) 쌓음: 하나씩 올릴 때 생기는 중간 상태(다른 창이 잠깐 위로 올라옴)가 화면에 보이지 않아 깜빡이지 않음
    ws = [w for w in ws if w is not None and w.isVisible()]
    if not ws: return
    if WIN:
        try:
            u = ctypes.windll.user32; vp = ctypes.c_void_p
            u.BeginDeferWindowPos.restype = vp; u.BeginDeferWindowPos.argtypes = [ctypes.c_int]
            u.DeferWindowPos.restype = vp; u.DeferWindowPos.argtypes = [vp, vp, vp, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            u.EndDeferWindowPos.argtypes = [vp]
            h = u.BeginDeferWindowPos(len(ws))
            for w in ws:
                h = u.DeferWindowPos(h, int(w.winId()), 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)  # HWND_TOP, NOSIZE|NOMOVE|NOACTIVATE
                if not h: raise OSError
            u.EndDeferWindowPos(h); return
        except Exception: pass
    for w in ws: w.raise_()

def set_affinity(w):
    if WIN:
        try: ctypes.windll.user32.SetWindowDisplayAffinity(int(w.winId()), 0x11 if EXCL else 0)
        except Exception: pass

def hide_from_capture(w):  # 설정에 따라 이 창을 캡처/녹화에서 뺌 (기본은 포함)
    if w not in _REG: _REG.append(w)
    set_affinity(w)

def apply_exclude(on):
    global EXCL; EXCL = on
    for w in list(_REG):
        try: set_affinity(w)
        except Exception:
            try: _REG.remove(w)
            except ValueError: pass
    try:  # 등록 안 된 창(안내창·녹화막대·편집 막대 등)도 지금 바로 반영 (영역 테두리는 제외)
        for w in QApplication.topLevelWidgets():
            if w.isWindow() and w.isVisible() and w.testAttribute(Qt.WA_WState_Created) and w.__class__.__name__ not in ("Frame", "Overlay", "ClickFlash", "PointerFx") and w not in _REG:
                try: set_affinity(w)
                except Exception: pass
    except Exception: pass


AUMID = "BV_korea.BV_PANSEO"
_SINGLE = None  # 중복 실행 방지용 (프로그램이 끝날 때까지 붙잡고 있음)
def taskbar_identity(w=None):  # 작업표시줄/Alt+Tab 에 "Python" 대신 BV_PANSEO 이름·아이콘으로 보이게 함 (프로그램 ID + 창별 표시 이름). 실패해도 프로그램에는 영향 없음
    if not WIN: return
    try:
        if w is None: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(AUMID); return
        if getattr(w, "_ident", False): return
        w._ident = True
        from ctypes import wintypes, byref, c_void_p, POINTER, Structure, Union, c_ushort, c_ulong, c_wchar_p, WINFUNCTYPE, HRESULT
        class GUID(Structure): _fields_ = [("a", wintypes.DWORD), ("b", c_ushort), ("c", c_ushort), ("d", ctypes.c_ubyte * 8)]
        class PKEY(Structure): _fields_ = [("fmt", GUID), ("pid", wintypes.DWORD)]
        class PV(Structure): _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort), ("p", c_void_p), ("p2", c_void_p)]
        def guid(a, b, c, d): g = GUID(); g.a, g.b, g.c = a, b, c; g.d[:] = d; return g
        IPS = guid(0x886D8EEB, 0x8CF2, 0x4446, (0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99))
        FMT = guid(0x9F4C2855, 0x9F79, 0x4B39, (0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3))
        ps = c_void_p()
        sh = ctypes.windll.shell32.SHGetPropertyStoreForWindow; sh.argtypes = [wintypes.HWND, POINTER(GUID), POINTER(c_void_p)]
        if sh(int(w.winId()), byref(IPS), byref(ps)) != 0 or not ps: return
        vt = ctypes.cast(ctypes.cast(ps, POINTER(c_void_p))[0], POINTER(c_void_p))
        SetValue = WINFUNCTYPE(ctypes.c_long, c_void_p, POINTER(PKEY), POINTER(PV))(vt[6]); Commit = WINFUNCTYPE(ctypes.c_long, c_void_p)(vt[7]); Release = WINFUNCTYPE(ctypes.c_ulong, c_void_p)(vt[2])
        exe = sys.executable
        if exe.lower().endswith("python.exe"): exe = exe[:-10] + "pythonw.exe"
        me = os.path.abspath(__file__); ico = os.path.join(os.path.dirname(me), "BV_PANSEO.ico"); keep = []
        def put(pid, text):
            buf = ctypes.create_unicode_buffer(text); keep.append(buf)
            k = PKEY(); k.fmt = FMT; k.pid = pid; v = PV(); v.vt = 31; v.p = ctypes.cast(buf, c_void_p).value
            SetValue(ps, byref(k), byref(v))
        put(5, AUMID); put(2, '"%s" "%s"' % (exe, me)); put(4, "BV_PANSEO")
        if os.path.exists(ico): put(3, ico + ",0")
        Commit(ps); Release(ps)
    except Exception: pass


def tag_shortcuts():  # 시작 메뉴/바탕화면 바로가기에 같은 프로그램 ID 를 새겨 둠 -> 작업표시줄이 바로가기 이름(BV_PANSEO)과 아이콘을 써서 "Python" 대신 표시. 실패해도 영향 없음
    if not WIN: return
    try:
        from ctypes import wintypes, byref, c_void_p, POINTER, Structure, c_ushort, WINFUNCTYPE
        class GUID(Structure): _fields_ = [("a", wintypes.DWORD), ("b", c_ushort), ("c", c_ushort), ("d", ctypes.c_ubyte * 8)]
        class PKEY(Structure): _fields_ = [("fmt", GUID), ("pid", wintypes.DWORD)]
        class PV(Structure): _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort), ("p", c_void_p), ("p2", c_void_p)]
        def guid(a, b, c, d): g = GUID(); g.a, g.b, g.c = a, b, c; g.d[:] = d; return g
        C0 = (0xC0, 0, 0, 0, 0, 0, 0, 0x46)
        CLSID_SL = guid(0x21401, 0, 0, C0); IID_SL = guid(0x214F9, 0, 0, C0); IID_PF = guid(0x10B, 0, 0, C0)
        IID_PS = guid(0x886D8EEB, 0x8CF2, 0x4446, (0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99))
        FMT = guid(0x9F4C2855, 0x9F79, 0x4B39, (0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3))
        paths = [os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "BV_PANSEO.lnk"),
                 os.path.join(os.path.expanduser("~"), "Desktop", "BV_PANSEO.lnk"), os.path.join(os.environ.get("OneDrive", "") or "?", "Desktop", "BV_PANSEO.lnk")]
        def fn(obj, i, *types):
            vt = ctypes.cast(ctypes.cast(obj, POINTER(c_void_p))[0], POINTER(c_void_p)); return WINFUNCTYPE(ctypes.c_long, c_void_p, *types)(vt[i])
        ole = ctypes.windll.ole32; ole.CoCreateInstance.argtypes = [POINTER(GUID), c_void_p, wintypes.DWORD, POINTER(GUID), POINTER(c_void_p)]
        for lnk in paths:
            if not os.path.exists(lnk): continue
            sl = c_void_p()
            if ole.CoCreateInstance(byref(CLSID_SL), None, 1, byref(IID_SL), byref(sl)) != 0: continue
            pf, ps = c_void_p(), c_void_p()
            try:
                fn(sl, 0, POINTER(GUID), POINTER(c_void_p))(sl, byref(IID_PF), byref(pf)); fn(sl, 0, POINTER(GUID), POINTER(c_void_p))(sl, byref(IID_PS), byref(ps))
                if not pf or not ps: continue
                if fn(pf, 5, wintypes.LPCWSTR, wintypes.DWORD)(pf, lnk, 2) != 0: continue  # 읽기/쓰기로 열기
                buf = ctypes.create_unicode_buffer(AUMID); k = PKEY(); k.fmt = FMT; k.pid = 5; v = PV(); v.vt = 31; v.p = ctypes.cast(buf, c_void_p).value
                if fn(ps, 6, POINTER(PKEY), POINTER(PV))(ps, byref(k), byref(v)) == 0 and fn(ps, 7)(ps) == 0:
                    fn(pf, 6, wintypes.LPCWSTR, wintypes.BOOL)(pf, None, True)  # 같은 파일에 저장
            finally:
                for o in (ps, pf, sl):
                    if o: fn(o, 2)(o)
    except Exception: pass


SHOW_TIPS = False  # 마우스를 올렸을 때 뜨는 설명 팝업(이름표·툴팁) 전체 끄기 (다시 보이려면 True)

class NoCapture(QObject):  # 우리 프로그램의 모든 창(메뉴·목록·대화상자·알림 포함)이 뜰 때 캡처/녹화에서 제외. 판서 그림(Overlay)만 예외로 찍힘
    def eventFilter(self, obj, ev):
        if not SHOW_TIPS and ev.type() == QEvent.ToolTip: return True  # 기본 툴팁 팝업은 어디서든 막음
        t = _TRACE[0]
        if t is not None:
            try:
                et = ev.type().value
                if et != 1: t.ev("%d %s" % (et, type(obj).__name__))  # 1 = 타이머 이벤트는 너무 잦아 제외
            except Exception: pass
        if WIN and ev.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow() and not isinstance(obj, (Overlay, ClickFlash, PointerFx)):  # 클릭 점멸·포인터 강조는 화면·녹화·OBS 에 항상 보여야 하는 효과
            try: ctypes.windll.user32.SetWindowDisplayAffinity(int(obj.winId()), 0x11 if (EXCL or isinstance(obj, Frame)) else 0)  # 스텔스 OFF 면 프로그램 모든 창이 보임 (영역 테두리만 항상 제외)
            except Exception: pass
            taskbar_identity(obj)
        return False


class HoverTips(QObject):  # 버튼에 마우스를 올리면 이름표 표시 (다른 프로그램이 활성화돼 있어도 뜸)
    def __init__(self):
        super().__init__()
        self.lab = QLabel()
        self.lab.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                                | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.lab.setAttribute(Qt.WA_ShowWithoutActivating)
        self.lab.setStyleSheet("background:#0d1117;color:white;border:1px solid #6b7690;padding:4px 9px;font-size:13px")

    def attach(self, root):
        for b in root.findChildren(QPushButton):
            t = b.toolTip()
            if t: b.setProperty("tip", t); b.setToolTip("")  # 기본 툴팁 대신 이쪽을 사용
            b.installEventFilter(self)

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Enter and obj.property("tip") and SHOW_TIPS:
            if obj is not getattr(self, "pressed", None): self.show_for(obj)  # 방금 누른 버튼은 창이 다시 올라와 Enter 가 또 와도 안 띄움 (깜박임 방지)
        elif t == QEvent.MouseButtonPress: self.pressed = obj; self.lab.hide()
        elif t == QEvent.Leave:
            if obj is getattr(self, "pressed", None): self.pressed = None
            self.lab.hide()
        elif t == QEvent.Hide: self.lab.hide()
        return False

    def show_for(self, b):
        self.lab.setText(b.property("tip")); self.lab.adjustSize()
        tl = b.mapToGlobal(b.rect().topLeft()); scr = QApplication.screenAt(tl) or QApplication.primaryScreen()
        g = scr.geometry(); x = min(tl.x(), g.right() - self.lab.width() - 4); y = tl.y() + b.height() + 6
        if y + self.lab.height() > g.bottom(): y = tl.y() - self.lab.height() - 6  # 아래 공간이 없으면 위로
        self.lab.move(max(g.x(), x), y); self.lab.show(); self.lab.raise_()
        if WIN:  # 설명창은 설정과 상관없이 항상 녹화/캡처에서 뺌 (영상에 검은 상자로 나왔다 사라지지 않게)
            try: ctypes.windll.user32.SetWindowDisplayAffinity(int(self.lab.winId()), 0x11 if EXCL else 0)
            except Exception: pass


_HV = None
def hover():
    global _HV
    if _HV is None: _HV = HoverTips()
    return _HV


def display_label(sc, i):  # (해상도, "디스플레이 N") - 윈도우 디스플레이 번호를 이름에서 읽음
    g, d = sc.geometry(), sc.devicePixelRatio()
    m = re.search(r"DISPLAY(\d+)", sc.name() or "", re.I)
    return f"{round(g.width() * d)}x{round(g.height() * d)}", f"디스플레이 {m.group(1) if m else i + 1}"


def icon(kind, col="#e8ecf4", size=18, body=None):  # body: 연필·형광펜 몸통만 이 색으로 칠함 (머리·끝은 그대로)  # 글꼴에 상관없이 똑같이 보이는 아이콘
    dpr = 2.0; pm = QPixmap(int(size * dpr), int(size * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); c = QColor(col)
    p.setPen(QPen(c, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(Qt.NoBrush)
    P = lambda x, y: QPointF(x, y); ln = lambda a, b, c2, d: p.drawLine(P(a, b), P(c2, d))
    poly = lambda pts: QPolygonF([P(x, y) for x, y in pts])
    k = kind
    if k == "menu": [ln(3, y, 15, y) for y in (4.5, 9, 13.5)]
    elif k == "pin": p.setPen(QPen(QColor("#5aa2ff"), 1.6)); p.setBrush(QColor("#5aa2ff")); p.drawEllipse(P(9, 6), 3.2, 3.2); ln(9, 9.5, 9, 16)
    elif k == "region": p.setPen(QPen(c, 1.5, Qt.DashLine)); p.drawRect(QRectF(3, 4, 12, 10))
    elif k == "rec": p.setPen(Qt.NoPen); p.setBrush(QColor("#ff3b3b")); p.drawEllipse(P(9, 9), 6, 6)
    elif k == "camera":
        p.drawRoundedRect(QRectF(2, 5.5, 14, 9.5), 2, 2); p.drawEllipse(P(9, 10.2), 2.8, 2.8)
        p.drawPolyline(poly([(6, 5.5), (7.2, 3.5), (10.8, 3.5), (12, 5.5)]))
    elif k == "pen":
        if body is not None:  # 머리(뾰족한 끝) · 몸통 · 끝 3단계 중 몸통만 칠함
            p.save(); p.setPen(Qt.NoPen); p.setBrush(QColor(body)); p.drawPolygon(poly([(3.8, 11.3), (10.8, 4.5), (13.5, 7.2), (6.7, 14.2)])); p.restore()
        p.drawPolygon(poly([(3, 15), (3.8, 11.3), (12, 3.2), (14.8, 6), (6.7, 14.2)])); ln(10.8, 4.5, 13.5, 7.2)
        if body is not None: ln(3.8, 11.3, 6.7, 14.2)  # 머리와 몸통의 경계선
    elif k == "marker":
        p.setPen(QPen(QColor(body) if body is not None else c, 4.5, Qt.SolidLine, Qt.FlatCap)); ln(5.5, 12.5, 12, 6); p.setPen(QPen(c, 1.5, Qt.SolidLine, Qt.RoundCap)); ln(3, 15.5, 8, 15.5)
    elif k == "line": ln(4, 14, 14, 4)
    elif k == "arrow": ln(4, 14, 14, 4); ln(14, 4, 14, 9.5); ln(14, 4, 8.5, 4)
    elif k == "speaker":
        p.drawPolygon(poly([(2.5, 7), (5.8, 7), (9.5, 4), (9.5, 14), (5.8, 11), (2.5, 11)])); p.drawArc(QRectF(8.5, 6, 4, 6), -60 * 16, 120 * 16); p.drawArc(QRectF(9.5, 3.8, 6.5, 10.4), -60 * 16, 120 * 16)
    elif k == "mic":
        p.drawRoundedRect(QRectF(6.5, 2, 5, 8.5), 2.5, 2.5); p.drawArc(QRectF(4.2, 5.2, 9.6, 8), 180 * 16, 180 * 16); ln(9, 13.2, 9, 16); ln(6.5, 16, 11.5, 16)
    elif k == "pause": p.setPen(Qt.NoPen); p.setBrush(c); p.drawRect(QRectF(4.5, 3.5, 3.4, 11)); p.drawRect(QRectF(10.1, 3.5, 3.4, 11))
    elif k == "dash": ln(3.5, 14.5, 6, 12); ln(7.8, 10.2, 10.2, 7.8); ln(12, 6, 14.5, 3.5)
    elif k == "darrow":
        ln(4.5, 13.5, 13.5, 4.5); ln(13.5, 4.5, 13.5, 9.5); ln(13.5, 4.5, 8.5, 4.5); ln(4.5, 13.5, 4.5, 8.5); ln(4.5, 13.5, 9.5, 13.5)
    elif k == "rect": p.drawRect(QRectF(3.5, 4.5, 11, 9))
    elif k == "circle": p.drawEllipse(P(9, 9), 6, 6)
    elif k == "frect": p.setBrush(QColor(c.red(), c.green(), c.blue(), 110)); p.drawRect(QRectF(3.5, 4.5, 11, 9))
    elif k == "fcircle": p.setBrush(QColor(c.red(), c.green(), c.blue(), 110)); p.drawEllipse(P(9, 9), 6, 6)
    elif k == "retake": p.drawArc(QRectF(3.5, 3.5, 11, 11), 40 * 16, 280 * 16); p.setBrush(c); p.drawPolygon(poly([(12.6, 1.8), (15.6, 5.6), (10.6, 5.8)]))
    elif k == "fullsel": [ln(*q) for q in ((3, 3, 3, 6.5), (3, 3, 6.5, 3), (15, 3, 11.5, 3), (15, 3, 15, 6.5), (3, 15, 3, 11.5), (3, 15, 6.5, 15), (15, 15, 11.5, 15), (15, 15, 15, 11.5))]
    elif k == "stamp":
        p.drawEllipse(P(9, 9), 6.5, 6.5); f = QFont("Arial"); f.setPixelSize(9); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(0, 0, 18, 18.5), Qt.AlignCenter, "1")
    elif k == "text": ln(4, 4.5, 14, 4.5); ln(9, 4.5, 9, 14.5); ln(7.3, 14.5, 10.7, 14.5)
    elif k == "eraser": p.drawPolygon(poly([(3, 10.5), (9, 4), (15, 8), (10.5, 14.5), (7, 14.5)])); ln(6.5, 7.8, 11.5, 12)
    elif k == "trash":
        ln(3.5, 5, 14.5, 5); ln(7, 5, 7, 3.2); ln(7, 3.2, 11, 3.2); ln(11, 3.2, 11, 5)
        p.drawPolygon(poly([(5, 5.5), (5.8, 15), (12.2, 15), (13, 5.5)])); ln(7.6, 8, 7.8, 12.5); ln(10.4, 8, 10.2, 12.5)
    elif k == "mosaic":
        p.setPen(Qt.NoPen); p.setBrush(c)
        for r in range(4):
            for q in range(4):
                if (r + q) % 2 == 0: p.drawRect(QRectF(3 + q * 3, 3 + r * 3, 3, 3))
    elif k == "thick": p.setPen(QPen(c, 3, Qt.SolidLine, Qt.FlatCap)); ln(3, 9, 15, 9)
    elif k == "board": p.drawRoundedRect(QRectF(2.5, 3.5, 13, 8.5), 1.5, 1.5); ln(9, 12, 9, 14.5); ln(6, 15, 12, 15)
    elif k == "move":  # 캡처 편집의 선택/이동: 네 방향 화살표 (녹화의 마우스 돌아가기 ↖ 와 구별)
        ln(9, 3, 9, 15); ln(3, 9, 15, 9)
        p.drawPolyline(poly([(7.2, 4.8), (9, 2.8), (10.8, 4.8)])); p.drawPolyline(poly([(7.2, 13.2), (9, 15.2), (10.8, 13.2)]))
        p.drawPolyline(poly([(4.8, 7.2), (2.8, 9), (4.8, 10.8)])); p.drawPolyline(poly([(13.2, 7.2), (15.2, 9), (13.2, 10.8)]))
    elif k == "mouse":  # 마우스로 돌아가기(녹화 막대): 화살표 끝에 클릭 동그라미 두 겹
        p.setPen(QPen(c, 1.1)); p.drawEllipse(P(5.6, 5.6), 2.4, 2.4); p.drawEllipse(P(5.6, 5.6), 5.0, 5.0)
        p.setPen(Qt.NoPen); p.setBrush(c); p.drawPolygon(poly([(5.6, 5.6), (5.6, 15.2), (8.2, 12.9), (10, 16.4), (11.7, 15.6), (9.9, 12.2), (13.3, 12)]))
    elif k == "select": p.setPen(Qt.NoPen); p.setBrush(c); p.drawPolygon(poly([(5, 3), (5, 14.5), (8.2, 11.7), (10.4, 16), (12.3, 15.1), (10.2, 10.8), (14.2, 10.5)]))
    elif k == "rows1": p.drawRoundedRect(QRectF(2.5, 6.5, 13, 5), 1.5, 1.5)
    elif k == "rows2": p.drawRoundedRect(QRectF(2.5, 3, 13, 4.6), 1.5, 1.5); p.drawRoundedRect(QRectF(2.5, 10.4, 13, 4.6), 1.5, 1.5)
    elif k == "pointer": p.drawEllipse(P(9, 9), 6.5, 6.5); p.setPen(Qt.NoPen); p.setBrush(c); p.drawEllipse(P(9, 9), 2.2, 2.2)
    elif k == "laser": p.setPen(Qt.NoPen); p.setBrush(QColor(255, 60, 60, 80)); p.drawEllipse(P(9, 9), 7, 7); p.setBrush(QColor("#ff3b3b")); p.drawEllipse(P(9, 9), 3.6, 3.6)
    elif k == "flash":
        for a in range(0, 360, 45):
            import math as _m; ca, sa = _m.cos(_m.radians(a)), _m.sin(_m.radians(a)); ln(9 + 3.5 * ca, 9 + 3.5 * sa, 9 + 7.5 * ca, 9 + 7.5 * sa)
        p.setPen(Qt.NoPen); p.setBrush(c); p.drawEllipse(P(9, 9), 1.8, 1.8)
    elif k == "spot":
        p.drawEllipse(P(9, 9), 3.8, 3.8); ln(9, 1.8, 9, 3.8); ln(9, 14.2, 9, 16.2); ln(1.8, 9, 3.8, 9); ln(14.2, 9, 16.2, 9)
    elif k in ("undo", "redo"):
        if k == "redo": p.translate(18, 0); p.scale(-1, 1)
        path = QPainterPath(P(14, 13.5)); path.cubicTo(P(14.5, 6.5), P(7, 5), P(5.5, 8.6)); p.drawPath(path)
        p.setBrush(c); p.drawPolygon(poly([(3.2, 8.4), (7.4, 5.4), (7.6, 10.6)]))
    elif k == "save":
        p.drawRoundedRect(QRectF(3, 3, 12, 12), 1.5, 1.5); p.drawRect(QRectF(6, 3, 5.5, 4)); p.drawRect(QRectF(5.5, 10, 7, 5))
    elif k == "copy": p.drawRoundedRect(QRectF(6, 6, 9, 9), 1.5, 1.5); p.drawPolyline(poly([(3.5, 11), (3.5, 3.5), (11, 3.5)]))
    elif k == "minus": ln(4, 9, 14, 9)
    elif k == "timer": p.drawEllipse(P(9, 10), 5.6, 5.6); ln(9, 10, 9, 6.8); ln(9, 10, 11.4, 11.4); ln(7.4, 2.8, 10.6, 2.8)
    elif k == "close": ln(4.5, 4.5, 13.5, 13.5); ln(13.5, 4.5, 4.5, 13.5)
    elif k == "xclose":  # 굵고 또렷한 X (두 선을 한 번에 그려 가운데에 점이 생기지 않게)
        p.setPen(QPen(c, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); path = QPainterPath(); path.moveTo(4, 4); path.lineTo(14, 14); path.moveTo(14, 4); path.lineTo(4, 14); p.drawPath(path)
    elif k == "tri_l": p.setPen(Qt.NoPen); p.setBrush(c); p.drawPolygon(poly([(11.5, 4.5), (5.5, 9), (11.5, 13.5)]))
    elif k == "tri_d": p.setPen(Qt.NoPen); p.setBrush(c); p.drawPolygon(poly([(4.5, 6.5), (13.5, 6.5), (9, 12.5)]))
    elif k == "tri_r": p.setPen(Qt.NoPen); p.setBrush(c); p.drawPolygon(poly([(6.5, 4.5), (12.5, 9), (6.5, 13.5)]))
    p.end(); return QIcon(pm)


GLYPHS = {"≡": ("menu", ""), "—": ("minus", ""), "✕": ("close", ""), "📷": ("camera", ""), "✏": ("pen", ""), "▭ 영역": ("region", "영역"),
          "● REC": ("rec", "REC"), "↖": ("select", ""), "⊙": ("move", ""), "▬": ("marker", ""), "╱": ("line", ""), "┄": ("dash", ""), "↔": ("darrow", ""), "➚": ("arrow", ""), "↗": ("arrow", ""),
          "□": ("rect", ""), "○": ("circle", ""), "▣": ("frect", ""), "◉": ("fcircle", ""), "↻": ("retake", ""), "⛶": ("fullsel", ""), "①": ("stamp", ""), "T": ("text", ""), "⌫": ("eraser", ""), "🗑": ("trash", ""),
          "▦": ("mosaic", ""), "🖵": ("board", ""), "🔴": ("laser", ""), "🔦": ("spot", ""), "💾": ("save", ""), "📋": ("copy", ""),
          "↶": ("undo", ""), "↷": ("redo", ""), "◀": ("tri_l", ""), "▶": ("tri_r", "")}

def tint_tools(btns, pen_col, marker_col):  # 연필·형광펜 아이콘의 몸통을 지금 고른 색으로
    for k, c in (("pen", pen_col), ("marker", marker_col)):
        b = btns.get(k) if hasattr(btns, "get") else None
        if b is not None:
            try: b.setIcon(icon(k, body=c))
            except Exception: pass


def glyph_icon(btn, txt):  # 글자 대신 그린 아이콘을 붙임
    if txt in GLYPHS:
        kind, t = GLYPHS[txt]; btn.setIcon(icon(kind)); btn.setText(t); btn.setIconSize(QSize(18, 18))


BAR_CSS = ("QWidget{color:#e8ecf4;font-size:13px}#bar{background:#1b2130;border:1px solid #3a4562;border-radius:8px}"
           "QPushButton{background:transparent;border:0;border-radius:5px;padding:3px 6px}"
           "QPushButton:hover{background:rgba(255,255,255,0.20)}QPushButton:checked{background:#3b82f6}QFrame{color:rgba(255,255,255,0.35)}")


def grad_brush(r):  # 막대·기능창 배경: 보라 -> 분홍 그라데이션 (가로로 긴 창은 왼쪽->오른쪽, 세로로 긴 창은 위->아래)
    r = QRectF(r); g = QLinearGradient(r.topLeft(), r.topRight() if r.width() >= r.height() else r.bottomLeft())
    g.setColorAt(0, QColor("#5a3cb0")); g.setColorAt(0.5, QColor("#c0408c")); g.setColorAt(1, QColor("#5a3cb0")); return QBrush(g)


class BarBase(QWidget):  # 둥근 모서리의 막대 (배경을 직접 그림)
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(grad_brush(self.rect())); p.setPen(QPen(QColor(222, 196, 255, 190), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)


def style_bar(w):  # 둥근 모서리의 어두운 막대 스타일
    w.setObjectName("bar"); w.setAttribute(Qt.WA_TranslucentBackground); w.setAttribute(Qt.WA_StyledBackground, True)
    w.setStyleSheet(BAR_CSS)


class Effects:  # 포인트 효과
    def __init__(self):
        self.circle, self.click, self.arrow, self.size, self.live = False, False, True, 30, False  # 원/파문은 판서 도구의 포인터·점멸 버튼으로
        self.cc, self.kc = (255, 230, 0), (255, 64, 64)  # 포인터 원 색 / 클릭 색 (RGB)
        self.ripples, self.prev = [], (False, False)

    def apply(self, img, left, top):
        pos = cursor_pos()
        if not pos:
            return
        x, y = pos[0] - left, pos[1] - top
        h, w = img.shape[:2]
        now = time.time()
        l, r = pressed(1), pressed(2)
        if self.click and not self.live:
            if l and not self.prev[0]: self.ripples.append((now, x, y, self.kc[::-1]))
            if r and not self.prev[1]: self.ripples.append((now, x, y, (255, 128, 0)))
        self.prev = (l, r)
        self.ripples = [q for q in self.ripples if now - q[0] < 0.5]
        s = self.size
        if self.circle and not self.live and 0 <= x < w and 0 <= y < h:  # 커서 강조 원 (좌클릭 중엔 빨강)
            x0, y0, x1, y1 = max(0, x - s), max(0, y - s), min(w, x + s + 1), min(h, y + s + 1)
            roi = img[y0:y1, x0:x1]; ov = roi.copy()
            cv2.circle(ov, (x - x0, y - y0), s, self.kc[::-1] if l else self.cc[::-1], -1, cv2.LINE_AA)
            cv2.addWeighted(ov, 0.4, roi, 0.6, 0, roi)
        for t, rx, ry, col in self.ripples:  # 클릭 파문
            k = (now - t) / 0.5
            cv2.circle(img, (rx, ry), int(10 + s * 1.5 * k), col, max(1, int(5 * (1 - k))), cv2.LINE_AA)
        if self.arrow and 0 <= x < w and 0 <= y < h:  # 화면 캡처에는 커서가 안 찍혀서 직접 그림
            pts = np.array([[x, y], [x, y + 20], [x + 5, y + 16], [x + 9, y + 24],
                            [x + 12, y + 22], [x + 8, y + 15], [x + 14, y + 15]], np.int32)
            cv2.fillPoly(img, [pts], (255, 255, 255), cv2.LINE_AA)
            cv2.polylines(img, [pts], True, (0, 0, 0), 1, cv2.LINE_AA)


class Recorder(threading.Thread):
    def __init__(self, reg, fps, fx, path, scale=1.0, pause_ev=None, cam=False, cam_pos=3):
        super().__init__(daemon=True)
        self.reg, self.fps, self.fx, self.path, self.scale = reg, fps, fx, path, scale
        self.stop_ev, self.pause_ev, self.cam, self.cam_err = threading.Event(), pause_ev, cam, None
        self.cam_pos = cam_pos  # 웹캠 위치: 0 왼쪽 위 / 1 오른쪽 위 / 2 왼쪽 아래 / 3 오른쪽 아래

    def paste_cam(self, out, cap):  # 웹캠 화면을 설정한 구석에 작게 겹침
        ok, fr = cap.read()
        if ok:
            h, w = out.shape[:2]; cw = max(80, int(w * 0.22)); ch = int(fr.shape[0] * cw / fr.shape[1])
            if ch < h - 24 and cw < w - 24:
                p = self.cam_pos
                x0 = 12 if p in (0, 2) else w - cw - 12; y0 = 12 if p in (0, 1) else h - ch - 12
                out[y0:y0 + ch, x0:x0 + cw] = cv2.resize(fr, (cw, ch), interpolation=cv2.INTER_AREA)
                cv2.rectangle(out, (x0, y0), (x0 + cw, y0 + ch), (255, 255, 255), 2)
        return out

    def run(self):
        self.err, self.frames = None, 0
        trace("rec thread start reg=%s fps=%s scale=%s cam=%s" % (self.reg, self.fps, self.scale, self.cam))
        try:
            m = self.reg; vw = None
            self.size = (max(2, int(m["width"] * self.scale) // 2 * 2), max(2, int(m["height"] * self.scale) // 2 * 2))
            for cc in ("mp4v", "avc1", "H264", "MJPG"):  # 되는 코덱을 차례로 시도
                w = cv2.VideoWriter(self.path, cv2.VideoWriter_fourcc(*cc), self.fps, self.size)
                if w.isOpened(): vw = w; break
                w.release()
            if vw is None: raise RuntimeError("영상 파일을 만들 수 없습니다 (코덱/경로 문제): " + self.path)
            cap = None
            if self.cam:
                try:
                    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW) if WIN else cv2.VideoCapture(0)
                    if not cap.isOpened(): cap.release(); cap = None; self.cam_err = "웹캠을 열 수 없습니다"
                except Exception as e: cap = None; self.cam_err = str(e)
            with mss.mss() as sct:
                t0, written, last, bad = time.time(), 0, None, 0; lastlog = 0
                while not self.stop_ev.is_set():
                    if self.pause_ev is not None and self.pause_ev.is_set():  # 일시정지: 그동안은 영상에 안 들어감
                        ps = time.time()
                        while self.pause_ev.is_set() and not self.stop_ev.is_set(): time.sleep(0.05)
                        t0 += time.time() - ps; continue
                    try: img = np.ascontiguousarray(np.array(sct.grab(m))[:, :, :3]); bad = 0
                    except Exception:  # 메모리 부족 등으로 한 장 못 찍어도 녹화를 멈추지 않음: 앞 장면을 다시 쓰고 잠시 뒤 재시도 (계속 실패하면 그때 중단)
                        bad += 1
                        if bad > 100 or last is None: raise
                        time.sleep(0.1); img = last.copy()
                    last = img
                    try: self.fx.apply(img, m["left"], m["top"])
                    except Exception: pass
                    target = int((time.time() - t0) * self.fps) + 1  # 느려도 재생 속도 유지
                    out = img if self.scale == 1.0 else cv2.resize(img, self.size, interpolation=cv2.INTER_AREA)
                    if cap is not None:
                        try: out = self.paste_cam(out, cap)
                        except Exception: pass
                    while written < target:
                        vw.write(out); written += 1
                    if written - lastlog >= self.fps * 5: lastlog = written; trace("rec frames=%d bad=%d %s" % (written, bad, sys_stats()))  # 5초마다 상태
                    time.sleep(1 / self.fps / 2)
                self.frames = written
            if cap is not None: cap.release()
            vw.release(); trace("rec thread end frames=%d" % self.frames)
        except Exception as e:
            import traceback; self.err = f"{e}\n{traceback.format_exc()}"; trace("rec thread ERROR %s" % str(e)[:100])


def list_mics():  # 사용할 수 있는 마이크 이름 목록 (같은 이름은 한 번만)
    names = []
    try:
        if QMediaDevices is not None:
            for d in QMediaDevices.audioInputs():
                n = d.description()
                if n and n not in names: names.append(n)
    except Exception: pass
    return names


def cam_ok():  # 웹캠이 있고 열리는지
    try:
        c = cv2.VideoCapture(0, cv2.CAP_DSHOW) if WIN else cv2.VideoCapture(0)
        ok = c.isOpened(); c.release(); return ok
    except Exception: return False


class AudioCap(threading.Thread):  # 소리 녹음: kind="sys"(컴퓨터에서 나는 소리) 또는 "mic"(마이크) -> wav 파일
    def __init__(self, kind, path, pause_ev=None, dev_name=None):
        super().__init__(daemon=True)
        self.kind, self.path, self.stop_ev, self.err, self.ok, self.pause_ev, self.dev_name = kind, path, threading.Event(), None, False, pause_ev, dev_name

    def run(self):
        pa = None; trace("audio thread start kind=%s" % self.kind)
        try:
            pa = pyaudio.PyAudio()
            if self.kind == "sys":  # 기본 스피커의 loopback 장치
                dev = pa.get_device_info_by_index(pa.get_host_api_info_by_type(pyaudio.paWASAPI)["defaultOutputDevice"])
                if not dev.get("isLoopbackDevice"):
                    for lb in pa.get_loopback_device_info_generator():
                        if dev["name"] in lb["name"]: dev = lb; break
                    else: raise RuntimeError("컴퓨터 소리 장치를 찾지 못했습니다")
            else:
                dev = None
                if self.dev_name:  # 설정에서 고른 마이크
                    for i in range(pa.get_device_count()):
                        d = pa.get_device_info_by_index(i)
                        if d.get("maxInputChannels", 0) > 0 and not d.get("isLoopbackDevice") and d["name"] == self.dev_name: dev = d; break
                if dev is None: dev = pa.get_default_input_device_info()
            ch, rate = max(1, int(dev["maxInputChannels"])), int(dev["defaultSampleRate"])
            if self.kind == "mic": ch = min(ch, 2)
            wf = wave.open(self.path, "wb"); wf.setnchannels(ch); wf.setsampwidth(2); wf.setframerate(rate)
            if self.kind == "mic":  # 마이크는 직접 읽어서 저장 (콜백 방식보다 안전)
                stream = pa.open(format=pyaudio.paInt16, channels=ch, rate=rate, input=True, input_device_index=int(dev["index"]), frames_per_buffer=2048)
                try:
                    while not self.stop_ev.is_set():
                        data = stream.read(2048, exception_on_overflow=False)
                        if not (self.pause_ev is not None and self.pause_ev.is_set()): wf.writeframes(data)
                finally:
                    try: stream.stop_stream(); stream.close()
                    except Exception: pass
                    wf.close()
                self.ok = True; return
            # 콜백 없이 직접 읽기: 재생이 시작될 때 외부 스레드 콜백으로 죽는 것을 피함. 읽을 데이터가 있을 때만 읽고, 없으면 무음으로 채움
            stream = pa.open(format=pyaudio.paInt16, channels=ch, rate=rate, input=True, input_device_index=int(dev["index"]), frames_per_buffer=1024)
            n = 0; t0 = time.time()
            try:
                while not self.stop_ev.is_set():
                    if self.pause_ev is not None and self.pause_ev.is_set():
                        try:
                            while stream.get_read_available() > 0: stream.read(stream.get_read_available(), exception_on_overflow=False)
                        except Exception: pass
                        t0 += 0.03; time.sleep(0.03); continue
                    try: av = int(stream.get_read_available())
                    except Exception: av = 0
                    if av > 0:
                        data = stream.read(min(av, 4096), exception_on_overflow=False)
                        wf.writeframes(data); n += len(data) // (ch * 2)
                    else:
                        time.sleep(0.01)
                        lack = int((time.time() - t0) * rate) - n
                        if lack > rate * 0.3: wf.writeframes(b"\x00" * (lack * ch * 2)); n += lack
            finally:
                try: stream.stop_stream(); stream.close()
                except Exception: pass
                wf.close()
            self.ok = True
        except Exception as e:
            self.err = str(e)
        finally:
            if pa is not None:
                try: pa.terminate()
                except Exception: pass


class MicRec:  # 마이크 녹음 (Qt 오디오): 짧은 주기로 읽어 wav 로 저장. 별도 스레드/외부 DLL 없이 메인에서 안전하게 동작
    kind = "mic"

    def __init__(self, name, path, pause_ev=None):
        self.name, self.path, self.pause_ev, self.err, self.ok = name, path, pause_ev, None, False
        self.src = self.io = self.wf = self.t = None; self.buf = b""; self.sf = None; self.bps = 2

    def start(self):
        try:
            if QAudioSource is None: raise RuntimeError("이 컴퓨터에서는 마이크 녹음을 쓸 수 없습니다")
            dev = None
            for d in QMediaDevices.audioInputs():
                if self.name and d.description() == self.name: dev = d; break
            if dev is None: dev = QMediaDevices.defaultAudioInput()
            if dev.isNull(): raise RuntimeError("마이크를 찾지 못했습니다")
            fmt = None
            for sr, ch in ((48000, 2), (48000, 1), (44100, 2), (44100, 1)):  # 원본 그대로 받을 수 있는 가장 좋은 형식
                f = QAudioFormat(); f.setSampleRate(sr); f.setChannelCount(ch); f.setSampleFormat(QAudioFormat.SampleFormat.Int16)
                if dev.isFormatSupported(f): fmt = f; break
            if fmt is None: fmt = dev.preferredFormat()
            ch = max(1, fmt.channelCount()); SF = QAudioFormat.SampleFormat
            self.sf = fmt.sampleFormat(); self.bps = {SF.Int16: 2, SF.Float: 4, SF.Int32: 4, SF.UInt8: 1}.get(self.sf, 2) * ch
            self.wf = wave.open(self.path, "wb"); self.wf.setnchannels(ch); self.wf.setsampwidth(2); self.wf.setframerate(fmt.sampleRate())
            self.src = QAudioSource(dev, fmt); self.io = self.src.start()
            if self.io is None: raise RuntimeError("마이크를 열 수 없습니다")
            self.t = QTimer(); self.t.timeout.connect(self.pump); self.t.start(40)
        except Exception as e:
            self.err = str(e)

    def conv(self, d):  # 16비트가 아니면 16비트로 바꿈
        SF = QAudioFormat.SampleFormat
        if self.sf == SF.Float: return (np.clip(np.frombuffer(d, dtype="<f4"), -1, 1) * 32767).astype("<i2").tobytes()
        if self.sf == SF.Int32: return (np.frombuffer(d, dtype="<i4") >> 16).astype("<i2").tobytes()
        if self.sf == SF.UInt8: return ((np.frombuffer(d, dtype=np.uint8).astype(np.int16) - 128) << 8).astype("<i2").tobytes()
        return d

    def pump(self):
        try:
            self.buf += bytes(self.io.readAll()); n = len(self.buf) // self.bps * self.bps
            d, self.buf = self.buf[:n], self.buf[n:]
            if d and not (self.pause_ev is not None and self.pause_ev.is_set()): self.wf.writeframes(self.conv(d))
        except Exception as e:
            self.err = self.err or str(e)

    def stop(self):
        try:
            if self.t is not None: self.t.stop()
            if self.err is None and self.io is not None: self.pump()
            if self.src is not None: self.src.stop()
        except Exception as e: self.err = self.err or str(e)
        try:
            if self.wf is not None: self.wf.close()
        except Exception: pass
        self.ok = self.err is None


def mux_audio(video, wavs, out, master=True):  # 영상 + 소리 파일들을 하나의 mp4로 (여러 개면 섞음)
    # 무비메이커와 같은 방식: 원본(무손실 wav)을 48kHz 스테레오 고음질로 인코딩하고, 약한 컴프레서 + 음량 맞춤(-16 LUFS, 피크 -1.5dB 제한)으로 작은 소리는 키우고 큰 소리는 터지지 않게 다듬음
    chain = "highpass=f=30,acompressor=threshold=-12dB:ratio=2.2:attack=20:release=220:knee=2.8,loudnorm=I=-16:TP=-1.5:LRA=11" if master else "anull"
    def build(norm):
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", video]
        for w in wavs: cmd += ["-i", w]
        ins = "".join(f"[{i + 1}:a]" for i in range(len(wavs)))
        mix = (f"{ins}amix=inputs={len(wavs)}:duration=longest" + (":normalize=0" if norm else f",volume={len(wavs)}")) if len(wavs) > 1 else f"{ins}anull"
        cmd += ["-filter_complex", f"{mix},{chain}[a]", "-map", "0:v", "-map", "[a]"] + vcodec + ["-ar", "48000", "-ac", "2",
                "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", out]
        return cmd
    flags = 0x08000000 if WIN else 0
    for vcodec in (H264_ARGS, ["-c:v", "copy"]):  # 영상은 어느 플레이어에서나 재생되는 H.264 로 변환 (안 되면 원본 그대로)
        for norm in (True, False):  # 새 ffmpeg는 normalize=0 지원, 옛 버전이면 음량 보정으로 대체
            r = subprocess.run(build(norm), capture_output=True, text=True, creationflags=flags)
            if r.returncode == 0 and os.path.exists(out): return
    raise RuntimeError((r.stderr or "ffmpeg 실패")[-300:])


H264_ARGS = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]


def to_h264(video, out):  # 소리 없는 녹화도 H.264 로 변환 (영상 파일만)
    r = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", video, "-an"] + H264_ARGS + ["-movflags", "+faststart", out],
                       capture_output=True, text=True, creationflags=0x08000000 if WIN else 0)
    if r.returncode != 0 or not os.path.exists(out): raise RuntimeError((r.stderr or "ffmpeg 실패")[-300:])


class Countdown(QWidget):  # 큰 숫자 3-2-1 카운트다운 (녹화 시작 / 지연 캡처). 끝나면 사라진 뒤에 동작함
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.resize(170, 170)
        self.n, self.done, self.t = 0, None, QTimer(self); self.t.timeout.connect(self.tick)

    def run(self, n, center, done):
        self.n, self.done = n, done; self.move(center.x() - 85, center.y() - 85); self.show(); self.raise_(); self.update(); self.t.start(1000)

    def tick(self):
        self.n -= 1
        if self.n > 0: self.update(); return
        self.t.stop(); self.hide(); cb, self.done = self.done, None
        if cb: QTimer.singleShot(200, cb)  # 숫자가 화면에서 완전히 사라진 뒤에 시작

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen); p.setBrush(QColor(20, 26, 42, 215))
        p.drawEllipse(QRectF(self.rect()).adjusted(8, 8, -8, -8)); p.setPen(QColor("white")); f = QFont("Malgun Gothic", 64); f.setBold(True); p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, str(self.n))


class Selector(QWidget):  # 모니터 하나를 덮는 선택 화면 (모니터마다 하나씩 띄움)
    picked = Signal(object, object)  # (QScreen, QRect)

    def __init__(self, screen, geo=None):  # geo: 모니터 여러 개를 한꺼번에 덮을 때의 전체 영역 (이때 scr=None 으로 알림)
        super().__init__()
        self.scr = screen if geo is None else None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        g = geo if geo is not None else screen.geometry()  # 1px 작게: 전체화면으로 인식돼 검게 나오는 것 방지
        self.setGeometry(g.x(), g.y(), g.width() - 1, g.height() - 1)
        self.setWindowOpacity(0.4); self.setCursor(Qt.CrossCursor); self.setMouseTracking(True)
        self.a = self.r = self.hov = self.finder = None
        self.topper = QTimer(self); self.topper.timeout.connect(self.keep_top)  # 영역을 고르는 동안 다른 '항상 위' 창(예: 키움 차트)이 올라와도 계속 맨 위에 둠

    def keep_top(self):
        if not self.isVisible(): return
        if WIN:
            try:
                u = ctypes.windll.user32; u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
                u.SetWindowPos(int(self.winId()), ctypes.c_void_p(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010); return  # HWND_TOPMOST, NOSIZE|NOMOVE|NOACTIVATE
            except Exception: pass
        self.raise_()
    def showEvent(self, e): super().showEvent(e); self.keep_top(); self.topper.start(30)
    def hideEvent(self, e): self.topper.stop(); super().hideEvent(e)

    def paintEvent(self, _):
        p = QPainter(self); p.fillRect(self.rect(), QColor(0, 0, 0))
        if self.r and self.r.width() > 8:
            p.fillRect(self.r, QColor(255, 255, 255)); p.setPen(QPen(QColor("red"), 3)); p.drawRect(self.r)

    def mousePressEvent(self, e): self.a = e.position().toPoint(); self.r = QRect(self.a, self.a)
    def mouseMoveEvent(self, e):
        if self.a: self.r = QRect(self.a, e.position().toPoint()).normalized(); self.update()
    def mouseReleaseEvent(self, e):
        r = self.r
        if r and r.width() > 8 and r.height() > 8: self.picked.emit(self.scr, r)
        else: self.picked.emit(self.scr, None)
    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape: self.picked.emit(self.scr, None)


class VScreen:  # 모니터 여러 개를 하나로 합친 가상 화면 (캡처 편집 화면이 모니터 사이를 넘나들 수 있게 QScreen 처럼 geometry·배율만 알려 줌)
    def __init__(self, geo, mon):
        self._g, self._m = QRect(geo), mon; self._d = mon["width"] / max(1, geo.width())
    def geometry(self): return QRect(self._g)
    def devicePixelRatio(self): return self._d


class PointerFx(QWidget):  # 실시간 마우스 포인트 표시: 화면에도, 녹화에도 나옴 (클릭은 통과)
    def __init__(self, fx):
        super().__init__()
        self.fx, self.rip, self.prev, self.down, self.only = fx, [], (False, False), False, None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.t = QTimer(self); self.t.timeout.connect(self.tick)

    def start(self): self.show(); self.t.start(16)
    def stop(self): self.t.stop(); self.hide(); self.rip.clear(); self.down = False

    def tick(self):
        S = int(self.fx.size * 3 + 40); pos = QCursor.pos(); now = time.time()
        inside = self.only is None or self.only.contains(pos)  # 작동 모니터 밖이면 숨김
        if inside != self.isVisible(): self.setVisible(inside)
        l, r = pressed(1), pressed(2)
        if l and not self.prev[0]: self.rip.append((now, tuple(self.fx.kc)))
        if r and not self.prev[1]: self.rip.append((now, (64, 160, 255)))
        self.prev, self.down = (l, r), l
        self.rip = [q for q in self.rip if now - q[0] < 0.5]
        if self.width() != S: self.resize(S, S)
        self.move(pos.x() - S // 2, pos.y() - S // 2); force_top(self); self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2); s = self.fx.size; now = time.time()
        if True:  # 포인터 강조 원 (버튼을 켰을 때만 이 창이 뜨므로 항상 그림, 좌클릭 중엔 클릭 색)
            p.setPen(Qt.NoPen); p.setBrush(QColor(*self.fx.kc, 110) if self.down else QColor(*self.fx.cc, 100))
            p.drawEllipse(c, s, s)
        if True:  # 클릭 파문
            for t, (r, g, b) in self.rip:
                k = (now - t) / 0.5; rad = 10 + s * 1.5 * k
                p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(r, g, b, int(255 * (1 - k))), max(1.0, 5 * (1 - k))))
                p.drawEllipse(c, rad, rad)


class ClickFlash(QWidget):  # 마우스를 누르면 그 자리에서 번쩍번쩍 점멸 (클릭은 통과)
    def __init__(self):
        super().__init__()
        self.ev, self.prev, self.only, self.rad = [], (False, False), None, 40
        self.fx = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.t = QTimer(self); self.t.timeout.connect(self.tick)

    def start(self): self.t.start(30)
    def stop(self): self.t.stop(); self.hide(); self.ev.clear()

    def tick(self):
        now, pos = time.time(), QCursor.pos(); l, r = pressed(1), pressed(2)
        if (l and not self.prev[0]) or (r and not self.prev[1]):
            if self.only is None or self.only.contains(pos):
                self.ev.append((now, pos, tuple(self.fx.kc) if l else (64, 160, 255)))
        self.prev = (l, r); self.ev = [e for e in self.ev if now - e[0] < 0.6]
        if self.ev:
            t, pos0, _ = self.ev[-1]; S = self.rad * 2 + 30; self.resize(S, S); self.move(pos0.x() - S // 2, pos0.y() - S // 2)
            if not self.isVisible(): self.show()
            self.raise_(); force_top(self); self.update()
        elif self.isVisible(): self.hide()

    def paintEvent(self, _):
        if not self.ev: return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); t, _, (r, g, b) = self.ev[-1]
        k = time.time() - t
        if int(k / 0.1) % 2 == 0:  # 0.1초마다 켜졌다 꺼졌다
            p.setPen(QPen(QColor(r, g, b, 230), 5)); p.setBrush(QColor(r, g, b, 90)); p.drawEllipse(QPointF(self.width() / 2, self.height() / 2), self.rad, self.rad)


def fit_ratio(r0, k, d, bounds, ratio):  # 비율(가로/세로)을 고정한 채 핸들을 끌었을 때의 영역: 끄는 쪽의 반대편 모서리를 붙잡아 두고 비율대로 늘이고 줄임 (모니터 밖으로는 안 나감)
    dx, dy = d
    wide = k in ("l", "r", "tl", "tr", "bl", "br")  # 가로 핸들·모서리는 가로를 기준으로, 위아래 핸들은 세로를 기준으로 계산
    right = "l" in k; bottom = "t" in k  # 왼쪽·위쪽 핸들이면 오른쪽·아래쪽 모서리가 고정
    w0, h0 = r0.width(), r0.height()
    if wide: w = w0 + (-dx if right else dx); h = w / ratio
    else: h = h0 + (-dy if bottom else dy); w = h * ratio
    aw = (r0.right() + 1 - bounds.left()) if right else (bounds.right() + 1 - r0.left())
    ah = (r0.bottom() + 1 - bounds.top()) if bottom else (bounds.bottom() + 1 - r0.top())
    w = max(60.0, w); h = w / ratio
    if w > aw: w = float(aw); h = w / ratio
    if h > ah: h = float(ah); w = h * ratio
    w, h = max(30, int(round(w))), max(30, int(round(h)))
    x = r0.right() + 1 - w if right else r0.left(); y = r0.bottom() + 1 - h if bottom else r0.top()
    return QRect(x, y, w, h)


class Frame(QWidget):  # 녹화 영역 테두리: 영역 바깥 띠에만 존재(영상에 안 찍힘), 핸들을 끌어 크기 조정 / 띠를 끌어 이동
    M, H = 12, 9  # 띠 두께 / 핸들 크기
    free_move = False  # 전체 모니터 모드면 영역을 끌어 다른 모니터로 옮길 수 있음 (Palette.set_sysmon 이 켜고 끔)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setMouseTracking(True)
        self.changed, self.locked, self.drag, self.sizebar = None, False, None, None
    def showEvent(self, e):
        if self.sizebar: self.sizebar.refresh()
    def hideEvent(self, e):
        if self.sizebar: self.sizebar.refresh()

    def rect_now(self): return self.geometry().adjusted(self.M, self.M, -self.M, -self.M)  # 실제 녹화 영역 (화면 좌표)
    def set_rect(self, r):
        M = self.M; self.setGeometry(r.adjusted(-M, -M, M, M)); self.apply_mask()
        if self.sizebar: self.sizebar.refresh()
    def apply_mask(self):
        from PySide6.QtGui import QRegion
        if self.locked: self.clearMask(); return
        M = self.M; self.setMask(QRegion(self.rect()).subtracted(QRegion(QRect(M, M, self.width() - 2 * M, self.height() - 2 * M))))
    def lock(self, on):  # 녹화 중에는 조정 불가 + 클릭 통과
        self.locked = on; vis = self.isVisible()
        self.setWindowFlag(Qt.WindowTransparentForInput, on)
        self.apply_mask()
        if vis: self.show()
        if self.sizebar: self.sizebar.refresh()

    def handles(self):  # 8개 핸들 중심 {이름: (x, y)}
        M = self.M; w, h = self.width(), self.height(); o = M // 2
        l, r, t, b, cx, cy = o, w - o, o, h - o, w // 2, h // 2
        return {"tl": (l, t), "t": (cx, t), "tr": (r, t), "r": (r, cy), "br": (r, b), "b": (cx, b), "bl": (l, b), "l": (l, cy)}

    def paintEvent(self, _):  # 캡처 영역과 같은 모양: 보라 실선 + 흰 동그라미 (모니터 끝에 닿아도 선이 화면 밖으로 나가지 않고 화면 안쪽에 그려짐)
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); o = self.M // 2
        if self.is_full(): return  # 모니터 전체를 잡았을 땐 화면 가장자리에 걸친 선·점이 줄처럼 보이므로 그리지 않음 (캡처와 같음)
        scr = QApplication.screenAt(self.rect_now().center()); B = scr.geometry() if scr is not None else None
        if self.free_move:
            for q in QApplication.screens(): B = q.geometry() if B is None else B.united(q.geometry())
        bl = B.translated(-self.geometry().topLeft()) if B is not None else self.rect()
        l, t = max(o, bl.left() + 1), max(o, bl.top() + 1)
        r, b = min(self.width() - o, bl.right() - 1), min(self.height() - o, bl.bottom() - 1)
        p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor("#a463f2"), 2)); p.drawRect(QRect(l, t, max(1, r - l), max(1, b - t)))
        if self.locked: return
        p.setPen(QPen(QColor("#a463f2"), 2)); p.setBrush(QColor("white"))  # 캡처와 같이 흰 동그라미에 보라 테두리
        for x, y in self.handles().values(): p.drawEllipse(QPointF(min(max(x, bl.left() + 5), bl.right() - 5), min(max(y, bl.top() + 5), bl.bottom() - 5)), 4.5, 4.5)

    def hit(self, pos):
        for k, (x, y) in self.handles().items():
            if abs(pos.x() - x) <= 9 and abs(pos.y() - y) <= 9: return k
        return "move"

    def is_full(self):  # 녹화 영역이 그 모니터 전체인지 (이때는 마우스로 크기·위치를 못 바꾸게 고정)
        scr = QApplication.screenAt(self.rect_now().center())
        if scr is not None and self.free_move:  # 여러 모니터에 걸칠 수 있을 땐 '딱 그 모니터 하나만큼'일 때만 고정
            g = scr.geometry(); r = self.rect_now(); return abs(r.x() - g.x()) <= 2 and abs(r.y() - g.y()) <= 2 and abs(r.width() - g.width()) <= 2 and abs(r.height() - g.height()) <= 2
        return scr is not None and self.rect_now().contains(scr.geometry().adjusted(0, 0, -1, -1))
    def mousePressEvent(self, e):
        if self.locked or self.is_full(): return
        self.drag = (self.hit(e.position().toPoint()), e.globalPosition().toPoint(), self.rect_now())
    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        if self.drag is None:
            if self.is_full(): self.unsetCursor(); return
            k = self.hit(pos); self.setCursor({"tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor, "bl": Qt.SizeBDiagCursor,
                                             "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor, "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor}.get(k, Qt.SizeAllCursor)); return
        k, g0, r0 = self.drag; d = e.globalPosition().toPoint() - g0; r = QRect(r0)
        scr = (QApplication.screenAt(r0.center()) or QApplication.primaryScreen()).geometry()
        if self.free_move:  # 전체 모니터: 모든 모니터를 합친 화면 안에서 옮기고 크기를 바꿈 (여러 모니터에 걸쳐도 됨)
            for q in QApplication.screens(): scr = scr.united(q.geometry())
        if k == "move":
            r.translate(d); r.moveLeft(max(scr.left(), min(r.left(), scr.right() - r.width() + 1))); r.moveTop(max(scr.top(), min(r.top(), scr.bottom() - r.height() + 1)))
        else:
            if "l" in k: r.setLeft(min(max(r0.left() + d.x(), scr.left()), r0.right() - 40))
            if "r" in k: r.setRight(max(min(r0.right() + d.x(), scr.right()), r0.left() + 40))
            if "t" in k: r.setTop(min(max(r0.top() + d.y(), scr.top()), r0.bottom() - 40))
            if "b" in k: r.setBottom(max(min(r0.bottom() + d.y(), scr.bottom()), r0.top() + 40))
            sb = self.sizebar  # [비율]로 비율을 고정했으면 끄는 대로 그 비율을 유지하며 커지고 작아짐
            if sb is not None and sb.lock.isChecked(): r = fit_ratio(r0, k, (d.x(), d.y()), scr, sb.ratio)
        self.set_rect(r)
        if self.changed: self.changed(r)
    def mouseReleaseEvent(self, e): self.drag = None


COLORS = ["#ff0000", "#ff8800", "#ffff00", "#00dd00", "#00dddd", "#0088ff", "#ffffff", "#000000"]


_MB = None
def mosaic_brush():  # 모자이크: 실시간 화면이 바뀌어도 가려지는 체크무늬
    global _MB
    if _MB is None:
        pm = QPixmap(16, 16); pm.fill(QColor("#9aa0a6")); q = QPainter(pm)
        q.fillRect(0, 0, 8, 8, QColor("#5f6368")); q.fillRect(8, 8, 8, 8, QColor("#5f6368")); q.end(); _MB = QBrush(pm)
    return _MB


def draw_item(p, it, mosaic=None):  # 판서 화면과 캡처 편집 화면이 함께 쓰는 그리기
    tool, col, w, pts, txt = it
    c = QColor(col)
    if tool == "marker": c.setAlpha(100); w *= 2  # 형광펜은 같은 크기의 펜보다 2배 굵게 (예전 4배는 너무 두꺼웠음)
    p.setPen(QPen(c, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(Qt.NoBrush)
    a, z = pts[0], pts[-1]
    if tool in ("pen", "marker"):
        path = QPainterPath(a); [path.lineTo(q) for q in pts[1:]]; p.drawPath(path)
    elif tool in ("line", "arrow", "dash", "darrow"):
        if tool == "dash": p.setPen(QPen(c, w, Qt.CustomDashLine, Qt.RoundCap, Qt.RoundJoin)); pn = p.pen(); pn.setDashPattern([2.2, 2.6]); p.setPen(pn)
        p.drawLine(a, z)
        if tool in ("arrow", "darrow") and (z - a).manhattanLength() > 5:
            p.setPen(QPen(c, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); L = 12 + w * 2
            for tip, base in ([(z, a)] + ([(a, z)] if tool == "darrow" else [])):
                ang = math.atan2(tip.y() - base.y(), tip.x() - base.x())
                for d in (2.6, -2.6):
                    p.drawLine(tip, QPointF(tip.x() + L * math.cos(ang + d), tip.y() + L * math.sin(ang + d)))
    elif tool in ("rect", "frect", "circle", "fcircle"):
        if tool[0] == "f": p.setBrush(QColor(c.red(), c.green(), c.blue(), 110))  # 채운 도형 (반투명)
        (p.drawRect if tool.endswith("rect") else p.drawEllipse)(QRectF(a, z).normalized())
    elif tool == "tri": p.drawPolygon(QPolygonF(list(pts)))  # 세모 (꼭짓점 3개)
    elif tool == "star":  # 별: pts=[중심, 바깥 꼭짓점 하나]
        R = math.hypot(z.x() - a.x(), z.y() - a.y()); a0 = math.atan2(z.y() - a.y(), z.x() - a.x())
        p.drawPolygon(QPolygonF([QPointF(a.x() + (R if i % 2 == 0 else R * 0.4) * math.cos(a0 + i * math.pi / 5), a.y() + (R if i % 2 == 0 else R * 0.4) * math.sin(a0 + i * math.pi / 5)) for i in range(10)]))
    elif tool == "mosaic":
        rr = QRectF(a, z).normalized()
        if mosaic: mosaic(p, rr)
        else: p.fillRect(rr, mosaic_brush())
    elif tool == "text":
        ft = QFont("Malgun Gothic", 10 + w * 2); p.setFont(ft); lh = QFontMetrics(ft).lineSpacing()
        for i, ln_ in enumerate(txt.split("\n")): p.drawText(QPointF(a.x(), a.y() + i * lh), ln_)  # 줄바꿈(Shift+Enter) 지원
    elif tool == "stamp":  # 숫자 도장 (1, 2, 3 ...)
        r = 10 + w * 2
        p.setPen(Qt.NoPen); p.setBrush(c); p.drawEllipse(a, r, r)
        lum = c.red() * 0.3 + c.green() * 0.59 + c.blue() * 0.11
        p.setPen(QColor("black") if lum > 140 else QColor("white"))
        f = QFont("Malgun Gothic"); f.setPixelSize(int(r * 1.1)); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(a.x() - r, a.y() - r, 2 * r, 2 * r), Qt.AlignCenter, txt)


def item_hit(it, r):  # 지우개 영역(r)에 닿는지
    pts = it[3]
    if it[0] == "text":
        n = it[4].count("\n") + 1; return QRectF(pts[0].x(), pts[0].y() - 40, 300, 50 + (n - 1) * (20 + it[2] * 2)).intersects(r)
    if it[0] == "stamp":
        k = 10 + it[2] * 2; return QRectF(pts[0].x() - k, pts[0].y() - k, 2 * k, 2 * k).intersects(r)
    if it[0] == "tri": return QPolygonF(list(pts)).boundingRect().adjusted(-6, -6, 6, 6).intersects(r)
    if it[0] == "star":
        R = math.hypot(pts[1].x() - pts[0].x(), pts[1].y() - pts[0].y()); return QRectF(pts[0].x() - R, pts[0].y() - R, 2 * R, 2 * R).intersects(r)
    if it[0] in ("rect", "circle", "mosaic", "frect", "fcircle"):
        rr = QRectF(pts[0], pts[-1]).normalized()
        if it[0] in ("mosaic", "frect", "fcircle"): return rr.intersects(r)  # 채워진 도형은 안쪽도 잡힘

        if it[0] == "rect":  # 테두리 띠
            return rr.adjusted(-6, -6, 6, 6).intersects(r) and not rr.adjusted(6, 6, -6, -6).contains(r)
        n = max(48, int((rr.width() + rr.height()) * 0.8)); c = rr.center()
        return any(r.contains(QPointF(c.x() + rr.width() / 2 * math.cos(6.2832 * i / n),
                                      c.y() + rr.height() / 2 * math.sin(6.2832 * i / n))) for i in range(n))
    if it[0] not in ("pen", "marker"):
        a, z = pts[0], pts[-1]; pts = [a + (z - a) * (i / 40) for i in range(41)]
    return any(r.contains(q) for q in pts)


class Overlay(QWidget):  # 모니터 하나를 덮는 판서 화면
    def __init__(self, screen, board):
        super().__init__()
        self.b, self.items, self.cur, self.lz, self.mpos, self.bg = board, [], None, [], None, None
        self.bgrect = self.last_bgrect = self.bd = self.last_bg = None; self._hov = False  # 화이트보드 창 영역 / 지난번 영역 / 끌기 상태
        self.setMouseTracking(True)
        self.lt = QTimer(self); self.lt.timeout.connect(self.tick_laser)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        g = screen.geometry(); self.setGeometry(g.x(), g.y(), g.width() - 1, g.height() - 1)
        self.setCursor(Qt.CrossCursor)
        QTimer.singleShot(0, self._cur)

    def _cur(self):  # 연필·형광펜 커서 모양을 도구에 맞게 (판서 도구 막대가 등록해 둔 함수)
        f = getattr(self.b, "refresh_cursor", None)
        if f:
            try: f()
            except Exception: pass

    def set_pass(self, on):  # on=True: 클릭이 아래 프로그램으로 통과
        QTimer.singleShot(0, self._cur)
        if WIN:
            try:
                u = ctypes.windll.user32; hwnd = ctypes.c_void_p(int(self.winId()))
                u.GetWindowLongPtrW.restype = ctypes.c_ssize_t; u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
                u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
                u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
                ex = u.GetWindowLongPtrW(hwnd, -20)
                ex = (ex | 0x80020) if on else (ex & ~0x20)  # LAYERED | TRANSPARENT
                u.SetWindowLongPtrW(hwnd, -20, ex)
                u.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)  # NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED: 바뀐 통과 설정을 바로 적용
                self._pass_want = on
                if not getattr(self, "_pass_t", None):  # 다른 프로그램(키움 등)이 창 속성을 바꿔도 원하는 상태로 다시 맞춤
                    self._pass_t = QTimer(self); self._pass_t.timeout.connect(self._pass_fix); self._pass_t.start(400)
                return
            except Exception: pass
        vis = self.isVisible(); self.setWindowFlag(Qt.WindowTransparentForInput, on)
        if vis: self.show()

    def _pass_fix(self):
        if not WIN or not self.isVisible(): return
        try:
            u = ctypes.windll.user32; hwnd = ctypes.c_void_p(int(self.winId()))
            u.GetWindowLongPtrW.restype = ctypes.c_ssize_t; u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
            ex = u.GetWindowLongPtrW(hwnd, -20); want = getattr(self, "_pass_want", False)
            if bool(ex & 0x20) != want: self.set_pass(want)
        except Exception: pass

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.b.on_exit: self.b.on_exit()
        elif e.key() == Qt.Key_Z and e.modifiers() & Qt.ControlModifier: self.b.undo()
        elif e.key() == Qt.Key_Y and e.modifiers() & Qt.ControlModifier: self.b.redo()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))  # 투명 배경 (클릭용)
        if self.bg:
            r = self.bgrect if self.bgrect is not None else self.rect(); p.fillRect(r, QColor(self.bg))  # 화이트보드 창
            if self.bgrect is not None:
                p.fillRect(QRect(r.left(), r.top(), r.width(), self.GRIP), QColor("#dfe4ee"))
                p.setPen(QColor("#556"));  p.setFont(QFont("Malgun Gothic", 9)); p.drawText(QRect(r.left() + 8, r.top(), max(0, r.width() - 40 - len(self.BCOLS) * 18), self.GRIP), Qt.AlignVCenter | Qt.AlignLeft, "화이트보드 · 끌어서 이동")
                p.drawText(QRect(r.right() - self.GRIP, r.top(), self.GRIP, self.GRIP), Qt.AlignCenter, "✕")
                dots = self.bdots(r)
                for c, dr in zip(self.BCOLS, dots):
                    p.setBrush(QColor(c)); p.setPen(QPen(QColor("#2d6cdf") if c.lower() == str(self.bg).lower() else QColor("#8a94aa"), 2 if c.lower() == str(self.bg).lower() else 1)); p.drawEllipse(dr)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor("#8a94aa"), 2)); p.setBrush(Qt.NoBrush); p.drawRect(r)
        self.paint_items(p)
        now = time.time()
        for st in self.lz:  # 레이저 자국
            for i in range(1, len(st)):
                age = now - st[i][1]
                if age < 1.0:
                    c = QColor(self.b.color); c.setAlphaF(1 - age)
                    p.setPen(QPen(c, 7, Qt.SolidLine, Qt.RoundCap)); p.drawLine(st[i - 1][0], st[i][0])
        if self.lz and self.lz[-1] and now - self.lz[-1][-1][1] < 0.2:
            p.setPen(Qt.NoPen); p.setBrush(self.b.color); p.drawEllipse(self.lz[-1][-1][0], 8, 8)
        if self.b.tool == "spot" and self.mpos is not None and not self.b.passing:  # 스포트라이트
            path = QPainterPath(); path.addRect(QRectF(self.rect())); r = self.b.spot_r
            path.addEllipse(self.mpos, r, r); p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, self.b.spot_a)); p.drawPath(path)

    def paint_items(self, p):
        for it in self.items + ([self.cur] if self.cur else []): draw_item(p, it)

    def mousePressEvent(self, e):
        if self.b.tool in ("laser", "spot") and e.button() == Qt.LeftButton: return
        if e.button() == Qt.LeftButton:
            h = self.bhit(e.position())
            if h == "close":
                if self.b.on_board_close: self.b.on_board_close()
                return
            if isinstance(h, tuple) and h[0] == "col":  # 보드 색 바꾸기
                if self.b.wg is not None: self.b.sync_wb(self.b.wg, self.BCOLS[h[1]])
                else: self.bg = self.BCOLS[h[1]]; self.update()
                return
            if h is not None:  # 화이트보드 창 이동·크기 조절 (전체 모니터면 화면 좌표로 계산)
                if self.b.wg is not None: self.bd = (h, QRect(self.b.wg), self.mapToGlobal(e.position().toPoint()))
                else: self.bd = (h, QRect(self.bgrect), e.position())
                return
        if e.button() == Qt.RightButton:  # 우클릭 = 마우스 모드로 복귀
            if self.b.on_exit: self.b.on_exit()
            return
        if self.b.tool == "eraser": self.erase(e.position()); return
        if self.b.tool == "stamp":
            self.items.append(("stamp", self.b.color, self.b.width, [e.position()], str(self.b.next_stamp())))
            self.b.added(self); self.update(); return
        if self.b.tool == "text":
            t, ok, tw = ask_text(self.mapToGlobal(e.position().toPoint()), self.b.width, self.b.color)
            if ok and t:
                self.items.append(("text", self.b.color, tw, [e.position()], t))
                self.b.added(self); self.update()
            return
        self.cur = (self.b.tool, self.b.color, self.b.width, [e.position()], None)
    def tick_laser(self):  # 레이저 자국이 서서히 사라짐
        now = time.time()
        self.lz = [[q for q in st if now - q[1] < 1.0] for st in self.lz]; self.lz = [st for st in self.lz if st]
        if not self.lz: self.lt.stop()
        self.update()

    GRIP, EDGE, MINW, MINH = 24, 8, 160, 120
    def bhit(self, pos):  # 화이트보드 창의 어느 부분을 눌렀는지: ("move"|"close"|(l,t,r,b)) 또는 None
        r = self.bgrect
        if not self.bg or r is None: return None
        x, y = int(pos.x()), int(pos.y())
        if not r.adjusted(-5, -5, 5, 5).contains(x, y): return None
        if r.top() + self.EDGE < y <= r.top() + self.GRIP and r.left() + self.EDGE < x < r.right() - self.EDGE:  # 위 띠 안: 닫기 / 색 / 이동
            if x >= r.right() - self.GRIP: return "close"
            for i, dr in enumerate(self.bdots(r)):
                if dr.contains(x, y): return ("col", i)
            return "move"
        l, t, rt, b = x <= r.left() + self.EDGE, y <= r.top() + self.EDGE, x >= r.right() - self.EDGE, y >= r.bottom() - self.EDGE
        if l or t or rt or b: return (l, t, rt, b)
        return None
    BCOLS = ["#ffffff", "#fff3b0", "#d8f0dc", "#d6e6ff", "#222222", "#0f3d2e"]  # 보드 색: 흰색·노랑·초록·파랑·검정·칠판
    def bdots(self, r):  # 띠 안 색 점 위치 (✕ 왼쪽)
        n = len(self.BCOLS); x0 = r.right() - self.GRIP - n * 18 - 2
        return [QRect(x0 + i * 18, r.top() + 5, 14, 14) for i in range(n)]
    def bcursor(self, h):
        if h == "move": return Qt.SizeAllCursor
        if h == "close" or h[0] == "col": return Qt.PointingHandCursor
        l, t, rt, b = h
        if (l and t) or (rt and b): return Qt.SizeFDiagCursor
        if (rt and t) or (l and b): return Qt.SizeBDiagCursor
        return Qt.SizeHorCursor if (l or rt) else Qt.SizeVerCursor
    def bdrag(self, pos):
        if self.b.wg is not None:  # 전체 모니터: 모든 모니터를 합친 화면 안에서 옮기고 크기 조절
            mode, r0, p0 = self.bd; gp = self.mapToGlobal(pos.toPoint()); dx, dy = gp.x() - p0.x(), gp.y() - p0.y()
            U = self.b.union_geo(); R = QRect(r0); UL, UT, UR, UB = U.x(), U.y(), U.x() + U.width(), U.y() + U.height()
            if mode == "move":
                R.translate(dx, dy); R.moveLeft(max(UL, min(UR - R.width(), R.left()))); R.moveTop(max(UT, min(UB - R.height(), R.top())))
            else:
                l, t, rt, b = mode
                if l: R.setLeft(max(UL, min(r0.right() - self.MINW, r0.left() + dx)))
                if rt: R.setRight(min(UR, max(r0.left() + self.MINW, r0.right() + dx)))
                if t: R.setTop(max(UT, min(r0.bottom() - self.MINH, r0.top() + dy)))
                if b: R.setBottom(min(UB, max(r0.top() + self.MINH, r0.bottom() + dy)))
            self.b.sync_wb(R, self.bg); return
        mode, r0, p0 = self.bd; d = pos - p0; dx, dy = int(d.x()), int(d.y()); R = QRect(r0); W, H = self.width(), self.height()
        if mode == "move":
            R.translate(dx, dy); R.moveLeft(max(0, min(W - R.width(), R.left()))); R.moveTop(max(0, min(H - R.height(), R.top())))
        else:
            l, t, rt, b = mode
            if l: R.setLeft(max(0, min(r0.right() - self.MINW, r0.left() + dx)))
            if rt: R.setRight(min(W, max(r0.left() + self.MINW, r0.right() + dx)))
            if t: R.setTop(max(0, min(r0.bottom() - self.MINH, r0.top() + dy)))
            if b: R.setBottom(min(H, max(r0.top() + self.MINH, r0.bottom() + dy)))
        self.bgrect = R; self.update()
    def leaveEvent(self, e): self.mpos = None; self.update()

    def mouseMoveEvent(self, e):
        self.mpos = e.position()
        if self.bd: self.bdrag(e.position()); return
        h = self.bhit(e.position()) if not e.buttons() else None
        if h is not None:
            if not self._hov: self._base = self.cursor(); self._hov = True
            self.setCursor(self.bcursor(h)); return
        if self._hov: self._hov = False; self.setCursor(self._base)
        if self.b.tool == "spot": self.update(); return
        if self.b.tool == "laser":
            if not self.lz or time.time() - self.lz[-1][-1][1] > 0.3: self.lz.append([])
            self.lz[-1].append((e.position(), time.time())); self.lt.start(30); self.update(); return
        if self.b.tool == "eraser":
            if e.buttons(): self.erase(e.position())
            return
        if self.cur and not (e.buttons() & Qt.LeftButton):  # 마우스를 뗀 신호를 놓쳤으면(다른 창이 위로 올라온 경우 등) 여기서 선을 마무리
            self.mouseReleaseEvent(None); return
        if self.cur:
            pts = self.cur[3]
            if self.b.tool in ("pen", "marker"): pts.append(e.position())
            else: pts[1:] = [e.position()]
            self.update()
    def mouseReleaseEvent(self, _):
        if self.bd: self.bd = None; return
        if self.cur and self.cur[0] == "pen" and len(self.cur[3]) > 1:  # Shift: 직선, Shift+Alt: 화살표
            m = QApplication.keyboardModifiers()
            if m & Qt.ShiftModifier:
                t, c, w, pts, _x = self.cur
                self.cur = ("arrow" if m & Qt.AltModifier else "line", c, w, [pts[0], pts[-1]], None)
        if self.cur: self.items.append(self.cur); self.b.added(self); self.cur = None; self.update()

    def erase(self, pos):
        r = QRectF(pos.x() - 12, pos.y() - 12, 24, 24)
        keep = [it for it in self.items if not item_hit(it, r)]
        if len(keep) != len(self.items): self.items = keep; self.update()


class Board:  # 모든 모니터의 판서 화면을 함께 관리
    def __init__(self):
        self.tool, self.color, self.width, self.hist, self.ovs = "pen", QColor("#ff0000"), 4, [], []
        self.passing, self.on_exit, self.bg, self.redo_stack = False, None, None, []
        self.on_board_close = None
        self.spot_r, self.spot_a = 100, 170  # 스포트라이트 반지름 / 어둡기(0~255)
        self.scope, self.sys_scope, self.is_open = None, None, False  # None=전체 모니터, 숫자=그 모니터만 (sys_scope가 우선)
        self.wg, self.last_wg = None, None  # 전체 모니터에서 모니터 경계 없이 이어지는 화이트보드: 화면 좌표 영역 / 지난번 영역

    def open(self):
        if not self.ovs: self.ovs = [Overlay(s, self) for s in QApplication.screens()]
        self.is_open = True; self.apply_scope()
    def apply_scope(self):  # 선택한 모니터의 판서 화면만 보이게
        eff = self.sys_scope if self.sys_scope is not None else self.scope
        for i, o in enumerate(self.ovs):
            if self.is_open and (eff is None or i == eff): o.show()
            else: o.hide()
        self.set_pass(self.passing)
    def set_scope(self, idx): self.scope = idx; self.apply_scope()
    def hide(self):
        self.is_open = False
        for o in self.ovs: o.hide()
    def set_pass(self, on):  # 켜면 아래 프로그램을 조작할 수 있음
        self.passing = on
        for o in self.ovs: o.set_pass(on)
    def overlay_at(self, pt):  # 해당 좌표가 있는 모니터의 판서 화면
        for o in self.ovs:
            if o.geometry().contains(pt): return o
        return self.ovs[0] if self.ovs else None

    def wb_mark(self):  # 화이트보드를 열 때 지금까지 쓴 글씨를 기억해 둠 (닫을 때 그 뒤에 쓴 것만 지우려고)
        self.wb_snap = ([(o, list(o.items)) for o in self.ovs], len(self.hist))
    def wb_restore(self):  # 화이트보드를 닫으면 그 위에 쓴 글씨도 함께 지움 (열기 전에 쓴 것은 그대로)
        snap = getattr(self, "wb_snap", None); self.wb_snap = None
        if not snap: return
        for o, items in snap[0]: o.items = items; o.cur = None; o.update()
        del self.hist[snap[1]:]; self.redo_stack.clear()
    def wb_global(self):  # 전체 모니터를 쓰는 중인가 (화이트보드가 모니터 경계 없이 이어짐)
        return self.sys_scope is None and self.scope is None and len(self.ovs) > 1
    def union_geo(self):
        U = self.ovs[0].geometry()
        for o in self.ovs[1:]: U = U.united(o.geometry())
        return U
    def sync_wb(self, R, color):  # 화이트보드 영역(화면 좌표)을 모든 모니터의 판서 화면에 맞춰 줌 (걸친 부분은 양쪽이 각자 그림)
        self.wg = QRect(R)
        for o in self.ovs: o.bg = color; o.bgrect = R.translated(-o.geometry().topLeft()); o.update()

    def set_bg(self, pt, bg):  # 그 모니터만 배경 지정
        o = self.overlay_at(pt)
        if o is not None: o.bg = bg; o.update()

    def next_stamp(self):
        return 1 + sum(1 for o in self.ovs for it in o.items if it[0] == "stamp")

    def added(self, o): self.hist.append(o); self.redo_stack.clear()
    def undo(self):
        while self.hist:
            o = self.hist.pop()
            if o.items: self.redo_stack.append((o, o.items.pop())); o.update(); return
    def redo(self):
        if self.redo_stack:
            o, it = self.redo_stack.pop(); o.items.append(it); self.hist.append(o); o.update()
    def clear(self):
        for o in self.ovs: o.items.clear(); o.lz.clear(); o.cur = None; o.update()  # 그리는 중이던 선도 함께 지움
        self.hist.clear(); self.redo_stack.clear()


COLORS9 = ["#ff0000", "#ff8800", "#ffff00", "#00dd00", "#00dddd", "#0088ff", "#0000ff", "#8800ff", "#ff00ff"]
DARK = ("QWidget{background:#1e2633;color:white}QPushButton{border:0;padding:6px;font-size:16px}"
        "QPushButton:hover{background:#34425a}QPushButton:checked{background:#3b82f6}")


NAMES = [["빨강", "주황", "노랑", "초록", "파랑", "남색", "보라", "검정", "흰색"],  # 1번: 무지개색 + 검정 + 흰색
         ["하늘", "분홍", "연한 회색", "회색", "연분홍", "갈색", "연두", "짙은 남색", "자주"]]  # 다음 칸: 그 밖의 색
PAGES = [["#ff3b30", "#ff9500", "#ffd60a", "#34c759", "#0a84ff", "#5e5ce6", "#bf5af2", "#000000", "#ffffff"],
         ["#32ade6", "#ff375f", "#bbbbbb", "#666666", "#ff9ec4", "#a0522d", "#b6ff00", "#003366", "#800000"]]


def menu_at(btn, items, above=False):  # 버튼 옆에 선택 목록: items=[(이름, 실행함수, 색 또는 None)]
    m = QMenu(btn); m.setStyleSheet("QMenu{background:#1e2633;color:white;border:1px solid #556}"
                                    "QMenu::item{padding:5px 18px}QMenu::item:selected{background:#3b82f6}")
    for label, fn, col in items:
        if col: pm = QPixmap(14, 14); pm.fill(QColor(col)); a = m.addAction(QIcon(pm), label)
        else: a = m.addAction(label)
        a.triggered.connect(lambda _=False, fn=fn: fn())
    exec_menu(m, btn, above)


def exec_menu(m, btn, above=False):  # 메뉴를 버튼이 있는 모니터 안에서만 띄움: 위로 띄우려는데 자리가 없으면 아래로(반대도 같음), 그래도 모자라면 화면 안으로 밀어 넣음
    trace("menu open from %s" % type(btn).__name__)
    sh = m.sizeHint(); up = btn.mapToGlobal(btn.rect().topLeft() + QPoint(0, -sh.height() - 4)); dn = btn.mapToGlobal(btn.rect().bottomLeft() + QPoint(0, 4))
    sc = QApplication.screenAt(btn.mapToGlobal(btn.rect().center())) or QApplication.primaryScreen(); g = sc.geometry()
    fit = lambda q: g.top() <= q.y() and q.y() + sh.height() <= g.bottom() + 1
    pos = up if above else dn
    if not fit(pos) and fit(dn if above else up): pos = dn if above else up
    m.exec(QPoint(max(g.left(), min(pos.x(), g.right() - sh.width() + 1)), max(g.top(), min(pos.y(), g.bottom() - sh.height() + 1))))


def place_beside(w, anchor, side):  # 창을 기준 영역(anchor) 옆에 띄움. side: up/down/left/right. 자리가 없으면 반대쪽으로, 그래도 넘치면 화면 안으로 밀어 넣음
    sc = QApplication.screenAt(anchor.center()) or QApplication.primaryScreen(); b = sc.geometry(); gap = 6
    W, H = w.width(), w.height()
    def pos(sd):
        if sd == "up": return anchor.right() + 1 - W, anchor.top() - H - gap
        if sd == "down": return anchor.right() + 1 - W, anchor.bottom() + 1 + gap
        if sd == "left": return anchor.left() - W - gap, anchor.top()
        return anchor.right() + 1 + gap, anchor.top()
    def fits(x, y): return x >= b.left() and y >= b.top() and x + W <= b.right() + 1 and y + H <= b.bottom() + 1
    opp = {"up": "down", "down": "up", "left": "right", "right": "left"}
    x, y = pos(side)
    if not fits(x, y):
        x2, y2 = pos(opp[side])
        if fits(x2, y2): x, y = x2, y2
    x = max(b.left(), min(x, b.right() + 1 - W)); y = max(b.top(), min(y, b.bottom() + 1 - H))
    w.move(x, y)

DOCK_SIDE = {"b": "up", "t": "down", "r": "right", "l": "left"}  # 상단바가 붙은 쪽 -> 창이 뜨는 방향

def clamp_move(w, gp, off):  # 창을 끌어 옮길 때 마우스가 있는 모니터 안에 창의 절반 이상은 항상 보이게 (화면 밖으로 반 넘게 나가 못 찾는 일이 없게)
    t = gp - off; sc = QApplication.screenAt(gp) or QApplication.screenAt(w.geometry().center()) or QApplication.primaryScreen(); g = sc.geometry()
    hw, hh = w.width() // 4, w.height() // 4  # 가로·세로로 각각 1/4까지만 나갈 수 있어 모서리에서도 면적의 절반 넘게 보임
    w.move(max(g.left() - hw, min(t.x(), g.right() - w.width() + 1 + hw)), max(g.top() - hh, min(t.y(), g.bottom() - w.height() + 1 + hh)))


class ToolDiv(QWidget):  # 판서 도구 분할선: 메인 상단바 구분선처럼 흰 선 + 잡고 끌면 도구창 이동 (마우스는 도구창이 처리)
    def __init__(self):
        super().__init__(); self.horz = False; self.setCursor(Qt.SizeAllCursor); self.setToolTip("잡고 끌어서 옮기기"); self.set_orient(False)
    def set_orient(self, horz):  # horz: 도구가 가로로 배열되면 세로선, 아니면 가로선
        self.horz = horz; self.setMinimumSize(0, 0); self.setMaximumSize(16777215, 16777215)
        if horz: self.setFixedWidth(10)
        else: self.setFixedHeight(10)
        self.update()
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setPen(QPen(QColor(255, 255, 255, 200), 1.6, Qt.SolidLine, Qt.RoundCap)); w, h = self.width(), self.height()
        if self.horz: p.drawLine(w // 2, 3, w // 2, h - 3)
        else: p.drawLine(3, h // 2, w - 3, h // 2)

def hline():
    f = QFrame(); f.setFrameShape(QFrame.HLine); f.setStyleSheet("color:#44506a"); return f


class Swatch(QPushButton):  # 색 동그라미: 체크/＋ 를 글자가 아니라 도형으로 그려서 정확히 가운데에 놓음
    def __init__(self, col="#34425a", plus=False):
        super().__init__(); self.col, self.on, self.plus = QColor(col), False, plus
        self.setFixedSize(24, 24); self.setFocusPolicy(Qt.NoFocus); self.setCursor(Qt.PointingHandCursor)
    def set_state(self, col, on): self.col, self.on = QColor(col), on; self.update()
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); c = QPointF(self.width() / 2, self.height() / 2)
        hov = self.underMouse(); bw = 3.0 if self.on else 2.0
        p.setBrush(self.col); p.setPen(QPen(QColor("#ffffff") if (self.on or hov) else QColor("#6b7690"), bw))
        p.drawEllipse(c, 12 - bw / 2, 12 - bw / 2)
        lum = self.col.red() * 0.3 + self.col.green() * 0.59 + self.col.blue() * 0.11
        ink = QColor("black") if lum > 140 else QColor("white"); pen = QPen(ink, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin); p.setPen(pen); p.setBrush(Qt.NoBrush)
        if self.on:  # 체크 표시: 모양 전체의 가운데가 원의 가운데에 오도록 배치
            p.drawPolyline([QPointF(c.x() - 4.5, c.y() + 0.3), QPointF(c.x() - 1.5, c.y() + 3.3), QPointF(c.x() + 4.5, c.y() - 3.3)])
        elif self.plus:
            p.drawLine(QPointF(c.x() - 4.5, c.y()), QPointF(c.x() + 4.5, c.y())); p.drawLine(QPointF(c.x(), c.y() - 4.5), QPointF(c.x(), c.y() + 4.5))


class SizePanel(QWidget):  # 크기·밝기 조절 창 (슬라이더)
    def __init__(self, pal):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setStyleSheet("QWidget{background:transparent;color:#e8ecf4;font-size:13px}QLabel{padding:0}")
        g = QGridLayout(self); g.setContentsMargins(12, 10, 12, 10); g.setSpacing(6)
        t = QLabel("크기 · 밝기 · 색 조절"); t.setStyleSheet("font-weight:bold"); g.addWidget(t, 0, 0)
        x = QPushButton("✕"); x.setFixedWidth(28); x.clicked.connect(self.hide); g.addWidget(x, 0, 1)
        fx, b, fl = pal.fx, pal.board, pal.flash
        lb0 = QLabel(f"판서 도구창 크기: {TOOL_SCALE[0]}%"); sl0 = QSlider(Qt.Horizontal); sl0.setRange(70, 150); sl0.setValue(TOOL_SCALE[0]); sl0.setMinimumWidth(300)
        def tchg(v, lb=lb0):  # 판서 도구창 전체 크기(%) - 저장하고 떠 있는 도구창에 바로 적용
            TOOL_SCALE[0] = int(v); pal.cfg.setValue("tool_scale", int(v)); lb.setText(f"판서 도구창 크기: {v}%")
            try: pal.tools.apply_scale(); pal.tools.front()
            except Exception: pass
        sl0.valueChanged.connect(tchg); g.addWidget(lb0, 1, 0, 1, 2); g.addWidget(sl0, 2, 0, 1, 2)
        rows = [("스포트라이트 크기", 40, 1000, b.spot_r, lambda v: setattr(b, "spot_r", v)),
                ("스포트라이트 어둡기", 0, 255, b.spot_a, lambda v: setattr(b, "spot_a", v)),
                ("포인터 원 크기", 10, 300, fx.size, lambda v: setattr(fx, "size", v)),
                ("클릭 점멸 크기", 15, 400, fl.rad, lambda v: setattr(fl, "rad", v))]
        for i, (name, lo, hi, val, fn) in enumerate(rows):
            lb = QLabel(f"{name}: {val}"); sl = QSlider(Qt.Horizontal); sl.setRange(lo, hi); sl.setValue(val); sl.setMinimumWidth(300)
            sl.valueChanged.connect(lambda v, fn=fn, lb=lb, name=name: (fn(v), lb.setText(f"{name}: {v}")))
            g.addWidget(lb, 3 + i * 2, 0, 1, 2); g.addWidget(sl, 4 + i * 2, 0, 1, 2)
        COLS = ["#ffe600", "#ff4040", "#ff8800", "#00dd00", "#00dddd", "#0088ff", "#8800ff", "#ff00ff", "#ffffff"]
        def swatches(row, title, attr):
            g.addWidget(QLabel(title), row, 0, 1, 2); hb = QHBoxLayout(); hb.setSpacing(4); g.addLayout(hb, row + 1, 0, 1, 2)
            btns = []
            def mark():  # 지금 지정된 색에 흰 테두리 + 체크 표시
                cur = tuple(getattr(fx, attr)); known = False
                for b, c in btns:
                    qc = QColor(c); on = (qc.red(), qc.green(), qc.blue()) == cur; known = known or on; b.set_state(c, on)
                mb.set_state(QColor(*cur).name() if not known else "#34425a", not known)  # 직접 고른 색이면 ＋ 버튼이 그 색으로 바뀌고 체크
            def setc(c): qc = QColor(c); setattr(fx, attr, (qc.red(), qc.green(), qc.blue())); mark()
            for c in COLS:
                b = Swatch(c); b.clicked.connect(lambda _=False, c=c: setc(c)); hb.addWidget(b); btns.append((b, c))
            mb = Swatch(plus=True); mb.setToolTip("원하는 색 직접 고르기")
            def custom(_=False):
                global PAUSE_FRONT
                from PySide6.QtWidgets import QColorDialog
                cur = getattr(fx, attr); d = QColorDialog(QColor(*cur), None); d.setWindowFlag(Qt.WindowStaysOnTopHint); d.setWindowTitle("색 고르기")
                PAUSE_FRONT = True
                try:
                    if d.exec() == QColorDialog.Accepted: setc(d.selectedColor().name())
                finally: PAUSE_FRONT = False
            mb.clicked.connect(custom); hb.addWidget(mb); mark()
        # 포인터 원 색·클릭 점멸 색은 따로 고르지 않고 판서에서 고른 색을 그대로 따라감 (ToolBar.paint_colors)
        st = QSettings("panseo", "rec"); r0 = 7 + len(rows) * 2  # 연필·형광펜 커서 크기 + 끝 색 (여기서 바로 조절)
        for i, (k, nm) in enumerate((("pen", "연필 크기"), ("marker", "형광펜 크기"))):
            lb = QLabel(f"{nm}: {CUR_SIZE[k]}"); sl = QSlider(Qt.Horizontal); sl.setRange(16, 64); sl.setValue(CUR_SIZE[k]); sl.setMinimumWidth(300)
            def chg(v, k=k, lb=lb, nm=nm):
                CUR_SIZE[k] = int(v); st.setValue("pencur_" + k, int(v)); lb.setText(f"{nm}: {v}"); _CUR.clear()
                try: pal.tools.refresh_cursor()
                except Exception: pass
            sl.valueChanged.connect(chg); g.addWidget(lb, r0 + i * 2, 0, 1, 2); g.addWidget(sl, r0 + 1 + i * 2, 0, 1, 2)
        g.addWidget(QLabel("연필·형광펜 끝 색"), r0 + 4, 0, 1, 2); cb = QComboBox(); self.CURCOLS = [("펜 색 따라가기", None), ("검정", "#000000"), ("흰색", "#ffffff"), ("빨강", "#ff0000"), ("파랑", "#0066ff"), ("초록", "#00aa00"), ("노랑", "#ffd400"), ("분홍", "#ff4fa3")]
        for nm, _c in self.CURCOLS: cb.addItem(nm)
        try: _i = int(st.value("pencol", 0))
        except Exception: _i = 0
        cb.setCurrentIndex(_i if 0 <= _i < len(self.CURCOLS) else 0)
        def colchg(i):
            global CUR_COL
            CUR_COL = self.CURCOLS[i][1]; st.setValue("pencol", i); _CUR.clear()
            try: pal.tools.refresh_cursor()
            except Exception: pass
        cb.currentIndexChanged.connect(colchg); g.addWidget(cb, r0 + 5, 0, 1, 2)
        self.drag = None
    def mousePressEvent(self, e): self.drag = e.globalPosition().toPoint() - self.pos()
    def mouseMoveEvent(self, e):
        if self.drag is not None: clamp_move(self, e.globalPosition().toPoint(), self.drag)
    def mouseReleaseEvent(self, e): self.drag = None
    def showEvent(self, e): hide_from_capture(self)
    def paintEvent(self, _):
        p = QPainter(self); p.setPen(QPen(QColor(222, 196, 255, 190), 1)); p.setBrush(grad_brush(self.rect())); p.drawRect(self.rect().adjusted(0, 0, -1, -1))


class _Div(QWidget):  # 두 묶음 사이 한가운데에 선을 긋는 구분선 (가로 배열: 세로선 / 세로 배열: 가로선)
    def __init__(self): super().__init__(); self.horz = False; self.set_orient(False)
    def set_orient(self, horz):
        self.horz = horz; self.setMinimumSize(0, 0); self.setMaximumSize(16777215, 16777215)
        if horz: self.setFixedWidth(14)
        else: self.setFixedHeight(14)
        self.update()
    def paintEvent(self, _):
        p = QPainter(self); p.setPen(QPen(QColor("#44506a"), 1))
        if self.horz: x = self.width() // 2 + 3; p.drawLine(x, 0, x, self.height())
        else: y = self.height() // 2; p.drawLine(0, y, self.width(), y)


class _TGrid(QGridLayout):  # 세로(2열) 배치를 기억해 두었다가 가로(2행)로 바꿔 다시 배치할 수 있는 격자
    def __init__(self, parent):
        super().__init__(parent); self.rec, self.horz = [], False
    def _pos(self, r, c, rs, cs): return (c, r, cs, rs) if self.horz else (r, c, rs, cs)
    def addWidget(self, w, r, c, rs=1, cs=1):
        self.rec.append((w, r, c, rs, cs)); super().addWidget(w, *self._pos(r, c, rs, cs))
    def arrange(self, horz):
        self.horz = horz
        while self.count(): self.takeAt(0)
        for w, r, c, rs, cs in self.rec:
            if isinstance(w, QFrame) and w.frameShape() in (QFrame.HLine, QFrame.VLine): w.setFrameShape(QFrame.VLine if horz else QFrame.HLine)  # 구분선도 방향에 맞춤
            if hasattr(w, "set_orient"): w.set_orient(horz)
            super().addWidget(w, *self._pos(r, c, rs, cs))


class ToolBar(BarBase):  # 연필 버튼으로 펼쳐지는 판서 도구 (Bandicam과 같은 구조)
    def __init__(self, board, pal):
        super().__init__()
        self.b, self.pal, self.page, self.drag, self.last = board, pal, 0, None, "pen"
        try:
            import json; self.tcol = {k: str(v) for k, v in json.loads(str(pal.cfg.value("tool_colors", "{}") or "{}")).items()}  # 도구별 색 (껐다 켜도 기억)
        except Exception: self.tcol = {}
        self.twid = {}  # 도구별로 고른 굵기·글씨 크기 (프로그램을 껐다 켜도 기억)
        try:
            import json; self.twid = {k: int(v) for k, v in json.loads(str(pal.cfg.value("tool_widths", "{}") or "{}")).items()}
        except Exception: self.twid = {}
        board.on_board_close = lambda: self.close_board()  # 화이트보드 창의 ✕
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        style_bar(self); self.setStyleSheet(BAR_CSS + "QPushButton{min-width:26px;min-height:24px;padding:0}")
        g = self.g = _TGrid(self); g.setSpacing(1); g.setContentsMargins(5, 4, 5, 5); self.btns = {}
        x = QPushButton(); x.setIcon(icon("xclose", col="#ffffff")); x.setIconSize(QSize(14, 14)); x.setStyleSheet("QPushButton{min-height:14px;min-width:14px;background:#8a2f38;border-radius:5px}QPushButton:hover{background:#e04b4b}")  # 닫기: 다른 버튼과 구별되게 붉게
        x.setToolTip("도구 닫기"); x.setFocusPolicy(Qt.NoFocus); x.clicked.connect(self.close_tools); g.addWidget(x, 0, 1)
        self.tg = QPushButton("가로"); self.tg.setFocusPolicy(Qt.NoFocus); self.tg.setStyleSheet("font-size:11px;min-height:14px;min-width:26px"); self.tg.setToolTip("도구 배열을 가로 / 세로로 바꿈")
        self.tg.clicked.connect(lambda: self.set_horz(not self.g.horz)); g.addWidget(self.tg, 0, 0)
        def btn(txt, tip, fn, r, c, tool=None):
            bt = QPushButton(txt); bt.setToolTip(tip); bt.setFocusPolicy(Qt.NoFocus); glyph_icon(bt, txt); g.addWidget(bt, r, c)
            if tool: bt.setCheckable(True); bt.clicked.connect(lambda _, k=tool: self.pick(k)); self.btns[tool] = bt
            else: bt.clicked.connect(fn)
            return bt
        self.board_btn = btn("🖵", "화이트보드 켜기/끄기 (누를 때마다 전환) - 이 모니터만", self.toggle_board, 1, 0)
        btn("↖", "마우스로 돌아가기", None, 1, 1, "pass")
        for i, (ic, k, tip) in enumerate([("✏", "pen", "펜"), ("▬", "marker", "형광펜"), ("╱", "line", "직선"),
                ("➚", "arrow", "화살표"), ("□", "rect", "사각형"), ("○", "circle", "원"),
                ("①", "stamp", "숫자 도장"), ("T", "text", "텍스트"), ("⌫", "eraser", "지우개")]):
            btn(ic, tip, None, 2 + i // 2, i % 2, k)
        btn("↔", "양방향 화살표", None, 6, 1, "darrow")  # 쓰레기통과 양방향 화살표 자리 교환
        btn("┄", "점선", None, 7, 0, "dash"); btn("🗑", "전체 삭제", self.b.clear, 7, 1)
        btn("▦", "모자이크 (가리기)", None, 8, 0, "mosaic")
        self.wbtn = btn("", "선 굵기 (눌러서 고르기)", self.pick_width, 8, 1); self.wbtn.setIcon(icon("thick")); self.wbtn.setText("4")
        g.addWidget(hline(), 9, 0, 1, 2)
        cg = QGridLayout(); cg.setSpacing(3); cg.setContentsMargins(2, 2, 2, 2); self.cbtns = []
        for i in range(9):
            c = QPushButton(); c.setFixedSize(18, 18); c.setFocusPolicy(Qt.NoFocus); self.cbtns.append(c); cg.addWidget(c, i // 3, i % 3)
            c.clicked.connect(lambda _, i=i: self.set_color(PAGES[self.page][i]))
        cw = QWidget(); cw.setLayout(cg); g.addWidget(cw, 10, 0, 1, 2); self.b.color = QColor(PAGES[0][0]); self.paint_colors()
        btn("◀", "이전 색", lambda: self.turn(-1), 11, 0); btn("▶", "다음 색", lambda: self.turn(1), 11, 1)
        g.addWidget(hline(), 12, 0, 1, 2)
        btn("↶", "UNDO 되돌리기 (Ctrl+Z)", self.b.undo, 13, 0); btn("↷", "REDO 다시 하기 (Ctrl+Y)", self.b.redo, 13, 1)
        g.addWidget(hline(), 14, 0, 1, 2)
        self.fxmode, self.fxb, self.before = None, {}, "pen"  # 아래 4개 효과는 하나만 선택 (다른 걸 누르면 교체, 같은 걸 또 누르면 해제)
        for name, ic, tip, r, c in [("laser", "laser", "레이저 포인터 (자국이 사라짐)", 15, 0), ("spot", "spot", "스포트라이트 (주변을 어둡게)", 15, 1),
                                    ("pointer", "pointer", "마우스 포인터 강조 (색은 '크기·색'에서 변경)", 16, 0), ("flash", "flash", "클릭 점멸 (마우스를 누르면 번쩍번쩍)", 16, 1)]:
            fb = QPushButton(); fb.setIcon(icon(ic)); fb.setIconSize(QSize(18, 18)); fb.setCheckable(True); fb.setToolTip(tip); fb.setFocusPolicy(Qt.NoFocus)
            fb.clicked.connect(lambda _=False, n=name: self.set_fx(n)); g.addWidget(fb, r, c); self.fxb[name] = fb
        sz = QPushButton("크기·색"); sz.setFocusPolicy(Qt.NoFocus); sz.setStyleSheet("font-size:11px")
        sz.setToolTip("스포트라이트·포인터·점멸의 크기, 밝기, 색 조절 (포인터 강조 색은 여기서 바꿈)"); sz.clicked.connect(self.open_sizes); g.addWidget(sz, 17, 0)
        self.scope_btn = QPushButton("전체"); self.scope_btn.setFocusPolicy(Qt.NoFocus); self.scope_btn.setStyleSheet("font-size:11px")
        self.scope_btn.setToolTip("판서를 적용할 모니터 고르기 (전체 모니터 / 한 모니터만)")
        self.scope_btn.clicked.connect(self.pick_scope); g.addWidget(self.scope_btn, 17, 1)
        sv = self.sv = QPushButton(" 판서 저장"); sv.setIcon(icon("save")); sv.setIconSize(QSize(16, 16)); sv.setFocusPolicy(Qt.NoFocus); sv.setStyleSheet("font-size:11px")
        sv.setToolTip("지금 판서 화면(그림 포함)을 이미지 파일로 저장"); sv.clicked.connect(pal.save_board); g.addWidget(ToolDiv(), 18, 0, 1, 2); g.addWidget(sv, 19, 0, 1, 2)  # 판서 저장 바로 앞 분할선만 흰색 + 잡고 끌어서 도구창 이동  # 판서 저장 앞에 구분선 (양옆 여백을 같게 해 가운데에)
        self.b.refresh_cursor = self.refresh_cursor
        self.btns["pen"].setChecked(True); self.b.on_exit = lambda: self.pick("pass")
        for w in self.findChildren(QWidget): w.setToolTip("")  # 판서 도구창은 마우스를 올려도 설명 팝업이 뜨지 않음 (정신 사나움)
        self.SCALE = TOOL_SCALE; self.set_horz(str(pal.cfg.value("tool_horz", "0")) in ("1", "true", "True"))
        self.apply_scale()

    def apply_scale(self):  # 설정창의 '판서 도구창 크기(%)' 적용: 100% 가 아니거나 이미 한 번 적용했으면 다시 계산 (몇 번 불러도 겹쳐 커지지 않음)
        if getattr(self, "_scaling", False) or (TOOL_SCALE[0] == 100 and not hasattr(self, "_sc")): return
        self._scaling = True
        try:
            old = self.geometry(); rescale_bar(self); self.resize(self.sizeHint())
            if self.isVisible():  # 크기가 바뀌어도 왼쪽 위는 그대로, 화면 밖으로는 안 나가게
                scr = (QApplication.screenAt(old.center()) or QApplication.primaryScreen()).geometry()
                self.move(max(scr.left(), min(old.x(), scr.right() - self.width() + 1)), max(scr.top(), min(old.y(), scr.bottom() - self.height() + 1)))
        finally: self._scaling = False

    def set_horz(self, h):  # 가로 배열 <-> 세로 배열 (고른 배열은 기억)
        self.g.arrange(h); self.tg.setText("세로" if h else "가로"); self.sv.setText("판\n서\n저\n장" if h else " 판서 저장"); self.sv.setIcon(QIcon() if h else icon("save")); self.sv.setStyleSheet("font-size:10px;padding:0;min-width:26px" if h else "font-size:11px")  # 가로 배열: 글자를 세로 한 줄로 세움
        self.pal.cfg.setValue("tool_horz", "1" if h else "0")
        self.adjustSize(); self.resize(self.sizeHint()); self.apply_scale()
        if self.isVisible():
            scr = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).geometry()
            self.move(max(scr.left(), min(self.x(), scr.right() - self.width() + 1)), max(scr.top(), min(self.y(), scr.bottom() - self.height() + 1)))

    def pick_scope(self):  # 판서를 어느 모니터에 적용할지
        def setsc(i, label): self.b.set_scope(i); self.scope_btn.setText(label); self.front()
        here = self.b.overlay_at(self.geometry().center()); hi = self.b.ovs.index(here) if here in self.b.ovs else 0
        items = [("전체 모니터", lambda: setsc(None, "전체"), None),
                 ("이 도구가 있는 모니터만", lambda: setsc(hi, f"{hi + 1}번"), None)]
        items += [(f"모니터 {i + 1} ({sc.geometry().width()}x{sc.geometry().height()})", lambda i=i: setsc(i, f"{i + 1}번"), None)
                  for i, sc in enumerate(QApplication.screens())]
        menu_at(self.scope_btn, items, above=True)

    def ckey(self): return self.b.tool  # 도구마다 색을 따로 기억
    def set_color(self, col):
        self.b.color = QColor(col); self.tcol[self.ckey()] = QColor(col).name(); self.paint_colors()
        try:
            import json; self.pal.cfg.setValue("tool_colors", json.dumps(self.tcol))
        except Exception: pass
        try: self.pal.recbar.paint_color(QColor(col).name())
        except Exception: pass
    def paint_colors(self):
        try: self.refresh_cursor()
        except Exception: pass
        try: qc = self.b.color; self.pal.fx.cc = self.pal.fx.kc = (qc.red(), qc.green(), qc.blue())  # 포인터 원·클릭 점멸도 판서 색을 따라감
        except Exception: pass
        tint_tools(self.btns, self.tcol.get("pen", self.b.color.name()), self.tcol.get("marker", self.b.color.name()))
        for c, col, nm in zip(self.cbtns, PAGES[self.page], NAMES[self.page]):
            on = self.b.color.name().lower() == col.lower()  # 선택된 색은 흰 테두리
            c.setProperty("tip", nm); c.setStyleSheet(f"QPushButton{{background:{col};border:2px solid {'#ffffff' if on else '#2a3350'};border-radius:9px;padding:0;min-width:14px;min-height:14px}}QPushButton:hover{{border-color:#9fb0d6}}")
        if hasattr(self, "SCALE"): self.apply_scale()
    def turn(self, d): self.page = (self.page + d) % len(PAGES); self.paint_colors()
    def moveEvent(self, e):  # 필기도구를 옮기면 옆에 붙어 있는 크기·색 창도 같은 만큼 같이 이동
        super().moveEvent(e)
        try:
            sz = getattr(self, "sizes", None)
            if sz is not None and sz.isVisible() and e.oldPos() != e.pos(): sz.move(sz.pos() + (e.pos() - e.oldPos()))
        except Exception: pass
    def open_sizes(self):
        if not hasattr(self, "sizes"): self.sizes = SizePanel(self.pal)
        if self.sizes.isVisible(): self.sizes.hide(); return  # 열려 있을 때 다시 누르면 닫음 (✕ 로도 닫힘)
        self.sizes.move(self.x() + self.width() + 8, self.y()); self.sizes.show(); self.sizes.raise_()
    def apply_memory(self):  # 시작할 때 지금 도구(연필)의 기억된 색·굵기를 바로 적용
        k = self.b.tool
        if k in self.twid: self.b.width = self.twid[k]; self.wbtn.setText(str(self.b.width))
        if k in self.tcol: self.b.color = QColor(self.tcol[k])
        self.paint_colors()
    def set_width(self, w):  # 굵기(글씨 크기)는 도구마다 따로 기억
        self.b.width = w; self.twid[self.b.tool] = w; self.wbtn.setText(str(w)); self.front()
        try:
            import json; self.pal.cfg.setValue("tool_widths", json.dumps(self.twid))
        except Exception: pass
        try: self.pal.recbar.sync_width()
        except Exception: pass
    def pick_width(self):  # 선 두께 목록 (px 단위, 현재 값에 ✓ 표시): 1~32
        def setw(w):
            self.set_width(w)
        m = QMenu(self.wbtn); m.setStyleSheet("QMenu{background:#1e2633;color:white;border:1px solid #556}"
                                              "QMenu::item{padding:4px 22px 4px 26px}QMenu::item:selected{background:#3b82f6}")
        for w in (1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32):
            a = m.addAction(f"{w} px"); a.setCheckable(True); a.setChecked(int(self.b.width) == w); a.triggered.connect(lambda _=False, w=w: setw(w))
        scr = (QApplication.screenAt(self.wbtn.mapToGlobal(QPoint(0, 0))) or QApplication.primaryScreen()).geometry()
        pos = self.wbtn.mapToGlobal(self.wbtn.rect().bottomLeft() + QPoint(0, 4))
        if pos.y() + m.sizeHint().height() > scr.bottom(): pos = self.wbtn.mapToGlobal(self.wbtn.rect().topLeft() + QPoint(0, -m.sizeHint().height() - 4))  # 아래 자리가 없으면 위로
        m.exec(pos)
    def toggle_board(self):
        def setbg(bg):  # 도구 창이 있는 모니터만 적용
            self.b.set_bg(self.geometry().center(), bg)
            self.board_btn.setStyleSheet("background:#3b82f6" if bg else ""); self.front()
        o = self.b.overlay_at(self.geometry().center())
        if o is None: return
        if any(ov.bg for ov in self.b.ovs): self.close_board(); return  # 이미 떠 있으면 걷어냄
        self.b.wb_mark()
        if self.b.wb_global():  # 전체 모니터: 모니터 경계 없이 이어지는 하나의 화이트보드 (끌어서 여러 모니터에 걸칠 수 있음)
            g = o.geometry()
            if self.b.last_wg is not None: R = QRect(self.b.last_wg)
            else: w, h = int(g.width() * 0.7), int(g.height() * 0.7); R = QRect(g.x() + (g.width() - w) // 2, g.y() + (g.height() - h) // 2, w, h)
            self.b.sync_wb(R, o.last_bg or "#ffffff"); self.board_btn.setStyleSheet("background:#3b82f6"); self.front()
            if self.b.passing: self.pick(self.last if self.last != "pass" else "pen")
            return
        if o.last_bgrect is not None: r = QRect(o.last_bgrect)  # 지난번 크기·위치 그대로
        else:
            W, H = o.width(), o.height(); w, h = int(W * 0.7), int(H * 0.7)
            r = QRect((W - w) // 2, (H - h) // 2, w, h)  # 처음엔 화면의 70% 크기로 가운데에 바로 띄움
        o.bgrect = r; setbg(o.last_bg or "#ffffff")  # 지난번 보드 색 그대로
        if self.b.passing: self.pick(self.last if self.last != "pass" else "pen")  # 마우스 모드(클릭 통과)에서는 화이트보드를 끌거나 색을 바꿀 수 없으므로 그리기 모드로 전환
    def close_board(self):
        self.b.wb_restore()  # 화이트보드 위에 쓴 글씨도 같이 지움
        if self.b.wg is not None:
            self.b.last_wg = QRect(self.b.wg); self.b.wg = None
            for o in self.b.ovs: o.last_bg = o.bg or o.last_bg
        for o in self.b.ovs:
            if o.bg: o.last_bgrect = QRect(o.bgrect) if o.bgrect is not None else None; o.last_bg = o.bg
            o.bg = None; o.bgrect = None; o.bd = None; o.update()
        self.board_btn.setStyleSheet(""); self.front()

    def front(self):
        if QApplication.activePopupWidget() is not None: return  # 선택 목록/메뉴가 열려 있는 동안은 창을 끌어올리지 않음 (목록이 바로 닫히는 것 방지)
        # 아래→위 순서를 한 번에 적용: 판서 화면 < 필기도구 < 설정창 < 상단바 < 포인터·점멸·크기색·영역틀·녹화바·이름표 (하나씩 올리면 중간에 판서 화면이 상단바·설정창 위로 잠깐 올라와 떨림)
        p = self.pal; sz = self.sizes if hasattr(self, 'sizes') else None
        restack(list(self.b.ovs) + [self, p, p.bar, p.ptr, p.flash, sz, p.frame, p.recbar, hover().lab])  # 판서 화면도 맨 앞으로: 다른 모니터에서 끌어온 '항상 위' 창이 판서를 가로막지 못하게
    def refresh_cursor(self):  # 연필·형광펜을 고르면 그 모양 커서, 나머지 도구는 + 모양
        t = self.b.tool if not self.b.passing else None
        cur = tool_cursor(t, self.b.color) if t in ("pen", "marker") else QCursor(Qt.CrossCursor)
        for ov in self.b.ovs:
            ov.setCursor(cur)
            try:
                if ov.underMouse(): QCursor.setPos(QCursor.pos())  # 마우스가 판서 화면 위에 있어도 커서 모양을 바로 갱신
            except Exception: pass
    def pick(self, k):
        for key, bt in self.btns.items(): bt.setChecked(key == k)
        if k not in ("spot", "laser", "pass") and self.fxmode in ("spot", "laser"):  # 그리기 도구를 고르면 스포트라이트/레이저는 해제
            self.fxb[self.fxmode].setChecked(False); self.fxmode = None
        if k == "pass":
            self.b.set_pass(True); self.pal.info.setText(f"마우스 모드 (조작 가능) - 다시 그리기: {hk('mode')}")
        else:
            o = self.b.tool  # 떠나는 도구의 지금 색·굵기를 기억해 둠 (한 번도 직접 안 골랐어도 다른 도구 값이 덮어쓰지 않게)
            if o not in ("spot", "laser", "pass"):
                self.twid.setdefault(o, int(self.b.width)); self.tcol.setdefault(o, self.b.color.name())
            self.last = k; self.b.tool = k; self.b.set_pass(False)
            if k in self.twid:  # 도구마다 따로 기억한 굵기 불러오기
                self.b.width = self.twid[k]; self.wbtn.setText(str(self.b.width))
                try: self.pal.recbar.sync_width()
                except Exception: pass
            if self.ckey() in self.tcol: self.b.color = QColor(self.tcol[self.ckey()]); self.paint_colors()  # 도구마다 따로 기억한 색 불러오기
            try: self.pal.recbar.paint_color(self.b.color.name())
            except Exception: pass
            self.pal.info.setText(f"판서 중 - 마우스: {hk('mode')}/우클릭/↖ · 취소 {hk('undo')} · 다시 {hk('redo')} · 끄기 {hk('off')}")
        self.refresh_cursor()
        for ov in self.b.ovs: ov.update(); ov.repaint()  # 도구가 바뀌면 스포트라이트 등 잔상을 바로 지움
        self.front()
    def set_fx(self, name):  # 레이저/스포트라이트/포인터/점멸 중 하나만 켜짐
        old = self.fxmode; new = None if old == name else name; self.fxmode = new
        for n, bt in self.fxb.items(): bt.blockSignals(True); bt.setChecked(n == new); bt.blockSignals(False)
        if new != "pointer": self.pal.set_pointer(False)  # 선택한 1가지만 남기고 나머지는 확실히 끔
        if new != "flash": self.pal.set_flash(False)
        if new == "pointer": self.pal.set_pointer(True)
        if new == "flash": self.pal.set_flash(True)
        if new in ("spot", "laser"):
            if old not in ("spot", "laser"): self.before = self.last if not self.b.passing and getattr(self, "last", "pen") not in ("spot", "laser") else getattr(self, "before", "pen")
            self.pick(new)
        elif new is None: self.pick("pass")  # 어떤 효과든 해제하면 마우스로 돌아감
        elif old in ("spot", "laser"):  # 스포트라이트/레이저에서 포인터·점멸로 바꾸면 이전 효과를 끄고 원래 도구로 (안 그러면 겹쳐 남음)
            bf = getattr(self, "before", "pen"); self.pick(bf if bf not in ("spot", "laser") else "pen")
    def toggle_mode(self):  # 단축키: 그리기 <-> 마우스
        self.pick(self.last if self.b.passing else "pass")
    def reset_state(self):  # 닫을 때 항상 초기값(마우스 선택)으로
        self.fxmode, self.last, self.before = None, "pen", "pen"
        for bt in self.fxb.values(): bt.blockSignals(True); bt.setChecked(False); bt.blockSignals(False)
        self.pal.set_pointer(False); self.pal.set_flash(False)
        for key, bt in self.btns.items(): bt.setChecked(key == "pass")
        for key, bt in self.pal.recbar.btns.items(): bt.setChecked(key == "pass")
        self.b.tool = "pen"; self.b.set_pass(True)
        self.b.clear()  # 이전에 그린 것도 모두 지움
        for ov in self.b.ovs: ov.bg = None; ov.bgrect = None; ov.bd = None; ov.update()  # 화이트보드/칠판 배경도 원래대로
        self.board_btn.setStyleSheet("")
    def close_tools(self):
        self.reset_state()
        if hasattr(self, 'sizes'): self.sizes.hide()
        self.b.hide(); self.hide()
    def mousePressEvent(self, e): self.drag = e.globalPosition().toPoint() - self.pos()
    def mouseMoveEvent(self, e):
        if self.drag is not None: clamp_move(self, e.globalPosition().toPoint(), self.drag)
    def mouseReleaseEvent(self, e): self.drag = None
    def keep_front(self):  # 판서 화면이 위를 덮지 않도록 주기적으로 맨 앞으로
        if PAUSE_FRONT: return
        if self.isVisible() and any(o.isVisible() for o in self.b.ovs): self.front()
    def showEvent(self, e):
        hide_from_capture(self)  # 도구 창은 녹화에 안 찍힘
        if not hasattr(self, "keep"): self.keep = QTimer(self); self.keep.timeout.connect(self.keep_front)
        self.keep.start(150)
    def hideEvent(self, e):
        if hasattr(self, "keep"): self.keep.stop()


def reveal(path):  # 저장된 파일이 선택된 상태로 탐색기 폴더를 엶 (Windows)
    if not WIN: return
    try:
        import subprocess; subprocess.Popen(["explorer", "/select," + os.path.normpath(path)])
    except Exception: pass


PAUSE_FRONT = False  # 입력창이 떠 있는 동안은 막대들이 맨 앞으로 올라오지 않음 (클릭이 먹히도록)


def ask_text(pos=None, w=4, color=None, parent=None):  # 클릭한 자리에 바로 글씨를 쓰는 입력칸: Enter 줄바꿈, 빈 곳 클릭 확정, Esc 취소 -> (글자, 확인여부, 선 굵기값(글씨 크기))
    global PAUSE_FRONT
    from PySide6.QtWidgets import QPlainTextEdit
    from PySide6.QtCore import QEventLoop
    c = QColor(color) if color is not None else QColor("#ff2d2d")
    f = QFont("Malgun Gothic", 10 + w * 2); fm = QFontMetrics(f)
    e = QPlainTextEdit(parent); e.setLineWrapMode(QPlainTextEdit.NoWrap); e.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff); e.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    e.setFont(f)
    pl = e.palette(); pl.setColor(pl.ColorRole.Highlight, QColor(0, 0, 0, 0)); pl.setColor(pl.ColorRole.HighlightedText, c); e.setPalette(pl)  # 한글 조합 중 글자 뒤 검은 칸 없음
    if parent is not None:  # 캡처 화면 안에 직접: 배경 없이 얇은 네모 선만 (글자는 쓰는 대로 보임)
        e.setStyleSheet("QPlainTextEdit{background:transparent;color:%s;border:1px dashed %s;padding:0 3px;selection-background-color:transparent;selection-color:%s}" % (c.name(), c.name(), c.name()))
    else:  # 판서 화면 위: 별도 창 (바탕은 어두운 회색, 글자색이 검정류면 흰 바탕)
        e.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        e.setAttribute(Qt.WA_TranslucentBackground)  # 바탕은 거의 투명(알파 3)으로 매번 새로 칠해, 글자를 지워도 이전 글자 자국이 남지 않게 함
        e.setStyleSheet("QPlainTextEdit{background:rgba(255,255,255,3);color:%s;border:1px dashed %s;padding:0 3px;selection-background-color:transparent;selection-color:%s}" % (c.name(), c.name(), c.name()))
    p0 = pos if pos is not None else QCursor.pos()
    if parent is not None: lp = parent.mapFromGlobal(p0); room = max(80, parent.width() - lp.x() - 4)
    else: lp = p0; room = max(80, (QApplication.screenAt(p0) or QApplication.primaryScreen()).geometry().right() - p0.x() - 4)
    def fit():  # 글자 수·줄 수에 맞춰 칸 크기 조절
        ls = e.toPlainText().split("\n"); e.setFixedWidth(min(room, max(80, max(fm.horizontalAdvance(x) for x in ls) + 30))); e.setFixedHeight(fm.lineSpacing() * len(ls) + 8)
    fit(); e.textChanged.connect(fit)
    rp = QTimer(e); rp.timeout.connect(lambda: e.viewport().update()); rp.start(30)  # 한글 조합 중 글자 뒤 검은 칸이 처음 폭 그대로 남지 않도록 계속 다시 그림
    e.move(lp.x() - 4, lp.y() - fm.ascent() - 5)  # 글씨 기준선이 클릭한 자리에 오도록
    res, loop = [False], QEventLoop()
    class K(QObject):
        def eventFilter(self, o, ev):
            t = ev.type()
            if t == QEvent.KeyPress and o is e and ev.key() == Qt.Key_Escape: loop.quit(); return True
            if t == QEvent.MouseButtonPress and isinstance(o, QWidget):
                inside = e.rect().contains(e.mapFromGlobal(ev.globalPosition().toPoint()))
                if not inside:  # 빈 곳(입력칸 밖)을 누르면 확정
                    res[0] = True; loop.quit()
                    return o.window() is (parent.window() if parent is not None else None) or isinstance(o.window(), Overlay)  # 그림 화면 위 클릭은 새 글씨가 안 시작되게 삼킴, 도구 막대 클릭은 그대로 통과
            return False
    k = K(e); QApplication.instance().installEventFilter(k)
    PAUSE_FRONT = True
    e.show(); e.raise_(); (parent.activateWindow() if parent is not None else e.activateWindow()); e.setFocus()
    up = QTimer(e); up.timeout.connect(lambda: ((parent.activateWindow() if parent is not None else e.activateWindow()), e.raise_(), e.setFocus()) if not e.hasFocus() else None); up.start(120)
    try: loop.exec()
    finally: PAUSE_FRONT = False; up.stop(); QApplication.instance().removeEventFilter(k); txt = e.toPlainText().rstrip(); e.hide(); e.deleteLater()
    return txt, res[0], w


class Toast(QLabel):  # 화면 아래쪽에 잠깐 뜨는 알림 (클릭 방해 없음, 자동으로 사라짐)
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setStyleSheet("background:#1b2130;color:white;border:1px solid #3a4562;border-radius:8px;padding:12px 18px;font-size:14px")
        self.t = QTimer(self); self.t.setSingleShot(True); self.t.timeout.connect(self.hide)

    def show_msg(self, text, ms=5000):
        self.setText(text); self.adjustSize(); g = (QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()).geometry()
        self.move(g.x() + (g.width() - self.width()) // 2, g.y() + g.height() - self.height() - 80); self.show(); self.raise_(); self.t.start(ms)


_TOAST = None
def toast(text, ms=5000):
    global _TOAST
    if _TOAST is None: _TOAST = Toast()
    _TOAST.show_msg(text, ms)


def alert(title, text):  # 판서 화면에 가려지지 않는 오류 창
    m = QMessageBox(QMessageBox.Critical, title, text); m.setWindowFlag(Qt.WindowStaysOnTopHint); m.exec()


class AutoStopPop(QWidget):  # 녹화 자동 종료 설정 작은 창: 체크 + 시간 + 분 (바꾸면 바로 저장)
    def __init__(self, bar):
        super().__init__(bar, Qt.Popup); self.bar = bar; cfg = bar.pal.cfg
        self.setAttribute(Qt.WA_TranslucentBackground); self.setStyleSheet("QWidget{background:transparent;color:white;font-size:13px}QSpinBox{background:rgba(20,16,40,0.55);border:1px solid rgba(255,255,255,0.3);padding:3px;min-width:78px}"
                           "QCheckBox::indicator{width:15px;height:15px;border:1px solid rgba(255,255,255,0.8);border-radius:3px;background:rgba(20,16,40,0.55)}QCheckBox::indicator:checked{background:#3b82f6}")
        v = QVBoxLayout(self); v.setContentsMargins(12, 10, 12, 10); v.setSpacing(6)
        self.on = QCheckBox(); top = QHBoxLayout(); top.setSpacing(8); top.addWidget(self.on); top.addStretch(1)
        cl = QPushButton("✕"); cl.setCursor(Qt.PointingHandCursor); cl.setFixedSize(24, 24); cl.setToolTip("창 닫기")
        cl.setStyleSheet("QPushButton{background:rgba(20,16,40,0.55);color:white;border:1px solid rgba(255,255,255,0.45);border-radius:6px;font-size:13px;padding:0 0 2px 0}QPushButton:hover{background:rgba(255,255,255,0.25)}")
        cl.clicked.connect(self.close); top.addWidget(cl); v.addLayout(top)  # 바깥을 눌러도 닫히지만, 모르는 분을 위한 닫기 버튼
        h = QHBoxLayout(); self.h, self.m = QSpinBox(), QSpinBox(); self.h.setRange(0, 23); self.h.setSuffix(" 시간"); self.m.setRange(0, 59); self.m.setSuffix(" 분"); h.addWidget(self.h); h.addWidget(self.m); v.addLayout(h)
        t = QLabel("일시정지한 시간은 세지 않습니다"); t.setStyleSheet("color:#e8d8f4;font-size:11px;background:transparent"); v.addWidget(t)
        try: self.h.setValue(int(cfg.value("autostop_h", 1))); self.m.setValue(int(cfg.value("autostop_m", 0)))
        except Exception: self.h.setValue(1); self.m.setValue(0)
        self.on.setChecked(str(cfg.value("autostop_on", "false")).lower() == "true")
        self.on.toggled.connect(self.save); self.h.valueChanged.connect(self.save); self.m.valueChanged.connect(self.save); self.sync_en()
    def paintEvent(self, _):  # 막대·설정창과 같은 보라 → 분홍 → 보라 배경 + 밝은 테두리
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(grad_brush(r)); p.setPen(QPen(QColor(255, 255, 255, 110), 1)); p.drawRoundedRect(r, 8, 8)
    def retitle(self): self.on.setText("⏱ 녹화 자동 종료 (" + ("지금부터" if getattr(self.bar, "recording", False) else "녹화 시작 후") + ")")
    def showEvent(self, e): self.retitle(); super().showEvent(e)  # 녹화 중에 열면 "지금부터", 녹화 전이면 "녹화 시작 후"
    def sync_en(self): self.h.setEnabled(self.on.isChecked()); self.m.setEnabled(self.on.isChecked())
    def save(self, *_):
        cfg = self.bar.pal.cfg; self.sync_en()
        cfg.setValue("autostop_on", self.on.isChecked()); cfg.setValue("autostop_h", self.h.value()); cfg.setValue("autostop_m", self.m.value()); self.bar.paint_timer(); self.bar.pal.autostop_changed()

class AutoStopTag(QWidget):  # 녹화 영역(녹화창) 오른쪽 위 구석에 뜨는 표시: 자동 종료까지 남은 시간 (클릭 안 받음, 영상에 안 찍힘)
    def __init__(self, color="#8ec5ff"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.color = color; self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_ShowWithoutActivating); self.text = ""; self.f = QFont("Malgun Gothic", 15); self.f.setBold(True)
    def set_owner(self, bar):  # 영역을 옮기거나 크기를 바꾸면 따라가도록 0.3초마다 위치를 다시 맞춤
        self.tm = QTimer(self); self.tm.timeout.connect(lambda: bar.update_tag() if self.isVisible() else None); self.tm.start(300)
    def set_text(self, t):
        if t != self.text: self.text = t; self.resize(QFontMetrics(self.f).horizontalAdvance(t) + 32, 38); self.update()
    def showEvent(self, e):
        super().showEvent(e)
        if WIN:
            try: ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x11 if EXCL else 0)  # 항상 녹화·캡처에서 제외
            except Exception: pass
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen); p.setBrush(QColor(20, 26, 42, 215)); p.drawRoundedRect(QRectF(self.rect()), 14, 14)
        p.setPen(QColor(self.color)); p.setFont(self.f); p.drawText(self.rect(), Qt.AlignCenter, self.text)


TOOL_SCALE = [100]  # 판서 도구창 크기(%). 설정창에서 따로 70~150 으로 바꿈 (녹화·캡처 막대와는 별개)
BAR_SCALE = [100]  # 녹화 막대·캡처 편집 막대 크기(%). 설정창에서 70~120 으로 바꿈 (100 = 기본)
_PXRE = re.compile(r"(\d+(?:\.\d+)?)px")
def _scss(css, f): return _PXRE.sub(lambda m: "%dpx" % max(1, int(round(float(m.group(1)) * f))), css)

def _lays(l):
    yield l
    for i in range(l.count()):
        sub = l.itemAt(i).layout()
        if sub is not None: yield from _lays(sub)

def rescale_bar(bar):  # 막대(와 그 안의 모든 위젯)의 크기·간격·글자·아이콘·구분선을 BAR_SCALE 비율로 맞춤. 몇 번을 불러도 기준값에서 다시 계산하므로 겹쳐 커지지 않음
    f = getattr(bar, "SCALE", BAR_SCALE)[0] / 100.0  # 판서 도구창은 자기 비율(TOOL_SCALE)을 따로 씀
    st = bar.__dict__.setdefault("_sc", {"w": {}, "ap": {}, "lay": {}, "base": {}, "out": {}})
    sc = lambda v: v if v <= 0 or v >= 100000 else int(round(v * f))
    ws = [bar] + bar.findChildren(QWidget)
    for w in ws:
        try:
            if isinstance(w, DivLine):
                if w not in st["w"]: st["w"][w] = w.L
                w.L = max(6, int(round(st["w"][w] * f))); w.set_vertical(False); continue
            if isinstance(w, QPushButton):  # 아이콘 크기: 기준값에서 계산 (코드가 새로 정한 값이면 그것이 새 기준)
                ci, ai = w.iconSize(), st["ap"].get(("i", w))
                if ai is None or ci != ai: st["w"][("i", w)] = ci
                bi = st["w"][("i", w)]
                if bi.width() > 0: w.setIconSize(QSize(max(6, int(round(bi.width() * f))), max(6, int(round(bi.height() * f)))))
                st["ap"][("i", w)] = w.iconSize()
            if w.minimumSize() == w.maximumSize() and not w.property("noscale") and "-width" not in w.styleSheet():  # 코드가 크기를 딱 고정한 위젯만 (나머지 크기는 스타일시트의 px 로 정해지며 아래에서 같이 조절됨)
                cs, as_ = w.minimumSize(), st["ap"].get(("s", w))
                if as_ is None or cs != as_: st["w"][("s", w)] = cs
                bs = st["w"][("s", w)]; w.setFixedSize(sc(bs.width()), sc(bs.height())); st["ap"][("s", w)] = w.minimumSize()
            css = w.styleSheet()
            if css and css != st["out"].get(w):  # 코드가 새로 정한 스타일 → 이것이 새 기준값
                st["base"][w] = css
            if w in st["base"]:
                new = _scss(st["base"][w], f)
                if w.styleSheet() != new: w.setStyleSheet(new)
                st["out"][w] = new
            for l in _lays(w.layout()) if w.layout() is not None else []:
                lb = st["lay"].get(l)
                if lb is None:
                    m = l.contentsMargins(); lb = st["lay"][l] = (m.left(), m.top(), m.right(), m.bottom(), l.spacing())
                l.setContentsMargins(*(int(round(v * f)) for v in lb[:4])); l.setSpacing(int(round(lb[4] * f)) if lb[4] >= 0 else lb[4])
        except RuntimeError: pass
    if bar.layout() is not None: bar.layout().activate()
    if hasattr(bar, "fit"): bar.fit()
    else: bar.adjustSize()
    bar.updateGeometry()


class RecBar(BarBase):  # 녹화 중에 상단바 아래로 뜨는 간단한 막대: 녹화시간 / 끝내기 / 간단 그리기 도구
    NAMES = [("빨강", "#ff0000"), ("주황", "#ff8800"), ("노랑", "#ffff00"), ("초록", "#00dd00"), ("하늘", "#00dddd"),
             ("파랑", "#0088ff"), ("보라", "#8800ff"), ("흰색", "#ffffff"), ("검정", "#000000")]

    def __init__(self, pal):
        super().__init__(); self.pal = pal
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating); style_bar(self)
        self.setStyleSheet(BAR_CSS + "QPushButton{min-width:26px;min-height:26px;padding:0 3px}")
        outer = QHBoxLayout(self); outer.setContentsMargins(6, 4, 8, 4); outer.setSpacing(6); self.btns = {}  # [접기 화살표] | 1번(그리기 도구 두 줄) | 2번(녹화·소리·닫기 한 줄)
        self.blk1, self.blk2 = QWidget(self), QWidget(self)
        v1 = QVBoxLayout(self.blk1); v1.setContentsMargins(0, 0, 0, 0); v1.setSpacing(2); row1, row2 = QHBoxLayout(), QHBoxLayout(); row1.setSpacing(2); row2.setSpacing(2); v1.addLayout(row1); v1.addLayout(row2)
        r = QHBoxLayout(self.blk2); r.setContentsMargins(0, 0, 0, 0); r.setSpacing(2); h = r
        self.d1, self.d2 = DivLine(44), DivLine(44)  # 메인 상단바와 같은 흰 구분선
        self.t = QLabel("● 00:00"); self.t.setStyleSheet("font-weight:bold;color:#ff5c5c;font-size:14px;padding:0 6px"); h.addWidget(self.t)
        self.go = QPushButton("● 녹화"); self.go.setStyleSheet("QPushButton{background:#d63a3a;font-weight:bold;padding:0 10px;min-width:72px}QPushButton:hover{background:#ef4b4b}")
        self.go.clicked.connect(pal.toggle_rec); self.go.setFocusPolicy(Qt.NoFocus); self.go.setMinimumWidth(int(84 * BAR_SCALE[0] / 100)); h.addWidget(self.go); h.addWidget(DivLine())
        self.tmb = QPushButton(); self.tmb.setIcon(icon("timer")); self.tmb.setIconSize(QSize(18, 18)); self.tmb.setFocusPolicy(Qt.NoFocus); self.tmb.setCheckable(True)
        self.tmb.clicked.connect(self.open_timer)  # ⏱ 녹화 자동 종료 시간 정하기 (켜 두면 밝게 표시)
        self.pz = QPushButton(); self.pz.setIcon(icon("pause")); self.pz.setIconSize(QSize(18, 18)); self.pz.setFocusPolicy(Qt.NoFocus)
        self.pz.setToolTip("일시정지 / 계속"); self.pz.clicked.connect(pal.toggle_pause); h.addWidget(self.pz); self.pzdiv = DivLine(); h.addWidget(self.pzdiv)  # 일시정지 뒤 구분선 (일시정지가 안 보일 땐 같이 숨김)
        def sep(): f = DivLine(); h.addWidget(f); return f
        def add(txt, tip, tool=None, fn=None):
            bt = QPushButton(txt); bt.setToolTip(tip); bt.setFocusPolicy(Qt.NoFocus); glyph_icon(bt, txt); h.addWidget(bt)
            if tool: bt.setCheckable(True); bt.clicked.connect(lambda _, k=tool: self.pick(k)); self.btns[tool] = bt
            else: bt.clicked.connect(fn)
        add("↖", "마우스로 돌아가기", "pass"); self.btns["pass"].setIcon(icon("mouse")); sep(); h.addWidget(self.tmb)  # ↖ 는 ● 녹화 바로 옆(녹화 조작 묶음), 그 다음 구분선 뒤에 ⏱ · 소리 · 마이크(녹화 전 설정 묶음)
        self.tg = QPushButton(); self.tg.setFocusPolicy(Qt.NoFocus); self.tg.setStyleSheet("QPushButton{min-width:22px;max-width:22px;min-height:26px;padding:0;background:rgba(255,255,255,0.20);border:1px solid rgba(255,255,255,0.40);border-radius:6px}QPushButton:hover{background:rgba(255,255,255,0.34)}")  # 그리기 도구 접기/펴기
        self.tg.clicked.connect(self.toggle_fold)
        for n, (ic, k, tip) in enumerate([("✏", "pen", "펜"), ("▬", "marker", "형광펜"), ("➚", "arrow", "화살표"), ("↔", "darrow", "양방향 화살표"), ("┄", "dash", "점선"), ("□", "rect", "사각형"),
                           ("○", "circle", "원"), ("①", "stamp", "숫자 도장"), ("▦", "mosaic", "모자이크 (가리기)"), ("T", "text", "텍스트"), ("⌫", "eraser", "지우개")]):
            h = row1 if n < 8 else row2; add(ic, tip, k)
        self.cb = QPushButton(); self.cb.setFocusPolicy(Qt.NoFocus); self.cb.setToolTip("색 고르기"); self.cb.clicked.connect(self.pick_color); h.addWidget(self.cb)
        self.wb = QPushButton(); self.wb.setFocusPolicy(Qt.NoFocus); self.wb.setToolTip("선 굵기 (눌러서 고르기)"); self.wb.setStyleSheet("min-width:54px"); self.wb.clicked.connect(self.pick_width); h.addWidget(self.wb)
        self.sync_width()
        self.paint_color("#ff0000")
        add("↶", "되돌리기 (Ctrl+Z)", None, pal.board.undo); add("↷", "다시 하기 (Ctrl+Y)", None, pal.board.redo)
        row1.addStretch(1); row2.addStretch(1); h = r
        self.draw_ws = [self.blk1, self.d2]  # 그리기 도구 묶음(1번): 펜~지우개·색·굵기·되돌리기/다시하기
        for w in (self.tg, self.d1, self.blk1, self.d2, self.blk2): outer.addWidget(w)
        def tog(kind, tip):
            bt = QPushButton(); bt.setIcon(icon(kind)); bt.setIconSize(QSize(18, 18)); bt.setCheckable(True); bt.setFocusPolicy(Qt.NoFocus); bt.setToolTip(tip); h.addWidget(bt); return bt
        self.sbtn = tog("speaker", "컴퓨터 소리 녹음 (눌러서 켜기/끄기)"); self.mbtn = tog("mic", "마이크 녹음 (눌러서 켜기/끄기)")
        self.mmenu = QPushButton(); self.mmenu.setIcon(icon("tri_d")); self.mmenu.setIconSize(QSize(10, 10)); self.mmenu.setFocusPolicy(Qt.NoFocus)
        self.mmenu.setToolTip("마이크 고르기"); self.mmenu.setStyleSheet("QPushButton{min-width:14px;max-width:14px;padding:0}"); h.addWidget(self.mmenu)
        self.sbtn.clicked.connect(lambda: pal.asys.setChecked(self.sbtn.isChecked()))
        self.mbtn.clicked.connect(lambda: pal.amic.setChecked(self.mbtn.isChecked()))
        self.mmenu.clicked.connect(self.pick_mic)
        self.sep2 = DivLine(); h.addWidget(self.sep2)
        self.x = QPushButton("✕"); self.x.setToolTip("영역 취소"); self.x.setFocusPolicy(Qt.NoFocus); glyph_icon(self.x, "✕"); self.x.clicked.connect(lambda: self.hide_all() if self.done else pal.cancel_region()); h.addWidget(self.x)
        self.fold = QPushButton("  폴더 가기"); self.fold.setIcon(icon("save")); self.fold.setIconSize(QSize(18, 18)); self.fold.setFocusPolicy(Qt.NoFocus)
        self.fold.setStyleSheet("QPushButton{background:#3b82f6;font-weight:bold;padding:0 10px;min-width:88px}QPushButton:hover{background:#5a98ff}")
        self.fold.setToolTip("저장된 녹화 파일이 선택된 폴더 열기"); self.fold.clicked.connect(self.open_folder); h.addWidget(self.fold); self.fold.hide()
        self.cpy = QPushButton("  복사"); self.cpy.setIcon(icon("copy")); self.cpy.setIconSize(QSize(18, 18)); self.cpy.setFocusPolicy(Qt.NoFocus)
        self.cpy.setStyleSheet("QPushButton{background:#3b82f6;font-weight:bold;padding:0 10px;min-width:64px}QPushButton:hover{background:#5a98ff}")
        self.cpy.setToolTip("저장된 녹화 파일을 복사 (붙여넣기 Ctrl+V 로 채팅·폴더 등에 붙임)"); self.cpy.clicked.connect(self.copy_file); h.addWidget(self.cpy); self.cpy.hide()
        self.done, self.file = False, None
        self.parts = [self.tg, self.d1, self.blk1, self.d2] + [r.itemAt(i).widget() for i in range(r.count()) if r.itemAt(i).widget() not in (self.t, self.x, self.sep2, self.fold, self.cpy)]
        self.t.hide(); hover().attach(self); self.drag = None; self.manual = False; self.sync()
        self.folded = str(pal.cfg.value("rec_draw_fold", "1")) in ("1", "true", "True"); self.apply_fold()
        self.keep = QTimer(self); self.keep.timeout.connect(lambda: None if PAUSE_FRONT else pal.tools.front())

    def tag_text(self):
        pal = self.pal; sec = pal.autostop_sec()
        if getattr(self, "done", False) or getattr(self, "pend", False) or sec <= 0: return ""
        if getattr(self, "recording", False):
            sec = max(0, getattr(pal, "limit", 0) - pal.sec); sec = (sec + 59) // 60 * 60  # 남은 시간 (분 단위로 올림: 마지막 1분은 00 : 01)
        return "자동녹화종료 : %02d : %02d" % (sec // 3600, sec % 3600 // 60)
    def time_text(self):  # 녹화 시간 (녹화 중에만) - 제어창이 아니라 녹화창 왼쪽 아래에 표시
        if getattr(self, "done", False) or getattr(self, "pend", False) or not getattr(self, "recording", False): return ""
        n = self.pal.sec; mk = "⏸" if self.pal.pause_ev.is_set() else "●"; return "%s %02d:%02d" % (mk, n // 60, n % 60) if n < 3600 else "%s %d:%02d:%02d" % (mk, n // 3600, n % 3600 // 60, n % 60)
    def put_tag(self, attr, text, color, left):  # 녹화창 구석(오른쪽 위=자동종료 / 왼쪽 아래=녹화 시간) 안쪽에 표시. 영역이 없으면 막대 밑
        if not text or not self.isVisible():
            if hasattr(self, attr): getattr(self, attr).hide()
            return
        if not hasattr(self, attr):
            tg = AutoStopTag(color); tg.set_owner(self); setattr(self, attr, tg)
        tg = getattr(self, attr); tg.set_text(text); fr = self.pal.frame
        if fr.isVisible():
            r = fr.rect_now(); g = (QApplication.screenAt(r.center()) or QApplication.primaryScreen()).geometry()
            x = r.left() + 6 if left else r.right() + 1 - tg.width() - 6
            x = max(g.left(), min(x, g.right() + 1 - tg.width())); y = max(g.top(), min(r.bottom() + 1 - tg.height() - 6, g.bottom() + 1 - tg.height()))
            if not left: y = max(g.top(), min(r.top() + 6, g.bottom() + 1 - tg.height()))  # 자동 종료 표시는 오른쪽 위 (오른쪽 아래는 웹캠 자리)
        else:
            g = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).geometry(); y = self.geometry().bottom() + 4
            if y + tg.height() > g.bottom(): y = self.geometry().y() - tg.height() - 4
            x = self.geometry().x() if left else self.geometry().right() + 1 - tg.width()
            x = max(g.left(), min(x, g.right() + 1 - tg.width()))
        tg.move(x, y)
        if not tg.isVisible(): tg.show()
        tg.raise_()
    def update_tag(self):
        self.put_tag("tag", self.tag_text(), "#8ec5ff", False); self.put_tag("ttag", self.time_text(), "#ff7b7b", True)
    def moveEvent(self, e): super().moveEvent(e); self.update_tag()
    def resizeEvent(self, e): super().resizeEvent(e); self.update_tag()
    def showEvent(self, e): super().showEvent(e); self.update_tag()
    def hideEvent(self, e):
        super().hideEvent(e)
        for a in ("tag", "ttag"):
            if hasattr(self, a): getattr(self, a).hide()
    def paint_timer(self):  # ⏱ 버튼 표시: 켜져 있으면 눌린(밝은) 모양 + 설명에 정한 시간
        on = self.pal.autostop_sec() > 0; self.tmb.blockSignals(True); self.tmb.setChecked(on); self.tmb.blockSignals(False)
        sec = self.pal.autostop_sec(); rec = getattr(self, "recording", False)
        self.update_tag(); self.tmb.setToolTip(("녹화 자동 종료: %s %d시간 %d분 %s" % ("지금부터" if rec else "시작 후", sec // 3600, sec % 3600 // 60, "뒤") if on else "녹화 자동 종료 시간 정하기 (지금은 꺼짐)") + " · 눌러서 바꾸기")
    def open_timer(self):
        self.paint_timer()
        if not hasattr(self, "tpop"): self.tpop = AutoStopPop(self)
        pp = self.tpop; pp.retitle(); pp.ensurePolished(); pp.layout().activate(); pp.setFixedSize(pp.sizeHint()); g = (QApplication.screenAt(self.tmb.mapToGlobal(QPoint(0, 0))) or QApplication.primaryScreen()).geometry()
        bx = self.geometry().right() + 1 - pp.width(); y = self.geometry().bottom() + 4  # 자동 종료 창의 오른쪽 끝선을 녹화 막대의 오른쪽 끝선에 맞춤 (막대 바로 밑, 막대를 가리지 않게)
        if y + pp.height() > g.bottom(): y = self.y() - pp.height() - 4  # 아래에 자리가 없을 때만 막대 위로
        bx = max(g.left(), min(bx, g.right() + 1 - pp.width())); pp.move(bx, y); pp.show()
        if pp.pos() != QPoint(bx, y): pp.move(bx, y)  # 창이 뜰 때 몇 px 밀리는 경우를 바로잡아 오른쪽 끝선을 정확히 맞춤
    def fit(self):  # 막대를 권장 크기로 (adjustSize 는 접었을 때 높이가 안 줄어드는 일이 있어 직접 맞춤)
        self.setMinimumSize(0, 0); self.layout().invalidate(); self.layout().activate(); self.resize(self.sizeHint())
    def apply_fold(self):  # 그리기 도구(펜~지우개·색·굵기·되돌리기/다시하기)를 접기/펴기. ↖ 마우스로 돌아가기는 접어도 그대로 보임
        self.tg.setIcon(icon("tri_r" if self.folded else "tri_l")); self.tg.setIconSize(QSize(16, 16)); self.tg.setToolTip("그리기 도구 펴기" if self.folded else "그리기 도구 접기")
        if not getattr(self, "done", False):
            for w in self.draw_ws: w.setVisible(not self.folded)
        self.go.setStyleSheet("QPushButton{background:#d63a3a;font-weight:bold;padding:0 10px 2px 10px;min-width:72px;min-height:26px;border-radius:%dpx;margin:%s}QPushButton:hover{background:#ef4b4b}" % ((8, "1px 0") if self.folded else (12, "5px 2px")))  # 둥글게, 칸보다 살짝 작게
        self.go.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed if self.folded else QSizePolicy.Expanding)  # 펼치면 1번 묶음(두 줄) 높이에 꼭 맞게 늘어남
        rescale_bar(self)  # 설정창의 막대 크기(%) 적용
    def toggle_fold(self):
        self.folded = not self.folded; self.pal.cfg.setValue("rec_draw_fold", self.folded); self.apply_fold(); self.place(keep=True); self.pal.sync_fold()
    def sync(self):  # 설정 창의 소리/마이크 체크와 맞춤
        for b, cb in ((self.sbtn, self.pal.asys), (self.mbtn, self.pal.amic)): b.blockSignals(True); b.setChecked(cb.isChecked()); b.blockSignals(False)
    def pick_mic(self):  # 마이크 고르기 목록
        pal = self.pal; cur = pal.micsel.currentData() or ""; pal.fill_mics()
        items = [(("● " if cur == (pal.micsel.itemData(i) or "") else "    ") + pal.micsel.itemText(i), lambda i=i: pal.micsel.setCurrentIndex(i), None) for i in range(pal.micsel.count())]
        menu_at(self.mmenu, items)

    def set_paused(self, on):
        self.pz.setIcon(icon("tri_r" if on else "pause")); self.pz.setToolTip("계속 녹화" if on else "일시정지")

    def paint_color(self, col):
        try: tc = self.pal.tools.tcol; tint_tools(self.btns, tc.get("pen", col), tc.get("marker", col))  # 녹화 막대의 연필·형광펜 아이콘 몸통색
        except Exception: tint_tools(self.btns, col, col)
        self.cb.setStyleSheet(f"QPushButton{{background:{col};border:2px solid #6b7690;border-radius:9px;min-width:16px;max-width:16px;min-height:16px;max-height:16px}}")
        if getattr(self, "folded", None) is not None: rescale_bar(self)
    def sync_width(self): self.wb.setText("굵기 " + str(int(self.pal.board.width)))
    def pick_width(self):  # 판서 상단바와 같은 굵기 목록 (1~32px, 현재 값에 ✓)
        def setw(w):
            self.pal.tools.set_width(w)
        m = QMenu(self.wb); m.setStyleSheet("QMenu{background:#1e2633;color:white;border:1px solid #556}QMenu::item{padding:4px 22px 4px 26px}QMenu::item:selected{background:#3b82f6}")
        for w in (1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32):
            a = m.addAction(f"{w} px"); a.setCheckable(True); a.setChecked(int(self.pal.board.width) == w); a.triggered.connect(lambda _=False, w=w: setw(w))
        scr = (QApplication.screenAt(self.wb.mapToGlobal(QPoint(0, 0))) or QApplication.primaryScreen()).geometry()
        pos = self.wb.mapToGlobal(self.wb.rect().bottomLeft() + QPoint(0, 4))
        if pos.y() + m.sizeHint().height() > scr.bottom(): pos = self.wb.mapToGlobal(self.wb.rect().topLeft() + QPoint(0, -m.sizeHint().height() - 4))
        m.exec(pos)
    def pick_color(self):
        def setc(c):
            self.pal.tools.set_color(c)  # 판서 도구창·커서·이 막대 아이콘이 모두 같은 경로로 바로 바뀜
        menu_at(self.cb, [(n, lambda c=c: setc(c), c) for n, c in self.NAMES])
    def pick(self, k):
        for key, b in self.btns.items(): b.setChecked(key == k)
        self.pal.tools.pick(k)

    def state(self, recording):
        self.stop_blink(); self.lock_others(False); self.go.setMinimumWidth(int(84 * BAR_SCALE[0] / 100)); self.go.setCursor(Qt.ArrowCursor); self.go.setToolTip(""); self.t.setStyleSheet("font-weight:bold;color:#ff5c5c;font-size:14px;padding:0 6px")  # 녹화완료 깜박임 끝내고 녹화 시간 글씨로 되돌림
        self.done = False; self.fold.hide(); self.cpy.hide()
        for w in self.parts: w.show()
        self.x.setToolTip("영역 취소")
        self.pz.setVisible(recording); self.pzdiv.setVisible(recording); self.set_paused(False)
        for b in (self.sbtn, self.mbtn, self.mmenu): b.setEnabled(not recording)  # 녹화 중에는 소리 설정을 못 바꿈
        self.go.setText("■ 녹화중" if recording else "● 녹화"); self.recording = recording; self.tmb.setVisible(True); self.paint_timer(); self.t.setVisible(False); self.x.setVisible(not recording); self.sep2.setVisible(not recording)
        self.apply_fold(); self.fit()

    def lock_others(self, on):  # 녹화 끝낸 뒤 변환이 끝날 때까지 녹화 버튼 말고는 못 누르게 (모양은 그대로)
        for w in self.parts:
            if w is not self.go: w.setEnabled(not on)
        self.x.setEnabled(not on); self.pend = on
    def go_color(self, bg, fg="white"):  # 녹화 버튼 모양(둥근 틀·크기)은 그대로 두고 색만 바꿈
        base = self.go.styleSheet().split("/*C*/")[0]
        self.go.setStyleSheet(base + "/*C*/QPushButton,QPushButton:hover{background:%s;color:%s}" % (bg, fg))
    def show_pending(self):  # 녹화를 끝내면: 녹화 버튼 글씨가 [✔ 녹화완료] 로 바뀌고 이때만 깜박임 → 누르면 변환 시작
        self.recording = False; self.stop_blink(); self.pz.hide(); self.pzdiv.hide(); self.t.hide(); self.lock_others(True)
        self.go.setText("✔ 녹화완료"); self.go.setToolTip("누르면 영상을 변환해서 저장합니다"); self.go.setCursor(Qt.PointingHandCursor); self.go.setMinimumWidth(int(110 * BAR_SCALE[0] / 100))
        self.go_color("#1f9d55"); self.fit(); self.update_tag(); self.bn = 0; self.bt = QTimer(self); self.bt.timeout.connect(self.blink_step); self.bt.start(380)
    def show_converting(self):  # 눌렀을 때: 글씨만 [변환중] (뒤의 점이 계속 움직임 = 멈춘 게 아니라 작업 중) — [저장됨] 창이 뜰 때까지 유지, 깜박이지 않음
        self.stop_blink(); self.go.setText("변환중"); self.go.setToolTip("영상을 변환해서 저장하는 중입니다. 잠시만 기다려 주세요"); self.go.setCursor(Qt.ArrowCursor)
        self.go_color("#3b6fd6"); self.bn = 0; self.bt = QTimer(self); self.bt.timeout.connect(self.dots_step); self.bt.start(400)

    def show_done(self, path):  # 저장이 끝나면: [✔ 저장됨] [폴더 가기] [✕]
        self.file, self.done = path, True; self.stop_blink(); self.lock_others(False); self.pend = False
        for w in self.parts: w.hide()
        self.go.setCursor(Qt.ArrowCursor); self.t.setStyleSheet("font-weight:bold;color:#7dffb0;font-size:14px;padding:0 6px")
        self.t.setText("✔ 저장됨"); self.t.show(); self.fold.show(); self.cpy.show(); self.sep2.show(); self.x.show(); self.x.setToolTip("닫기")
        self.fit(); self.place(keep=True)

    def blink_step(self):  # [녹화완료] 깜박임 (이때만)
        self.bn += 1; (self.go_color("#1f9d55") if self.bn % 2 == 0 else self.go_color("rgba(31,157,85,0.25)", "rgba(255,255,255,0.45)"))
    def dots_step(self):  # [변환중] 뒤의 점이 하나씩 늘어남
        self.bn += 1; self.go.setText("변환중" + "." * (self.bn % 4))
    def stop_blink(self):
        bt = getattr(self, "bt", None)
        if bt is not None: bt.stop(); bt.deleteLater(); self.bt = None

    def copy_file(self):  # 저장된 녹화 파일을 파일로 복사 (탐색기에서 Ctrl+C 한 것과 같음 -> 채팅창·폴더 등에 붙여넣기). 막대는 그대로 둠 (✕ 를 눌러야 닫힘)
        try:
            if not self.file or not os.path.exists(self.file): toast("복사할 녹화 파일을 찾을 수 없습니다", 3000); return
            from PySide6.QtCore import QMimeData, QUrl
            md = QMimeData(); md.setUrls([QUrl.fromLocalFile(os.path.abspath(self.file))]); QApplication.clipboard().setMimeData(md)
            toast("녹화 파일 복사됨 (Ctrl+V 로 붙여넣기)", 2500)  # 막대는 그대로 둠 (✕ 를 눌러야 닫힘)
        except Exception as e: toast("복사 실패: %s" % e, 4000)

    def open_folder(self):  # 저장된 파일이 선택된 폴더를 열고 이 막대는 닫음
        reveal(self.file); self.hide_all()

    def place(self, keep=False):  # 녹화 영역 바로 아래(없으면 위)에 가운데 정렬 - 영상에 안 찍힘 (keep: 사용자가 옮긴 자리 유지)
        self.fit()
        if keep and self.manual and self.isVisible():
            g = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).geometry()
            self.move(max(g.left(), min(self.pos().x(), g.right() - self.width() + 1)), max(g.top(), min(self.pos().y(), g.bottom() - self.height() + 1)))
            self.raise_(); self.keep.start(150)
            if WIN and self.geometry().intersects(self.pal.frame.rect_now()):  # 영역 안으로 옮겼으면 녹화에서 제외
                try: ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x11 if EXCL else 0)
                except Exception: pass
            else: set_affinity(self)
            return
        self.manual = False; f = self.pal.frame.geometry(); scr = QApplication.screenAt(f.center()) or QApplication.primaryScreen(); g = scr.geometry()
        x = max(g.x(), min(f.x() + (f.width() - self.width()) // 2, g.right() - self.width())); inside = False
        if f.bottom() + 6 + self.height() <= g.bottom(): y = f.bottom() + 6
        elif f.y() - self.height() - 6 >= g.y(): y = f.y() - self.height() - 6
        else: x = g.x() + (g.width() - self.width()) // 2; y = g.y() + 8; inside = True  # 위·아래 모두 자리가 없으면(전체화면) 모니터 중앙 상단 (이때만 녹화에서 제외)
        self.move(x, y); self.show(); self.raise_(); self.keep.start(150)
        if WIN and inside:
            try: ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x11 if EXCL else 0)
            except Exception: pass
        else: set_affinity(self)
    def hide_all(self): self.keep.stop(); self.stop_blink(); self.hide()

    def mousePressEvent(self, e):  # 도구창 빈 곳을 잡고 끌면 테두리를 잡고 옮길 때처럼 영역+도구창이 함께 이동 (녹화 중엔 고정)
        f = self.pal.frame
        if e.button() == Qt.LeftButton: self.drag = (e.globalPosition().toPoint(), f.rect_now(), e.globalPosition().toPoint() - self.pos())
    def mouseMoveEvent(self, e):
        if self.drag is None: return
        g0, r0, boff = self.drag; f = self.pal.frame; r = QRect(r0); r.translate(e.globalPosition().toPoint() - g0)
        scr = (QApplication.screenAt(r0.center()) or QApplication.primaryScreen()).geometry()
        r.moveLeft(max(scr.left(), min(r.left(), scr.right() - r.width() + 1))); r.moveTop(max(scr.top(), min(r.top(), scr.bottom() - r.height() + 1)))
        if r == r0 or f.locked or not f.isVisible():  # 영역이 더 못 움직이거나(전체화면 등) 녹화 중: 도구창만 따로 이동
            self.manual = True; t = e.globalPosition().toPoint() - boff
            self.move(max(scr.left(), min(t.x(), scr.right() - self.width() + 1)), max(scr.top(), min(t.y(), scr.bottom() - self.height() + 1))); return
        f.set_rect(r)
        if f.changed: f.changed(r)
    def mouseReleaseEvent(self, e): self.drag = None


class Grip(QWidget):  # 상단바 왼쪽 끝 손잡이: 잡고 끌면 막대 전체가 이동 (놓으면 위치 저장)
    def __init__(self, win, on_done, on_toggle=None):
        super().__init__(); self.win, self.on_done, self.on_toggle, self.off, self.vert = win, on_done, on_toggle, None, False
        self.set_vertical(False); self.setCursor(Qt.SizeAllCursor); self.setToolTip("끌어서 상단바 옮기기 / 더블클릭: 가로↔세로")
    def set_vertical(self, v): self.vert = v; self.setFixedSize(26, 14) if v else self.setFixedSize(14, 26); self.update()
    def mouseDoubleClickEvent(self, e):
        if self.on_toggle: self.on_toggle()
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 255 if self.underMouse() or self.off is not None else 190))  # 그라데이션 배경 위에서 잘 보이게 흰색 점
        pts = [(cx, cy) for cx in (7.5, 13, 18.5) for cy in (4.5, 9.5)] if self.vert else [(cx, cy) for cx in (4.5, 9.5) for cy in (7.5, 13, 18.5)]
        for cx, cy in pts: p.drawEllipse(QPointF(cx, cy), 1.4, 1.4)
    def enterEvent(self, e): self.update()
    def leaveEvent(self, e): self.update()
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self.off = e.globalPosition().toPoint() - self.win.pos(); self.update()
    def mouseMoveEvent(self, e):
        if self.off is None: return
        clamp_move(self.win, e.globalPosition().toPoint(), self.off)
        if hasattr(self.win, 'snap'): self.win.snap()  # 모니터 끝선 가까이 가면 자석처럼 붙음
    def mouseReleaseEvent(self, e):
        if self.off is not None: self.off = None; self.update(); self.on_done()


def pill_path(r, side):  # 숨은 띠의 모양: 가장자리에 붙은 쪽은 평평하고, 튀어나온 쪽은 양 끝이 완만하게 둥근 모양
    short = min(r.width(), r.height()); lng = max(r.width(), r.height()); R = short; ry = min(lng / 2, short * 3); e = QRectF(r)
    if side == "l": e.setLeft(r.left() - R)
    elif side == "r": e.setRight(r.right() + R)
    elif side == "t": e.setTop(r.top() - R)
    else: e.setBottom(r.bottom() + R)
    pa = QPainterPath()
    if side in "lr": pa.addRoundedRect(e, R, ry, Qt.AbsoluteSize)
    else: pa.addRoundedRect(e, ry, R, Qt.AbsoluteSize)
    keep = QPainterPath(); keep.addRect(QRectF(r)); return pa.intersected(keep)


EDGE_PX = [16]  # 숨은 띠가 보이는 폭(px), 설정창에서 바꿈
FLOW_SEC = [20]  # 숨은 띠 반짝임 간격(초), 0이면 사용 안 함 (설정창에서 바꿈)


class _Cover(QWidget):  # 숨은 막대의 가장자리 띠: 양쪽 보라 -> 가운데 분홍 그라데이션
    FLOW_LEN = 1500  # 빛줄기가 띠를 따라 흐르는 시간(ms). 간격은 설정창의 FLOW_SEC[0]초 (0이면 끔)
    def __init__(self, parent):
        super().__init__(parent); self.setAttribute(Qt.WA_TransparentForMouseEvents); self.horz = False; self.side = "l"; self.ph = None
        self.clk = QElapsedTimer(); self.clk.start(); self.ft = QTimer(self); self.ft.timeout.connect(self.flow_tick); self.hide()
    def showEvent(self, e): trace("cover show side=%s" % self.side); self.clk.restart(); self.ph = None; self.ft.start(40)
    def hideEvent(self, e): trace("cover hide"); self.ft.stop(); self.ph = None
    def flow_tick(self):  # 평소엔 가만히, 주기마다 한 번 위에서 아래로(가로 띠는 왼쪽에서 오른쪽) 밝은 줄기가 지나감
        every = FLOW_SEC[0] * 1000; old = self.ph
        t = self.clk.elapsed() % every if every > 0 else self.FLOW_LEN
        self.ph = (t / self.FLOW_LEN) if every > 0 and t < self.FLOW_LEN else None
        if self.ph is not None or old is not None: self.update()
    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect())
        gr = QLinearGradient(r.topLeft(), r.topRight() if self.horz else r.bottomLeft()); gr.setColorAt(0, QColor("#8a5cff")); gr.setColorAt(0.5, QColor("#ff6ec7")); gr.setColorAt(1, QColor("#8a5cff"))
        path = pill_path(r, self.side); p.setPen(Qt.NoPen); p.setBrush(QBrush(gr)); p.drawPath(path)  # 안쪽 두 모서리만 둥근 모양
        if self.ph is not None:  # 흐르는 빛줄기
            c0 = -0.25 + 1.5 * self.ph; w = 0.25
            fl = QLinearGradient(r.topLeft(), r.topRight() if self.horz else r.bottomLeft())
            for k, a in ((c0 - w, 0), (c0, 200), (c0 + w, 0)): fl.setColorAt(max(0.0, min(1.0, k)), QColor(255, 255, 255, a if 0 <= k <= 1 else 0))
            p.setBrush(QBrush(fl)); p.drawPath(path)
        c = r.center(); p.setBrush(QColor(255, 255, 255, 215))  # 가운데에 손잡이 점 문양 (2줄 x 3칸)
        for i in (-1, 0, 1):
            for j in (-0.5, 0.5):
                p.drawEllipse(QPointF(c.x() + (i * 5 if self.horz else j * 5), c.y() + (j * 5 if self.horz else i * 5)), 1.5, 1.5)


def lr_arrow_pix():  # 좌우(↔) 이동 표시
    dpr = 2; pm = QPixmap(16 * dpr, 16 * dpr); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setPen(QPen(QColor(255, 255, 255, 235), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawLine(2, 8, 14, 8); p.drawLine(2, 8, 5, 5); p.drawLine(2, 8, 5, 11); p.drawLine(14, 8, 11, 5); p.drawLine(14, 8, 11, 11)
    p.end(); return pm


def ud_arrow_pix():  # 상하(↕) 이동 표시
    dpr = 2; pm = QPixmap(16 * dpr, 16 * dpr); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setPen(QPen(QColor(255, 255, 255, 235), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawLine(8, 2, 8, 14); p.drawLine(8, 2, 5, 5); p.drawLine(8, 2, 11, 5); p.drawLine(8, 14, 5, 11); p.drawLine(8, 14, 11, 11)
    p.end(); return pm


class DivLine(QLabel):  # 버튼 묶음 사이 구분선: 잡고 끌면 막대 이동 (마우스는 막대가 처리)
    def __init__(self, L=24):
        super().__init__(); self.L = L; self.setCursor(Qt.SizeHorCursor); self.setToolTip("잡고 끌어서 옮기기"); self.set_vertical(False)
    def set_vertical(self, v):
        L = getattr(self, "L", 24); self.setFixedSize(*((L, 10) if v else (10, L))); dpr = 2; w, h = self.width(), self.height()
        pm = QPixmap(w * dpr, h * dpr); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setPen(QPen(QColor(255, 255, 255, 200), 1.6, Qt.SolidLine, Qt.RoundCap))
        if v: p.drawLine(3, h // 2, w - 3, h // 2)
        else: p.drawLine(w // 2, 3, w // 2, h - 3)
        p.end(); self.setPixmap(pm)

class TopBar(BarBase):  # 화면 위쪽에 뜨는 메인 막대 (Bandicam 스타일)
    def __init__(self, pal):
        super().__init__()
        self.pal, self.drag = pal, None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        style_bar(self)
        h = QHBoxLayout(self); h.setContentsMargins(6, 3, 10, 3); h.setSpacing(2); self.h, self.vert = h, False
        self.grip = Grip(self, self.save_pos, self.toggle_vertical); h.addWidget(self.grip)  # 끌어서 옮기는 손잡이 (더블클릭: 세로/가로)
        def add(txt, fn, tip):
            b = QPushButton(txt); b.setToolTip(tip); b.clicked.connect(fn); b.setFocusPolicy(Qt.NoFocus); glyph_icon(b, txt); h.addWidget(b); return b
        add("≡", self.menu, "설정 (저장 폴더, FPS, 포인트 효과)")
        self.divs = []
        def div():
            d = DivLine(); h.addWidget(d); self.divs.append(d)
        div()
        self.res = QPushButton(""); self.res.setIcon(icon("pin")); self.res.clicked.connect(self.pick_monitor); h.addWidget(self.res)
        div()
        self.lab = QPushButton(""); self.lab.setFixedWidth(120); self.lab.clicked.connect(self.pick_monitor); h.addWidget(self.lab)
        for b in (self.res, self.lab): b.setToolTip("눌러서 작동 모니터 지정"); b.setFocusPolicy(Qt.NoFocus)
        self.last_info, self.msg_until = pal.info.text(), 0
        div()
        self.rec = add("● REC", pal.toggle_rec, ""); self.rec.setStyleSheet("font-weight:bold"); self.rec.setFixedWidth(124); self.blink = True  # 폭 고정: 시간/일시정지 표시로 바뀌어도 다른 버튼이 안 흔들림
        self.bt = QTimer(self); self.bt.timeout.connect(self.blink_tick); self.bt.start(500)  # 녹화 중 빨간 점 점멸
        div(); add("📷", pal.capture, "")
        div(); self.pen = add("✏", pal.open_tools, "판서 도구")
        div(); add("✕", self.to_tray, "닫기 (프로그램은 트레이 아이콘에 남음 · 끄려면 트레이 아이콘 오른쪽 클릭 → 종료)")
        self.gap = QLabel(); self.gap.setFixedSize(2, 24); self.gap.setAlignment(Qt.AlignCenter); self.gap.setCursor(Qt.SizeHorCursor); self.gap.setToolTip("잡고 끌어서 옮기기")
        h.addWidget(self.gap)  # 가로: 화살표 없이 빈 잡는 자리(마우스를 올리면 좌우 커서)  # 오른쪽 ✕ 옆의 이동 표시(십자 화살표): 잡고 끌면 막대 이동
        self.t = QTimer(self); self.t.timeout.connect(self.refresh); self.t.start(300); hover().attach(self)
        self.dock, self.hidden = None, False  # 세로 막대를 모니터 가장자리에 붙이면 숨김: dock=(좌/우/위/아래, 모니터)
        self.cover = _Cover(self)
        self.et = QTimer(self); self.et.timeout.connect(self.edge_tick); self.et.start(80)

    def pick_monitor(self):  # 해상도/디스플레이 이름을 눌러서 작동 모니터 지정
        p = self.pal; scr = QApplication.screens()
        def mark(i): return "● " if p.sysmon == i else "    "
        items = [(mark(None) + "전체 모니터", lambda: p.set_sysmon(None), None)]
        for i, sc in enumerate(scr):
            res, name = display_label(sc, i)
            items.append((f"{mark(i)}{name} ({res})", lambda i=i: p.set_sysmon(i), None))
        menu_at(self.lab, items)

    def menu(self):
        p = self.pal
        if p.isVisible(): p.hide(); return
        btn = self.sender()  # 눌린 ≡ 버튼 바로 밑에 맞춤
        bx = btn.mapToGlobal(btn.rect().bottomLeft()).x() if isinstance(btn, QPushButton) else self.x()
        p.ensurePolished(); self.place_settings(bx)  # 띄우기 전에 크기와 자리를 먼저 정해서, 엉뚱한 자리에 떴다가 옮겨지는 떨림이 없게 함
        p.show()
        if p.isVisible():  # 상단바 바로 아래에 펼침 (자리가 없으면 위)
            self.place_settings(bx)
            for ms in (30, 120, 350): QTimer.singleShot(ms, lambda bx=bx: self.place_settings(bx) if self.pal.isVisible() else None)  # 창 크기는 뜬 뒤에 달라질 수 있어서(긴 글자·배율) 같은 규칙으로 몇 번 더 맞춤 → 왼쪽/위로 뜰 때 상단바와 겹치지 않게
    def place_settings(self, bx):
        p = self.pal; p.adjustSize(); g = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).geometry()
        x = bx
        y = self.y() + self.height() + 4
        if y + p.height() > g.bottom(): y = self.y() - p.height() - 4
        if self.vert:  # 세로 막대: 옆(오른쪽, 자리가 없으면 왼쪽)에 펼침
            x = self.x() + self.width() + 4
            if x + p.width() > g.right(): x = self.x() - p.width() - 4
            y = max(g.y(), min(self.y(), g.bottom() - p.height()))
        p.move(max(g.x(), min(x, g.right() - p.width())), max(g.y(), y)); p.raise_()
        if self.dock is not None: place_beside(p, self.geometry(), DOCK_SIDE.get(self.dock[0], "down")); p.raise_()  # 붙은 쪽에 맞춰 뜸
        self.clear_overlap(p, g)  # 위 어느 경우든 상단바와 겹치면 상단바 바로 옆으로 비켜 뜸 (겹치지 않는 지금 자리는 그대로)

    def clear_overlap(self, p, g):  # 창(p)이 상단바와 겹치면 상단바 옆(세로: 오른쪽·왼쪽·아래·위 / 가로: 아래·위·오른쪽·왼쪽) 중 화면에 다 들어가는 첫 자리로 옮김
        b = self.geometry()
        fg = p.frameGeometry()  # 제목줄까지 포함한 실제 크기로 계산
        if not b.intersects(fg): return
        W, H, gap = fg.width(), fg.height(), 4
        clx = lambda x: max(g.left(), min(x, g.right() + 1 - W)); cly = lambda y: max(g.top(), min(y, g.bottom() + 1 - H))
        c = {"d": (clx(fg.x()), b.bottom() + 1 + gap), "u": (clx(fg.x()), b.top() - H - gap),
             "r": (b.right() + 1 + gap, cly(b.y())), "l": (b.left() - W - gap, cly(b.y()))}
        for k in ("rldu" if self.vert else "durl"):
            x, y = c[k]
            if x >= g.left() and y >= g.top() and x + W <= g.right() + 1 and y + H <= g.bottom() + 1: p.move(x, y); return
        k = "r" if g.right() - b.right() >= b.left() - g.left() else "l"  # 어디에도 다 안 들어가면 공간이 더 넓은 옆쪽에, 화면 안으로 밀어서
        x, y = c[k]; p.move(clx(x), y)

    def set_vertical(self, v):  # 세로 막대 <-> 가로 막대
        if getattr(self, 'dock', None) is not None and self.hidden: self.fold(False)  # 숨은 채 모양이 바뀌면 먼저 펼침 (바꾼 뒤 다시 가장자리에 붙임)
        self.vert = v; self.h.setDirection(QBoxLayout.TopToBottom if v else QBoxLayout.LeftToRight)
        self.h.setContentsMargins(*((8, 6, 8, 6) if v else (6, 3, 10, 3))); self.lab.setVisible(not v); self.grip.set_vertical(v); [d.setVisible(not v) for d in self.divs]; pass
        self.h.setAlignment(self.grip, Qt.AlignHCenter if v else Qt.AlignVCenter); self.h.setAlignment(self.gap, Qt.AlignHCenter if v else Qt.AlignVCenter); self.adjustSize()
        u = None
        for sc in QApplication.screens(): u = sc.geometry() if u is None else u.united(sc.geometry())
        if u is not None:  # 바뀐 크기가 화면 밖으로 나가면 안으로 당김
            self.move(max(u.left(), min(self.x(), u.right() - self.width())), max(u.top(), min(self.y(), u.bottom() - self.height())))
        self.update_mark()
        try: self.refresh()  # 세로/가로가 바뀌면 모니터 글씨도 바로 바꿈
        except Exception: pass
        self.update()
    def toggle_vertical(self): self.set_vertical(not self.vert); self.pal.cfg.setValue("bar_vert", self.vert); self.save_pos()
    def save_pos(self): self.pal.cfg.setValue("bar_pos", f"{self.x()},{self.y()}"); self.try_dock()  # 옮긴 위치 기억 (세로 막대가 모니터 가장자리에 닿았으면 숨김)
    @property
    def EDGE(self): return EDGE_PX[0]  # 숨었을 때 가장자리에 보이는 폭 (설정창에서 바꿈, 기본 16)
    def show_kids(self):  # 숨겨 둔 버튼들을 다시 보임
        for w in getattr(self, "hid_kids", []):
            try: w.show()
            except RuntimeError: pass
        self.hid_kids = []; self.layout().setEnabled(True); self.layout().activate()
    def paintEvent(self, e):
        if not self.hidden: super().paintEvent(e)  # 숨은 동안엔 막대 배경도 안 그려 cover의 모양만 보임
    def update_mark(self):
        trace("bar update_mark vert=%s dock=%s" % (self.vert, getattr(self, "dock", None) and self.dock[0]))
  # 세로 막대만: 왼쪽·오른쪽 끝선에 붙으면 상하(↕), 위·아래 끝선에 붙으면 좌우(↔) 이동 마크, 안 붙었으면 없음 (손잡이로 옮김). 가로 막대는 예전 그대로 (마크 없음)
        if getattr(self, "hidden", False): return
        side = self.dock[0] if getattr(self, "dock", None) else None
        if not self.vert:
            self.gap.setPixmap(QPixmap()); self.gap.setCursor(Qt.SizeHorCursor); self.gap.setVisible(True); self.gap.setFixedSize(2, 24); return
        if side in ("l", "r"): self.gap.setPixmap(ud_arrow_pix()); self.gap.setCursor(Qt.SizeVerCursor)
        elif side in ("t", "b"): self.gap.setPixmap(lr_arrow_pix()); self.gap.setCursor(Qt.SizeHorCursor)
        else: self.gap.setPixmap(QPixmap()); self.gap.setCursor(Qt.ArrowCursor)
        self.gap.setVisible(side is not None); self.gap.setFixedSize(24, 20); self.layout().activate(); self.adjustSize()
        sc = (self.dock[1] if getattr(self, "dock", None) else None) or QApplication.screenAt(self.geometry().center())
        if sc is not None:  # 크기가 바뀌어도 모니터 안에 머물게
            g = sc.geometry(); self.move(max(g.left(), min(self.x(), g.right() + 1 - self.width())), max(g.top(), min(self.y(), g.bottom() + 1 - self.height())))
    def undock(self):
        trace("bar undock hidden=%s" % getattr(self, "hidden", None))
        if self.dock is not None and self.hidden: self.fold(False)  # 숨은 채면 먼저 화면 안으로 펼침
        self.dock, self.hidden = None, False; self.clearMask(); self.cover.hide(); self.show_kids(); self.update_mark()
    def try_dock(self):  # 세로 막대를 놓았을 때 모니터 가장자리(좌·우·위·아래) 근처면 가장자리에 붙여 숨기고, 그 모니터를 작동 모니터로 삼음
        trace("bar try_dock pos=%d,%d size=%dx%d vert=%s dock=%s hidden=%s" % (self.x(), self.y(), self.width(), self.height(), self.vert, self.dock and self.dock[0], self.hidden))
        if self.dock is not None and self.hidden: self.fold(False)  # 숨은 채로 다시 판단하지 않게 먼저 펼침
        sc = QApplication.screenAt(self.geometry().center())
        if sc is None: self.undock(); return
        g = sc.geometry()
        d = {"l": self.x() - g.left(), "r": g.right() + 1 - (self.x() + self.width()), "t": self.y() - g.top(), "b": g.bottom() + 1 - (self.y() + self.height())}
        near = [k for k, v in d.items() if v <= 30]  # 끝선 30px 안인 쪽들 중 가장 가까운 쪽 (같으면 막대 모양에 맞는 쪽: 세로 막대는 좌·우, 가로 막대는 위·아래)
        if not near: self.undock(); return
        pref = "lr" if self.vert else "tb"; side = min(near, key=lambda k: (d[k], k not in pref))
        self.clearMask()
        if side in "lr": self.move(g.left() if side == "l" else g.right() + 1 - self.width(), max(g.top(), min(self.y(), g.bottom() + 1 - self.height())))
        else: self.move(max(g.left(), min(self.x(), g.right() + 1 - self.width())), g.top() if side == "t" else g.bottom() + 1 - self.height())
        self.dock = (side, sc); p = self.pal
        try:  # 가장자리에 붙으면 그 모니터에서만 작동 (붙이기 전 설정은 따로 기억해 두었다가 떼면 되돌림 - 트레이의 「전체 모니터」는 그대로)
            idx = QApplication.screens().index(sc)
            if not p.rec:
                if getattr(p, "_pre_dock", "none") == "none": p._pre_dock = p.sysmon
                if p.sysmon != idx: p.set_sysmon(idx, move=False, persist=False)
        except Exception: pass
        self.update_mark()
        if self.vert: self.fold(True)  # 숨김은 세로 막대만 (가로 막대는 끝선에 붙기만 하고 숨지 않음)
    def fold(self, hide):  # 숨김: 막대를 화면 밖으로 밀고 모니터 안쪽 가장자리 띠만 보이게 함 (밖으로 나간 부분은 가려져 옆 모니터에 안 보임) / 펼침: 가장자리 안쪽에 온전히 보임
        if self.dock is None or (hide and self.hidden): return
        trace("bar fold hide=%s side=%s pos=%d,%d edge=%d" % (hide, self.dock[0], self.x(), self.y(), self.EDGE))
        self.hidden = hide; side, sc = self.dock; g = sc.geometry(); w, h, E = self.width(), self.height(), self.EDGE
        if hide and w <= 60 and getattr(self, "_ok_size", None) is not None: w, h = self._ok_size.width(), self._ok_size.height()  # 막대가 줄어든 순간에 접혀도 온전한 크기로 계산
        if hide:
            if side == "l": self.move(g.left() - (w - E), self.y()); m = QRect(w - E, 0, E, h)
            elif side == "r": self.move(g.right() + 1 - E, self.y()); m = QRect(0, 0, E, h)
            elif side == "t": self.move(self.x(), g.top() - (h - E)); m = QRect(0, h - E, w, E)
            else: self.move(self.x(), g.bottom() + 1 - E); m = QRect(0, 0, w, E)
            self.setMask(QRegion(m))  # 눌리는 범위만 띠로 제한 (모양은 아래 cover가 부드럽게 그림)
            self.hid_kids = [w for w in self.kids() if not w.isHidden()]  # isHidden: 막대 창이 잠깐 숨겨진 때에 접혀도 목록이 비지 않게
            if len(self.hid_kids) <= 2 and len(getattr(self, '_ok_kids', [])) >= 4: self.hid_kids = list(self._ok_kids)  # 이미 어긋난 상태에서 접혀도 건강한 목록 사용
            self.layout().setEnabled(False)
            for w in self.hid_kids: w.hide()
            self.cover.horz = side in "tb"; self.cover.side = side; self.cover.setGeometry(m); self.cover.show(); self.cover.raise_()
        else:
            self.clearMask(); self.cover.hide(); self.show_kids()
            if side == "l": self.move(g.left(), self.y())
            elif side == "r": self.move(g.right() + 1 - w, self.y())
            elif side == "t": self.move(self.x(), g.top())
            else: self.move(self.x(), g.bottom() + 1 - h)
    def to_tray(self):  # ✕: 상단바를 닫고 트레이 아이콘만 남김 (녹화 중이어도 녹화는 계속). 프로그램 끄기는 트레이 메뉴의 종료
        if getattr(self.pal, "tray", None) is None: self.pal.shutdown(); return  # 트레이를 쓸 수 없으면 닫을 방법이 없으니 예전처럼 종료
        trace("bar to_tray"); self.hide()
        try: self.pal.tray.showMessage("BV_PANSEO", "프로그램은 계속 켜져 있습니다. 트레이 아이콘을 누르면 상단바가 다시 나옵니다", QSystemTrayIcon.Information, 2500)
        except Exception: pass
    def attract(self):  # 트레이로 불러냈을 때 모니터가 많아도 눈에 띄게 잠깐 깜빡임
        self._att = 12
        if not hasattr(self, "_att_t"):
            self._att_t = QTimer(self)
            def tick():
                n = getattr(self, "_att", 0)
                if n <= 0: self._att_t.stop(); self.setWindowOpacity(1.0); return
                self._att = n - 1; self.setWindowOpacity(0.3 if n % 2 else 1.0)
            self._att_t.timeout.connect(tick)
        self._att_t.start(160)
    def kids(self): return [w for w in self.findChildren(QWidget, options=Qt.FindDirectChildrenOnly) if w is not self.cover]
    def heal(self):  # 펼쳐져 있어야 하는데 버튼이 가려져 ↕ 마크만 남은 어긋난 상태를 건강했을 때의 모습으로 되돌림
        try:
            self.hid_kids = []; self.clearMask(); self.cover.hide()
            for w in getattr(self, "_ok_kids", []): w.show()
            self.layout().setEnabled(True); self.layout().activate(); self.adjustSize(); self.update_mark()
            sc = self.dock[1]; g = sc.geometry(); side = self.dock[0]
            if side == "l": self.move(g.left(), self.y())
            elif side == "r": self.move(g.right() + 1 - self.width(), self.y())
            elif side == "t": self.move(self.x(), g.top())
            else: self.move(self.x(), g.bottom() + 1 - self.height())
            trace("bar heal")
        except Exception: pass
    def edge_tick(self):  # 숨은 막대에 마우스를 대면 펼치고, 벗어나면 다시 숨김
        if not self.isVisible() or not self.vert and self.dock is None: return
        if not self.hidden and self.cover.isHidden():  # 펼친 상태: 건강한 모습(버튼 4개 이상 보임)을 기억해 두고, 버튼이 거의 다 사라진 어긋난 상태면 복구
            vis = [w for w in self.kids() if not w.isHidden()]
            if len(vis) >= 4 and self.width() > 60: self._ok_kids = vis; self._ok_size = self.size()
            elif self.dock is not None and len(vis) <= 2 and len(getattr(self, "_ok_kids", [])) >= 4: self.heal(); return
        if self.dock is None or not self.vert: return
        if self.hidden and not self.gap.isHidden() and len(getattr(self, "_ok_kids", [])) >= 4:  # 숨은 띠인데 ↕ 마크만 튀어나온 어긋난 상태: 한 번 제대로 펼친 뒤 다시 숨김
            self.hidden = False; self.heal(); self.fold(True); return
        if not self.hidden and not self.cover.isHidden(): self.heal(); return  # 펼친 상태인데 띠가 남아 있으면 정리
        if QApplication.mouseButtons() & Qt.LeftButton: return
        pos = QCursor.pos(); side, sc = self.dock; sg = sc.geometry(); g = self.geometry(); E = self.EDGE + 2
        if self.hidden:
            strip = {"l": QRect(sg.left(), g.y(), E, g.height()), "r": QRect(sg.right() - E + 1, g.y(), E, g.height()),
                     "t": QRect(g.x(), sg.top(), g.width(), E), "b": QRect(g.x(), sg.bottom() - E + 1, g.width(), E)}[side]
            if strip.contains(pos): self.fold(False)
        elif not (g.adjusted(-14, -14, 14, 14).contains(pos) or self.pal.isVisible() or QApplication.activePopupWidget() is not None or time.time() < getattr(self, "hold_open", 0)): self.fold(True)  # 트레이로 펼친 직후 몇 초는 접지 않음
    def restore_pos(self):  # 지난번에 옮겨 둔 위치로 (그 위치가 지금 화면 안일 때만)
        if str(self.pal.cfg.value("bar_vert", "false")).lower() == "true": self.set_vertical(True)
        try: x, y = (int(v) for v in str(self.pal.cfg.value("bar_pos", "")).split(","))
        except Exception: return
        if any(sc.geometry().contains(QPoint(x + 30, y + 10)) for sc in QApplication.screens()):
            self.move(x, y)
            QTimer.singleShot(0, self.try_dock)  # 모니터 가장자리에 붙여 둔 채 껐으면 다시 붙이고 그 모니터를 작동 모니터로 복원
    def blink_tick(self): self.blink = not self.blink; self.paint_rec()
    def paint_rec(self):  # REC 버튼: 평소 빨간 점 + REC / 녹화 중 빨간 점이 깜빡이며 시간 / 일시정지 중 ⏸ 표시
        p = self.pal; tm = f"{p.sec // 60:02d}:{p.sec % 60:02d}"; paused = bool(p.rec) and p.pause_ev.is_set()
        if paused: txt, ic = f"일시정지 {tm}", "#ffb020"
        elif p.rec: txt, ic = tm, ("#ff2d2d" if self.blink else None)
        else: txt, ic = "REC", "#ff2d2d"
        key = (txt, ic, paused)
        if key == getattr(self, "_rk", None): return
        self._rk = key; self.rec.setText(txt); pm = QPixmap(36, 36); pm.setDevicePixelRatio(2.0); pm.fill(Qt.transparent)
        if ic:
            q = QPainter(pm); q.setRenderHint(QPainter.Antialiasing); q.setPen(Qt.NoPen); q.setBrush(QColor(ic))
            if paused: q.drawRoundedRect(QRectF(4.5, 3.5, 3.5, 11), 1, 1); q.drawRoundedRect(QRectF(10, 3.5, 3.5, 11), 1, 1)  # ⏸ 모양
            else: q.drawEllipse(QPointF(9, 9), 5.2, 5.2)
            q.end()
        self.rec.setIcon(QIcon(pm)); self.rec.setIconSize(QSize(18, 18))

    def refresh(self):
        p = self.pal
        self.paint_rec()
        scr = QApplication.screens()
        sc = scr[p.sysmon] if p.sysmon is not None and p.sysmon < len(scr) else (QApplication.screenAt(self.geometry().center()) or scr[0])
        res, name = display_label(sc, scr.index(sc) if sc in scr else 0)
        if p.sysmon is None or p.sysmon >= len(scr):  # 전체 모니터 모드: 전체를 표시 (막대가 놓인 모니터 이름이 아님)
            u = scr[0].geometry()
            for q in scr[1:]: u = u.united(q.geometry())
            res, name = f"{u.width()}x{u.height()}", "전체 모니터"
        vname = name if name == "전체 모니터" else name.replace(" ", "")  # 세로 막대: 해상도 대신 「디스플레이3」 처럼 모니터 번호
        self.res.setText(vname if self.vert else res); self.lab.setText(name)  # 상단바 가운데는 모니터 지정만 표시 (안내/상태 문구는 띄우지 않음)

    def mousePressEvent(self, e): self.drag = e.globalPosition().toPoint() - self.pos(); self.moved = False
    def snap(self):  # 모니터 끝선에서 24px 안이면 끝선에 딱 붙임 (자석)
        sc = QApplication.screenAt(self.geometry().center())
        if sc is None: return
        g = sc.geometry(); x, y, w, h, T = self.x(), self.y(), self.width(), self.height(), 24
        if x <= g.left() + T: x = g.left()
        elif x + w >= g.right() + 1 - T: x = g.right() + 1 - w
        if y <= g.top() + T: y = g.top()
        elif y + h >= g.bottom() + 1 - T: y = g.bottom() + 1 - h
        self.move(x, y)
    def mouseMoveEvent(self, e):  # 손잡이가 아닌 곳을 잡고 끌 때: 끝선에 붙어 있으면 그 끝선을 따라서만 이동, 아니면 자유 이동(끝선 가까이에서 자석)
        if self.drag is None: return
        gp = e.globalPosition().toPoint(); self.moved = True
        if self.dock is None: clamp_move(self, gp, self.drag); self.snap()
        else:
            side, sc = self.dock; g = sc.geometry(); t = gp - self.drag
            if side in "lr": self.move(self.x(), max(g.top(), min(t.y(), g.bottom() + 1 - self.height())))
            else: self.move(max(g.left(), min(t.x(), g.right() + 1 - self.width())), self.y())
    def mouseReleaseEvent(self, e):
        moved = self.drag is not None and getattr(self, "moved", False); self.drag = None
        if moved: self.save_pos()
    def showEvent(self, e): hide_from_capture(self)  # 막대는 녹화에 안 찍힘


def _static_rows(A, B, limit):  # 두 장에서 위·아래로 똑같이 남아 있는 줄 수 (고정 머리글·바닥글)
    d = np.abs(A.astype(np.int16) - B.astype(np.int16)).mean(axis=(1, 2)); n = len(d)
    st = 0
    while st < min(limit, n) and d[st] < 0.5: st += 1
    sb = 0
    while sb < min(limit, n - st) and d[n - 1 - sb] < 0.5: sb += 1
    return st, sb


def find_scroll_shift(A, B, st, sb):  # 화면이 아래로 몇 픽셀 움직였는지: A 아래쪽 조각이 B 의 어디로 올라갔는지 찾음. 못 찾으면 None
    H = A.shape[0]; Z = H - st - sb
    if Z < 60: return None
    ga = cv2.cvtColor(A, cv2.COLOR_BGR2GRAY); gb = cv2.cvtColor(B, cv2.COLOR_BGR2GRAY)
    th = max(20, min(80, Z // 3)); search = gb[st:H - sb, :]
    for k in (1, 2, 3):  # 아래쪽부터 무늬가 있는 조각을 고름 (빈 흰 줄이면 위치를 못 맞춤)
        ya = H - sb - k * th
        if ya < st: break
        tp = ga[ya:ya + th, :]
        if float(tp.std()) < 4 or search.shape[0] < th: continue
        res = cv2.matchTemplate(search, tp, cv2.TM_CCOEFF_NORMED); _, mx, _, loc = cv2.minMaxLoc(res)
        if mx >= 0.92: return int(ya - (st + loc[1]))  # A 에서의 위치 - B 에서의 위치 = 이동량
    return None


class ScrollStitch:  # 스크롤하며 찍은 장면들을 한 장으로 이어 붙임 (고정 머리글·바닥글은 한 번만)
    def __init__(self): self.body, self.footer, self.prev, self.total, self.fix = [], None, None, 0, None  # fix: (위 고정 줄 수, 아래 고정 줄 수) - 첫 이음에서 정해 계속 같은 값 사용
    def first(self, f): self.prev = f; self.body = [f]; self.total = f.shape[0]
    def add(self, cur):  # 반환: ("end", 0) 더 안 움직임 / ("fail", 0) 못 이음 / ("ok", 이동량)
        A, B = self.prev, cur
        if A.shape != B.shape: return "fail", 0
        if float(np.abs(A.astype(np.int16) - B.astype(np.int16)).mean()) < 0.3: return "end", 0
        H = A.shape[0]; st, sb = self.fix if self.fix else _static_rows(A, B, H // 3)
        s = find_scroll_shift(A, B, st, sb)
        if s is None or s <= 0 or s > H - st - sb: return "fail", 0
        if self.fix is None: self.fix = (st, sb)
        if len(self.body) == 1: self.body = [A[:H - sb]]; self.total = H - sb  # 첫 장 아래쪽 고정 부분은 마지막에 한 번만 붙임
        self.body.append(B[H - sb - s:H - sb]); self.total += s; self.footer = B[H - sb:] if sb else None; self.prev = B
        return "ok", s
    def result(self): return np.ascontiguousarray(np.vstack(self.body + ([self.footer] if self.footer is not None else [])))


class ScrollShot(QObject):  # 영역 가운데에서 휠을 내리며 여러 장 찍어 한 장으로 만듦 (Esc 취소). 끝나면 done(이미지 또는 None, 메시지)
    MAXF, MAXH = 80, 40000

    def __init__(self, reg, center, done, grab=None, wheel=None, esc=None, to_top=False):
        super().__init__()
        self.reg, self.center, self.done = reg, center, done; self.grab = grab or self._grab; self.wheel = wheel or self._wheel; self.esc = esc or self._esc
        self.st, self.n, self.notches, self.fin, self.retry, self.rb, self.maxn = ScrollStitch(), 0, 1, False, 0, False, 12; self.phase = "up" if to_top else "down"; self.up, self.lastup = 0, None; self.old = QCursor.pos()
    def _grab(self):
        with mss.mss() as sct: return np.ascontiguousarray(np.array(sct.grab(self.reg))[:, :, :3])
    def _wheel(self, notches):
        if WIN: ctypes.windll.user32.mouse_event(0x0800, 0, 0, (-120 * notches) & 0xFFFFFFFF, 0)  # 휠 아래로
    def _esc(self): return bool(WIN and ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)
    def start(self):  # 마우스를 영역 중앙에 놓고 그 자리에 가둠 (자동 스크롤 중에는 커서 고정)
        try:
            if WIN:
                from ctypes import wintypes
                cx, cy = self.reg["left"] + self.reg["width"] // 2, self.reg["top"] + self.reg["height"] // 2
                ctypes.windll.user32.SetCursorPos(cx, cy); p = wintypes.POINT(); ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
                if abs(p.x - cx) > 2 or abs(p.y - cy) > 2: QCursor.setPos(self.center)  # 윈도우 방식으로 안 옮겨졌으면 Qt 방식으로
                r = wintypes.RECT(cx, cy, cx + 1, cy + 1); ctypes.windll.user32.ClipCursor(ctypes.byref(r))
            else: QCursor.setPos(self.center)
        except Exception: pass
        QTimer.singleShot(250, self.step)
    def end(self, msg, ok=True):
        if self.fin: return
        self.fin = True
        try:
            if WIN: ctypes.windll.user32.ClipCursor(None)  # 커서 가둔 것 풀기
        except Exception: pass
        try: QCursor.setPos(self.old)
        except Exception: pass
        self.done(self.st.result() if ok and self.st.body else None, msg)
    def step(self):
        if self.fin: return
        try:
            if self.esc(): self.end("스크롤 캡처를 취소했습니다", False); return
            cur = self.grab()
            if self.phase == "up":  # 전체 모니터 캡처: 먼저 맨 위로 올라감 (더 안 움직이면 맨 위)
                if (self.lastup is not None and float(np.abs(self.lastup.astype(np.int16) - cur.astype(np.int16)).mean()) < 0.3) or self.up >= 60: self.phase = "down"
                else:
                    self.lastup = cur; self.up += 1; self.wheel(-10); QTimer.singleShot(450, self.step); return
            self.n += 1
            if self.st.prev is None: self.st.first(cur)
            elif self.rb and float(np.abs(self.st.prev.astype(np.int16) - cur.astype(np.int16)).mean()) < 0.3:
                self.rb = False  # 되돌려서 이전 장면과 같아진 것: 더 조금씩 내리며 계속
            else:
                self.rb = False; r, s = self.st.add(cur)
                if r == "end": self.end("맨 아래까지 캡처했습니다"); return
                if r == "fail" and self.notches > 1 and self.retry < 3:  # 너무 많이 내려가 겹치는 부분이 없음: 되돌리고 더 조금씩
                    self.retry += 1; self.rb = True; self.wheel(-self.notches); self.notches = self.maxn = max(1, self.notches // 2); QTimer.singleShot(550, self.step); return
                if r == "fail":
                    if len(self.st.body) <= 1: self.end("스크롤이 안 되거나 이을 수 없습니다 (스크롤되는 영역을 잡아 주세요)", False)
                    else: self.end("이어 붙이지 못한 곳에서 멈췄습니다 (그때까지 캡처)")
                    return
                self.notches = max(1, min(self.maxn, round(self.notches * 0.45 * cur.shape[0] / max(1, s))))  # 한 번에 화면의 45% 쯤 움직이도록 맞춤 (겹치는 부분이 남아야 이어 붙일 수 있음)
            if self.n >= self.MAXF or self.st.total >= self.MAXH: self.end("너무 길어서 여기까지 캡처했습니다"); return
            self.wheel(self.notches); QTimer.singleShot(550, self.step)
        except Exception as e: self.end("스크롤 캡처 오류: %s" % e, bool(self.st.body))


class ManualScroll(QObject):  # 수동 스크롤 캡처: 마우스를 영역 중앙에 고정하고, 휠 또는 마우스 위아래 움직임을 스크롤로 바꿔 줌. 그동안 장면을 이어 붙임. Esc / 마우스 오른쪽 클릭 = 완료
    MAXH, TICK, K = 40000, 15, 4.0  # K: 마우스 1픽셀 움직임 = 휠 4/120 칸

    def __init__(self, reg, center, done, grab=None, wheel=None, esc=None, use_hook=None):
        super().__init__()
        self.reg, self.center, self.done = reg, center, done
        self.grab = grab or self._grab; self.wheel = wheel or self._wheel; self.esc = esc or self._esc
        self.st, self.fin, self.old = ScrollStitch(), False, QCursor.pos()
        self.acc, self.dy, self.rclick, self.fails, self.hook, self.hproc, self.tick_n = 0.0, 0, False, 0, None, None, 0
        self.use_hook = WIN if use_hook is None else use_hook
        self.cap = QTimer(self); self.cap.timeout.connect(self.shoot)
        self.mv = QTimer(self); self.mv.timeout.connect(self.move_tick)

    def _grab(self):
        with mss.mss() as sct: return np.ascontiguousarray(np.array(sct.grab(self.reg))[:, :, :3])
    def _wheel(self, delta):
        if WIN: ctypes.windll.user32.mouse_event(0x0800, 0, 0, int(delta) & 0xFFFFFFFF, 0)  # 휠 (음수 = 아래로)
    def _esc(self): return bool(WIN and ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000)

    def install_hook(self):  # 마우스 이동·오른쪽 클릭을 가로챔: 커서는 움직이지 않고(중앙 고정), 움직인 양만 받음
        if not (WIN and self.use_hook): return
        try:
            from ctypes import wintypes
            class MSLL(ctypes.Structure): _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long), ("data", wintypes.DWORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]
            PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)
            u = ctypes.windll.user32; u.CallNextHookEx.restype = ctypes.c_ssize_t; u.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t]
            u.SetWindowsHookExW.restype = ctypes.c_void_p; u.SetWindowsHookExW.argtypes = [ctypes.c_int, PROC, ctypes.c_void_p, wintypes.DWORD]
            u.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
            self.cy = self.phys_center()[1]
            def proc(n, w, l):
                try:
                    if n >= 0 and not self.fin:
                        ms = ctypes.cast(l, ctypes.POINTER(MSLL)).contents
                        if not (ms.flags & 3):  # 프로그램이 만든(주입) 이벤트는 그대로 통과
                            if w == 0x200: self.dy += ms.y - self.cy; return 1  # 움직임: 삼키고(커서 고정) 위아래 양만 모음
                            if w == 0x204: self.rclick = True; return 1  # 오른쪽 클릭 = 완료 (아래 창에는 전달 안 함)
                            if w == 0x205: return 1
                except Exception: pass
                return u.CallNextHookEx(None, n, w, l)
            self.hproc = PROC(proc)
            self.hook = u.SetWindowsHookExW(14, self.hproc, None, 0)
            if not self.hook: self.hproc = None
        except Exception:
            self.hook = self.hproc = None
    def remove_hook(self):
        if self.hook:
            try: ctypes.windll.user32.UnhookWindowsHookEx(self.hook)
            except Exception: pass
        self.hook = self.hproc = None

    def phys_center(self):  # 영역 한가운데 (물리 픽셀)
        return self.reg["left"] + self.reg["width"] // 2, self.reg["top"] + self.reg["height"] // 2
    def lock(self):  # 커서를 영역 중앙에 놓음
        try:
            if WIN: ctypes.windll.user32.SetCursorPos(*self.phys_center())
            else: QCursor.setPos(self.center)
        except Exception: pass

    def start(self):
        self.lock(); self.install_hook()
        if WIN and not self.hook: self.clip(True)  # 훅이 안 걸려도 커서는 무조건 고정 (이때는 휠로만 스크롤)
        self.cap.start(150); self.mv.start(self.TICK)

    def clip(self, on):  # 커서를 중앙 1픽셀 안에 가둠 / 풀기
        if not WIN: return
        try:
            from ctypes import wintypes
            if on: cx, cy = self.phys_center(); r = wintypes.RECT(cx, cy, cx + 1, cy + 1); ctypes.windll.user32.ClipCursor(ctypes.byref(r))
            else: ctypes.windll.user32.ClipCursor(None)
        except Exception: pass

    def take_dy(self):  # 이번 틱에 마우스가 위아래로 움직인 양(픽셀, 아래 +)
        if self.hook: d, self.dy = self.dy, 0; return d
        if WIN: return 0  # 훅이 없으면 커서가 갇혀 있어 움직임을 읽을 수 없음 (휠만 사용)
        d, self.dy = self.dy, 0; return d
    def move_tick(self):
        if self.fin: return
        try:
            if self.rclick or self.esc(): self.finish(); return
            d = self.take_dy()
            if d:
                self.acc += -d * self.K
                n = int(self.acc)
                if n: self.acc -= n; self.wheel(n)  # 마우스를 아래로 = 아래로 스크롤 (같은 방향)
            self.tick_n += 1
        except Exception as e: self.end("스크롤 캡처 오류: %s" % e, bool(self.st.body))

    def shoot(self):
        if self.fin: return
        try:
            cur = self.grab()
            if self.st.prev is None: self.st.first(cur); return
            if float(np.abs(self.st.prev.astype(np.int16) - cur.astype(np.int16)).mean()) < 0.3: return  # 안 움직임
            r, s = self.st.add(cur)
            if r == "ok": self.fails = 0
            elif r == "fail":  # 위로 올렸거나 너무 빨리 내려서 겹치는 부분이 없음: 무시 (이전 장면 기준 유지)
                self.fails += 1
                if self.fails == 6: toast("천천히 내려 주세요 (장면이 겹쳐야 이어 붙일 수 있어요)", 2500)
            if self.st.total >= self.MAXH: self.finish("너무 길어서 여기까지 캡처했습니다")
        except Exception as e: self.end("스크롤 캡처 오류: %s" % e, bool(self.st.body))

    def finish(self, msg="캡처했습니다"):
        if len(self.st.body) <= 1: self.end("스크롤한 내용이 없어 캡처하지 않았습니다", False)
        else: self.end(msg)
    def end(self, msg, ok=True):
        if self.fin: return
        self.fin = True; self.cap.stop(); self.mv.stop(); self.remove_hook(); self.clip(False)
        try: QCursor.setPos(self.old)
        except Exception: pass
        self.done(self.st.result() if ok and self.st.body else None, msg)


class ScrollCancel(QPushButton):  # 스크롤 캡처 중에 뜨는 [✕ 취소] 버튼 (Esc 와 같음). 포커스를 가져가지 않고, 캡처에는 안 찍힘
    def __init__(self, on_click):
        super().__init__("✕  취소 (Esc)")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus); self.setAttribute(Qt.WA_ShowWithoutActivating); self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor); self.setFixedSize(150, 40)
        self.setStyleSheet("QPushButton{background:#d63a3a;color:white;font-weight:bold;font-size:14px;border:1px solid rgba(255,255,255,0.7);border-radius:10px}QPushButton:hover{background:#ef4b4b}")
        self.clicked.connect(on_click)
    def show_at(self, screen):
        g = screen.geometry(); self.move(g.x() + (g.width() - self.width()) // 2, g.y() + g.height() - 80 - 60 - self.height()); self.show(); self.raise_()


class CaptureEditor(QWidget):  # 캡처한 그림 위에 화살표/글씨 등을 쓰는 편집 화면
    M = 8  # 테두리 여백

    def __init__(self, pal, img, screen, r, full=None):
        super().__init__()
        self.pal, self.img, self.items, self.redo, self.cur = pal, img, [], [], None
        self.tool, self.color, self.lw, self.mv, self.rz, self.scale = "arrow", QColor("#ff2d2d"), 4, None, None, 100
        self.live = False  # 리셋 후 라이브 상태: 영역 안의 실제 화면을 조작할 수 있고, 캡처 버튼으로 다시 찍음
        self.full, self.scr, self.r = full, screen, QRect(r)  # full: 그 모니터 전체 화면(영역 조정용), r: 화면 기준 논리 좌표 영역
        self.d = img.shape[1] / max(1, r.width())  # 화면 배율(물리 픽셀 / 논리 픽셀)
        if full is not None:  # 작은 영역에서 나눈 값은 반올림 오차가 크므로, 영역 조정이 가능할 땐 모니터의 실제 배율을 씀
            try: self.d = pal.mon_of(screen)[1]
            except Exception: pass
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.build()
        self.bar = EditBar(self, screen)

    def build(self):  # 현재 영역(self.r)에 맞춰 그림·모자이크 이미지와 창 위치를 다시 만듦
        r, M, g = self.r, self.M, self.scr.geometry()
        if self.full is not None:
            h = int(r.height() * self.d) // 2 * 2; w = int(r.width() * self.d) // 2 * 2
            x0 = max(0, min(int(r.x() * self.d), self.full.shape[1] - w)); y0 = max(0, min(int(r.y() * self.d), self.full.shape[0] - h))
            self.img = np.ascontiguousarray(self.full[y0:y0 + h, x0:x0 + w])
        img = self.img; h, w = img.shape[:2]
        self.qimg = QImage(img.data, w, h, w * 3, QImage.Format_BGR888).copy()
        small = cv2.resize(img, (max(1, w // 14), max(1, h // 14)), interpolation=cv2.INTER_AREA)
        pix = np.ascontiguousarray(cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST))
        self.pimg = QImage(pix.data, w, h, w * 3, QImage.Format_BGR888).copy()  # 모자이크용
        self.rw, self.rh = r.width(), r.height()
        self.sx, self.sy = w / self.rw, h / self.rh
        win = QRect(g.x() + r.x() - M, g.y() + r.y() - M, self.rw + 2 * M, self.rh + 2 * M).intersected(g)  # 여백이 모니터 밖으로 나가면 창이 모니터보다 커져 윈도우가 크기를 줄이거나 전체화면으로 다루므로 모니터 안으로 자름
        if win.width() >= g.width(): win.setWidth(g.width() - 1)
        if win.height() >= g.height(): win.setHeight(g.height() - 1)
        self.ox, self.oy = g.x() + r.x() - win.x(), g.y() + r.y() - win.y()  # 창 안에서 영역이 시작하는 위치
        self.setGeometry(win)

    def handle_pts(self):  # 8개 핸들 중심 (창 좌표)
        w, h = self.rw, self.rh; ox, oy = self.ox, self.oy
        l, rt, t, b, cx, cy = ox, ox + w, oy, oy + h, ox + w / 2, oy + h / 2
        return {"tl": (l, t), "t": (cx, t), "tr": (rt, t), "r": (rt, cy), "br": (rt, b), "b": (cx, b), "bl": (l, b), "l": (l, cy)}

    def hit_handle(self, pos):
        for k, (x, y) in self.handle_pts().items():
            if abs(pos.x() - x) <= 9 and abs(pos.y() - y) <= 9: return k
        return None

    def set_region(self, nr):  # 영역을 바꿈: 그린 것은 화면 내용에 붙어 있도록 같이 이동
        if self.full is None: return
        old = self.r; dx, dy = old.x() - nr.x(), old.y() - nr.y()
        if dx or dy:
            sh = lambda it: (it[0], it[1], it[2], [q + QPointF(dx, dy) for q in it[3]], it[4])
            self.items = [sh(it) for it in self.items]; self.redo = [sh(it) for it in self.redo]
        self.r = QRect(nr); self.build(); self.bar.place(); self.update()

    def mos(self, p, rect):
        p.drawImage(rect, self.pimg, QRectF(rect.x() * self.sx, rect.y() * self.sy, rect.width() * self.sx, rect.height() * self.sy))

    def paint_content(self, p):  # 그림 + 판서 (화면/저장 공통, 논리 좌표)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawImage(QRectF(0, 0, self.rw, self.rh), self.qimg)
        for it in self.items + ([self.cur] if self.cur else []): draw_item(p, it, self.mos)

    def paintEvent(self, _):
        p = QPainter(self); p.translate(self.ox, self.oy)
        if not self.live and not self.rz and not getattr(self, 'bar_drag', False): self.paint_content(p)  # (틀을 끄는 동안엔 정지 그림 대신 실제 화면이 보이게 숨김)  라이브 상태에서는 정지 그림·그린 것을 숨기고 아래 실제 화면을 보여줌
        if self.full is not None and self.r == QRect(0, 0, self.scr.geometry().width(), self.scr.geometry().height()): return  # 모니터 전체를 잡았을 땐 화면 가장자리에 걸친 테두리·점이 줄처럼 보이므로 그리지 않음 (줄이면 그때부터 표시)
        p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor("#a463f2"), 2)); p.drawRect(QRectF(0, 0, self.rw, self.rh))
        if self.live: return
        p.setBrush(QColor("white"))
        for x in (0, self.rw / 2, self.rw):
            for y in (0, self.rh / 2, self.rh):
                if (x, y) != (self.rw / 2, self.rh / 2): p.drawEllipse(QPointF(x, y), 4.5, 4.5)

    def render_img(self):  # 판서가 합쳐진 최종 이미지 (BGR numpy)
        h, w = self.img.shape[:2]
        q = QImage(w, h, QImage.Format_ARGB32_Premultiplied); q.fill(QColor("white"))
        p = QPainter(q); p.scale(self.sx, self.sy); self.paint_content(p); p.end()
        arr = np.frombuffer(q.constBits(), np.uint8).reshape(h, q.bytesPerLine() // 4, 4)[:, :w, :3]
        arr = np.ascontiguousarray(arr)
        if self.scale != 100:  # 저장/복사할 때만 크기 변경
            arr = cv2.resize(arr, (max(1, round(w * self.scale / 100)), max(1, round(h * self.scale / 100))), interpolation=cv2.INTER_AREA if self.scale < 100 else cv2.INTER_CUBIC)
        return arr

    def pos_of(self, e): return e.position() - QPointF(self.ox, self.oy)
    def lift(self):  # 편집 화면을 눌러 맨 앞으로 올라오면 전체화면일 때 도구창이 가려지므로 도구창·크기줄을 다시 맨 앞으로
        if self.isVisible() and QApplication.activePopupWidget() is None:
            self.bar.raise_()
            if self.bar.sz.isVisible(): self.bar.sz.raise_()
    def mousePressEvent(self, e):
        self.lift()
        if e.button() != Qt.LeftButton: return
        wp = e.position(); k = None if self.is_full() else self.hit_handle(wp)  # 모니터 전체를 잡았을 땐 빈 곳을 눌러도 영역 조정이 시작되지 않음 (숫자 입력·줄이기는 크기줄로)
        if k is None and self.full is not None and not self.is_full() and self.on_border(wp): k = "move"
        if k is not None and self.full is not None:  # 영역 조정 시작
            self.rz = (k, e.globalPosition().toPoint(), QRect(self.r)); return
        pos = self.pos_of(e)
        if self.tool == "select":  # 맨 위에 그려진 것부터 찾아서 잡기
            r = QRectF(pos.x() - 8, pos.y() - 8, 16, 16)
            for i in range(len(self.items) - 1, -1, -1):
                if item_hit(self.items[i], r): self.mv = (i, pos); self.setCursor(Qt.SizeAllCursor); break
            return
        if self.tool == "eraser": self.erase(pos); return
        if self.tool == "stamp":
            n = 1 + sum(1 for it in self.items if it[0] == "stamp")
            self.push(("stamp", self.color, self.lw, [pos], str(n))); return
        if self.tool == "text":
            t, ok, tw = ask_text(self.mapToGlobal((pos + QPointF(self.ox, self.oy)).toPoint()), self.lw, self.color, self)
            if ok and t: self.push(("text", self.color, tw, [pos], t))
            return
        self.cur = (self.tool, self.color, self.lw, [pos], None)
    def is_full(self):  # 영역이 그 모니터 전체인지
        g = self.scr.geometry(); return self.r.x() <= 0 and self.r.y() <= 0 and self.r.width() >= g.width() - 1 and self.r.height() >= g.height() - 1
    def on_border(self, wp):  # 보라색 테두리선 위(핸들이 아닌 곳)인지
        x, y, M = wp.x() - self.ox, wp.y() - self.oy, 5
        inside = -M <= x <= self.rw + M and -M <= y <= self.rh + M
        core = M <= x <= self.rw - M and M <= y <= self.rh - M
        return inside and not core

    def mouseMoveEvent(self, e):
        if self.rz:
            k, g0, r0 = self.rz; d = e.globalPosition().toPoint() - g0; nr = QRect(r0); sg = QRect(0, 0, self.scr.geometry().width(), self.scr.geometry().height())
            if k == "move":
                if getattr(self.pal, "sysmon", None) is None:  # 전체 모니터: 영역을 끌어 다른 모니터로 넘기면 그 모니터에서 다시 찍어 편집 화면을 옮김
                    gp = e.globalPosition().toPoint(); ns = QApplication.screenAt(gp)
                    if ns is not None and ns is not self.scr and not isinstance(self.scr, VScreen): self.move_to_screen(ns, gp, g0, r0); return
                nr.translate(d); nr.moveLeft(max(0, min(nr.left(), sg.width() - nr.width()))); nr.moveTop(max(0, min(nr.top(), sg.height() - nr.height())))
            else:
                if "l" in k: nr.setLeft(min(max(r0.left() + d.x(), 0), r0.right() - 30))
                if "r" in k: nr.setRight(max(min(r0.right() + d.x(), sg.width() - 1), r0.left() + 30))
                if "t" in k: nr.setTop(min(max(r0.top() + d.y(), 0), r0.bottom() - 30))
                if "b" in k: nr.setBottom(max(min(r0.bottom() + d.y(), sg.height() - 1), r0.top() + 30))
                sz = getattr(self.bar, "sz", None)  # [비율]로 비율을 고정했으면 끄는 대로 그 비율을 유지하며 커지고 작아짐
                if sz is not None and sz.lock.isChecked(): nr = fit_ratio(r0, k, (d.x(), d.y()), sg, sz.ratio)
            self.set_region(nr); return
        if self.full is not None and not e.buttons() and not self.is_full():  # 핸들 위에선 크기조정 커서
            k = self.hit_handle(e.position())
            cur = {"tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor, "bl": Qt.SizeBDiagCursor,
                   "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor, "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor}.get(k)
            if cur is None and self.on_border(e.position()): cur = Qt.SizeAllCursor
            self.setCursor(cur or Qt.CrossCursor)
        pos = self.pos_of(e)
        if self.mv:
            i, last = self.mv; d = pos - last; t, c, w, pts, tx = self.items[i]
            self.items[i] = (t, c, w, [q + d for q in pts], tx); self.mv = (i, pos); self.update(); return
        if self.tool == "eraser" and e.buttons(): self.erase(pos); return
        if self.cur:
            if self.tool in ("pen", "marker"): self.cur[3].append(pos)
            else: self.cur[3][1:] = [pos]
            self.update()
    def move_to_screen(self, ns, gp, g0, r0):  # 끌고 가던 영역을 마우스가 있는 다른 모니터로 옮겨 그 모니터에서 다시 캡처
        og, ng = self.scr.geometry(), ns.geometry(); off = (g0 - og.topLeft()) - r0.topLeft()  # 잡은 자리가 영역 안 어디인지
        w, h = min(r0.width(), ng.width() - 1), min(r0.height(), ng.height() - 1)
        x = max(0, min(gp.x() - ng.x() - off.x(), ng.width() - w)); y = max(0, min(gp.y() - ng.y() - off.y(), ng.height() - h))
        nr = QRect(x, y, w, h); m, d = self.pal.mon_of(ns)
        reg = {"left": m["left"] + int(nr.x() * d), "top": m["top"] + int(nr.y() * d), "width": int(nr.width() * d) // 2 * 2, "height": int(nr.height() * d) // 2 * 2}
        self.rz = None; pal = self.pal
        def go():
            pal.do_capture(reg, ns, nr)  # 지금 창은 새 편집 화면이 뜨면서 닫힘
            try:
                ed = getattr(pal, "editor", None)
                if ed is not None and ed is not self: ed.start_follow(QCursor.pos(), nr)  # 끌던 동작을 새 화면이 이어서 따라감
            except Exception: pass
        QTimer.singleShot(0, go)

    def start_follow(self, g0, r0):  # 마우스 버튼이 눌려 있는 동안 커서를 직접 읽어 영역을 따라가게 함 (창이 바뀌어도 끊기지 않게)
        if not WIN: return
        self.fg, self.fr = g0, QRect(r0)
        if getattr(self, "ft", None) is None: self.ft = QTimer(self); self.ft.timeout.connect(self.follow_tick)
        self.ft.start(10)
    def follow_tick(self):
        if not self.isVisible() or not (ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000):  # 버튼을 놓았으면 끝
            self.ft.stop(); return
        gp = QCursor.pos(); ns = QApplication.screenAt(gp)
        if ns is not None and ns is not self.scr: self.ft.stop(); self.move_to_screen(ns, gp, self.fg, self.fr); return
        sg = self.scr.geometry(); nr = QRect(self.fr); nr.translate(gp - self.fg)
        nr.moveLeft(max(0, min(nr.left(), sg.width() - nr.width()))); nr.moveTop(max(0, min(nr.top(), sg.height() - nr.height())))
        self.set_region(nr)

    def mouseReleaseEvent(self, e):
        self.lift()
        if self.rz: self.rz = None; self.update(); return
        if self.mv: self.mv = None; self.setCursor(Qt.CrossCursor); return
        if self.cur:
            it, self.cur = self.cur, None
            if it[0] == "pen" and self.bar.af.isChecked():  # 자동 수정: 펜 획을 반듯한 도형으로
                fx = fix_shape(it[3])
                if fx: it = (fx[0], it[1], it[2], fx[1], None)
            if len(it[3]) > 1 or it[0] in ("pen",): self.push(it)
            self.update()

    def push(self, it): self.items.append(it); self.redo.clear(); self.update()
    def undo(self):
        if self.items: self.redo.append(self.items.pop()); self.update()
    def do_redo(self):
        if self.redo: self.items.append(self.redo.pop()); self.update()
    def set_live(self, on):  # 라이브 상태: 편집 화면이 클릭을 통과시키고 정지 그림은 숨김 -> 영역 안 프로그램을 직접 조작
        self.live = on; Overlay.set_pass(self, on); self.setCursor(Qt.ArrowCursor if on else Qt.CrossCursor); self.update()
        self.bar.rs.setText("캡처" if on else "리셋"); self.bar.rs.setChecked(on)
    def scroll_capture(self, manual=True):  # 영역 안을 스크롤하며 찍어 한 장으로 이어 붙임 (manual: 직접 스크롤 / 아니면 자동) -> 저장 + 클립보드
        if getattr(self, "scrolling", False): return
        try:
            m, d = self.pal.mon_of(self.scr); r = self.r
            reg = {"left": m["left"] + int(r.x() * d), "top": m["top"] + int(r.y() * d), "width": int(r.width() * d) // 2 * 2, "height": int(r.height() * d) // 2 * 2}
            g = self.scr.geometry(); center = QPoint(g.x() + r.x() + r.width() // 2, g.y() + r.y() + r.height() // 2)
        except Exception as e: self.pal.fail("스크롤 캡처", e); return
        full_mon = self.is_full()  # 모니터 전체를 잡았으면 맨 위로 올라간 뒤 맨 아래까지, 영역을 잡았으면 지금 위치부터 아래로
        self.scrolling = True; self.hide(); self.bar.hide()
        if manual: toast("수동 스크롤 캡처: 마우스는 중앙에 고정됩니다 · 휠 또는 마우스를 위아래로 움직여 스크롤 · 끝내기: Esc 또는 마우스 오른쪽 클릭", 600000)
        else:
            toast(("맨 위로 올라간 뒤 맨 아래까지 캡처합니다… " if full_mon else "스크롤 캡처 중… ") + "마우스는 중앙에 고정됩니다 (Esc: 취소)", 120000)
            self.cbtn = ScrollCancel(lambda: self.ss.end("스크롤 캡처를 취소했습니다", False)); self.cbtn.show_at(self.scr)  # 마우스로 누르는 취소 버튼 (자동 모드)
        def done(img, msg):
            self.scrolling = False; _TOAST.hide() if _TOAST is not None else None
            try: self.cbtn.hide(); self.cbtn.deleteLater()
            except Exception: pass
            if img is None:
                self.show(); self.bar.show(); self.bar.place(); self.update(); toast(msg, 4000); return
            self.pal.save_capture(img); self.pal.last = img; self.pal.copy_last(); self.close()
            toast("스크롤 캡처 완료 %d×%d · 저장·복사됨 (Ctrl+V)  %s" % (img.shape[1], img.shape[0], msg if "너무" in msg or "못한" in msg else ""), 4000)
        self.ss = ManualScroll(reg, center, done) if manual else ScrollShot(reg, center, done, to_top=full_mon); QTimer.singleShot(350, self.ss.start)  # 편집 화면이 완전히 사라진 뒤에 시작
    def reset(self):  # 리셋: 이 편집 화면을 닫고 메인 막대의 캡처(📷)를 누른 것처럼 바로 영역 정하는 단계로 (색·굵기는 기억해 둔 값 그대로)
        pal = self.pal; self.close(); QTimer.singleShot(150, pal.capture)
    def shoot(self):  # 라이브 상태에서 캡처만 다시 함
        self.set_live(False); self.retake()
    prev = None  # 전체로 바꾸기 직전의 영역
    def select_all(self):  # 영역을 그 모니터 전체로 넓힘 (이미 전체면 이전 크기로 되돌림)
        if self.full is None: self.bar.say("영역 조정 불가"); return
        g = self.scr.geometry(); whole = QRect(0, 0, min(g.width(), int(self.full.shape[1] / self.d)), min(g.height(), int(self.full.shape[0] / self.d)))  # 찍어 둔 모니터 그림 크기에 맞춤
        if self.is_full():
            if self.prev is None or QRect(self.prev) == whole: return
            r, self.prev = QRect(self.prev), None
        else: self.prev = QRect(self.r); r = whole
        self.set_region(r)
    def retake(self):  # 편집 화면·막대를 잠깐 숨기고 지금 화면으로 다시 캡처 (그린 것 유지)
        if self.full is None: self.bar.say("다시 캡처 불가"); return
        self.hide(); self.bar.hide()
        def go():
            try:
                m, d = self.pal.mon_of(self.scr)
                with mss.mss() as sct: full = np.ascontiguousarray(np.array(sct.grab(m))[:, :, :3])
                try: self.pal.fx.apply(full, m["left"], m["top"])
                except Exception: pass
                self.full = full; self.build()
            except Exception as e: self.pal.fail("다시 캡처", e)
            finally: self.show(); self.bar.show(); self.bar.place(); self.update(); self.bar.say("다시 캡처함")
        QTimer.singleShot(250, go)
    def clear_all(self):  # 전부 지우기 - 되돌리기(↶/↷)로 복구 가능하게 redo 쪽으로 옮김
        if self.items: self.redo = self.redo + self.items[::-1]; self.items = []; self.update()
    def erase(self, pos):
        r = QRectF(pos.x() - 12, pos.y() - 12, 24, 24)
        keep = [it for it in self.items if not item_hit(it, r)]
        if len(keep) != len(self.items): self.items = keep; self.update()

    def save(self):
        if self.live: self.shoot(); QTimer.singleShot(700, self.save); return
        self.pal.save_capture(self.render_img()); self.bar.say("저장됨")
    def copy(self):
        if self.live: self.shoot(); QTimer.singleShot(700, self.copy); return
        self.pal.last = self.render_img()
        if self.pal.copy_last(): self.finish("캡쳐됨 (Ctrl+V 로 붙여넣기)")  # 복사가 성공하면 바로 붙여넣기 할 수 있게 캡처창을 닫음 (실패하면 그대로 둠). 저장은 창이 그대로 남음
    def finish(self, msg):  # 저장/복사 후 편집 화면을 닫고, 닫힌 뒤에도 결과를 알림으로 알려줌
        self.close(); toast(msg, 2500)
    def keyPressEvent(self, e):
        ctrl = e.modifiers() & Qt.ControlModifier
        if e.key() == Qt.Key_Escape: self.close()
        elif ctrl and e.key() == Qt.Key_S: self.save()
        elif ctrl and e.key() == Qt.Key_C: self.copy()
        elif ctrl and e.key() == Qt.Key_Z: self.undo()
        elif ctrl and e.key() == Qt.Key_Y: self.do_redo()
    def closeEvent(self, e): self.bar.hide(); self.bar.sz.deleteLater(); self.bar.deleteLater()
    def showEvent(self, e):
        self.bar.show(); self.bar.place(); self.activateWindow(); self.setFocus()
        if not hasattr(self, 'lt'): self.lt = QTimer(self); self.lt.timeout.connect(self.lift); self.lt.start(300)


class ToolBtn(QPushButton):  # 도구 버튼: 아래에 그 도구의 색 줄을 표시
    mark = None
    def paintEvent(self, e):
        super().paintEvent(e)
        if self.mark is not None:
            p = QPainter(self); p.setPen(Qt.NoPen); p.setBrush(self.mark); p.drawRoundedRect(QRectF(self.width() / 2 - 9, self.height() - 4, 18, 3), 1.5, 1.5)


def _dev(pts, a, z):  # 점들이 직선 a-z 에서 벗어난 최대 거리
    dx, dy = z.x() - a.x(), z.y() - a.y(); c = max(math.hypot(dx, dy), 1e-6)
    return max(abs((q.x() - a.x()) * dy - (q.y() - a.y()) * dx) / c for q in pts)


def _dp(pts, eps):  # 꼭짓점만 남기기 (Douglas-Peucker)
    if len(pts) < 3: return list(pts)
    a, z = pts[0], pts[-1]; dx, dy = z.x() - a.x(), z.y() - a.y(); c = math.hypot(dx, dy)
    ds = [(abs((q.x() - a.x()) * dy - (q.y() - a.y()) * dx) / c) if c > 1e-6 else math.hypot(q.x() - a.x(), q.y() - a.y()) for q in pts]
    i = max(range(len(pts)), key=lambda k: ds[k])
    if ds[i] <= eps: return [a, z]
    return _dp(pts[:i + 1], eps)[:-1] + _dp(pts[i:], eps)


def _area(V): return sum(V[i].x() * V[(i + 1) % len(V)].y() - V[(i + 1) % len(V)].x() * V[i].y() for i in range(len(V))) / 2


def _cross(p1, p2, p3, p4):  # 선분 p1p2 와 p3p4 가 교차하는지
    d = lambda a, b, c: (b.x() - a.x()) * (c.y() - a.y()) - (b.y() - a.y()) * (c.x() - a.x())
    return d(p1, p2, p3) * d(p1, p2, p4) < 0 and d(p3, p4, p1) * d(p3, p4, p2) < 0


def _star(pts, V, bw, bh):  # 별(한 번에 그린 오각별 / 테두리만 그린 별)이면 [중심, 바깥 꼭짓점]
    n = len(V)
    if n < 5: return None
    cx, cy = sum(q.x() for q in V) / n, sum(q.y() for q in V) / n; ds = [math.hypot(q.x() - cx, q.y() - cy) for q in V]
    if n == 5:  # 오각별 한붓그리기: 변 5개가 비슷한 길이 + 서로 3번 이상 교차
        sides = [math.hypot(V[i].x() - V[(i + 1) % 5].x(), V[i].y() - V[(i + 1) % 5].y()) for i in range(5)]
        full = V + [V[0]]; cr = sum(1 for i in range(5) for j in range(i + 2, 5) if not (i == 0 and j == 4) and _cross(full[i], full[i + 1], full[j], full[j + 1]))
        if cr >= 3 and min(sides) > 0.6 * max(sides): return [QPointF(cx, cy), V[0]]
        return None
    if 9 <= n <= 11:  # 테두리 별: 중심에서 멀고 가까운 꼭짓점이 번갈아 나옴
        hi = max(ds); lo = min(ds)
        if lo < 0.75 * hi:
            far = sorted(range(n), key=lambda k: -ds[k])[:5]
            near = sum(1 for k in far if ds[k] > 0.85 * hi)
            if near >= 4: return [QPointF(cx, cy), V[max(range(n), key=lambda k: ds[k])]]
    return None


def _resample(pts, m):  # 획을 길이 기준으로 m개 점으로 고르게 다시 뽑기
    xs, ys = np.array([q.x() for q in pts], float), np.array([q.y() for q in pts], float)
    d = np.hypot(np.diff(xs), np.diff(ys)); t = np.concatenate([[0], np.cumsum(d)])
    if t[-1] < 1e-6: return None
    u = np.linspace(0, t[-1], m); return np.stack([np.interp(u, t, xs), np.interp(u, t, ys)], 1)


def _star_fit(pts):  # 별: 한 번에 그린 오각별 획을 이상적인 별 선과 겹쳐 비교 (끝 위치·삐뚤어짐·돌아간 각도에 강함) -> [중심, 바깥 꼭짓점] 또는 None
    S = _resample(pts, 90)
    if S is None: return None
    c0 = S.mean(0); r0 = np.hypot(*(S - c0).T).max()
    if r0 < 20: return None
    best = None
    for sc in (0.8, 0.9, 1.0, 1.1):
        R = r0 * sc
        for deg in range(0, 72, 4):
            th = math.radians(deg); V = [(R * math.sin(2 * math.pi * k / 5 + th), -R * math.cos(2 * math.pi * k / 5 + th)) for k in range(5)]
            T = np.concatenate([np.linspace(V[a], V[b], 40, endpoint=False) for a, b in ((0, 2), (2, 4), (4, 1), (1, 3), (3, 0))]) + c0
            D = np.hypot(S[:, None, 0] - T[None, :, 0], S[:, None, 1] - T[None, :, 1])
            e = max(D.min(1).mean(), D.min(0).mean())  # 획->별선, 별선->획 둘 다 가까워야 (원·네모·세모는 별 안쪽 선을 못 덮음)
            if best is None or e < best[0]: best = (e, R, th)
    e, R, th = best
    if e < 0.14 * R: return [QPointF(float(c0[0]), float(c0[1])), QPointF(float(c0[0] + R * math.sin(th)), float(c0[1] - R * math.cos(th)))]
    return None


def fix_shape(pts):  # 손으로 그린 펜 획을 직선/화살표/사각형/동그라미로 바로잡음. 못 알아보면 None. -> (도구, [시작, 끝])
    n = len(pts)
    if n < 4: return None
    xs, ys = [q.x() for q in pts], [q.y() for q in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); bw, bh = x1 - x0, y1 - y0
    if max(bw, bh) < 24: return None
    seg = [math.hypot(xs[i + 1] - xs[i], ys[i + 1] - ys[i]) for i in range(n - 1)]; L = sum(seg)
    a, z = pts[0], pts[-1]; chord = math.hypot(z.x() - a.x(), z.y() - a.y())
    # 1) 직선: 시작-끝 거리가 획 길이에 가깝고 휜 정도가 작음 (손떨림 감안해 넉넉하게)
    if chord > 0.8 * L and _dev(pts, a, z) < 0.12 * chord: return "line", [a, z]
    # 2) 화살표: 곧게 가다가 끝에서 꺾여 되돌아오는 획 (선 + 화살촉을 한 번에 그림)
    far = max(range(n), key=lambda i: math.hypot(xs[i] - a.x(), ys[i] - a.y())); tip = pts[far]; main = math.hypot(tip.x() - a.x(), tip.y() - a.y())
    if main > 40 and 0 < far < n - 1:
        shaft = sum(seg[:far])
        tail = sum(seg[far:])
        if shaft > 0 and main > 0.8 * shaft and _dev(pts[:far + 1], a, tip) < 0.12 * main and 0.06 * main < tail < 0.7 * main:
            back = max(math.hypot(q.x() - tip.x(), q.y() - tip.y()) for q in pts[far:])
            if back < 0.5 * main: return "arrow", [a, tip]
    if n >= 20 and min(bw, bh) > 0.6 * max(bw, bh):  # 별 (시작·끝이 조금 어긋나도 됨)
        sf = _star_fit(pts)
        if sf: return "star", sf
    if chord > 0.3 * max(bw, bh): return None  # 닫힌 도형이 아님
    if min(bw, bh) < 14: return None
    V = _dp(pts, 0.07 * math.hypot(bw, bh))
    if len(V) > 1 and math.hypot(V[0].x() - V[-1].x(), V[0].y() - V[-1].y()) < 0.3 * max(bw, bh): V = V[:-1]  # 시작=끝이면 중복 꼭짓점 제거
    if len(V) == 3 and abs(_area(V)) > 0.12 * bw * bh: return "tri", V  # 세모
    st = _star(pts, V, bw, bh)
    if st: return "star", st  # 별
    cx, cy, ra, rb = (x0 + x1) / 2, (y0 + y1) / 2, bw / 2, bh / 2
    tol = 0.16 * min(bw, bh)  # 사각형: 점들이 테두리 근처에 몰려 있는지
    near = sum(1 for q in pts if min(q.x() - x0, x1 - q.x(), q.y() - y0, y1 - q.y()) < tol) / n
    ell = sum(1 for q in pts if 0.8 <= math.hypot((q.x() - cx) / ra, (q.y() - cy) / rb) <= 1.2) / n
    if near > 0.85 and near >= ell: return "rect", [QPointF(x0, y0), QPointF(x1, y1)]
    if ell > 0.85: return "circle", [QPointF(x0, y0), QPointF(x1, y1)]
    return None


def add_ratio_button(bar, layout):  # 크기 입력줄의 [비율] 버튼: 16:9 / 9:16 / 1:1 중에 고르면 영역이 그 비율로 바뀌고 비율이 고정됨 (자유: 고정 풀기)
    rb = QPushButton("비율"); rb.setFocusPolicy(Qt.NoFocus); rb.setToolTip("영역 비율 고르기 (16:9 / 9:16 / 1:1)"); rb.setStyleSheet("font-size:11px;min-width:34px")
    def pick(rw, rh, label): bar.set_ratio(rw, rh); rb.setText(label)
    def free(): bar.lock.setChecked(False); rb.setText("비율")
    def manual():  # 가로 칸·세로 칸에 직접 써서 지정: 둘 다 100 이상이면 그 크기(해상도)로 맞추고, 작으면 비율로 씀
        import math
        from PySide6.QtWidgets import QDialog, QLineEdit, QFormLayout, QDialogButtonBox
        from PySide6.QtGui import QDoubleValidator
        d = QDialog(); d.setWindowFlags(d.windowFlags() | Qt.WindowStaysOnTopHint); d.setWindowTitle("비율 직접 입력")
        lay = QFormLayout(d)
        info = QLabel("가로·세로를 쓰세요\n작은 값(예: 4 / 3)은 비율, 100 이상(예: 1920 / 1080)은 그 크기로 맞춰요")
        lay.addRow(info)
        ew, eh = QLineEdit(), QLineEdit()
        for e in (ew, eh): e.setValidator(QDoubleValidator(0.1, 20000, 2)); e.setAlignment(Qt.AlignCenter)
        ew.setPlaceholderText("예: 1920"); eh.setPlaceholderText("예: 1080")
        lay.addRow("가로", ew); lay.addRow("세로", eh)
        bb = QDialogButtonBox(); ok = bb.addButton("적용", QDialogButtonBox.AcceptRole); bb.addButton("취소", QDialogButtonBox.RejectRole); lay.addRow(bb)
        def go():
            try: a, b = float(ew.text().replace(",", ".")), float(eh.text().replace(",", "."))
            except ValueError: info.setText("가로와 세로를 모두 숫자로 쓰세요"); return
            if b <= 0 or not (0.1 <= a / b <= 10): info.setText("알 수 없는 값입니다. 다시 쓰세요 (비율 0.1~10)"); return
            d.accept()
        ok.clicked.connect(go); bb.rejected.connect(d.reject); ew.returnPressed.connect(lambda: eh.setFocus()); eh.returnPressed.connect(go)
        ew.setFocus()
        if not d.exec(): return
        a, b = float(ew.text().replace(",", ".")), float(eh.text().replace(",", "."))
        if a >= 100 and b >= 100:  # 해상도: 그 크기로 맞추고 그 비율로 고정
            a, b = int(a), int(b); bar.lock.setChecked(False); bar.ew.setText(str(a)); bar.eh.setText(str(b)); bar.dirty = True; bar.apply()
            g = math.gcd(a, b); rw, rh = a // g, b // g
            bar.lock.setChecked(True); bar.ratio = a / b; rb.setText(f"{rw}:{rh}" if rw <= 50 and rh <= 50 else "%.2f" % (a / b)); return
        bar.set_ratio(a / b, 1.0); rb.setText(f"{a:g}:{b:g}")
    rb.clicked.connect(lambda: menu_at(rb, [("16:9  가로 영상", lambda: pick(16, 9, "16:9"), None), ("9:16  세로 영상 (쇼츠)", lambda: pick(9, 16, "9:16"), None),
                                           ("1:1  정사각형", lambda: pick(1, 1, "1:1"), None), ("직접 입력…", manual, None), ("자유 (비율 고정 풀기)", free, None)]))
    bar.lock.toggled.connect(lambda on: None if on else rb.setText("비율"))
    layout.addWidget(rb); bar.rb = rb


class RecSize(BarBase):  # 녹화 영역 위쪽의 크기 입력줄: 가로 [잠금] 세로 [전체]  (녹화 전에만 보임, 녹화에는 안 찍힘)
    def __init__(self, pal, frame):
        super().__init__(); self.pal, self.frame = pal, frame
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        style_bar(self)
        from PySide6.QtWidgets import QLineEdit
        from PySide6.QtGui import QIntValidator
        self.setStyleSheet(BAR_CSS + "QLineEdit{background:#262b3b;color:white;border:1px solid #2f3650;border-radius:5px;padding:2px 4px;min-width:62px;max-width:62px;font-size:12px}"
                           "QLineEdit:focus{border:1px solid #a463f2}QPushButton{min-width:24px;min-height:24px;padding:0 2px}")
        h = QHBoxLayout(self); h.setContentsMargins(6, 3, 6, 3); h.setSpacing(4)
        self.ew, self.eh = QLineEdit(), QLineEdit()
        self.dirty = False  # 숫자를 직접 고친 경우에만 적용 (포커스만 빠져나갈 땐 옛 숫자로 영역이 바뀌지 않게)
        for e in (self.ew, self.eh): e.setValidator(QIntValidator(40, 20000)); e.setAlignment(Qt.AlignCenter); e.editingFinished.connect(self.apply); e.textEdited.connect(self.touch)
        self.lock = QPushButton("🔓"); self.lock.setCheckable(True); self.lock.setFocusPolicy(Qt.NoFocus)
        self.lock.toggled.connect(lambda on: self.lock.setText("🔒" if on else "🔓"))
        self.fs = QPushButton("⛶"); self.fs.setFocusPolicy(Qt.NoFocus); glyph_icon(self.fs, "⛶"); self.fs.clicked.connect(self.full)
        for w in (self.ew, self.lock, self.eh, self.fs): h.addWidget(w)
        add_ratio_button(self, h); self.ratio = 1.0
    def set_ratio(self, rw, rh):  # 지금 영역의 가로를 기준으로 고른 비율로 바꿈 (왼쪽 위 고정, 화면 밖으로는 안 나가게 줄임)
        f = self.frame
        if f.locked or not f.isVisible(): return
        r = f.rect_now(); g = self.dpr()[1]
        if f.free_move:
            for q in QApplication.screens(): g = g.united(q.geometry())
        w = r.width(); h = round(w * rh / rw)
        if r.y() + h > g.y() + g.height(): h = g.y() + g.height() - r.y(); w = round(h * rw / rh)
        if r.x() + w > g.x() + g.width(): w = g.x() + g.width() - r.x(); h = round(w * rh / rw)
        nr = QRect(r.x(), r.y(), max(40, w), max(40, h)); f.set_rect(nr)
        if f.changed: f.changed(nr)
        self.lock.setChecked(True); self.ratio = rw / rh; self.sync()
    def dpr(self):
        scr = QApplication.screenAt(self.frame.rect_now().center()) or QApplication.primaryScreen(); return scr, scr.geometry(), scr.devicePixelRatio()
    def touch(self, _=None): self.dirty = True
    def sync(self):  # 지금 녹화 영역의 실제 픽셀 크기 표시 (입력 중이면 건드리지 않음)
        r = self.frame.rect_now(); d = self.dpr()[2]; w, h = int(r.width() * d) // 2 * 2, int(r.height() * d) // 2 * 2
        if not (self.ew.hasFocus() and self.dirty): self.ew.setText(str(w))
        if not (self.eh.hasFocus() and self.dirty): self.eh.setText(str(h))
        if not self.lock.isChecked(): self.ratio = w / max(1, h)
    def apply(self):  # 입력한 크기로 영역 변경 (왼쪽 위 고정, 화면 밖으로는 안 나감)
        f = self.frame
        if not self.dirty: self.sync(); return  # 숫자를 고치지 않았으면 아무것도 바꾸지 않음
        self.dirty = False
        if f.locked or not f.isVisible(): return
        try: w, h = int(self.ew.text()), int(self.eh.text())
        except ValueError: self.sync(); return
        r = f.rect_now(); scr, g, d = self.dpr(); cw, ch = int(r.width() * d), int(r.height() * d)
        if self.lock.isChecked():
            if w != cw: h = round(w / self.ratio)
            elif h != ch: w = round(h * self.ratio)
        nr = QRect(r.x(), r.y(), int(max(40, min(round(w / d), g.right() - r.x() + 1))), int(max(40, min(round(h / d), g.bottom() - r.y() + 1))))
        f.set_rect(nr)
        if f.changed: f.changed(nr)
    prev = None  # 전체로 바꾸기 직전의 영역 (전체 상태에서 다시 누르면 여기로 돌아감)
    def full(self):  # 영역을 지금 있는 모니터 전체로 (이미 전체면 이전 크기로 되돌림)
        f = self.frame
        if f.locked or not f.isVisible(): return
        g = self.dpr()[1]
        if f.is_full():
            if self.prev is None or self.prev == g: return
            r, self.prev = QRect(self.prev).intersected(g), None
        else: self.prev = f.rect_now(); r = g
        f.set_rect(r)
        if f.changed: f.changed(r)
    def avoid(self, g):  # 크기 입력줄이 다른 도구창(상단바·도구·녹화 막대)을 가리지 않게 빈 구석으로 비켜 줌
        p = self.pal; others = [w for w in (p, getattr(p, "bar", None), getattr(p, "tools", None), getattr(p, "recbar", None)) if w is not None and w is not self and w.isVisible()]
        w, h = self.width(), self.height()
        def free(x, y): return not any(QRect(x, y, w, h).intersects(o.geometry().adjusted(-4, -4, 4, 4)) for o in others)
        if free(self.x(), self.y()): return
        cands = [(g.x() + 6, g.y() + 6), (g.right() - w - 6, g.y() + 6), (g.x() + 6, g.bottom() - h - 6), (g.right() - w - 6, g.bottom() - h - 6)]
        cands += [(g.x() + (g.width() - w) // 2 + dx, g.bottom() - h - 6) for dx in (0, -200, 200, -400, 400)]
        for x, y in cands:
            if free(x, y): self.move(x, y); return
    def refresh(self):  # 영역이 보이고 녹화 중이 아닐 때만 표시
        f = self.frame
        if not f.isVisible() or f.locked: self.hide(); return
        self.sync(); self.adjustSize(); r = f.rect_now(); g = self.dpr()[1]
        y = r.y() - f.M - self.height() - 2
        if y < g.y(): self.move(g.x() + 6, g.y() + 6)  # 위에 자리가 없으면(전체화면 등) 모니터 왼쪽 위 구석
        else: self.move(max(g.x(), min(r.x(), g.right() - self.width())), y)
        self.avoid(g)
        if not self.isVisible(): self.show()
        self.raise_()
        if WIN:
            try: ctypes.windll.user32.SetWindowDisplayAffinity(int(self.winId()), 0x11 if EXCL else 0)
            except Exception: pass


class SizeBar(BarBase):  # 캡처 영역 위쪽의 크기 입력줄: 가로 [잠금] 세로 [전체]  (숫자를 쓰고 Enter 하면 영역 크기가 바뀜)
    def __init__(self, ed):
        super().__init__(ed); self.ed = ed  # 편집 화면을 소유자로: 윈도우가 항상 소유자 위에 그려 줌 (전체화면에서도 안 가려짐)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        style_bar(self)
        from PySide6.QtWidgets import QLineEdit
        from PySide6.QtGui import QIntValidator
        self.setStyleSheet(BAR_CSS + "QLineEdit{background:#262b3b;color:white;border:1px solid #2f3650;border-radius:5px;padding:2px 4px;min-width:62px;max-width:62px;font-size:12px}"
                           "QLineEdit:focus{border:1px solid #a463f2}QPushButton{min-width:24px;min-height:24px;padding:0 2px}")
        h = QHBoxLayout(self); h.setContentsMargins(6, 3, 6, 3); h.setSpacing(4)
        self.ew, self.eh = QLineEdit(), QLineEdit()
        for e, tip in ((self.ew, "가로 크기 (px) - 숫자를 쓰고 Enter"), (self.eh, "세로 크기 (px) - 숫자를 쓰고 Enter")):
            e.setValidator(QIntValidator(30, 20000)); e.setAlignment(Qt.AlignCenter); e.setToolTip(tip); e.editingFinished.connect(self.apply); e.textEdited.connect(self.touch)
        self.lock = QPushButton("🔓"); self.lock.setCheckable(True); self.lock.setFocusPolicy(Qt.NoFocus); self.lock.setToolTip("가로세로 비율 고정")
        self.lock.toggled.connect(lambda on: self.lock.setText("🔒" if on else "🔓"))
        self.fs = QPushButton("⛶"); self.fs.setFocusPolicy(Qt.NoFocus); glyph_icon(self.fs, "⛶"); self.fs.setToolTip("영역을 모니터 전체로 (전체일 때 다시 누르면 이전 크기)"); self.fs.clicked.connect(ed.select_all)
        for w in (self.ew, self.lock, self.eh, self.fs): h.addWidget(w)
        add_ratio_button(self, h); self.ratio = 1.0
    def set_ratio(self, rw, rh):  # 지금 영역의 가로를 기준으로 고른 비율로 바꿈 (왼쪽 위 고정, 화면 밖으로는 안 나가게 줄임)
        ed = self.ed
        if ed.full is None: return
        g = ed.scr.geometry(); r = QRect(ed.r); w = r.width(); h = round(w * rh / rw)
        if r.y() + h > g.height(): h = g.height() - r.y(); w = round(h * rw / rh)
        if r.x() + w > g.width(): w = g.width() - r.x(); h = round(w * rh / rw)
        r.setWidth(max(30, w)); r.setHeight(max(30, h)); ed.set_region(r)
        self.lock.setChecked(True); self.ratio = rw / rh; self.sync()
    dirty = False
    def touch(self, _=None): self.dirty = True
    def sync(self):  # 현재 영역의 실제 픽셀 크기를 표시 (입력 중이면 건드리지 않음)
        h, w = self.ed.img.shape[:2]
        if not (self.ew.hasFocus() and self.dirty): self.ew.setText(str(w))
        if not (self.eh.hasFocus() and self.dirty): self.eh.setText(str(h))
        if not self.lock.isChecked(): self.ratio = w / max(1, h)
    def apply(self):  # 입력한 크기로 영역 변경 (왼쪽 위 고정, 화면 밖으로는 안 나감)
        ed = self.ed
        if not self.dirty: self.sync(); return  # 숫자를 고치지 않았으면 아무것도 바꾸지 않음
        self.dirty = False
        if ed.full is None: return
        try: w, h = int(self.ew.text()), int(self.eh.text())
        except ValueError: self.sync(); return
        cw, ch = ed.img.shape[1], ed.img.shape[0]
        if self.lock.isChecked():  # 비율 고정: 방금 바뀐 쪽을 기준으로 다른 쪽 계산
            if w != cw: h = round(w / self.ratio)
            elif h != ch: w = round(h * self.ratio)
        g = ed.scr.geometry(); d = ed.d; r = QRect(ed.r)
        nw = int(max(30, min(round(w / d), g.width() - r.x()))); nh = int(max(30, min(round(h / d), g.height() - r.y())))
        r.setWidth(nw); r.setHeight(nh); ed.set_region(r); self.sync()
    def mousePressEvent(self, e): self.ed.bar.mousePressEvent(e)  # 크기 줄의 빈 곳을 잡고 끌어도 도구 막대와 똑같이 전체가 이동
    def mouseMoveEvent(self, e): self.ed.bar.mouseMoveEvent(e)
    def mouseReleaseEvent(self, e): self.ed.bar.mouseReleaseEvent(e)
    def place(self):  # 영역 위쪽 왼쪽 정렬 (자리가 없으면 영역 안쪽 위)
        self.adjustSize(); e = self.ed.geometry(); g = self.ed.scr.geometry()
        y = e.y() + self.ed.oy - self.height() - 4
        if y < g.y(): x, y = g.x() + 6, g.y() + 6  # 위에 자리가 없으면 모니터 왼쪽 위 구석
        else: x = max(g.x(), min(e.x() + self.ed.ox, g.x() + g.width() - self.width()))
        bar = getattr(self.ed, "bar", None)
        if bar is not None and bar.isVisible():  # 도구 막대(위쪽에 뜬 경우)와 겹치면 그 막대 바로 위로, 자리가 없으면 막대 아래로
            r = QRect(x, y, self.width(), self.height()); br = bar.geometry()
            if r.intersects(br):
                if br.y() - self.height() - 4 >= g.y(): y = br.y() - self.height() - 4
                elif br.bottom() + 4 + self.height() <= g.bottom(): y = br.bottom() + 4
        self.move(x, y)


class EditBar(BarBase):  # 캡처 아래에 뜨는 편집 도구 막대 - 녹화 막대와 같은 디자인
    COLS = [c for _, c in RecBar.NAMES]
    CNAMES = [n for n, _ in RecBar.NAMES]

    def __init__(self, ed, screen):
        super().__init__(ed)  # 편집 화면을 소유자로: 항상 편집 화면 위에 그려짐
        self.ed, self.scr, self.ci = ed, screen, 0
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        style_bar(self); self.setStyleSheet(BAR_CSS + "QPushButton{min-width:26px;min-height:26px;padding:0 3px}")
        self.sz = SizeBar(ed)
        self.sizes = {"line": 4, "stamp": 4, "text": 4}  # 도구 묶음별 굵기/크기
        self.btns, self.items, self.split = {}, [], 0  # items: 막대 위젯 목록 (1줄/2줄 배치를 바꾸려고 따로 보관)
        self.folded = str(ed.pal.cfg.value("edit_draw_fold", "1")) in ("1", "true", "True")
        self.outer = QHBoxLayout(self); self.outer.setContentsMargins(6, 4, 8, 4); self.outer.setSpacing(6)  # [접기 화살표] | 1번(그리기 도구 묶음) | 2번(저장·복사·리셋·닫기 묶음)
        self.blk1, self.blk2 = QWidget(self), QWidget(self)
        self.v1, self.v2 = QVBoxLayout(self.blk1), QVBoxLayout(self.blk2)
        for v in (self.v1, self.v2): v.setContentsMargins(0, 0, 0, 0); v.setSpacing(2)
        self.h1, self.h2, self.r1, self.r2 = QHBoxLayout(), QHBoxLayout(), QHBoxLayout(), QHBoxLayout()
        for l in (self.h1, self.h2, self.r1, self.r2): l.setSpacing(2)
        self.v1.addLayout(self.h1); self.v1.addLayout(self.h2); self.v2.addLayout(self.r1); self.v2.addLayout(self.r2)
        def vline():
            f = QFrame(self); f.setFrameShape(QFrame.VLine); return f
        self.d1, self.d2 = vline(), vline()
        class Sink:
            def addWidget(me, w): w.setParent(self); self.items.append(w)
        h = Sink()
        def sep():
            f = QFrame(); f.setFrameShape(QFrame.VLine); h.addWidget(f)
            if not self.split: self.split = len(self.items) - 1  # 첫 구분선 = 도구줄 / 나머지줄 경계
        def add(txt, tip, fn=None, tool=None):
            b = (ToolBtn if tool else QPushButton)(txt); b.setToolTip(tip); b.setFocusPolicy(Qt.NoFocus); glyph_icon(b, txt); h.addWidget(b)
            if tool: b.setCheckable(True); b.clicked.connect(lambda _, k=tool: self.pick(k)); self.btns[tool] = b
            else: b.clicked.connect(fn)
            return b
        for ic, k, tip in [("⊙", "select", "선택 / 이동 (그린 것을 끌어서 옮김)"), ("✏", "pen", "펜"), ("▬", "marker", "형광펜"), ("➚", "arrow", "화살표"), ("↔", "darrow", "양방향 화살표"), ("┄", "dash", "점선"),
                           ("□", "rect", "사각형"), ("○", "circle", "동그라미"), ("▣", "frect", "채운 사각형 (반투명)"), ("◉", "fcircle", "채운 동그라미 (반투명)"), ("①", "stamp", "숫자 도장"), ("▦", "mosaic", "모자이크 (가리기)"),
                           ("T", "text", "글씨"), ("⌫", "eraser", "지우개")]:
            add(ic, tip, tool=k)
        self.btns["arrow"].setChecked(True)
        self.cb = QPushButton(); self.cb.setFocusPolicy(Qt.NoFocus); self.cb.setToolTip("색 고르기"); self.cb.clicked.connect(self.pick_color); h.addWidget(self.cb)
        self.wb = QPushButton(); self.wb.setFocusPolicy(Qt.NoFocus); self.wb.setToolTip("선 굵기 / 숫자도장·글씨 크기 (도구마다 따로 기억)"); self.wb.setStyleSheet("min-width:54px"); self.wb.clicked.connect(self.pick_lw); h.addWidget(self.wb)
        self.tcol = {}  # 도구별로 기억하는 색 (색 번호) - 캡처를 다시 해도, 프로그램을 다시 켜도 지난번 색·굵기·크기로 시작
        try:
            import json; d = json.loads(str(ed.pal.cfg.value("edit_memory", "{}")))
            self.tcol = {k: int(v) for k, v in d.get("tcol", {}).items() if 0 <= int(v) < len(self.COLS)}
            self.sizes.update({k: int(v) for k, v in d.get("sizes", {}).items() if k in self.sizes and 1 <= int(v) <= 64})
        except Exception: self.tcol = {}
        ed.lw = self.sizes["line"]
        self.set_color(self.tcol.get("arrow", 0)); self.wb_text()
        self.af = QPushButton("자동 수정"); self.af.setCheckable(True); self.af.setFocusPolicy(Qt.NoFocus); self.af.setToolTip("펜으로 대충 그린 선·네모·동그라미를 반듯한 도형으로 자동 보정")
        try: self.af.setChecked(str(ed.pal.cfg.value("edit_autofix", "0")) in ("1", "true", "True"))
        except Exception: pass
        self.af.setStyleSheet("QPushButton{min-width:62px}QPushButton:checked{background:transparent;color:#ffe566;font-weight:bold}")  # 켜지면 배경 없이 글씨 색만 밝게
        self.af.toggled.connect(self.set_autofix); h.addWidget(self.af)
        sep()
        self.tg = QPushButton(); self.tg.setFocusPolicy(Qt.NoFocus); self.tg.clicked.connect(self.toggle_fold)  # 휴지통 바로 옆: 윗줄(그리기 도구) 접기/펴기 버튼
        self.tg.setStyleSheet("QPushButton{min-width:22px;max-width:22px;min-height:26px;padding:0;background:rgba(255,255,255,0.20);border:1px solid rgba(255,255,255,0.40);border-radius:6px}QPushButton:hover{background:rgba(255,255,255,0.34)}")
        self.hist = [add("↶", "되돌리기 (Ctrl+Z)", ed.undo), add("↷", "다시 하기 (Ctrl+Y)", ed.do_redo), add("🗑", "그린 것 전부 지우기 (↶ 로 되돌릴 수 있음)", ed.clear_all)]; h.addWidget(self.tg); sep()
        self.endbtns = {}
        def end(txt, ic, tip, fn, bg):  # 저장/복사: 배경 위에서 은은하게 뜨는 유리 느낌 버튼 (누르면 잠깐 "✔ 저장됨/복사됨")
            bt = QPushButton("  " + txt); bt.setIcon(icon(ic)); bt.setIconSize(QSize(18, 18)); bt.setFocusPolicy(Qt.NoFocus); bt.setToolTip(tip)
            bt.setStyleSheet("QPushButton{background:transparent;border:0;border-radius:7px;font-weight:bold;padding:0 6px;min-width:52px}"
                             "QPushButton:hover{background:rgba(255,255,255,0.30)}QPushButton:pressed{background:rgba(255,255,255,0.45)}")
            bt.clicked.connect(fn); h.addWidget(bt); self.endbtns[txt] = bt
        end("저장", "save", "저장 (Ctrl+S)", ed.save, ""); end("복사", "copy", "캡쳐 (Ctrl+C): 클립보드에 담고 닫기 - 바로 Ctrl+V 로 붙여넣기", ed.copy, "")
        self.endbtns["복사"].setText("  캡쳐")  # 버튼 이름은 "캡쳐" (누르면 클립보드에 담고 닫기 버튼을 누른 것처럼 닫힘)
        sep()
        self.sb = QPushButton(""); self.sb.setFocusPolicy(Qt.NoFocus); self.sb.setStyleSheet("min-width:44px"); self.sb.clicked.connect(self.pick_scale); self.sb.hide()  # 저장 크기(%) 버튼은 뺌: 보이지 않고 항상 100%
        self.rs = QPushButton("리셋"); self.rs.setCheckable(True); self.rs.setFocusPolicy(Qt.NoFocus); self.rs.setToolTip("이 캡처를 닫고 바로 영역을 다시 정하는 단계로 (메인 막대의 캡처 버튼을 누른 것과 같음)")
        self.rs.setStyleSheet("QPushButton{background:transparent;color:#e8ecf4;border:0;border-radius:5px;padding:0 14px}QPushButton:hover{background:#2e3a58}QPushButton:checked{background:#d63a3a;font-weight:bold}"); self.rs.clicked.connect(ed.reset); h.addWidget(self.rs)
        self.scb = QWidget(); sh = QHBoxLayout(self.scb); sh.setContentsMargins(0, 0, 0, 0); sh.setSpacing(3)  # 스크롤 [자동] [수동]
        self.scl = QLabel("스크롤"); sh.addWidget(self.scl)
        self.sca = QPushButton("자동"); self.scm = QPushButton("수동")
        for b_, fn_, tip_ in ((self.sca, lambda: ed.scroll_capture(False), "자동 스크롤 캡처: 프로그램이 마우스를 영역 중앙에 고정하고 알아서 아래로 내리며 찍어 한 장으로 이어 붙임 (Esc: 취소)"),
                              (self.scm, lambda: ed.scroll_capture(True), "수동 스크롤 캡처: 마우스는 중앙에 고정, 휠(또는 마우스 위아래)로 직접 스크롤 (Esc 또는 우클릭: 완료)")):
            b_.setFocusPolicy(Qt.NoFocus); b_.setToolTip(tip_); b_.clicked.connect(fn_); sh.addWidget(b_)
        h.addWidget(self.scb)
        self.st = QLabel(""); self.st.hide(); sep()
        add("✕", "닫기 (Esc)", ed.close)
        self.rows = 2  # 항상 2줄
        self.apply_rows(); self.marks(); hover().attach(self)

    def align_divs(self):  # 윗줄 [리셋|✕] 구분선을 아랫줄 [저장|캡쳐|스크롤] 의 두 번째 구분선과 같은 세로선에 맞춤
        try:
            if self.folded or len(self.wdivs) < 3 or not self.rs.isVisible(): return
            self.v2.activate()
            dx = self.wdivs[2].geometry().center().x() - self.wdivs[0].geometry().center().x()
            if dx: self.rs.setFixedWidth(max(20, self.rs.width() + dx))
        except RuntimeError: pass

    def apply_rows(self):  # [◀] | 1번: 그리기 도구(위: 도구·색·굵기·자동 수정 / 아래: ↶ ↷ 🗑) | 2번: 저장·복사 / 리셋·닫기
        for lay in (self.h1, self.h2, self.r1, self.r2, self.outer):
            while lay.count(): lay.takeAt(0)
        for w in self.items:
            if isinstance(w, QFrame): w.hide()  # 예전 구분선은 쓰지 않음
        top = [w for w in self.items[:self.split]]; xb = self.items[-1]
        for w in top[:11]: self.h1.addWidget(w); w.show()  # 윗줄: 선택 ~ ① (11개)
        for w in top[11:] + self.hist: self.h2.addWidget(w); w.show()  # 아랫줄: ▦ T ⌫ · 색 · 굵기 · 자동 수정 · ↶ ↷ 🗑
        self.h1.addStretch(1); self.h2.addStretch(1)
        G = "background:transparent;border:0;border-radius:7px;padding:0 6px;min-width:24px"  # 저장·복사와 같은 크기
        self.rs.setStyleSheet("QPushButton{%s}QPushButton:hover{background:rgba(255,255,255,0.30)}QPushButton:checked{background:#d63a3a;font-weight:bold}" % G)
        self.scb.setStyleSheet("QLabel{color:#e8ecf4;background:transparent}QPushButton{%s}QPushButton:hover{background:rgba(255,255,255,0.30)}QPushButton:pressed{background:rgba(255,255,255,0.45)}" % G.replace("min-width:24px", "min-width:28px").replace("padding:0 6px", "padding:0 4px"))
        xb.setStyleSheet("QPushButton{%s}QPushButton:hover{background:rgba(255,255,255,0.30)}QPushButton:pressed{background:rgba(255,255,255,0.45)}" % G)
        if not hasattr(self, "wdivs"): self.wdivs = []
        for d_ in self.wdivs: d_.hide()
        self.wn = 0
        def grp(lay, ws):  # 버튼 사이에 메인 상단바와 같은 흰 구분선
            for i_, w_ in enumerate(ws):
                if i_:
                    if self.wn >= len(self.wdivs):
                        d_ = DivLine(); d_.setCursor(Qt.ArrowCursor); d_.setToolTip(""); self.wdivs.append(d_)
                    d_ = self.wdivs[self.wn]; self.wn += 1; lay.addWidget(d_); d_.show()
                lay.addWidget(w_)
        if self.folded:  # 간단 모드: 한 줄 (▶ 저장 복사 리셋 ✕)
            grp(self.r1, [self.endbtns["저장"], self.endbtns["복사"], self.scb, self.rs, xb])
            self.v2.setSpacing(0)
        else:  # 펼침: 2번 윗줄 리셋 ✕ / 아랫줄 저장 복사
            self.rs.setProperty("noscale", True); self.rs.setMinimumWidth(0); self.rs.setMaximumWidth(16777215)
            grp(self.r1, [self.rs, xb])
            grp(self.r2, [self.endbtns["저장"], self.endbtns["복사"], self.scb]); self.v2.setSpacing(2)
            QTimer.singleShot(0, self.align_divs); QTimer.singleShot(120, self.align_divs)
        for w in (self.endbtns["저장"], self.endbtns["복사"], self.scb, self.rs, xb): w.show()
        self.tg.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)  # 녹화 막대의 접기/펴기 버튼과 같은 크기 (막대 높이를 꽉 채우지 않음)
        self.outer.addWidget(self.tg); self.outer.addWidget(self.d1); self.outer.addWidget(self.blk1); self.outer.addWidget(self.d2); self.outer.addWidget(self.blk2)
        self.tg.setIcon(icon("tri_r" if self.folded else "tri_l")); self.tg.setIconSize(QSize(16, 16)); self.tg.setToolTip("그리기 도구 펴기" if self.folded else "그리기 도구 접기")
        self.blk1.setVisible(not self.folded); self.d2.setVisible(not self.folded); self.d1.show(); self.tg.show(); self.blk2.show()  # 접으면 1번 묶음이 통째로 숨음
        rescale_bar(self)  # 설정창의 막대 크기(%) 적용
        self.setMinimumSize(0, 0); self.outer.invalidate(); self.outer.activate(); self.adjustSize(); self.resize(self.sizeHint()); self.place()

    def toggle_fold(self):
        self.folded = not self.folded; self.ed.pal.cfg.setValue("edit_draw_fold", self.folded); self.apply_rows(); self.ed.pal.sync_fold()
    def paint_color(self):
        pc = lambda k: self.COLS[self.ci if self.ed.tool == k else self.tcol.get(k, 0)]
        tint_tools(self.btns, pc("pen"), pc("marker"))  # 캡처 막대의 연필·형광펜 아이콘 몸통색 (도구마다 따로 기억한 색)
        self.cb.setStyleSheet(f"QPushButton{{background:{self.COLS[self.ci]};border:2px solid #6b7690;border-radius:9px;min-width:16px;max-width:16px;min-height:16px;max-height:16px}}")
        if hasattr(self, "rows"): rescale_bar(self)
    def pick_lw(self):  # 굵기 목록 (판서와 같은 1~32px, 현재 값에 ✓)
        def setw(w): self.ed.lw = w; self.sizes[self.grp(self.ed.tool)] = w; self.wb_text(); self.save_mem()
        m = QMenu(self.wb); m.setStyleSheet("QMenu{background:#1e2633;color:white;border:1px solid #556}QMenu::item{padding:4px 22px 4px 26px}QMenu::item:selected{background:#3b82f6}")
        for w in (1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32):
            a = m.addAction(f"{w} px"); a.setCheckable(True); a.setChecked(int(self.ed.lw) == w); a.triggered.connect(lambda _=False, w=w: setw(w))
        exec_menu(m, self.wb, True)
    def upd_size(self):  # 버튼에 실제로 저장될 그림 크기(px)를 보여줌
        h, w = self.ed.img.shape[:2]; v = self.ed.scale
        self.sb.setText(f"저장 {round(w * v / 100)}×{round(h * v / 100)}" + (f" ({v}%)" if v != 100 else "")); self.sb.setToolTip("저장/복사될 그림 크기 (px). 눌러서 25~200% 로 바꿈 - 화면에 보이는 그림은 그대로이고 저장할 때만 적용")
    def pick_scale(self):  # 저장/복사 크기: 원본 대비 %, 현재 값에 ✓ (결과 크기 px도 표시)
        def sets(v): self.ed.scale = v; self.upd_size(); self.say(f"{self.sb.text()} 로 저장")
        m = QMenu(self.sb); m.setStyleSheet("QMenu{background:#1e2633;color:white;border:1px solid #556}QMenu::item{padding:4px 22px 4px 26px}QMenu::item:selected{background:#3b82f6}")
        for v in (200, 150, 100, 75, 50, 33, 25):
            a = m.addAction(f"{v}%  ({round(self.ed.img.shape[1] * v / 100)}×{round(self.ed.img.shape[0] * v / 100)})"); a.setCheckable(True); a.setChecked(self.ed.scale == v); a.triggered.connect(lambda _=False, v=v: sets(v))
        exec_menu(m, self.sb, True)
    def pick_color(self):  # 색 이름 목록에서 고르기 (녹화 막대와 같은 목록)
        menu_at(self.cb, [(nm, lambda i=i: self.set_color(i), col) for i, (nm, col) in enumerate(zip(self.CNAMES, self.COLS))], above=True)
    NOCOL = ("select", "eraser", "mosaic")
    def set_color(self, i):
        self.ci = i; self.ed.color = QColor(self.COLS[i]); self.paint_color()
        if self.ed.tool not in self.NOCOL: self.tcol[self.ed.tool] = i  # 지금 도구의 색으로 기억
        self.save_mem()
        self.marks()
    def marks(self):  # 각 도구 버튼 밑에 그 도구의 색 줄
        for k, b in self.btns.items():
            b.mark = None if k in self.NOCOL else QColor(self.COLS[self.tcol.get(k, 0)]); b.update()
    def set_autofix(self, on):
        try: self.ed.pal.cfg.setValue("edit_autofix", "1" if on else "0")
        except Exception: pass
        self.say("자동 수정 " + ("켜짐" if on else "꺼짐"))
    def save_mem(self):  # 색·굵기·크기를 기억해 둠
        try:
            import json; self.ed.pal.cfg.setValue("edit_memory", json.dumps({"tcol": self.tcol, "sizes": self.sizes}))
        except Exception: pass
    def wb_text(self): self.wb.setText(("굵기 " if self.grp(self.ed.tool) == "line" else "크기 ") + str(self.ed.lw))
    @staticmethod
    def grp(k): return k if k in ("stamp", "text") else "line"  # 크기를 따로 기억하는 묶음: 선류 / 숫자도장 / 글씨
    def pick(self, k):
        self.ed.tool = k
        self.ed.lw = self.sizes.get(self.grp(k), self.ed.lw); self.wb_text()
        if k not in self.NOCOL: self.ci = self.tcol.get(k, 0); self.ed.color = QColor(self.COLS[self.ci]); self.paint_color()  # 도구마다 따로 기억한 색 불러오기
        for key, b in self.btns.items(): b.setChecked(key == k)
    def say(self, msg):  # 막대 폭이 변하지 않게 글자 대신, 눌린 저장/복사 버튼을 1.5초 동안 초록 "✔ 저장됨/✔ 복사됨"으로 바꿔 알림 (Ctrl+S/C 로 해도 같음)
        key = "저장" if msg.startswith("저장") else ("복사" if msg.startswith("복사") else None); bt = getattr(self, "endbtns", {}).get(key)
        if bt is None: return
        try:
            if getattr(bt, "_flash", None) is None: bt._flash = (bt.text(), bt.icon(), bt.styleSheet())
            old = bt._flash; bt.setText("✔ " + key + "됨"); bt.setIcon(QIcon())
            bt.setStyleSheet(old[2] + "QPushButton{background:#22b573;border:1px solid rgba(255,255,255,0.7)}QPushButton:hover{background:#22b573}")
            def back():
                try: bt.setText(old[0]); bt.setIcon(old[1]); bt.setStyleSheet(old[2]); bt._flash = None
                except RuntimeError: pass
            QTimer.singleShot(1500, back)
        except RuntimeError: pass
    def home(self):  # 기본 위치: 캡처 아래(없으면 위) 가운데
        self.adjustSize(); self.resize(self.sizeHint()); g = self.scr.geometry(); e = self.ed.geometry()
        x = max(g.x(), min(e.x() + (e.width() - self.width()) // 2, g.x() + g.width() - self.width()))
        y = e.bottom() + 4
        if y + self.height() > g.y() + g.height():
            y = e.y() - self.height() - 4
            if y < g.y(): return QPoint(g.x() + (g.width() - self.width()) // 2, g.y() + 8)  # 위·아래 모두 자리가 없으면(전체화면) 모니터 중앙 상단
        return QPoint(x, y)
    def mousePressEvent(self, e):  # 도구 막대 빈 곳을 잡고 끌면 영역+도구 막대+크기줄이 함께 이동 (영역이 더 못 움직이는 전체화면 등에서는 막대만)
        if e.button() == Qt.LeftButton: self.drag = (e.globalPosition().toPoint(), QRect(self.ed.r), self.pos())
    def mouseMoveEvent(self, e):
        if not getattr(self, "drag", None): return
        g0, r0, p0 = self.drag; d = e.globalPosition().toPoint() - g0; sg = self.scr.geometry()
        nr = QRect(r0); nr.translate(d); nr.moveLeft(max(0, min(nr.left(), sg.width() - nr.width()))); nr.moveTop(max(0, min(nr.top(), sg.height() - nr.height())))
        if nr == r0:  # 영역이 못 움직이면 막대만 따로 이동
            self.manual = QRect(self.ed.r); t = p0 + d
            self.move(max(sg.left(), min(t.x(), sg.right() - self.width() + 1)), max(sg.top(), min(t.y(), sg.bottom() - self.height() + 1))); self.sz.place(); self.raise_(); self.sz.raise_(); return
        self.manual = None; self.ed.bar_drag = True; self.ed.set_region(nr)  # 기능창으로 옮기는 동안에도 테두리를 끌 때처럼 정지 그림을 숨기고 실제 화면을 보여줌
    def mouseReleaseEvent(self, e):
        self.drag = None
        if getattr(self.ed, 'bar_drag', False): self.ed.bar_drag = False; self.ed.update()
    def place(self):  # 기본 위치 + 사용자가 끌어서 옮긴 만큼 (영역을 조정해도 같은 간격 유지)
        if getattr(self, "manual", None) is not None and self.manual == self.ed.r and self.isVisible():  # 막대만 옮겨 둔 자리 유지 (영역이 그대로일 때)
            self.upd_size(); self.sz.sync(); self.sz.place(); self.raise_(); self.sz.raise_(); return
        self.manual = None; self.upd_size(); self.move(self.home()); self.sz.sync(); self.sz.place(); self.raise_(); self.sz.raise_()  # 편집 화면 위에 항상 보이게
    def setVisible(self, v):  # 크기 입력줄도 같이 보이고 숨김. 이 막대들은 화면 캡처/녹화에 찍히지 않게 함 (전체화면 캡처처럼 영역 안에 떠 있어도 안 찍힘)
        super().setVisible(v); self.sz.setVisible(v)
        if v and WIN:
            for w in (self, self.sz):
                try: ctypes.windll.user32.SetWindowDisplayAffinity(int(w.winId()), 0x11 if EXCL else 0)
                except Exception: pass


class Palette(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setWindowTitle("설정")
        self.setStyleSheet("QWidget{background:transparent;color:white}QPushButton{padding:8px;border:1px solid rgba(255,255,255,0.35);border-radius:4px;background:rgba(0,0,0,0.18)}"
                           "QPushButton:hover{background:rgba(255,255,255,0.18)}QSpinBox,QComboBox{background:rgba(20,16,40,0.55);border:1px solid rgba(255,255,255,0.3);padding:3px}"
                           "QAbstractItemView{background:#2b2350;color:white;selection-background-color:#b0408c}QComboBox QAbstractItemView{background:#2b2350}"
                           "QCheckBox::indicator{width:15px;height:15px;border:1px solid rgba(255,255,255,0.8);border-radius:3px;background:rgba(20,16,40,0.55)}QCheckBox::indicator:checked{background:#3b82f6}")
        self.fx, self.rec, self.region, self.sec, self.sels = Effects(), None, None, 0, []
        self.frame = Frame(); self.rsize = RecSize(self, self.frame); self.frame.sizebar = self.rsize
        with mss.mss() as s: self.mons = s.monitors[1:]
        g = QGridLayout(self)
        ttl = QLabel("⚙ 설정"); ttl.setStyleSheet("font-weight:bold;font-size:14px"); g.addWidget(ttl, 0, 0)
        self.info = QLabel("영역을 먼저 지정하세요"); self.info.setWordWrap(True); g.addWidget(self.info, 1, 0, 1, 2)
        self.fps = QSpinBox(); self.fps.setRange(5, 60); self.fps.setValue(30); self.fps.setPrefix("FPS ")
        g.addWidget(self.fps, 2, 0, 1, 2)
        self.recbtn = QPushButton("● 녹화 시작")  # 화면에는 안 넣음 (상태 글자 보관용)
        self.last, self.mode, self.bar, self.shown, self.auds = None, None, None, [], []
        self.qual = QComboBox(); self.qual.addItems(["화질 높음 (원본 크기)", "화질 보통 (75% 크기)", "화질 낮음 (50% 크기, 용량 작음)"])
        g.addWidget(self.qual, 3, 0, 1, 2)
        self.asys = QCheckBox("🔊 컴퓨터 소리 녹음"); self.amic = QCheckBox("🎤 마이크 녹음")
        self.micsel = QComboBox(); self.micsel.setToolTip("녹음에 쓸 마이크 고르기"); self.micsel.setEnabled(False)
        mb = QVBoxLayout(); mb.setSpacing(2); mb.setContentsMargins(0, 0, 0, 0); mb.addWidget(self.amic); mb.addWidget(self.micsel)
        self.amaster = QCheckBox("🎚 소리 보정 (고음질 · 터짐 방지)"); self.amaster.setToolTip("48kHz 스테레오 고음질로 저장하고, 큰 소리가 깨지지 않게 다듬습니다")
        g.addWidget(self.asys, 4, 0, 1, 2); g.addLayout(mb, 5, 0, 1, 2)
        self.acam = QCheckBox("📹 웹캠 겹치기"); self.acampos = QComboBox(); self.acampos.addItems(["오른쪽 아래", "왼쪽 아래", "왼쪽 위", "오른쪽 위"]); self.acount = QCheckBox("⏱ 녹화 시작 전 3초 카운트다운")
        self.adelay = QCheckBox("⏱ 캡처 3초 뒤에 찍기 (지연 캡처)"); self.arun = QCheckBox("🚀 윈도우 시작 시 자동 실행")
        g.addWidget(self.amaster, 15, 0, 1, 2); camrow = QHBoxLayout(); camrow.setContentsMargins(0, 0, 0, 0); camrow.addWidget(self.acam); camrow.addWidget(self.acampos); camrow.addStretch(); g.addLayout(camrow, 6, 0, 1, 2); g.addWidget(self.acount, 7, 0, 1, 2); g.addWidget(self.adelay, 10, 0, 1, 2); g.addWidget(self.arun, 11, 0, 1, 2)
        hb = QPushButton("⌨ 단축키 설정"); hb.clicked.connect(self.hotkey_dialog); g.addWidget(hb, 14, 0, 1, 2)
        info = f"{COPYRIGHT}<br>{NOTICE_SHORT}" + (f"<br><a href='{LINK_URL}' style='color:#ffffff;font-weight:bold'>{LINK_TEXT or LINK_URL}</a>" if LINK_URL else "")  # 저작권 문구 + (있으면) 링크
        cl = QLabel(info); cl.setTextFormat(Qt.RichText); cl.setOpenExternalLinks(True); cl.setWordWrap(True); cl.setAlignment(Qt.AlignCenter)
        cl.setStyleSheet("color:rgba(255,255,255,0.9);font-size:10px;padding-top:4px")
        self.flow_on = QCheckBox("✨ 숨은 띠 반짝임 사용"); self.flow = QSpinBox(); self.flow.setRange(5, 600); self.flow.setSingleStep(5); self.flow.setPrefix("간격 "); self.flow.setSuffix(" 초")
        self.flow_on.setToolTip("막대가 가장자리에 숨어 있을 때, 정한 간격마다 빛줄기가 한 번 지나갑니다 (체크 안 하면 동작 안 함)")
        g.addWidget(self.flow_on, 16, 0, 1, 2); g.addWidget(self.flow, 17, 0, 1, 2)
        self.edge = QSpinBox(); self.edge.setRange(10, 48); self.edge.setSingleStep(2); self.edge.setPrefix("숨었을 때 보이는 띠 크기 "); self.edge.setSuffix(" px")
        self.edge.setToolTip("세로 막대가 끝선에 숨었을 때 가장자리에 보이는 띠의 굵기 (기본 16)"); g.addWidget(self.edge, 18, 0, 1, 2)
        self.fold_rec = QComboBox(); self.fold_rec.addItems(["녹화 막대 그리기 도구: 펼침", "녹화 막대 그리기 도구: 접힘"])
        self.fold_cap = QComboBox(); self.fold_cap.addItems(["캡처 막대 그리기 도구: 펼침", "캡처 막대 그리기 도구: 접힘"])
        self.fold_rec.setToolTip("녹화 막대를 열었을 때 그리기 도구(펜~지우개·색·굵기·되돌리기)를 펼쳐 둘지 접어 둘지 (막대의 ◀/▶ 버튼으로도 바꿀 수 있고, 마지막 상태가 여기에 반영됩니다)")
        self.fold_cap.setToolTip("캡처 편집 막대를 열었을 때 윗줄(그리기 도구·색·굵기)을 펼쳐 둘지 접어 둘지 (막대의 ◀/▶ 버튼으로도 바꿀 수 있고, 마지막 상태가 여기에 반영됩니다)")
        g.addWidget(self.fold_rec, 19, 0, 1, 2); g.addWidget(self.fold_cap, 20, 0, 1, 2); g.addWidget(cl, 21, 0, 1, 2)
        self.astealth = QCheckBox("🥷 스텔스 ON (OBS·캡처·녹화에 도구 안 찍힘)")
        self.astealth.setToolTip("ON: 도구 막대와 설정창이 OBS·화면 캡처·녹화에 찍히지 않습니다 (기본)\nOFF: 도구 막대와 설정창이 OBS·캡처·녹화에 그대로 찍힙니다 (판서 설명할 때)")
        g.addWidget(self.astealth, 22, 0, 1, 2)
        self.bscale = QSpinBox(); self.bscale.setRange(70, 120); self.bscale.setSingleStep(5); self.bscale.setSuffix(" %"); self.bscale.setPrefix("녹화·캡처 막대 크기  "); self.bscale.setValue(BAR_SCALE[0]); self.bscale.setKeyboardTracking(False)
        self.bscale.valueChanged.connect(self.set_bar_scale); g.addWidget(self.bscale, 23, 0, 1, 2)
        self.cfg = QSettings("panseo", "rec")
        try: BAR_SCALE[0] = max(70, min(120, int(self.cfg.value("bar_scale", 100))))  # 녹화·캡처 막대 크기(%)
        except Exception: BAR_SCALE[0] = 100
        try: TOOL_SCALE[0] = max(70, min(150, int(self.cfg.value("tool_scale", 100))))  # 판서 도구창 크기(%)
        except Exception: TOOL_SCALE[0] = 100
        self.out = self.cfg.value("out", OUT)
        self.acampos.setCurrentIndex(int(self.cfg.value("cam_pos", 0))); self.acampos.currentIndexChanged.connect(lambda k: self.cfg.setValue("cam_pos", k))  # 웹캠 위치
        self.qual.setCurrentIndex(int(self.cfg.value("quality", 0))); self.qual.currentIndexChanged.connect(lambda k: self.cfg.setValue("quality", k))
        for cb, key in ((self.asys, "audio_sys"), (self.amic, "audio_mic"), (self.acam, "webcam"), (self.acount, "countdown"), (self.adelay, "cap_delay"), (self.amaster, "audio_master")):
            cb.setChecked(str(self.cfg.value(key, "true" if key in ("audio_master", "audio_sys") else "false")).lower() == "true")
            cb.toggled.connect(lambda v, k=key: self.cfg.setValue(k, bool(v)))
        for _k in ("pen", "marker"):  # 저장된 연필·형광펜 커서 크기/끝 색 불러오기 (바꾸는 곳은 판서 도구창의 크기·색 조절)
            try: CUR_SIZE[_k] = max(16, min(64, int(self.cfg.value("pencur_" + _k, 32))))
            except Exception: pass
        try:
            global CUR_COL
            _pi = int(self.cfg.value("pencol", 0)); CUR_COL = [None, "#000000", "#ffffff", "#ff0000", "#0066ff", "#00aa00", "#ffd400", "#ff4fa3"][_pi]
        except Exception: pass
        st_on = str(self.cfg.value("stealth", "true")).lower() == "true"  # 스텔스: 기본 ON (지금까지처럼 도구가 캡처에 안 찍힘)
        self.astealth.setChecked(st_on); apply_exclude(st_on)
        def stealth_apply(v):
            trace("setting stealth=%s" % v); self.cfg.setValue("stealth", bool(v)); apply_exclude(bool(v))
            self.astealth.setText("🥷 스텔스 ON (OBS·캡처·녹화에 도구 안 찍힘)" if v else "🥷 스텔스 OFF (OBS·캡처·녹화에 도구가 찍힘)")
        self.astealth.toggled.connect(stealth_apply); stealth_apply(st_on)
        try: sec = max(5, min(600, int(self.cfg.value("flow_sec2", 20))))
        except Exception: sec = 20
        on = str(self.cfg.value("flow_on2", "true")).lower() == "true"
        self.flow.setValue(sec); self.flow_on.setChecked(on)
        def flow_apply(*_):  # 사용 체크하면 시간 칸이 켜지고, 체크 안 하면 반짝임 없음
            on = self.flow_on.isChecked(); trace("setting flow on=%s sec=%s" % (on, self.flow.value())); self.flow.setEnabled(on); FLOW_SEC[0] = self.flow.value() if on else 0
            self.cfg.setValue("flow_on2", on); self.cfg.setValue("flow_sec2", self.flow.value())
        self.flow_on.toggled.connect(flow_apply); self.flow.valueChanged.connect(flow_apply); flow_apply()
        try: ev = max(10, min(48, int(self.cfg.value("edge_px", 16))))
        except Exception: ev = 16
        self.edge.setValue(ev); EDGE_PX[0] = ev
        def edge_apply(v):
            trace("setting edge_px=%s" % v); EDGE_PX[0] = v; self.cfg.setValue("edge_px", v); b = getattr(self, "bar", None)
            if b is not None and b.dock is not None and b.hidden: b.fold(False); b.fold(True)  # 숨어 있는 중이면 새 크기로 다시 숨김
        self.edge.valueChanged.connect(edge_apply)
        self.sync_fold()
        self.fold_rec.currentIndexChanged.connect(lambda i: self.set_fold("rec", i == 1)); self.fold_cap.currentIndexChanged.connect(lambda i: self.set_fold("cap", i == 1))
        self.fill_mics(False); self.amic.toggled.connect(self.on_mic); self.asys.toggled.connect(self.on_sys); self.acam.toggled.connect(self.on_cam)
        self.micsel.currentIndexChanged.connect(lambda _: self.cfg.setValue("mic_name", self.micsel.currentData() or ""))
        self.micsel.setEnabled(self.amic.isChecked())
        if WIN and str(self.cfg.value("autorun_init", "0")) != "1":  # 기본값 = 켜짐: 처음 한 번만 자동 실행을 등록하고, 이후에는 사용자가 정한 대로(체크 해제하면 해제 유지)
            self.cfg.setValue("autorun_init", "1")
            try: autorun_set(True)
            except Exception: pass
        self.arun.setChecked(autorun_get()); self.arun.setEnabled(WIN); self.arun.toggled.connect(self.set_autorun)
        for k in HK:
            try: HK[k] = int(self.cfg.value("hk_" + k, HK[k]))
            except Exception: pass
        self.pause_ev, self.counting, self.hks = threading.Event(), False, {}
        self.countdown = Countdown()
        os.makedirs(self.out, exist_ok=True)
        fb = QPushButton("저장 폴더 지정"); fb.clicked.connect(self.pick_folder); g.addWidget(fb, 8, 0, 1, 2)
        self.folder = QLabel(self.out); self.folder.setWordWrap(True); g.addWidget(self.folder, 9, 0, 1, 2)
        self.sysmon = None
        g.addWidget(QLabel("작동 모니터 (지정하면 그 모니터에서만 작동)"), 12, 0, 1, 2)
        self.combo = QComboBox(); self.combo.addItem("전체 모니터")
        for i, sc in enumerate(QApplication.screens()):
            self.combo.addItem(f"모니터 {i + 1} ({sc.geometry().width()}x{sc.geometry().height()})")
        self.combo.currentIndexChanged.connect(lambda k: self.set_sysmon(k - 1 if k > 0 else None)); g.addWidget(self.combo, 13, 0, 1, 2)
        self.ptr = PointerFx(self.fx); self.flash = ClickFlash(); self.flash.fx = self.fx; self.board = Board(); self.tools = ToolBar(self.board, self); self.recbar = RecBar(self)
        try: self.tools.apply_memory(); self.recbar.paint_color(self.board.color.name()); self.recbar.sync_width()  # 지난번 색·굵기로 시작
        except Exception: pass
        self.f6 = self.f7 = self.f8 = self.f9 = False; self.hk = QTimer(self); self.hk.timeout.connect(self.poll_hotkey); self.hk.start(60)
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick)
        self.cards(g, [("녹화", range(1, 4)), ("스텔스 (OBS · 캡처)", (22,)),  ("소리 · 화면", range(4, 7)), ("저장 폴더", range(8, 10)), ("시작 (3초 설정 모음)", (7, 10, 11)), ("작동 모니터", range(12, 14)), ("단축키 · 음질", range(14, 16)), ("세로형 숨기기", range(16, 19)), ("그리기 도구 시작 상태", range(19, 21))])  # 묶음별 상자
        self.move(60, 120)

    def cards(self, g, groups):  # 설정 항목을 묶음별 상자(왼쪽 색 띠 + 제목)로 감쌈. groups: [(제목, 줄 번호들)]
        items = []
        for i in range(g.count()):
            it = g.itemAt(i); r, c, rs, cs = g.getItemPosition(i); items.append((it.widget(), it.layout(), it.alignment(), r, c, rs, cs))
        for wd, ly, al, *_ in items:
            if wd is not None: g.removeWidget(wd)
            else: g.removeItem(ly); ly.setParent(None)
        items.sort(key=lambda t: t[3]); row = 0
        for wd, ly, al, r, c, rs, cs in items:  # 맨 위 줄(제목·✕)
            if r == 0: g.addWidget(wd, 0, c, rs, cs, al)
        for ti, rws in groups:
            row += 1; card = QFrame(); card.setObjectName("card")
            card.setStyleSheet("#card{background:rgba(0,0,0,0.16);border:1px solid rgba(255,255,255,0.30);border-left:4px solid #ff6ec7;border-radius:8px}")
            v = QVBoxLayout(card); v.setContentsMargins(10, 6, 8, 8); v.setSpacing(4)
            t = QLabel(ti); t.setStyleSheet("font-weight:bold;font-size:12px;color:#ffd0ec;background:transparent"); v.addWidget(t)
            for wd, ly, al, r, c, rs, cs in items:
                if r in rws: v.addWidget(wd) if wd is not None else v.addLayout(ly)
            g.addWidget(card, row, 0, 1, 2)
        for wd, ly, al, r, c, rs, cs in items:  # 맨 아래 글(저작권)은 상자 밖
            if r > 0 and not any(r in rws for _, rws in groups): row += 1; g.addWidget(wd, row, c, rs, cs, al) if wd is not None else g.addLayout(ly, row, c, rs, cs)

    def sync_fold(self):  # 막대의 ◀/▶ 로 바꾼 상태를 설정창 선택에 맞춤
        for cb, key in ((self.fold_rec, "rec_draw_fold"), (self.fold_cap, "edit_draw_fold")):
            on = str(self.cfg.value(key, "1")) in ("1", "true", "True"); cb.blockSignals(True); cb.setCurrentIndex(1 if on else 0); cb.blockSignals(False)
    def set_bar_scale(self, v):  # 설정창: 녹화 막대·캡처 편집 막대 크기(%) - 저장하고, 떠 있는 막대에도 바로 적용
        BAR_SCALE[0] = int(v); self.cfg.setValue("bar_scale", int(v))
        for w in [getattr(self, "recbar", None)] + [x for x in QApplication.topLevelWidgets() if isinstance(x, EditBar)]:
            if w is None: continue
            try:
                if isinstance(w, RecBar): w.apply_fold(); w.fit()
                else: w.apply_rows()
                if w.isVisible() and isinstance(w, RecBar): w.place(keep=True)
            except RuntimeError: pass

    def set_fold(self, which, on):  # 설정창에서 고름: 저장하고, 지금 떠 있는 막대에도 바로 적용
        trace("setting fold %s=%s" % (which, on))
        if which == "rec":
            self.cfg.setValue("rec_draw_fold", on); rb = getattr(self, "recbar", None)
            if rb is not None and rb.folded != on:
                rb.folded = on; rb.apply_fold()
                if rb.isVisible(): rb.fit(); rb.place(keep=True)
        else:
            self.cfg.setValue("edit_draw_fold", on)
            for w in QApplication.topLevelWidgets():
                if isinstance(w, EditBar) and w.folded != on:
                    try: w.folded = on; w.apply_rows()
                    except RuntimeError: pass
    def set_sysmon(self, idx, move=False, persist=True):  # move=False: 작동 모니터를 바꿔도 상단바는 제자리 (연동 안 함)  # 시스템 전체를 한 모니터에서만 작동시킴 (None = 전체 모니터)
        trace("set_sysmon idx=%s move=%s" % (idx, move))
        scr = QApplication.screens()
        if idx is not None and not (0 <= idx < len(scr)): idx = None
        self.sysmon = idx
        if persist:
            self.cfg.setValue("sysmon", -1 if idx is None else idx); self._pre_dock = "none"  # 직접 지정하면 붙이기 전 기억은 버림
        self.board.sys_scope = idx; self.frame.free_move = idx is None  # 전체 모니터면 캡처·녹화 영역도 모니터 사이로 옮길 수 있음
        if self.board.ovs: self.board.apply_scope()
        self.tools.scope_btn.setEnabled(idx is None)
        self.tools.scope_btn.setText("전체" if idx is None else f"{idx + 1}번")
        self.ptr.only = self.flash.only = scr[idx].geometry() if idx is not None else None
        if self.region: self.region = None; self.frame.hide(); self.recbar.hide_all(); self.info.setText("영역을 다시 지정하세요")
        if self.bar: self.bar.msg_until = 0; self.bar.refresh()  # 막대 표시도 바로 갱신
        if idx is not None and self.bar and move:  # 위쪽 막대도 그 모니터로
            g = scr[idx].geometry(); self.bar.adjustSize()
            self.bar.move(g.x() + (g.width() - self.bar.width()) // 2, g.y() + 4)
        self.combo.blockSignals(True); self.combo.setCurrentIndex(0 if idx is None else idx + 1); self.combo.blockSignals(False)

    def set_flash(self, on): self.flash.start() if on else self.flash.stop()

    def set_pointer(self, on):  # 실시간 포인트 표시 켜기/끄기 (켜면 영상 합성 효과는 중복 방지로 끔)
        self.fx.live = on
        self.ptr.start() if on else self.ptr.stop()

    def poll_hotkey(self):
        now = {a: pressed(vk) for a, vk in HK.items()}
        hit = lambda a: now[a] and not self.hks.get(a, False)  # 막 눌린 순간만
        if hit("mode") and (self.tools.isVisible() or self.recbar.isVisible()): self.tools.toggle_mode(); self.recbar.pick("pass" if self.board.passing else self.tools.last)
        if hit("redo") and self.board.ovs: self.board.redo()
        if hit("undo") and self.board.ovs: self.board.undo()
        if hit("off") and (self.tools.isVisible() or self.board.ovs): self.tools.close_tools(); self.info.setText("판서 꺼짐")
        if hit("full"): self.full_capture()
        if hit("pause"): self.toggle_pause()
        self.hks = now

    def snap_hidden(self, fn, delay=250):  # 우리 막대/창을 잠깐 숨기고 fn 실행 -> 다시 보임 (화면 캡처에 안 찍히게)
        ws = [w for w in (self.bar, self.tools, self.recbar, self, self.frame) if w is not None and w.isVisible()]
        for w in ws: w.hide()
        def go():
            try: fn()
            finally:
                for w in ws: w.show()
        QTimer.singleShot(delay, go)

    def full_capture(self):  # 단축키: 작동 모니터(또는 마우스가 있는 모니터) 전체를 바로 저장
        if self.rec or self.counting: return
        scr = QApplication.screens(); i = self.sysmon
        sc = scr[i] if i is not None and 0 <= i < len(scr) else (QApplication.screenAt(QCursor.pos()) or scr[0])
        m, d = self.mon_of(sc)
        reg = {"left": m["left"], "top": m["top"], "width": m["width"], "height": m["height"]}
        self.snap_hidden(lambda: self.do_capture(reg))

    def save_board(self):  # 판서(그림 포함)가 올라간 화면을 이미지로 저장
        if not self.board.ovs: self.info.setText("판서 화면이 없습니다"); return
        sc = QApplication.screenAt(self.tools.geometry().center()) or QApplication.primaryScreen()
        m, d = self.mon_of(sc)
        def go():
            try:
                with mss.mss() as sct: img = np.ascontiguousarray(np.array(sct.grab(m))[:, :, :3])
                self.save_capture(img, "board")
            except Exception as e: self.fail("판서 저장", e)
        self.snap_hidden(go)

    def hotkey_dialog(self):  # 단축키 바꾸기
        global PAUSE_FRONT
        from PySide6.QtWidgets import QDialog
        class GradDialog(QDialog):  # 다른 창과 같은 보라 -> 분홍 그라데이션 배경
            def paintEvent(self, _): QPainter(self).fillRect(self.rect(), grad_brush(self.rect()))
        d = GradDialog(self, Qt.Dialog | Qt.WindowStaysOnTopHint); d.setWindowTitle("단축키 설정"); d.setModal(True)
        d.setStyleSheet("QDialog{background:transparent}QLabel{color:white;background:transparent}QComboBox{background:rgba(20,16,40,0.55);color:white;border:1px solid rgba(255,255,255,0.35);padding:4px}"
                        "QComboBox QAbstractItemView{background:#2b2350;color:white;selection-background-color:#b0408c}"
                        "QPushButton{background:rgba(0,0,0,0.25);color:white;border:1px solid rgba(255,255,255,0.35);padding:6px 18px;border-radius:5px}QPushButton:hover{background:#3b82f6}")
        g = QGridLayout(d); combos = {}
        for i, (k, label, _) in enumerate(HK_DEF):
            g.addWidget(QLabel(label), i, 0); cb = QComboBox(); cb.addItems([f"F{n}" for n in range(1, 13)]); cb.setCurrentIndex(HK[k] - 0x70)
            g.addWidget(cb, i, 1); combos[k] = cb
        msg = QLabel(""); msg.setStyleSheet("color:#ffe27a;font-weight:bold;background:transparent"); g.addWidget(msg, len(HK_DEF), 0, 1, 2)
        ok, no = QPushButton("저장"), QPushButton("취소"); g.addWidget(ok, len(HK_DEF) + 1, 0); g.addWidget(no, len(HK_DEF) + 1, 1)
        def save():
            vals = {k: 0x70 + cb.currentIndex() for k, cb in combos.items()}
            if len(set(vals.values())) < len(vals): msg.setText("같은 키가 겹칩니다. 서로 다르게 정하세요."); return
            HK.update(vals)
            for k, v in vals.items(): self.cfg.setValue("hk_" + k, v)
            self.info.setText("단축키 저장됨"); d.accept()
        ok.clicked.connect(save); no.clicked.connect(d.reject)
        d.adjustSize(); sg = (QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()).geometry()
        x = self.x() + self.width() + 8  # 설정 창과 겹치지 않게 바로 옆에
        if x + d.width() > sg.right(): x = max(sg.x(), self.x() - d.width() - 8)
        d.move(x, self.y())
        for ms in (0, 60, 200): QTimer.singleShot(ms, lambda: d.move(x, self.y()))  # 뜬 직후 자동 가운데 정렬로 겹치는 것 방지
        PAUSE_FRONT = True
        try: d.exec()
        finally: PAUSE_FRONT = False

    def win_at(self, screen, gp):  # 마우스 아래 창의 영역 (화면 기준 논리 좌표) - 영역 선택 때 창 하나를 클릭으로 고르기
        if not WIN: return None
        try:
            m, d = self.mon_of(screen); g = screen.geometry()
            px, py = m["left"] + int((gp.x() - g.x()) * d), m["top"] + int((gp.y() - g.y()) * d)
            u, dwm, me, hit = ctypes.windll.user32, ctypes.windll.dwmapi, os.getpid(), []
            def cb(h, _):
                if not u.IsWindowVisible(h) or u.IsIconic(h): return True
                cl = ctypes.c_int(0); dwm.DwmGetWindowAttribute(h, 14, ctypes.byref(cl), 4)  # 가려진(cloaked) 창 제외
                if cl.value: return True
                pid = ctypes.c_ulong(0); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if pid.value == me or u.GetWindowTextLengthW(h) == 0: return True
                if u.GetWindowLongW(h, -20) & (0x80 | 0x08000000 | 0x20): return True  # 보이지 않는 보조 창(도구창·활성화 안 되는 창·클릭 통과 창)은 고르지 않음
                rc = ctypes.wintypes.RECT()
                if dwm.DwmGetWindowAttribute(h, 9, ctypes.byref(rc), 16) != 0: u.GetWindowRect(h, ctypes.byref(rc))
                if rc.left <= px < rc.right and rc.top <= py < rc.bottom: hit.append((rc.left, rc.top, rc.right, rc.bottom)); return False
                return True
            u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(cb), 0)
            if not hit: return None
            l, t, r, b = hit[0]
            l, t, r, b = max(l, m["left"]), max(t, m["top"]), min(r, m["left"] + m["width"]), min(b, m["top"] + m["height"])
            return QRect(int((l - m["left"]) / d), int((t - m["top"]) / d), int((r - l) / d), int((b - t) / d))
        except Exception: return None

    def tools_screen(self, opening=False):  # 필기도구가 뜨는(떠 있는) 모니터: 열려 있으면 지금 있는 모니터, 닫혀 있으면 열 때 뜰 모니터(상단바가 실제로 놓인 모니터)
        if self.tools.isVisible() and not opening:  # 여는 중에는 이미 보이는 상태라 처음 뜬 자리가 아니라 상단바 기준으로 계산
            sc = QApplication.screenAt(self.tools.geometry().center())
            if sc is not None: return sc
        dk = getattr(self.bar, "dock", None)
        return dk[1] if dk is not None else (QApplication.screenAt(self.bar.geometry().center()) or QApplication.primaryScreen())

    def open_tools(self, anchor=None):  # 연필 버튼: 도구 팔레트 열기/닫기 (anchor: 트레이에서 열면 트레이 아이콘 자리)
        trace("open_tools visible=%s" % self.tools.isVisible())
        if self.tools.isVisible(): self.tools.close_tools(); return
        self.board.open(); self.tools.pick("pass")  # 항상 마우스 선택으로 시작
        self.tools.show(); self.tools.adjustSize()
        dk = getattr(self.bar, "dock", None); anchor = anchor if isinstance(anchor, QRect) else None  # 버튼 clicked 신호가 넘기는 True/False 는 무시
        if anchor is not None: place_beside(self.tools, anchor, "up")  # 트레이에서 누르면 아이콘 바로 위
        else:  # 상단바가 어디에 있든(붙었든 떠 있든, 접혔든 펼쳤든) 판서 도구는 상단바가 있는 모니터의 한가운데에 뜸
            sc = self.tools_screen(True)
            def center():  # 창 크기는 처음 그려진 뒤에 달라질 수 있으니 한가운데로 몇 번 더 맞춤 (Windows 배율·글꼴 차이)
                if not self.tools.isVisible(): return
                try:  # 모니터마다 배율이 다르면 옮기는 순간 창 크기가 바뀜: 먼저 그 모니터 소속으로 바꾼 뒤 크기를 다시 재고 맞춤
                    wh = self.tools.windowHandle()
                    if wh is not None and wh.screen() is not sc: wh.setScreen(sc)
                except Exception: pass
                self.tools.adjustSize(); g = sc.geometry()
                self.tools.move(g.x() + (g.width() - self.tools.width()) // 2, g.y() + (g.height() - self.tools.height()) // 2)
                trace("tools center screen=%s geo=%d,%d %dx%d win=%d,%d %dx%d dpr=%.2f" % (sc.name(), g.x(), g.y(), g.width(), g.height(), self.tools.x(), self.tools.y(), self.tools.width(), self.tools.height(), sc.devicePixelRatio()))
            center()
            for ms in (30, 120, 300): QTimer.singleShot(ms, center)
        self.tools.front()

    def shutdown(self):
        trace("shutdown")
        self.quitting = True
        if self.rec: self.toggle_rec()
        QApplication.quit()

    def pick_folder(self):
        dlg = QFileDialog(self, "저장 폴더 선택", self.out); dlg.setFileMode(QFileDialog.Directory); dlg.setOption(QFileDialog.ShowDirsOnly)
        dlg.setWindowFlag(Qt.WindowStaysOnTopHint); d = dlg.selectedFiles()[0] if dlg.exec() and dlg.selectedFiles() else ""
        if d:
            self.out = d; self.cfg.setValue("out", d); self.folder.setText(d)

    def virtual_screen(self):  # 모든 모니터를 합친 가상 화면
        allscr = QApplication.screens(); V = allscr[0].geometry()
        for q in allscr[1:]: V = V.united(q.geometry())
        L, T = min(m["left"] for m in self.mons), min(m["top"] for m in self.mons)
        R, B = max(m["left"] + m["width"] for m in self.mons), max(m["top"] + m["height"] for m in self.mons)
        return VScreen(V, {"left": L, "top": T, "width": R - L, "height": B - T})

    def mon_of(self, screen):  # QScreen -> mss 모니터(실제 픽셀 좌표)
        if isinstance(screen, VScreen): return screen._m, screen.devicePixelRatio()
        g, d = screen.geometry(), screen.devicePixelRatio()
        best = min(self.mons, key=lambda m: abs(m["width"] - g.width() * d) + abs(m["height"] - g.height() * d)
                   + abs(m["left"] - g.x() * d) * 0.001 + abs(m["top"] - g.y() * d) * 0.001)
        return best, d

    def select_region(self):
        trace("select_region mode=%s" % getattr(self, "mode", None))
        if self.rec: return
        if self.recbar.done: self.recbar.hide_all()
        global PAUSE_FRONT
        self._board_was_open = bool(self.board.is_open or self.tools.isVisible())  # 범위 지정 전에 판서가 이미 열려 있었는지 (닫기를 눌러도 그대로 둠)
        PAUSE_FRONT = True  # 범위를 고르는 동안은 판서 화면이 선택 화면과 맨 앞 자리를 다투지 않게 함 (깜박임 방지)
        self.frame.hide(); self.shown = [w for w in (self, self.bar) if w and w.isVisible()]
        for w in self.shown: w.hide()
        scr = QApplication.screens()
        if self.sysmon is not None and not getattr(self, "_all_once", False): scr = [scr[self.sysmon]]  # 작동 모니터에만 (트레이에서 시작한 캡처·녹화는 항상 전체 모니터)
        allscr = QApplication.screens()
        if len(allscr) > 1 and (self.sysmon is None or getattr(self, "_all_once", False)):  # 전체 모니터(캡처·녹화 모두): 모니터 여러 개에 걸쳐 한 번에 영역을 잡을 수 있게 전체를 덮는 선택 화면 하나
            V = allscr[0].geometry()
            for q in allscr[1:]: V = V.united(q.geometry())
            self._virt = V; self.sels = [Selector(allscr[0], geo=V)]
        else: self.sels = [Selector(s) for s in scr]
        for sel in self.sels:
            sel.picked.connect(self.picked); sel.finder = self.win_at; sel.show()
        self.sels[0].activateWindow()

    def picked(self, screen, r):
        global PAUSE_FRONT
        PAUSE_FRONT = False
        for sel in self.sels: sel.close()
        self.sels = []
        for w in self.shown: w.show()
        cap, self.mode = self.mode == "cap", None
        if not r:
            if self.region: self.frame.show()
            return
        if screen is None:  # 여러 모니터에 걸친 영역: 가상 화면 좌표 -> 모니터마다 실제 픽셀로 바꿔 한 덩어리로
            G = r.translated(self._virt.topLeft()); reg = self.phys_rect(G); self.frame.free_move = True
            g = self._virt; screen = self.virtual_screen()  # 캡처 편집 화면도 이 가상 화면 위에서 열림
        else:
            m, d = self.mon_of(screen); g = screen.geometry()
            reg = {"left": m["left"] + int(r.x() * d), "top": m["top"] + int(r.y() * d),
                   "width": int(r.width() * d) // 2 * 2, "height": int(r.height() * d) // 2 * 2}
            G = QRect(g.x() + r.x(), g.y() + r.y(), r.width(), r.height())
        if cap:  # 드래그가 끝나면 바로 캡처 -> 편집 화면(아래 편집 막대)이 뜨고 거기서 영역도 조정
            if self.region: self.frame.show()
            if self.adelay.isChecked():  # 3-2-1 후에 찍음 (그 사이에 메뉴를 열어 둘 수 있음)
                self.info.setText("3초 뒤에 캡처합니다")
                self.countdown.run(3, QPoint(g.x() + r.center().x(), g.y() + r.center().y()), lambda: self.do_capture(reg, screen, r))
            else: QTimer.singleShot(300, lambda: self.do_capture(reg, screen, r))
            return
        self.region = reg
        self.info.setText(f"영역: {reg['width']}x{reg['height']}  ({reg['left']},{reg['top']})")
        self.frame.set_rect(G); self.frame.lock(False); self.frame.changed = self.on_region
        self.rsize.lock.setChecked(False)  # 새로 영역을 잡으면 비율은 항상 자유로 시작 (고른 비율을 기억하지 않음)
        self.frame.show(); self.raise_()  # 영역 테두리는 NoCapture 가 항상 캡처에서 제외
        self.recbar.state(False); self.recbar.place()  # 영역을 정하면 영역 아래에 도구 + 녹화 버튼 막대가 뜸
        if getattr(self, "_board_was_open", False): self.board.open(); self.tools.front()  # 이미 열려 있던 판서는 도구·그린 것 그대로 유지
        else: self.board.open(); self.tools.pick("pass"); self.recbar.pick("pass")

    def on_region(self, rect):  # 테두리를 끌어 영역을 바꿨을 때 녹화 영역을 갱신
        self.region = self.phys_rect(rect)
        self.info.setText(f"영역: {self.region['width']}x{self.region['height']}"); self.recbar.place()

    def phys_rect(self, G):  # 화면 좌표(논리) 영역 -> 녹화용 실제 픽셀 영역. 여러 모니터에 걸치면 모니터마다 나눠 계산해 합침
        L = T = 10 ** 9; R = B = -10 ** 9
        for sc in QApplication.screens():
            g = sc.geometry(); i = G.intersected(g)
            if i.width() <= 0 or i.height() <= 0: continue
            m, d = self.mon_of(sc)
            l, t = m["left"] + (i.x() - g.x()) * d, m["top"] + (i.y() - g.y()) * d
            L, T, R, B = min(L, l), min(T, t), max(R, l + i.width() * d), max(B, t + i.height() * d)
        if L > R:  # 어느 모니터와도 안 겹치면 가장 가까운 모니터 기준으로 (예전 방식)
            sc = QApplication.screenAt(G.center()) or QApplication.primaryScreen(); g = sc.geometry(); m, d = self.mon_of(sc); r = G.translated(-g.topLeft())
            return {"left": m["left"] + int(r.x() * d), "top": m["top"] + int(r.y() * d), "width": int(r.width() * d) // 2 * 2, "height": int(r.height() * d) // 2 * 2}
        return {"left": int(L), "top": int(T), "width": int(R - L) // 2 * 2, "height": int(B - T) // 2 * 2}

    def cancel_region(self):  # 영역 취소: 테두리·막대·판서 모두 닫음
        self.region = None; self.frame.hide(); self.recbar.hide_all(); self.info.setText("영역 취소됨")
        if getattr(self, "_board_was_open", False): self._board_was_open = False; self.tools.front()  # 녹화 전에 열어 둔 판서는 그대로 둠
        else: self.tools.close_tools()

    def toggle_rec(self):
        trace("toggle_rec rec=%s region=%s" % (bool(self.rec), self.region))
        if self.rec:
            self.pause_ev.clear(); self.rec.stop_ev.set(); self.rec.join(); self.timer.stop()
            r = self.rec; wavs = self.stop_audio()
            if r.cam_err: self.info.setText("웹캠: " + r.cam_err)
            self.recbtn.setText("● 녹화 시작"); self.rec = None; self.region = None; self.frame.lock(False); self.frame.hide(); self.recbar.show_pending()
            self.autostop_release()  # 자동 종료는 한 번 쓰면(녹화가 끝나면) 체크가 풀림 - 다음 녹화는 다시 체크해야 함  # 끝나면 영역은 해제, 막대는 [✔ 녹화완료] 깜박임 (누르면 변환 시작)
            self.tools.close_tools()  # 판서 화면이 알림/창을 가리지 않도록 먼저 닫음
            self.pending = (r, wavs); return
        if getattr(self, "pending", None):  # 깜박이는 [녹화완료] 를 누름 → 영상 변환·저장 시작, 끝날 때까지 [변환중…]
            r, wavs = self.pending; self.pending = None; self.recbar.show_converting()
            self.saving = True; job = {"done": False, "err": None, "note": ""}; master = self.amaster.isChecked()
            def work():  # 영상 변환·저장은 따로 돌려서 그동안 화면(깜박임)이 멈추지 않게 함
                try:
                    if r.err: raise RuntimeError(r.err)
                    if not os.path.exists(r.path) or os.path.getsize(r.path) < 1000: raise RuntimeError("녹화된 영상이 비어 있습니다 (프레임 %d개)" % r.frames)
                    os.makedirs(self.out, exist_ok=True)
                    if wavs:  # 소리를 영상에 합침 - 실패해도 영상은 소리 없이 저장
                        try:
                            mixed = r.path + ".a.mp4"; mux_audio(r.path, wavs, mixed, master); os.replace(mixed, r.path)
                        except Exception as e: job["note"] = f" (소리 합치기 실패: {e})"
                    else:  # 소리 없는 녹화: H.264 로만 변환 (실패하면 원본 그대로 저장)
                        try:
                            mixed = r.path + ".a.mp4"; to_h264(r.path, mixed); os.replace(mixed, r.path)
                        except Exception as e: trace("h264 변환 실패: %s" % e)
                    for w in wavs:
                        try: os.remove(w)
                        except Exception: pass
                    shutil.move(r.path, r.final)
                except Exception as e: job["err"] = e
                job["done"] = True
            def finish():
                if not job["done"]: return
                self.save_poll.stop(); self.saving = False
                if job["err"] is None: self.info.setText("저장됨: " + r.final + job["note"]); self.recbar.show_done(r.final)
                else:
                    self.recbar.hide_all(); self.info.setText(f"녹화 저장 실패: {job['err']}")
                    alert("녹화 저장 실패", f"{job['err']}\n\n임시 파일(있다면): {r.path}")
            self.save_poll = QTimer(self); self.save_poll.timeout.connect(finish); self.save_poll.start(150)
            threading.Thread(target=work, daemon=True).start()
            return
        if getattr(self, "saving", False) or getattr(self, "pending", None): return  # 앞 녹화를 변환·저장하는 동안은 새 녹화를 시작하지 않음
        if not self.region: self.select_region(); return
        if self.counting: return
        if self.acount.isChecked():  # 3-2-1 후에 녹화 시작
            self.counting = True; self.info.setText("곧 녹화가 시작됩니다")
            self.countdown.run(3, self.frame.geometry().center(), self.begin_rec)
        else: self.begin_rec()

    def begin_rec(self):
        self.counting = False
        if not self.region or self.rec: return
        name = datetime.datetime.now().strftime("녹화_%Y%m%d_%H%M%S.mp4")
        tmp = os.path.join(tempfile.gettempdir(), name)  # 한글 폴더에서도 녹화되도록 임시 저장 후 이동
        self.pause_ev.clear()
        if self.acam.isChecked() and not cam_ok(): self.acam.setChecked(False); self.info.setText("캠이 없어 웹캠 없이 녹화합니다"); alert("웹캠", "캠이 없습니다. 웹캠 없이 녹화합니다.")
        self.rec = Recorder(self.region, self.fps.value(), self.fx, tmp, (1.0, 0.75, 0.5)[self.qual.currentIndex()], self.pause_ev, self.acam.isChecked(), (3, 2, 0, 1)[self.acampos.currentIndex()])  # 목록 순서(오른쪽 아래/왼쪽 아래/왼쪽 위/오른쪽 위) → 위치 코드
        self.rec.final = os.path.join(self.out, name); self.start_audio(name); self.rec.start(); self.frame.lock(True)
        self.sec = 0; self.timer.start(1000); self.recbtn.setText("■ 정지 00:00")
        self.limit = self.autostop_sec()  # 자동 종료 시간(초). 0 = 사용 안 함 (시간·분이 둘 다 0 이어도 사용 안 함)
        trace("autostop limit=%ds" % self.limit)
        self.recbar.state(True); self.recbar.t.setText("● 00:00"); self.recbar.place(keep=True); self.recbar.update_tag()
        if not self.board.is_open: self.board.open(); self.tools.pick("pass"); self.recbar.pick("pass")

    def start_audio(self, name):  # 설정에서 켠 소리(컴퓨터/마이크) 녹음 시작
        self.auds = []
        want = [k for k, cb in (("sys", self.asys), ("mic", self.amic)) if cb.isChecked()]
        if not want: return
        if FFMPEG is None:
            self.info.setText("소리 녹음 패키지가 없어 영상만 녹화됩니다 (BV_PANSEO.bat 다시 실행)"); return
        for k in want:
            path = os.path.join(tempfile.gettempdir(), f"{name}.{k}.wav")
            if k == "sys":
                if pyaudio is None or not WIN: self.info.setText("컴퓨터 소리 녹음을 쓸 수 없어 건너뜁니다"); continue
                a = AudioCap("sys", path, self.pause_ev); a.start()
            else:
                a = MicRec(self.micsel.currentData() or "", path, self.pause_ev); a.start()
            self.auds.append(a)

    def stop_audio(self):  # 소리 녹음 종료 -> 성공한 wav 목록
        wavs, errs = [], []
        for a in self.auds:
            if isinstance(a, MicRec): a.stop()
            else: a.stop_ev.set(); a.join(5)
            if a.ok: wavs.append(a.path)
            else: errs.append(f"{'컴퓨터 소리' if a.kind == 'sys' else '마이크'}: {a.err}")
        self.auds = []
        if errs:
            msg = "소리 녹음 실패 - " + "; ".join(errs); self.info.setText(msg); alert("소리 녹음 실패", msg + "\n\n영상만 저장됩니다.")
        return wavs

    def toggle_pause(self):  # 녹화 일시정지 / 계속
        if not self.rec: return
        try:
            on = not self.pause_ev.is_set()
            self.pause_ev.set() if on else self.pause_ev.clear()
            self.recbar.set_paused(on); self.info.setText(("녹화 일시정지 중 (%s로 계속)" % hk("pause")) if on else "녹화 계속")
            self.recbar.t.setText(("일시정지 " if on else "● ") + f"{self.sec // 60:02d}:{self.sec % 60:02d}"); self.recbar.update_tag()
        except Exception as e: self.fail("일시정지", e)

    def deny(self, cb, title, msg):  # 쓸 수 없는 옵션은 체크를 되돌리고 이유를 알림
        cb.setChecked(False); self.info.setText(msg); alert(title, msg)

    def on_cam(self, v):
        if v and not cam_ok(): self.deny(self.acam, "웹캠", "캠이 없습니다.\n웹캠을 연결한 뒤 다시 체크하세요.")

    def on_sys(self, v):
        if v and (pyaudio is None or FFMPEG is None): self.deny(self.asys, "소리 녹음", "소리 녹음 패키지가 없습니다.\nBV_PANSEO.bat 을 다시 실행해 설치하세요.")
        self.recbar.sync()

    def on_mic(self, v):
        if v:
            if FFMPEG is None: self.deny(self.amic, "마이크 녹음", "소리 녹음 패키지가 없습니다.\nBV_PANSEO.bat 을 다시 실행해 설치하세요."); self.recbar.sync(); return
            self.fill_mics()
            if self.micsel.count() <= 1: self.deny(self.amic, "마이크 녹음", "마이크가 없습니다.\n마이크를 연결한 뒤 다시 체크하세요."); self.recbar.sync(); return
        self.micsel.setEnabled(self.amic.isChecked()); self.recbar.sync()

    def fill_mics(self, scan=True):  # 마이크 목록 채우기 (저장해 둔 마이크가 있으면 그걸 선택). 시작할 때는 장치를 조사하지 않음
        want = self.cfg.value("mic_name", "") or ""
        if scan and self.micsel.count() > 0 and self.micsel.currentData(): want = self.micsel.currentData()
        self.micsel.blockSignals(True); self.micsel.clear(); self.micsel.addItem("기본 마이크", "")
        for n in (list_mics() if scan else ([want] if want else [])): self.micsel.addItem(n, n)
        i = self.micsel.findData(want); self.micsel.setCurrentIndex(i if i >= 0 else 0); self.micsel.blockSignals(False)

    def set_autorun(self, on):
        try: autorun_set(on); self.info.setText("윈도우 시작 시 자동 실행 " + ("켬" if on else "끔"))
        except Exception as e: self.fail("자동 실행 설정", e)

    def autostop_sec(self):  # 녹화 막대 ⏱ 에서 정한 자동 종료 시간(초). 0 = 사용 안 함
        try:
            if str(self.cfg.value("autostop_on", "false")).lower() != "true": return 0
            return int(self.cfg.value("autostop_h", 1)) * 3600 + int(self.cfg.value("autostop_m", 0)) * 60
        except Exception: return 0

    def autostop_release(self):  # 녹화가 끝나면 자동 종료 체크를 끔 (타이머는 그 녹화 한 번에만 적용). 시간·분 값은 남겨 둠
        try:
            self.cfg.setValue("autostop_on", False); pop = getattr(self.recbar, "tpop", None)
            if pop is not None: pop.on.setChecked(False)
            self.recbar.paint_timer()
        except Exception: pass

    def autostop_changed(self):  # 녹화 중에 ⏱ 에서 바꾸면 바꾼 순간부터 새로 셈 (끄면 해제)
        if self.rec:
            sec = self.autostop_sec(); self.limit = (self.sec + sec) if sec else 0; trace("autostop changed -> limit=%d at sec=%d" % (self.limit, self.sec)); self.recbar.update_tag()

    def tick(self):
        if self.pause_ev.is_set(): return  # 일시정지 중에는 시간이 안 감
        self.sec += 1; self.recbtn.setText(f"■ 정지 {self.sec//60:02d}:{self.sec%60:02d}"); self.recbar.t.setText(f"● {self.sec//60:02d}:{self.sec%60:02d}"); self.recbar.update_tag()
        lim = getattr(self, "limit", 0)
        if lim and self.sec >= lim and self.rec:  # 정한 시간이 되면 자동으로 녹화 종료
            self.limit = 0; trace("autostop fired sec=%d" % self.sec); self.info.setText("설정한 시간이 되어 녹화를 끝냅니다"); QTimer.singleShot(0, self.toggle_rec)

    def paintEvent(self, _):  # 설정창 배경도 막대와 같은 보라 -> 분홍 그라데이션 (세로로 긴 창이라 위->아래)
        p = QPainter(self); p.fillRect(self.rect(), grad_brush(self.rect()))

    def capture(self):  # 캡처 버튼 -> 드래그 -> 바로 저장 (윈도우 캡처 도구 방식)
        if self.rec: return
        trace("capture start")
        self.mode = "cap"; self.select_region()

    def capture_screen(self, idx):  # 트레이: 고른 모니터 전체를 편집 화면·드래그·카운트다운 없이 지금 보이는 그대로 바로 저장
        if self.rec: return
        trace("capture_screen idx=%s" % idx)
        scs = QApplication.screens()
        if not (0 <= idx < len(scs)): return
        sc = scs[idx]
        m, d = self.mon_of(sc)
        reg = {"left": m["left"], "top": m["top"], "width": int(m["width"]) // 2 * 2, "height": int(m["height"]) // 2 * 2}
        if getattr(self, "_quick", False): return
        self._quick = True
        was = [w for w in (self, self.bar) if w and w.isVisible()]  # 프로그램 창은 잠깐 숨겨 화면에 안 찍히게
        for w in was: w.hide()
        def go():
            try: self.do_capture(reg)  # screen 없이 부르면 편집 화면 없이 바로 저장
            finally:
                for w in was: w.show()
                self._quick = False
        QTimer.singleShot(300, go)

    def fail(self, what, e):  # 오류를 화면에 띄우고 로그로도 남김
        import traceback
        tb = traceback.format_exc()
        try:
            with open(err_log(), "a", encoding="utf-8") as f:
                f.write(f"[{what}]\n{tb}\n")
        except Exception: pass
        self.info.setText(f"{what} 실패: {e}")
        self.tools.close_tools(); alert("오류", f"{what} 실패\n\n{tb}")

    def do_capture(self, reg, screen=None, r=None):
        trace("do_capture reg=%s" % (reg,))
        full = None
        try:
            with mss.mss() as sct:
                if screen is not None:  # 편집 중 영역을 늘리고 줄일 수 있도록 그 모니터 전체를 같이 찍어 둠
                    m, d = self.mon_of(screen)
                    full = np.ascontiguousarray(np.array(sct.grab(m))[:, :, :3])
                    try: self.fx.apply(full, m["left"], m["top"])  # 포인트 효과 오류는 무시하고 계속
                    except Exception: pass
                    x0, y0 = reg["left"] - m["left"], reg["top"] - m["top"]
                    img = np.ascontiguousarray(full[y0:y0 + reg["height"], x0:x0 + reg["width"]])
                else:
                    img = np.ascontiguousarray(np.array(sct.grab(reg))[:, :, :3])
                    try: self.fx.apply(img, reg["left"], reg["top"])
                    except Exception: pass
        except Exception as e:
            self.fail("화면 캡처", e); return
        if screen is None: self.save_capture(img); return
        try:  # 캡처 편집 화면: 화살표/글씨 쓰고 저장/복사
            self.last = img
            if getattr(self, "editor", None): self.editor.close()
            self.editor = CaptureEditor(self, img, screen, r, full); self.editor.show()
            self.info.setText("편집 후 💾 저장 / 📋 복사")
        except Exception as e:
            self.fail("편집 화면", e)

    def save_capture(self, img, prefix="캡쳐"):
        self.last = img
        try:
            path = os.path.join(self.out, datetime.datetime.now().strftime(prefix + "_%Y%m%d_%H%M%S.png"))
            ok, buf = cv2.imencode(".png", img)
            if not ok: raise RuntimeError("png 변환 실패")
            buf.tofile(path)
            if not os.path.exists(path): raise RuntimeError("파일이 만들어지지 않음: " + path)
            self.info.setText("저장됨: " + path); return True
        except Exception as e:
            self.fail("저장", e); return False

    def copy_last(self):  # 방금 캡처한 이미지를 클립보드로
        if self.last is None:
            self.info.setText("먼저 캡처하세요"); return
        try:
            img = np.ascontiguousarray(self.last); h, w = img.shape[:2]
            QApplication.clipboard().setImage(QImage(img.data, w, h, w * 3, QImage.Format_BGR888).copy())
            self.info.setText("복사됨 (Ctrl+V로 붙여넣기)"); return True
        except Exception as e:
            self.fail("복사", e); return False

    def showEvent(self, e):
        hide_from_capture(self)  # 이 창은 녹화에 안 찍힘
        if WIN:  # 제목줄(X 포함)을 진한 보라색 + 흰 글자로: X 가 잘 보이게 (Windows 10 은 어두운 제목줄만, 11 은 색까지)
            try:
                dw = ctypes.windll.dwmapi; h = ctypes.c_void_p(int(self.winId()))
                for attr, val in ((20, 1), (35, 0x00B03C5A), (36, 0x00FFFFFF)):  # 어두운 제목줄 / 제목줄 색(BGR) / 글자색
                    v = ctypes.c_int(val); dw.DwmSetWindowAttribute(h, attr, ctypes.byref(v), 4)
            except Exception: pass
        if not hasattr(self, 'up'): self.up = QTimer(self); self.up.timeout.connect(self.keep_front)  # 목록이 열려 있으면 올리지 않음
        self.up.start(200)  # 화이트보드에 가려지지 않게 계속 맨 앞으로
    def keep_front(self):  # 설정창을 맨 앞으로 올리되, 상단바와 겹쳐도 같은 순서(설정창 → 상단바)로 다시 올려 서로 번갈아 올라오며 깜빡이지 않게 함 (판서 도구의 front() 와 같은 순서)
        if QApplication.activePopupWidget() is not None: return
        b = getattr(self, "bar", None)
        if b is not None and b.isVisible(): restack([self, b])  # 상단바가 보이는 동안은 항상 설정창 → 상단바 순서를 한 번에 적용 (딱 붙어만 있어도 창 테두리가 1px 겹쳐서, 올리는 순서가 다르면 맞닿은 선이 깜빡임)
        else: self.raise_()
    def hideEvent(self, e):
        if hasattr(self, 'up'): self.up.stop()

    def closeEvent(self, e):  # 설정창의 X는 설정창만 닫음 (프로그램 종료는 상단바 ✕)
        if e.spontaneous() and not getattr(self, 'quitting', False): e.ignore(); self.hide()  # 사용자가 X를 누른 경우
        else: e.accept()  # 프로그램 종료 과정(quit/로그오프)은 막지 않음


def tray_pix(size=64):  # 트레이 아이콘 그림: 보라→분홍 둥근 바탕 + 흰 테두리 원 + 빨간 점 (REC)
    pm = QPixmap(size, size); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, size, size); g.setColorAt(0, QColor("#8a5cff")); g.setColorAt(1, QColor("#ff6ec7"))
    p.setPen(Qt.NoPen); p.setBrush(g); p.drawRoundedRect(QRectF(2, 2, size - 4, size - 4), size * 0.22, size * 0.22)
    p.setPen(QPen(QColor("white"), size * 0.07)); p.setBrush(Qt.NoBrush); p.drawEllipse(QPointF(size / 2, size / 2), size * 0.27, size * 0.27)
    p.setPen(Qt.NoPen); p.setBrush(QColor("#ff2d2d")); p.drawEllipse(QPointF(size / 2, size / 2), size * 0.13, size * 0.13); p.end(); return pm

def make_tray(app, pal, bar):
    from PySide6.QtWidgets import QSystemTrayIcon
    from PySide6.QtGui import QIcon
    if not QSystemTrayIcon.isSystemTrayAvailable(): return None
    ico = os.path.join(os.path.dirname(os.path.abspath(__file__)), "BV_PANSEO.ico")  # 설치할 때 같이 풀리는 프로그램 아이콘(바로가기와 같은 그림). 없으면 그려서 대신 씀
    qi = QIcon(ico) if os.path.exists(ico) else QIcon(tray_pix())
    if not qi.isNull(): app.setWindowIcon(qi)
    tr = QSystemTrayIcon(qi, app); tr.setToolTip("BV_PANSEO 판서시스템\n클릭: 상단바 열기 · 오른쪽 클릭: 메뉴")  # 이름 / 설명 두 줄
    m = QMenu(); m.setStyleSheet("QMenu{background:#1e2633;color:white;border:1px solid #556;padding:4px}QMenu::item{padding:6px 24px 6px 14px}QMenu::item:selected{background:#3b82f6}QMenu::item:disabled{color:#8ea2c4;background:transparent}QMenu::separator{height:1px;background:#445;margin:4px 8px}")
    def later(fn): return lambda *_: QTimer.singleShot(150, fn)  # 메뉴가 닫힌 뒤에 실행
    def all_mon(fn):  # 트레이에서 누른 캡처·녹화는 상단바가 어느 모니터에 붙어 있든 항상 전체 모니터에서 시작
        def run():
            pal._all_once = True
            try: fn()
            finally: pal._all_once = False
        return run
    def show_bar():
        try:
            bar.hold_open = time.time() + 6  # 트레이에서 펼치면 6초는 그대로 두어 찾기 쉽게 (마우스가 멀어도 바로 접히지 않음)
            if bar.hidden: bar.fold(False)
            bar.show(); bar.raise_(); bar.activateWindow(); bar.attract()
        except Exception: pass
    def tray_rect():  # 트레이 아이콘 자리 (못 구하면 마우스 위치)
        try:
            r = tr.geometry()
            if r.isValid() and r.width() > 0: return r
        except Exception: pass
        return QRect(QCursor.pos(), QSize(1, 1))
    def show_set():
        pal.show(); pal.adjustSize(); place_beside(pal, tray_rect(), "up"); pal.raise_(); pal.activateWindow()  # 트레이에서 열면 아이콘 바로 위
    sub = QMenu("작동 모니터", m); sub.setStyleSheet(m.styleSheet()); sub.setIcon(icon("board"))
    def fill_mon():  # 열 때마다 현재 모니터 목록과 선택 표시를 새로 채움 (상단바의 모니터 메뉴와 같은 목록)
        sub.clear(); cur = pal.sysmon
        a0 = sub.addAction(("● " if cur is None else "    ") + "전체 모니터"); a0.triggered.connect(lambda *_: pal.set_sysmon(None))
        for i, sc in enumerate(QApplication.screens()):
            res, name = display_label(sc, i)
            ai = sub.addAction(("● " if cur == i else "    ") + f"{name} ({res})"); ai.triggered.connect(lambda *_, i=i: pal.set_sysmon(i))
    sub.aboutToShow.connect(fill_mon); fill_mon()
    capsub = QMenu("화면전체캡처", m); capsub.setStyleSheet(m.styleSheet()); capsub.setIcon(icon("camera"))
    def fill_cap():  # 열 때마다 현재 모니터 목록으로 채움: 누르면 그 모니터 전체를 바로 저장
        capsub.clear()
        for i, sc in enumerate(QApplication.screens()):
            name = display_label(sc, i)[1]
            a = capsub.addAction(name); a.triggered.connect(lambda *_, i=i: QTimer.singleShot(150, lambda: pal.capture_screen(i)))
    capsub.aboutToShow.connect(fill_cap); fill_cap()
    for txt, ic, fn in (("상단바 열기", "pin", show_bar), ("상단바 닫기", "close", bar.to_tray), (None, None, None), ("캡처", "camera", all_mon(pal.capture)), ("녹화", "rec", all_mon(pal.toggle_rec)), ("MCAP", None, None), (None, None, None), ("설정", "menu", show_set), (None, None, None), ("종료", "close", pal.shutdown)):
        if txt is None: m.addSeparator()
        elif txt == "MCAP": m.addMenu(capsub)
        else:
            a = m.addAction(icon(ic), txt); a.triggered.connect(later(fn))  # 글자 이모지 대신 프로그램 막대와 같은 그린 아이콘
    tr.setContextMenu(m)
    def on_tray(r):
        if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick): show_bar()
        elif r == QSystemTrayIcon.Context:  # 오른쪽 클릭: 기본 메뉴가 안 뜨면 직접 띄움 (막대가 숨은 띠 상태여도 메뉴는 항상 열려야 함)
            QTimer.singleShot(150, lambda: None if m.isVisible() else m.popup(QCursor.pos()))
    tr.activated.connect(on_tray)
    tr.show(); return tr

if __name__ == "__main__":
    import traceback
    def hook(t, v, tb):  # 오류가 나도 조용히 죽지 않게 로그로 남김
        trace("EXCEPTION %s: %s" % (t.__name__, str(v)[:100]))
        with open(err_log(), "a", encoding="utf-8") as f: f.write("".join(traceback.format_exception(t, v, tb)) + "\n")
        sys.__excepthook__(t, v, tb)
    sys.excepthook = hook
    _TRACE[0] = Trace()  # 이전 실행이 갑자기 꺼졌으면 이 안에서 panseo_last_crash_trace.txt 로 풀어 저장
    try:  # 프로그램이 통째로 죽어도 원인이 panseo_crash.log 에 남음
        import faulthandler; CRASH_PATH = log_path(time.strftime("오류보고서_%Y%m%d_%H%M%S_강제종료.log")); CRASH = open(CRASH_PATH, "a"); faulthandler.enable(CRASH)
        def _crash_done():  # 정상 종료 때 내용이 없으면 빈 파일을 지움 (실행마다 빈 파일이 쌓이지 않게)
            try:
                faulthandler.disable(); CRASH.close()
                if os.path.getsize(CRASH_PATH) == 0: os.remove(CRASH_PATH)
            except Exception: pass
    except Exception: pass
    taskbar_identity()  # 프로그램 ID (창이 만들어지기 전에)
    if WIN:  # 이미 켜져 있으면 두 번째는 안내만 하고 끝냄 (작업 관리자에 BV_PANSEO 가 두 줄 뜨는 것 방지)
        try:
            ctypes.windll.kernel32.SetLastError(0)  # 앞선 호출이 남긴 오류값 때문에 잘못 "이미 실행 중"으로 보지 않게
            _SINGLE = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\BV_PANSEO_single_instance")
            _err = ctypes.windll.kernel32.GetLastError()
            if _err == 183 or (not _SINGLE and _err == 5):  # 183=이미 있음, 5=관리자 권한으로 켜진 쪽이 만든 것이라 접근 거부 (이것도 이미 실행 중)
                ctypes.windll.user32.MessageBoxW(0, "BV_PANSEO 가 이미 실행 중입니다.\n시계 옆 트레이 아이콘을 누르면 상단바가 나옵니다.", "BV_PANSEO", 0x40 | 0x40000)
                sys.exit(0)
        except SystemExit: raise
        except Exception: pass
    app = QApplication(sys.argv)
    try:
        import platform, PySide6
        trace("START py=%s qt=%s pyside=%s mss=%s cv=%s np=%s win=%s" % (platform.python_version(), __import__("PySide6.QtCore", fromlist=["x"]).qVersion(), PySide6.__version__, getattr(mss, "__version__", "?"), cv2.__version__, np.__version__, platform.platform()))
        for i, sc in enumerate(app.screens()): trace("screen %d %s %dx%d@%d,%d dpr=%.2f" % (i, sc.name(), sc.geometry().width(), sc.geometry().height(), sc.geometry().x(), sc.geometry().y(), sc.devicePixelRatio()))
        app.screenAdded.connect(lambda sc: trace("screenAdded %s" % sc.name())); app.screenRemoved.connect(lambda sc: trace("screenRemoved %s" % sc.name()))
        app.primaryScreenChanged.connect(lambda sc: trace("primaryScreenChanged %s" % sc.name()))
    except Exception: pass
    app.aboutToQuit.connect(lambda: (trace("aboutToQuit"), _TRACE[0] and _TRACE[0].clean(), globals().get("_crash_done") and _crash_done()))
    app.setQuitOnLastWindowClosed(False)  # 선택 화면이 닫혀도 프로그램은 유지
    tag_shortcuts()
    NC = NoCapture(); app.installEventFilter(NC)  # 모든 창을 녹화/캡처에서 제외
    pal = Palette(); bar = TopBar(pal); pal.bar = bar
    sc = app.primaryScreen().geometry(); bar.show(); bar.adjustSize()
    bar.move(sc.x() + (sc.width() - bar.width()) // 2, sc.y() + 4)
    try: saved = int(pal.cfg.value("sysmon", -1))
    except Exception: saved = -1
    pal.set_sysmon(saved if saved >= 0 else None)  # 지난번에 지정한 작동 모니터 복원
    bar.restore_pos()  # 지난번에 옮겨 둔 상단바 위치 복원
    TRAY = pal.tray = make_tray(app, pal, bar)  # 알림 영역(트레이) 아이콘: 눌러서 상단바 열기 / 오른쪽 클릭으로 캡처·녹화·판서 바로 고르기
    HB = QTimer(); HB.timeout.connect(lambda: trace("HB %s rec=%s vert=%s dock=%s hidden=%s wins=%d" % (sys_stats(), bool(pal.rec), bar.vert, bar.dock and bar.dock[0], bar.hidden, len(app.topLevelWidgets())))); HB.start(2000)  # 2초마다 상태(핸들·메모리) 기록
    sys.exit(app.exec())
