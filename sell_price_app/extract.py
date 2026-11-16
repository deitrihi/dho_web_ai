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


@dataclass
class Row:
    name_ocr: str  # OCR로 읽은 품목명(못 읽으면 "")
    price: int
    percent: int
    box: tuple[int, int, int, int]  # 가격 줄 위치(캡처 이미지 좌표)
    price_keys: list[str]  # 매각가 숫자 글자 모양 키(확인 후 learn()으로 사전에 넣는다)
    pct_keys: list[str]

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
    return (int(nums[0]), int(nums[1]), bx + tall[pct_end + 1].x1,
            [glyph_key(g) for g in price_g], [glyph_key(g) for g in pct_g])


def _name(img: Image.Image, price_top: int, paren_right: int) -> str:
    """가격 줄 위 품목명 칸. 오른쪽 끝 ')'에서 왼쪽 170px(아이콘 바로 오른쪽)부터 읽는다."""
    crop = img.crop((paren_right - 170, max(price_top - 25, 0), paren_right + 25, price_top - 3))
    gray = ImageOps.invert(_max_channel(crop)).point(lambda v: 0 if v < 120 else 255)
    gray = ImageOps.expand(gray, 20, fill=255)
    return " ".join(t for t, _ in _ocr(gray, 2)).strip()


def extract_rows(img: Image.Image, templates: dict[str, str]) -> list[Row]:
    """캡처 전체를 OCR해 가격 줄('숫자 … ( n%)')로 보이는 줄을 찾고, 행마다 글자 단위로 다시 읽는다."""
    img = img.convert("RGB")
    rows, seen = [], set()
    for text, box in sorted(_ocr(img), key=lambda l: (l[1][1], l[1][0])):
        t = text.replace(" ", "")
        if not t[:1].isdigit() or "(" not in t or not re.search(r"[%％]", t):
            continue
        parsed = _parse_price_line(img, box, templates)
        if parsed is None:
            continue
        price, percent, paren_right, price_keys, pct_keys = parsed
        name = _name(img, box[1], paren_right)
        if (name, price, percent) in seen:  # 오른쪽 '매각 예정' 칸으로 옮긴 같은 품목
            continue
        seen.add((name, price, percent))
        rows.append(Row(name, price, percent, box, price_keys, pct_keys))
    return rows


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
