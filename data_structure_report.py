#!/usr/bin/env python3
# 원본 계층(raw_attrs/raw_tables)을 분석해 카테고리 그룹 → 카테고리 → 속성/표 구조 보고서(Markdown)를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python data_structure_report.py [출력파일]   # 기본: 데이터-구조-현황.md

DB는 읽기만 한다. 정제 계층(파싱 규칙) 설계의 근거 자료로 쓴다(plan-data-structure.md).
"""
import json
import re
import sys
from collections import Counter, defaultdict

from pg_conn import connect

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "데이터-구조-현황.md"
NUMERIC_RE = re.compile(r"^-?[\d,]+(\.\d+)?$")
SAMPLE_COUNT = 3
SAMPLE_MAX_LEN = 40


def coverage_class(ratio: float) -> str:
    if ratio >= 0.8:
        return "공통"
    if ratio >= 0.2:
        return "일부"
    return "드묾"


def short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= SAMPLE_MAX_LEN else text[: SAMPLE_MAX_LEN - 1] + "…"


def md_cell(text: str) -> str:
    return text.replace("|", "\\|")


def value_form(texts: list[str], link_cats: Counter, total: int) -> str:
    """값 목록을 보고 '링크(대상)', '숫자', '텍스트' 등 형태를 요약한다."""
    parts = []
    if link_cats:
        linked = sum(link_cats.values())
        targets = ", ".join(f"{c}" for c, _ in link_cats.most_common(3))
        parts.append(f"링크→{targets}" + ("" if linked >= total else f" ({linked * 100 // max(total, 1)}%)"))
    non_empty = [t for t in texts if t.strip()]
    if non_empty:
        numeric = sum(1 for t in non_empty if NUMERIC_RE.match(t.strip()))
        if numeric == len(non_empty):
            parts.append("숫자")
        elif numeric:
            parts.append(f"숫자 섞임 {numeric * 100 // len(non_empty)}%")
    empty = len(texts) - len(non_empty)
    if empty:
        parts.append(f"빈 값 {empty}")
    return ", ".join(parts) or "텍스트"


def main() -> None:
    db = connect()
    groups = db.execute(
        """SELECT cl.group_order, cl.group_title_ko, cl.slug, cl.label_ko, COUNT(ic.item_id)
           FROM category_localization cl LEFT JOIN items_core ic ON ic.category = cl.slug
           GROUP BY 1, 2, 3, 4, cl.order_in_group ORDER BY 1, cl.order_in_group"""
    ).fetchall()

    attrs: dict[str, dict[str, dict]] = defaultdict(dict)
    for category, label, item_id, text, links_json in db.execute(
        "SELECT category, label, item_id, text, links_json FROM raw_attrs ORDER BY category, position"
    ):
        a = attrs[category].setdefault(
            label, {"items": set(), "texts": [], "links": Counter(), "multi_link": 0}
        )
        a["items"].add(item_id)
        a["texts"].append(text or "")
        links = json.loads(links_json or "[]")
        for link in links:
            a["links"][link.get("category") or "?"] += 1
        if len(links) > 1:
            a["multi_link"] += 1

    tables: dict[str, dict[str, dict]] = defaultdict(dict)
    for category, label, item_id, headers_json, rows_json in db.execute(
        "SELECT category, label, item_id, headers_json, rows_json FROM raw_tables"
    ):
        t = tables[category].setdefault(
            label, {"items": set(), "shapes": Counter(), "rows": 0, "col_links": defaultdict(Counter)}
        )
        t["items"].add(item_id)
        headers = json.loads(headers_json or "[]")
        t["shapes"][tuple(headers)] += 1
        rows = json.loads(rows_json or "[]")
        t["rows"] += len(rows)
        for row in rows:
            for i, cell in enumerate(row):
                col = headers[i] if i < len(headers) else f"#{i}"
                for link in cell.get("links", []):
                    t["col_links"][col][link.get("category") or "?"] += 1

    out = ["# 데이터 구조 현황", ""]
    out.append(
        "원본 계층(`raw_attrs`/`raw_tables`)에서 자동 생성한 보고서(`data_structure_report.py`). "
        "보유율은 그 카테고리 항목 중 해당 속성/표를 가진 비율이고, 80% 이상은 **공통**, "
        "20~80%는 **일부**, 20% 미만은 **드묾**으로 표시했다."
    )
    out += ["", "## 전체 요약", "", "| 그룹 | 카테고리 | slug | 항목 수 | 속성 수 | 표 수 |", "|---|---|---|---:|---:|---:|"]
    for _, group, slug, label, count in groups:
        out.append(f"| {group} | {label} | `{slug}` | {count:,} | {len(attrs[slug])} | {len(tables[slug])} |")

    current_group = None
    for _, group, slug, label, count in groups:
        if group != current_group:
            out += ["", f"## {group}"]
            current_group = group
        out += ["", f"### {label} (`{slug}`) — {count:,}건", ""]

        if attrs[slug]:
            out += ["**속성**", "", "| 속성 | 보유율 | 구분 | 값 형태 | 고유값 | 예시 |", "|---|---:|---|---|---:|---|"]
            for name, a in sorted(attrs[slug].items(), key=lambda kv: -len(kv[1]["items"])):
                ratio = len(a["items"]) / max(count, 1)
                form = value_form(a["texts"], a["links"], len(a["texts"]))
                if a["multi_link"]:
                    form += f", 다중 링크 {a['multi_link']}"
                samples = [short(t) for t, _ in Counter(t for t in a["texts"] if t.strip()).most_common(SAMPLE_COUNT)]
                out.append(
                    f"| {md_cell(name)} | {ratio:.0%} | {coverage_class(ratio)} | {md_cell(form)} | "
                    f"{len(set(a['texts'])):,} | {md_cell(' / '.join(samples))} |"
                )
            out.append("")

        if tables[slug]:
            out += ["**표**", "", "| 표 | 보유율 | 구분 | 평균 행 | 헤더 구성 | 링크 대상(열→카테고리) |", "|---|---:|---|---:|---|---|"]
            for name, t in sorted(tables[slug].items(), key=lambda kv: -len(kv[1]["items"])):
                ratio = len(t["items"]) / max(count, 1)
                shapes = t["shapes"].most_common()
                header = ", ".join(shapes[0][0]) if shapes[0][0] else "(헤더 없음)"
                if len(shapes) > 1:
                    header += f" 외 {len(shapes) - 1}가지 구성"
                links = "; ".join(
                    f"{col}→{'/'.join(c for c, _ in cats.most_common(3))}" for col, cats in t["col_links"].items()
                )
                avg_rows = t["rows"] / max(sum(t["shapes"].values()), 1)
                out.append(
                    f"| {md_cell(name)} | {ratio:.0%} | {coverage_class(ratio)} | {avg_rows:.1f} | "
                    f"{md_cell(header)} | {md_cell(links) or '-'} |"
                )
            out.append("")

    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(f"{OUTPUT} 작성 완료 — 카테고리 {len(groups)}개")


if __name__ == "__main__":
    main()
