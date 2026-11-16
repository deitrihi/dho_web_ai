# 교역품 매각 화면 캡처에서 품목별 매각가·시세(%)를 읽고 100% 단가를 계산하는 모듈(Windows OCR + 비트맵 글자 분할)
import asyncio
import difflib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageOps
from winrt.windows.globalization import Language
from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter

BRIGHT = 150  # 어두운 창 배경 위 글자 픽셀 기준(RGB 최대 채널)
TEMPLATES = Path(__file__).with_name("digit_templates.json")  # 숫자 모양 키 → 숫자(사용자 확인으로 늘어남)
NAME_TEMPLATES = Path(__file__).with_name("name_templates.json")  # 교역품 이름 → 품목명 칸 글자 픽셀 목록(사용자 확인으로 늘어남)
NAME_W, NAME_H = 195, 22  # 품목명 칸 크기
NAME_MATCH = 0.8  # 기억한 글자 모양으로 인정하는 최소 겹침 비율


@dataclass
class Row:
    name_ocr: str  # OCR로 읽은 품목명(못 읽으면 "")
    price: int
    percent: int
    box: tuple[int, int, int, int]  # 가격 줄 위치(캡처 이미지 좌표)
    price_keys: list[str]  # 매각가 숫자 글자 모양 키(확인 후 learn()으로 사전에 넣는다)
    pct_keys: list[str]
    name_pixels: frozenset[int]  # 품목명 칸 글자 픽셀(확인 후 learn_name()으로 기억, 다음엔 match_name()으로 찾는다)
    price_guessed: bool = False  # 사전에 없는 숫자가 있어 OCR로 추정했다(틀릴 수 있어 사용자가 대조해야 함)
    pct_guessed: bool = False

    @property
    def base_price(self) -> int:
        return round(self.price * 100 / self.percent)


_engine = None


def _ocr(img: Image.Image, scale: int = 1) -> list[tuple[str, tuple[int, int, int, int]]]:
    """이미지를 OCR해서 [(줄 텍스트, 원본 좌표 상자)]. scale배 확대해서 읽고 좌표는 원래 크기로 되돌린다."""
    global _engine
    if _engine is None:
        _engine = OcrEngine.try_create_from_language(Language("ko"))
        if _engine is None:
            raise RuntimeError("Windows 한국어 OCR을 쓸 수 없습니다(설정 > 언어에 한국어 추가)")
    if scale > 1:
        img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)
    img = img.convert("RGBA")
    w = DataWriter()
    w.write_bytes(img.tobytes("raw", "BGRA"))
    bmp = SoftwareBitmap.create_copy_from_buffer(
        w.detach_buffer(), BitmapPixelFormat.BGRA8, img.width, img.height, BitmapAlphaMode.PREMULTIPLIED)
    result = asyncio.run(_engine.recognize_async(bmp))
    lines = []
    for line in result.lines:
        rects = [wd.bounding_rect for wd in line.words]
        box = (min(r.x for r in rects), min(r.y for r in rects),
               max(r.x + r.width for r in rects), max(r.y + r.height for r in rects))
        lines.append((line.text, tuple(int(v / scale) for v in box)))
    return lines


def _max_channel(img: Image.Image) -> Image.Image:
    """흰색·파란색(희귀품)·분홍색 글자를 같이 살리려고 RGB 중 가장 밝은 채널을 쓴다."""
    r, g, b = img.convert("RGB").split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


@dataclass
class Glyph:
    x0: int
    x1: int  # 끝(포함)
    cols: list[tuple[int, ...]]  # 열마다 글자 픽셀이 있는 행 번호

    @property
    def width(self) -> int:
        return self.x1 - self.x0 + 1


