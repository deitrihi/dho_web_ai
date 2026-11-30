#!/usr/bin/env python3
"""
refined.search(refined_index.py가 만든 정제 검색 글자, 없으면 items_search — name/title/description/속성 통합 텍스트)를
OpenAI 임베딩 API로 벡터화해서 item_embeddings(pgvector)에 저장하는 스크립트.

chat의 시맨틱 검색(자연어로 비슷한 의미의 아이템 찾기)이 이 테이블을 조회한다. 키워드
검색(items_search, pg_trgm)과 역할이 다르므로 대체가 아니라 보완 — 정확한 이름을 모르거나
개념/느낌으로 찾을 때 시맨틱 검색이 유리하다.

기본은 증분 실행이다 — items_search의 텍스트를 기존 item_embeddings.embedded_text와
비교해서 새 항목/텍스트가 바뀐 항목만 재임베딩하고, items_search에서 사라진 항목은
item_embeddings에서도 지운다. webapp이 항목 저장 후 자동으로 돌리는 백그라운드
파이프라인(dho_webapp.run_pipeline_async)에 포함되어 있으므로, 저장할 때마다 전체
재생성을 하면 비용/시간이 감당 안 돼서 증분으로 바꿨다. 임베딩 모델을 바꾸는 등 의도적
전체 재생성이 필요하면 --full로 기존 방식(테이블 DROP 후 전부 재임베딩)을 쓴다.

사용법
------
    python build_embeddings.py          # 증분(기본)
    python build_embeddings.py --full   # 전체 재생성
    (DATABASE_URL, OPENAI_API_KEY 환경변수 필요)
"""
import argparse
import os
import time

import requests

from pg_conn import connect

OPENAI_API_BASE_URL = os.environ.get("OPENAI_API_BASE_URL", "https://api.openai.com/v1")
OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
EMBEDDING_MODEL = os.environ.get("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIMENSIONS = 1536  # text-embedding-3-small 기본 차원 — 모델을 바꾸면 스키마도 같이 바꿔야 함

BATCH_SIZE = 100  # 요청 1회당 아이템 수 (OpenAI 입력 배열 상한 2048보다 훨씬 보수적으로)
MAX_TEXT_CHARS = 6000  # 항목당 임베딩에 넣을 텍스트 상한(한글은 토큰/글자 비율이 높아 보수적으로 자름)
MAX_RETRIES = 3


def embed_batch(texts: list[str]) -> list[list[float]]:
    for attempt in range(1, MAX_RETRIES + 1):
        resp = requests.post(
            f"{OPENAI_API_BASE_URL}/embeddings",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            json={"model": EMBEDDING_MODEL, "input": texts},
            timeout=60,
        )
        if resp.status_code == 200:
            data = resp.json()["data"]
            return [d["embedding"] for d in data]
        if resp.status_code == 429 or resp.status_code >= 500:
            wait = 2**attempt
            print(f"[embeddings] {resp.status_code} 응답, {wait}초 대기 후 재시도 ({attempt}/{MAX_RETRIES})")
            time.sleep(wait)
            continue
        raise RuntimeError(f"OpenAI 임베딩 API 오류 {resp.status_code}: {resp.text[:500]}")
    raise RuntimeError(f"OpenAI 임베딩 API가 {MAX_RETRIES}회 재시도 후에도 실패")


def vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(repr(x) for x in vec) + "]"


def build(full: bool = False) -> None:
    conn = connect()

    if full:
        with conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS item_embeddings")
        conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS item_embeddings (
                category TEXT NOT NULL,
                item_id INTEGER NOT NULL,
                embedded_text TEXT NOT NULL,
                embedding vector({EMBEDDING_DIMENSIONS}) NOT NULL,
                PRIMARY KEY (category, item_id)
            );
            """
        )
        # 코사인 거리 기준 HNSW 인덱스 — OpenAI 임베딩은 코사인 유사도 기준으로 쓰는 게 표준
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_item_embeddings_hnsw "
            "ON item_embeddings USING hnsw (embedding vector_cosine_ops)"
        )
    conn.commit()

    with conn.cursor() as cur:
        # 정제 검색 글자(refined_index.py — 정제 데이터가 웹앱의 원본)가 있으면 그걸 임베딩한다(plan-wiki-refined.md)
        cur.execute("SELECT to_regclass('refined.search') IS NOT NULL")
        source = "refined.search" if cur.fetchone()[0] else "items_search"
        cur.execute(f"SELECT category, item_id, search_text FROM {source} ORDER BY category, item_id")
        rows = cur.fetchall()

    existing: dict[tuple[str, int], str] = {}
    if not full:
        with conn.cursor() as cur:
            cur.execute("SELECT category, item_id, embedded_text FROM item_embeddings")
            existing = {(category, item_id): text for category, item_id, text in cur.fetchall()}

    targets = []
    current_keys = set()
    for category, item_id, search_text in rows:
        text = (search_text or "")[:MAX_TEXT_CHARS]
        current_keys.add((category, item_id))
        if existing.get((category, item_id)) != text:
            targets.append((category, item_id, text))
    stale_keys = [key for key in existing if key not in current_keys]

    print(
        f"[embeddings] {source} {len(rows)}건 중 신규/변경 {len(targets)}건, "
        f"삭제 대상 {len(stale_keys)}건, 모델: {EMBEDDING_MODEL}"
        + (" (--full)" if full else "")
    )

    if stale_keys:
        del_cur = conn.cursor()
        del_cur.executemany(
            "DELETE FROM item_embeddings WHERE category = %s AND item_id = %s", stale_keys
        )
        del_cur.close()
        conn.commit()

    upsert_cur = conn.cursor()
    done = 0
    for i in range(0, len(targets), BATCH_SIZE):
        batch = targets[i : i + BATCH_SIZE]
        texts = [text for _, _, text in batch]
        vectors = embed_batch(texts)
        for (category, item_id, text), vec in zip(batch, vectors):
            upsert_cur.execute(
                "INSERT INTO item_embeddings (category, item_id, embedded_text, embedding) "
                "VALUES (%s, %s, %s, %s::vector) "
                "ON CONFLICT (category, item_id) DO UPDATE SET "
                "embedded_text = excluded.embedded_text, embedding = excluded.embedding",
                (category, item_id, text, vector_literal(vec)),
            )
        done += len(batch)
        print(f"[embeddings] {done}/{len(targets)}건 완료")
        conn.commit()
    upsert_cur.close()
    conn.close()
    print("[embeddings] 완료")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="아이템 임베딩 생성 (기본: 증분)")
    parser.add_argument("--full", action="store_true", help="테이블을 DROP하고 전체 재생성")
    args = parser.parse_args()
    build(full=args.full)
