#!/usr/bin/env python3
# 세계 지도 마스크로 장소 간 실제 항로 거리표(sea_distances.json)를 만드는 오프라인 스크립트
"""
worldmap_mask.png(4096×2048, 흰색 = 바다, 그 외 = 육지)의 바다 픽셀을 8방향 격자 그래프로 보고
(가로는 순환), 좌표 있는 장소(도시 "좌표", 개인 농장 "해역" 끝의 (x, y))끼리 최단 항로 거리를 구한다.
1px = 게임 좌표 4. 육지 픽셀에 찍힌 장소는 가장 가까운 큰 바다(가장 큰 연결 영역) 픽셀에서 출발한다.
결과는 dho_webapp.plan_route가 구간 거리로 쓴다. 웹앱은 numpy/scipy 없이 JSON만 읽는다.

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
SCALE = 4  # 게임 좌표 / 픽셀
BATCH = 8  # dijkstra 한 번에 돌릴 출발점 수(메모리: 출발점 × 바다 픽셀 수 × 8바이트)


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
    dist = np.full((len(uniq), len(uniq)), np.inf)
    for i in range(0, len(uniq), BATCH):
        d = dijkstra(graph, directed=False, indices=uniq[i:i + BATCH])
        dist[i:i + BATCH] = d[:, uniq]
        print(f"  {min(i + BATCH, len(uniq))}/{len(uniq)} ({time.time() - t0:.0f}s)")

    table = [[None if np.isinf(dist[col[a], col[b]]) else round(dist[col[a], col[b]] * SCALE) for b in sources]
             for a in sources]
    OUT.write_text(json.dumps({"scale": SCALE, "points": [list(k) for k in keys], "dist": table},
                              separators=(",", ":")), encoding="utf-8")
    print(f"저장 {OUT.name} ({OUT.stat().st_size:,} bytes, {time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
