# 대항해시대 온라인 화면을 계속 지켜보며 매각창 교역품의 100% 매각 단가를 자동으로 읽어 항구와 함께 웹앱 API로 저장하는 데스크톱 앱
import ctypes
import json
import os
import queue
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from tkinter import ttk

import win32gui
import win32ui
from PIL import Image

import extract

HERE = Path(__file__).parent
SETTINGS = HERE / "settings.json"  # 마지막 항구(개인 설정, git 제외)
CAPTURES = HERE / "captures"  # 확인이 필요했던 마지막 캡처(인식이 틀렸을 때 확인용, git 제외)
GAME_TITLE = "대항해시대 온라인"
GUESS_BG = "#fde68a"  # OCR로 추정한 숫자 칸 배경
TICK = 0.7  # 화면 확인 간격(초)


def load_env() -> dict[str, str]:
    """API 주소·토큰. 환경변수 SELL_PRICE_API_URL/SELL_PRICE_API_TOKEN이 우선, 없으면 저장소 .env의 WEBAPP_PUBLIC_URL/ADMIN_TOKEN."""
    env = {}
    dotenv = HERE.parent / ".env"
    if dotenv.exists():
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("\r")
    return {
        "url": (os.environ.get("SELL_PRICE_API_URL") or env.get("WEBAPP_PUBLIC_URL", "")).rstrip("/"),
        "token": os.environ.get("SELL_PRICE_API_TOKEN") or env.get("ADMIN_TOKEN", ""),
    }