def _glyphs(band: Image.Image) -> list[Glyph]:
    """한 줄 띠 이미지를 빈 열 기준으로 글자 덩어리로 나눈다. 진행 막대처럼 줄 대부분을 채우는 행은 뺀다."""
    mx = _max_channel(band).load()
    w, h = band.size
    rows_on = [[mx[x, y] > BRIGHT for x in range(w)] for y in range(h)]
    rows_on = [r if sum(r) < w * 0.5 else [False] * w for r in rows_on]
    glyphs, cur = [], None
    for x in range(w + 1):
        ys = tuple(y for y in range(h) if x < w and rows_on[y][x])
        if ys:
            if cur is None:
                cur = Glyph(x, x, [])
            cur.x1 = x
            cur.cols.append(ys)
        elif cur is not None:
            glyphs.append(cur)
            cur = None
    return glyphs


def _render(groups: list[list[Glyph]], scale: int = 4) -> Image.Image:
    """숫자 글자들만 흰 바탕 검은 글씨로 다시 그린다. 그룹 사이는 넓게 띄워 OCR이 별도 숫자로 읽게 한다."""
    gap, pad = 6, 12
    widths = [sum(g.width + 2 for g in grp) for grp in groups]
    height = 1 + max(y for grp in groups for g in grp for ys in g.cols for y in ys)
    img = Image.new("L", ((sum(widths) + gap * len(groups)) + pad * 2, height + pad * 2), 255)
    px = img.load()
    x = pad
    for grp in groups:
        for g in grp:
            for dx, ys in enumerate(g.cols):
                for y in ys:
                    px[x + dx, pad + y] = 0
            x += g.width + 2
        x += gap
    return img.resize((img.width * scale, img.height * scale), Image.NEAREST)


def glyph_key(g: Glyph) -> str:
    """글자 모양 키 — 위쪽 기준으로 맞춘 열별 픽셀 행. 게임 비트맵 글꼴이라 같은 숫자는 항상 같은 키."""
    top = min(y for ys in g.cols for y in ys)
    return ";".join(",".join(str(y - top) for y in ys) for ys in g.cols)


