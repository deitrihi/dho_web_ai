# 필드 지도 — field_maps.json(필드 ↔ 지도 파일·깃발 위치)을 읽어 화면에 그릴 배치(깃발, 이름표 자리)를 계산한다
import json
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
# 지도 그림(384×384 PNG)은 저장소에 없고 NAS에서 볼륨으로 붙인다(docker-compose.yml).
IMAGE_DIR = HERE / "field_maps"
_MAPS = json.loads((HERE / "field_maps.json").read_text(encoding="utf-8"))
FILES = {m["file"] for m in _MAPS.values()}
IMAGE_SIZE = 384


def _text_width(text: str, size: float) -> float:
    return sum(size if ord(c) > 0x2E80 else size * 0.55 for c in text)


def _overlap(a: tuple, b: tuple) -> float:
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0


@lru_cache(maxsize=None)
def layout(field_id: int) -> dict | None:
    """지도 그리기 값 — view는 땅 둘레에 여백을 둔 정사각형, 이름표는 깃발 아래·위·옆 중 덜 겹치는 자리."""
    m = _MAPS.get(str(field_id))
    if m is None:
        return None
    x, y, w, h = m["box"]
    side = max(w, h) * 1.2
    vx, vy = x + w / 2 - side / 2, y + h / 2 - side / 2
    size = side / 32  # 글자 크기
    icon = size * 1.4
    marks = [(f[0] - icon / 2, f[1] - icon / 2, icon, icon) for f in m["flags"]]
    placed, flags = [], []
    for f in sorted(m["flags"], key=len, reverse=True):  # 두 줄이라 큰 출구 이름표부터 놓는다
        lines = [f[2]] + ([f"({f[3]})"] if len(f) > 3 and f[3] else [])
        lw, lh = max(_text_width(t, size) for t in lines) + size * 0.6, size * (1.25 * len(lines) + 0.2)
        gap = icon / 2 + size * 0.15
        spots = [(f[0] - lw / 2, f[1] + gap), (f[0] - lw / 2, f[1] - gap - lh),
                 (f[0] + gap, f[1] - lh / 2), (f[0] - gap - lw, f[1] - lh / 2)]
        boxes = [(min(max(bx, vx), vx + side - lw), min(max(by, vy), vy + side - lh), lw, lh) for bx, by in spots]
        box = min(boxes, key=lambda b: sum(_overlap(b, o) for o in placed + marks))
        placed.append(box)
        flags.append({"x": f[0], "y": f[1], "box": box, "lines": lines,
                      "kind": "exit" if len(f) > 3 else "entrance" if f[2] == "입구" else "object"})
    return {"name": m["name"], "file": m["file"], "view": (vx, vy, side, side), "size": size, "icon": icon, "flags": flags}


def field_map(category: str, item_id: int) -> dict | None:
    """화면용 지도. 연결된 지도가 없거나 그림 파일이 서버에 없으면 None."""
    m = layout(item_id) if category == "field" else None
    return m if m and (IMAGE_DIR / m["file"]).is_file() else None
