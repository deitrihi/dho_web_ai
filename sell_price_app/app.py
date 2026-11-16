# 대항해시대 온라인 매각 화면을 캡처해 교역품 100% 매각 단가를 뽑고 항구를 골라 웹앱 API로 저장하는 데스크톱 앱
import ctypes
import json
import os
import queue
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
from pathlib import Path
from tkinter import messagebox, ttk

import win32con
import win32gui
from PIL import ImageGrab

import extract

HERE = Path(__file__).parent
SETTINGS = HERE / "settings.json"  # 마지막으로 고른 항구(개인 설정, git 제외)
CAPTURES = HERE / "captures"  # 마지막 캡처(인식이 틀렸을 때 확인용, git 제외)
GAME_TITLE = "대항해시대 온라인"
GUESS_BG = "#fde68a"  # OCR로 추정한 숫자 칸 배경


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


def capture_game(hwnd: int):
    """게임 창을 앞으로 가져와 클라이언트 영역(제목줄 제외)을 화면에서 그대로 찍는다(DirectX 창이라 PrintWindow 대신 화면 캡처)."""
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    win32gui.SetForegroundWindow(hwnd)
    time.sleep(0.4)
    left, top, right, bottom = win32gui.GetClientRect(hwnd)
    x0, y0 = win32gui.ClientToScreen(hwnd, (left, top))
    x1, y1 = win32gui.ClientToScreen(hwnd, (right, bottom))
    return ImageGrab.grab(bbox=(x0, y0, x1, y1), all_screens=True)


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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("교역품 매각 단가 수집")
        self.geometry("760x460")
        self.attributes("-topmost", True)
        cfg = load_env()
        self.api = Api(cfg["url"], cfg["token"])
        self.templates = extract.load_templates()
        self.name_templates = extract.load_name_templates()
        self.cities, self.goods, self.rows = [], [], []

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="매각 항구").pack(side="left")
        self.city = FilterCombo(top, [], width=32)
        self.city.pack(side="left", padx=6)
        self.capture_btn = ttk.Button(top, text="입력", command=self.on_capture)
        self.capture_btn.pack(side="left", padx=4)
        self.save_btn = ttk.Button(top, text="저장", command=self.on_save, state="disabled")
        self.save_btn.pack(side="left")

        head = ttk.Frame(self, padding=(8, 0))
        head.pack(fill="x")
        for col, (text, w) in enumerate([("저장", 4), ("교역품", 28), ("매각가", 8), ("시세 %", 6), ("100% 단가", 10)]):
            ttk.Label(head, text=text, width=w).grid(row=0, column=col, sticky="w", padx=2)
        self.table = ttk.Frame(self, padding=(8, 0))
        self.table.pack(fill="both", expand=True)
        self.status = tk.StringVar(value=f"API: {self.api.url or '(설정 없음)'}")
        ttk.Label(self, textvariable=self.status, padding=8, wraplength=740).pack(fill="x", side="bottom")
        self.pending = queue.Queue()  # 작업 스레드 → 메인 스레드 화면 갱신(tkinter는 메인 스레드에서만 만진다)
        self.poll()
        threading.Thread(target=self.load_meta, daemon=True).start()

    def ui(self, fn, *args):
        self.pending.put((fn, args))

    def poll(self):
        while not self.pending.empty():
            fn, args = self.pending.get()
            fn(*args)
        self.after(100, self.poll)

    # --- 데이터 ---
    def load_meta(self):
        try:
            meta = self.api.call("GET", "/api/sell-prices/meta")
        except Exception as e:  # 네트워크·인증 오류를 화면에 보여준다
            self.ui(self.status.set, f"항구·교역품 목록을 못 불러왔습니다: {e}")
            return
        self.ui(self.set_meta, meta)

    def set_meta(self, meta):
        self.cities, self.goods = meta["cities"], meta["goods"]
        labels = [self.city_label(c) for c in self.cities]
        self.city.all_values = labels
        self.city["values"] = labels
        last = self.read_settings().get("city_id")
        for c in self.cities:
            if c["item_id"] == last:
                self.city.set(self.city_label(c))
        self.status.set(f"항구 {len(self.cities)}곳, 교역품 {len(self.goods)}개 불러옴 — 매각 화면을 연 뒤 [입력]")

    @staticmethod
    def city_label(c) -> str:
        return f"{c['name']} ({c['culture'] or '문화권 없음'})"

    def read_settings(self) -> dict:
        try:
            return json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return {}

    # --- 캡처 ---
    def on_capture(self):
        hwnd = find_game_window()
        if hwnd is None:
            messagebox.showwarning("게임 창 없음", f"'{GAME_TITLE}' 창을 찾지 못했습니다. 게임을 실행해 주세요.")
            return
        self.capture_btn.config(state="disabled")
        self.status.set("캡처 중…")
        self.update()
        try:
            img = capture_game(hwnd)
        except Exception as e:
            self.capture_btn.config(state="normal")
            self.status.set(f"캡처 실패: {e}")
            return
        finally:
            self.lift()
            self.focus_force()
        CAPTURES.mkdir(exist_ok=True)
        img.save(CAPTURES / "last.png")
        self.status.set("인식 중…")
        threading.Thread(target=self.recognize, args=(img,), daemon=True).start()

    def recognize(self, img):
        try:
            rows = extract.extract_rows(img, self.templates)
        except Exception as e:
            self.ui(self.show_rows, [], f"인식 오류: {e}")
            return
        msg = (f"{len(rows)}개 품목 인식 — 교역품·숫자를 화면과 대조한 뒤 [저장]" if rows else
               f"매각 화면의 가격 줄을 찾지 못했습니다(교역소 '교역품 매각' 화면인지 확인). 캡처: {CAPTURES / 'last.png'}")
        self.ui(self.show_rows, rows, msg)

    def show_rows(self, rows, msg):
        self.capture_btn.config(state="normal")
        self.status.set(msg)
        for w in self.table.winfo_children():
            w.destroy()
        self.rows = []
        names = [g["name"] for g in self.goods]
        for i, r in enumerate(rows):
            use = tk.BooleanVar(value=True)
            goods = FilterCombo(self.table, names, width=26)
            # 전에 직접 고른 이름(글자 모양 기억)이 먼저, 없으면 OCR 이름 유사도
            remembered = extract.match_name(r.name_pixels, self.name_templates)
            match = next((g for g in self.goods if g["name"] == remembered), None) or extract.match_goods(r.name_ocr, self.goods)
            if match:
                goods.set(match["name"])
            price, pct, base = tk.StringVar(value=str(r.price)), tk.StringVar(value=str(r.percent)), tk.StringVar()

            def update_base(*_, price=price, pct=pct, base=base):
                try:
                    base.set(str(round(int(price.get()) * 100 / int(pct.get()))))
                except (ValueError, ZeroDivisionError):
                    base.set("?")
            price.trace_add("write", update_base)
            pct.trace_add("write", update_base)
            update_base()
            ttk.Checkbutton(self.table, variable=use).grid(row=i, column=0, padx=2, pady=2)
            goods.grid(row=i, column=1, padx=2, sticky="w")
            # 처음 보는 숫자 모양을 OCR로 추정한 칸은 노란 배경 — 틀린 채 저장하면 그 모양이 사전에 잘못 굳는다
            for col, (var, width, guessed) in enumerate([(price, 9, r.price_guessed), (pct, 6, r.pct_guessed)], start=2):
                tk.Entry(self.table, textvariable=var, width=width, bg=GUESS_BG if guessed else "white",
                         relief="solid", bd=1).grid(row=i, column=col, padx=2)
            ttk.Label(self.table, textvariable=base, width=10).grid(row=i, column=4, padx=2)
            warn = [f"품목 선택 필요 (OCR: {r.name_ocr or '읽지 못함'})"] if not match else []
            if r.price_guessed or r.pct_guessed:
                warn.append("노란 칸 숫자 확인")
            note = " · ".join(warn) or ("기억한 이름" if remembered else "")
            if note:
                ttk.Label(self.table, text=note, foreground="#b45309" if warn else "#4b5563").grid(row=i, column=5, sticky="w")
            self.rows.append({"row": r, "use": use, "goods": goods, "price": price, "pct": pct})
        self.save_btn.config(state="normal" if rows else "disabled")

    # --- 저장 ---
    def on_save(self):
        city = next((c for c in self.cities if self.city_label(c) == self.city.get()), None)
        if city is None:
            messagebox.showwarning("항구 선택", "매각 항구를 목록에서 골라 주세요.")
            return
        by_name = {g["name"]: g["item_id"] for g in self.goods}
        entries, checked = [], []
        for r in self.rows:
            if not r["use"].get():
                continue
            name = r["goods"].get()
            try:
                price, pct = int(r["price"].get()), int(r["pct"].get())
            except ValueError:
                messagebox.showwarning("숫자 확인", f"{name or '품목'}의 매각가·시세는 숫자여야 합니다.")
                return
            if name not in by_name or price <= 0 or pct <= 0:
                messagebox.showwarning("입력 확인", f"교역품을 목록에서 고르고 숫자를 확인해 주세요: {name or '(빈 품목)'}")
                return
            entries.append({"goods_id": by_name[name], "price": price, "percent": pct})
            checked.append((r["row"], price, pct, name))
        if not entries:
            return
        try:
            res = self.api.call("POST", "/api/sell-prices", {"city_id": city["item_id"], "entries": entries,
                                                              "by": "sell_price_app"})
        except Exception as e:
            messagebox.showerror("저장 실패", str(e))
            return
        SETTINGS.write_text(json.dumps({"city_id": city["item_id"]}), encoding="utf-8")
        changed = names_changed = False  # 사용자가 확인(필요하면 고친) 숫자·품목명으로 모양 사전을 넓힌다
        for row, price, pct, name in checked:
            changed |= extract.learn(row.price_keys, price, self.templates)
            changed |= extract.learn(row.pct_keys, pct, self.templates)
            names_changed |= extract.learn_name(row.name_pixels, name, self.name_templates)
        if changed:
            extract.save_templates(self.templates)
        if names_changed:
            extract.save_name_templates(self.name_templates)
        saved = ", ".join(f"{s['goods']} {s['base_price']:,}" for s in res["saved"])
        self.status.set(f"{city['name']} 저장 완료 — {saved}")
        self.save_btn.config(state="disabled")


if __name__ == "__main__":
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # 고해상도 배율에서도 창 좌표와 캡처 픽셀을 맞춘다
    App().mainloop()
