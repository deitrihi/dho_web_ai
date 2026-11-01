#!/usr/bin/env python3
# 세계 지도 마스크로 장소 간 실제 항로 거리표·경로(sea_distances.json, sea_paths.json)와 동선 지도 배경을 만드는 오프라인 스크립트
"""
worldmap_mask.png(4096×2048, 흰색 = 바다, 그 외 = 육지)의 바다 픽셀을 8방향 격자 그래프로 보고
(가로는 순환), 좌표 있는 장소(도시 "좌표", 개인 농장 "해역" 끝의 (x, y))끼리 최단 항로 거리를 구한다.
1px = 게임 좌표 4. 육지 픽셀에 찍힌 장소는 가장 가까운 큰 바다(가장 큰 연결 영역) 픽셀에서 출발한다.
결과는 dho_webapp.plan_route가 구간 거리로 쓴다. 웹앱은 numpy/scipy 없이 JSON만 읽는다.
같이 만드는 것 — 동선 지도(동선 한눈에 보기)용:
- sea_paths.json: 장소 쌍(i<j, points 순서)마다 바다 경로를 Douglas-Peucker로 줄인 픽셀 좌표 [x0, y0, x1, y1, …].
  가로 순환을 풀어 이어지게 했다(x가 0~4095 밖으로 나갈 수 있음).
- static/worldmap_route.png: 마스크를 바다·육지·해안선 세 색으로 칠한 배경.

    DATABASE_URL=... python build_sea_distances.py
"""
import json
import re
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

from pg_conn import connect

HERE = Path(__file__).parent
MASK = HERE / "worldmap_mask.png"
OUT = HERE / "sea_distances.json"
PATHS_OUT = HERE / "sea_paths.json"
MAP_OUT = HERE / "static" / "worldmap_route.png"
SCALE = 4  # 게임 좌표 / 픽셀
BATCH = 8  # dijkstra 한 번에 돌릴 출발점 수(메모리: 출발점 × 바다 픽셀 수 × 12바이트, 거리 + 이전 노드)
SIMPLIFY_PX = 1.5  # 경로를 줄일 때 허용하는 원래 경로와의 거리(px)
MAP_COLORS = [(183, 211, 233), (239, 233, 220), (190, 178, 150)]  # 바다, 육지, 해안선


def save_map_background(sea: np.ndarray) -> None:
    """바다·육지·해안선(바다와 맞닿은 육지 픽셀) 세 색 팔레트 PNG."""
    coast = ~sea & ndimage.binary_dilation(sea, structure=np.ones((3, 3), bool))
    index = np.where(sea, 0, np.where(coast, 2, 1)).astype(np.uint8)
    im = Image.fromarray(index, "P")
    im.putpalette([c for rgb in MAP_COLORS for c in rgb])
    im.save(MAP_OUT, optimize=True)