def load_templates() -> dict[str, str]:
    try:
        return json.loads(TEMPLATES.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def learn(keys: list[str], value: int, templates: dict[str, str]) -> bool:
    """사용자가 확인한 값으로 숫자 모양 사전을 넓힌다(자릿수가 글자 수와 같을 때만). 바뀌면 True."""
    digits = str(value)
    if len(digits) != len(keys):
        return False
    new = {k: d for k, d in zip(keys, digits) if templates.get(k) != d}
    templates.update(new)
    return bool(new)


def save_templates(templates: dict[str, str]) -> None:
    TEMPLATES.write_text(json.dumps(templates, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")


# 숫자를 다시 그려 OCR할 때 쓰는 변형들(배율, 흐림) — 7을 1로 읽는 등 변형마다 실수가 달라 다수결로 정한다
_VARIANTS = [(4, 2), (5, 2.5), (6, 3), (2, 0), (5, 0)]


def _read_numbers(groups: list[list[Glyph]], templates: dict[str, str]) -> list[str] | None:
    """숫자 그룹들을 읽는다. 모양 사전에 있는 글자는 그대로, 모르는 글자가 있으면 OCR 변형 다수결로 채운다."""
    known = [[templates.get(glyph_key(g)) for g in grp] for grp in groups]
    if all(all(known_grp) for known_grp in known):
        return ["".join(k) for k in known]
    votes = Counter()
    for scale, blur in _VARIANTS:
        im = _render(groups, scale)
        if blur:
            im = im.filter(ImageFilter.GaussianBlur(blur))
        nums = re.findall(r"\d+", " ".join(t for t, _ in _ocr(im)))
        if len(nums) == len(groups) and all(len(n) == len(grp) for n, grp in zip(nums, groups)):
            # 사전에 있는 자리는 사전 값을 우선
            votes[tuple("".join(k or c for k, c in zip(kg, n)) for kg, n in zip(known, nums))] += 1
    if not votes:
        return None
    return list(votes.most_common(1)[0][0])


def _parse_price_line(img: Image.Image, box, templates: dict[str, str]):
    """가격 줄 '722 Đ ( 74%) ↗'을 글자 단위로 나눠 (매각가, 퍼센트, ')' 오른쪽 x, 매각가 글자 키, 퍼센트 글자 키).
    Đ는 숫자보다 넓은(≥10px) 첫 글자, 퍼센트는 '(' 다음부터 '%'(≥8px) 전까지. 쉼표처럼 낮은 글자는 뺀다."""
    x0, y0, x1, y1 = box
    bx, by = max(x0 - 40, 0), max(y0 - 3, 0)
    band = img.crop((bx, by, x0 + 220, y1 + 3))
    tall = [g for g in _glyphs(band) if len(set(y for ys in g.cols for y in ys)) >= 7]  # 숫자 높이 11px, 쉼표·막대 끝은 낮다
    try:
        d = next(i for i, g in enumerate(tall) if g.width >= 10)  # Đ
        pct_end = next(i for i in range(d + 2, len(tall)) if tall[i].width >= 8)  # %
    except StopIteration:
        return None
    price_g, pct_g = tall[:d], tall[d + 2:pct_end]  # d+1은 '('
    if not price_g or not pct_g or pct_end + 1 >= len(tall):
        return None
    nums = _read_numbers([price_g, pct_g], templates)
    if nums is None:
        return None
    digit_top = by + min(y for g in price_g for ys in g.cols for y in ys)
    return (int(nums[0]), int(nums[1]), bx + tall[pct_end + 1].x1, digit_top,
            [glyph_key(g) for g in price_g], [glyph_key(g) for g in pct_g])


def _name_box(digit_top: int, paren_right: int) -> tuple[int, int, int, int]:
    """가격 숫자 위쪽·')' 오른쪽 끝 기준 품목명 칸 — 아이콘 바로 오른쪽부터 NAME_W×NAME_H."""
    x0, y0 = paren_right - 170, digit_top - 26
    return x0, y0, x0 + NAME_W, y0 + NAME_H


def _name(img: Image.Image, box) -> str:
    gray = ImageOps.invert(_max_channel(img.crop(box))).point(lambda v: 0 if v < 120 else 255)
    gray = ImageOps.expand(gray, 20, fill=255)
    return " ".join(t for t, _ in _ocr(gray, 2)).strip()


def _name_pixels(img: Image.Image, box) -> frozenset[int]:
    """품목명 칸의 글자 픽셀(y*NAME_W+x). 흰 글씨와 파란 희귀품 글씨만 — 창 뒤로 비치는 초록 NPC 이름표 등은 뺀다."""
    crop = img.crop(box).convert("RGB")
    px = crop.load()
    on = set()
    for y in range(crop.height):
        for x in range(crop.width):
            r, g, b = px[x, y]
            if min(r, g, b) > 190 or (b > 200 and b - r > 60 and b >= g):
                on.add(y * NAME_W + x)
    return frozenset(on)


def _similarity(a: frozenset[int], b: frozenset[int]) -> float:
    """두 글자 픽셀 집합의 겹침 비율(IoU). 캡처마다 1px 어긋날 수 있어 상하좌우 1px 이동 중 최댓값."""
    best = 0.0
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            shift = dy * NAME_W + dx
            moved = {p + shift for p in b}
            union = len(a | moved)
            if union:
                best = max(best, len(a & moved) / union)
    return best


def match_name(pixels: frozenset[int], name_templates: dict[str, list[list[int]]]) -> str | None:
    """기억한 품목명 글자 모양 중 가장 비슷한 이름(겹침 NAME_MATCH 이상)."""
    if len(pixels) < 10:
        return None
    best, best_score = None, NAME_MATCH
    for name, variants in name_templates.items():
        for v in variants:
            score = _similarity(pixels, frozenset(v))
            if score >= best_score:
                best, best_score = name, score
    return best


def load_name_templates() -> dict[str, list[list[int]]]:
    try:
        return json.loads(NAME_TEMPLATES.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def learn_name(pixels: frozenset[int], name: str, name_templates: dict[str, list[list[int]]]) -> bool:
    """사용자가 확인한 품목명으로 글자 모양을 기억한다. 이미 거의 같은 모양(≥0.95)이 있으면 그대로. 바뀌면 True.
    같은 모양이 다른 이름으로 기억돼 있으면(잘못 고른 뒤 고친 경우) 그 기억은 지운다. 이름당 최대 3가지 모양."""
    if len(pixels) < 10:
        return False
    changed = False
    for other, variants in list(name_templates.items()):
        if other != name:
            kept = [v for v in variants if _similarity(pixels, frozenset(v)) < NAME_MATCH]
            if len(kept) != len(variants):
                changed = True
                if kept:
                    name_templates[other] = kept
                else:
                    del name_templates[other]
    variants = name_templates.setdefault(name, [])
    if any(_similarity(pixels, frozenset(v)) >= 0.95 for v in variants):
        return changed
    variants.append(sorted(pixels))
    del variants[:-3]
    return True


def save_name_templates(name_templates: dict[str, list[list[int]]]) -> None:
    NAME_TEMPLATES.write_text(json.dumps(name_templates, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
                              encoding="utf-8")


def extract_rows(img: Image.Image, templates: dict[str, str]) -> list[Row]:
    """캡처 전체를 OCR해 가격 줄('숫자 … ( n%)')로 보이는 줄을 찾고, 행마다 글자 단위로 다시 읽는다."""
    img = img.convert("RGB")
    rows, seen = [], set()
    for text, box in sorted(_ocr(img), key=lambda l: (l[1][1], l[1][0])):
        # 전체 OCR은 '%'를 '彊'로, Đ를 9로 읽는 등 흔들려서 숫자만 있으면 후보로 두고, 판정은 글자 단위 분석에 맡긴다
        if not re.search(r"\d", text):
            continue
        parsed = _parse_price_line(img, box, templates)
        if parsed is None:
            continue
        price, percent, paren_right, digit_top, price_keys, pct_keys = parsed
        nbox = _name_box(digit_top, paren_right)
        name = _name(img, nbox)
        if (name, price, percent) in seen:  # 오른쪽 '매각 예정' 칸으로 옮긴 같은 품목
            continue
        seen.add((name, price, percent))
        rows.append(Row(name, price, percent, box, price_keys, pct_keys, _name_pixels(img, nbox),
                        any(k not in templates for k in price_keys), any(k not in templates for k in pct_keys)))
    return rows


def is_sell_screen(img: Image.Image) -> bool:
    """왼쪽 위 창 제목이 '교역품매각'인지(앞뒤 잡음이 섞여 읽혀도 '매각'은 남는다). 구입창 가격이 섞이지 않게 한다."""
    return "매각" in "".join(t for t, _ in _ocr(img.convert("RGB").crop((0, 0, 240, 34)), 2)).replace(" ", "")


def read_city_name(img: Image.Image) -> str:
    """도시 화면 왼쪽 위 도시 이름(공백 제거). 3D 배경 위 글씨라 그대로 읽으면 '사그게스'처럼 흔들려서,
    흰 글씨만 남겨 3배로 키워 읽는다."""
    crop = img.convert("RGB").crop((0, 0, 240, 34))
    r, g, b = crop.split()
    white = ImageChops.darker(ImageChops.darker(r, g), b).point(lambda v: 0 if v > 170 else 255)  # 가장 어두운 채널 > 170 → 검은 글자
    return "".join(t for t, _ in _ocr(ImageOps.expand(white, 12, fill=255), 3)).replace(" ", "")


def match_goods(name: str, goods: list[dict]) -> dict | None:
    """OCR 품목명을 교역품 목록({item_id, name})에서 가장 비슷한 이름으로. 0.6 미만이면 None."""
    if not name:
        return None
    key = name.replace(" ", "")
    by_key = {g["name"].replace(" ", ""): g for g in goods}
    if key in by_key:
        return by_key[key]
    best = difflib.get_close_matches(key, list(by_key), n=1, cutoff=0.6)
    return by_key[best[0]] if best else None