class Api:
    def __init__(self, url: str, token: str):
        self.url, self.token = url, token

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        req = urllib.request.Request(
            self.url + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")
            try:
                detail = json.loads(detail).get("error", detail)
            except ValueError:
                pass
            raise RuntimeError(f"API {e.code}: {detail[:300]}") from None


def find_game_window() -> int | None:
    found = []

    def cb(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and GAME_TITLE in win32gui.GetWindowText(hwnd):
            found.append(hwnd)
    win32gui.EnumWindows(cb, None)
    return found[0] if found else None


def grab_window(hwnd: int) -> Image.Image | None:
    """게임 창 클라이언트 영역을 PrintWindow로 받아온다 — 앞으로 가져오지 않고, 다른 창에 가려져도 게임 화면만 찍힌다."""
    if win32gui.IsIconic(hwnd):
        return None
    left, top, right, bottom = win32gui.GetClientRect(hwnd)
    w, h = right - left, bottom - top
    if w <= 0 or h <= 0:
        return None
    hdc = win32gui.GetWindowDC(hwnd)
    src = win32ui.CreateDCFromHandle(hdc)
    mem = src.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    try:
        bmp.CreateCompatibleBitmap(src, w, h)
        mem.SelectObject(bmp)
        if not ctypes.windll.user32.PrintWindow(hwnd, mem.GetSafeHdc(), 3):  # PW_CLIENTONLY | PW_RENDERFULLCONTENT
            return None
        return Image.frombuffer("RGB", (w, h), bmp.GetBitmapBits(True), "raw", "BGRX", 0, 1).copy()
    finally:
        win32gui.DeleteObject(bmp.GetHandle())
        mem.DeleteDC()
        src.DeleteDC()
        win32gui.ReleaseDC(hwnd, hdc)


class FilterCombo(ttk.Combobox):
    """입력한 글자가 들어간 항목만 목록에 보여주는 콤보박스."""

    def __init__(self, master, values: list[str], **kw):
        super().__init__(master, values=values, **kw)
        self.all_values = values
        self.bind("<KeyRelease>", self._filter)

    def _filter(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        text = self.get().replace(" ", "")
        self["values"] = [v for v in self.all_values if text in v.replace(" ", "")] or self.all_values


def norm(s: str) -> str:
    return s.replace(" ", "")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("교역품 매각 단가 수집")
        self.geometry("820x600")
        self.attributes("-topmost", True)
        cfg = load_env()
        self.api = Api(cfg["url"], cfg["token"])
        self.templates = extract.load_templates()
        self.name_templates = extract.load_name_templates()
        self.cities, self.goods = [], []
        self.city = None  # 지금 매각 항구 {item_id, name, culture...}
        self.seen = {}  # 이번 매각창에서 읽은 확실한 값 {교역품: (매각가, %)} — 두 번 같게 읽히면 저장
        self.saved = {}  # 이번 실행에서 저장한 값 {(항구 id, 교역품): (매각가, %)} — 같은 값은 다시 보내지 않는다
        self.pending = []  # 확인 필요 행
        self.ignored = []  # 무시한 품목명 글자 모양(이번 실행 동안)
        self.saved_rows = {}  # 저장 목록 Treeview iid → (Row, 교역품)
        self.running = threading.Event()
        self.running.set()
        self.queue = queue.Queue()  # 작업 스레드 → 메인 스레드 화면 갱신(tkinter는 메인 스레드에서만 만진다)

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="매각 항구").pack(side="left")
        self.city_box = FilterCombo(top, [], width=30)
        self.city_box.pack(side="left", padx=6)
        self.city_box.bind("<<ComboboxSelected>>", lambda e: self.set_city_by_label(self.city_box.get(), auto=False))
        self.city_src = tk.StringVar()
        ttk.Label(top, textvariable=self.city_src, foreground="#4b5563").pack(side="left")
        self.auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="자동 인식", variable=self.auto_var,
                        command=lambda: self.running.set() if self.auto_var.get() else self.running.clear()
                        ).pack(side="right")

        self.status = tk.StringVar(value=f"API: {self.api.url or '(설정 없음)'}")
        ttk.Label(self, textvariable=self.status, padding=(8, 0), wraplength=800, foreground="#1d4ed8").pack(fill="x")

        ttk.Label(self, text="확인 필요 — 처음 보는 이름·숫자만 여기 모입니다. 한 번 확인하면 다음부터 자동 저장",
                  padding=(8, 8, 8, 2)).pack(fill="x")
        self.pending_frame = ttk.Frame(self, padding=(8, 0))
        self.pending_frame.pack(fill="x")

        ttk.Label(self, text="저장됨 (두 번 클릭하면 고쳐서 다시 저장)", padding=(8, 8, 8, 2)).pack(fill="x")
        cols = ("city", "goods", "price", "pct", "base", "time")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=12)
        for c, text, w in zip(cols, ("항구", "교역품", "매각가", "시세 %", "100% 단가", "시각"), (110, 200, 90, 70, 100, 90)):
            self.tree.heading(c, text=text)
            self.tree.column(c, width=w, anchor="w" if c in ("city", "goods") else "e")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.tree.bind("<Double-1>", self.on_edit_saved)

        self.poll()
        threading.Thread(target=self.load_meta, daemon=True).start()

    # --- 스레드 ↔ 화면 ---
    def ui(self, fn, *args):
        self.queue.put((fn, args))

    def poll(self):
        while not self.queue.empty():
            fn, args = self.queue.get()
            fn(*args)
        self.after(100, self.poll)

    # --- 목록 ---
    def load_meta(self):
        try:
            meta = self.api.call("GET", "/api/sell-prices/meta")
        except Exception as e:  # 네트워크·인증 오류를 화면에 보여준다
            self.ui(self.status.set, f"항구·교역품 목록을 못 불러왔습니다: {e}")
            return
        self.ui(self.set_meta, meta)

    def set_meta(self, meta):
        self.cities, self.goods = meta["cities"], meta["goods"]
        self.goods_by_key = {norm(g["name"]): g for g in self.goods}
        labels = [self.city_label(c) for c in self.cities]
        self.city_box.all_values = labels
        self.city_box["values"] = labels
        last = self.read_settings().get("city_id")
        city = next((c for c in self.cities if c["item_id"] == last), None)
        if city:
            self.set_city(city, auto=False, note="지난번 항구")
        self.status.set(f"항구 {len(self.cities)}곳, 교역품 {len(self.goods)}개 — 게임에서 도시에 들어가 매각창을 열면 자동으로 읽습니다")
        threading.Thread(target=self.watch, daemon=True).start()

    @staticmethod
    def city_label(c) -> str:
        return f"{c['name']} ({c['culture'] or '문화권 없음'})"

    def read_settings(self) -> dict:
        try:
            return json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}

    def set_city_by_label(self, label: str, auto: bool):
        city = next((c for c in self.cities if self.city_label(c) == label), None)
        if city:
            self.set_city(city, auto)

    def set_city(self, city, auto: bool, note: str | None = None):
        if self.city and self.city["item_id"] == city["item_id"]:
            return
        self.city = city
        self.seen = {}
        self.city_box.set(self.city_label(city))
        self.city_src.set(note or ("화면에서 자동 인식" if auto else "직접 선택"))
        SETTINGS.write_text(json.dumps({"city_id": city["item_id"]}), encoding="utf-8")

    # --- 화면 감시(작업 스레드) ---
    def watch(self):
        while True:
            time.sleep(TICK)
            if not self.running.is_set():
                continue
            try:
                hwnd = find_game_window()
                if hwnd is None:
                    self.ui(self.status.set, f"'{GAME_TITLE}' 창을 기다리는 중…")
                    time.sleep(2)
                    continue
                img = grab_window(hwnd)
                if img is None:
                    continue
                if extract.is_sell_screen(img):
                    self.ui(self.on_sell_rows, extract.extract_rows(img, self.templates), img)
                else:
                    self.ui(self.on_banner, extract.read_city_name(img))
            except Exception as e:  # 한 번 실패해도 감시는 계속
                self.ui(self.status.set, f"인식 오류: {e}")

    # --- 인식 결과(메인 스레드) ---
    def on_banner(self, banner: str):
        """매각창이 아닐 때 왼쪽 위 도시 이름으로 항구를 자동 선택한다."""
        self.seen = {}
        exact = [c for c in self.cities if norm(c["name"]) == banner]
        city = exact[0] if exact else max(
            (c for c in self.cities if len(norm(c["name"])) >= 2 and norm(c["name"]) in banner),
            key=lambda c: len(c["name"]), default=None)
        if city:
            self.set_city(city, auto=True)
            self.status.set(f"도시 화면: {city['name']} — 교역소에서 매각창을 열면 자동으로 읽습니다")
        else:
            self.status.set("게임 화면 감시 중 — 도시 이름이 보이면 항구를 맞추고, 매각창이 열리면 읽습니다")

    def on_sell_rows(self, rows, img):
        if not rows:
            self.status.set("매각창 — 읽을 품목이 없습니다")
            return
        if self.city is None:
            self.status.set("매각창을 읽었지만 항구를 모릅니다 — 매각창을 닫고 도시 이름이 보이게 하거나 위에서 직접 고르세요")
            return
        to_save, new_pending = [], False
        for r in rows:
            remembered = extract.match_name(r.name_pixels, self.name_templates)
            exact = self.goods_by_key.get(norm(r.name_ocr))
            name = remembered or (exact["name"] if exact else None)
            if name and not r.price_guessed and not r.pct_guessed:
                val = (r.price, r.percent)
                if self.seen.get(name) == val and self.saved.get((self.city["item_id"], name)) != val:
                    to_save.append((r, name))
                self.seen[name] = val
            else:
                new_pending |= self.add_pending(r, name, self.city)
        if new_pending:
            CAPTURES.mkdir(exist_ok=True)
            img.save(CAPTURES / "last.png")
        known = sum(1 for k in self.saved if k[0] == self.city["item_id"])
        self.status.set(f"{self.city['name']} 매각창 읽는 중 — 화면 {len(rows)}개, 이번 실행 저장 {known}개, 확인 필요 {len(self.pending)}개")
        if to_save:
            self.save(self.city, to_save)

    # --- 저장 ---
    def save(self, city, items: list[tuple]):
        """items: [(Row, 교역품, 매각가, %)] 또는 [(Row, 교역품)](읽은 숫자 그대로). 네트워크는 작업 스레드에서."""
        items = [it if len(it) == 4 else (it[0], it[1], it[0].price, it[0].percent) for it in items]
        for _, name, price, pct in items:
            self.saved[(city["item_id"], name)] = (price, pct)  # 보내는 동안 같은 값을 또 보내지 않게 먼저 표시
        entries = [{"goods_id": self.goods_by_key[norm(name)]["item_id"], "price": price, "percent": pct}
                   for _, name, price, pct in items]

        def run():
            try:
                res = self.api.call("POST", "/api/sell-prices",
                                    {"city_id": city["item_id"], "entries": entries, "by": "sell_price_app"})
            except Exception as e:
                for _, name, _, _ in items:
                    self.saved.pop((city["item_id"], name), None)
                self.ui(self.status.set, f"저장 실패(다음에 다시 시도): {e}")
                return
            self.ui(self.on_saved, city, items, res)
        threading.Thread(target=run, daemon=True).start()

    def on_saved(self, city, items, res):
        base = {s["goods"]: s["base_price"] for s in res["saved"]}
        now = datetime.now().strftime("%H:%M:%S")
        for row, name, price, pct in items:
            for iid, (_, n) in list(self.saved_rows.items()):
                if n == name and self.tree.set(iid, "city") == city["name"]:
                    self.tree.delete(iid)
                    del self.saved_rows[iid]
            iid = self.tree.insert("", 0, values=(city["name"], name, f"{price:,}", pct, f"{base.get(name, 0):,}", now))
            self.saved_rows[iid] = (row, name)

    # --- 확인 필요 ---
    def _same_row(self, a, b) -> bool:
        if a.name_pixels and b.name_pixels:
            return extract._similarity(a.name_pixels, b.name_pixels) >= extract.NAME_MATCH
        return (a.price, a.percent) == (b.price, b.percent)

    def add_pending(self, r, name: str | None, city, price=None, pct=None) -> bool:
        """확인 필요 칸에 한 줄 추가. 이미 같은 품목(글자 모양)이 있거나 무시한 품목이면 False."""
        if any(self._same_row(p["row"], r) for p in self.pending) or any(self._same_row(i, r) for i in self.ignored):
            return False
        if name is None:
            m = extract.match_goods(r.name_ocr, self.goods)
            name = m["name"] if m else ""
        f = ttk.Frame(self.pending_frame)
        f.pack(fill="x", pady=1)
        goods = FilterCombo(f, [g["name"] for g in self.goods], width=24)
        goods.set(name)
        goods.pack(side="left", padx=2)
        pv, cv, bv = tk.StringVar(value=str(price or r.price)), tk.StringVar(value=str(pct or r.percent)), tk.StringVar()

        def update_base(*_):
            try:
                bv.set(f"{round(int(pv.get()) * 100 / int(cv.get())):,}")
            except (ValueError, ZeroDivisionError):
                bv.set("?")
        pv.trace_add("write", update_base)
        cv.trace_add("write", update_base)
        update_base()
        for var, width, guessed in ((pv, 8, r.price_guessed and price is None), (cv, 5, r.pct_guessed and pct is None)):
            tk.Entry(f, textvariable=var, width=width, bg=GUESS_BG if guessed else "white",
                     relief="solid", bd=1).pack(side="left", padx=2)
        ttk.Label(f, textvariable=bv, width=9, anchor="e").pack(side="left", padx=2)
        item = {"row": r, "frame": f, "goods": goods, "price": pv, "pct": cv, "city": city}
        ttk.Button(f, text="확인", width=5, command=lambda: self.confirm(item)).pack(side="left", padx=2)
        ttk.Button(f, text="무시", width=5, command=lambda: self.drop(item, ignore=True)).pack(side="left")
        hints = [] if name else [f"품목 선택 (OCR: {r.name_ocr or '읽지 못함'})"]
        if r.price_guessed or r.pct_guessed:
            hints.append("노란 칸 숫자를 화면과 대조")
        ttk.Label(f, text=" · ".join(hints), foreground="#b45309").pack(side="left", padx=4)
        self.pending.append(item)
        return True

    def drop(self, item, ignore=False):
        item["frame"].destroy()
        self.pending.remove(item)
        if ignore:
            self.ignored.append(item["row"])

    def confirm(self, item):
        name, city = item["goods"].get(), item["city"]
        try:
            price, pct = int(item["price"].get()), int(item["pct"].get())
        except ValueError:
            self.status.set("매각가·시세는 숫자여야 합니다")
            return
        if norm(name) not in self.goods_by_key or price <= 0 or pct <= 0 or city is None:
            self.status.set("교역품을 목록에서 고르고, 항구와 숫자를 확인해 주세요")
            return
        name = self.goods_by_key[norm(name)]["name"]
        r = item["row"]
        # 확인한 숫자·이름으로 모양 사전을 넓힌다 — 다음에 같은 품목·숫자는 자동 저장된다
        if extract.learn(r.price_keys, price, self.templates) | extract.learn(r.pct_keys, pct, self.templates):
            extract.save_templates(self.templates)
        if extract.learn_name(r.name_pixels, name, self.name_templates):
            extract.save_name_templates(self.name_templates)
        self.drop(item)
        self.save(city, [(r, name, price, pct)])

    def on_edit_saved(self, event):
        iid = self.tree.identify_row(event.y)
        if iid not in self.saved_rows:
            return
        row, name = self.saved_rows[iid]
        city = next((c for c in self.cities if c["name"] == self.tree.set(iid, "city")), self.city)
        price, pct = int(self.tree.set(iid, "price").replace(",", "")), int(self.tree.set(iid, "pct"))
        for p in [p for p in self.pending if self._same_row(p["row"], row)]:
            self.drop(p)
        self.add_pending(row, name, city, price, pct)


if __name__ == "__main__":
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # 고해상도 배율에서도 창 좌표와 캡처 픽셀을 맞춘다
    App().mainloop()