def simplify(pts: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker — 양 끝점은 남기고 tol보다 가까운 중간 점을 뺀다."""
    keep = np.zeros(len(pts), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        seg, rel = pts[b] - pts[a], pts[a + 1:b] - pts[a]
        norm = np.hypot(*seg)
        d = np.abs(seg[0] * rel[:, 1] - seg[1] * rel[:, 0]) / norm if norm else np.hypot(rel[:, 0], rel[:, 1])
        i = int(d.argmax())
        if d[i] > tol:
            keep[a + 1 + i] = True
            stack += [(a, a + 1 + i), (a + 1 + i, b)]
    return pts[keep]


def trace(pred: np.ndarray, src: int, dst: int, ys: np.ndarray, xs: np.ndarray, width: int) -> list[int] | None:
    """이전 노드 배열로 src → dst 경로를 되짚어 가로 순환을 푼 뒤 줄인 [x0, y0, x1, y1, …]."""
    nodes = [dst]
    while nodes[-1] != src:
        prev = pred[nodes[-1]]
        if prev < 0:
            return None
        nodes.append(int(prev))
    nodes.reverse()
    px, py = xs[nodes].astype(np.int64), ys[nodes].astype(np.int64)
    step = np.diff(px)
    px = px[0] + np.concatenate(([0], np.cumsum(step - width * np.round(step / width).astype(np.int64))))
    pts = simplify(np.column_stack((px, py)).astype(float), SIMPLIFY_PX)
    return [int(v) for v in pts.ravel()]


def load_points() -> dict[tuple[int, int], list[str]]:
    points: dict[tuple[int, int], list[str]] = {}
    with connect() as db:
        for category, name, label, text in db.execute(
            "SELECT ic.category, ic.name, ra.label, ra.text FROM raw_attrs ra "
            "JOIN items_core ic ON ic.category = ra.category AND ic.item_id = ra.item_id "
            "WHERE (ic.category = 'city' AND ra.label = '좌표') OR (ic.category = 'privateFarm' AND ra.label = '해역')"
        ):
            text = (text or "").strip()
            m = re.match(r"^(\d+),\s*(\d+)$", text) if label == "좌표" else re.search(r"\((\d+),\s*(\d+)\)\s*$", text)
            if m:
                points.setdefault((int(m.group(1)), int(m.group(2))), []).append(name)
    return points


def sea_graph(sea: np.ndarray):
    """바다 픽셀 → 노드 번호, 8방향(가로 순환) 무방향 그래프."""
    h, w = sea.shape
    node = np.full(sea.shape, -1, dtype=np.int64)
    node[sea] = np.arange(sea.sum())
    rows, cols, weights = [], [], []
    for dy, dx, cost in ((0, 1, 1.0), (1, 0, 1.0), (1, 1, 2 ** 0.5), (1, -1, 2 ** 0.5)):
        a = node[: h - dy]
        b = np.roll(node, -dx, axis=1)[dy:]  # x + dx (가로 순환)
        ok = (a >= 0) & (b >= 0)
        rows.append(a[ok])
        cols.append(b[ok])
        weights.append(np.full(ok.sum(), cost))
    n = int(sea.sum())
    graph = coo_matrix((np.concatenate(weights), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    return node, graph


def main():
    t0 = time.time()
    rgb = np.array(Image.open(MASK).convert("RGB"))
    sea = np.all(rgb == 255, axis=2)
    node, graph = sea_graph(sea)
    ncomp, labels = connected_components(graph, directed=False)
    main_label = np.bincount(labels).argmax()
    print(f"바다 픽셀 {sea.sum():,}, 연결 영역 {ncomp}개, 가장 큰 영역 {np.bincount(labels).max():,}")

    # 큰 바다 밖(육지·고립된 호수)의 픽셀마다 가장 가까운 큰 바다 픽셀
    main_sea = np.zeros(sea.shape, dtype=bool)
    main_sea[sea] = labels == main_label
    _, (iy, ix) = ndimage.distance_transform_edt(~main_sea, return_indices=True)

    points = load_points()
    keys = sorted(points)
    sources, snaps = [], []
    for x, y in keys:
        px, py = (x % (SCALE * sea.shape[1])) // SCALE, min(y // SCALE, sea.shape[0] - 1)
        sy, sx = iy[py, px], ix[py, px]
        sources.append(node[sy, sx])
        snaps.append(((sx - px) ** 2 + (sy - py) ** 2) ** 0.5)
    far = sorted(((s, points[k][0]) for s, k in zip(snaps, keys)), reverse=True)[:8]
    print(f"장소 {len(keys)}곳, 바다까지 옮긴 거리(px) 상위: " + ", ".join(f"{n} {s:.0f}" for s, n in far))

    uniq = sorted(set(sources))
    col = {s: i for i, s in enumerate(uniq)}
    ys, xs = np.nonzero(sea)  # 노드 번호 순서(node[sea] = arange)와 같다
    dist = np.full((len(uniq), len(uniq)), np.inf)
    paths = {}  # "a,b"(바다 노드 순번 a<b) → 줄인 경로
    for i in range(0, len(uniq), BATCH):
        d, pred = dijkstra(graph, directed=False, indices=uniq[i:i + BATCH], return_predecessors=True)
        dist[i:i + BATCH] = d[:, uniq]
        for r in range(len(d)):
            for b in range(i + r + 1, len(uniq)):
                path = trace(pred[r], uniq[i + r], uniq[b], ys, xs, sea.shape[1])
                if path:
                    paths[f"{i + r},{b}"] = path
        print(f"  {min(i + BATCH, len(uniq))}/{len(uniq)} ({time.time() - t0:.0f}s)")

    table = [[None if np.isinf(dist[col[a], col[b]]) else round(dist[col[a], col[b]] * SCALE) for b in sources]
             for a in sources]
    OUT.write_text(json.dumps({"scale": SCALE, "points": [list(k) for k in keys], "dist": table},
                              separators=(",", ":")), encoding="utf-8")
    print(f"저장 {OUT.name} ({OUT.stat().st_size:,} bytes, {time.time() - t0:.0f}s)")
    PATHS_OUT.write_text(json.dumps({"scale": SCALE, "points": [list(k) for k in keys],
                                     "node": [col[s] for s in sources], "paths": paths},
                                    separators=(",", ":")), encoding="utf-8")
    print(f"저장 {PATHS_OUT.name} (경로 {len(paths):,}개, {PATHS_OUT.stat().st_size:,} bytes)")
    save_map_background(sea)
    print(f"저장 {MAP_OUT.name} ({MAP_OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
