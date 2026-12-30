#!/usr/bin/env python3
"""
PostgreSQL(구조화 데이터가 이관된 서빙 DB)에 담긴 데이터를 원본 사이트와 동일한 정보
구조로 보여주는 조회용 웹앱

범위: 카테고리 목록 -> 카테고리별 항목 목록 -> 항목 상세(속성 + 표) 3단 구조.
items_core/raw_attrs/raw_tables는 원본 페이지를 1:1로 그대로 옮겨온 것이라
(탭 뒤에 숨은 데이터까지 포함) 이 세 테이블만으로
원본과 동일한 정보를 보여줄 수 있다. 디자인은 원본 CSS를 따라하지 않고 간결하게 새로 작성.

사용법
------
    python dho_webapp.py                # http://localhost:5050 에서 실행 (DATABASE_URL 필요)
"""
import base64
import hashlib
import html as html_lib
import json
import os
import queue
import re
import secrets
import subprocess
import sys
import threading
from array import array
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from functools import lru_cache, wraps
from itertools import combinations, permutations
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit

import psycopg
from psycopg import sql as pgsql
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
from authlib.integrations.flask_client import OAuth
from flask import Blueprint, Flask, g, has_request_context, render_template, request, abort, url_for, redirect, make_response, send_from_directory, session
from markupsafe import Markup, escape
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

import completion
import field_map
import refined_db
import refined_edit
import refined_index
from quest_route import parse_route as parse_quest_route, place_index as quest_place_index
import ship_material_order
import ship_list_filter
import ssjoy_html
import job_list_filter
import list_filter
import wiki_comments
import wiki_refine
import goal_guide
from compare import (
    MATERIAL_STATS, apply_material, build_compare_sections, group_materials, parse_compare_keys,
    parse_material_choices, parse_number, ship_material_id,
)
from produce_cargo import collect_craft_steps, is_goods, simulate_cargo, split_by_caps

_NUMERIC_RE = re.compile(r"^-?[\d,]+$")


def _q(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


DATABASE_URL = os.environ["DATABASE_URL"]
PER_PAGE = 100

# sell_price_app 같은 자동화 도구의 인증용 고정 토큰. 미설정 시 토큰 요청은 항상 거부된다 —
# 기본값을 안 두고 배포 환경에서 명시적으로 넣어야만 켜지게 함.
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN")

# search_group_order: 검색 결과 카테고리를 묶는 대분류(모험/아이템/선박/...) 표시 순서를
# 사용자가 /settings에서 커스터마이징한 값만 담는 테이블. category_localization(원본 사이트
# JS 번들에서 옮겨온 "사실 데이터" 레이어, migrate_to_postgres.py가 1회성으로 이관)과 분리해서
# 사용자 설정이 크롤링 데이터 갱신에 영향받지 않게 한다. 크롤링 파이프라인
# (run_pipeline_async)과 무관한 앱 설정값이라 재생성 스크립트에도 안 넣는다.
with psycopg.connect(DATABASE_URL, autocommit=True) as _init_conn:
    # gunicorn 워커 여러 개가 동시에 기동하면서 아래 DDL을 같이 돌리면, CREATE TABLE IF NOT
    # EXISTS라도 SERIAL 시퀀스 생성이 겹쳐 UniqueViolation으로 워커가 죽는다(2026-11-08 NAS
    # 배포 때 users 테이블에서 실제 발생). 세션 advisory lock으로 한 워커씩 돌게 한다 —
    # 커넥션이 닫히면 자동으로 풀린다. 키는 PIPELINE_LOCK_KEY(0x44484F31)와 다른 임의 상수.
    _init_conn.execute("SELECT pg_advisory_lock(%s)", (0x44484F30,))
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS search_group_order "
        "(group_title TEXT PRIMARY KEY, sort_order INTEGER NOT NULL)"
    )
    # 대분류 안 소분류(카테고리) 순서 오버레이. 카테고리가 속한 대분류는 category_localization
    # 조인으로 알아내므로 여기엔 중복 저장하지 않는다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS search_category_order "
        "(category TEXT PRIMARY KEY, sort_order INTEGER NOT NULL)"
    )
    # items_core는 migrate_to_postgres.py가 원본 크롤링 데이터로 관리하는 "원본성" 테이블이라
    # 거기 DDL에는 안 넣고, webapp이 항목을 등록/수정할 때만 채우는 앱 전용 컬럼이라 여기서
    # 기동 시점에 idempotent하게 추가한다(재크롤링으로 items_core가 통째로 재생성돼도 다음
    # webapp 기동 때 다시 붙는다). 목록 기본 정렬(최근 등록/수정순)에 쓴다.
    _init_conn.execute("ALTER TABLE items_core ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ")
    # 크롤링 원본을 직접 고친(?raw=1) 시각. 정제 데이터가 옛 값인지는 이 시각으로만 본다 — 정제 수정은 바로 반영된다.
    _init_conn.execute("ALTER TABLE items_core ADD COLUMN IF NOT EXISTS raw_updated_at TIMESTAMPTZ")
    # /settings에서 바꾸는 단일 값 설정(예: 생산 동선 정박 페널티). 위 정렬 테이블과 같은 이유로 앱 전용.
    _init_conn.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    # Google 로그인 사용자. google_sub(Google 계정 고유 ID)로 식별하고, 이메일은 로그인할
    # 때마다 갱신한다(허용 이메일 판정은 이 값으로).
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "id SERIAL PRIMARY KEY, google_sub TEXT UNIQUE NOT NULL, email TEXT NOT NULL, name TEXT, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now(), last_login_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    # 로그인 사용자별 설정. 위 전역 설정(search_*_order, app_settings)은 비로그인·설정 안 한
    # 사용자의 기본값으로 남는다. 키: search_group_order(JSON 목록),
    # search_category_order:<대분류>(JSON 목록), produce_stop_penalty, produce_start, produce_end.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS user_settings ("
        "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, key TEXT NOT NULL, "
        "value TEXT NOT NULL, PRIMARY KEY (user_id, key))"
    )
    # 로그인 사용자의 작업 중 목록(브라우저 localStorage의 dho-compare/dho-produce)을 계정에도 둔다.
    # client_ts는 브라우저가 목록을 바꾼 시각(ms) — 서버 값과 브라우저 값 중 최신 쪽을 고르는 기준.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS user_client_state ("
        "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, key TEXT NOT NULL, "
        "value JSONB NOT NULL, client_ts BIGINT NOT NULL, PRIMARY KEY (user_id, key))"
    )
    # 저장 목록 — 생산 담기/레시피 생산/비교 계산 결과를 여러 건 저장한다. 다시 계산할 때마다
    # saved_versions에 버전이 쌓이고, 각 버전은 입력(path+query)과 그때 그린 결과 블록 HTML을 가진다.
    # route_done은 생산 동선 정류지 체크([{route, done}], static/route_check.js와 같은 구조).
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS saved_results ("
        "id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
        "kind TEXT NOT NULL, title TEXT NOT NULL, route_done JSONB NOT NULL DEFAULT '[]', "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS saved_versions ("
        "id SERIAL PRIMARY KEY, saved_id INTEGER NOT NULL REFERENCES saved_results(id) ON DELETE CASCADE, "
        "path TEXT NOT NULL, query TEXT NOT NULL, page_title TEXT NOT NULL, snapshot_html TEXT NOT NULL, "
        "computed_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    # 결과 공유 링크(plan-share-link.md) — 공유한 순간의 비교·생산 결과 스냅샷. 계정에 묶이지 않고
    # /public/s/<token>으로 누구나 본다. 같은 결과(html_hash)는 한 건만 둔다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS shared_results ("
        "token TEXT PRIMARY KEY, kind TEXT NOT NULL, path TEXT NOT NULL, query TEXT NOT NULL, "
        "title TEXT NOT NULL, snapshot_html TEXT NOT NULL, html_hash TEXT NOT NULL UNIQUE, "
        "created_by INTEGER REFERENCES users(id) ON DELETE SET NULL, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute("CREATE INDEX IF NOT EXISTS shared_results_created_at ON shared_results (created_at)")
    # 저장 결과를 그대로 공유하면 그 버전을 계산한 시각. NULL이면 공유할 때 계산한 것(created_at).
    _init_conn.execute("ALTER TABLE shared_results ADD COLUMN IF NOT EXISTS computed_at TIMESTAMPTZ")
    # 항목 페이지 댓글 — 원본은 여기(작성자 = webapp 계정, 본인만 수정/삭제), 위키 문서엔 봇이 사본을
    # 올린다(plan-webapp-comments.md, wiki_comments.sync_comment). wiki_synced=false면 사본이 아직 지금
    # 내용과 다르고, deleted_at이 있으면 사용자는 지웠고 위키 사본 삭제를 기다리는 중이다.
    # render_html은 위키 사본의 render(Wiki.js가 DOMPurify로 정리한 HTML).
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS item_comments ("
        "id SERIAL PRIMARY KEY, category TEXT NOT NULL, item_id INTEGER NOT NULL, "
        "user_id INTEGER NOT NULL REFERENCES users(id), content TEXT NOT NULL, render_html TEXT, "
        "wiki_comment_id INTEGER UNIQUE, wiki_synced BOOLEAN NOT NULL DEFAULT false, "
        "deleted_at TIMESTAMPTZ, sync_attempted_at TIMESTAMPTZ, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute("CREATE INDEX IF NOT EXISTS item_comments_item_idx ON item_comments (category, item_id, created_at)")
    _init_conn.execute("CREATE INDEX IF NOT EXISTS saved_results_user_idx ON saved_results (user_id, updated_at DESC)")
    _init_conn.execute("CREATE INDEX IF NOT EXISTS saved_versions_saved_idx ON saved_versions (saved_id, id)")
    # 설정 > 계정 관리(plan-game-accounts.md) — 로그인 사용자의 게임 계정과 그 계정의 캐릭터.
    # 서버는 고정 3개라 GAME_SERVERS 상수로 두고, 국가는 items_core(재크롤링 때 다시 만들어짐)에
    # FK를 걸지 않고 이름 텍스트로 저장한다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS game_accounts ("
        "id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
        "name TEXT NOT NULL, email TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS game_characters ("
        "id SERIAL PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES game_accounts(id) ON DELETE CASCADE, "
        "server TEXT NOT NULL, name TEXT NOT NULL, nation TEXT NOT NULL, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute("CREATE INDEX IF NOT EXISTS game_accounts_user_idx ON game_accounts (user_id, id)")
    _init_conn.execute("CREATE INDEX IF NOT EXISTS game_characters_account_idx ON game_characters (account_id, id)")
    # 캐릭터별 완료 체크(plan-character-completion.md) — 직접 체크한 항목만 둔다. 연결 완료(퀘스트 → 발견물 등)는
    # 볼 때 completion.py로 계산한다. 항목은 items_core item_id(재크롤링에도 유지)라 FK를 걸지 않는다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS character_completions ("
        "character_id INTEGER NOT NULL REFERENCES game_characters(id) ON DELETE CASCADE, "
        "category TEXT NOT NULL, item_id INTEGER NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), "
        "PRIMARY KEY (character_id, category, item_id))"
    )
    # 교역품 100% 시세 매각 단가(plan-sell-price.md) — sell_price_app이 매각 화면 OCR 결과를 API로 넣는다.
    # 항구·교역품은 items_core item_id(재크롤링에도 유지), 문화권은 저장 시점 항구의 문화권. 같은 항구·품목은 최신 관측으로 덮어쓴다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS trade_sell_prices ("
        "city_id INTEGER NOT NULL, culture_id INTEGER, goods_id INTEGER NOT NULL, base_price INTEGER NOT NULL, "
        "observed_price INTEGER NOT NULL, observed_percent INTEGER NOT NULL, updated_by TEXT, "
        "updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (city_id, goods_id))"
    )
    _init_conn.execute("CREATE INDEX IF NOT EXISTS trade_sell_prices_culture_idx ON trade_sell_prices (culture_id, goods_id)")
    # 해역조사 편집의 화면 캡처 좌표 읽기용 글자 샘플(sea_survey_capture.js) — 원본 해상도 글자 모양 → 글자('0'~'9', '(', ')').
    # 사용자가 적용한 좌표로 라벨을 붙여 쌓고, 같은 모양은 마지막 확인 값으로 덮어쓴다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS sea_survey_glyphs ("
        "shape TEXT PRIMARY KEY, ch TEXT NOT NULL, updated_by TEXT, updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    # 외부 개발자용 JSON API 키(plan-public-api.md). 원문 키는 발급 때 한 번만 보여주고 sha256 해시만 둔다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS api_keys ("
        "id SERIAL PRIMARY KEY, name TEXT NOT NULL, key_hash TEXT NOT NULL UNIQUE, key_prefix TEXT NOT NULL, "
        "created_by INTEGER REFERENCES users(id) ON DELETE SET NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), "
        "last_used_at TIMESTAMPTZ, revoked_at TIMESTAMPTZ)"
    )
    # 키 쓰임새(plan-chat-conversations.md) — api: /api/v1, chat: 음성 비서처럼 브라우저 밖에서 chat.ai를 부르는 키.
    # chat 키는 발급한 사용자(created_by)가 대화 주인이다.
    _init_conn.execute("ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS scope TEXT NOT NULL DEFAULT 'api'")
    # 선박 빌드 저장(plan-ship-build-save.md) — data는 화면 입력 상태(JSON), 계산 결과는 열 때 다시 계산한다.
    # is_public이면 공개 사이트에서 누구나 보고 복사할 수 있다. ship_id는 items_core item_id(재크롤링에도 유지).
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS ship_builds ("
        "id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
        "name TEXT NOT NULL, ship_id INTEGER NOT NULL, data JSONB NOT NULL, is_public BOOLEAN NOT NULL DEFAULT false, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute("CREATE INDEX IF NOT EXISTS ship_builds_user_idx ON ship_builds (user_id, updated_at DESC)")
    _init_conn.execute("CREATE INDEX IF NOT EXISTS ship_builds_public_idx ON ship_builds (updated_at DESC) WHERE is_public")
    # 할 일 계획(plan-todo-plan.md) — data는 입력(목표·선택·직접 쓴 단계·순서·완료), 단계는 열 때 다시 계산한다.
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS progress_plans ("
        "id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
        "title TEXT NOT NULL, data JSONB NOT NULL, is_public BOOLEAN NOT NULL DEFAULT false, "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute("CREATE INDEX IF NOT EXISTS progress_plans_user_idx ON progress_plans (user_id, updated_at DESC)")
    _init_conn.execute("CREATE INDEX IF NOT EXISTS progress_plans_public_idx ON progress_plans (updated_at DESC) WHERE is_public")
    # 오늘의 할일(plan-today-todo.md) — 날짜마다 타이틀 한 줄. links는 그 아래 할일
    # [{"text": 글자} 또는 {"key": "quest:1"}, "done": 완료](처음 배포본은 키 글자만 있는 목록이었다)
    _init_conn.execute(
        "CREATE TABLE IF NOT EXISTS today_todos ("
        "id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, "
        "day DATE NOT NULL, title TEXT NOT NULL, done BOOLEAN NOT NULL DEFAULT false, links JSONB NOT NULL DEFAULT '[]', "
        "created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    _init_conn.execute("CREATE INDEX IF NOT EXISTS today_todos_user_idx ON today_todos (user_id, day)")
    _init_conn.execute("ALTER TABLE today_todos ADD COLUMN IF NOT EXISTS position INTEGER NOT NULL DEFAULT 0")  # 그날 안에서의 순서

# chat/ 챗봇의 실제 접속 주소. 외부에서는 도메인 443 하나로만 들어오고, nginx가 그 안에서
# "/"는 webapp:5050으로, "/chat"은 chat:3000으로 나눠서 프록시해준다 — 즉 브라우저 입장에서
# webapp과 chat은 이미 같은 origin(도메인+443)에 있으므로, 기본값은 상대경로 "/chat"이면
# nginx가 알아서 chat 컨테이너로 넘겨준다(포트를 브라우저가 알 필요 없음).
# nginx 없이 webapp을 직접 접속해서 테스트할 때만(로컬 python dho_webapp.py, 또는 NAS를
# IP:5050으로 직접 접속) 상대경로가 webapp 자신의 포트로 풀려버려 안 통하므로, 그럴 때만
# DHO_CHAT_URL=http://<host>:3000/chat 처럼 절대경로로 오버라이드해서 확인한다.
CHAT_URL = os.environ.get("DHO_CHAT_URL", "/chat")

# Wiki.js 문서 안에서 `[표시텍스트](/link/이름)` 형태로 쓰면 실제 카테고리/item_id 경로를
# 몰라도 이름만으로 링크를 걸 수 있게 해주는 리졸버(/link/<name>)가 리다이렉트할 때 쓰는
# Wiki.js 주소. wikijs는 chat과 달리 별도 포트(3001)로 떠 있어 상대경로로 못 묶으므로
# CHAT_URL과 달리 절대 URL이 필수.
WIKIJS_PUBLIC_URL = os.environ.get("WIKIJS_PUBLIC_URL", "http://localhost:3001")
# /wiki/refine이 브라우저가 보낸 Wiki.js JWT를 확인할 때 쓰는 내부 주소(컨테이너 안에선
# docker-compose가 http://wikijs:3000으로 오버라이드). CORS 허용 origin은 WIKIJS_PUBLIC_URL.
WIKIJS_URL = os.environ.get("WIKIJS_URL", "http://localhost:3001")
# /wiki/refine(AI 다듬기)을 쓸 수 있는 Wiki.js 그룹 이름(쉼표 구분). Google 자가 가입자는 읽기 전용
# 그룹에 들어가므로 여기 없는 한 못 쓴다.
WIKI_EDITOR_GROUPS = {g.strip() for g in os.environ.get("WIKI_EDITOR_GROUPS", "Administrators,편집자").split(",") if g.strip()}
# 항목 페이지 댓글 — webapp DB(item_comments)가 원본이고, 봇 계정이 위키 문서에 사본을 올린다
# (plan-webapp-comments.md). 봇 계정은 setup_wiki_comment_bot.py로 만든다.
WIKI_DATABASE_URL = os.environ.get("WIKI_DATABASE_URL")
wiki_comment_bot = wiki_comments.BotClient(
    WIKIJS_URL, os.environ.get("WIKI_COMMENT_BOT_EMAIL"), os.environ.get("WIKI_COMMENT_BOT_PASS")
)
wiki_comment_db = wiki_comments.WikiDb(WIKI_DATABASE_URL)
COMMENT_RETRY_SECONDS = 30  # Wiki.js 댓글 minDelay(봇 계정 연속 작성 제한)와 같게
DEEPSEEK_API_BASE_URL = os.environ.get("DEEPSEEK_API_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-flash")

# 외부 공개 페이지(/public, plan-public-page.md)에서 같은 기능의 /public 주소로 바꿔 줄 엔드포인트.
# item_detail·category_list는 레시피만 공개한다.
PUBLIC_MIRRORED = {
    "index", "compare_page", "compare_search", "produce_cart", "recipe_produce", "transmutation_produce", "category_list", "item_detail", "quest_combo",
    "goal_guide_page", "goal_route_page",
    "me_state", "saved_list", "saved_create", "saved_view", "saved_add_version", "saved_recompute",
    "saved_rename", "saved_delete", "saved_route_done",
    "ship_build", "ship_build_new", "ship_build_view", "ship_build_save", "ship_build_copy", "ship_build_delete",
    "ship_build_favorites", "rate_calc_bases",
    "plan_list", "plan_new", "plan_view", "plan_save", "plan_copy", "plan_delete", "plan_compute", "plan_route_page", "plan_search", "plan_record_save",
    "today_page", "today_search", "today_add", "today_order", "today_update", "today_postpone", "today_delete",
}


def public_mode() -> bool:
    """지금 요청이 외부 공개 페이지(Blueprint public)인지."""
    return has_request_context() and request.blueprint == "public" and not g.get("full_links")


class DhoFlask(Flask):
    def url_for(self, endpoint, *args, **values):
        """공개 화면 안에서는 링크가 /public 안에 머물도록 대응하는 public.* 주소를 만든다.
        Jinja의 url_for와 flask.url_for가 모두 여기를 거친다."""
        if public_mode() and endpoint in PUBLIC_MIRRORED and (
            endpoint not in ("item_detail", "category_list") or values.get("category") == "recipe"
        ):
            endpoint = "public." + endpoint
            if endpoint in ("public.item_detail", "public.category_list"):
                values.pop("category")  # 공개 라우트는 category="recipe" 고정
        return super().url_for(endpoint, *args, **values)


app = DhoFlask(__name__)
# {% %} 블록 태그 주변 개행/들여쓰기를 렌더링 결과에 안 남기게 함. 안 그러면 표 셀/속성값에
# white-space:pre-wrap을 쓸 때(원본 텍스트의 의도된 줄바꿈을 보존하려고) 템플릿 자체의
# 들여쓰기 공백까지 같이 렌더링되어 버린다(예: .links가 <td>의 pre-wrap을 물려받아 링크마다
# 줄바꿈되던 문제, .row-value에 pre-wrap 추가 후 속성 행마다 빈 줄이 생기던 문제).
app.jinja_env.trim_blocks = True
app.jinja_env.lstrip_blocks = True

# Google 로그인. nginx(https) 뒤에서 돌기 때문에 ProxyFix로 X-Forwarded-Proto/Host를 믿어야
# url_for(_external=True)가 https 콜백 주소를 만든다(Google은 등록된 URI와 정확히 같아야 받음).
# 세션 쿠키는 Secure라 http로는 localhost에서만 로그인된다(LAN IP 직접 접속은 열람만).
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
app.secret_key = os.environ.get("SECRET_KEY")
app.config.update(
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
# 항목 편집·등록과 chat을 쓸 수 있는 이메일(쉼표 구분). 로그인 자체는 누구나 된다.
ALLOWED_EMAILS = {e.strip().lower() for e in os.environ.get("ALLOWED_EMAILS", "").split(",") if e.strip()}
LOGIN_ENABLED = bool(GOOGLE_CLIENT_ID and app.secret_key)
# Google Analytics 4 측정 ID. 외부 공개 페이지(/public)에만 붙인다 — 비우면 붙이지 않는다.
GA_MEASUREMENT_ID = os.environ.get("GA_MEASUREMENT_ID", "").strip() or None
oauth = OAuth(app)
if LOGIN_ENABLED:
    oauth.register(
        "google",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )


def item_link(category: str, item_id: int, label) -> Markup:
    """항목 상세 링크. 공개 화면에서는 레시피만 링크하고 나머지는 글자만 보인다."""
    if public_mode() and category != "recipe":
        return escape(label)
    return Markup("<a href=\"{}\">{}</a>").format(url_for("item_detail", category=category, item_id=item_id), label)


app.jinja_env.globals["item_anchor"] = item_link
app.jinja_env.globals["field_map"] = field_map.field_map
app.jinja_env.globals["public_mode"] = public_mode  # import한 매크로(_produce_macros.html)는 템플릿 컨텍스트를 못 본다


def render_text_with_links(text: str | None, links: list[dict]) -> Markup:
    """text 안에서 링크에 해당하는 부분을 실제 <a> 태그로 치환해서 렌더링한다.
    text는 셀 전체를 get_text()한 결과라 링크의 표시 텍스트를 이미 포함하고 있는데,
    거기에 text와 links를 나란히 렌더링하면 같은 내용이 줄만 바뀌어 중복 표시된다."""
    text = text or ""
    pieces: list[Markup] = []
    unmatched: list[dict] = []
    pos = 0
    for link in links or []:
        label = link.get("text") or ""
        if not label:
            continue
        idx = text.find(label, pos)
        if idx == -1:
            unmatched.append(link)
            continue
        if idx > pos:
            pieces.append(escape(text[pos:idx]))
        pieces.append(item_link(link["category"], link["item_id"], label))
        pos = idx + len(label)
    if pos < len(text):
        pieces.append(escape(text[pos:]))
    result = Markup("").join(pieces)
    for link in unmatched:  # 본문에서 못 찾은 링크(공백 차이 등, 드묾)는 잃지 않게 뒤에 붙임
        result += Markup(" ") + item_link(link["category"], link["item_id"], link.get("text") or "")
    return result


app.jinja_env.filters["with_links"] = render_text_with_links

IMAGE_MD_RE = re.compile(r"!\[([^\]\n]*)\]\((\S+?)\)")


def render_text_with_images(text) -> Markup:
    """글자를 이스케이프하되 수정 화면에서 붙여넣은 이미지 Markdown(위키 에셋 주소)만 <img>로
    (plan-edit-paste-image.md). 다른 주소는 외부 이미지라 글자 그대로 둔다."""
    text = "" if text is None else str(text)
    prefix = WIKIJS_PUBLIC_URL.rstrip("/") + "/"
    pieces, pos = [], 0
    for m in IMAGE_MD_RE.finditer(text):
        if not m.group(2).startswith(prefix):
            continue
        pieces.append(escape(text[pos:m.start()]))
        pieces.append(Markup('<img src="{}" alt="{}" loading="lazy" class="img-fluid rounded d-block my-1">').format(
            m.group(2), m.group(1)))
        pos = m.end()
    pieces.append(escape(text[pos:]))
    return Markup("").join(pieces)


app.jinja_env.filters["with_images"] = render_text_with_images


@app.url_defaults
def static_version(endpoint: str, values: dict) -> None:
    """정적 파일 주소에 ?v=<수정 시각>을 붙인다. 정적 파일은 4시간 캐시되므로(Cloudflare 경유)
    배포 직후에도 브라우저가 옛 JS/CSS를 쓰지 않게 하려고."""
    if endpoint == "static" and "filename" in values and "v" not in values:
        path = os.path.join(app.static_folder, values["filename"])
        if os.path.isfile(path):
            values["v"] = int(os.path.getmtime(path))

_KST = timezone(timedelta(hours=9))  # 한국은 서머타임이 없어 고정 오프셋으로 충분(zoneinfo는 Windows에 tzdata가 없음)


def format_kst(dt: datetime) -> str:
    return dt.astimezone(_KST).strftime("%Y-%m-%d %H:%M")


app.jinja_env.filters["kst"] = format_kst


def get_db() -> psycopg.Connection:
    if "db" not in g:
        g.db = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def get_write_db() -> psycopg.Connection:
    """조회용 get_db()와 별개로, 쓰기가 필요한 요청(새 항목/수정)에서만 연다.
    next_item_id()가 결과를 위치 인덱스(row[0])로 읽으므로 dict_row를 안 쓴다."""
    return psycopg.connect(DATABASE_URL)


# item_backlinks/item_acquisition_*/item_transmutation_*/item_detail_list/카테고리 전용
# 테이블(cannon 등 211개)은 전부 raw_attrs/raw_tables에서 파생되는 데이터라, webapp이 그
# 두 테이블에 쓸 때(_save_item)마다 다시 만들어주지 않으면 chat이 webapp에서 추가/수정한
# 항목을 못 본다. 순서: backlinks/acquisition(공유 관계 테이블) -> 카테고리 전용 테이블
# -> 검색 인덱스 -> 임베딩(증분) -> Wiki.js 문서/청크.
PROJECT_ROOT = Path(__file__).parent

# 백그라운드 파이프라인 전체를 직렬화하는 Postgres advisory lock 키(임의 상수). gunicorn이
# 워커 여러 개(프로세스)로 뜨므로 in-process 락(threading.Lock)만으론 워커 간 레이스를
# 못 막는다 — 저장 요청이 겹치면 items_search/item_embeddings 등 공유 파생 테이블을 두
# 파이프라인이 동시에 건드릴 수 있어, 한 번에 하나씩만 돌게 강제한다.
PIPELINE_LOCK_KEY = 0x44484F31

# 저장 요청마다 스레드를 새로 만들어 즉시 advisory lock을 기다리게 했더니(이전 구현),
# 저장이 짧은 시간에 몰릴 때(예: 백필 배치) 대기 중인 스레드마다 Postgres 커넥션을
# 하나씩 붙든 채 쌓여서 max_connections를 넘겨 사이트 전체가 500 에러를 내는 사고가
# 실제로 났다(2026-08-20, 배치 백필 중 확인). 이제는 카테고리만 큐에 넣고
# (커넥션 소비 없음) 프로세스당 전용 워커 스레드 하나만 실제로 커넥션을 열어 순서대로
# 처리한다 — 동시에 대기하는 커넥션이 최대 gunicorn 워커 수(현재 2)로 묶인다.
_pipeline_queue: "queue.Queue[tuple[str, bool]]" = queue.Queue()
_pipeline_worker_lock = threading.Lock()
_pipeline_worker_started = False


def _pipeline_worker() -> None:
    while True:
        category, full = _pipeline_queue.get()
        lock_conn = None
        try:
            lock_conn = psycopg.connect(DATABASE_URL, autocommit=True)
            lock_conn.execute("SELECT pg_advisory_lock(%s)", (PIPELINE_LOCK_KEY,)).fetchone()
            steps: list[tuple[str, list[str] | None, int]] = [
                ("build_backlinks.py", None, 120),
                ("build_acquisition.py", None, 120),
                ("materialize_generic.py", None, 120),
                ("materialize_cannon.py", None, 120),
                ("materialize_recipe.py", None, 120),
                ("materialize_consumable.py", None, 120),
                ("materialize_tarotcard.py", None, 120),
                ("build_search_index.py", None, 120),
            ]
            # 정제 데이터(웹앱 화면의 원본) = 크롤링 원본에서 만든 값 + 사용자 수정 덮어쓰기 — 원본이 바뀌면 다시 만든다
            # (plan-refined-source.md). 정제 스크립트가 없는 배포본(NAS 이미지)에서는 건너뛴다.
            if (PROJECT_ROOT / "build_refined_all.py").exists():
                steps.append(("build_refined_all.py", None, 600))
            if full:
                # 임베딩/Wiki.js는 카테고리 전체 스캔(build_wikijs_pages)이나 위키 페이지
                # 전체 해시 비교(build_wiki_chunks)가 들어가서 훨씬 느리다 — 필요 없는
                # 저장에서는 full=False로 건너뛴다.
                steps += [
                    ("build_embeddings.py", None, 600),
                    ("build_wikijs_pages.py", ["--categories", category], 600),
                    ("build_wiki_chunks.py", None, 600),
                ]
            for script, args, timeout in steps:
                err = _run_pipeline_step(script, args, timeout)
                if err:
                    app.logger.error("백그라운드 파이프라인 실패: %s", err)
        except Exception:
            app.logger.exception("백그라운드 파이프라인 워커 오류")
        finally:
            if lock_conn is not None:
                try:
                    lock_conn.execute("SELECT pg_advisory_unlock(%s)", (PIPELINE_LOCK_KEY,)).fetchone()
                except Exception:
                    pass
                lock_conn.close()
            _pipeline_queue.task_done()


def _run_pipeline_step(script: str, args: list[str] | None = None, timeout: int = 120) -> str | None:
    # PYTHONUTF8=1: 자식 스크립트의 한글 print() 출력이 콘솔 코드페이지(Windows에서는 cp949 등)
    # 대신 항상 UTF-8로 나가게 강제 — 안 하면 부모가 UTF-8로 디코드할 때 깨진 바이트로
    # UnicodeDecodeError가 남(플랫폼별 로케일에 따라 달라지는 문제라 명시적으로 고정해야 함).
    # DATABASE_URL은 이미 os.environ에 있으므로 별도로 주입할 필요 없다.
    env = {**os.environ, "PYTHONUTF8": "1"}
    try:
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / script), *(args or [])],
            cwd=PROJECT_ROOT,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"{script}: {timeout}초 초과로 중단됨"
    if result.returncode != 0:
        return f"{script}: {result.stderr.strip()[-500:]}"
    return None


def run_pipeline_async(category: str, full: bool = True) -> None:
    """items_core/raw_attrs/raw_tables 저장은 이미 끝난 뒤 호출된다 — 카테고리를 큐에
    넣고 바로 리턴하므로 HTTP 응답을 막지 않는다(커넥션도 안 연다). 실제 파이프라인
    실행(파생 테이블 8종 + full=True면 임베딩(증분)/Wiki.js 문서/청크까지)은 위
    `_pipeline_worker` 전용 스레드가 순서대로 처리한다. 실패해도 원본 저장은 이미
    끝났으니 롤백하지 않고 app.logger.error로만 남긴다(HTTP 응답에 실어 보낼 수 없어서)."""
    global _pipeline_worker_started
    with _pipeline_worker_lock:
        if not _pipeline_worker_started:
            threading.Thread(target=_pipeline_worker, daemon=True).start()
            _pipeline_worker_started = True
    _pipeline_queue.put((category, full))


NEW_ITEM_ID_BASE = 900_000_000  # 나중에 원본 사이트를 재크롤링해도 item_id가 안 겹치도록
# 사용자가 직접 추가한 항목은 이 범위부터 순번을 매긴다 (원본 item_id는 대체로 수백만 이하)


def next_item_id(db: psycopg.Connection, category: str) -> int:
    row = db.execute(
        "SELECT MAX(item_id) FROM items_core WHERE category = %s AND item_id >= %s",
        (category, NEW_ITEM_ID_BASE),
    ).fetchone()
    return (row[0] or NEW_ITEM_ID_BASE - 1) + 1


def _parse_attrs_form(form) -> list[dict]:
    labels = form.getlist("attr_label")
    texts = form.getlist("attr_text")
    attrs = []
    for i, (label, text) in enumerate(zip(labels, texts)):
        label = label.strip()
        if not label:
            continue
        attrs.append({"label": label, "text": text.strip(), "position": i})
    return attrs


def _parse_tables_form(form) -> list[dict]:
    """표 입력은 탭으로 구분된 텍스트(엑셀에서 복붙 가능)를 받아서 첫 줄을 헤더로 파싱한다."""
    labels = form.getlist("table_label")
    grids = form.getlist("table_grid")
    tables = []
    position_base = 1000  # 속성(0..N) 뒤에 표가 오도록 큰 값에서 시작
    for i, (label, grid) in enumerate(zip(labels, grids)):
        label = label.strip()
        lines = [ln for ln in grid.splitlines() if ln.strip() != ""]
        if not label or not lines:
            continue
        headers = [c.strip() for c in lines[0].split("\t")]
        rows = []
        for ln in lines[1:]:
            cells = [c.strip() for c in ln.split("\t")]
            cells += [""] * (len(headers) - len(cells))
            rows.append([{"text": c, "links": [], "images": []} for c in cells[: len(headers)]])
        tables.append({"label": label, "headers": headers, "rows": rows, "position": position_base + i})
    return tables


def _save_item(
    db: psycopg.Connection,
    category: str,
    item_id: int,
    name: str,
    title: str,
    description: str | None,
    attrs: list[dict],
    tables: list[dict],
) -> None:
    db.execute(
        "INSERT INTO items_core (category, item_id, name, title, description, url, updated_at, raw_updated_at) "
        "VALUES (%s, %s, %s, %s, %s, NULL, NOW(), NOW()) "
        "ON CONFLICT (category, item_id) DO UPDATE SET "
        "name=excluded.name, title=excluded.title, description=excluded.description, "
        "updated_at=excluded.updated_at, raw_updated_at=excluded.raw_updated_at",
        (category, item_id, name, title, description),
    )
    _write_raw(db, category, item_id, attrs, tables)
    db.commit()


def _write_raw(db: psycopg.Connection, category: str, item_id: int, attrs: list[dict], tables: list[dict]) -> None:
    """항목의 원본 속성·표를 통째로 바꾼다. 커밋은 호출하는 쪽에서."""
    db.execute("DELETE FROM raw_attrs WHERE category = %s AND item_id = %s", (category, item_id))
    db.execute("DELETE FROM raw_tables WHERE category = %s AND item_id = %s", (category, item_id))
    for attr in attrs:
        db.execute(
            "INSERT INTO raw_attrs (category, item_id, label, text, links_json, images_json, position) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                category,
                item_id,
                attr["label"],
                attr["text"],
                json.dumps(attr.get("links", []), ensure_ascii=False),
                json.dumps(attr.get("images", []), ensure_ascii=False),
                attr["position"],
            ),
        )
    for table in tables:
        db.execute(
            "INSERT INTO raw_tables (category, item_id, label, headers_json, rows_json, position) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                category,
                item_id,
                table["label"],
                json.dumps(table["headers"], ensure_ascii=False),
                json.dumps(table["rows"], ensure_ascii=False),
                table["position"],
            ),
        )


def get_category_label(db: psycopg.Connection, slug: str) -> str:
    row = db.execute(
        "SELECT label_ko FROM category_localization WHERE slug = %s", (slug,)
    ).fetchone()
    return row["label_ko"] if row else slug


def get_group_title(db: psycopg.Connection, slug: str) -> str | None:
    row = db.execute(
        "SELECT group_title_ko FROM category_localization WHERE slug = %s", (slug,)
    ).fetchone()
    return row["group_title_ko"] if row else None


def get_nav_groups(db: psycopg.Connection) -> list[dict]:
    rows = db.execute(
        """
        SELECT ic.category AS slug, COUNT(*) AS cnt,
               cl.label_ko, cl.group_title_ko, cl.group_order, cl.order_in_group
        FROM items_core ic
        LEFT JOIN category_localization cl ON cl.slug = ic.category
        GROUP BY ic.category, cl.label_ko, cl.group_title_ko, cl.group_order, cl.order_in_group
        ORDER BY COALESCE(cl.group_order, 999), COALESCE(cl.order_in_group, 999), ic.category
        """
    ).fetchall()

    groups: list[dict] = []
    groups_by_title: dict[str, dict] = {}
    for r in rows:
        title = r["group_title_ko"] or "기타"
        if title not in groups_by_title:
            g_entry = {"title": title, "categories": []}
            groups_by_title[title] = g_entry
            groups.append(g_entry)
        groups_by_title[title]["categories"].append(
            {"slug": r["slug"], "label": r["label_ko"] or r["slug"], "cnt": r["cnt"]}
        )
    return groups


@app.context_processor
def inject_nav_groups():
    return {"nav_groups": get_nav_groups(get_db())}


def current_user() -> dict | None:
    """세션의 로그인 사용자(id, email, name). 비로그인이면 None."""
    if "user" not in g:
        uid = session.get("user_id")
        g.user = (
            get_db().execute("SELECT id, email, name FROM users WHERE id = %s", (uid,)).fetchone()
            if uid else None
        )
    return g.user


def is_allowed(user: dict | None) -> bool:
    """허용 이메일(ALLOWED_EMAILS) 사용자인지 — 항목 편집·등록과 chat 접근 권한."""
    return user is not None and user["email"].lower() in ALLOWED_EMAILS


def _has_admin_token() -> bool:
    return bool(ADMIN_TOKEN) and request.headers.get("Authorization", "") == f"Bearer {ADMIN_TOKEN}"


def allowed_required(view):
    """허용 이메일 사용자만 통과. ADMIN_TOKEN을 보낸 요청도 통과.
    비로그인 GET은 로그인으로 보내고, 그 외(POST, 비허용 계정)는 403."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if _has_admin_token() or is_allowed(current_user()):
            return view(*args, **kwargs)
        if current_user() is None and request.method == "GET" and LOGIN_ENABLED:
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        abort(403)
    return wrapper


# /public 밖에서 허용 계정이 아니어도 열리는 엔드포인트(plan-public-page.md).
GATE_EXEMPT = {
    "static", "login", "auth_callback", "logout",
    "field_map_image", "field_map_svg",  # 필드 지도 그림 — 공개 페이지의 퀘스트·목표 공략과 위키 문서에도 나온다
    "auth_check",  # chat/proxy.ts가 허용 여부를 묻는다
    "wiki_refine_route",  # Wiki.js 도메인에서 Wiki.js JWT로 호출 — 라우트 안에서 자체 인증
    "link_resolver",  # Wiki.js 문서 안 `/link/이름` 링크 → 위키 문서 리다이렉트
    "sell_prices_meta", "sell_prices_api",  # sell_price_app 전용 — 라우트 안에서 ADMIN_TOKEN 확인(틀리면 리다이렉트 대신 403)
    "api_docs",  # 외부 개발자용 API 문서 — /api/v1(Blueprint api)은 Blueprint 안에서 API 키를 확인한다
}


@app.before_request
def gate_full_site():
    """기존 webapp은 허용 계정(또는 ADMIN_TOKEN) 전용. 그 외에는 GET이면 공개 페이지로 보내고 나머지는 403."""
    if request.endpoint is None or request.blueprint in ("public", "api") or request.endpoint in GATE_EXEMPT:
        return None  # 없는 경로는 그대로 404
    if _has_admin_token() or is_allowed(current_user()):
        return None
    if request.method == "GET":
        return redirect(url_for("public.index"))
    abort(403)


def login_required_for_settings(view):
    """/settings 저장(POST)용 — 비로그인이면 로그인 후 설정 화면으로 돌아오게 한다."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is not None:
            return view(*args, **kwargs)
        if LOGIN_ENABLED:
            return redirect(url_for("login", next=url_for("settings")))
        abort(403)
    return wrapper


def get_user_setting(key: str) -> str | None:
    user = current_user()
    if user is None:
        return None
    row = get_db().execute(
        "SELECT value FROM user_settings WHERE user_id = %s AND key = %s", (user["id"], key)
    ).fetchone()
    return row["value"] if row else None


def set_user_setting(key: str, value: str | None) -> None:
    """로그인 사용자 설정 저장. value가 None이면 지운다."""
    user_id = current_user()["id"]
    wdb = get_write_db()
    try:
        if value is None:
            wdb.execute("DELETE FROM user_settings WHERE user_id = %s AND key = %s", (user_id, key))
        else:
            wdb.execute(
                "INSERT INTO user_settings (user_id, key, value) VALUES (%s, %s, %s) "
                "ON CONFLICT (user_id, key) DO UPDATE SET value = EXCLUDED.value",
                (user_id, key, value),
            )
        wdb.commit()
    finally:
        wdb.close()


SITE_THEMES = {"light": "밝은 화면", "night": "밤바다"}  # 첫 항목이 기본값. 공개 페이지는 항상 밤바다(templates/base.html)
SITE_FONTS = {  # 첫 항목이 기본값. family는 href의 CSS가 정한 이름
    "pretendard": {"label": "Pretendard", "family": "Pretendard Variable",
                   "href": "https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.css"},
    "noto": {"label": "Noto Sans KR", "family": "Noto Sans KR",
             "href": "https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap"},
    "plex": {"label": "IBM Plex Sans KR", "family": "IBM Plex Sans KR",
             "href": "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;700&display=swap"},
    "suit": {"label": "SUIT", "family": "SUIT Variable",
             "href": "https://cdn.jsdelivr.net/npm/@sun-typeface/suit@2.0.5/fonts/variable/woff2/SUIT-Variable.css"},
    "wanted": {"label": "Wanted Sans", "family": "Wanted Sans Variable",
               "href": "https://cdn.jsdelivr.net/npm/wanted-sans@1.0.3/fonts/webfonts/variable/split/WantedSansVariable.css"},
}


def get_site_choice(key: str, choices: dict) -> str:
    """계정에 저장한 화면 설정(site_theme, site_font). 없거나 목록에 없는 값이면 첫 항목."""
    value = get_user_setting(key)
    return value if value in choices else next(iter(choices))


@app.context_processor
def inject_display():
    return {"site_theme": get_site_choice("site_theme", SITE_THEMES),
            "site_font": SITE_FONTS[get_site_choice("site_font", SITE_FONTS)]}


CLIENT_STATE_KEYS = ("dho-compare", "dho-produce", "dho-quest", "dho-goal-done")


def get_client_state(user: dict) -> dict:
    rows = get_db().execute(
        "SELECT key, value, client_ts FROM user_client_state WHERE user_id = %s", (user["id"],)
    ).fetchall()
    return {r["key"]: {"value": r["value"], "ts": r["client_ts"]} for r in rows}


@app.context_processor
def inject_user():
    user = current_user()
    return {
        "current_user": user,
        "user_allowed": is_allowed(user),
        "login_enabled": LOGIN_ENABLED,
        "public": public_mode(),
        "ga_measurement_id": GA_MEASUREMENT_ID if public_mode() else None,  # GA4는 공개 페이지에만(plan-ga4.md)
        # static/user_state.js가 브라우저 목록과 비교할 서버 값(로그인 사용자만)
        "user_state": get_client_state(user) if user else None,
    }


@app.route("/me/state/<key>", methods=["PUT"])
def me_state(key):
    """작업 중 목록 업로드. 더 최신(client_ts가 크거나 같은) 값만 반영해서, 늦게 도착한
    예전 요청이 새 목록을 덮지 않게 한다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    if key not in CLIENT_STATE_KEYS:
        abort(404)
    body = request.get_json(silent=True) or {}
    value, ts = body.get("value"), body.get("ts")
    if (not isinstance(value, list) or len(value) > 500
            or not all(isinstance(v, str) and len(v) <= 100 for v in value)
            or not isinstance(ts, int) or isinstance(ts, bool)):
        abort(400)
    wdb = get_write_db()
    try:
        wdb.execute(
            "INSERT INTO user_client_state (user_id, key, value, client_ts) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (user_id, key) DO UPDATE SET value = EXCLUDED.value, client_ts = EXCLUDED.client_ts "
            "WHERE user_client_state.client_ts <= EXCLUDED.client_ts",
            (user["id"], key, json.dumps(value, ensure_ascii=False), ts),
        )
        wdb.commit()
    finally:
        wdb.close()
    return "", 204


def _safe_next(target: str | None) -> str:
    """로그인 후 돌아갈 경로. 같은 사이트 안 경로만 허용(오픈 리다이렉트 방지)."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return url_for("index")


@app.route("/login")
def login():
    if not LOGIN_ENABLED:
        abort(404)
    session["login_next"] = _safe_next(request.args.get("next"))
    return oauth.google.authorize_redirect(url_for("auth_callback", _external=True))


@app.route("/auth/callback")
def auth_callback():
    if not LOGIN_ENABLED:
        abort(404)
    token = oauth.google.authorize_access_token()
    info = token.get("userinfo") or {}
    if not info.get("sub") or not info.get("email") or not info.get("email_verified"):
        abort(403)
    wdb = get_write_db()
    try:
        with wdb.transaction():
            row = wdb.execute(
                "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
                "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email, name = EXCLUDED.name, "
                "last_login_at = now() RETURNING id",
                (info["sub"], info["email"], info.get("name")),
            ).fetchone()
    finally:
        wdb.close()
    next_url = _safe_next(session.get("login_next"))
    session.clear()  # 로그인 전 세션 값(OAuth state 등)을 버리고 새로 시작
    session.permanent = True
    session["user_id"] = row[0]
    return redirect(next_url)


@app.route("/auth/check")
def auth_check():
    """chat(chat/proxy.ts)이 요청 쿠키를 그대로 붙여 호출한다 — 같은 도메인이라 webapp 세션 쿠키가
    chat 요청에도 실려 온다. 200 허용 이메일, 401 비로그인, 403 로그인했지만 허용 목록에 없음.
    음성 비서처럼 브라우저 밖 프로그램은 쿠키 대신 Authorization: Bearer <scope chat API 키>를 보낸다 —
    키 발급자가 사용자다. 없거나 폐기된 키는 401, chat 용도가 아닌 키는 403."""
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        key = api_key_row(auth[len("Bearer "):].strip())
        if key is None:
            return {"status": "login"}, 401
        if key["scope"] != "chat" or key["created_by"] is None:
            return {"status": "forbidden"}, 403
        user = get_db().execute("SELECT id, email, name FROM users WHERE id = %s", (key["created_by"],)).fetchone()
    else:
        user = current_user()
    if user is None:
        return {"status": "login"}, 401
    if not is_allowed(user):
        return {"status": "forbidden", "email": user["email"]}, 403
    return {"status": "ok", "email": user["email"]}, 200


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("index"))


def get_recent_items(db: psycopg.Connection, limit: int = 20) -> list[dict]:
    """updated_at이 채워진(웹앱에서 등록/수정한) 항목 중 최근 순 상위 limit건.
    원본 크롤링 데이터는 updated_at이 NULL이라 여기 포함되지 않는다."""
    rows = db.execute(
        """
        SELECT ic.category, ic.item_id, ic.name, ic.title, ic.updated_at,
               COALESCE(cl.label_ko, ic.category) AS category_label
        FROM items_core ic
        LEFT JOIN category_localization cl ON cl.slug = ic.category
        WHERE ic.updated_at IS NOT NULL
        ORDER BY ic.updated_at DESC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()
    return rows


@app.route("/")
def index():
    db = get_db()
    return render_template(
        "index.html", groups=get_nav_groups(db), recent_items=get_recent_items(db)
    )


@app.route("/assistant")
def chat_ai():
    # "/chat"으로 시작하는 경로는 절대 쓰면 안 됨 — nginx의 `location /chat`은 접두어
    # 매칭이라 "/chat-ai" 같은 경로도 그 규칙에 걸려서 chat 컨테이너(3000)로 넘어가 버리고,
    # 거긴 그런 라우트가 없어서 404가 남(webapp까지 요청이 오지도 못함). 그래서 wrapper
    # 페이지는 "chat"과 무관한 "/assistant"에 두고, 안의 iframe만 CHAT_URL("/chat")을
    # 가리키게 한다.
    return render_template("chat.html", chat_url=CHAT_URL)


SHIP_SIZE_ORDER = ["소형1", "소형2", "중형", "대형1", "대형2"]  # draft_ship_schema.SIZE_HELM 순서


SHIP_BUILDS_PER_PAGE = 20


@app.route("/ship-build")
def ship_build():
    """선박 빌드 목록 — 내 빌드 / 공개 빌드 탭, 최근 수정순 페이징. 비로그인은 공개 빌드만."""
    user = current_user()
    tab = request.args.get("tab") or ("mine" if user else "public")
    if tab not in ("mine", "public"):
        tab = "public"
    page = max(1, request.args.get("page", 1, type=int))
    rows, total = [], 0
    if tab == "public" or user:
        where, params = ("b.is_public", []) if tab == "public" else ("b.user_id = %s", [user["id"]])
        db = get_db()
        total = db.execute(f"SELECT COUNT(*) AS n FROM ship_builds b WHERE {where}", params).fetchone()["n"]
        rows = db.execute(
            "SELECT b.id, b.name, b.is_public, b.updated_at, b.user_id, ic.name AS ship_name, "
            "COALESCE(u.name, '익명') AS author FROM ship_builds b JOIN users u ON u.id = b.user_id "
            "LEFT JOIN items_core ic ON ic.category = 'ship' AND ic.item_id = b.ship_id "
            f"WHERE {where} ORDER BY b.updated_at DESC, b.id DESC LIMIT %s OFFSET %s",
            [*params, SHIP_BUILDS_PER_PAGE, (page - 1) * SHIP_BUILDS_PER_PAGE]).fetchall()
    total_pages = max(1, (total + SHIP_BUILDS_PER_PAGE - 1) // SHIP_BUILDS_PER_PAGE)
    return render_template("ship_build_list.html", rows=rows, tab=tab, page=page, total_pages=total_pages, total=total)


def _visible_ship_build(build_id: int) -> dict:
    """본인 빌드이거나 공개 빌드만. 그 밖은 있는지도 알리지 않고 404."""
    user = current_user()
    row = get_db().execute(
        "SELECT id, user_id, name, ship_id, data, is_public FROM ship_builds "
        "WHERE id = %s AND (is_public OR user_id = %s)", (build_id, user["id"] if user else None)).fetchone()
    if row is None:
        abort(404)
    return row


@app.route("/ship-build/new")
def ship_build_new():
    return ship_build_editor(None)


@app.route("/ship-build/<int:build_id>")
def ship_build_view(build_id):
    return ship_build_editor(_visible_ship_build(build_id))


@app.route("/ship-build/save", methods=["POST"])
def ship_build_save():
    """빌드 저장 — id가 없으면 새로 만들고, 있으면 본인 빌드만 덮어쓴다. {id, url}을 돌려준다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    data, build_id = body.get("data"), body.get("id")
    if (not isinstance(data, dict) or len(json.dumps(data)) > 20_000
            or not isinstance(data.get("ship_id"), int) or isinstance(data.get("ship_id"), bool)
            or (build_id is not None and (not isinstance(build_id, int) or isinstance(build_id, bool)))):
        abort(400)
    db = get_db()
    ship = db.execute("SELECT name FROM items_core WHERE category = 'ship' AND item_id = %s", (data["ship_id"],)).fetchone()
    if ship is None:
        abort(400)
    name = str(body.get("name") or "").strip()[:100] or ship["name"]
    is_public = body.get("is_public") is True
    wdb = get_write_db()
    try:
        if build_id is None:
            build_id = wdb.execute(
                "INSERT INTO ship_builds (user_id, name, ship_id, data, is_public) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (user["id"], name, data["ship_id"], json.dumps(data, ensure_ascii=False), is_public)).fetchone()[0]
        elif wdb.execute(
                "UPDATE ship_builds SET name = %s, ship_id = %s, data = %s, is_public = %s, updated_at = now() "
                "WHERE id = %s AND user_id = %s",
                (name, data["ship_id"], json.dumps(data, ensure_ascii=False), is_public, build_id, user["id"])).rowcount == 0:
            abort(404)
        wdb.commit()
    finally:
        wdb.close()
    return {"id": build_id, "url": url_for("ship_build_view", build_id=build_id)}


@app.route("/ship-build/<int:build_id>/copy", methods=["POST"])
def ship_build_copy(build_id):
    """보이는 빌드(본인 또는 공개)를 내 비공개 빌드로 복사하고 복사본을 연다."""
    user = current_user()
    if user is None:
        if not LOGIN_ENABLED:
            abort(403)
        return redirect(url_for("login", next=url_for("ship_build_view", build_id=build_id)))
    src = _visible_ship_build(build_id)
    # 실측 강화값과 이미 한 강화(중간부터 시작)는 원본 배의 강화 결과라 복사본에는 넘기지 않는다
    data = {k: v for k, v in (src["data"] or {}).items() if k not in ("enh_actual", "enh_start")}
    wdb = get_write_db()
    try:
        new_id = wdb.execute(
            "INSERT INTO ship_builds (user_id, name, ship_id, data) VALUES (%s, %s, %s, %s) RETURNING id",
            (user["id"], (src["name"] + " (복사)")[:100], src["ship_id"], json.dumps(data, ensure_ascii=False)),
        ).fetchone()[0]
        wdb.commit()
    finally:
        wdb.close()
    return redirect(url_for("ship_build_view", build_id=new_id))


@app.route("/ship-build/<int:build_id>/delete", methods=["POST"])
def ship_build_delete(build_id):
    user = current_user()
    if user is None:
        abort(403)
    wdb = get_write_db()
    try:
        deleted = wdb.execute("DELETE FROM ship_builds WHERE id = %s AND user_id = %s", (build_id, user["id"])).rowcount
        wdb.commit()
    finally:
        wdb.close()
    if not deleted:
        abort(404)
    return redirect(url_for("ship_build", tab="mine"))


# ---- 할 일 계획(plan-todo-plan.md) ----
# 퀘스트·발견물·아이템을 담으면 목표 공략 계산기로 선행부터 한 순서로 늘어놓고, 직접 쓴 할 일을 더해 체크하며 진행한다.
# 체크는 계획마다 따로 두되, 캐릭터를 고르면 퀘스트·발견물 등은 캐릭터 완료 기록을 같이 쓴다(static/plan_done.js). 선박 빌드처럼 저장·공개·복사.
PLAN_TARGETS_MAX = 30
PLAN_DATA_MAX = 100_000  # 저장하는 입력 JSON 글자 수 한도
PLAN_RECORD_STEPS_MAX = 2000
PLANS_PER_PAGE = 20
PLAN_DEFAULT_TITLE = "할 일 계획"


def plan_targets(raw) -> list[dict] | None:
    """[{key, with_prereq}] 검사 — 키가 category:id가 아니면 None. 같은 키는 처음 것만, 최대 PLAN_TARGETS_MAX개."""
    if not isinstance(raw, list):
        return None
    out, seen = [], set()
    for t in raw:
        key = t.get("key") if isinstance(t, dict) else None
        if not isinstance(key, str) or goal_guide.parse_key(key) is None:
            return None
        if key not in seen:
            seen.add(key)
            out.append({"key": key, "with_prereq": t.get("with_prereq") is not False})
    return out[:PLAN_TARGETS_MAX]


def plan_picks(raw) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in list(raw.items())[:200] if isinstance(k, str) and isinstance(v, str)}


def plan_todos(raw) -> dict[str, list[dict]]:
    """도시 단계에 적은 할 일 {도시 키: [{id, text}]} → {도시 키: [{key: 't:id', name}]}."""
    if not isinstance(raw, dict):
        return {}
    return {k: [{"key": f"t:{t['id']}", "name": t["text"]} for t in v
                if isinstance(t, dict) and isinstance(t.get("id"), str) and isinstance(t.get("text"), str)]
            for k, v in raw.items() if isinstance(v, list)}


def plan_compute_data(targets: list[dict], picks: dict[str, str]) -> dict:
    """담은 목표 → 화면이 그릴 단계 목록(JSON). 수량은 준비 수량(prep)만 — 목표 수량은 브라우저가 더한다."""
    db = get_db()
    out = goal_guide.Planner(goal_fetcher(db), picks, goal_rewarders(db)).plan_many(targets)
    labels = goal_steps_decorate(db, out["steps"])
    public = public_mode()
    user = current_user()
    recordable, records = plan_records(db, user["id"] if user else None, [s["key"] for s in out["steps"]])
    steps = []
    for s in out["steps"]:
        steps.append({
            "record": s["key"] in recordable,
            **{k: s[k] for k in ("key", "category", "item_id", "name", "kind", "url", "target", "prep", "deps",
                                 "dep_names", "conds", "note", "missing", "chosen")},
            "skills": [{k: sk[k] for k in ("skill", "name", "level", "url")} for sk in s["skills"]],
            "places": s.get("places") or [], "prepare": s.get("prepare") or [],
            "links": [{"name": l.get("name"), "url": None if public and l["category"] != "recipe"
                       else url_for("item_detail", category=l["category"], item_id=l["item_id"])}
                      for l in s.get("links") or []],
            "options": [{"key": o["key"], "name": labels.get(o["key"], o["name"]), "kind": o["kind"]}
                        for o in s["option_nodes"]],
            "makes": s["makes"] and {"key": s["makes"]["key"], "name": s["makes"]["name"]},
            "produce_url": s["makes"] and url_for("recipe_produce", item_id=s["item_id"]),
            "guide_url": (url_for("quest_combo", items=s["item_id"]) if public else url_for("quest_route", item_id=s["item_id"]))
            if s["category"] == "quest" and not s["missing"] else None,
        })
    return {"steps": steps, "truncated": out["truncated"], "records": records}


def plan_records(db: psycopg.Connection, user_id: int | None, keys: list[str]) -> tuple[set[str], dict[int, dict[str, list]]]:
    """할 일 계획 단계의 캐릭터 완료 기록(character_completions, 퀘스트 → 발견물 같은 연결 완료 포함).
    → (완료 기록을 남길 수 있는 단계 키, {캐릭터 id: {완료한 단계 키: 함께 완료로 만든 출처 [[키, 이름], …]}})"""
    items = {k: p for k in keys if (p := goal_guide.parse_key(k)) and p[0] in completion.CATEGORIES}
    chars = [c["id"] for c in user_characters(db, user_id)] if user_id and items else []
    if not chars:
        return set(), {}
    exists = {(r["category"], r["item_id"]) for r in db.execute(
        "SELECT category, item_id FROM items_core WHERE category = ANY(%s) AND item_id = ANY(%s)",
        (list({c for c, _ in items.values()}), [i for _, i in items.values()]))}
    items = {k: p for k, p in items.items() if p in exists and completion_eligible(db, *p)}
    srcs = {k: completion.sources(lambda c, i: completion_parents(db, c, i), p) for k, p in items.items()}
    parts = {k: [("legacy", r["item_id"]) for r in db.execute(
        'SELECT item_id FROM refined.legacy WHERE "테마" = %s', (p[1],))] for k, p in items.items() if p[0] == "legacyTheme"}
    wanted = {*items.values(), *(s for v in srcs.values() for s in v), *(s for v in parts.values() for s in v)}
    done = {c: set() for c in chars}
    for r in db.execute("SELECT character_id, category, item_id FROM character_completions "
                        "WHERE character_id = ANY(%s) AND item_id = ANY(%s)", (chars, list({i for _, i in wanted}))):
        done[r["character_id"]].add((r["category"], r["item_id"]))
    used = {s for v in srcs.values() for s in v if any(s in d for d in done.values())}
    names = {(r["category"], r["item_id"]): r["name"] for r in db.execute(
        "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core WHERE item_id = ANY(%s)",
        ([i for _, i in used],))} if used else {}
    records: dict[int, dict[str, list]] = {c: {} for c in chars}
    for c in chars:
        for k, p in items.items():
            st = completion.status(p, done[c], srcs[k], parts.get(k, []))
            if st["done"]:
                via = [[goal_guide.key_of(*s), names.get(s, goal_guide.key_of(*s))] for s in st["via"]]
                records[c][k] = via + ([["parts", "이 테마의 레거시 전부"]] if st["parts_done"] else [])
    return set(items), records


def plan_done_keys(data: dict, steps: list[dict], records: dict[int, dict[str, list]]) -> set[str]:
    """지금 완료한 단계 — 캐릭터를 골랐으면 고른 캐릭터가 모두 끝낸 것(plan_done.js isDone과 같게)."""
    chars = [c for c in data.get("characters") or [] if c in records]
    if not chars:
        return {k for k in data.get("done") or [] if isinstance(k, str)}
    char_done = data.get("char_done") if isinstance(data.get("char_done"), dict) else {}
    deps = {s["key"]: s["deps"] for s in steps}
    return set.intersection(*(completion.with_deps(
        [*records[c], *(k for k in char_done.get(str(c)) or [] if isinstance(k, str))], deps) for c in chars))


@app.route("/plan/records", methods=["POST"])
def plan_record_save():
    """할 일 계획에서 바뀐 체크를 캐릭터 완료 기록에 반영한다 — {steps: [단계 키], add·remove: {캐릭터 id: [단계 키]}}.
    본인 캐릭터가 아니면 404. 반영한 뒤 steps의 완료 기록을 돌려준다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    keys, add, remove = body.get("steps"), body.get("add"), body.get("remove")
    if (not isinstance(keys, list) or len(keys) > PLAN_RECORD_STEPS_MAX or not isinstance(add, dict) or not isinstance(remove, dict)
            or not all(isinstance(k, str) for k in keys)
            or not all(c.isdigit() and isinstance(v, list) for c, v in [*add.items(), *remove.items()])):
        abort(400)
    db = get_db()
    recordable, records = plan_records(db, user["id"], keys)
    if not all(int(c) in records for c in [*add, *remove]):
        abort(404)
    if not all(isinstance(k, str) and k in recordable for v in [*add.values(), *remove.values()] for k in v):
        abort(400)
    wdb = get_write_db()
    try:
        for c, v in remove.items():
            for k in v:
                wdb.execute("DELETE FROM character_completions WHERE character_id = %s AND category = %s AND item_id = %s",
                            (int(c), *goal_guide.parse_key(k)))
        for c, v in add.items():
            items = {goal_guide.parse_key(k) for k in v}
            for p in items:
                # 같이 체크한 퀘스트로 완료되는 발견물은 따로 남기지 않는다(퀘스트를 해제하면 같이 풀리게)
                if not items & set(completion.sources(lambda cat, i: completion_parents(db, cat, i), p)):
                    wdb.execute("INSERT INTO character_completions (character_id, category, item_id) VALUES (%s, %s, %s) "
                                "ON CONFLICT DO NOTHING", (int(c), *p))
        wdb.commit()
    finally:
        wdb.close()
    return {"records": plan_records(db, user["id"], keys)[1]}


def _visible_plan(plan_id: int) -> dict:
    """본인 계획이거나 공개 계획만. 그 밖은 있는지도 알리지 않고 404."""
    user = current_user()
    row = get_db().execute(
        "SELECT p.id, p.user_id, p.title, p.data, p.is_public, COALESCE(u.name, '익명') AS author "
        "FROM progress_plans p JOIN users u ON u.id = p.user_id "
        "WHERE p.id = %s AND (p.is_public OR p.user_id = %s)", (plan_id, user["id"] if user else None)).fetchone()
    if row is None:
        abort(404)
    return row


@app.route("/plan")
def plan_list():
    """할 일 계획 목록 — 내 계획 / 공개 계획 탭, 최근 수정순 페이징. 비로그인은 공개 계획만."""
    user = current_user()
    tab = request.args.get("tab") or ("mine" if user else "public")
    if tab not in ("mine", "public"):
        tab = "public"
    page = max(1, request.args.get("page", 1, type=int))
    rows, total = [], 0
    if tab == "public" or user:
        where, params = ("p.is_public", []) if tab == "public" else ("p.user_id = %s", [user["id"]])
        db = get_db()
        total = db.execute(f"SELECT COUNT(*) AS n FROM progress_plans p WHERE {where}", params).fetchone()["n"]
        rows = db.execute(
            "SELECT p.id, p.title, p.is_public, p.updated_at, p.user_id, jsonb_array_length(p.data->'targets') AS targets, "
            "COALESCE(u.name, '익명') AS author FROM progress_plans p JOIN users u ON u.id = p.user_id "
            f"WHERE {where} ORDER BY p.updated_at DESC, p.id DESC LIMIT %s OFFSET %s",
            [*params, PLANS_PER_PAGE, (page - 1) * PLANS_PER_PAGE]).fetchall()
    total_pages = max(1, (total + PLANS_PER_PAGE - 1) // PLANS_PER_PAGE)
    return render_template("plan_list.html", rows=rows, tab=tab, page=page, total_pages=total_pages)


def plan_editor(plan: dict | None):
    """할 일 계획 화면. 저장한 계획이면 단계를 지금 데이터로 다시 계산해 넣고, 새 계획은 브라우저가 초안으로 계산한다."""
    user = current_user()
    owner = plan is not None and user is not None and plan["user_id"] == user["id"]
    readonly = plan is not None and not owner
    # 함께 진행할 캐릭터 — 로그인한 사용자 본인 것만. 비로그인이나 남의 계획이면 두지 않는다(None)
    characters = user_characters(get_db(), user["id"]) if user and not readonly else None
    steps = None
    if plan is not None:
        data = plan["data"] or {}
        if readonly:  # 남의 공개 계획에서는 고른 캐릭터와 캐릭터별 체크를 내보내지 않는다
            plan["data"] = data = {k: v for k, v in data.items() if k not in ("characters", "char_done")}
        steps = plan_compute_data(plan_targets(data.get("targets")) or [], plan_picks(data.get("picks")))
    response = make_response(render_template("plan.html", plan=plan, owner=owner, readonly=readonly, characters=characters,
                                             initial_steps=steps, targets_max=PLAN_TARGETS_MAX))
    response.headers["Cache-Control"] = "no-store"  # 한눈에 보기에서 체크하고 뒤로 왔을 때 예전 체크가 보이지 않게
    return response


@app.route("/plan/new")
def plan_new():
    return plan_editor(None)


@app.route("/plan/<int:plan_id>")
def plan_view(plan_id):
    return plan_editor(_visible_plan(plan_id))


@app.route("/plan/compute", methods=["POST"])
def plan_compute():
    body = request.get_json(silent=True) or {}
    targets = plan_targets(body.get("targets"))
    if targets is None:
        abort(400)
    return plan_compute_data(targets, plan_picks(body.get("picks")))


def plan_arrange(steps: list[dict], order) -> list[dict]:
    """plan.js arrange()와 같은 순서 — 저장한 순서를 먼저, 새 단계는 서버 순서로 뒤에. 선행이 아직 없으면 바로 앞으로."""
    by = {s["key"]: s for s in steps}
    seq = [k for k in order if isinstance(k, str) and k in by] if isinstance(order, list) else []
    out, placed = [], set()

    def place(k: str):
        if k in placed:
            return
        placed.add(k)
        for d in by[k]["deps"]:
            if d in by:
                place(d)
        out.append(by[k])

    for k in seq + [s["key"] for s in steps]:
        place(k)
    return out


def plan_route_checks(stops: list[dict], steps: list[dict]) -> None:
    """한눈에 보기의 행동마다 체크 키(check)를 붙인다 — 단계의 행동은 '단계 키#순번', 도시에 적은 할 일은 그 키, 처음 재료 구입은 '준비:장소:문구'."""
    key_of = {str(s["no"]): s["key"] for s in steps}
    seen: dict[str, int] = {}
    for stop in stops:
        for st in stop["steps"]:
            key = key_of.get(st.get("badge"))
            if st.get("todo"):
                st["check"] = st["todo"]
            elif key:
                seen[key] = seen.get(key, 0) + 1
                st["check"] = f"{key}#{seen[key]}"
            elif st.get("badge") == "준비":
                st["check"] = f"준비:{stop['place']['name'] if stop['place'] else stop['label']}:{st['text']}"


@app.route("/plan/route", methods=["GET", "POST"])
def plan_route_page():
    """할 일 계획 한눈에 보기 — 진행 순서대로(완료한 단계는 빼고) 이은 재료 구입 동선·정류지·지도.
    저장 전 초안도 볼 수 있게 화면의 계획 입력(plan.js planData)을 POST로 받는다. view=map이면 지도를 바로 연다.
    GET(?id=)은 저장한 계획을 다시 연다 — 체크한 뒤 새로고침해도 저장된 체크가 보이게(plan_route.js가 주소를 바꾼다)."""
    user = current_user()
    plan_id = request.values.get("id", "")
    if request.method == "GET":
        if not plan_id.isdigit():
            return redirect(url_for("plan_list"))
        plan = _visible_plan(int(plan_id))
        raw = json.dumps({k: v for k, v in (plan["data"] or {}).items() if k not in ("characters", "char_done")
                          or (user and plan["user_id"] == user["id"])}, ensure_ascii=False)
        title = plan["title"]
    else:
        raw = request.form.get("data") or ""
        title = (request.form.get("title") or "").strip()[:100] or PLAN_DEFAULT_TITLE
    try:
        data = json.loads(raw) if len(raw) <= PLAN_DATA_MAX else None
    except ValueError:
        data = None
    targets = plan_targets(data.get("targets")) if isinstance(data, dict) else None
    if targets is None:
        abort(400)
    db = get_db()
    steps = goal_guide.Planner(goal_fetcher(db), plan_picks(data.get("picks")), goal_rewarders(db)).plan_many(targets)["steps"] \
        if targets else []
    goal_steps_decorate(db, steps)
    by = {s["key"]: s for s in steps}
    amounts = {t["key"]: t["amount"] for t in data["targets"]
               if isinstance(t, dict) and isinstance(t.get("amount"), int) and t["amount"] > 0}
    for s in steps:
        if s["makes"]:  # 만들 횟수 = 준비 수량 + 목표로 담은 수량(plan.js amountOf와 같이)
            k = s["makes"]["key"]
            s["makes"]["amount"] = ((by[k].get("prep") or 0) if k in by else 0) + amounts.get(k, 0) or 1
    manual = [{"key": f"m:{m['id']}", "category": None, "item_id": None, "name": m["text"], "kind": "할 일",
               "makes": None, "missing": False, "links": [], "deps": []}
              for m in data.get("manual") or [] if isinstance(m, dict) and isinstance(m.get("id"), str)
              and isinstance(m.get("text"), str)]
    ordered = plan_arrange(steps + manual, data.get("order"))
    for n, s in enumerate(ordered, 1):
        s["no"] = n  # 배지 번호 = 할 일 계획 화면의 단계 번호
    todos = plan_todos(data.get("todos"))
    own = get_db().execute("SELECT is_public FROM progress_plans WHERE id = %s AND user_id = %s",
                           (int(plan_id), user["id"])).fetchone() if plan_id.isdigit() and user else None
    editable = own or not plan_id
    recordable, records = plan_records(db, user["id"] if user and editable else None, [s["key"] for s in ordered])
    done = plan_done_keys(data, ordered, records)
    left = [{**s, "todos": [t for t in todos.get(s["key"], []) if t["key"] not in done]} for s in ordered if s["key"] not in done]
    route = goal_route_build(db, left, {t["key"] for t in targets})
    # 체크 저장은 저장 전 초안(브라우저)과 본인 계획만
    check = None
    if editable:
        plan_route_checks(route["stops"], left)
        check = {"id": int(plan_id) if own else None, "is_public": bool(own and own["is_public"]),
                 "steps": [{"key": s["key"], "deps": s["deps"], "record": s["key"] in recordable,
                            "todos": [t["key"] for t in todos.get(s["key"], [])]} for s in ordered],
                 "records": records, "records_url": url_for("plan_record_save"),
                 "save_url": url_for("plan_save"), "page_url": url_for("plan_route_page", id=plan_id) if own else None}
    response = make_response(render_template(
        "plan_route.html", **route, steps=left, check=check, done_count=len(ordered) - len(left), title=title,
        back_url=url_for("plan_view", plan_id=int(plan_id)) if plan_id.isdigit() else url_for("plan_new"),
        form_data=raw, plan_id=plan_id, open_map=request.form.get("view") == "map", colors=QUEST_MARK_COLORS))
    if request.method == "GET":
        response.headers["Cache-Control"] = "no-store"
    save_produce_ends(response, produce_ends())  # 출발 도시를 바꿨으면 생산 계획과 같이 저장
    return response


@app.route("/plan/search")
def plan_search():
    """담을 목표 찾기 — 이름이 맞는 항목 중 정제 데이터가 있는 것(아이템은 획득처가 판매뿐이어도 담을 수 있다)."""
    q = request.args.get("q", "").strip()
    if not q:
        return {"results": []}
    db = get_db()
    fetch = goal_fetcher(db)
    rows = goal_search_rows(db, q)
    places = quest_place_labels(db, [r["item_id"] for r in rows if r["category"] == "quest"])
    results = [{"key": goal_guide.key_of(r["category"], r["item_id"]), "name": r["name"], "label": r["label_ko"] or r["category"],
                "place": places.get(r["item_id"]) if r["category"] == "quest" else None}
               for r in rows if fetch(r["category"], r["item_id"]) is not None][:GOAL_SEARCH_MAX]
    return {"results": results}


@app.route("/plan/save", methods=["POST"])
def plan_save():
    """계획 저장 — id가 없으면 새로 만들고, 있으면 본인 계획만 덮어쓴다. {id, url}을 돌려준다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    data, plan_id = body.get("data"), body.get("id")
    if (not isinstance(data, dict) or len(json.dumps(data, ensure_ascii=False)) > PLAN_DATA_MAX
            or plan_targets(data.get("targets")) is None
            or (plan_id is not None and (not isinstance(plan_id, int) or isinstance(plan_id, bool)))):
        abort(400)
    title = str(body.get("title") or "").strip()[:100] or PLAN_DEFAULT_TITLE
    is_public = body.get("is_public") is True
    wdb = get_write_db()
    try:
        if plan_id is None:
            plan_id = wdb.execute(
                "INSERT INTO progress_plans (user_id, title, data, is_public) VALUES (%s, %s, %s, %s) RETURNING id",
                (user["id"], title, json.dumps(data, ensure_ascii=False), is_public)).fetchone()[0]
        elif wdb.execute(
                "UPDATE progress_plans SET title = %s, data = %s, is_public = %s, updated_at = now() "
                "WHERE id = %s AND user_id = %s",
                (title, json.dumps(data, ensure_ascii=False), is_public, plan_id, user["id"])).rowcount == 0:
            abort(404)
        wdb.commit()
    finally:
        wdb.close()
    return {"id": plan_id, "url": url_for("plan_view", plan_id=plan_id)}


@app.route("/plan/<int:plan_id>/copy", methods=["POST"])
def plan_copy(plan_id):
    """보이는 계획(본인 또는 공개)을 내 비공개 계획으로 복사하고 연다. 완료 체크와 고른 캐릭터는 넘기지 않는다."""
    user = current_user()
    if user is None:
        if not LOGIN_ENABLED:
            abort(403)
        return redirect(url_for("login", next=url_for("plan_view", plan_id=plan_id)))
    src = _visible_plan(plan_id)
    data = {k: v for k, v in (src["data"] or {}).items() if k not in ("done", "characters", "char_done", "route_done")}
    wdb = get_write_db()
    try:
        new_id = wdb.execute(
            "INSERT INTO progress_plans (user_id, title, data) VALUES (%s, %s, %s) RETURNING id",
            (user["id"], (src["title"] + " (복사)")[:100], json.dumps(data, ensure_ascii=False))).fetchone()[0]
        wdb.commit()
    finally:
        wdb.close()
    return redirect(url_for("plan_view", plan_id=new_id))


@app.route("/plan/<int:plan_id>/delete", methods=["POST"])
def plan_delete(plan_id):
    user = current_user()
    if user is None:
        abort(403)
    wdb = get_write_db()
    try:
        deleted = wdb.execute("DELETE FROM progress_plans WHERE id = %s AND user_id = %s", (plan_id, user["id"])).rowcount
        wdb.commit()
    finally:
        wdb.close()
    if not deleted:
        abort(404)
    return redirect(url_for("plan_list", tab="mine"))


# ---- 오늘의 할일(plan-today-todo.md) ----
# 날짜마다 타이틀을 적고, 그 아래에 할일을 넣어 체크한다. 할일은 직접 쓴 글, 퀘스트, 생산(레시피·변성연금) 중 하나다.
TODAY_TITLE_MAX = 200
TODAY_ITEMS_MAX = 100  # 하루에 적는 타이틀 수
TODAY_TASKS_MAX = 50  # 타이틀 하나에 넣는 할일 수
TODAY_SEARCH_MAX = 10
TODAY_LINK_LABELS = {"quest": "퀘스트", "recipe": "생산", "transmutation": "생산"}


def today_date(raw) -> date | None:
    """YYYY-MM-DD 글자 → 날짜. 형식이 틀리거나 터무니없는 해면 None."""
    try:
        d = date.fromisoformat(raw or "")
    except (TypeError, ValueError):
        return None
    return d if 2000 <= d.year < 2100 else None


def today_tasks(raw, done: bool = False) -> list[dict] | None:
    """타이틀 아래 할일 [{text 또는 key, done}] 검사 — 틀린 것이 있으면 None. 키 글자만 있던 처음 자료는 타이틀의 완료(done)를 따른다."""
    if not isinstance(raw, list):
        return None
    out = []
    for t in raw:
        if isinstance(t, str):
            t = {"key": t, "done": done}
        if not isinstance(t, dict) or not isinstance(t.get("done", False), bool):
            return None
        key, text = t.get("key"), t.get("text")
        if isinstance(key, str):
            parsed = goal_guide.parse_key(key)
            if parsed is None or parsed[0] not in TODAY_LINK_LABELS:
                return None
            out.append({"key": key, "done": t.get("done", False)})
        elif isinstance(text, str) and text.strip():
            out.append({"text": text.strip()[:TODAY_TITLE_MAX], "done": t.get("done", False)})
        else:
            return None
    return out


def today_items(rows: list[dict]) -> list[dict]:
    """저장한 줄 → 화면이 그릴 줄(JSON). 퀘스트·생산은 지금 이름과 주소로 채우고, 없어진 항목은 뺀다."""
    tasks = {r["id"]: today_tasks(r["links"], r["done"]) or [] for r in rows}
    keys = {t["key"]: goal_guide.parse_key(t["key"]) for v in tasks.values() for t in v if "key" in t}
    names = {(r["category"], r["item_id"]): r["name"] for r in get_db().execute(
        "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core WHERE category = ANY(%s) AND item_id = ANY(%s)",
        (list(TODAY_LINK_LABELS), [i for _, i in keys.values()]))} if keys else {}

    def shown(t: dict) -> dict:
        if "text" in t:
            return t
        category, item_id = keys[t["key"]]
        if category == "quest":
            url = url_for("quest_combo", items=item_id) if public_mode() else url_for("quest_route", item_id=item_id)
        else:
            url = url_for(category + "_produce", item_id=item_id)
        return {**t, "label": TODAY_LINK_LABELS[category], "name": names[keys[t["key"]]], "url": url}

    return [{"id": r["id"], "title": r["title"], "done": r["done"],
             "tasks": [shown(t) for t in tasks[r["id"]] if "text" in t or keys[t["key"]] in names]} for r in rows]


@app.route("/today")
def today_page():
    """고른 날짜(기본은 한국 시간 오늘)의 할일 목록."""
    user = current_user()
    today = datetime.now(_KST).date()
    day = today_date(request.args.get("date")) or today
    rows = get_db().execute("SELECT id, title, done, links FROM today_todos WHERE user_id = %s AND day = %s ORDER BY position, id",
                            (user["id"], day)).fetchall() if user else []
    response = make_response(render_template(
        "today.html", day=day, today=today, prev_day=day - timedelta(days=1), next_day=day + timedelta(days=1),
        weekday="월화수목금토일"[day.weekday()], items=today_items(rows), title_max=TODAY_TITLE_MAX))
    response.headers["Cache-Control"] = "no-store"  # 뒤로 왔을 때 예전 체크가 보이지 않게
    return response


@app.route("/today/search")
def today_search():
    """할일로 넣을 퀘스트·생산 찾기 — 생산은 레시피 이름이나 생산품 이름으로."""
    q = request.args.get("q", "").strip()
    if not q:
        return {"results": []}
    db = get_db()
    made = []
    if _refined_on(db, "recipe"):
        made = [r["item_id"] for r in db.execute(
            'SELECT r.item_id FROM refined.recipe r WHERE EXISTS (SELECT 1 FROM jsonb_array_elements('
            """CASE WHEN jsonb_typeof(r."생산품") = 'array' THEN r."생산품" END) p """
            "WHERE p->'아이템'->>'name' ILIKE %s) ORDER BY r.item_id LIMIT 100", (f"%{q}%",))]
    rows = db.execute(
        "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core "
        "WHERE category = ANY(%s) AND (COALESCE(name, title) ILIKE %s OR category = 'recipe' AND item_id = ANY(%s)) "
        "ORDER BY COALESCE(name, title) = %s DESC, COALESCE(name, title) ILIKE %s DESC, length(COALESCE(name, title)), "
        "category, item_id LIMIT %s",
        (list(TODAY_LINK_LABELS), f"%{q}%", made, q, f"{q}%", TODAY_SEARCH_MAX)).fetchall()
    places = quest_place_labels(db, [r["item_id"] for r in rows if r["category"] == "quest"])
    return {"results": [{"key": goal_guide.key_of(r["category"], r["item_id"]), "name": r["name"],
                         "label": TODAY_LINK_LABELS[r["category"]],
                         "place": places.get(r["item_id"]) if r["category"] == "quest" else None} for r in rows]}


def today_day_end(wdb, user_id: int, day: date) -> tuple[int, int]:
    """그날 타이틀 수와 맨 뒤에 놓을 순서."""
    return wdb.execute("SELECT COUNT(*), COALESCE(MAX(position) + 1, 0) FROM today_todos WHERE user_id = %s AND day = %s",
                       (user_id, day)).fetchone()


@app.route("/today/items", methods=["POST"])
def today_add():
    """타이틀 추가 — {date, title}. 더한 줄을 돌려준다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    day, title = today_date(body.get("date")), str(body.get("title") or "").strip()[:TODAY_TITLE_MAX]
    if day is None or not title:
        abort(400)
    wdb = get_write_db()
    try:
        count, position = today_day_end(wdb, user["id"], day)
        if count >= TODAY_ITEMS_MAX:
            return {"error": f"하루에 {TODAY_ITEMS_MAX}개까지 적을 수 있습니다."}, 400
        todo_id = wdb.execute("INSERT INTO today_todos (user_id, day, title, position) VALUES (%s, %s, %s, %s) RETURNING id",
                              (user["id"], day, title, position)).fetchone()[0]
        wdb.commit()
    finally:
        wdb.close()
    return {"id": todo_id, "title": title, "done": False, "tasks": []}


@app.route("/today/order", methods=["POST"])
def today_order():
    """그날 타이틀 순서 저장 — {date, ids: 위에서부터 타이틀 번호}."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    day, ids = today_date(body.get("date")), body.get("ids")
    if day is None or not isinstance(ids, list) or len(ids) > TODAY_ITEMS_MAX or not all(type(i) is int and 0 < i < 2**31 for i in ids):
        abort(400)
    wdb = get_write_db()
    try:
        wdb.execute("UPDATE today_todos t SET position = o.n FROM unnest(%s::int[]) WITH ORDINALITY o(id, n) "
                    "WHERE t.id = o.id AND t.user_id = %s AND t.day = %s", (ids, user["id"], day))
        wdb.commit()
    finally:
        wdb.close()
    return {"ok": True}


@app.route("/today/items/<int:todo_id>", methods=["PATCH"])
def today_update(todo_id):
    """타이틀의 완료(done)나 그 아래 할일(tasks)을 바꾼다. 바뀐 줄을 돌려준다.
    할일이 있으면 모두 끝났을 때 타이틀도 완료이고, 타이틀을 체크·해제하면 할일도 모두 바뀐다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    done, tasks = body.get("done"), None
    if done is not None and not isinstance(done, bool):
        abort(400)
    if "tasks" in body:
        tasks = today_tasks(body["tasks"])
        if tasks is None:
            abort(400)
        if len(tasks) > TODAY_TASKS_MAX:
            return {"error": f"타이틀 하나에 할일을 {TODAY_TASKS_MAX}개까지 넣을 수 있습니다."}, 400
    wdb = get_write_db()
    try:
        row = wdb.execute("SELECT title, done, links FROM today_todos WHERE id = %s AND user_id = %s FOR UPDATE",
                          (todo_id, user["id"])).fetchone()
        if row is None:
            abort(404)
        title, was_done, links = row
        if tasks is None:
            tasks = today_tasks(links, was_done) or []
        if done is not None:
            tasks = [{**t, "done": done} for t in tasks]
        else:
            done = all(t["done"] for t in tasks) if tasks else was_done
        wdb.execute("UPDATE today_todos SET done = %s, links = %s WHERE id = %s", (done, Jsonb(tasks), todo_id))
        wdb.commit()
    finally:
        wdb.close()
    return today_items([{"id": todo_id, "title": title, "done": done, "links": tasks}])[0]


@app.route("/today/items/<int:todo_id>/postpone", methods=["POST"])
def today_postpone(todo_id):
    """내일로 미루기(앞으로의 날짜에 적은 것은 그다음 날로), {back: true}면 전날로 다시 가져오기(앞으로의 날짜에서만).
    {task}면 그 할일만, 없으면 타이틀과 할일 모두.
    옮길 날에 같은 이름의 타이틀이 있으면 그 아래로 묶는다. 할일이 남지 않은 타이틀은 원래 날짜에서 없앤다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    task = None
    if "task" in body:
        parsed = today_tasks([body["task"]])
        if parsed is None:
            abort(400)
        task = parsed[0]
    wdb = get_write_db()
    try:
        row = wdb.execute("SELECT day, title, done, links FROM today_todos WHERE id = %s AND user_id = %s FOR UPDATE",
                          (todo_id, user["id"])).fetchone()
        if row is None:
            abort(404)
        day, title, done, links = row
        today = datetime.now(_KST).date()
        if body.get("back") is True:
            if day <= today:
                return {"error": "지난 날짜로는 가져올 수 없습니다."}, 400
            to_day = day - timedelta(days=1)
        else:
            to_day = max(day, today) + timedelta(days=1)
        moved, left = today_tasks(links, done) or [], []
        if task is not None:
            if task not in moved:
                return {"error": "다른 곳에서 바뀐 할일입니다. 새로고침한 뒤 다시 눌러 주세요."}, 400
            left = list(moved)
            left.remove(task)
            moved = [task]
        target = wdb.execute("SELECT id, done, links FROM today_todos WHERE user_id = %s AND day = %s AND title = %s "
                             "ORDER BY position, id LIMIT 1 FOR UPDATE", (user["id"], to_day, title)).fetchone()
        if target:
            tasks = (today_tasks(target[2], target[1]) or []) + moved
            if len(tasks) > TODAY_TASKS_MAX:
                return {"error": f"타이틀 하나에 할일을 {TODAY_TASKS_MAX}개까지 넣을 수 있습니다."}, 400
            wdb.execute("UPDATE today_todos SET done = %s, links = %s WHERE id = %s",
                        (all(t["done"] for t in tasks) if tasks else done and target[1], Jsonb(tasks), target[0]))
        else:
            count, position = today_day_end(wdb, user["id"], to_day)
            if count >= TODAY_ITEMS_MAX:
                return {"error": f"하루에 {TODAY_ITEMS_MAX}개까지 적을 수 있습니다."}, 400
            wdb.execute("INSERT INTO today_todos (user_id, day, title, done, links, position) VALUES (%s, %s, %s, %s, %s, %s)",
                        (user["id"], to_day, title, all(t["done"] for t in moved) if moved else done, Jsonb(moved), position))
        if left:
            done = all(t["done"] for t in left)
            wdb.execute("UPDATE today_todos SET done = %s, links = %s WHERE id = %s", (done, Jsonb(left), todo_id))
        else:
            wdb.execute("DELETE FROM today_todos WHERE id = %s", (todo_id,))
        wdb.commit()
    finally:
        wdb.close()
    return {"day": str(to_day), "item": today_items([{"id": todo_id, "title": title, "done": done, "links": left}])[0] if left else None}


@app.route("/today/items/<int:todo_id>", methods=["DELETE"])
def today_delete(todo_id):
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    wdb = get_write_db()
    try:
        deleted = wdb.execute("DELETE FROM today_todos WHERE id = %s AND user_id = %s", (todo_id, user["id"])).rowcount
        wdb.commit()
    finally:
        wdb.close()
    if not deleted:
        abort(404)
    return {"ok": True}


def ship_build_materials(db: psycopg.Connection) -> list[dict]:
    """강화 재료 — 돛·포문·일반·재질(선체는 강화에 못 씀), 이름순. 재질 재료는 기본 재질을 바꾼다(재질 내구도·세로돛·가로돛 %).
    게임 안에서 만들거나 살 수 있으면(획득처에 레시피 생산·판매NPC·변성연금) 일반 재료, 그 밖(아이템 사용·메모리얼 앨범 보상·가나돌 등)은 캐시 재료."""
    return db.execute(
        'SELECT m.item_id, m.name, m."재료 종류", m."장착 선박 크기", m."장착 추진 방식", m."성능 범위", m."선박 기본 재질", '
        'b."내구도(%)" AS "재질 내구도(%)", b."세로돛(%)" AS "재질 세로돛(%)", b."가로돛(%)" AS "재질 가로돛(%)", '
        "NOT EXISTS (SELECT 1 FROM refined.item_acquisitions a WHERE a.category = 'shipMaterial' "
        "AND a.item_id = m.item_id AND a.\"종류\" IN ('레시피 생산', '판매NPC', '변성연금')) AS cash "
        'FROM refined."shipMaterial" m LEFT JOIN refined."shipBaseMaterial" b ON b.item_id = m."선박 기본 재질" '
        'WHERE m."재료 종류" IN (\'돛\', \'포문\', \'일반\', \'재질\') ORDER BY m.name').fetchall()


def get_ship_material_order(db: psycopg.Connection) -> dict[str, list[int]]:
    """/settings/ship-build에서 정한 강화 칸별 재료 순서(사이트 전체). 없으면 빈 dict(기본 순서)."""
    row = db.execute("SELECT value FROM app_settings WHERE key = 'ship_material_order'").fetchone()
    return ship_material_order.parse_saved(row["value"] if row else None)


SHIP_FAVORITES_KEY = "ship_material_favorites"  # user_settings 키이자 비로그인 쿠키 이름
SHIP_DISLIKES_KEY = "ship_material_dislikes"  # 비선호 재료(추천에서 쓰지 않음) — 저장 방식은 즐겨찾기와 같다


def get_ship_material_favorites(key: str = SHIP_FAVORITES_KEY) -> list[int]:
    """선박 빌드 즐겨찾기 재료(계정별, key로 비선호도 읽는다). 로그인 사용자는 계정(user_settings)에, 비로그인은 쿠키에 둔다.
    로그인 사용자도 계정에 값이 없으면 쿠키를 읽어서, 로그인 전에 고른 즐겨찾기가 그대로 이어진다."""
    mine = get_user_setting(key)
    return ship_material_order.parse_favorites(
        mine if mine is not None else unquote(request.cookies.get(key, "")))


@app.route("/ship-build/favorites", methods=["POST"])
def ship_build_favorites():
    """즐겨찾기 재료 목록을 통째로 바꾼다 — {ids: [item_id], dislikes: [item_id]}를 받아 정리한 목록 {ids, dislikes}를 돌려준다.
    dislikes가 없으면 저장된 비선호를 그대로 둔다. 한 재료는 둘 중 하나만(즐겨찾기에 넣은 재료는 비선호에서 뺀다)."""
    body = request.get_json(silent=True) or {}
    ids = ship_material_order.clean_favorites(body.get("ids"))
    dislikes = (ship_material_order.clean_favorites(body["dislikes"]) if "dislikes" in body
                else get_ship_material_favorites(SHIP_DISLIKES_KEY))
    dislikes = [i for i in dislikes if i not in ids]
    values = {SHIP_FAVORITES_KEY: json.dumps(ids), SHIP_DISLIKES_KEY: json.dumps(dislikes)}
    if current_user() is not None:
        for key, value in values.items():
            set_user_setting(key, value)
        return {"ids": ids, "dislikes": dislikes}
    response = make_response({"ids": ids, "dislikes": dislikes})
    for key, value in values.items():
        response.set_cookie(key, quote(value), max_age=365 * 24 * 3600, samesite="Lax")
    return response


def ship_build_editor(build: dict | None):
    """선박 빌드 화면. '선박 선택' 팝업은 정제 선박 전체를 받아 브라우저에서 크기·추진 방식·이름(AND)으로 거른다.
    build가 있으면 저장된 입력 상태를 복원하고, 본인 빌드가 아니면 읽기 전용(복사만)."""
    ships = get_db().execute(
        'SELECT s.item_id, ic.name, s."용도", s."선박 크기", s."추진 방식", s."내구도", s."세로돛", s."가로돛", '
        's."조력", s."선회", s."내파", s."장갑", s."선실", s."필요 선원", s."포실", s."창고", s."기본 강화", s."강화 상한", s."선박 스킬", '
        # 주돛·부돛(너도밤나무 기준)은 정제를 다시 적재하기 전엔 칸이 없어 jsonb로 읽는다(없으면 null → 화면은 범위 표시)
        + ", ".join(f"(to_jsonb(s)->>'{c}')::int AS \"{c}\"" for c in ("주세로돛", "부세로돛", "주가로돛", "부가로돛")) + ", "
        'mi.name AS "기본 재질", m."내구도(%)", m."세로돛(%)", m."가로돛(%)" FROM refined.ship s '
        "JOIN items_core ic ON ic.category = 'ship' AND ic.item_id = s.item_id "
        'LEFT JOIN refined."shipBaseMaterial" m ON m.item_id = s."기본 재질" '
        "LEFT JOIN items_core mi ON mi.category = 'shipBaseMaterial' AND mi.item_id = s.\"기본 재질\" "
        "ORDER BY ic.name").fetchall()
    sizes = {s["선박 크기"] for s in ships if s["선박 크기"]}
    sizes = sorted(sizes, key=lambda v: (SHIP_SIZE_ORDER.index(v) if v in SHIP_SIZE_ORDER else len(SHIP_SIZE_ORDER), v))
    drives = sorted({s["추진 방식"] for s in ships if s["추진 방식"]})
    # 선박 그레이드 누적 수치 {크기(소형/중형/대형): {형식: {그레이드: {성능: 값}}}} — 형식은 원본 등록 순서
    grades: dict = {}
    for r in get_db().execute('SELECT "선박 크기", "선박 형식", "그레이드", "누적 수치" FROM refined."gradePerformance" '
                              'WHERE "선박 크기" IS NOT NULL AND "선박 형식" IS NOT NULL AND "그레이드" IS NOT NULL '
                              "ORDER BY item_id"):
        grades.setdefault(r["선박 크기"], {}).setdefault(r["선박 형식"], {})[r["그레이드"]] = r["누적 수치"] or {}
    # tojson이 키를 정렬하므로 형식 순서를 지키려고 [[형식, {그레이드: 누적 수치}], …]로 넘긴다
    grades = {size: list(forms.items()) for size, forms in grades.items()}
    # 그레이드 보너스 — 성능 강화 {성능: {선박 크기(소형1…대형2): 값}}가 있는 것만 수치에 반영된다
    bonuses = get_db().execute('SELECT item_id, name, "분류", "성능 강화" FROM refined."gradeBonus" ORDER BY item_id').fetchall()
    bonus_groups: dict = {}
    for b in bonuses:
        bonus_groups.setdefault(b["분류"] or "기타", []).append(b)
    materials = ship_build_materials(get_db())
    # 전용함 스킬로 붙일 수 있는 스킬과 재료 [{아이템: ref, 수량}] — 선박 제한은 static/ship_exclusive_skill.js
    # 조선 랭크·건조증은 정제를 다시 적재하기 전엔 칸이 없어 jsonb로 읽는다(없으면 null → 화면은 '–')
    exclusive_skills = get_db().execute(
        "SELECT s.item_id, ic.name, ic.description, s.\"전용함 스킬\"->'재료' AS \"재료\", "
        "(to_jsonb(s)->>'전용함 조선 랭크')::int AS \"조선 랭크\", (to_jsonb(s)->>'전용함 건조증')::int AS \"건조증\" "
        "FROM refined.\"shipSkill\" s "
        "JOIN items_core ic ON ic.category = 'shipSkill' AND ic.item_id = s.item_id "
        "WHERE s.\"전용함 스킬\"->>'가능' = 'true' ORDER BY ic.name").fetchall()
    # 선박 스킬 재료(돛·포문·선박 재료 1·2)와 전용함 스킬 재료 — 강화 재료에 없는 종류(선체 등)도 있어 스킬 표에 나온 재료를 따로 읽는다
    skill_mat_ids = sorted({m["item_id"] for s in ships for r in (s["선박 스킬"] or []) for m in r.get("필요 재료") or []
                            if m.get("category") == "shipMaterial"}
                           | {m["아이템"]["item_id"] for r in exclusive_skills for m in r["재료"]
                              if m["아이템"]["category"] == "shipMaterial"})
    skill_materials = get_db().execute(
        'SELECT m.item_id, m.name, m."재료 종류", '
        "NOT EXISTS (SELECT 1 FROM refined.item_acquisitions a WHERE a.category = 'shipMaterial' "
        "AND a.item_id = m.item_id AND a.\"종류\" IN ('레시피 생산', '판매NPC', '변성연금')) AS cash "
        'FROM refined."shipMaterial" m WHERE m.item_id = ANY(%s)', (skill_mat_ids,)).fetchall()
    # 스킬 추가 버튼·표의 툴팁 — 선박 스킬 설명 {item_id: 설명}
    skill_ids = sorted({r["스킬"]["item_id"] for s in ships for r in (s["선박 스킬"] or []) if isinstance(r.get("스킬"), dict)})
    skill_desc = {r["item_id"]: r["description"] for r in get_db().execute(
        "SELECT item_id, description FROM items_core WHERE category = 'shipSkill' AND item_id = ANY(%s) "
        "AND description IS NOT NULL", (skill_ids,))}
    base_materials = get_db().execute(
        'SELECT b.item_id, ic.name, b."내구도(%)", b."세로돛(%)", b."가로돛(%)" FROM refined."shipBaseMaterial" b '
        "JOIN items_core ic ON ic.category = 'shipBaseMaterial' AND ic.item_id = b.item_id").fetchall()
    user = current_user()
    owner = build is not None and user is not None and build["user_id"] == user["id"]
    return render_template("ship_build.html", ships=ships, sizes=sizes, drives=drives, grades=grades, bonuses=bonuses,
                           bonus_groups=bonus_groups, materials=materials, base_materials=base_materials, skill_materials=skill_materials, skill_desc=skill_desc,
                           exclusive_skills=exclusive_skills,
                           material_order=ship_material_order.slot_orders(materials, get_ship_material_order(get_db())),
                           favorites=get_ship_material_favorites(),
                           dislikes=get_ship_material_favorites(SHIP_DISLIKES_KEY), build=build, readonly=build is not None and not owner)


SEARCH_PER_CATEGORY = 30  # get_backlinks()와 동일한 패턴 — 흔한 검색어는 카테고리당
# 수백 건씩 나올 수 있어 상위 N건만 보여주고 나머지는 개수만 표시


def get_search_group_order(db: psycopg.Connection) -> list[str]:
    """검색 결과에서 카테고리를 묶는 대분류 표시 순서. /settings에서 사용자가 저장한
    값이 있으면 그걸 쓰고, 없으면(최초 상태) category_localization의 기본 순서
    (사이드바 내비게이션과 동일한 순서)로 폴백한다. 로그인 사용자는 자기 설정이 우선."""
    mine = get_user_setting("search_group_order")
    if mine:
        return json.loads(mine)
    custom = db.execute("SELECT group_title FROM search_group_order ORDER BY sort_order").fetchall()
    if custom:
        return [r["group_title"] for r in custom]
    default = db.execute(
        "SELECT group_title_ko, MIN(group_order) AS go FROM category_localization "
        "GROUP BY group_title_ko ORDER BY go"
    ).fetchall()
    return [r["group_title_ko"] for r in default]


def get_effective_category_order(db: psycopg.Connection, group_title: str) -> list[str]:
    """대분류 하나(group_title) 안에서 카테고리(소분류) 표시 순서. /settings에서 저장한
    커스텀 순서가 있으면 그걸, 없으면 category_localization의 기본 순서(order_in_group)를
    반환한다. 설정 페이지 초기 표시값과 move-category의 스왑 대상 목록으로 함께 쓰인다.
    로그인 사용자는 자기 설정이 우선."""
    mine = get_user_setting(f"search_category_order:{group_title}")
    if mine:
        return json.loads(mine)
    custom = db.execute(
        "SELECT sco.category FROM search_category_order sco "
        "JOIN category_localization cl ON cl.slug = sco.category "
        "WHERE cl.group_title_ko = %s ORDER BY sco.sort_order",
        (group_title,),
    ).fetchall()
    if custom:
        return [r["category"] for r in custom]
    default = db.execute(
        "SELECT slug FROM category_localization WHERE group_title_ko = %s ORDER BY order_in_group",
        (group_title,),
    ).fetchall()
    return [r["slug"] for r in default]


def get_customized_search_groups(db: psycopg.Connection) -> set[str]:
    """소분류 순서를 한 번이라도 저장한 적 있는 대분류 집합. 검색 결과 정렬에서
    이 집합에 속한 대분류는 커스텀 순서를, 그 외에는 기존처럼 매칭 건수 내림차순을
    쓴다 — 대분류별로 "커스텀 고정 순서" 아니면 "건수순" 둘 중 하나만 적용해서 부분
    커스텀으로 순서가 헷갈리는 상황을 피한다."""
    rows = db.execute(
        "SELECT DISTINCT cl.group_title_ko FROM search_category_order sco "
        "JOIN category_localization cl ON cl.slug = sco.category"
    ).fetchall()
    groups = {r["group_title_ko"] for r in rows}
    user = current_user()
    if user is not None:
        prefix = "search_category_order:"
        mine = db.execute(
            "SELECT key FROM user_settings WHERE user_id = %s AND key LIKE %s", (user["id"], prefix + "%")
        ).fetchall()
        groups |= {r["key"][len(prefix):] for r in mine}
    return groups


def get_search_results(db: psycopg.Connection, q: str) -> dict:
    """items_search(챗봇용으로 이미 구축된 pg_trgm 인덱스 테이블)를 ILIKE로 조회해서
    카테고리별로 묶는다. name/title뿐 아니라 description/raw_attrs 속성값까지 포함된
    search_text를 대상으로 하므로 챗봇 검색과 결과가 일관된다. 카테고리 그룹(대분류)
    표시 순서는 get_search_group_order()를 따른다. 같은 그룹 안에서는 사용자가
    소분류 순서를 커스터마이징한 적 있으면 그 순서를, 아니면 매칭 건수 내림차순을
    쓴다. 건수·카테고리당 상위 SEARCH_PER_CATEGORY건·라벨을 쿼리 한 번으로 가져온다
    (카테고리마다 ILIKE를 다시 돌리면 짧은 검색어에서 수 초가 걸렸다).
    정제 검색 글자(refined.search, refined_index.py)가 있으면 그걸 찾는다 — 정제 데이터가 웹앱의 원본.
    첫 단어나 끝 단어가 카테고리 이름이면('직업 조선공', '조선공 직업') 그 카테고리 안에서만 나머지 글자를 찾는다.
    둘 다 카테고리 이름이면 첫 단어를 쓴다."""
    only_category = None
    words = q.split()
    if len(words) > 1:
        for label, rest in ((words[0], words[1:]), (words[-1], words[:-1])):
            found = db.execute("SELECT slug FROM category_localization WHERE label_ko = %s", (label,)).fetchone()
            if found:
                only_category, q = found["slug"], " ".join(rest)
                break
    pattern = f"%{q}%"
    source = pgsql.SQL("refined.search" if _refined_on(db, "search") else "items_search")
    rows = db.execute(pgsql.SQL(
        "SELECT s.category, s.item_id, s.name, s.title, s.cnt, cl.group_title_ko, cl.label_ko FROM ("
        "  SELECT category, item_id, name, title,"
        "         COUNT(*) OVER (PARTITION BY category) AS cnt,"
        "         ROW_NUMBER() OVER (PARTITION BY category ORDER BY item_id) AS rn"
        "  FROM {} WHERE search_text ILIKE %s AND (%s::text IS NULL OR category = %s)"
        ") s LEFT JOIN category_localization cl ON cl.slug = s.category "
        "WHERE s.rn <= %s ORDER BY s.category, s.rn").format(source),
        (pattern, only_category, only_category, SEARCH_PER_CATEGORY),
    ).fetchall()
    if not rows:
        return {"groups": [], "total": 0}

    counts = []
    entries_by_category: dict[str, list[dict]] = {}
    for r in rows:
        category = r["category"]
        if category not in entries_by_category:
            entries_by_category[category] = []
            counts.append(r)
        entries_by_category[category].append(
            {"item_id": r["item_id"], "name": r["name"] or r["title"] or r["item_id"]}
        )

    # 퀘스트는 같은 이름이 도시마다 있어서 수주 위치 "[리스본]"을 이름 앞에 보여준다
    places = quest_place_labels(db, [e["item_id"] for e in entries_by_category.get("quest", [])])
    for e in entries_by_category.get("quest", []):
        e["place"] = places.get(e["item_id"], "")

    group_rank = {title: i for i, title in enumerate(get_search_group_order(db))}
    customized_groups = get_customized_search_groups(db)
    category_rank_cache: dict[str, dict[str, int]] = {}

    def within_group_key(c):
        group = c["group_title_ko"]
        if group in customized_groups:
            if group not in category_rank_cache:
                category_rank_cache[group] = {
                    cat: i for i, cat in enumerate(get_effective_category_order(db, group))
                }
            ranks = category_rank_cache[group]
            return ranks.get(c["category"], len(ranks))
        return -c["cnt"]

    counts.sort(key=lambda c: (group_rank.get(c["group_title_ko"], len(group_rank)), within_group_key(c)))

    groups = []
    total = 0
    for c in counts:
        category = c["category"]
        cnt = c["cnt"]
        total += cnt
        entries = entries_by_category[category]
        groups.append(
            {
                "category": category,
                "category_label": c["label_ko"] or category,
                "count": cnt,
                "entries": entries,
                "more": cnt - len(entries),
            }
        )
    return {"groups": groups, "total": total}


@app.route("/search")
def search():
    db = get_db()
    q = request.args.get("q", "").strip()
    results = get_search_results(db, q) if q else {"groups": [], "total": 0}
    return render_template("search.html", q=q, results=results)


_LINK_RE = re.compile(r'<a href="/([A-Za-z]+)/(\d+)">(.*?)</a>', re.S)


def _html_text_links(html) -> tuple[str, list[dict]]:
    """정제 값 HTML(refined_value가 만든 링크·표) → 비교 화면이 쓰는 원본 형식(글자 + 링크 목록). 표의 행은 줄로."""
    s = re.sub(r"</t[dh]>", " ", re.sub(r"</tr>", "\n", str(html)))
    links = [{"category": m.group(1), "item_id": int(m.group(2)),
              "text": html_lib.unescape(re.sub(r"<[^>]+>", "", m.group(3)))} for m in _LINK_RE.finditer(s)]
    text = html_lib.unescape(re.sub(r"<[^>]+>", "", s))
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip()), links


def refined_compare_parts(db: psycopg.Connection, category: str, item_id: int) -> tuple[list, list] | None:
    """비교용 속성·표(원본 형식)를 정제 데이터로 — 상세 화면과 같은 배치(refined_display)를 쓴다.
    정제 데이터가 없는 카테고리·항목(NAS, 적재 이후 추가)은 None → 원본 그대로 비교."""
    meta = refined_category(db, category)
    if meta is None:
        return None
    rec = db.execute(pgsql.SQL("SELECT * FROM {} WHERE item_id = %s").format(pgsql.Identifier("refined", category)),
                     (item_id,)).fetchone()
    if rec is None:
        return None
    overridden = {r["field"] for r in db.execute(
        "SELECT field FROM refined.overrides WHERE category = %s AND item_id = %s", (category, item_id))
    } if _refined_table_exists(db, "overrides") else set()
    acquisitions = db.execute(
        'SELECT "종류", "출처", "상세", "원본 표에 없음", "채집 구분" FROM refined.item_acquisitions '
        'WHERE category = %s AND item_id = %s ORDER BY "순서"', (category, item_id),
    ).fetchall() if _refined_table_exists(db, "item_acquisitions") else []
    rows = load_item_rows(db, category, item_id)
    # 판매 표는 비교에서 원본 표 그대로(sales=False) — 도시 교역품 수십 줄을 나란히 놓는 용도가 아님
    # 아래에서 HTML의 링크를 다시 읽으므로 공개 화면에서도 링크를 다 만든다(선박 재질 id도 여기서 나온다).
    # 공개 화면의 링크 제한은 템플릿이 그릴 때(with_links → item_link) 적용된다
    g.full_links = True
    try:
        display = refined_display(rows, meta["fields"], rec, refined_names(db, meta["fields"]), overridden,
                                  {"acquisitions": acquisitions, "sales": False})
    finally:
        g.pop("full_links", None)
    attrs, tables = [], []
    for n, d in enumerate(display):
        if d["type"] == "raw":
            r = d["row"]
            if r["type"] == "attr":
                attrs.append({"label": r["label"], "text": r["text"], "links": r["links"], "position": n,
                              "images": r.get("images", [])})
            else:
                tables.append({"label": r["heading"], "headers": r["headers"], "rows": r["rows"], "position": n})
        elif d["type"] == "table" and "headers" in d:
            tables.append({"label": d["heading"], "headers": d["headers"], "position": n, "rows": [
                [dict(zip(("text", "links"), _html_text_links(c))) for c in row] for row in d["rows"]]})
        elif d["type"] in ("attr", "table"):
            text, links = _html_text_links(d["html"])
            attrs.append({"label": d.get("label") or d["heading"], "text": text, "links": links, "position": n})
    return attrs, tables


def load_compare_item(db: psycopg.Connection, category: str, item_id: int) -> dict | None:
    item = db.execute(
        "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core "
        "WHERE category = %s AND item_id = %s",
        (category, item_id),
    ).fetchone()
    if item is None:
        return None
    # 정제 데이터가 웹앱의 원본 — 비교도 정제 값(상세 화면과 같은 배치)으로. 없으면 아래 크롤링 원본.
    refined_parts = refined_compare_parts(db, category, item_id)
    if refined_parts:
        return {"category": category, "item_id": item_id, "name": item["name"] or str(item_id),
                "category_label": get_category_label(db, category), "key": f"{category}:{item_id}",
                "attrs": refined_parts[0], "tables": refined_parts[1], "refined": True}
    attrs = [
        {"label": r["label"], "text": r["text"], "links": _parse_links(r["links_json"]), "position": r["position"]}
        for r in db.execute(
            "SELECT label, text, links_json, position FROM raw_attrs "
            "WHERE category = %s AND item_id = %s ORDER BY position, insert_seq",
            (category, item_id),
        )
    ]
    tables = [
        {
            "label": r["label"],
            "headers": json.loads(r["headers_json"]),
            "rows": json.loads(r["rows_json"]),
            "position": r["position"],
        }
        for r in db.execute(
            "SELECT label, headers_json, rows_json, position FROM raw_tables "
            "WHERE category = %s AND item_id = %s ORDER BY position, insert_seq",
            (category, item_id),
        )
    ]
    return {
        "category": category,
        "item_id": item_id,
        "name": item["name"] or str(item_id),
        "category_label": get_category_label(db, category),
        "key": f"{category}:{item_id}",
        "attrs": attrs,
        "tables": tables,
    }


@app.route("/compare")
def compare_page():
    """여러 항목(카테고리 무관)을 나란히 비교한다. 비교 목록은 브라우저 localStorage에 있고
    (static/compare.js), 이 페이지는 URL의 items=category:id,... 만 보고 그린다 — items가
    없으면 compare.js가 localStorage 목록으로 다시 이동시킨다."""
    return render_template("compare.html", **compare_data())


def compare_data() -> dict:
    """비교 계산 — 화면(compare_page)과 API(/api/v1/compare)가 같이 쓴다. 입력은 request.args."""
    db = get_db()
    items = [it for c, i in parse_compare_keys(request.args.get("items")) if (it := load_compare_item(db, c, i))]
    # 선박은 materials=<선박id>:<재질id> 로 기본 재질을 바꿔 내구도/돛을 환산해서 비교한다
    material_groups = []
    if any(it["category"] == "ship" for it in items):
        materials = load_ship_materials(db)
        material_groups = group_materials(materials)
        choices = parse_material_choices(request.args.get("materials"))
        for n, it in enumerate(items):
            original = ship_material_id(it) if it["category"] == "ship" else None
            if original in materials:
                selected = choices.get(it["item_id"], original)
                items[n] = {**apply_material(it, materials, selected),
                            "material": {"original": original, "selected": selected}}
    return {"items": items, "sections": build_compare_sections(items), "material_groups": material_groups}


def load_ship_materials(db: psycopg.Connection) -> dict[int, dict]:
    """선박 기본 재질(shipBaseMaterial) 전부와 내구도/세로돛/가로돛 % — {item_id: {item_id, name, pct}}.
    정제 데이터(refined.shipBaseMaterial '내구도(%)' 등)가 있으면 그것을, 없으면 크롤링 원본 속성을 읽는다."""
    materials: dict[int, dict] = {}
    if _refined_table_exists(db, "shipBaseMaterial"):
        cols = pgsql.SQL(", ").join(pgsql.Identifier(f"{s}(%)") for s in MATERIAL_STATS)
        for r in db.execute(pgsql.SQL('SELECT item_id, name, {} FROM refined."shipBaseMaterial" ORDER BY item_id').format(cols)):
            materials[r["item_id"]] = {"item_id": r["item_id"], "name": r["name"],
                                       "pct": {s: r[f"{s}(%)"] for s in MATERIAL_STATS if r[f"{s}(%)"] is not None}}
        return materials
    for r in db.execute(
        "SELECT ic.item_id, COALESCE(ic.name, ic.title) AS name, ra.label, ra.text "
        "FROM items_core ic JOIN raw_attrs ra ON ra.category = ic.category AND ra.item_id = ic.item_id "
        "WHERE ic.category = 'shipBaseMaterial' AND ra.label = ANY(%s) ORDER BY ic.item_id",
        (list(MATERIAL_STATS),),
    ):
        m = materials.setdefault(r["item_id"], {"item_id": r["item_id"], "name": r["name"], "pct": {}})
        pct = parse_number((r["text"] or "").replace("%", ""))
        if pct is not None:
            m["pct"][r["label"]] = int(pct) if pct.is_integer() else pct  # 목록에 "140%"로 보이게
    return materials


@app.route("/compare/search")
def compare_search():
    """비교 페이지 검색창용. 상세 검색(/search)은 속성값까지 뒤져서 흔한 이름은 결과가 너무
    많으므로, 여기선 이름만 보고 정확히 일치 > 앞부분 일치 > 짧은 이름 순으로 20건만 준다."""
    q = request.args.get("q", "").strip()
    if not q:
        return {"results": []}
    # 생산 담기 페이지는 레시피와 변성연금만("recipe,transmutation")
    categories = [c for c in request.args.get("category", "").split(",") if c] or None
    db = get_db()
    rows = db.execute(
        "SELECT ic.category, ic.item_id, COALESCE(ic.name, ic.title) AS name, cl.label_ko "
        "FROM items_core ic LEFT JOIN category_localization cl ON cl.slug = ic.category "
        "WHERE COALESCE(ic.name, ic.title) ILIKE %s AND (%s::text[] IS NULL OR ic.category = ANY(%s)) "
        "ORDER BY COALESCE(ic.name, ic.title) = %s DESC, COALESCE(ic.name, ic.title) ILIKE %s DESC, "
        "length(COALESCE(ic.name, ic.title)), ic.category, ic.item_id LIMIT 20",
        (f"%{q}%", categories, categories, q, f"{q}%"),
    ).fetchall()
    # 퀘스트는 같은 이름이 도시마다 있어서(안전대책 등) 수주 위치(의뢰 장소)를 "[리스본]"처럼 붙인다
    places = quest_place_labels(db, [r["item_id"] for r in rows if r["category"] == "quest"])
    return {
        "results": [
            {
                "key": f"{r['category']}:{r['item_id']}",
                "name": r["name"],
                "category_label": r["label_ko"] or r["category"],
                **({"place": places[r["item_id"]]} if places.get(r["item_id"]) and r["category"] == "quest" else {}),
            }
            for r in rows
        ]
    }


QUEST_PLACE_LABEL_MAX = 3  # 검색 결과에 보여줄 의뢰 장소 수(나머지는 "외 N")


def quest_place_label(places: list[dict] | None) -> str:
    """의뢰 장소 참조 목록 → "[리스본]", "[런던, 세비야, 리스본 외 2]". 없으면 빈 글자."""
    names = [p["name"] for p in places or [] if p.get("name")]
    if not names:
        return ""
    more = len(names) - QUEST_PLACE_LABEL_MAX
    return "[" + ", ".join(names[:QUEST_PLACE_LABEL_MAX]) + (f" 외 {more}" if more > 0 else "") + "]"


def quest_place_labels(db: psycopg.Connection, ids: list[int]) -> dict[int, str]:
    """퀘스트 id → 수주 위치 글자(quest_place_label). 정제 데이터가 없으면(공개 화면 등) 빈 dict."""
    if not ids or not _refined_on(db, "quest"):
        return {}
    return {r["item_id"]: quest_place_label(r["의뢰 장소"]) for r in db.execute(
        'SELECT item_id, "의뢰 장소" FROM refined.quest WHERE item_id = ANY(%s)', (ids,))}


def get_link_matches(db: psycopg.Connection, name: str) -> list[dict]:
    """이름이 정확히 일치하는 항목을 전부 찾는다. get_search_results()와 동일하게
    name이 비어있는 카테고리는 title로 대신 매칭한다."""
    return db.execute(
        "SELECT category, item_id, COALESCE(name, title) AS display_name FROM items_core "
        "WHERE COALESCE(name, title) = %s ORDER BY category, item_id",
        (name,),
    ).fetchall()


@app.route("/link/<name>")
def link_resolver(name):
    """Wiki.js 문서에서 `[표시텍스트](/link/이름)`으로 쓰면 정확한 카테고리/item_id
    경로를 몰라도 항목 이름만으로 해당 Wiki.js 문서로 이동할 수 있게 해주는 리졸버.
    매칭이 1건이면 바로 리다이렉트하고, 여러 건(같은 이름이 다른 카테고리에도 있는 경우)
    또는 0건이면 목록/안내 페이지를 보여준다."""
    db = get_db()
    matches = get_link_matches(db, name)
    if len(matches) == 1:
        m = matches[0]
        return redirect(f"{WIKIJS_PUBLIC_URL}/ko/dho/{m['category']}/{m['item_id']}")
    return render_template(
        "link_result.html",
        name=name,
        matches=[
            {
                "category": m["category"],
                "category_label": get_category_label(db, m["category"]),
                "item_id": m["item_id"],
                "display_name": m["display_name"],
                "wiki_url": f"{WIKIJS_PUBLIC_URL}/ko/dho/{m['category']}/{m['item_id']}",
            }
            for m in matches
        ],
    )


@app.route("/settings")
def settings():
    # 설정은 메뉴별 하위 페이지로 나뉜다 — 첫 화면은 계정 관리
    return redirect(url_for("settings_account"))


GAME_SERVERS = ["헬레네", "폴라리스", "에이레네"]
GAME_NAME_MAX = 50
GAME_EMAIL_MAX = 254


RATE_CALC_KEY = "rate_calc_bases"  # 기준 시세 계산기 서버별 기준값 — user_settings 키이자 비로그인 쿠키 이름
RATE_NUMBER_RE = re.compile(r"-?(\d+\.?\d*|\.\d+)")


def _rate_value(value) -> str | None:
    """기준값 한 칸(static/rate_calc.js와 같은 규칙: 쉼표·공백 허용, 0이 아닌 숫자). 못 읽으면 None."""
    if not isinstance(value, str) or len(value) > 30:
        return None
    text = re.sub(r"[,\s]", "", value)
    if not RATE_NUMBER_RE.fullmatch(text) or float(text) == 0:
        return None
    return value.strip()


def get_rate_calc_bases() -> dict:
    """게임 서버별 기준값 {서버: {r1, r2}}. 로그인 사용자는 계정에, 비로그인은 쿠키에 둔다.
    로그인 사용자도 계정에 값이 없으면 쿠키를 읽어서, 로그인 전에 정한 기준값이 이어진다."""
    mine = get_user_setting(RATE_CALC_KEY)
    raw = mine if mine is not None else unquote(request.cookies.get(RATE_CALC_KEY, ""))
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        data = {}
    bases = {}
    for server in GAME_SERVERS:
        entry = data.get(server) if isinstance(data, dict) else None
        if isinstance(entry, dict):
            r1, r2 = _rate_value(entry.get("r1")), _rate_value(entry.get("r2"))
            if r1 and r2:
                bases[server] = {"r1": r1, "r2": r2}
    return bases


@app.route("/rate-calc/bases", methods=["GET", "POST"])
def rate_calc_bases():
    """기준 시세 계산기(static/rate_calc.js)의 서버별 기준값. POST {server, r1, r2}는 그 서버 값만 바꾼다."""
    bases = get_rate_calc_bases()
    if request.method == "GET":
        return {"servers": GAME_SERVERS, "bases": bases}
    body = request.get_json(silent=True) or {}
    server, r1, r2 = body.get("server"), _rate_value(body.get("r1")), _rate_value(body.get("r2"))
    if server not in GAME_SERVERS or not r1 or not r2:
        abort(400)
    bases[server] = {"r1": r1, "r2": r2}
    value = json.dumps(bases, ensure_ascii=False)
    result = {"servers": GAME_SERVERS, "bases": bases}
    if current_user() is not None:
        set_user_setting(RATE_CALC_KEY, value)
        return result
    response = make_response(result)
    response.set_cookie(RATE_CALC_KEY, quote(value), max_age=365 * 24 * 3600, samesite="Lax")
    return response


def game_nations(db: psycopg.Connection) -> list[str]:
    """캐릭터 국가 선택지 — 국가 카테고리 항목 이름(원본 사이트 순서)."""
    return [r["name"] for r in db.execute("SELECT name FROM items_core WHERE category = 'nation' ORDER BY item_id")]


@app.route("/settings/account")
def settings_account():
    """게임 계정 관리. view=account(계정 → 서버 → 캐릭터) / server(서버 → 캐릭터)."""
    view = "server" if request.args.get("view") == "server" else "account"
    db = get_db()
    user = current_user()
    accounts, by_server = [], {s: [] for s in GAME_SERVERS}
    if user is not None:
        accounts = db.execute(
            "SELECT id, name, email FROM game_accounts WHERE user_id = %s ORDER BY id", (user["id"],)
        ).fetchall()
        chars = db.execute(
            "SELECT c.id, c.account_id, c.server, c.name, c.nation, a.name AS account_name "
            "FROM game_characters c JOIN game_accounts a ON a.id = c.account_id "
            "WHERE a.user_id = %s ORDER BY c.id",
            (user["id"],),
        ).fetchall()
        for a in accounts:
            a["servers"] = {s: [] for s in GAME_SERVERS}
            a["count"] = 0
        acc_by_id = {a["id"]: a for a in accounts}
        for c in chars:
            acc_by_id[c["account_id"]]["servers"].setdefault(c["server"], []).append(c)
            acc_by_id[c["account_id"]]["count"] += 1
            by_server.setdefault(c["server"], []).append(c)
    return render_template("settings.html", section="account", view=view, accounts=accounts,
                           by_server=by_server, servers=GAME_SERVERS, nations=game_nations(db))


def _game_form_text(field: str, max_len: int) -> str:
    value = request.form.get(field, "").strip()
    if not value or len(value) > max_len:
        abort(400)
    return value


def _game_account_form() -> tuple[str, str]:
    name = _game_form_text("name", GAME_NAME_MAX)
    email = _game_form_text("email", GAME_EMAIL_MAX)
    if "@" not in email:
        abort(400)
    return name, email


def _game_character_form() -> tuple[str, str, str]:
    server = request.form.get("server", "")
    nation = request.form.get("nation", "")
    if server not in GAME_SERVERS or nation not in game_nations(get_db()):
        abort(400)
    return server, _game_form_text("name", GAME_NAME_MAX), nation


def _game_write(sql: str, params: tuple) -> int:
    """게임 계정/캐릭터 쓰기. 바뀐 행이 없으면(남의 것이거나 없는 id) 404."""
    wdb = get_write_db()
    try:
        n = wdb.execute(sql, params).rowcount
        wdb.commit()
    finally:
        wdb.close()
    if n == 0:
        abort(404)
    return n


def _back_to_accounts():
    # 추가·수정·삭제는 계정별 탭에서만 한다(서버별 탭은 조회 전용)
    return redirect(url_for("settings_account"))


@app.route("/settings/account/accounts", methods=["POST"])
@login_required_for_settings
def game_account_add():
    name, email = _game_account_form()
    _game_write("INSERT INTO game_accounts (user_id, name, email) VALUES (%s, %s, %s)",
                (current_user()["id"], name, email))
    return _back_to_accounts()


@app.route("/settings/account/accounts/<int:account_id>/edit", methods=["POST"])
@login_required_for_settings
def game_account_edit(account_id):
    name, email = _game_account_form()
    _game_write("UPDATE game_accounts SET name = %s, email = %s WHERE id = %s AND user_id = %s",
                (name, email, account_id, current_user()["id"]))
    return _back_to_accounts()


@app.route("/settings/account/accounts/<int:account_id>/delete", methods=["POST"])
@login_required_for_settings
def game_account_delete(account_id):
    _game_write("DELETE FROM game_accounts WHERE id = %s AND user_id = %s", (account_id, current_user()["id"]))
    return _back_to_accounts()


@app.route("/settings/account/characters", methods=["POST"])
@login_required_for_settings
def game_character_add():
    server, name, nation = _game_character_form()
    try:
        account_id = int(request.form.get("account_id", ""))
    except ValueError:
        abort(400)
    # 본인 계정일 때만 INSERT된다(SELECT가 비면 0행 → 404)
    _game_write(
        "INSERT INTO game_characters (account_id, server, name, nation) "
        "SELECT id, %s, %s, %s FROM game_accounts WHERE id = %s AND user_id = %s",
        (server, name, nation, account_id, current_user()["id"]),
    )
    return _back_to_accounts()


@app.route("/settings/account/characters/<int:character_id>/edit", methods=["POST"])
@login_required_for_settings
def game_character_edit(character_id):
    server, name, nation = _game_character_form()
    _game_write(
        "UPDATE game_characters c SET server = %s, name = %s, nation = %s FROM game_accounts a "
        "WHERE c.id = %s AND a.id = c.account_id AND a.user_id = %s",
        (server, name, nation, character_id, current_user()["id"]),
    )
    return _back_to_accounts()


@app.route("/settings/account/characters/<int:character_id>/delete", methods=["POST"])
@login_required_for_settings
def game_character_delete(character_id):
    _game_write(
        "DELETE FROM game_characters c USING game_accounts a "
        "WHERE c.id = %s AND a.id = c.account_id AND a.user_id = %s",
        (character_id, current_user()["id"]),
    )
    return _back_to_accounts()


def completion_parents(db: psycopg.Connection, category: str, item_id: int) -> list[tuple[str, int]]:
    """이 항목을 함께 완료로 만드는 항목(정제 데이터, completion.py 설명 참고)."""
    if category == "discovery":
        rows = db.execute(
            "SELECT 'quest' AS c, item_id FROM refined.quest WHERE \"발견물\" = %(id)s "
            "UNION ALL SELECT 'treasureMap', item_id FROM refined.\"treasureMap\" WHERE \"발견물\" = %(id)s "
            "UNION ALL SELECT 'shipwreck', item_id FROM refined.shipwreck WHERE \"발견물\" = %(id)s "
            "UNION ALL SELECT 'legacy', item_id FROM refined.legacy WHERE \"발견물\" = %(id)s ORDER BY 1, 2",
            {"id": item_id},
        )
    elif category == "legacy":
        rows = db.execute(
            "SELECT 'legacyTheme' AS c, \"테마\" AS item_id FROM refined.legacy WHERE item_id = %s AND \"테마\" IS NOT NULL",
            (item_id,),
        )
    elif category == "treasureMap":
        rows = db.execute(
            "SELECT 'memorialAlbum' AS c, item_id FROM refined.\"memorialAlbum\" WHERE \"항목\" @> %s ORDER BY item_id",
            (Jsonb([{"아이템": {"category": "treasureMap", "item_id": item_id}}]),),
        )
    else:
        return []
    return [(r["c"], r["item_id"]) for r in rows]


def completion_eligible(db: psycopg.Connection, category: str, item_id: int) -> bool:
    """부관은 '구조' 칸이 예인 부관만 구조를 기록한다(plan-rescue-jobchange.md). 다른 카테고리는 모두 대상."""
    if category != "aide":
        return True
    return bool(db.execute('SELECT 1 FROM refined.aide WHERE item_id = %s AND "구조"', (item_id,)).fetchone())


def user_characters(db: psycopg.Connection, user_id: int) -> list[dict]:
    """사용자가 등록한 캐릭터 — 계정, 서버(GAME_SERVERS 순서), 등록 순."""
    chars = db.execute(
        "SELECT c.id, c.server, c.name, a.id AS account_id, a.name AS account_name FROM game_characters c "
        "JOIN game_accounts a ON a.id = c.account_id WHERE a.user_id = %s ORDER BY a.id, c.id",
        (user_id,),
    ).fetchall()
    order = {s: i for i, s in enumerate(GAME_SERVERS)}
    chars.sort(key=lambda c: (c["account_id"], order.get(c["server"], len(order)), c["id"]))
    return chars


def character_completion(db: psycopg.Connection, category: str, item_id: int) -> dict | None:
    """상세 화면 '완료' 팝업 — 로그인 사용자의 캐릭터별 완료 상태. 대상 카테고리가 아니거나 비로그인·공개 화면이면 None."""
    user = current_user()
    if category not in completion.CATEGORIES or user is None or public_mode() or not completion_eligible(db, category, item_id):
        return None
    chars = user_characters(db, user["id"])
    key = (category, item_id)
    srcs = completion.sources(lambda c, i: completion_parents(db, c, i), key)
    parts = [("legacy", r["item_id"]) for r in db.execute(
        "SELECT item_id FROM refined.legacy WHERE \"테마\" = %s ORDER BY item_id", (item_id,)
    )] if category == "legacyTheme" else []
    keys = {key, *srcs, *parts}
    done = {c["id"]: set() for c in chars}
    if chars:
        for r in db.execute(
            "SELECT character_id, category, item_id FROM character_completions "
            "WHERE character_id = ANY(%s) AND category = ANY(%s) AND item_id = ANY(%s)",
            (list(done), list({k[0] for k in keys}), list({k[1] for k in keys})),
        ):
            if (r["category"], r["item_id"]) in keys:
                done[r["character_id"]].add((r["category"], r["item_id"]))
    names = {}
    if srcs:
        for r in db.execute(
            "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core WHERE item_id = ANY(%s)",
            ([i for _, i in srcs],),
        ):
            names[(r["category"], r["item_id"])] = r["name"]
    labels = {c: get_category_label(db, c) for c in {s[0] for s in srcs}}
    for c in chars:
        st = completion.status(key, done[c["id"]], srcs, parts)
        st["via"] = [{"label": labels[s[0]], "name": names.get(s, str(s[1])),
                      "url": url_for("item_detail", category=s[0], item_id=s[1])} for s in st["via"]]
        c.update(st)
    return {"characters": chars, "done_count": sum(c["done"] for c in chars), "parts_count": len(parts),
            "label": completion.label(category)}


@app.route("/completions", methods=["POST"])
def completion_toggle():
    """완료 팝업 체크박스 — {character_id, category, item_id, done}. 본인 캐릭터가 아니면 404."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    body = request.get_json(silent=True) or {}
    character_id, category, item_id, done = (body.get(k) for k in ("character_id", "category", "item_id", "done"))
    if (category not in completion.CATEGORIES or not isinstance(done, bool)
            or not all(isinstance(v, int) and not isinstance(v, bool) for v in (character_id, item_id))):
        abort(400)
    db = get_db()
    if (db.execute("SELECT 1 FROM items_core WHERE category = %s AND item_id = %s", (category, item_id)).fetchone() is None
            or not completion_eligible(db, category, item_id)):
        abort(404)
    if db.execute(
        "SELECT 1 FROM game_characters c JOIN game_accounts a ON a.id = c.account_id WHERE c.id = %s AND a.user_id = %s",
        (character_id, user["id"]),
    ).fetchone() is None:
        abort(404)
    wdb = get_write_db()
    try:
        if done:
            wdb.execute("INSERT INTO character_completions (character_id, category, item_id) VALUES (%s, %s, %s) "
                        "ON CONFLICT DO NOTHING", (character_id, category, item_id))
        else:
            wdb.execute("DELETE FROM character_completions WHERE character_id = %s AND category = %s AND item_id = %s",
                        (character_id, category, item_id))
        wdb.commit()
    finally:
        wdb.close()
    return "", 204


@app.route("/settings/users")
def settings_users():
    # 로그인한 적 있는 계정 목록. 설정 화면 자체가 허용 계정 전용(gate_full_site)이라 따로 막지 않는다.
    users = get_db().execute(
        "SELECT email, name, created_at, last_login_at FROM users ORDER BY last_login_at DESC"
    ).fetchall()
    for u in users:
        u["allowed"] = is_allowed(u)
    return render_template("settings.html", section="users", users=users)


SHARES_LIST_LIMIT = 100


@app.route("/settings/shares")
def settings_shares():
    """공유하기로 만든 공유 페이지 현황(plan-share-stats.md). 같은 결과는 재사용되므로 건수 = 서로 다른 공유 페이지 수."""
    db = get_db()
    summary = db.execute(
        "SELECT COUNT(*) AS total, "
        "COUNT(*) FILTER (WHERE created_at > now() - interval '24 hours') AS day, "
        "COUNT(*) FILTER (WHERE created_at > now() - interval '7 days') AS week FROM shared_results"
    ).fetchone()
    by_kind = {r["kind"]: r["n"] for r in db.execute("SELECT kind, COUNT(*) AS n FROM shared_results GROUP BY kind")}
    shares = db.execute(
        "SELECT s.token, s.kind, s.title, s.created_at, u.email AS created_by_email "
        "FROM shared_results s LEFT JOIN users u ON u.id = s.created_by ORDER BY s.created_at DESC LIMIT %s",
        (SHARES_LIST_LIMIT,),
    ).fetchall()
    return render_template("settings.html", section="shares", share_summary=summary, share_by_kind=by_kind,
                           shares=shares, save_kinds=SAVE_KINDS, shares_limit=SHARES_LIST_LIMIT)


API_KEY_PREFIX = "dho_"


API_KEY_SCOPES = {"api": "API(/api/v1)", "chat": "챗봇(음성 비서 등)"}


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def api_key_row(key: str) -> dict | None:
    """폐기 안 된 API 키(id, scope, created_by). last_used_at은 API_KEY_TOUCH_SECONDS 간격으로만 갱신한다."""
    if not key:
        return None
    db = get_db()
    row = db.execute(
        "SELECT id, scope, created_by, last_used_at FROM api_keys WHERE key_hash = %s AND revoked_at IS NULL",
        (hash_api_key(key),),
    ).fetchone()
    if row is not None and (row["last_used_at"] is None
                            or row["last_used_at"] < datetime.now(timezone.utc) - timedelta(seconds=API_KEY_TOUCH_SECONDS)):
        db.execute("UPDATE api_keys SET last_used_at = now() WHERE id = %s", (row["id"],))
        db.commit()
    return row


@app.route("/settings/api-keys")
def settings_api_keys():
    """외부 개발자용 API 키 목록(plan-public-api.md). 방금 발급한 키 원문은 세션에서 한 번만 꺼내 보여준다."""
    keys = get_db().execute(
        "SELECT k.id, k.name, k.key_prefix, k.scope, k.created_at, k.last_used_at, k.revoked_at, u.email AS created_by_email "
        "FROM api_keys k LEFT JOIN users u ON u.id = k.created_by ORDER BY k.revoked_at IS NOT NULL, k.created_at DESC"
    ).fetchall()
    return render_template("settings.html", section="api_keys", api_keys=keys, api_key_scopes=API_KEY_SCOPES, new_api_key=session.pop("new_api_key", None))


@app.route("/settings/api-keys", methods=["POST"])
def settings_api_key_create():
    name = request.form.get("name", "").strip()[:100]
    if not name:
        abort(400)
    scope = request.form.get("scope", "api")
    if scope not in API_KEY_SCOPES:
        abort(400)
    key = API_KEY_PREFIX + secrets.token_urlsafe(32)
    user = current_user()
    if scope == "chat" and user is None:  # chat 키는 발급자가 대화 주인이라 로그인 사용자만
        abort(403)
    db = get_db()
    db.execute("INSERT INTO api_keys (name, key_hash, key_prefix, created_by, scope) VALUES (%s, %s, %s, %s, %s)",
               (name, hash_api_key(key), key[:len(API_KEY_PREFIX) + 6], user["id"] if user else None, scope))
    db.commit()
    session["new_api_key"] = {"name": name, "key": key}
    return redirect(url_for("settings_api_keys"))


@app.route("/settings/api-keys/<int:key_id>/revoke", methods=["POST"])
def settings_api_key_revoke(key_id):
    db = get_db()
    db.execute("UPDATE api_keys SET revoked_at = now() WHERE id = %s AND revoked_at IS NULL", (key_id,))
    db.commit()
    return redirect(url_for("settings_api_keys"))


@app.route("/settings/display")
def settings_display():
    return render_template("settings.html", section="display", themes=SITE_THEMES, fonts=SITE_FONTS,
                           font_key=get_site_choice("site_font", SITE_FONTS), saved=request.args.get("saved"))


@app.route("/settings/display", methods=["POST"])
@login_required_for_settings
def settings_display_save():
    theme, font = request.form.get("theme"), request.form.get("font")
    if theme not in SITE_THEMES or font not in SITE_FONTS:
        abort(400)
    set_user_setting("site_theme", theme)
    set_user_setting("site_font", font)
    return redirect(url_for("settings_display", saved=1))


@app.route("/settings/produce")
def settings_produce():
    return render_template("settings.html", section="produce", stop_penalty=get_produce_stop_penalty(get_db()),
                           stop_penalty_default=PRODUCE_STOP_PENALTY_DEFAULT)


@app.route("/settings/search")
def settings_search():
    db = get_db()
    customized_groups = get_customized_search_groups(db)
    groups = []
    for title in get_search_group_order(db):
        labels = {
            r["slug"]: r["label_ko"]
            for r in db.execute(
                "SELECT slug, label_ko FROM category_localization WHERE group_title_ko = %s", (title,)
            ).fetchall()
        }
        categories = [
            {"slug": slug, "label": labels.get(slug, slug)}
            for slug in get_effective_category_order(db, title)
        ]
        groups.append({"title": title, "categories": categories, "customized": title in customized_groups})
    return render_template("settings.html", section="search", groups=groups)


@app.route("/settings/ship-build")
def settings_ship_build():
    """선박 빌드 강화 칸(돛·포문·일반)별 재료 순서 — 사이트 전체 적용. 일반 칸은 세부 카테고리(선회·내파…·재질)로,
    그 안은 일반/캐시 재료로 나눠 보여준다. 카테고리는 성능으로 정해지고 순서는 카테고리 안에서만 바꾼다."""
    db = get_db()
    materials = ship_build_materials(db)
    by_id = {m["item_id"]: m for m in materials}
    orders = ship_material_order.slot_orders(materials, get_ship_material_order(db))
    slots = []
    for slot, ids in orders.items():
        cats = ship_material_order.GENERAL_CATEGORIES if slot == "일반" else [None]
        sections = []
        for cat in cats:
            items = [by_id[i] for i in ids if cat is None or ship_material_order.general_category(by_id[i]) == cat]
            # 재질 카테고리는 재질 효과(내구도·돛 %)별 소제목으로 나눈다 — 드롭다운도 그렇게 묶여서 순서는 그 안에서만 의미가 있다
            subs = ([(f"재질 · {label}" if label else "재질", [m for m in items if ship_material_order.material_effect_label(m) == label])
                     for label in dict.fromkeys(ship_material_order.material_effect_label(m) for m in items)]
                    if cat == "재질" and items else [(cat, items)])
            for name, part in subs:
                sections.append((name, [(title, [m for m in part if m["cash"] == cash])
                                        for title, cash in (("일반 재료", False), ("캐시 재료", True))]))
        slots.append({"name": slot, "sections": sections})
    return render_template("settings.html", section="ship_build", slots=slots, saved=request.args.get("saved"))


@app.route("/settings/ship-favorites")
def settings_ship_favorites():
    """선박 빌드 재료 즐겨찾기·비선호(계정별) — 칸(돛·포문·일반)별로 보여주고 빼기만 한다. 넣기는 선박 빌드 화면의 ☆·🚫."""
    materials = ship_build_materials(get_db())
    by_id = {m["item_id"]: m for m in materials}
    favorites = [i for i in get_ship_material_favorites() if i in by_id]
    dislikes = [i for i in get_ship_material_favorites(SHIP_DISLIKES_KEY) if i in by_id]
    orders = ship_material_order.slot_orders(materials, get_ship_material_order(get_db()))
    fav_slots = [(slot, [by_id[i] for i in ids if i in favorites]) for slot, ids in orders.items()]
    dislike_slots = [(slot, [by_id[i] for i in ids if i in dislikes]) for slot, ids in orders.items()]
    return render_template("settings.html", section="ship_favorites", fav_slots=fav_slots, favorites=favorites,
                           dislike_slots=dislike_slots, dislikes=dislikes)


@app.route("/settings/ship-build", methods=["POST"])
def settings_ship_build_save():
    """칸별 순서 JSON {칸: [item_id]}을 그대로 저장한다(형식이 틀린 칸은 버린다)."""
    order = ship_material_order.parse_saved(request.form.get("order"))
    if not order:
        abort(400)
    db = get_db()
    db.execute("INSERT INTO app_settings (key, value) VALUES ('ship_material_order', %s) "
               "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", (json.dumps(order, ensure_ascii=False),))
    db.commit()
    return redirect(url_for("settings_ship_build", saved=1))


@app.route("/settings/produce-stop-penalty", methods=["POST"])
@login_required_for_settings
def settings_produce_stop_penalty():
    try:
        value = float(request.form.get("value", ""))
    except ValueError:
        abort(400)
    if not 0 <= value <= 100_000:
        abort(400)
    set_user_setting("produce_stop_penalty", str(value))
    return redirect(url_for("settings_produce"))


@app.route("/settings/move-group", methods=["POST"])
@login_required_for_settings
def settings_move_group():
    db = get_db()
    order = get_search_group_order(db)
    title = request.form.get("group_title")
    direction = request.form.get("direction")
    if title in order:
        i = order.index(title)
        j = i - 1 if direction == "up" else i + 1
        if 0 <= j < len(order):
            order[i], order[j] = order[j], order[i]
    set_user_setting("search_group_order", json.dumps(order, ensure_ascii=False))
    return redirect(url_for("settings_search"))


@app.route("/settings/move-category", methods=["POST"])
@login_required_for_settings
def settings_move_category():
    db = get_db()
    category = request.form.get("category")
    direction = request.form.get("direction")
    row = db.execute(
        "SELECT group_title_ko FROM category_localization WHERE slug = %s", (category,)
    ).fetchone()
    if row is None:
        abort(404)
    group_title = row["group_title_ko"]

    order = get_effective_category_order(db, group_title)
    if category in order:
        i = order.index(category)
        j = i - 1 if direction == "up" else i + 1
        if 0 <= j < len(order):
            order[i], order[j] = order[j], order[i]
    set_user_setting(f"search_category_order:{group_title}", json.dumps(order, ensure_ascii=False))
    return redirect(url_for("settings_search"))


LIST_MAX_COLS = 7
LIST_MAX_AVG_LEN = 20  # 이보다 평균 글자 수가 긴 속성(예: 퀘스트 "진행" 같은 장문)은
# 목록 표의 컬럼으로 안 씀 — 원본 사이트가 카테고리마다 수작업으로 고른 "핵심 스탯"
# 컬럼(장비품: 분류/내구/공격/방어 등)을 흉내내되, 70개 카테고리를 전부 수작업으로
# 고르는 대신 "짧고 분류값스러운 속성일수록 목록에 어울린다"는 휴리스틱으로 자동 선정


def get_list_columns(db: psycopg.Connection, category: str) -> list[dict]:
    rows = db.execute(
        "SELECT label, AVG(LENGTH(text)) AS avg_len, MIN(position) AS pos "
        "FROM raw_attrs WHERE category = %s AND text IS NOT NULL AND text != '' AND label != '이미지' "
        "GROUP BY label ORDER BY pos, label",
        (category,),
    ).fetchall()

    columns = []
    for r in rows:
        if r["avg_len"] is None or r["avg_len"] > LIST_MAX_AVG_LEN:
            continue
        texts = [
            t["text"]
            for t in db.execute(
                "SELECT DISTINCT text FROM raw_attrs WHERE category = %s AND label = %s "
                "AND text IS NOT NULL AND text != ''",
                (category, r["label"]),
            ).fetchall()
        ]
        numeric = bool(texts) and all(_NUMERIC_RE.match(t) for t in texts)
        columns.append({"label": r["label"], "numeric": numeric})
        if len(columns) >= LIST_MAX_COLS:
            break
    return columns


@app.route("/<category>")
def category_list(category):
    db = get_db()
    total = db.execute(
        "SELECT COUNT(*) AS total FROM items_core WHERE category = %s", (category,)
    ).fetchone()["total"]
    if total == 0:
        abort(404)

    columns = get_list_columns(db, category)
    col_labels = [c["label"] for c in columns]

    # 이름 검색(q) — 공개 레시피 목록 요청으로 추가. 이름(없으면 title)에 포함되면 남긴다.
    q = request.args.get("q", "").strip()[:100]
    name_filter = ""
    filter_params: list = []
    if q:
        name_filter = " AND COALESCE(ic.name, ic.title) ILIKE %s"
        # LIKE 특수문자(\ % _)는 글자 그대로 찾게 이스케이프한다
        filter_params = ["%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"]
        total = db.execute(
            "SELECT COUNT(*) AS total FROM items_core ic WHERE ic.category = %s" + name_filter, [category, *filter_params]
        ).fetchone()["total"]

    # 정제 데이터가 있으면 목록도 정제 칸으로 보여준다(plan-refined-default-view.md). ?view=raw는 원본 열 목록.
    # refined 스키마가 없는 DB는 원본 목록 그대로.
    refined_meta = refined_category(db, category)
    if refined_meta and request.args.get("view") != "raw":
        return refined_category_list(db, category, refined_meta, q, name_filter, filter_params, total)

    # 기본 정렬은 최근 등록/수정순(updated_at desc) — 명시적으로 다른 컬럼을 클릭해
    # 정렬한 경우(sort 파라미터가 온 경우)에는 그 컬럼 기준 asc가 기본(기존 동작 유지).
    sort_param = request.args.get("sort")
    sort = sort_param or "updated_at"
    if sort not in ({"item_id", "name", "updated_at"} | set(col_labels)):
        sort = "updated_at"
    dir_param = request.args.get("dir")
    if dir_param:
        direction = "desc" if dir_param == "desc" else "asc"
    else:
        direction = "desc" if sort == "updated_at" else "asc"

    page = max(1, request.args.get("page", 1, type=int))
    offset = (page - 1) * PER_PAGE

    # updated_at은 원본 크롤링 데이터엔 없고(migrate_to_postgres.py가 안 채움) webapp으로
    # 등록/수정한 항목에만 값이 있다 — NULL(안 건드린 원본 항목)은 항상 뒤로 보낸다
    # (기본 정렬 desc일 때 Postgres 기본값인 NULLS FIRST를 그대로 두면 원본 항목들이
    # 맨 위로 와버려서 의도(최근 등록/수정 항목을 위로)와 반대가 됨).
    nulls_clause = " NULLS LAST" if sort == "updated_at" else ""

    if columns:
        pivot_sql = ", ".join(
            f"MAX(CASE WHEN ra.label = %s THEN ra.text END) AS {_q(c['label'])}" for c in columns
        )
        if sort == "item_id":
            order_col = "ic.item_id"
        elif sort == "name":
            order_col = "ic.name"
        elif sort == "updated_at":
            order_col = "ic.updated_at"
        else:
            order_col = _q(sort)
        numeric_col = next((c for c in columns if c["label"] == sort and c["numeric"]), None)
        if numeric_col:
            order_col = f"CAST(REPLACE({_q(sort)}, ',', '') AS INTEGER)"
        sql = (
            f"SELECT ic.item_id, ic.name, ic.title, {pivot_sql} FROM items_core ic "
            "LEFT JOIN raw_attrs ra ON ra.category = ic.category AND ra.item_id = ic.item_id "
            f"WHERE ic.category = %s{name_filter} GROUP BY ic.item_id, ic.name, ic.title, ic.updated_at "
            f"ORDER BY {order_col} {direction.upper()}{nulls_clause}, ic.item_id ASC LIMIT %s OFFSET %s"
        )
        params = col_labels + [category, *filter_params, PER_PAGE, offset]
    else:
        order_col = "name" if sort == "name" else "updated_at" if sort == "updated_at" else "item_id"
        sql = (
            f"SELECT item_id, name, title FROM items_core ic WHERE category = %s{name_filter} "
            f"ORDER BY {order_col} {direction.upper()}{nulls_clause}, item_id ASC LIMIT %s OFFSET %s"
        )
        params = [category, *filter_params, PER_PAGE, offset]

    items = db.execute(sql, params).fetchall()
    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)  # 검색 결과가 0건이어도 "1 / 1"
    return render_template(
        "category.html",
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
        columns=columns,
        items=items,
        sort=sort,
        dir=direction,
        page=page,
        total_pages=total_pages,
        total=total,
        q=q,
        has_refined=refined_meta is not None,  # 원본 목록에서 정제 목록으로 돌아가는 버튼(공개 페이지는 None)
        view="raw" if refined_meta else None,
    )


def refined_list_column(field: dict) -> bool:
    """목록 열로 쓸 정제 칸 — 자유 서술(text)·목록 값([])은 길어서 빼고 상세에서 본다."""
    return field["type"] != "text" and not field["type"].endswith("[]")


# 카테고리별 목록 열 조정 — 빼는 칸 / 목록 값([])이어도 보여주는 칸
REFINED_LIST_HIDE = {"quest": {"보상금", "선금", "보고 경험치", "보고 명성", "난이도", "기한(일)", "보상 호칭", "보상 테크닉"},
                     "ship": {"용도", "선박 크기", "최대 조타 숙련도", "건조 일수", "건조 조선 랭크", "건조 조건", "강화 횟수", "기본 강화", "재강화",
                              "강화 상한", "주세로돛", "부세로돛", "주가로돛", "부가로돛"},
                     "job": {"전직 비용", "추천장"},
                     "equipment": {"필요 악명", "필요 호칭", "거래 불가"}}
# 목록에만 있는 합계 열 — (열 이름, 바로 앞 칸, 더할 칸). 너도밤나무 기준이면 환산한 값끼리 더한다
REFINED_LIST_SUM = {"ship": ("총 돛수치", "내구도", ("세로돛", "가로돛"))}
REFINED_LIST_SHOW = {"quest": {"필요 스킬"}, "job": {"우대 스킬"},
                     "equipment": {"스킬 보너스", "장비효과"}}
# 묶음 값({키: 정수})을 키별 정렬 가능한 열로 나누는 칸 — 열 이름은 '모험 Lv'
REFINED_LIST_SPLIT = {"ship": {"필요 레벨": ["모험", "교역", "전투"]},
                      "job": {"필요 레벨": ["모험", "교역", "전투", "합계"]}}
# 묶음 값에서 이 키만 보여주는 칸
REFINED_LIST_KEYS = {"ship": {"부품 슬롯": ["보조돛", "선측포"]}}
PREREQ_LABEL = "선행 발견/퀘스트"

# 선행 원문의 퀘스트 한 줄 시작 '모험 | ' — 머리가 '[퀘스트] 모험 | …'이면 두 번째 시작부터 연계 퀘스트
PREREQ_QUEST_START = re.compile(r"[^\s|<>\[\]]+ \| ")
PREREQ_LINE = re.compile(r"[^\n]+")
# '( 4 생태 조사 3, 생물학 5' · '< 낚시 3 -'의 '스킬 레벨' — '(' ',' '<' 뒤, 괄호 바로 뒤 숫자는 난이도
PREREQ_SKILL = re.compile(r"[(,<]\s*(?:\d+\s+)?([^,()<>|\[\]\n]+?)(?:\s+\d+|\s*(?=[,)]))")  # 레벨 없는 '프랑스어 )'도


def _skill_ids() -> dict[str, int]:
    """스킬 이름 → item_id(이름은 모두 고유) — 선행 원문의 스킬 이름에 링크를 붙일 때. 요청마다 한 번 읽는다."""
    if "skill_ids" not in g:
        g.skill_ids = {r["name"]: r["item_id"] for r in
                       get_db().execute("SELECT name, item_id FROM items_core WHERE category = 'skill'")}
    return g.skill_ids


def _prereq_head_end(text: str, s: int, e: int) -> int:
    """항목 머리 끝 — '[분류] 이름 < … >'면 '>' 다음, '[퀘스트] 모험 | …'면 다음 '종류 | ' 앞."""
    lt = text.find("<", s, e)
    if lt >= 0:
        gt = text.find(">", lt, e)
        return gt + 1 if gt >= 0 else e
    bar = text.find(" | ", s, e)
    if bar >= 0 and (m := PREREQ_QUEST_START.search(text, bar + 3, e)):
        return m.start()
    return e


def prereq_layout(text: str) -> tuple[bool, list[dict]]:
    """선행 발견/퀘스트 원문 → (택일, [{head: [(시작, 끝)], chain: [(시작, 끝)]}]) — 원문 위치 범위.
    원본 사이트도 평탄한 텍스트라 규칙으로 나눈다: 줄 첫머리 '[' = 새 항목, 바로 뒤 '<'로 시작하는 줄 = 머리의 다른 발견 퀘스트,
    머리 뒤 같은 줄 나머지와 이어지는 줄 = 그 항목까지 순서대로 하는 연계 퀘스트."""
    def trim(s: int, e: int):
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        return (s, e) if s < e else None

    pos, choose = 0, False
    if m := re.match(r"택일\s*,\s*", text):
        pos, choose = m.end(), True
    entries: list[dict] = []
    for line in PREREQ_LINE.finditer(text, pos):
        if not (sp := trim(*line.span())):
            continue
        s, e = sp
        more_head = text[s] == "<" and entries and not entries[-1]["chain"]
        if text[s] == "[" or not entries or more_head:
            cut = _prereq_head_end(text, s, e)
            head = trim(s, cut)
            if more_head:
                entries[-1]["head"].append(head)
            else:
                entries.append({"head": [head], "chain": []})
            if rest := trim(cut, e):
                entries[-1]["chain"].append(rest)
        else:
            entries[-1]["chain"].append((s, e))
    return choose, entries


def _prereq_plain(t: str) -> Markup:
    """링크 사이 글자 — 랭크·난이도 숫자는 ★N, 괄호 안쪽 공백 정리('[ 해양생물 ] 2' → '[해양생물] ★2')."""
    t = re.sub(r"\]\s*(\d+)(?=\s)", r"] ★\1", t)
    t = re.sub(r"\(\s*(\d+)(?=\s|\)|$)", r"(★\1", t)
    for pat, rep in ((r"\[\s+", "["), (r"\s+\]", "]"), (r"<\s+", "<"), (r"\s+>", ">"), (r"\(\s+", "("), (r"\s+\)", ")")):
        t = re.sub(pat, rep, t)
    return escape(t)


def prereq_html(text: str, targets: list[dict] | None) -> Markup:
    """선행 발견/퀘스트를 원본 구조대로 — 항목 머리 줄 + 연계 퀘스트 번호 목록. 링크는 대상(문서 순서)을 원문에서 차례로 찾아 붙이고,
    정제 대상에 없는 스킬은 '스킬 레벨'을 스킬 이름으로 찾아 붙인다(대상에 넣으면 역링크가 잘못 생겨서 화면에서만)."""
    links, pos = [], 0
    for t in targets or []:
        name = t.get("name") or ""
        i = text.find(name, pos) if name else -1
        if i >= 0:
            links.append((i, i + len(name), t))
            pos = i + len(name)
    skills = _skill_ids()
    for m in PREREQ_SKILL.finditer(text):
        a, b = m.span(1)
        if m[1] in skills and not any(x < b and a < y for x, y, _ in links):
            links.append((a, b, {"category": "skill", "item_id": skills[m[1]], "name": m[1]}))
    links.sort(key=lambda x: x[0])

    def piece(s: int, e: int) -> Markup:
        out, cur = [], s
        for a, b, t in links:
            if s <= a and b <= e:
                out += [_prereq_plain(text[cur:a]), refined_json(t)]
                cur = b
        out.append(_prereq_plain(text[cur:e]))
        return Markup("").join(out)

    choose, entries = prereq_layout(text)
    parts = [Markup('<div class="text-body-secondary small">택일 — 하나만 하면 됩니다</div>')] if choose else []
    for en in entries:
        parts.append(Markup("<div>{}</div>").format(Markup("<br>").join(piece(*h) for h in en["head"])))
        if en["chain"]:
            items = Markup("").join(Markup("<li>{}</li>").format(piece(*c)) for c in en["chain"])
            parts.append(Markup('<ol class="mb-1 ps-4">{}</ol>').format(items))
    return Markup("").join(parts)


def refined_category_list(db, category: str, meta: dict, q: str, name_filter: str, filter_params: list, total: int):
    """카테고리 목록(정제 칸). 이름 검색·페이지·정렬은 원본 목록과 같은 방식."""
    hide, show = REFINED_LIST_HIDE.get(category, set()), REFINED_LIST_SHOW.get(category, set())
    fields = [f for f in meta["fields"]
              if f["name"] not in hide and (refined_list_column(f) or f["name"] in show)]
    sum_col = REFINED_LIST_SUM.get(category)
    if sum_col and (at := next((i + 1 for i, f in enumerate(fields) if f["name"] == sum_col[1]), None)):
        fields.insert(at, {"name": sum_col[0], "type": "int", "column_type": "integer",
                           "source": " + ".join(sum_col[2]), "rule": "합계"})
    # 정렬 가능한 칸: 숫자·텍스트·참/거짓(참조 칸은 item_id라 정렬 의미 없음)
    sortable = {f["name"] for f in fields
                if f["column_type"] in ("integer", "text", "boolean") and not REFINED_REF_RE.fullmatch(f["type"])}
    split, keep = REFINED_LIST_SPLIT.get(category, {}), REFINED_LIST_KEYS.get(category, {})
    # 열 목록: (정제 칸, 나눈 키 또는 None) — 나눈 열은 '모험 Lv'처럼 이름을 붙이고 정렬할 수 있다
    # 퀘스트 '필요 스킬'은 스킬 종류별(액션 스킬·패시브 스킬·언어) 열로 — 목록 값이라 정렬은 없다
    skill_col = list_filter.SKILL_COL if category == "quest" else None
    columns = [(f, k) for f in fields
               for k in (list_filter.SKILL_PARTS if f["name"] == skill_col else split.get(f["name"]) or [None])]
    label = lambda f, k: f["name"] if not k else k if f["name"] == skill_col else f"{k} Lv"
    sortable |= {label(f, k) for f, k in columns if k and f["name"] != skill_col}
    skill_parts = {r["item_id"]: r["part"] for r in db.execute(
        f"SELECT s.item_id, {list_filter.SKILL_PART_SQL} AS part FROM refined.skill s")} if skill_col else {}
    # 선박 목록 필터(plan-ship-list-filter.md) — 조건을 붙이고 건수를 다시 센다. 기본성능이면 너도밤나무 기준 열 식
    ship_filter = ship_list_filter.parse(request.args) if category == "ship" else None
    cond, cond_params, exprs, join = pgsql.SQL(""), [], {}, pgsql.SQL("")
    if ship_filter:
        cond, cond_params = ship_list_filter.where(ship_filter)
        if ship_filter["beech"]:
            exprs = {stat: ship_list_filter.beech_expr(stat) for stat in ship_list_filter.BEECH_STATS}
            join = pgsql.SQL('LEFT JOIN refined."shipBaseMaterial" m ON m.item_id = r."기본 재질" ')
    if sum_col:
        exprs[sum_col[0]] = pgsql.SQL("({})").format(
            pgsql.SQL(" + ").join(exprs.get(p) or pgsql.Identifier("r", p) for p in sum_col[2]))
    # 직업 목록 필터(plan-job-list-filter.md) — 조건만 붙인다
    job_filter = job_list_filter.parse(request.args) if category == "job" else None
    if job_filter:
        cond, cond_params = job_list_filter.where(job_filter)
    # 나머지 목록 필터(plan-list-filter.md) — 카테고리별 칸(list_filter.FILTERS), 조건만 붙인다
    list_spec = list_filter.specs(category, meta["fields"]) if category not in ("ship", "job") else None
    list_values = list_filter.parse(request.args, list_spec) if list_spec is not None else {}
    if list_values:
        cond, cond_params = list_filter.where(list_values, list_spec)
    if cond_params:
        total = db.execute(pgsql.SQL(
            "SELECT COUNT(*) AS total FROM items_core ic LEFT JOIN {table} r ON r.item_id = ic.item_id "
            "WHERE ic.category = %s{name_filter}{cond}"
        ).format(table=pgsql.Identifier("refined", category), name_filter=pgsql.SQL(name_filter), cond=cond),
            [category, *filter_params, *cond_params]).fetchone()["total"]
    # 스킬 보너스로 필터하면 고른 스킬의 수치 합계가 큰 순 — 필터 검색(applied) 직후의 기본이고, 다른 열을 누르면 그 열로 정렬
    # (퀘스트 스킬 필터처럼 여러 열로 나눈 칸은 정렬하지 않는다)
    amount_sort = next((s["name"] for s in list_spec or []
                        if s["kind"] == "amounts" and "col" not in s and s["name"] in list_values), None)
    if amount_sort:
        sortable.add(amount_sort)
    sort, dir_param = request.args.get("sort") or "updated_at", request.args.get("dir")
    if sort not in {"name", "updated_at"} | sortable:
        sort, dir_param = "updated_at", None
    if amount_sort and (sort == "updated_at" or request.args.get("applied")):
        sort, dir_param = amount_sort, "desc"
    direction = ("desc" if dir_param == "desc" else "asc") if dir_param else ("desc" if sort == "updated_at" else "asc")
    page = max(1, request.args.get("page", 1, type=int))

    # 매개변수 쿼리라 칸 이름의 '%'('최대 속도 증가(%)')는 '%%'로
    order = ({"name": pgsql.SQL("ic.name"), "updated_at": pgsql.SQL("ic.updated_at")}.get(sort)
             or next((pgsql.SQL("({} ->> {})::int").format(pgsql.Identifier("r", f["name"]), pgsql.Literal(k))
                      for f, k in columns if k and label(f, k) == sort), None)
             or exprs.get(sort)
             or (list_filter.amounts_order(sort, list_values[sort]) if sort == amount_sort else None)
             or pgsql.Identifier("r", sort.replace("%", "%%")))
    cols = pgsql.SQL("").join(
        pgsql.SQL(", {} AS {}").format(exprs[f["name"]], pgsql.Identifier(f["name"])) if f["name"] in exprs
        else pgsql.SQL(", {}").format(pgsql.Identifier("r", f["name"].replace("%", "%%"))) for f in fields)

    def cell(r, f, k):
        v = r[f["name"]]
        if f["name"] == skill_col:
            return refined_value([e for e in v or [] if isinstance(e.get("스킬"), dict)
                                  and skill_parts.get(e["스킬"]["item_id"]) == k], f["type"], names)
        if k:
            return refined_value((v or {}).get(k), "int", names)
        if f["name"] in keep and isinstance(v, dict):
            v = {key: v[key] for key in keep[f["name"]] if key in v} or None
        return refined_value(v, f["type"], names)
    query = pgsql.SQL(
        "SELECT ic.item_id, ic.name, ic.title{cols} FROM items_core ic "
        "LEFT JOIN {table} r ON r.item_id = ic.item_id {join}"
        "WHERE ic.category = %s{name_filter}{cond} ORDER BY {order} {dir} NULLS LAST, ic.item_id ASC LIMIT %s OFFSET %s"
    ).format(cols=cols, table=pgsql.Identifier("refined", category), join=join, name_filter=pgsql.SQL(name_filter),
             cond=cond, order=order, dir=pgsql.SQL(direction.upper()))
    names = refined_names(db, fields)
    items = [
        {"item_id": r["item_id"], "name": r["name"], "title": r["title"],
         "cells": [cell(r, f, k) for f, k in columns]}
        for r in db.execute(query, [category, *filter_params, *cond_params, PER_PAGE, (page - 1) * PER_PAGE])
    ]
    return render_template(
        "category.html",
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
        columns=[],
        refined_columns=[{"label": label(f, k),
                          "sortable": label(f, k) in sortable,
                          "title": f"원본: {f['source']} · {f['rule']}"} for f, k in columns],
        items=items,
        sort=sort,
        dir=direction,
        page=page,
        total_pages=max(1, (total + PER_PAGE - 1) // PER_PAGE),
        total=total,
        q=q,
        has_refined=True,
        view="refined",
        survey=sea_survey_overview(db) if category == "sea" else None,
        ship_filter=ship_filter,
        ship_filter_pairs=ship_list_filter.query_pairs(ship_filter) if ship_filter else [],
        ship_filter_options=ship_filter_options(db) if ship_filter else None,
        job_filter=job_filter,
        job_filter_pairs=job_list_filter.query_pairs(job_filter) if job_filter else [],
        job_filter_options=job_filter_options(db) if job_filter else None,
        list_filter=list_filter_view(db, category, list_spec, list_values) if list_spec is not None else None,
        list_filter_pairs=list_filter.query_pairs(list_values, list_spec) if list_values else [],
        list_filter_and=list_values.get(list_filter.AND_ARG, False),
    )


def list_filter_view(db, category: str, spec: list[dict], values: dict) -> list[dict]:
    """나머지 목록 필터 표의 줄 [{name, kind, row, value, options: [(값, 이름)]}] — 선택지는 정제 표에 있는 값만.
    amounts(스킬 보너스 등)는 groups: [(스킬 계열, [(값, 이름)])]도 — 직업 우대 스킬 필터처럼 계열별 한 줄씩."""
    rows = []
    for s in spec:
        q = list_filter.options_query(category, s)
        found = list(db.execute(q)) if q is not None else []
        opts = [(str(r["v"]), r["label"]) for r in found]
        if s["kind"] in ("choice", "ref", "refs", "tags", "amounts") and not opts:
            continue  # 값이 하나도 없는 칸은 고를 것이 없어 뺀다
        groups: dict[str, list] = {}
        if s["kind"] == "amounts":
            for r in found:
                groups.setdefault(r["grp"] or "기타", []).append((str(r["v"]), r["label"]))
        order = list_filter.LINE_ORDER
        value = values.get(s["name"])
        rows.append({**s, "options": opts, "many": len(opts) > list_filter.CHECKBOX_MAX,
                     "groups": sorted(groups.items(), key=lambda g: (order.index(g[0]) if g[0] in order else len(order), g[0])),
                     "value": [str(v) for v in value] if isinstance(value, list) else value})
    return rows


def job_filter_options(db) -> dict:
    """직업 목록 필터 선택지 {line: [계열], skills: [(스킬 계열, [(item_id, 이름)])]} — 정제 직업에 있는 값만.
    우대 스킬은 스킬 계열별(모험·교역·전투, 그 밖의 계열은 뒤에), 계열 안은 이름순."""
    groups: dict[str, list] = {}
    for r in db.execute(
            "SELECT DISTINCT (e -> '대상' ->> 'item_id')::int AS id, e -> '대상' ->> 'name' AS name, s.\"계열\" AS line "
            'FROM refined.job j CROSS JOIN jsonb_array_elements(j."우대 스킬") e '
            "LEFT JOIN refined.skill s ON s.item_id = (e -> '대상' ->> 'item_id')::int ORDER BY 2"):
        groups.setdefault(r["line"] or "기타", []).append((r["id"], r["name"]))
    order = ["모험", "교역", "전투"]
    return {"line": [r["v"] for r in db.execute('SELECT DISTINCT "계열" AS v FROM refined.job WHERE "계열" IS NOT NULL ORDER BY 1')],
            "skills": sorted(groups.items(), key=lambda g: (order.index(g[0]) if g[0] in order else len(order), g[0]))}


def ship_filter_options(db) -> dict:
    """선박 목록 필터 체크박스 값 {use/size/drive: [값], skills: [(기술, [(item_id, 이름)])]} — 정제 선박에 있는 값만,
    크기는 소형1→대형2 순. 선박 스킬은 필요 스킬(항해·병기·관리기술)별로 나누고, 두 기술이 필요하면 두 줄에 모두 넣는다."""
    opts = {key: [r["v"] for r in db.execute(pgsql.SQL("SELECT DISTINCT {c} AS v FROM refined.ship WHERE {c} IS NOT NULL ORDER BY 1")
                                             .format(c=pgsql.Identifier(col)))]
            for key, col in ship_list_filter.CHOICES.items()}
    opts["size"].sort(key=lambda v: (SHIP_SIZE_ORDER.index(v) if v in SHIP_SIZE_ORDER else len(SHIP_SIZE_ORDER), v))
    groups = {name: [] for name in ship_list_filter.SKILL_GROUPS}
    for r in db.execute(
            "SELECT DISTINCT ss.item_id AS id, ic.name, n -> '스킬' ->> 'name' AS need FROM refined.ship r "
            'CROSS JOIN jsonb_array_elements(r."선박 스킬") e '
            'JOIN refined."shipSkill" ss ON ss.item_id = (e -> \'스킬\' ->> \'item_id\')::int '
            "JOIN items_core ic ON ic.category = 'shipSkill' AND ic.item_id = ss.item_id "
            'CROSS JOIN jsonb_array_elements(ss."필요 스킬") n '
            "WHERE n -> '스킬' ->> 'name' = ANY(%s) ORDER BY 2", [ship_list_filter.SKILL_GROUPS]):
        groups[r["need"]].append((r["id"], r["name"]))
    opts["skills"] = [(name, skills) for name, skills in groups.items() if skills]
    return opts


def _parse_links(links_json: str | None) -> list[dict]:
    return json.loads(links_json) if links_json else []


_RECIPE_MATERIAL_RE = re.compile(r"^(.+?) (\d+)$")
_RECIPE_YIELD_RE = re.compile(r"^(\d+)(?: ~ (\d+))?$")


def parse_recipe_materials(cell: dict) -> list[dict]:
    """recipe "필요" 표 "재료" 행 셀(`강철 3, 석탄 5`)을 재료별 {name, qty, link}로 나눈다.
    원본에서 수량이 빠진 조각(전체 3,045건 중 14건, 예: `..., 숭어`)은 1로 추측하지 않고
    qty=None(수량 미상)으로 둔다. 링크 텍스트는 보통 이름과 같지만 `주석 (교역품)`/
    `펠트제 악톤 ♂`처럼 이름 뒤에 구분자가 붙으면 링크엔 앞부분만 있어서 접두 일치로 보완한다."""
    links = cell.get("links") or []
    materials = []
    for part in (cell.get("text") or "").split(", "):
        part = part.strip()
        if not part:
            continue
        m = _RECIPE_MATERIAL_RE.match(part)
        name, qty = (m.group(1), int(m.group(2))) if m else (part, None)
        link = next((l for l in links if l.get("text") == name), None) or next(
            (l for l in links if l.get("text") and name.startswith(l["text"] + " ")), None
        )
        materials.append({"name": name, "qty": qty, "link": link})
    return materials


def parse_recipe_yield(text: str | None) -> tuple[int, int] | None:
    """recipe "생산품" 표 수량(`2`, `1 ~ 2`)을 (최소, 최대)로. 형식이 다르면 None."""
    m = _RECIPE_YIELD_RE.match((text or "").strip())
    if not m:
        return None
    low = int(m.group(1))
    return low, int(m.group(2)) if m.group(2) else low


def build_recipe_plan(rows: list[dict]) -> None:
    """recipe 상세의 "필요" 표 row에 계획 섹션용 데이터(recipe_plan)를 붙인다 —
    템플릿은 이 표 바로 뒤에 제작 횟수 입력 + 재료 총량/예상 생산량 계산을 렌더링한다."""
    need = next((r for r in rows if r["type"] == "table" and r["heading"] == "필요"), None)
    if need is None:
        return
    material_cell = next((row[1] for row in need["rows"] if len(row) > 1 and row[0]["text"] == "재료"), None)
    if material_cell is None:
        return
    products = []
    for r in rows:
        if r["type"] == "table" and r["heading"] == "생산품":
            for row in r["rows"]:
                if len(row) < 3:
                    continue
                products.append(
                    {"result": row[0]["text"], "cell": row[1], "qty_text": row[2]["text"],
                     "yield": parse_recipe_yield(row[2]["text"])}
                )
    need["recipe_plan"] = {"materials": parse_recipe_materials(material_cell), "products": products}


# 도시 "좌표"의 가로(x) 범위. 세계 지도가 가로로 순환해서(리스본 15784 ↔ 암스테르담 96)
# 두 도시 x 차이는 이 폭 기준으로 짧은 쪽을 쓴다.
WORLD_WIDTH = 16384
_COORD_RE = re.compile(r"^(\d+),\s*(\d+)$")
# 생산 동선 탐색 상한 — 최소 도시 조합을 찾을 때 확인할 조합 수, 동선 후보(조합×순서×첫 도시)를 만들어 볼 수.
# 넘으면 그때까지 찾은 것 중 가장 좋은 것(조합을 못 찾았으면 탐욕법)을 쓴다.
PRODUCE_COVER_MAX_CHECKS = 200_000
PRODUCE_ROUTE_MAX_TRIES = 3_000
# 생산을 구매 사이에 끼워 넣어 다시 만들어 볼 구매 순서 후보 수(구매 뒤에 붙이는 방식 점수 상위)
PRODUCE_INSERT_CANDIDATES = 50
# 지역 탐색으로 다듬을 상위 구매 순서 수와, 탐색 한 번에 새로 평가할 동선 수 상한(응답 시간 제한)
PRODUCE_IMPROVE_STARTS = 3
PRODUCE_IMPROVE_MAX_EVALS = 2_000
# 창고를 넘는 교역품 1개를 거리로 환산한 벌점. 거리를 조금 줄이려고 창고를 넘는 동선을 고르지 않을 만큼 크게 잡는다.
PRODUCE_CARGO_OVER_WEIGHT = 10
# 동선 점수 = 총 거리 + 정박 페널티 × 정류지 수. 정박 1회(입출항·거래)에 드는 시간을 좌표 거리로 환산한 값.
# 로그인 사용자가 /settings에서 바꾼 값 → 전역 app_settings 값 → 기본값 순으로 쓴다.
PRODUCE_STOP_PENALTY_DEFAULT = 500


def get_produce_stop_penalty(db: psycopg.Connection) -> float:
    mine = get_user_setting("produce_stop_penalty")
    if mine is not None:
        return float(mine)
    row = db.execute("SELECT value FROM app_settings WHERE key = 'produce_stop_penalty'").fetchone()
    return float(row["value"]) if row else PRODUCE_STOP_PENALTY_DEFAULT


# ---------------------------------------------------------------------------
# 생산(레시피 계획·레시피 생산·생산 담기)의 데이터도 정제 데이터로(2026-11-14 사용자 요청) — 계산 코드는 그대로 두고
# 원본 표를 읽던 자리만 정제 테이블로 바꾼다. 정제 데이터가 없으면 원본 그대로. 공개 페이지도 정제 데이터(2026-11-17).
# ---------------------------------------------------------------------------


def _refined_on(db: psycopg.Connection, *tables: str) -> bool:
    return all(_refined_table_exists(db, t) for t in tables)


def _item_names(db: psycopg.Connection, refs) -> dict[tuple[str, int], str]:
    """(카테고리, item_id) 목록 → 이름(정제 참조의 이름은 원본 링크 글자일 수 있어 항목 이름을 다시 읽는다)."""
    refs = {(c, i) for c, i in refs if c and i is not None}
    if not refs:
        return {}
    cats, ids = zip(*refs)
    return {(r["category"], r["item_id"]): r["name"] for r in db.execute(
        "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core "
        "WHERE (category, item_id) IN (SELECT * FROM unnest(%s::text[], %s::int[]))", (list(cats), list(ids)))}


def refined_recipe_materials(materials: list | None, names: dict) -> list[dict]:
    """정제 재료 [{아이템, 수량}] → 생산 계산이 쓰는 [{name, qty, link}] (원본 parse_recipe_materials와 같은 모양)."""
    out = []
    for m in materials or []:
        a = m.get("아이템")
        if isinstance(a, dict):
            name = names.get((a["category"], a["item_id"])) or a.get("name") or str(a["item_id"])
            out.append({"name": name, "qty": m.get("수량"),
                        "link": {"category": a["category"], "item_id": a["item_id"], "text": name}})
        elif a:
            out.append({"name": str(a), "qty": m.get("수량"), "link": None})
    return out


def _refined_recipe_row(db: psycopg.Connection, recipe_id: int) -> dict | None:
    if not _refined_on(db, "recipe"):
        return None
    return db.execute('SELECT * FROM refined.recipe WHERE item_id = %s', (recipe_id,)).fetchone()


def refined_recipe_plan(db: psycopg.Connection, rec: dict) -> dict | None:
    """레시피 상세의 계획(제작 횟수·창고 슬롯) 데이터를 정제 레시피로 — build_recipe_plan과 같은 모양."""
    if not rec.get("재료"):
        return None
    refs = [(m["아이템"]["category"], m["아이템"]["item_id"]) for m in rec["재료"] if isinstance(m.get("아이템"), dict)]
    refs += [(p["아이템"]["category"], p["아이템"]["item_id"]) for p in rec.get("생산품") or [] if isinstance(p.get("아이템"), dict)]
    names = _item_names(db, refs)
    products = []
    for p in rec.get("생산품") or []:
        a = p.get("아이템")
        link = ({"category": a["category"], "item_id": a["item_id"], "text": names.get((a["category"], a["item_id"])) or a.get("name")}
                if isinstance(a, dict) else None)
        qty = f"{p['최소']}" if p["최소"] == p["최대"] else f"{p['최소']} ~ {p['최대']}"
        products.append({"result": p.get("결과"), "cell": {"text": link["text"] if link else str(a), "links": [link] if link else []},
                         "qty_text": qty, "yield": (p["최소"], p["최대"])})
    return {"materials": refined_recipe_materials(rec["재료"], names), "products": products}


def _refined_produce_recipe(db: psycopg.Connection, recipe_id: int, item: dict) -> dict | None:
    """load_produce_recipe의 정제판 — 레시피 책, 스킬, 재료, 생산품(링크별 최소 생산량), 생산 NPC."""
    rec = _refined_recipe_row(db, recipe_id)
    if rec is None:
        return None
    refs = [("recipeBook", rec["레시피 책"])] if rec["레시피 책"] else []
    refs += [(s["스킬"]["category"], s["스킬"]["item_id"]) for s in rec["필요 스킬"] or [] if isinstance(s.get("스킬"), dict)]
    refs += [(m["아이템"]["category"], m["아이템"]["item_id"]) for m in rec["재료"] or [] if isinstance(m.get("아이템"), dict)]
    places = [p for n in rec["생산 NPC"] or [] if isinstance(n.get("장소"), list) for p in n["장소"]]
    refs += [(p["category"], p["item_id"]) for p in places]
    names = _item_names(db, refs)
    book = ({"category": "recipeBook", "item_id": rec["레시피 책"], "text": names.get(("recipeBook", rec["레시피 책"]))}
            if rec["레시피 책"] else None)
    skill = ", ".join(
        f"{names.get((s['스킬']['category'], s['스킬']['item_id'])) or s['스킬'].get('name')} {s['레벨']}"
        if isinstance(s.get("스킬"), dict) else str(s.get("스킬")) for s in rec["필요 스킬"] or []) or None
    yields: dict = {}
    for p in rec["생산품"] or []:
        a = p.get("아이템")
        if isinstance(a, dict) and p.get("최소"):
            key = (a["category"], a["item_id"])
            yields[key] = min(yields.get(key, p["최소"]), p["최소"])
    # 생산 NPC의 지역은 장소(도시)의 정제 지역
    city_ids = [p["item_id"] for p in places if p["category"] == "city"]
    regions = {r["item_id"]: r["name"] for r in db.execute(
        'SELECT c.item_id, rg.name FROM refined.city c JOIN items_core rg ON rg.category = \'region\' AND rg.item_id = c."지역" '
        "WHERE c.item_id = ANY(%s)", (city_ids,))} if city_ids and _refined_on(db, "city") else {}
    npcs = []
    for n in rec["생산 NPC"] or []:
        place_ref = n["장소"][-1] if isinstance(n.get("장소"), list) and n["장소"] else None
        place = (names.get((place_ref["category"], place_ref["item_id"])) or place_ref.get("name")) if place_ref else n.get("장소")
        npcs.append({"region": regions.get(place_ref["item_id"]) if place_ref and place_ref["category"] == "city" else None,
                     "place": place, "npc": n.get("NPC"), "era": _format_eras(n["시대"]) if n.get("시대") else None})
    book_owned = bool(book and db.execute(
        "SELECT 1 FROM refined.item_acquisitions WHERE category = 'recipeBook' AND item_id = %s LIMIT 1", (book["item_id"],)
    ).fetchone()) if _refined_on(db, "item_acquisitions") else False
    guild = bool(npcs) and all(n["npc"] and "길드" in n["npc"] for n in npcs)
    return {"item_id": recipe_id, "category": "recipe", "ref_id": recipe_id,
            "name": item["name"] or item["title"], "book": book, "skill": skill,
            "materials": refined_recipe_materials(rec["재료"], names), "yields": yields, "npcs": npcs,
            "book_owned": book_owned, "guild": guild}


def produce_sources(db: psycopg.Connection, category: str, item_id: int) -> tuple[list, list]:
    """재료 하나의 (만드는 레시피 목록, 구입처 목록) — 정제 획득처(레시피 생산품에서 보완한 레시피 포함)와
    정제 판매 목록(두캇 거래만). 구입처 이름 뒤 ' *'는 구매 조건(발전도·투자)이나 시대 조건이 있는 곳(원본 표기와 같음).
    정제 데이터가 없으면 원본 파생 테이블(item_acquisition_recipe/seller)."""
    if _refined_on(db, "item_acquisitions", "npc_sales", "recipe", "city"):
        recipes = db.execute(
            'SELECT (a."출처"->0->>\'item_id\')::int AS recipe_item_id, COALESCE(rc.name, rc.title) AS recipe_name, '
            "COALESCE(bk.name, bk.title) AS recipe_book_name FROM refined.item_acquisitions a "
            "LEFT JOIN items_core rc ON rc.category = 'recipe' AND rc.item_id = (a.\"출처\"->0->>'item_id')::int "
            "LEFT JOIN refined.recipe r ON r.item_id = rc.item_id "
            "LEFT JOIN items_core bk ON bk.category = 'recipeBook' AND bk.item_id = r.\"레시피 책\" "
            "WHERE a.category = %s AND a.item_id = %s AND a.\"종류\" = '레시피 생산' ORDER BY a.\"순서\"",
            (category, item_id)).fetchall()
        sellers = db.execute(
            'SELECT DISTINCT s."판매자 이름" AS seller_npc, rg.name AS region, '
            "COALESCE(pc.name, s.\"위치\"->>'name') || CASE WHEN bool_or(s.\"구매 조건\" IS NOT NULL OR s.\"시대\" IS NOT NULL) "
            "OVER (PARTITION BY s.\"판매자\") THEN ' *' ELSE '' END AS place_name "
            "FROM refined.npc_sales s LEFT JOIN items_core pc ON pc.category = 'city' AND pc.item_id = s.\"소속 도시\" "
            'LEFT JOIN refined.city c ON c.item_id = s."소속 도시" '
            "LEFT JOIN items_core rg ON rg.category = 'region' AND rg.item_id = c.\"지역\" "
            "WHERE s.\"품목 카테고리\" = %s AND s.\"품목\" = %s AND s.\"거래 수단\" = '두캇' ORDER BY region, place_name",
            (category, item_id)).fetchall()
        return recipes + transmutation_sources(db, category, item_id), sellers
    return (
        db.execute("SELECT recipe_item_id, recipe_name, recipe_book_name FROM item_acquisition_recipe "
                   "WHERE category = %s AND item_id = %s", (category, item_id)).fetchall(),
        db.execute("SELECT seller_npc, region, place_name FROM item_acquisition_seller "
                   "WHERE category = %s AND item_id = %s", (category, item_id)).fetchall(),
    )


def parse_produce_id(text: str) -> int | str | None:
    """생산 id 글자 → 레시피는 정수 id, 변성연금은 "t<id>"(레시피 id와 섞이지 않게). 형식이 다르면 None."""
    m = re.fullmatch(r"(t?)([1-9][0-9]{0,8})", text.strip(), re.ASCII)
    return (f"t{m[2]}" if m[1] else int(m[2])) if m else None


def transmutation_sources(db: psycopg.Connection, category: str, item_id: int) -> list[dict]:
    """이 아이템을 만드는 변성연금 — produce_sources의 레시피 행과 같은 모양. 실패했을 때만 나오는 것은 뺀다."""
    if not _refined_on(db, "transmutation"):
        return []
    return db.execute(
        "SELECT 't' || t.item_id AS recipe_item_id, COALESCE(ic.name, ic.title) AS recipe_name, "
        "NULL AS recipe_book_name FROM refined.transmutation t "
        "JOIN items_core ic ON ic.category = 'transmutation' AND ic.item_id = t.item_id "
        "WHERE EXISTS (SELECT 1 FROM jsonb_array_elements(t.\"생산품\") p WHERE p->>'결과' <> '실패' "
        "AND p->'아이템'->>'category' = %s AND p->'아이템'->>'item_id' = %s) ORDER BY t.item_id",
        (category, str(item_id))).fetchall()


def load_transmutation(db: psycopg.Connection, item_id: int) -> dict | None:
    """변성연금 하나를 생산 계산용 레시피 모양으로(plan-transmutation-produce.md). 기본소재는 1회에 1개 드는 재료로 넣고,
    분류만 적힌 것(장비품 강화 등)은 base_kind로 안내만 한다. 생산 NPC·레시피 책은 없다. 정제 데이터가 없으면 None."""
    if not _refined_on(db, "transmutation"):
        return None
    rec = db.execute(
        "SELECT t.*, COALESCE(ic.name, ic.title) AS core_name FROM refined.transmutation t "
        "JOIN items_core ic ON ic.category = 'transmutation' AND ic.item_id = t.item_id WHERE t.item_id = %s",
        (item_id,)).fetchone()
    if rec is None:
        return None
    base = rec["기본소재"]
    materials = ([{"아이템": base, "수량": 1}] if base else []) + (rec["재료"] or [])
    skills = rec["필요 스킬"] or []
    names = _item_names(db, [(r["category"], r["item_id"]) for r in
                             [m.get("아이템") for m in materials] + [s.get("스킬") for s in skills] if isinstance(r, dict)])
    yields: dict = {}
    for p in rec["생산품"] or []:
        a = p.get("아이템")
        if isinstance(a, dict) and p.get("최소") and p.get("결과") != "실패":
            key = (a["category"], a["item_id"])
            yields[key] = min(yields.get(key, p["최소"]), p["최소"])
    return {"item_id": f"t{item_id}", "category": "transmutation", "ref_id": item_id, "name": rec["core_name"],
            "book": None, "npcs": [], "book_owned": False, "guild": False,
            "skill": ", ".join(f"{names.get((s['스킬']['category'], s['스킬']['item_id'])) or s['스킬'].get('name')} {s['레벨']}"
                               if isinstance(s.get("스킬"), dict) else str(s.get("스킬")) for s in skills) or None,
            "materials": refined_recipe_materials(materials, names), "yields": yields, "policy": rec["정책"],
            "base_kind": rec["기본소재 분류"], "sophia": rec["소피아"],
            "can_fail": any(p.get("결과") == "실패" for p in rec["생산품"] or [])}


def sophia_total(productions: dict) -> int:
    """생산 목록(collect_productions)의 변성연금에 드는 소피아 합계."""
    return sum(p["crafts"] * (p["recipe"].get("sophia") or 0) for p in productions.values())


def load_produce_recipe(db: psycopg.Connection, recipe_id: int | str, cache: dict) -> dict | None:
    """생산 페이지용 레시피 요약 — 이름, 레시피 책, 스킬, "필요" 재료, 생산품(링크별 최소 생산량),
    생산 NPC. "NPC" 표는 레시피 책의 "생산 NPC" 표와 같아서, 있으면 그 NPC에게 가야만 생산할 수 있다
    (없으면 레시피 책으로 어디서나 생산). 헤더가 (지역, 장소, NPC)/(+시대)/(장소, NPC)로 달라 이름으로 찾는다.
    recipe_id가 "t<id>"면 변성연금(load_transmutation)."""
    if recipe_id in cache:
        return cache[recipe_id]
    if isinstance(recipe_id, str):
        cache[recipe_id] = load_transmutation(db, int(recipe_id[1:]))
        return cache[recipe_id]
    item = db.execute(
        "SELECT name, title FROM items_core WHERE category = 'recipe' AND item_id = %s", (recipe_id,)
    ).fetchone()
    if item is None:
        cache[recipe_id] = None
        return None
    refined = _refined_produce_recipe(db, recipe_id, item)  # 정제 레시피가 있으면 그것으로
    if refined is not None:
        cache[recipe_id] = refined
        return refined
    book = None
    for a in db.execute(
        "SELECT links_json FROM raw_attrs WHERE category = 'recipe' AND item_id = %s AND label = '레시피 책'",
        (recipe_id,),
    ):
        book = next(iter(_parse_links(a["links_json"])), None)
    materials, skill, yields, npcs = [], None, {}, []
    for t in db.execute(
        "SELECT label, headers_json, rows_json FROM raw_tables WHERE category = 'recipe' AND item_id = %s "
        "AND label IN ('필요', '생산품', 'NPC') ORDER BY position, insert_seq",
        (recipe_id,),
    ):
        headers = json.loads(t["headers_json"])
        for row in json.loads(t["rows_json"]):
            if t["label"] == "NPC":
                cells = dict(zip(headers, row))
                if "장소" in cells:
                    npcs.append({"region": cells["지역"]["text"] if "지역" in cells else None,
                                 "place": cells["장소"]["text"].removesuffix(" *").strip(),
                                 "npc": cells["NPC"]["text"] if "NPC" in cells else None,
                                 "era": (cells["시대"]["text"].strip() or None) if "시대" in cells else None})
            elif t["label"] == "필요" and len(row) > 1:
                if row[0]["text"] == "재료":
                    materials = parse_recipe_materials(row[1])
                elif row[0]["text"] == "스킬":
                    skill = row[1]["text"]
            elif t["label"] == "생산품" and len(row) > 2:
                y = parse_recipe_yield(row[2]["text"])
                for link in row[1].get("links") or []:
                    key = (link["category"], link["item_id"])
                    if y and (key not in yields or y[0] < yields[key]):
                        yields[key] = y[0]
    # 레시피 책에 "획득 방법"이 있으면 책을 얻어 어디서나 생산할 수도 있다(생산 NPC가 같이 있어도).
    # "생산 NPC"만 있는 책은 그 NPC 전용(조선공, 길드 비서 등)이다.
    book_owned = bool(book and db.execute(
        "SELECT 1 FROM raw_tables WHERE category = 'recipeBook' AND item_id = %s AND label = '획득 방법'",
        (book["item_id"],),
    ).fetchone())
    guild = bool(npcs) and all(n["npc"] and "길드" in n["npc"] for n in npcs)
    recipe = {"item_id": recipe_id, "category": "recipe", "ref_id": recipe_id,
              "name": item["name"] or item["title"], "book": book,
              "skill": skill, "materials": materials, "yields": yields, "npcs": npcs,
              "book_owned": book_owned, "guild": guild}
    cache[recipe_id] = recipe
    return recipe


def build_produce_tree(db: psycopg.Connection, recipe_id: int | str, crafts: int, choices: dict, skip: set,
                       have: dict, cache: dict, path: tuple = ()) -> list[dict]:
    """레시피 재료를 하위 재료까지 펼친다. 재료마다 조달 방법은 choices[key]("buy", 레시피 id, 또는
    레시피 책으로 생산하는 "<레시피 id>b", 변성연금 "t<id>")이고,
    없으면 구입처가 있으면 구매, 없고 레시피가 있으면 첫 레시피로 제작한다(변성연금은 골라야만 펼친다). 중간재 제작 횟수는
    ⌈필요량 ÷ 최소 생산량⌉. 이미 펼친 경로의 레시피(순환)는 선택지에서 뺀다.
    skip에 든 재료(이미 있는 재료)는 펼치지도 구매하지도 않는다.
    have["given"]은 재료별 보유량이고, 트리를 도는 순서대로 have["left"]에서 꺼내 쓴다(같은 재료가 여러
    갈래에 나와도 보유량을 한 번만 쓰도록). need = 필요량 - 쓴 보유량, 중간재 제작 횟수와 구매량은 need 기준.
    보유량 입력칸은 그 재료가 처음 나온 행에만 둔다(have["shown"])."""
    recipe = load_produce_recipe(db, recipe_id, cache)
    path = path + (recipe_id,)
    nodes = []
    for m in recipe["materials"] if recipe else []:
        node = {"name": m["name"], "link": m["link"], "qty": m["qty"],
                "total": m["qty"] * crafts if m["qty"] is not None else None,
                "key": None, "recipes": [], "sellers": [], "choice": "buy", "children": None}
        link = m["link"]
        if link:
            node["key"] = f"{link['category']}_{link['item_id']}"
        node["skip_key"] = node["key"] or m["name"]
        node["skip"] = node["skip_key"] in skip
        node["have_input"] = node["skip_key"] not in have["shown"]
        have["shown"].add(node["skip_key"])
        node["have_given"] = have["given"].get(node["skip_key"])
        node["have"] = 0
        if not node["skip"] and node["total"] is not None:
            node["have"] = min(have["left"].get(node["skip_key"], 0), node["total"])
            have["left"][node["skip_key"]] = have["left"].get(node["skip_key"], 0) - node["have"]
        node["need"] = node["total"] - node["have"] if node["total"] is not None else None
        if link:
            # 창고 최대 횟수를 찾느라 트리를 여러 번 만들므로 재료별 조회 결과는 cache에 둔다
            acq_key = ("acq", link["category"], link["item_id"])
            if acq_key not in cache:
                cache[acq_key] = produce_sources(db, link["category"], link["item_id"])
            recipe_rows, node["sellers"] = cache[acq_key]
            seen = set()
            for r in recipe_rows:
                rid = r["recipe_item_id"]
                if rid and rid not in seen and rid not in path:
                    seen.add(rid)
                    # 제작 방법별 선택지. 생산 NPC와 얻을 수 있는 레시피 책이 둘 다 있으면 "<id>"(NPC)와
                    # "<id>b"(책, 어디서나) 두 개로 나눈다.
                    sub = load_produce_recipe(db, rid, cache)
                    if isinstance(rid, str):
                        kinds = [(rid, "변성연금")]
                    elif sub and sub["npcs"] and sub["book_owned"]:
                        kinds = [(str(rid), "레시피-NPC"), (f"{rid}b", "레시피-책")]
                    elif sub and sub["npcs"]:
                        kinds = [(str(rid), "생산-길드" if sub["guild"] else "생산-NPC")]
                    else:
                        kinds = [(str(rid), "레시피-책")]
                    # NPC 생산 선택지에는 생산 NPC의 시대(예: "15세기 : 2, 3, 4")를 같이 보여준다
                    eras = list(dict.fromkeys(n["era"] for n in sub["npcs"] if n["era"])) if sub else []
                    for value, kind in kinds:
                        node["recipes"].append({"value": value, "kind": kind, "name": r["recipe_name"],
                                                "book": r["recipe_book_name"],
                                                "eras": [] if value.endswith("b") else eras})
            choice = choices.get(node["key"])
            crafted = [r["value"] for r in node["recipes"] if not r["value"].startswith("t")]
            if choice in {r["value"] for r in node["recipes"]}:
                node["choice"] = choice
            elif choice != "buy" and not node["sellers"] and crafted:
                node["choice"] = crafted[0]
        if node["skip"] or node["need"] == 0:
            pass  # 조달 선택(choice)은 다시 체크/보유량 변경 때를 위해 남기고 펼치지만 않는다
        elif node["choice"] != "buy" and node["need"] is not None:
            rid = parse_produce_id(node["choice"].removesuffix("b"))
            sub = load_produce_recipe(db, rid, cache)
            if sub and node["choice"].endswith("b"):
                sub = {**sub, "npcs": []}  # 레시피 책으로 생산 — 동선 제외, 필요한 레시피 책에 포함
            node["recipe"] = sub
            node["yield"] = (sub["yields"].get((link["category"], link["item_id"])) if sub else None) or 1
            node["crafts"] = -(-node["need"] // node["yield"])
            node["children"] = build_produce_tree(db, rid, node["crafts"], choices, skip, have, cache, path)
        elif node["choice"] != "buy":
            node["choice"] = "buy"  # 수량 미상이면 제작 횟수를 못 정하므로 펼치지 않는다
        nodes.append(node)
    return nodes


def is_storage_material(m: dict) -> bool:
    """창고(슬롯)에 들어가는 재료인지 — 교역품만 창고에 들어간다."""
    return bool(m["link"]) and m["link"]["category"] == "tradeGoods"


def storage_goods(purchases: dict) -> list[dict]:
    """구매 목록 중 창고에 싣는 교역품(수량을 아는 것). 하위 재료(로프 → 황마)까지 펼친 뒤 실제로 사는 양이라
    중간재를 만드는 데 드는 교역품도 들어간다."""
    return [p for p in purchases.values() if is_storage_material(p) and p["total"]]


def storage_slot_crafts(caps: list[int], count: int, total: int) -> list[int]:
    """슬롯마다 실을 수 있는 횟수 — 1회분(교역품 합계 ÷ 제작 횟수)을 한 세트로 보고 ⌊용량 ÷ 1회분⌋."""
    return [int(cap * count // total) if total else 0 for cap in caps]


def find_max_storage_crafts(build_purchases, caps: list[int], limit: int = 1_000_000) -> int | None:
    """슬롯에 다 들어가는 가장 큰 제작 횟수. 보유량 차감·중간재 올림 때문에 횟수와 구매량이 정비례하지 않아서
    횟수를 바꿔 가며 구매 목록을 다시 만들어 확인한다(2배씩 늘려 범위를 찾고 이분 탐색).
    교역품을 하나도 안 사면(전부 보유 등) 창고 제한이 없으므로 None."""
    def fits(n):
        total = sum(p["total"] for p in storage_goods(build_purchases(n)))
        return total == 0 or sum(storage_slot_crafts(caps, n, total)) >= n

    if not storage_goods(build_purchases(1)) and not storage_goods(build_purchases(limit)):
        return None
    if not fits(1):
        return 0
    lo, hi = 1, 2
    while hi <= limit and fits(hi):
        lo, hi = hi, hi * 2
    hi = min(hi, limit + 1)
    while hi - lo > 1:  # fits(lo) 참, fits(hi) 거짓
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if fits(mid) else (lo, mid)
    return lo


def plan_storage_slots(purchases: dict, count: int, caps: list[int | None], max_crafts: int | None) -> dict | None:
    """창고 슬롯 적재 — 구매 목록 중 교역품(하위 재료 포함, 보유량 뺀 부족분)을 제작 횟수로 나눈 1회분을 한
    세트로 보고 슬롯마다 ⌊용량 ÷ 1회분⌋회분을 섞어 싣는다(레시피 계획과 같은 세트 방식). 슬롯 1부터 채우고,
    넘친 횟수는 left. 재료별 적재량은 슬롯마다 내림하고 남은 낱개를 여유 있는 슬롯에 채워, 슬롯 용량을 넘지
    않으면서 다 들어가는 경우 슬롯 합이 구매량과 정확히 같게 한다.
    선박재료·추가장갑 등 교역품이 아닌 구매 재료는 창고에 안 들어가므로 excluded로 따로 돌려준다."""
    used = [(i + 1, cap) for i, cap in enumerate(caps) if cap is not None]
    goods = storage_goods(purchases)
    total = sum(p["total"] for p in goods)
    if not used or not total:
        return None
    slot_crafts = storage_slot_crafts([cap for _, cap in used], count, total)
    rows, left = [], count
    for (no, cap), crafts in zip(used, slot_crafts):
        k = min(crafts, left)
        left -= k
        rows.append({"no": no, "cap": cap, "crafts": k, "loads": [p["total"] * k // count for p in goods]})
    # 슬롯마다 내림한 뒤 남은 낱개를 여유 있는 슬롯에 나눠 담는다. 실을 횟수(done)분의 비례량 합은 슬롯 용량 합을
    # 넘지 않으므로(⌊용량 ÷ 1회분⌋으로 정했으니) 남은 낱개가 들어갈 자리는 항상 있다.
    done = count - left
    for j, p in enumerate(goods):
        rest = p["total"] * done // count - sum(r["loads"][j] for r in rows)
        for r in rows:
            if rest <= 0:
                break
            if r["crafts"]:
                add = min(rest, r["cap"] - sum(r["loads"]))
                r["loads"][j] += add
                rest -= add
    for r in rows:
        r["total"] = sum(r["loads"])
    per_craft = total / count
    return {"materials": goods, "per_craft": int(per_craft) if per_craft == int(per_craft) else round(per_craft, 1),
            "rows": rows, "max": max_crafts, "cap_sum": sum(cap for _, cap in used), "left": left,
            "unknown": any(is_storage_material(p) and p["total"] is None for p in purchases.values()),
            "excluded": [p for p in purchases.values() if not is_storage_material(p)]}


def collect_purchases(nodes: list[dict], out: dict | None = None) -> dict:
    """트리의 잎(구매) 재료의 부족분(need)을 재료별로 합친다. 수량 미상이 섞이면 total=None.
    제외한 재료와 보유량으로 충분한 재료는 뺀다."""
    out = {} if out is None else out
    for n in nodes:
        if n["skip"] or n["need"] == 0:
            continue
        if n["children"] is not None:
            collect_purchases(n["children"], out)
            continue
        key = n["key"] or n["name"]
        p = out.setdefault(key, {"key": key, "name": n["name"], "link": n["link"],
                                 "total": 0, "sellers": n["sellers"]})
        p["total"] = None if p["total"] is None or n["need"] is None else p["total"] + n["need"]
    return out


def collect_recipe_books(nodes: list[dict], out: dict) -> dict:
    """트리에서 제작하기로 한 중간재 레시피 중 레시피 책으로 생산하는 것(생산 NPC 없음)의 책을 모은다."""
    for n in nodes:
        if n["children"] is not None:
            book = n["recipe"]["book"] if n.get("recipe") and not n["recipe"]["npcs"] else None
            if book:
                out.setdefault(book["item_id"], book)
            collect_recipe_books(n["children"], out)
    return out


def collect_productions(nodes: list[dict], out: dict, depth: int = 1) -> dict:
    """트리에서 제작하기로 한 중간재 레시피를 레시피별로 모은다(제작 횟수 합, 가장 깊은 깊이, 바로 아래 재료 deps).
    동선에서 하위 재료부터 생산하도록 깊이를 같이 남긴다."""
    for n in nodes:
        if n["children"] is not None and n.get("recipe"):
            # 같은 레시피라도 NPC 생산과 레시피 책 생산은 따로 모은다
            key = (n["recipe"]["item_id"], bool(n["recipe"]["npcs"]))
            p = out.setdefault(key, {"key": key, "recipe": n["recipe"], "crafts": 0, "depth": depth, "deps": set()})
            p["crafts"] += n["crafts"]
            p["depth"] = max(p["depth"], depth)
            p["deps"] |= production_deps(n["children"])
            collect_productions(n["children"], out, depth + 1)
    return out


def top_production(recipe: dict, crafts: int, tree: list[dict]) -> tuple:
    """맨 위 레시피 생산(깊이 0) — collect_productions에 넘기는 시작 항목."""
    key = (recipe["item_id"], bool(recipe["npcs"]))
    return key, {"key": key, "recipe": recipe, "crafts": crafts, "depth": 0, "deps": production_deps(tree)}


def production_deps(nodes: list[dict]) -> set:
    """생산 하나에 바로 필요한 재료 — 사는 재료 ("buy", 구매 키)와 먼저 만들 하위 생산 ("prod", 생산 키).
    제외했거나 보유량으로 충분한 재료는 기다릴 필요가 없어 뺀다."""
    deps = set()
    for n in nodes:
        if n["skip"] or n["need"] == 0:
            continue
        if n["children"] is not None and n.get("recipe"):
            deps.add(("prod", (n["recipe"]["item_id"], bool(n["recipe"]["npcs"]))))
        elif n["children"] is None:
            deps.add(("buy", n["key"] or n["name"]))
    return deps


def route_productions(productions: dict) -> list[dict]:
    """동선에 넣을 NPC 생산(하위 재료부터). 레시피 책 생산은 어디서나 해서 정류지가 없으므로, 그 생산을 기다리는
    대신 그 생산의 재료를 기다리도록 deps를 펼친다."""
    def resolve(deps):
        out = set()
        for kind, key in deps:
            p = productions.get(key) if kind == "prod" else None
            if p is not None and not p["recipe"]["npcs"]:
                out |= resolve(p["deps"])
            else:
                out.add((kind, key))
        return out

    return sorted(({**p, "deps": resolve(p["deps"])} for p in productions.values() if p["recipe"]["npcs"]),
                  key=lambda p: -p["depth"])


_SEA_COORD_RE = re.compile(r"\((\d+),\s*(\d+)\)\s*$")


def get_place_coords(db: psycopg.Connection) -> dict:
    """장소명 → {category, item_id, xy, via, kind}. 도시는 "좌표", 개인 농장은 "해역" 텍스트 끝의 `(x, y)`.
    kind는 도시 "분류"(동맹항, 해적섬 등).
    좌표 없는 내륙 도시(피렌체 등)는 "입구"(도시 또는 필드 → 그 필드의 입구 도시)를 따라가 처음 나오는
    좌표 있는 도시의 좌표를 빌리고 via에 그 도시명을 남긴다. 끝까지 없으면(가상 도시 등) xy=None."""
    places, entrance = {}, {}
    if _refined_on(db, "city", "privateFarm", "field"):
        # 정제 데이터: 도시 좌표·도시 종류(해적섬 등)·입구, 개인 농장 좌표, 필드 입구 (좌표는 원본과 같은 값 — 항로 거리표 그대로)
        for r in db.execute('SELECT item_id, name, "좌표", "도시 종류", "입구" FROM refined.city'):
            xy = (r["좌표"]["x"], r["좌표"]["y"]) if r["좌표"] else None
            places[r["name"]] = {"category": "city", "item_id": r["item_id"], "xy": xy, "via": None, "kind": r["도시 종류"]}
            if r["입구"]:
                entrance[("city", r["item_id"])] = (r["입구"][0]["category"], r["입구"][0]["item_id"])
        for r in db.execute('SELECT item_id, name, "좌표" FROM refined."privateFarm"'):
            xy = (r["좌표"]["x"], r["좌표"]["y"]) if r["좌표"] else None
            places[r["name"]] = {"category": "privateFarm", "item_id": r["item_id"], "xy": xy, "via": None, "kind": None}
        for r in db.execute('SELECT item_id, "입구" FROM refined.field WHERE "입구" IS NOT NULL'):
            entrance[("field", r["item_id"])] = (r["입구"]["category"], r["입구"]["item_id"])
    else:
        for r in db.execute(
            "SELECT ic.category, ic.item_id, ic.name, ra.label, ra.text, ra.links_json FROM items_core ic "
            "LEFT JOIN raw_attrs ra ON ra.category = ic.category AND ra.item_id = ic.item_id "
            "AND ra.label IN ('좌표', '해역', '입구', '분류') "
            "WHERE ic.category IN ('city', 'privateFarm', 'field')"
        ):
            key = (r["category"], r["item_id"])
            if r["category"] != "field":
                place = places.setdefault(r["name"], {"category": r["category"], "item_id": r["item_id"],
                                                      "xy": None, "via": None, "kind": None})
                text = (r["text"] or "").strip()
                if r["label"] == "분류":
                    place["kind"] = text
                m = (_COORD_RE.match(text) if r["label"] == "좌표" and r["category"] == "city"
                     else _SEA_COORD_RE.search(text) if r["label"] == "해역" and r["category"] == "privateFarm"
                     else None)
                if m:
                    place["xy"] = (int(m.group(1)), int(m.group(2)))
            if r["label"] == "입구":
                link = next(iter(_parse_links(r["links_json"])), None)
                if link:
                    entrance[key] = (link["category"], link["item_id"])
    by_id = {(p["category"], p["item_id"]): (name, p) for name, p in places.items()}
    for name, place in places.items():
        key = (place["category"], place["item_id"])
        for _ in range(5):  # 새크라멘토 → 오마하 → 보스턴처럼 여러 단계일 수 있다
            if place["xy"] or key not in entrance:
                break
            key = entrance[key]
            hop = by_id.get(key)
            if hop and hop[1]["xy"] and not hop[1]["via"]:
                place["xy"], place["via"] = hop[1]["xy"], hop[0]
    return places


def city_distance(a: tuple[int, int], b: tuple[int, int]) -> float:
    dx = abs(a[0] - b[0])
    return (min(dx, WORLD_WIDTH - dx) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


# build_sea_distances.py가 세계 지도 마스크로 만든 장소(좌표) 간 실제 항로 거리표.
# 파일이 없거나 표에 없는 좌표(새로 생긴 도시 등)는 직선거리로 폴백한다.
_SEA_PATH = Path(__file__).parent / "sea_distances.json"
_sea = json.loads(_SEA_PATH.read_text(encoding="utf-8")) if _SEA_PATH.exists() else {"points": [], "dist": []}
SEA_INDEX = {tuple(p): i for i, p in enumerate(_sea["points"])}
SEA_DIST = _sea["dist"]


def sea_distance(a: tuple[int, int], b: tuple[int, int]) -> float:
    i, j = SEA_INDEX.get(a), SEA_INDEX.get(b)
    if i is not None and j is not None and SEA_DIST[i][j] is not None:
        return SEA_DIST[i][j]
    return city_distance(a, b)


# 같은 스크립트가 만든 장소 쌍별 바다 경로(픽셀 좌표, 동선 지도용)와 그 배경(static/worldmap_route.png, 4096×2048).
_SEA_PATHS_PATH = Path(__file__).parent / "sea_paths.json"
_sea_paths = (json.loads(_SEA_PATHS_PATH.read_text(encoding="utf-8")) if _SEA_PATHS_PATH.exists()
              else {"points": [], "node": [], "paths": {}})
SEA_PATH_NODE = {tuple(p): n for p, n in zip(_sea_paths["points"], _sea_paths["node"])}
# 경로 2만여 개를 파이썬 int 리스트로 두면 수십 MB라 2바이트 정수 배열로 둔다(픽셀 좌표는 ±8192 안).
SEA_PATHS = {k: array("h", v) for k, v in _sea_paths["paths"].items()}
del _sea_paths
MAP_SCALE = 4  # 게임 좌표 / 지도 픽셀
MAP_W, MAP_H = WORLD_WIDTH // MAP_SCALE, 2048


def sea_path_px(a: tuple[int, int], b: tuple[int, int]) -> list[tuple[float, float]]:
    """좌표 a → b 바다 경로(지도 픽셀). 도시 점 → 바다 경로 → 도시 점, 가로 순환을 풀어 a의 x에서 이어진다.
    표에 없으면(새 도시 등) 직선."""
    line = [(a[0] / MAP_SCALE, a[1] / MAP_SCALE)]
    na, nb = SEA_PATH_NODE.get(a), SEA_PATH_NODE.get(b)
    if na is not None and nb is not None and na != nb:
        flat = SEA_PATHS.get(f"{min(na, nb)},{max(na, nb)}") or []
        mid = list(zip(flat[0::2], flat[1::2]))
        line += mid if na < nb else mid[::-1]
    line.append((b[0] / MAP_SCALE, b[1] / MAP_SCALE))
    out = [line[0]]
    for x, y in line[1:]:
        out.append((x + MAP_W * round((out[-1][0] - x) / MAP_W), y))
    return out


def build_route_map(stops: list[dict], cities: dict) -> dict | None:
    """동선 지도 — 정류지(좌표 있는 곳)를 번호 점으로, 정류지 사이를 바다 경로 선으로. 앞 구간 끝에 맞춰 다음 구간을
    지도 폭만큼 옮겨 동선 전체가 이어지게 하고, 그 범위를 담는 viewBox와 배경을 깔 x 위치(가로 순환)를 정한다."""
    marks, lines, prev = [], [], None
    for no, s in enumerate(stops, 1):
        xy = (cities.get(s["name"]) or {}).get("xy")
        if not xy:
            continue
        if prev is None:
            pos = (xy[0] / MAP_SCALE, xy[1] / MAP_SCALE)
            pos = (pos[0] % MAP_W, pos[1])
        else:
            line = sea_path_px(prev[0], xy)
            shift = prev[1][0] - line[0][0]
            line = [(x + shift, y) for x, y in line]
            lines.append(" ".join(f"{x:.1f},{y:.1f}" for x, y in line))
            pos = line[-1]
        same = next((m for m in marks if m["name"] == s["name"] and abs(m["x"] - pos[0]) < 1), None)
        if same:  # 같은 도시를 다시 들르면(왕복 등) 번호를 합친다
            same["label"] += f"·{no}"
            same["produce"] = same["produce"] or bool(s["produces"])
        else:
            marks.append({"x": pos[0], "y": pos[1], "label": str(no), "name": s["name"], "produce": bool(s["produces"]),
                          "start": no == 1})
        prev = (xy, pos)
    return _map_frame(marks, lines)


def _map_frame(marks: list[dict], lines: list[str], dashes: list[str] | None = None) -> dict | None:
    """정류지 점·선(지도 픽셀)을 다 담는 viewBox와 배경을 깔 x 위치(가로 순환)를 정한다. dashes = 점선 구간."""
    if not marks:
        return None
    pts = [p for l in lines + (dashes or []) for p in l.split()]
    xs = [m["x"] for m in marks] + [float(p.split(",")[0]) for p in pts]
    ys = [m["y"] for m in marks] + [float(p.split(",")[1]) for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = max(x1 - x0, 120) * 1.12, max(y1 - y0, 60) * 1.2  # 여백
    w, h = max(w, h * 1.6), max(h, w / 2.6)  # 너무 길쭉하지 않게
    vx, vy = (x0 + x1 - w) / 2, (y0 + y1 - h) / 2
    # 팝업에서 옆으로 옮겨 볼 수 있게 동선 범위 양옆으로 지도 한 장씩 더 깐다. bounds = 옮길 수 있는 범위(x0, x1, y0, y1)
    tiles = [k * MAP_W for k in range(int(vx // MAP_W) - 1, int((vx + w) // MAP_W) + 2)]
    return {"view": [round(vx, 1), round(vy, 1), round(w, 1), round(h, 1)], "tiles": tiles, "map_w": MAP_W,
            "map_h": MAP_H, "bounds": [tiles[0], tiles[-1] + MAP_W, 0, MAP_H],
            "lines": lines, "dashes": dashes or [], "marks": marks}


# 퀘스트 공략 동선(plan-quest-route.md) — 정제 적재 때 quest_route.py가 만든 정류지 목록(refined.quest_route)에
# 지도 좌표를 붙이고 생산 동선과 같은 지도로 그린다. 점 색: 출발 / 육지(도시·필드) / 바다 지점(해역·공략 좌표)
QUEST_MARK_COLORS = {"start": "#2f9e44", "land": "#c92a2a", "sea": "#1c7ed6"}
_QUEST_ACTION_RE = re.compile("생태조사|대화|열람|탐색|인식|관찰|측량|채집|납품|전달|보고|전투|토벌|조우|구입|클릭|조사")


def quest_action_tags(text: str) -> list[str]:
    """행동 글자에 나오는 행동 키워드(나온 순서, 중복 없이 최대 3개)."""
    return list(dict.fromkeys(_QUEST_ACTION_RE.findall(text or "")))[:3]


def _sea_center(bound: dict) -> tuple[int, int]:
    """해역 경계(동서남북, 게임 좌표)의 중심. 서 > 동이면 가로 순환 경계(x = 0)를 넘는 해역."""
    west, east = bound["서"], bound["동"]
    if west > east:
        east += WORLD_WIDTH
    return round((west + east) / 2) % WORLD_WIDTH, round((bound["북"] + bound["남"]) / 2)


def resolve_quest_stops(db: psycopg.Connection, stops: list[dict]) -> list[dict]:
    """정류지마다 지도 좌표(map_xy), 기준 도시(via), 바다 지점 여부(sea), 단계별 행동 태그를 붙인다.
    도시 = 장소 좌표(내륙 도시는 입구 도시), 필드·던전 = 자체 좌표(상륙지) 또는 입구를 따라간 도시,
    해역 = 공략 좌표 또는 해역 경계 중심, 장소 미상 = 공략 좌표가 있을 때만."""
    places = get_place_coords(db)
    by_id = {(p["category"], p["item_id"]): (name, p) for name, p in places.items()}
    fields = {r["item_id"]: r for r in db.execute('SELECT item_id, "좌표", "입구" FROM refined.field')}
    dungeons = {r["item_id"]: r["입구"] for r in db.execute('SELECT item_id, "입구" FROM refined.dungeon')}
    seas = {r["item_id"]: r["경계"] for r in db.execute('SELECT item_id, "경계" FROM refined.sea')}

    def land(cat: str, iid: int) -> tuple[tuple[int, int] | None, str | None]:
        hopped = False
        for _ in range(6):  # 던전 → 유적 내부 → 외곽 → 도시처럼 여러 단계일 수 있다
            if cat == "dungeon":
                ent = dungeons.get(iid)
            elif cat == "field":
                f = fields.get(iid)
                if f and f["좌표"]:
                    return (f["좌표"]["x"], f["좌표"]["y"]), None
                ent = f and f["입구"]
            else:
                name, p = by_id.get((cat, iid), (None, {}))
                if not p.get("xy"):
                    return None, None
                return p["xy"], p["via"] or (name if hopped else None)
            if not ent:
                return None, None
            cat, iid, hopped = ent["category"], ent["item_id"], True
        return None, None

    out = []
    for s in stops:
        place, xy, via, sea = s["place"], None, None, False
        if s["xy"]:
            xy, sea = (s["xy"]["x"], s["xy"]["y"]), True
        elif place and place["category"] == "sea":
            if seas.get(place["item_id"]):
                xy, sea = _sea_center(seas[place["item_id"]]), True
        elif place:
            xy, via = land(place["category"], place["item_id"])
        steps = [{**st, "tags": quest_action_tags(st["text"])} for st in s["steps"]]
        out.append({**s, "steps": steps, "map_xy": xy, "via": via, "sea": sea})
    return out


def _port_near(p: tuple[int, int]) -> tuple[int, int]:
    """항로표에 있는 가장 가까운 장소(항구) 좌표. p가 표에 있으면 그대로."""
    if p in SEA_PATH_NODE:
        return p
    return min(SEA_PATH_NODE, key=lambda q: city_distance(p, q), default=p)


def _straight_px(a: tuple[int, int], b: tuple[int, int]) -> list[tuple[float, float]]:
    """좌표 a → b 직선(지도 픽셀). b는 가로 순환을 풀어 a에 가까운 쪽."""
    ax, ay, bx, by = a[0] / MAP_SCALE, a[1] / MAP_SCALE, b[0] / MAP_SCALE, b[1] / MAP_SCALE
    return [(ax, ay), (bx + MAP_W * round((ax - bx) / MAP_W), by)]


def quest_leg_px(a: tuple[int, int], b: tuple[int, int]) -> list[tuple[bool, list[tuple[float, float]]]]:
    """좌표 a → b 구간을 [(점선 여부, 선)]으로. 항로표에 있는 곳끼리는 바다 항로, 바다 지점(표에 없는 좌표)은
    가까운 항구까지 항로 + 항구 ↔ 지점 점선 직선. 두 끝의 가까운 항구가 같으면 점선 직선 하나."""
    pa, pb = _port_near(a), _port_near(b)
    if pa == pb:
        return [(True, _straight_px(a, b))] if a != b else []
    pieces = []
    if pa != a:
        pieces.append((True, _straight_px(a, pa)))
    pieces.append((False, sea_path_px(pa, pb)))
    if pb != b:
        pieces.append((True, _straight_px(pb, b)))
    return pieces


def build_quest_map(stops: list[dict]) -> dict | None:
    """퀘스트 동선 지도 — 좌표 있는 정류지를 번호 점으로 잇는다. 구간 조각마다 앞 조각 끝에 맞춰 지도 폭만큼 옮겨
    동선 전체가 이어지게 한다. 점이 2개 미만이면(한 곳에서 끝나는 퀘스트) 지도 없음."""
    marks, lines, dashes = [], [], []
    prev = None  # (게임 좌표, 지도 위치)
    for no, s in enumerate(stops, 1):
        xy = s["map_xy"]
        if not xy:
            continue
        if prev is None:
            pos = ((xy[0] / MAP_SCALE) % MAP_W, xy[1] / MAP_SCALE)
        else:
            pos = prev[1]
            for dashed, line in quest_leg_px(prev[0], xy):
                k = MAP_W * round((pos[0] - line[0][0]) / MAP_W)
                line = [(x + k, y) for x, y in line]
                (dashes if dashed else lines).append(" ".join(f"{x:.1f},{y:.1f}" for x, y in line))
                pos = line[-1]
        name = s["place"]["name"] if s["place"] else (s["label"] or "바다 지점")
        same = next((m for m in marks if abs(m["x"] - pos[0]) < 1 and abs(m["y"] - pos[1]) < 1), None)
        if same:  # 같은 자리(다시 들르기, 내륙 도시·필드가 입구 도시 좌표를 빌림)면 번호·이름을 합친다
            same["label"] += f"·{no}"
            if name not in same["name"].split(" / "):
                same["name"] += f" / {name}"
        else:
            kind = "start" if not marks else "sea" if s["sea"] else "land"
            marks.append({"x": pos[0], "y": pos[1], "label": str(no), "name": name, "color": QUEST_MARK_COLORS[kind]})
        prev = (xy, pos)
    return _map_frame(marks, lines, dashes) if len(marks) >= 2 else None


# 퀘스트 준비 아이템 구입처·자동 공략(plan-quest-auto-guide.md) — 팝업을 열 때 계산한다.
QUEST_BUY_OPTIONS = 3  # 아이템마다 보여줄 구입처 수(추천 1 + 대안)


def rank_quest_purchases(starts: list[dict], dest_xy, items: list[dict], sellers: dict, dist) -> tuple:
    """(출발지, [{item, qty, options}]) — 준비 아이템마다 판매처를 (출발 → 구입처 + 구입처 → 목적지) 거리로 줄 세워
    앞 QUEST_BUY_OPTIONS곳. 목적지 좌표가 없으면 출발 쪽 거리만, 출발도 없으면 가격순. 좌표 없는 판매처는 뒤로.
    출발지 후보(의뢰 장소)가 여럿이면 아이템별 추천 구입처 점수 합이 가장 작은 곳. starts = [{place, xy}],
    sellers = {(category, item_id): [{place, xy, price, seller, cond}]}."""
    def score(start_xy, o):
        if not o["xy"]:
            return (2, 0, o["price"] or 0)
        d = (dist(start_xy, o["xy"]) if start_xy else 0) + (dist(o["xy"], dest_xy) if dest_xy else 0)
        return (0 if start_xy or dest_xy else 1, d, o["price"] or 0)

    best = None
    for start in starts or [{"place": None, "xy": None}]:
        rows = []
        for it in items:
            ref = it["아이템"]
            opts = sorted(sellers.get((ref["category"], ref["item_id"]), []), key=lambda o: score(start["xy"], o))
            rows.append({"item": ref, "qty": it.get("수량") or 1, "options": opts[:QUEST_BUY_OPTIONS]})
        total = sum(score(start["xy"], r["options"][0])[1] for r in rows if r["options"])
        if not any(r["options"] for r in rows) and start["xy"] and dest_xy:
            total = dist(start["xy"], dest_xy)  # 살 게 없으면 목적지에 가까운 의뢰 장소
        if best is None or total < best[0]:
            best = (total, start, rows)
    return best[1], best[2]


def auto_quest_stops(start: dict | None, purchases: list[dict], dest: dict, recipient: dict | None,
                     description: str | None) -> list[dict]:
    """공략 없는 퀘스트의 정류지(quest_route.parse_route와 같은 모양): 의뢰 장소에서 수주 → 추천 구입처에서
    준비 아이템 구입(같은 곳은 합침) → 목적지에서 전달. 단계마다 refs(링크로 보여줄 항목)를 붙인다."""
    stops: list[dict] = []

    def add(place, text, refs, notes=()):
        if stops and place and stops[-1]["place"] == place:
            s = stops[-1]
        else:
            s = {"place": place, "label": place["name"] if place else "", "xy": None, "steps": []}
            stops.append(s)
        s["steps"].append({"no": sum(len(x["steps"]) for x in stops) + 1, "text": text, "notes": list(notes),
                           "refs": refs})

    # 두캇 판매처가 없는 아이템(생산·채집 등)은 정류지 대신 수주 단계 메모로
    unbuyable = [f"준비: {p['item']['name']} {p['qty']}개 — 두캇 판매처가 없어 아이템 페이지의 획득 방법 참고"
                 for p in purchases if not p["options"]]
    if start:
        add(start["place"], "퀘스트 수주", [], unbuyable)
        unbuyable = []
    for p in purchases:
        if not p["options"]:
            continue
        o = p["options"][0]
        cost = f" ({o['price']:,}두캇 × {p['qty']} = {o['price'] * p['qty']:,}두캇)" if o["price"] else ""
        add(o["place"], f"{o['seller']}에게서 {p['item']['name']} {p['qty']}개 구입{cost}", [p["item"]])
    goods = ", ".join(f"{p['item']['name']} {p['qty']}개" for p in purchases) or "의뢰 물품"
    text = f"{recipient['name']}에게 {goods} 전달" if recipient else f"{goods} 전달 (받는 사람은 퀘스트 설명 참고)"
    add(dest, text, [recipient] if recipient else [],
        unbuyable + ([f"퀘스트 설명: {description}"] if description else []))
    return stops


def quest_recipient(db: psycopg.Connection, dest: dict | None, description: str | None) -> dict | None:
    """설명에 이름이 나오는 목적지 도시의 도시 인물(긴 이름 우선). 대부분은 '교역소주인' 같은 시설이라 없다."""
    if not dest or dest["category"] != "city" or not description:
        return None
    npcs = db.execute('SELECT item_id, name FROM refined."cityNpc" WHERE "도시" = %s', (dest["item_id"],)).fetchall()
    for n in sorted(npcs, key=lambda n: -len(n["name"] or "")):
        if n["name"] and n["name"] in description:
            return {"category": "cityNpc", "item_id": n["item_id"], "name": n["name"]}
    return None


# 공략에 이런 말이 있으면 작성자가 준비 아이템 구하는 법을 이미 적은 것으로 보고 구입 단계를 보충하지 않는다
_QUEST_BUY_WORDS_RE = re.compile("구입|구매|매입|사서|사 서|사고|사온|조달|준비|판매|구해")


def supplement_quest_stops(head: list[dict], route_stops: list[dict]) -> list[dict]:
    """자동으로 만든 앞 단계(수주·구입, auto 표시) 뒤에 공략 정류지를 잇는다. 공략 단계 번호는 앞 단계 수만큼 민다."""
    k = sum(len(s["steps"]) for s in head)
    head = [{**s, "steps": [{**st, "auto": True} for st in s["steps"]]} for s in head]
    rest = [{**s, "steps": [{**st, "no": st["no"] + k} for st in s["steps"]]} for s in route_stops]
    if head and rest and _place_key(head[-1]) and _place_key(head[-1]) == _place_key(rest[0]) \
            and head[-1].get("xy") == rest[0].get("xy"):
        # 같은 곳(의뢰 도시에서 바로 시작하는 공략)이면 한 정류지로 — 수주 단계가 그 정류지 맨 앞에 온다
        return head[:-1] + [{**rest[0], "steps": head[-1]["steps"] + rest[0]["steps"]}] + rest[1:]
    return head + rest


def accept_quest_head(db: psycopg.Connection, starts: list[dict], route_stops: list[dict]) -> list[dict] | None:
    """맨 앞에 붙일 "퀘스트 수주" 정류지 — 공략은 모두 수주 다음 단계부터 적혀 있다(공략의 시작은 항상 수주).
    첫 정류지가 의뢰 장소이거나 같은 좌표(의뢰 도시 안 건물·내륙)면 그 의뢰 도시. 의뢰 장소가 여럿이면 공략에서 처음으로
    좌표가 있는 정류지에 항로가 가장 가까운 곳, 그런 정류지가 없으면 장소 없이 후보를 적는다. 의뢰 도시가 없으면 None."""
    if not starts or not route_stops:
        return None
    first = route_stops[0]
    step = {"no": 1, "text": "퀘스트 수주", "notes": [], "refs": []}
    cands = resolve_quest_stops(db, [{"place": c, "label": c["name"], "xy": None, "steps": [step]} for c in starts])
    # 의뢰 도시 + 좌표('고어에서 서쪽 … (3193, 4111)')는 도시 밖 바다 지점이라 같은 곳으로 보지 않는다
    same = [c for c in cands if not first.get("xy") and _place_key(c) == _place_key(first)] \
        or [c for c in cands if first["map_xy"] and c["map_xy"] == first["map_xy"]]
    if same:
        return same[:1]
    target = next((s["map_xy"] for s in route_stops if s["map_xy"]), None)
    located = [c for c in cands if c["map_xy"]]
    if len(cands) == 1:
        return cands
    if target and located:
        return [min(located, key=lambda c: sea_distance(c["map_xy"], target))]
    return [{**cands[0], "place": None, "map_xy": None, "via": None,
             "label": "의뢰 도시 (" + " / ".join(c["name"] for c in starts) + ")"}]


def quest_guide_extras(db: psycopg.Connection, quest: dict, description: str | None,
                       route_stops: list[dict]) -> tuple:
    """(준비 아이템 구입처 목록, 보여줄 정류지, 모드). route_stops = 공략에서 만든 정류지(좌표 붙인 것).
    - "auto": 공략이 없고 의뢰 장소·목적지가 있으면 수주 → 구입 → 전달을 통째로 만든다.
    - "supplement": 공략이 목적지에서 전달만 하는 단순 납품(정류지가 모두 목적지, 구입 안내 없음)이고 두캇으로 살 수
      있는 준비 아이템이 있으면, 공략 앞에 수주 → 구입 단계를 붙인다(전달 단계는 공략 원문 그대로).
    - "accept": 그 외 공략은 맨 앞에 의뢰 장소 수주 정류지를 붙인다(accept_quest_head, 의뢰 도시가 없으면 그대로).
    - None: 공략 정류지 그대로."""
    items = quest["준비 아이템"] or []
    dest = quest["목적지"]
    starts = [c for c in quest["의뢰 장소"] or [] if c.get("category") == "city"]
    auto = not route_stops and not quest["공략"] and starts and dest
    simple = bool(route_stops and dest and items and not _QUEST_BUY_WORDS_RE.search(quest["공략"] or "")
                  and all(s["place"] and (s["place"]["category"], s["place"]["item_id"])
                          == (dest["category"], dest["item_id"]) for s in route_stops))
    if not items and not auto:
        return [], *_with_accept_head(db, starts, route_stops)
    sellers = {}
    for it in items:
        ref = it["아이템"]
        sellers[(ref["category"], ref["item_id"])] = [
            {"place": r["위치"], "price": r["가격"], "seller": r["판매자 이름"],
             "cond": bool(r["구매 조건"] or r["시대"])}
            for r in db.execute(
                'SELECT "위치", "가격", "판매자 이름", "구매 조건", "시대" FROM refined.npc_sales '
                "WHERE \"품목 카테고리\" = %s AND \"품목\" = %s AND \"거래 수단\" = '두캇' AND \"위치\" IS NOT NULL",
                (ref["category"], ref["item_id"]))]
    # 출발·목적지·판매처 좌표를 공략 동선과 같은 규칙(resolve_quest_stops)으로 한 번에 정한다
    places = {(p["category"], p["item_id"]): p for p in
              starts + ([dest] if dest else []) + [o["place"] for opts in sellers.values() for o in opts]}
    resolved = resolve_quest_stops(db, [{"place": p, "xy": None, "steps": []} for p in places.values()])
    xy = {(s["place"]["category"], s["place"]["item_id"]): s["map_xy"] for s in resolved}
    for opts in sellers.values():
        for o in opts:
            o["xy"] = xy.get((o["place"]["category"], o["place"]["item_id"]))
    start, purchases = rank_quest_purchases(
        [{"place": c, "xy": xy.get((c["category"], c["item_id"]))} for c in starts],
        xy.get((dest["category"], dest["item_id"])) if dest else None, items, sellers, sea_distance)
    start = start if start["place"] else None
    if auto:
        stops = auto_quest_stops(start, purchases, dest, quest_recipient(db, dest, description), description)
        return purchases, resolve_quest_stops(db, stops), "auto"
    if simple and any(p["options"] for p in purchases):
        head = auto_quest_stops(start, purchases, dest, None, None)[:-1]  # 마지막(전달)은 공략 원문으로
        return purchases, supplement_quest_stops(resolve_quest_stops(db, head), route_stops), "supplement"
    return purchases, *_with_accept_head(db, starts, route_stops)


def attach_place_maps(db: psycopg.Connection, stops: list[dict]) -> list[dict]:
    """필드·던전 정류지에 입구 경로(path: 도시와 정류지 사이에 거치는 1차 필드 등, 바깥쪽부터)와
    그림(maps: [{place, field_map, images}] — field_map: 필드 지도, images: 문서의 '이미지' 속성 그림)을 붙인다 — 공략 정류지에 보여준다."""
    targets = [s for s in stops if s["place"] and s["place"]["category"] in ("field", "dungeon")]
    if not targets:
        return stops
    entrances = {("field", r["item_id"]): r["입구"] for r in db.execute('SELECT item_id, "입구" FROM refined.field')}
    entrances |= {("dungeon", r["item_id"]): r["입구"] for r in db.execute('SELECT item_id, "입구" FROM refined.dungeon')}

    def path_of(key: tuple) -> list[dict]:
        path = []
        for _ in range(6):  # 던전 → 유적 내부 → 외곽 → 도시처럼 여러 단계일 수 있다 (resolve_quest_stops와 같은 한도)
            ent = entrances.get(key)
            if not ent or ent["category"] not in ("field", "dungeon"):
                break
            path.insert(0, ent)
            key = (ent["category"], ent["item_id"])
        return path

    paths = {_place_key(s): path_of(_place_key(s)) for s in targets}
    keys = set(paths) | {(p["category"], p["item_id"]) for path in paths.values() for p in path}
    images = {(r["category"], r["item_id"]): json.loads(r["images_json"]) for r in db.execute(
        "SELECT category, item_id, images_json FROM raw_attrs WHERE label = '이미지' AND images_json IS NOT NULL "
        "AND (category, item_id) IN (SELECT * FROM unnest(%s::text[], %s::int[]))",
        ([k[0] for k in keys], [k[1] for k in keys]))}
    out = []
    for s in stops:
        key = _place_key(s)
        if key not in paths:
            out.append(s)
            continue
        places = paths[key] + [s["place"]]
        maps = [{"place": p, "field_map": fm, "images": images.get((p["category"], p["item_id"]), [])}
                for p in places
                if (fm := field_map.field_map(p["category"], p["item_id"])) or images.get((p["category"], p["item_id"]))]
        out.append({**s, "path": paths[key], "maps": maps})
    return out


def sea_survey(db: psycopg.Connection, sea_id: int) -> dict | None:
    """해역 상세의 해역조사 경로(refined.sea_survey, build_sea_survey.py) — 점 목록과 지도(_map_frame).
    가로 순환은 시작점 기준으로 점마다 가까운 쪽 장(±MAP_W)에 놓아 이음매를 넘는 경로도 이어 그린다."""
    points = db.execute(
        'SELECT "순서", "종류", "앞 순서", "X", "Y" FROM refined.sea_survey WHERE "해역" = %s ORDER BY "순서"', (sea_id,)
    ).fetchall()
    if not points:
        return None
    pos = _survey_positions(points)
    marks = [{"x": pos[p["순서"]][0], "y": pos[p["순서"]][1], "label": str(p["순서"]), "start": p["종류"] == "시작",
              "spare": p["종류"] == "예비"}
             for p in points]
    return {"points": points, "map": _map_frame(marks, *_survey_lines(points, pos)), "spare_color": SURVEY_SPARE_COLOR}


def _survey_positions(points: list[dict]) -> dict[int, tuple[float, float]]:
    """해역 한 곳의 조사 점(순서 순) → 지도 픽셀. 시작점(첫 점)과 가까운 쪽 장에 놓아 이음매를 넘어도 이어진다."""
    sx = points[0]["X"] / MAP_SCALE
    pos = {}
    for p in points:
        x = p["X"] / MAP_SCALE
        pos[p["순서"]] = (round(x + MAP_W * round((sx - x) / MAP_W), 1), round(p["Y"] / MAP_SCALE, 1))
    return pos


SURVEY_SPARE_COLOR = "#be4bdb"  # 예비 점 색(시작 빨강·경유지 흰색과 다르게, 모든 해역조사 지도 공통)


def _survey_lines(points: list[dict], pos: dict) -> tuple[list[str], list[str]]:
    """점을 잇는 선 → (실선, 점선). 예비 점에 닿는 선은 점선."""
    kind = {p["순서"]: p["종류"] for p in points}
    lines, dashes = [], []
    for p in points:
        if p["앞 순서"] is None:
            continue
        a, b = pos[p["앞 순서"]], pos[p["순서"]]
        spare = "예비" in (kind[p["앞 순서"]], p["종류"])
        (dashes if spare else lines).append(f"{a[0]},{a[1]} {b[0]},{b[1]}")
    return lines, dashes


def _survey_by_sea(db: psycopg.Connection) -> list[list[dict]]:
    """해역조사 점 전체를 해역별 목록(순서 순, 해역 이름 포함)으로. 테이블이 없으면 빈 목록."""
    if not _refined_table_exists(db, "sea_survey"):
        return []
    rows = db.execute(
        'SELECT v."해역", s.name, v."순서", v."종류", v."앞 순서", v."X", v."Y" FROM refined.sea_survey v '
        'JOIN refined.sea s ON s.item_id = v."해역" ORDER BY v."해역", v."순서"'
    ).fetchall()
    seas: dict[int, list[dict]] = {}
    for r in rows:
        seas.setdefault(r["해역"], []).append(r)
    return list(seas.values())


def sea_survey_overview(db: psycopg.Connection) -> dict | None:
    """해역 목록의 해역조사 전체 지도 — 해역마다 경로 선과 시작점(해역 이름)을 모은 동선 보기 지도(route_map_modal)."""
    seas = _survey_by_sea(db)
    marks, lines, dashes = [], [], []
    for points in seas:
        pos = _survey_positions(points)
        x, y = pos[points[0]["순서"]]
        marks += [{"x": pos[p["순서"]][0], "y": pos[p["순서"]][1], "label": "", "name": "",
                   "color": SURVEY_SPARE_COLOR, "r": 3} for p in points if p["종류"] == "예비"]
        marks.append({"x": x, "y": y, "label": "", "name": points[0]["name"], "color": "#e03131", "r": 4})
        solid, dashed = _survey_lines(points, pos)
        lines += solid
        dashes += dashed
    return {"map": _map_frame(marks, lines, dashes), "count": len(seas)} if seas else None


def sea_survey_draw_data(db: psycopg.Connection) -> dict:
    """'내 지도에 그리기'(sea_survey_draw.js)용 — 해역마다 [x, y, 앞 점 번호(-1 = 시작점), 예비 여부(1/0)] 목록(지도 픽셀).
    순서가 0부터 빈틈없이 이어져 목록 위치 = 순서."""
    seas = []
    for points in _survey_by_sea(db):
        pos = _survey_positions(points)
        seas.append([[pos[p["순서"]][0], pos[p["순서"]][1], p["앞 순서"] if p["앞 순서"] is not None else -1,
                      int(p["종류"] == "예비")] for p in points])
    return {"map_w": MAP_W, "map_h": MAP_H, "seas": seas}


SURVEY_MAX_POINTS = 100  # 해역 한 곳 점 수 상한(지금 가장 많은 해역도 다섯 개)
SURVEY_KINDS = ("시작", "경유지", "예비")  # 시작은 해역당 하나, 항상 0번


def sea_survey_editor_data(db: psycopg.Connection, sea_id: int, bound: dict | None) -> dict:
    """경로 편집 화면(static/sea_survey_edit.js) 초기 데이터 — 경로 순서대로 점 [x, y, 종류](지도 픽셀,
    시작점과 가까운 쪽 장)과 해역 경계 사각형(지도 픽셀, 점들과 같은 장). 점이 없으면 경계 중심을 보여 준다."""
    points = db.execute(
        'SELECT "순서", "종류", "X", "Y" FROM refined.sea_survey WHERE "해역" = %s ORDER BY "순서"', (sea_id,)
    ).fetchall() if _refined_table_exists(db, "sea_survey") else []
    pos = _survey_positions(points) if points else {}
    pts = [[pos[p["순서"]][0], pos[p["순서"]][1], p["종류"]] for p in points]
    rect = None
    if bound and all(isinstance(bound.get(k), (int, float)) for k in ("동", "서", "남", "북")):
        west, east = bound["서"], bound["동"] + (WORLD_WIDTH if bound["서"] > bound["동"] else 0)
        x0, w = west / MAP_SCALE, (east - west) / MAP_SCALE
        if pts:  # 점들이 있는 장으로 옮긴다
            x0 += MAP_W * round((pts[0][0] - (x0 + w / 2)) / MAP_W)
        rect = [round(x0, 1), round(bound["북"] / MAP_SCALE, 1), round(w, 1), round((bound["남"] - bound["북"]) / MAP_SCALE, 1)]
    return {"map_w": MAP_W, "map_h": MAP_H, "scale": MAP_SCALE, "points": pts, "bound": rect, "kinds": SURVEY_KINDS,
            "spare_color": SURVEY_SPARE_COLOR}


def save_sea_survey(wdb: psycopg.Connection, sea_id: int, points) -> str | None:
    """편집 화면이 보낸 해역 한 곳의 점 목록 [{x, y, kind}](게임 좌표, 경로 순서대로)으로 그 해역 행을 통째로 바꾼다.
    경로는 분기 없는 한 줄 — 순서 = 목록 위치(시작점 0), 앞 순서 = 순서 − 1(sea_survey_draw_data의 '목록 위치 = 순서'
    가정도 지킨다). 시작은 0번 하나만. 잘못된 입력이면 오류 문구를 돌려준다."""
    if not isinstance(points, list) or len(points) > SURVEY_MAX_POINTS:
        return f"점 목록이 없거나 {SURVEY_MAX_POINTS}개를 넘습니다."
    rows = []
    for i, p in enumerate(points):
        x, y, kind = (p.get("x"), p.get("y"), p.get("kind")) if isinstance(p, dict) else (None, None, None)
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in (x, y)):
            return f"{i}번 점 좌표가 정수가 아닙니다."
        if not (0 <= x < WORLD_WIDTH and 0 <= y < MAP_H * MAP_SCALE):
            return f"{i}번 점 좌표가 지도 밖입니다."
        if kind not in SURVEY_KINDS:
            return f"{i}번 점 종류는 {'·'.join(SURVEY_KINDS)} 중 하나여야 합니다."
        if (kind == "시작") != (i == 0):
            return "시작점은 0번 하나만 있어야 합니다."
        rows.append((sea_id, i, kind, i - 1 if i else None, x, y))
    if not wdb.execute("SELECT to_regclass('refined.sea_survey') IS NOT NULL").fetchone()[0]:  # wdb는 dict_row가 아니다
        return "refined.sea_survey 테이블이 없습니다(build_sea_survey.py 먼저 실행)."
    link = wdb.execute('SELECT MIN("링크 번호") FROM refined.sea_survey WHERE "해역" = %s', (sea_id,)).fetchone()[0]
    if link is None:  # 경로가 없던 해역 — 새 링크 번호
        link = wdb.execute('SELECT COALESCE(MAX("링크 번호"), 0) + 1 FROM refined.sea_survey').fetchone()[0]
    wdb.execute('DELETE FROM refined.sea_survey WHERE "해역" = %s', (sea_id,))
    with wdb.cursor() as cur:
        cur.executemany("INSERT INTO refined.sea_survey VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        [r + (link,) for r in rows])
    return None


POINT_MAP_W, POINT_MAP_H = 300, 180  # 공략 좌표 주변 지도 범위(지도 픽셀 — 게임 좌표 1200 × 720)


def attach_point_maps(db: psycopg.Connection, stops: list[dict]) -> list[dict]:
    """공략에 적힌 바다 지점 좌표(xy)가 있는 정류지에 그 주변 지도(point_map: viewBox·배경 위치·좌표 점·범위 안
    항구)를 붙인다 — 정류지 아래에 좌표를 찍은 작은 지도로 보여준다."""
    if not any(s.get("xy") for s in stops):
        return stops
    ports = [(name, p["xy"]) for name, p in get_place_coords(db).items()
             if p["category"] == "city" and p["xy"] and not p["via"]]  # 좌표를 빌린 내륙 도시는 뺀다
    out = []
    for s in stops:
        if not s.get("xy"):
            out.append(s)
            continue
        cx, cy = s["xy"]["x"] / MAP_SCALE, s["xy"]["y"] / MAP_SCALE
        vx, vy = cx - POINT_MAP_W / 2, min(max(cy - POINT_MAP_H / 2, 0), MAP_H - POINT_MAP_H)
        cities = []
        for name, (x, y) in ports:
            px, py = x / MAP_SCALE, y / MAP_SCALE
            px += MAP_W * round((cx - px) / MAP_W)  # 가로 순환 — 좌표 점에 가까운 쪽 장에 놓는다
            if vx <= px <= vx + POINT_MAP_W and vy <= py <= vy + POINT_MAP_H:
                cities.append({"name": name, "x": round(px, 1), "y": round(py, 1)})
        tiles = [k * MAP_W for k in range(int(vx // MAP_W), int((vx + POINT_MAP_W) // MAP_W) + 1)]
        out.append({**s, "point_map": {"view": [round(vx, 1), round(vy, 1), POINT_MAP_W, POINT_MAP_H], "tiles": tiles,
                                       "map_w": MAP_W, "map_h": MAP_H, "x": round(cx, 1), "y": round(cy, 1),
                                       "cities": cities}})
    return out


def _with_accept_head(db: psycopg.Connection, starts: list[dict], route_stops: list[dict]) -> tuple:
    """(정류지, 모드) — 수주 정류지를 붙일 게 있으면 붙이고 "accept", 아니면 그대로 None."""
    head = accept_quest_head(db, starts, route_stops)
    return (supplement_quest_stops(head, route_stops), "accept") if head else (route_stops, None)


def quest_guide(db: psycopg.Connection, item_id: int) -> dict | None:
    """퀘스트 하나의 공략 — {quest, stops(좌표 붙인 정류지), purchases, mode}. 없는 퀘스트면 None.
    공략 동선이 없으면 의뢰 장소·준비 아이템·목적지로 만든 자동 공략, 준비 아이템이 있으면 구입처
    (plan-quest-auto-guide.md). 단순 납품 공략은 앞에 수주·구입 단계를 보충한다."""
    quest = db.execute('SELECT q.item_id, q.name, q."계열", q."공략", q."의뢰 장소", q."목적지", q."준비 아이템", ic.description '
                       "FROM refined.quest q LEFT JOIN items_core ic ON ic.category = 'quest' AND ic.item_id = q.item_id "
                       "WHERE q.item_id = %s", (item_id,)).fetchone()
    if quest is None:
        return None
    row = db.execute("SELECT stops FROM refined.quest_route WHERE item_id = %s", (item_id,)).fetchone()
    stops = resolve_quest_stops(db, row["stops"]) if row else []
    purchases, stops, mode = quest_guide_extras(db, quest, quest["description"], stops)
    return {"quest": quest, "stops": stops, "purchases": purchases, "mode": mode}


# 여러 퀘스트 통합 공략(plan-quest-combo.md) — 지금은 최대 2개
QUEST_COMBO_MAX = 2
# 정류지 하나를 더 들를 때 거리에 더하는 값 — 생산 동선 기본값과 같다. 거리가 조금 짧아도 같은 곳을 한 번에 들르는 쪽을 고른다
QUEST_STOP_PENALTY = PRODUCE_STOP_PENALTY_DEFAULT
app.jinja_env.globals["QUEST_COMBO_MAX"] = QUEST_COMBO_MAX  # base.html의 quest_cart.js data-max


def _place_key(s: dict):
    return (s["place"]["category"], s["place"]["item_id"]) if s["place"] else None


def with_report_stop(guide: dict, target: dict | None) -> list[dict]:
    """퀘스트 정류지 끝에 "퀘스트 보고"(자동) 정류지를 붙인다. target = 보고 도시 정류지, None이면 의뢰 장소로 돌아가기 —
    첫 정류지(수주 정류지, 또는 의뢰 장소와 같은 곳·좌표). 의뢰 장소(도시)가 없는 퀘스트는 돌아갈 곳이 없어 그대로."""
    stops = guide["stops"]
    if not stops:
        return stops
    if target is None:
        if not any(c.get("category") == "city" for c in guide["quest"]["의뢰 장소"] or []):
            return stops
        target = stops[0]
    no = max(st["no"] for s in stops for st in s["steps"]) + 1
    step = {"no": no, "text": "퀘스트 보고", "notes": [], "refs": [], "tags": [], "auto": True}
    return stops + [{**target, "steps": [step]}]


def merge_quest_stops(seqs: list[list[dict]], dist, stop_penalty: float = 0) -> list[dict]:
    """퀘스트별 정류지 목록을 하나로 끼워 넣는다. 각 퀘스트 안 순서는 지키면서 (총 이동 거리(dist) + stop_penalty ×
    다른 곳으로 옮긴 횟수)가 가장 작은 순서(동점이면 앞 퀘스트 먼저). 좌표 없는 정류지는 같은 퀘스트의 직전(없으면 다음) 좌표에 있다고 본다.
    단계마다 quest(퀘스트 순번 0, 1, …)를 붙이고, 연달아 같은 장소면 한 정류지로 합친다."""
    eff = []
    for seq in seqs:
        xs, last = [], None
        for s in seq:
            last = s["map_xy"] or last
            xs.append(last)
        nxt = None
        for i in range(len(seq) - 1, -1, -1):  # 앞쪽 좌표 없는 정류지는 다음 좌표로
            nxt = xs[i] or nxt
            xs[i] = nxt
        eff.append(xs)

    def leg(a, b):
        return dist(a, b) + stop_penalty if a and b and a != b else 0

    @lru_cache(maxsize=None)
    def best(idx: tuple, last: int) -> tuple:
        """(남은 거리, 다음에 갈 퀘스트) — idx = 퀘스트마다 다음 정류지 번호, last = 방금 들른 정류지의 퀘스트."""
        pos = eff[last][idx[last] - 1] if last >= 0 else None
        out = (0, None)
        for q, i in enumerate(idx):
            if i >= len(seqs[q]):
                continue
            nxt = idx[:q] + (i + 1,) + idx[q + 1:]
            cost = leg(pos, eff[q][i]) + best(nxt, q)[0]
            if out[1] is None or cost < out[0]:
                out = (cost, q)
        return out

    merged: list[dict] = []
    idx, last = (0,) * len(seqs), -1
    while True:
        q = best(idx, last)[1]
        if q is None:
            break
        s = seqs[q][idx[q]]
        steps = [{**st, "quest": q} for st in s["steps"]]
        prev = merged[-1] if merged else None
        if prev and _place_key(prev) and _place_key(prev) == _place_key(s) and prev.get("xy") == s.get("xy"):
            prev["steps"] += steps
        else:
            merged.append({**s, "steps": steps})
        idx, last = idx[:q] + (idx[q] + 1,) + idx[q + 1:], q
    best.cache_clear()
    return merged


def plan_route(purchases: dict, cities: dict, start: str | None, productions: list[dict],
               end: str | None = None, stop_penalty: float = PRODUCE_STOP_PENALTY_DEFAULT,
               pins: dict | None = None, cargo: dict | None = None) -> dict:
    """구매 재료와 NPC 생산을 도시 방문 순서로 묶는다. 항구에 들를 때마다 시간이 들어서
    (총 거리 + stop_penalty × 정류지 수)가 가장 작은 동선을 고른다.
    pins = {"buy": {구매 키: 도시}, "make": {레시피 id: 도시}, "join": {구매 키: 도시}} — 사용자가 고른 구입·생산 도시
    (국적·투자 등으로 다른 도시는 못 쓰는 경우)와 구입처 없는 재료를 싣는 도시. 고른 재료는 그 도시 판매처만, 고른 생산은
    그 도시 NPC만 후보로 둔다. 선택지에 없는 값은 무시.
    cargo = {"steps": 제작 단계, "caps": 슬롯 용량들} — 교역품이 창고를 넘을 때만 넘긴다. 중간 제작을 넣어도 창고를 넘는
    양에 PRODUCE_CARGO_OVER_WEIGHT만큼 벌점을 더해 동선을 고르고, 결과에 정류지별 제작·적재량을 담는다.
    1) 출발 도시에서 파는 재료는 출발 도시에서 산다.
    2) 나머지 재료를 덮는 도시 그룹 조합을 찾는다(같은 재료 묶음을 파는 도시는 한 그룹, 그룹 조합을 1개, 2개, …
       순으로 늘려 최소 개수와 그보다 하나 많은 개수까지 — 한 곳에서 몰아 사는 것보다 가까운 두 곳에서 따로 사는
       게 나은 경우를 위해서다. 빼도 다 덮이는 그룹이 낀 조합은 버린다).
    3) 조합마다 방문 순서와 그룹 안 도시를 바꿔 가며 생산·도착까지 이은 전체 동선을 만들어
       점수가 가장 작은 것을 고른다. 좌표 없는 곳에서만 파는 재료는 구매 마지막에 붙인다.
    4) productions(하위 재료부터 정렬된 NPC 생산, deps = 기다릴 재료)는 두 방식으로 놓아 보고 점수가 작은 쪽을 쓴다.
       - 붙이기: 구매가 끝나면 순서대로 가장 가까운 생산 NPC 장소를 들르고, 도착 도시가 있으면 마지막 생산은
         (현재→NPC→도착) 거리 합이 가장 작은 곳에서 한다.
       - 끼워 넣기(insert_productions): 재료가 모인 뒤 이미 들르는 생산 NPC 도시가 있으면 거기서, 없으면 가장 싼
         위치에 생산 도시를 넣는다 — 붙이기 점수 상위 PRODUCE_INSERT_CANDIDATES개 구매 순서에 대해서만.
    도착 도시가 있으면 도착 도시로 끝낸다."""
    def closed(name):  # 해적섬은 들어갈 수 없는 도시라 구매·생산 정류지로 쓰지 않는다
        return (cities.get(name) or {}).get("kind") == "해적섬"

    pins = pins or {}
    buy_options = {}  # 구매 키 → [{place, region}] — 구입 도시 선택지
    for p in purchases.values():
        for s in p["sellers"]:
            name = s["place_name"].removesuffix(" *").strip()
            if not closed(name) and name not in {o["place"] for o in buy_options.get(p["key"], [])}:
                buy_options.setdefault(p["key"], []).append({"place": name, "region": s["region"]})
    buy_pins = {k: v for k, v in (pins.get("buy") or {}).items()
                if v in {o["place"] for o in buy_options.get(k, [])}}

    places: dict[str, dict] = {}
    for p in purchases.values():
        for s in p["sellers"]:
            name = s["place_name"].removesuffix(" *").strip()
            if closed(name) or buy_pins.get(p["key"], name) != name:
                continue
            place = places.setdefault(name, {"region": s["region"], "sells": {}})
            place["sells"].setdefault(p["key"], []).append(s)
    # 구입처 없는 재료를 싣는 도시를 고르면 그 도시에서 사는 재료처럼 동선에 넣는다
    join_pins = {}
    for p in purchases.values():
        name = (pins.get("join") or {}).get(p["key"])
        if name and not p["sellers"] and (cities.get(name) or {}).get("xy") and not closed(name):
            join_pins[p["key"]] = name
            place = places.setdefault(name, {"region": None, "sells": {}})
            place["sells"][p["key"]] = [{"seller_npc": "수집 재료 싣기", "region": None, "place_name": name}]
    buyable = {k for place in places.values() for k in place["sells"]}

    def xy(name):
        return (cities.get(name) or {}).get("xy")

    def leg(a, b):
        return sea_distance(xy(a), xy(b)) if xy(a) and xy(b) else 0

    if start not in cities:
        start = None
    if end not in cities or not xy(end):
        end = None
    need = buyable - set(places.get(start, {"sells": {}})["sells"])
    groups: dict[frozenset, list[str]] = {}
    for name, place in places.items():
        keys = frozenset(place["sells"]) & need
        if keys and xy(name):
            groups.setdefault(keys, []).append(name)
    group_keys = list(groups)
    coverable = set().union(*group_keys) if group_keys else set()

    covers, checked, min_k = [], 0, None
    for k in range(1, len(group_keys) + 1):
        if min_k is not None and k > min_k + 1:
            break
        for c in combinations(group_keys, k):
            checked += 1
            if set().union(*c) == coverable and not any(
                    set().union(*(o for o in c if o is not g)) == coverable for g in c):
                covers.append(c)
                if min_k is None:
                    min_k = k
                if len(covers) >= PRODUCE_ROUTE_MAX_TRIES:
                    break
            if checked >= PRODUCE_COVER_MAX_CHECKS:
                break
        if len(covers) >= PRODUCE_ROUTE_MAX_TRIES or checked >= PRODUCE_COVER_MAX_CHECKS:
            break
    if not covers and coverable:  # 조합이 너무 많으면 가장 많이 덮는 그룹부터 고르는 탐욕법으로
        left, greedy = set(coverable), []
        while left:
            g = max(group_keys, key=lambda g: len(g & left))
            greedy.append(g)
            left -= g
        covers = [tuple(greedy)]

    def open_npcs(p):
        return [n for n in p["recipe"]["npcs"] if not closed(n["place"])] or p["recipe"]["npcs"]

    make_pins = {}
    for p in productions:
        pin = (pins.get("make") or {}).get(p["recipe"]["item_id"])
        if pin in {n["place"] for n in open_npcs(p)}:
            make_pins[p["recipe"]["item_id"]] = pin

    def npcs_of(p):
        pin = make_pins.get(p["recipe"]["item_id"])
        return [n for n in open_npcs(p) if pin is None or n["place"] == pin]

    def build(order: list[str], insert: bool = False) -> list[dict]:
        """구매 도시 순서(order)를 받아 출발·구매·생산·도착 정류지를 잇는다. insert면 생산을 구매 사이에 끼워 넣고
        (insert_productions), 아니면 구매를 다 마친 뒤 가까운 생산 NPC 순서로 붙인다."""
        remaining = set(buyable)
        current = None

        def stop(name):
            place = places.get(name) or {"region": None, "sells": {}}
            keys = [k for k in place["sells"] if k in remaining]
            remaining.difference_update(keys)
            distance = round(leg(current, name)) if current and xy(name) else (0 if current is None else None)
            return {"name": name, "region": place["region"], "city": cities.get(name), "distance": distance,
                    "buys": [{"purchase": purchases[k], "sellers": place["sells"][k]} for k in keys], "produces": []}

        stops = []
        for name in ([start] if start else []) + order:
            stops.append(stop(name))
            current = name
        while remaining:  # 좌표 없는 곳(내륙 도시 등)에서만 파는 재료
            name = max(places, key=lambda n: sum(1 for k in places[n]["sells"] if k in remaining))
            stops.append(stop(name))
        if insert:
            return insert_productions(stops)
        for i, p in enumerate(productions):
            npcs = npcs_of(p)
            here =[n for n in npcs if stops and n["place"] == stops[-1]["name"]]
            if here:  # 지금 있는 도시에 생산 NPC가 있으면 이동 없이 생산
                stops[-1]["produces"].append({**p, "npcs": here})
                continue
            last = end and i == len(productions) - 1
            with_xy = [n for n in npcs if xy(n["place"])]
            if with_xy:
                near = min(with_xy, key=lambda n: leg(current, n["place"]) + (leg(n["place"], end) if last else 0))
                name = near["place"]
                distance = round(leg(current, name)) if current else 0
                current = name
            else:  # 개인 농장/내륙 도시 등 좌표 없는 곳에서만 생산
                name, distance = npcs[0]["place"], None
            stops.append({"name": name, "region": next((n["region"] for n in npcs if n["place"] == name), None),
                          "city": cities.get(name), "distance": distance, "buys": [],
                          "produces": [{**p, "npcs": [n for n in npcs if n["place"] == name]}]})
        if end:
            if stops and stops[-1]["name"] == end:
                stops[-1]["arrival"] = True
            else:
                stops.append({"name": end, "region": None, "city": cities.get(end),
                              "distance": round(leg(current, end)) if current else 0,
                              "buys": [], "produces": [], "arrival": True})
        return stops

    def insert_productions(stops: list[dict]) -> list[dict]:
        """구매 정류지 사이에 NPC 생산을 끼워 넣는다. 하위 생산부터, 재료(사는 재료·먼저 만들 하위 생산)가 다 모인
        정류지 이후의 자리 중 가장 싼 곳 — 이미 들르는 도시에 생산 NPC가 있으면 거기서(추가 비용 0), 없으면
        (늘어나는 거리 + 정박 페널티)가 가장 작은 위치에 생산 NPC 도시를 새로 넣는다. 도착 도시에서도 생산할 수 있다."""
        if end:
            stops.append({"name": end, "region": None, "city": cities.get(end), "buys": [], "produces": [],
                          "arrival": True})
        at = {("buy", b["purchase"]["key"]): s for s in stops for b in s["buys"]}
        for p in productions:
            npcs = npcs_of(p)
            names = list(dict.fromkeys(n["place"] for n in npcs))
            waits = [stops.index(at[d]) for d in p["deps"] if d in at]
            # 새 정류지를 넣을 수 있는 위치: 재료가 모인 정류지(출발 도시 포함) 바로 뒤부터 도착 도시 앞까지
            lower = max(waits) + 1 if waits else (1 if start and stops else 0)
            upper = len(stops) - (1 if end else 0)
            if lower > upper:  # 하위 생산을 도착 도시에서 했으면 그다음 생산 뒤에 도착 도시를 한 번 더 들른다
                stops[-1].pop("arrival")
                stops.append({"name": end, "region": None, "city": cities.get(end), "buys": [], "produces": [],
                              "arrival": True})
                upper += 1
            best = None  # (비용, 넣을 위치, 장소명, 이미 들르는 정류지)
            for s in stops[max(lower - 1, 0):]:
                if s["name"] in names:
                    best = (0, None, s["name"], s)
                    break
            if best is None:
                for name in (n for n in names if xy(n)):
                    for pos in range(lower, upper + 1):
                        a = stops[pos - 1]["name"] if pos > 0 else None
                        b = stops[pos]["name"] if pos < len(stops) else None
                        cost = (leg(a, name) if a else 0) + (leg(name, b) if b else 0) - (leg(a, b) if a and b else 0)
                        if best is None or cost + stop_penalty < best[0]:
                            best = (cost + stop_penalty, pos, name, None)
            if best is None:  # 좌표 없는 곳(개인 농장/내륙 도시 등)에서만 생산 — 재료 뒤, 도착 앞에 둔다
                best = (0, upper, names[0], None)
            _, pos, name, s = best
            if s is None:
                s = {"name": name, "region": next((n["region"] for n in npcs if n["place"] == name), None),
                     "city": cities.get(name), "buys": [], "produces": []}
                stops.insert(pos, s)
            s["produces"].append({**p, "npcs": [n for n in npcs if n["place"] == name]})
            at[("prod", p["key"])] = s
        for i, s in enumerate(stops):
            s["distance"] = 0 if i == 0 else round(leg(stops[i - 1]["name"], s["name"])) if xy(s["name"]) else None
        return stops

    def nearest(frm, names):
        return min(names, key=lambda n: leg(frm, n)) if frm else names[0]

    def greedy_order() -> list[str]:
        """예전 방식(현재 위치에서 거리 ÷ 새로 살 재료 수가 가장 작은 도시)의 구매 순서. 정류지 수가 같을 때
        그룹 안 도시를 한 단계씩 가까운 곳으로 고르는 것보다 짧은 경우가 있어 후보에 같이 넣는다."""
        left, order, prev = set(coverable), [], start
        while left:
            cands = [n for n in places if xy(n) and set(places[n]["sells"]) & left]
            if prev is None:
                name = max(cands, key=lambda n: len(set(places[n]["sells"]) & left))
            else:
                name = min(cands, key=lambda n: leg(prev, n) / len(set(places[n]["sells"]) & left))
            order.append(name)
            left -= set(places[name]["sells"])
            prev = name
        return order

    def simulate(stops):
        return simulate_cargo(
            [{"buys": [(b["purchase"]["key"], b["purchase"]["total"]) for b in s["buys"] if b["purchase"]["total"]],
              "npcs": {p["key"] for p in s["produces"]}} for s in stops],
            cargo["steps"], sum(cargo["caps"]))

    def score(stops):
        base = sum(s["distance"] or 0 for s in stops) + stop_penalty * len(stops)
        return base + PRODUCE_CARGO_OVER_WEIGHT * simulate(stops)["over"] if cargo else base

    # 도시별로 사야 할 재료. 순회 순서가 프로세스마다 달라지지 않게 후보는 places 순서로 돈다.
    sells_needed = {n: set(place["sells"]) & coverable for n, place in places.items() if xy(n)}
    sells_needed = {n: keys for n, keys in sells_needed.items() if keys}

    def cheapest_insert(route: list[str], name: str) -> list[str]:
        """name을 늘어나는 거리가 가장 작은 위치에 넣은 구매 순서."""
        ends = [start] + route + [end]
        pos = min(range(len(route) + 1), key=lambda i: leg(ends[i], name) + leg(name, ends[i + 1]) - leg(ends[i], ends[i + 1]))
        return route[:pos] + [name] + route[pos:]

    def route_neighbors(route: list[str]):
        """구매 순서를 조금 바꾼 후보들 — 도시 빼기, 도시 1~2곳을 다른 도시 하나로 교체, 도시 옮기기, 구간 뒤집기."""
        for size in (1, 2):
            for removed in combinations(range(len(route)), size):
                rest = [n for i, n in enumerate(route) if i not in removed]
                missing = coverable - set().union(*(sells_needed[n] for n in rest))
                if not missing:
                    yield rest
                    continue
                for name in sells_needed:
                    if missing <= sells_needed[name] and name not in rest and (size > 1 or name != route[removed[0]]):
                        yield cheapest_insert(rest, name)
        for i, name in enumerate(route):
            rest = route[:i] + route[i + 1:]
            for pos in range(len(route)):
                if pos != i:
                    yield rest[:pos] + [name] + rest[pos:]
        for i in range(len(route) - 1):
            for j in range(i + 1, len(route)):
                yield route[:i] + route[i:j + 1][::-1] + route[j + 1:]

    def improve_route(route: list[str]) -> tuple[float, list[str]]:
        """더 나은 이웃이 없을 때까지(또는 평가 상한까지) 구매 순서를 다듬는다. 무작위 없이 항상 같은 결과를 낸다."""
        seen = {tuple(route): score(build(route))}
        current, value = route, seen[tuple(route)]
        moved = True
        while moved and len(seen) < PRODUCE_IMPROVE_MAX_EVALS:
            moved = False
            for candidate in route_neighbors(current):
                key = tuple(candidate)
                if key not in seen:
                    if len(seen) >= PRODUCE_IMPROVE_MAX_EVALS:
                        break
                    seen[key] = score(build(candidate))
                if seen[key] < value:
                    current, value, moved = candidate, seen[key], True
                    break
        return value, current

    greedy = greedy_order()
    stops = build(greedy)
    value = score(stops)
    best, tried, ranked = (value, stops), 0, [(value, greedy)]
    for cover in covers or [()]:
        orders = permutations(cover) if len(cover) <= 5 else [sorted(cover, key=len, reverse=True)]
        for order in orders:
            firsts = groups[order[0]] if order and not start else [None]
            for first in firsts:
                route, prev = [], start
                for gi, g in enumerate(order):
                    name = first if gi == 0 and first else nearest(prev, groups[g])
                    route.append(name)
                    prev = name
                stops = build(route)
                value = score(stops)
                ranked.append((value, route))
                if value < best[0]:
                    best = (value, stops)
                tried += 1
                if tried >= PRODUCE_ROUTE_MAX_TRIES:
                    break
            if tried >= PRODUCE_ROUTE_MAX_TRIES:
                break
        if tried >= PRODUCE_ROUTE_MAX_TRIES:
            break
    # 생산을 구매 사이에 끼워 넣는 건 느려서, 구매 뒤에 붙이는 방식 점수로 상위 후보만 다시 만들어 본다.
    # 붙이는 방식 결과도 그대로 후보라 예전보다 나빠지지 않는다.
    ranked.sort(key=lambda r: r[0])
    insert_routes = [route for _, route in ranked[:PRODUCE_INSERT_CANDIDATES]]
    # 상위 후보를 지역 탐색으로 다듬어 끼워 넣기 후보에 더한다(기존 후보를 밀어내면 점수가 나빠질 수 있어 따로 더한다).
    # 도시가 많으면 위 순열 탐색이 순서를 바꿔 보지 못해서다.
    starts = list(dict.fromkeys(tuple(route) for route in insert_routes))[:PRODUCE_IMPROVE_STARTS]
    for route in starts:
        if route:
            value, improved = improve_route(list(route))
            insert_routes.append(improved)
            if value < best[0]:
                best = (value, build(improved))
    for route in insert_routes:
        stops = build(route, insert=True)
        value = score(stops)
        if value < best[0]:
            best = (value, stops)
    stops = best[1]
    if stops and not start:
        start = stops[0]["name"]
    cargo_plan = None
    if cargo:
        cargo_plan = simulate(stops)
        caps = [c for c in cargo["caps"] if c > 0]
        for s, info in zip(stops, cargo_plan["stops"]):
            s["cargo"] = info
            for b in s["buys"]:
                if b["purchase"]["total"] and is_goods(b["purchase"]["key"]):
                    b["slots"] = split_by_caps(b["purchase"]["total"], caps)
        cargo_plan["cap"] = sum(cargo["caps"])
    # 생산 도시 선택지 — NPC 생산마다 (도시, 지역, NPC들). 해적섬은 다른 장소가 있으면 뺀다.
    production_options = []
    for p in productions:
        options = {}
        for n in open_npcs(p):
            o = options.setdefault(n["place"], {"place": n["place"], "region": n["region"], "npcs": []})
            if n["npc"] and n["npc"] not in o["npcs"]:
                o["npcs"].append(n["npc"])
        production_options.append({"recipe": p["recipe"], "crafts": p["crafts"], "options": list(options.values()),
                                   "pin": make_pins.get(p["recipe"]["item_id"])})
    return {"stops": stops, "start": start, "end": end,
            "no_seller": [p for p in purchases.values() if p["key"] not in buyable],
            "total_distance": sum(s["distance"] or 0 for s in stops),
            "buy_options": buy_options, "buy_pins": buy_pins, "join_pins": join_pins, "cargo": cargo_plan,
            "productions": production_options, "map": build_route_map(stops, cities)}


BACKLINKS_PER_CATEGORY = 30


def get_backlinks(db: psycopg.Connection, category: str, item_id: int) -> dict:
    """이 항목을 참조하는 다른 항목들을 소스 카테고리별로 묶어서 반환한다.
    일부 항목(흔한 스킬/재료 등)은 backlink가 수천 건이라 카테고리당
    BACKLINKS_PER_CATEGORY개까지만 보여주고 나머지는 개수만 표시한다.
    정제 역링크(refined.backlinks, refined_index.py)가 있으면 그걸 쓴다 — 정제 데이터가 웹앱의 원본."""
    table = pgsql.SQL("refined.backlinks" if _refined_on(db, "backlinks") else "item_backlinks")
    counts = db.execute(pgsql.SQL(
        "SELECT source_category, COUNT(*) AS cnt FROM {} "
        "WHERE target_category = %s AND target_item_id = %s "
        "GROUP BY source_category ORDER BY cnt DESC").format(table),
        (category, item_id),
    ).fetchall()
    if not counts:
        return {"groups": [], "total": 0}

    groups = []
    total = 0
    for c in counts:
        src_cat = c["source_category"]
        cnt = c["cnt"]
        total += cnt
        items = db.execute(pgsql.SQL(
            "SELECT b.source_item_id, ic.name, ic.title, b.source_label FROM {} b "
            "JOIN items_core ic ON ic.category = b.source_category AND ic.item_id = b.source_item_id "
            "WHERE b.target_category = %s AND b.target_item_id = %s AND b.source_category = %s "
            "ORDER BY b.source_item_id LIMIT %s").format(table),
            (category, item_id, src_cat, BACKLINKS_PER_CATEGORY),
        ).fetchall()
        groups.append(
            {
                "category": src_cat,
                "category_label": get_category_label(db, src_cat),
                "count": cnt,
                # "items"라는 키 이름은 쓰지 않는다 — Jinja에서 dict.items()를 dict의
                # 내장 메서드로 먼저 찾아버려서 템플릿의 {% for it in g.items %}가
                # 우리가 넣은 리스트가 아니라 파이썬 builtin 메서드를 순회하려다 깨진다.
                "entries": [
                    {
                        "item_id": it["source_item_id"],
                        "name": it["name"] or it["title"] or it["source_item_id"],
                        "label": it["source_label"],
                    }
                    for it in items
                ],
                "more": cnt - len(items),
            }
        )
    return {"groups": groups, "total": total}


# ---------------------------------------------------------------------------
# 정제 계층(refined 스키마) 화면 — build_refined_*.py가 로컬 DB에 만든 파생 테이블을 기본 화면으로 보여준다
# (plan-refined-default-view.md, 원본은 상세의 접힌 '원본 데이터'와 목록 ?view=raw).
# refined 스키마가 없는 DB(NAS 등)에서는 아무것도 보이지 않는다(plan-refined-world.md).
# ---------------------------------------------------------------------------
REFINED_REF_RE = re.compile(r"→(\w+)")


def refined_category(db: psycopg.Connection, category: str) -> dict | None:
    """정제 테이블이 적재된 카테고리면 메타 정보(+ 속성 정의 목록), 아니면 None."""
    if not db.execute("SELECT to_regclass('refined.categories') IS NOT NULL AS ok").fetchone()["ok"]:
        return None
    meta = db.execute(
        "SELECT category, group_title, label, item_count, built_at FROM refined.categories WHERE category = %s", (category,)
    ).fetchone()
    if meta is None:
        return None
    meta["fields"] = db.execute(
        "SELECT name, type, column_type, source, rule, note FROM refined.fields WHERE category = %s ORDER BY position",
        (category,),
    ).fetchall()
    return meta


def refined_names(db: psycopg.Connection, fields: list[dict]) -> dict:
    """정수 참조 컬럼(→region 등, item_id만 저장)을 이름으로 보여주기 위한 (카테고리, item_id) → 이름."""
    targets = {m[1] for f in fields if f["column_type"] == "integer" and (m := REFINED_REF_RE.fullmatch(f["type"]))}
    if not targets:
        return {}
    return {
        (r["category"], r["item_id"]): r["name"]
        for r in db.execute(
            "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core WHERE category = ANY(%s)", (list(targets),)
        )
    }


def _format_eras(eras: list[dict]) -> str:
    """[{세기, 기}] → '15세기 4·5기, 16세기 1기' (schema_draft.show_eras와 같은 표기)."""
    parts: dict = {}
    for e in eras:
        parts.setdefault(e.get("특수") or e["세기"], []).append(e.get("기"))
    return ", ".join(
        k if isinstance(k, str) else (f"{k}세기" if v == [None] else f"{k}세기 {'·'.join(str(x) for x in v)}기")
        for k, v in parts.items()
    )


def refined_json(v, commas: bool = False) -> Markup:
    """jsonb 값(참조·참조 목록·시대·좌표 등)을 화면용으로. commas: 정수에 천 단위 쉼표(구매 조건 등)."""
    if isinstance(v, bool):
        return escape("예" if v else "아니오")
    if isinstance(v, int):
        return escape(f"{v:,}" if commas else str(v))
    if isinstance(v, str):
        return render_text_with_images(v)
    if isinstance(v, dict) and "item_id" in v:
        return item_link(v["category"], v["item_id"], v.get("name") or v["item_id"])
    if v is None:
        return Markup('<span class="text-body-secondary">–</span>')
    if isinstance(v, dict) and len(v) == 2 and (pair := _ref_amount(v)):
        # 참조 + 수치 한 쌍(jsonb는 키 순서를 바꿔 저장하므로 직접 조립): 재료 '강철 × 130', 스킬 '사교 +3',
        # 필요 스킬 '주조 6', 설치 효과 '물자 감소 억제 +1 PT', 장비효과 '항해 속도 상승 8'
        target, key, n = pair
        if n is None:
            return refined_json(target)
        fmt = {"수량": "{} × {}", "PT": "{} +{} PT"}.get(key, "{} +{}" if key == "수치" and target.get("category") == "skill" else "{} {}")
        return Markup(fmt).format(refined_json(target), f"{n:,}")
    if isinstance(v, dict) and {"결과", "아이템", "최소", "최대"} <= v.keys():
        # 생산품 → '대성공: 위장약 × 1~2'
        qty = f"{v['최소']}" if v["최소"] == v["최대"] else f"{v['최소']}~{v['최대']}"
        return Markup("{}: {} × {}").format(v["결과"], refined_json(v["아이템"]), qty)
    if isinstance(v, dict) and v.keys() == {"아이템", "수량", "세트"}:
        # 상자 내용물 → '모험가조합 등록증 × 1 (세트)'
        return Markup("{} × {}{}").format(refined_json(v["아이템"]), v["수량"] if v["수량"] is not None else "?",
                                         " (세트)" if v["세트"] else "")
    if isinstance(v, dict) and v.keys() in ({"최소", "최대"}, {"최소", "최대", "기대"}):
        # 범위 → '0~20 (기대 10)' — 선박재료 성능은 최소/최대이고 기본 기대값은 중간값, 던전 층 '1~3'
        exp = f" (기대 {v['기대']})" if v.get("기대") is not None else ""
        return escape(f"{v['최소']}~{v['최대']}{exp}")
    if isinstance(v, dict) and v.keys() == {"대상", "전문"}:
        # 우대 스킬·우대 직업 → '낚시 (전문)' — '*' 표시 = 전문 스킬(+1 보정, 최대 랭크 16 가능)
        return Markup("{}{}").format(refined_json(v["대상"]), " (전문)" if v["전문"] else "")
    if isinstance(v, dict) and v.keys() == {"분류", "스킬", "필요 레벨", "필요 능력치"}:
        # 부관 스킬 → '인식 (모험 15, 교역 2, 전투 1 · 감시 40)' — 배우고 활성화하는 데 필요한 레벨·능력치
        need = ", ".join(f"{k} {n}" for k, n in _game_order(v["필요 레벨"] or {}))
        trait = ", ".join(f"{k} {n}" for k, n in _game_order(v["필요 능력치"] or {}))
        cond = " · ".join(x for x in (need, trait) if x)
        return Markup("{}{}").format(refined_json(v["스킬"]), f" ({cond})" if cond else "")
    if isinstance(v, dict) and v.keys() == {"스킬", "필요 재료"}:
        # 선박 스킬 → '강화기뢰 (화약고 + 특수기뢰)', 재료가 없으면 기본 보유 스킬
        if not v["필요 재료"]:
            return Markup("{} (기본)").format(refined_json(v["스킬"]))
        return Markup("{} ({})").format(refined_json(v["스킬"]), Markup(" + ").join(refined_json(m) for m in v["필요 재료"]))
    if isinstance(v, dict) and v.keys() == {"시작", "종료", "수량", "가격(원)"}:
        # 아이템샵 판매 이력 → '2011-04-13 ~ 2011-04-19 · 21,000원 (수량 1)' — 유료 아이템이라 원(현금) 그대로
        won = f" · {v['가격(원)']:,}원" if v["가격(원)"] is not None else ""
        qty = f" (수량 {v['수량']})" if v["수량"] is not None else ""
        return escape(f"{v['시작']} ~ {v['종료'] or ''}{won}{qty}")
    if isinstance(v, dict) and v.keys() >= {"장소", "NPC"}:
        # 생산 NPC → '런던 대장장이 (16세기 5기)'
        era = f" ({_format_eras(v['시대'])})" if v.get("시대") else ""
        return Markup("{} {}{}").format(refined_json(v["장소"]), v["NPC"] or "", era)
    if isinstance(v, dict) and {"종류", "내용"} <= v.keys() and "택일" not in v:
        # 레시피 기타 조건 → '소피아: 랭크 : 4, 소피아 : 80', '호칭: (링크)'
        return Markup("{}: {}").format(v["종류"], refined_json(v["대상"]) if v.get("대상") else escape(v["내용"] or ""))
    if isinstance(v, dict) and {"종류", "택일"} <= v.keys():
        # 가나돌 선행 조건 {종류, 내용, 대상, 택일} → '역사적 사건: 프레베자 해전 (택일)'
        target = refined_json(v["대상"], commas) if v.get("대상") else escape(v.get("내용") or "")
        return Markup("{}: {}{}").format(v["종류"], target, " (택일)" if v["택일"] else "")
    if isinstance(v, list) and v and all(isinstance(e, dict) and ("세기" in e or "특수" in e) for e in v):
        return escape(_format_eras(v))
    if (isinstance(v, list) and v and all(isinstance(e, dict) and "item_id" not in e for e in v)
            and (len(v) > 6 or any(len(e) >= 3 for e in v))):
        return _refined_table(v, commas)
    if isinstance(v, list):
        return Markup(" / ").join(refined_json(e, commas) for e in v)
    if isinstance(v, dict):
        return Markup(", ").join(
            Markup("{} {}").format(k, refined_json(x, commas)) for k, x in _game_order(v) if x not in (None, [], {}))
    return escape(str(v))


# jsonb는 키 순서를 바꿔 저장한다 — 레벨·부관 능력치·선박 성능은 게임 화면 순서로 다시 정렬해서 보여준다
GAME_KEY_ORDER = ["모험", "교역", "전투", "합계", "항해장", "감시", "회계사", "창고당번", "부함장", "선의",
                  "내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑", "선실", "필요 선원", "포실", "창고",
                  "북", "서", "남", "동", "소형1", "소형2", "중형", "대형1", "대형2"]


# 표로 그릴 때 칸 순서 — 무엇(대상) → 조건 → 수치 순. 없는 키는 뒤로.
TABLE_KEY_ORDER = ["결과", "분류", "종류", "위치", "스킬", "대상", "아이템", "장비", "효과", "레시피", "레거시 피스", "선체", "직업",
                   "장소", "NPC", "출처", "획득 방법", "상세", "내용", "조선 랭크", "기본 재질", "도시", "시대",
                   "필요 레벨", "필요 능력치", "레벨", "랭크", "친밀도", "수치", "PT", "수량", "최소", "최대", "기대",
                   "페이지", "로마 코인", "부연 설명", "필요 재료", "우대 스킬", "조합", "전문", "세트", "택일"]
LEVEL_KEYS = {"모험", "교역", "전투", "합계"}


def _refined_table(rows: list[dict], commas: bool = False) -> Markup:
    """dict 목록 → 표. 레벨 묶음({모험, 교역, 전투})은 칸을 나눈다(부관 스킬: 스킬 | 모험 | 교역 | 전투 | 필요 능력치)."""
    cols: list[tuple[str, str | None]] = []
    for r in rows:
        for k, x in r.items():
            subs = [s for s, _ in _game_order(x)] if isinstance(x, dict) and x and set(x) <= LEVEL_KEYS else [None]
            for s in subs:
                if (k, s) not in cols:
                    cols.append((k, s))
    rank = {k: n for n, k in enumerate(TABLE_KEY_ORDER)}
    level_rank = {k: n for n, k in enumerate(GAME_KEY_ORDER)}
    cols.sort(key=lambda c: (rank.get(c[0], len(rank)), level_rank.get(c[1], -1) if c[1] else -1))
    head = Markup("").join(Markup("<th>{}</th>").format(s or k) for k, s in cols)
    body = Markup("").join(
        Markup("<tr>{}</tr>").format(Markup("").join(
            Markup("<td>{}</td>").format(refined_json(((r.get(k) or {}).get(s) if s else r.get(k)), commas)
                                         if ((r.get(k) or {}).get(s) if s else r.get(k)) not in (None, [], {}) else "–")
            for k, s in cols))
        for r in rows)
    return Markup('<div class="table-responsive"><table class="table table-bordered table-sm mb-0 align-middle small">'
                  '<thead class="table-light"><tr>{}</tr></thead><tbody>{}</tbody></table></div>').format(head, body)


def _game_order(d: dict) -> list[tuple]:
    rank = {k: n for n, k in enumerate(GAME_KEY_ORDER)}
    return sorted(d.items(), key=lambda kv: rank.get(kv[0], len(rank)))


def _ref_amount(v: dict):
    """{참조, 정수} 한 쌍이면 (참조, 정수 키, 정수), 아니면 None."""
    refs = [x for x in v.values() if isinstance(x, dict) and "item_id" in x]
    nums = [(k, x) for k, x in v.items() if x is None or (isinstance(x, int) and not isinstance(x, bool))]
    return (refs[0], nums[0][0], nums[0][1]) if len(refs) == 1 and len(nums) == 1 else None


def refined_value(value, ftype: str, names: dict) -> Markup:
    """정제 컬럼 값 하나를 화면용으로. 가격은 'N 두캇', 정수 참조는 이름 링크."""
    if value is None or value == []:
        return Markup('<span class="text-body-secondary">–</span>')
    if ftype == "두캇" and isinstance(value, int):
        return escape(f"{value:,} 두캇")
    m = REFINED_REF_RE.fullmatch(ftype)
    if m and isinstance(value, int):
        return item_link(m[1], value, names.get((m[1], value), value))
    if isinstance(value, list) and all(isinstance(e, str) for e in value):
        return escape(" / ".join(value))
    if ftype.endswith("×전문[]") and isinstance(value, list):
        # 직업 우대 스킬·스킬 우대 직업 — refined_json은 7개 이상이면 표로 그리므로 목록·상세 모두 한 줄로: '낚시 (전문) / 돛 조종'
        return Markup(" / ").join(refined_json(e) for e in value)
    return refined_json(value)


app.jinja_env.globals["refined_json"] = refined_json


def refined_detail(db: psycopg.Connection, category: str, item_id: int, rows: list[dict]) -> dict | None:
    """항목 상세의 정제 데이터 — 원본 화면 배치 그대로 값만 정제(refined_display), 도시·판매NPC는 판매 표."""
    meta = refined_category(db, category)
    if meta is None:
        return None
    rec = db.execute(
        pgsql.SQL("SELECT * FROM {} WHERE item_id = %s").format(pgsql.Identifier("refined", category)), (item_id,)
    ).fetchone()
    names = refined_names(db, meta["fields"])
    # 직접 등록한 항목(원본 속성·표 없음)은 모든 칸이 입력값이라 '수정됨'을 붙이지 않는다
    overridden = {r["field"] for r in db.execute(
        "SELECT field FROM refined.overrides WHERE category = %s AND item_id = %s", (category, item_id))
    } if rows and _refined_table_exists(db, "overrides") else set()
    # 웹앱에서 원본을 수정한 뒤 정제 적재를 다시 안 했으면 정제 값이 옛 값이다
    updated = db.execute(
        "SELECT raw_updated_at FROM items_core WHERE category = %s AND item_id = %s", (category, item_id)
    ).fetchone()
    # (원본 속성·표가 없는 항목은 등록 화면에서 정제 칸으로 바로 넣은 것이라 옛 값일 수 없다)
    stale = bool(rows and updated and updated["raw_updated_at"] and updated["raw_updated_at"] > meta["built_at"])
    trade_sales = []
    if category == "city" and _refined_table_exists(db, "city_trade_sales"):
        # 분류는 교역품 자신의 정제 정보로 '교역품 >> 의약품 ( 카테고리 1 )', 원본 표처럼 분류끼리 모이게 정렬
        trade_sales = db.execute(
            'SELECT s.* FROM refined.city_trade_sales s LEFT JOIN refined."tradeGoods" g ON g.item_id = s."교역품" '
            'WHERE s."도시" = %s ORDER BY g."교역품 카테고리" NULLS LAST, g."품목 종류", s."교역품 이름"', (item_id,)
        ).fetchall()
        classes = item_classes(db, [("tradeGoods", r["교역품"]) for r in trade_sales])
        trade_sales = [{**r, "분류 표시": classes.get(("tradeGoods", r["교역품"]), "교역품")} for r in trade_sales]
    # 상인 판매(NPC 그룹 npc_sales): 도시는 그 도시 상인들의 교역품 외 판매(교역품은 위 표), 판매NPC는 자기 판매 전체
    merchant_sales = []
    if category == "city" and _refined_table_exists(db, "npc_sales"):
        merchant_sales = npc_sales_by_seller(db, '"소속 도시" = %s AND "품목 카테고리" IS DISTINCT FROM \'tradeGoods\'', item_id)
    elif category == "sellerNpc" and _refined_table_exists(db, "npc_sales"):
        merchant_sales = npc_sales_by_seller(db, '"판매자" = %s', item_id)
    if merchant_sales:  # 분류는 품목 자신의 정제 정보로 '소비품 >> 항해'(링크 없는 품목은 원본 분류)
        classes = item_classes(db, [(r["품목 카테고리"], r["품목"]) for s in merchant_sales for r in s["rows"]])
        for s in merchant_sales:
            for r in s["rows"]:
                r["분류 표시"] = classes.get((r["품목 카테고리"], r["품목"])) or r["분류"]
    # 획득처(아이템 그룹 item_acquisitions): 원본 '획득 방법' 표를 종류별로 정리 + 레시피 생산품에서 보완한 행
    acquisitions = []
    if _refined_table_exists(db, "item_acquisitions"):
        acquisitions = db.execute(
            'SELECT "종류", "출처", "상세", "원본 표에 없음", "채집 구분" FROM refined.item_acquisitions '
            'WHERE category = %s AND item_id = %s ORDER BY "순서"', (category, item_id),
        ).fetchall()
    sections = {"acquisitions": acquisitions, "sales": bool(trade_sales or merchant_sales)}
    display = refined_display(rows, meta["fields"], rec, names, overridden, sections) if rec else []
    if category == "recipe" and rec and display:
        # 생산 계획(제작 횟수·창고 슬롯)도 정제 레시피로 — '필요' 표 바로 뒤(없으면 맨 끝)
        plan = refined_recipe_plan(db, rec)
        if plan:
            target = next((d for d in display if d["type"] == "table" and d.get("heading") == "필요"), None)
            if target is None:
                target = {"type": "table", "heading": "계획 재료", "overridden": False,
                          "html": refined_value(rec["재료"], "아이템×수량[]", names)}
                display.append(target)
            target["recipe_plan"] = plan
    survey = sea_survey(db, item_id) if category == "sea" and _refined_table_exists(db, "sea_survey") else None
    return {"meta": meta, "missing": rec is None, "stale": stale,
            "trade_sales": trade_sales, "merchant_sales": merchant_sales, "display": display, "sea_survey": survey}


_source_parts = refined_index.source_parts  # 배치 규칙을 역링크(refined_index.raw_kept)와 같이 쓴다
_attr_matches = refined_index.attr_matches


def _raw_cell(cell: dict) -> Markup:
    return render_text_with_links(cell.get("text", ""), cell.get("links", []))


def _table_html(headers: list, body_rows: list[list]) -> Markup:
    """원본 표와 같은 모양의 표(table-bordered table-sm, 헤더 table-light)."""
    head = Markup("").join(Markup("<th>{}</th>").format(h) for h in headers)
    body = Markup("").join(
        Markup("<tr>{}</tr>").format(Markup("").join(Markup('<td class="value-text">{}</td>').format(c) for c in row))
        for row in body_rows)
    return Markup('<div class="table-responsive"><table class="table table-bordered table-sm mb-0">'
                  '<thead class="table-light"><tr>{}</tr></thead><tbody>{}</tbody></table></div>').format(head, body)


def _table_entry(heading: str, headers: list, rows: list[list], overridden: bool = False) -> dict:
    """표시 목록의 표 항목 — 헤더·행(칸은 Markup) 데이터와 상세 화면용 html을 같이 담는다(비교 화면은 데이터를 쓴다)."""
    return {"type": "table", "heading": heading, "headers": headers, "rows": rows, "overridden": overridden,
            "html": _table_html(headers, rows)}


def _raw_table_data(raw: dict) -> tuple[list, list[list]]:
    return raw["headers"], [[_raw_cell(c) for c in row] for row in raw["rows"]]


def _refined_rows(rows: list[dict], commas: bool = False) -> tuple[list, list[list]]:
    """dict 목록 → (헤더, 행). 레벨 묶음은 칸을 나눈다 — _refined_table과 같은 칸 구성."""
    cols = refined_edit.table_columns(rows)
    return [s or k for k, s in cols], [
        [refined_json(v, commas) if (v := ((r.get(k) or {}).get(s) if s else r.get(k))) not in (None, [], {}) else "–"
         for k, s in cols] for r in rows]


def _whole_table_data(value, ftype: str, names: dict, raw: dict, overridden: bool):
    """표 전체에서 온 정제 값 → 원본 표 모양. 묶음 값({성능: 값})은 원본 헤더 한 줄로, 'Y' 표는 표시된 칸만 Y로,
    행 목록은 칸 구성이 원본과 같으면 원본 헤더 순서로. 칸 구성이 다르면(선박 스킬: 재료 칸을 하나로 모음) 사용자가
    고치지 않은 동안은 원본 표를 그대로 보여준다(같은 내용). 반환: (헤더, 행), 표가 아닌 값이면 Markup."""
    headers = raw["headers"]
    if isinstance(value, dict) and len(raw["rows"]) <= 1:
        cols = headers + [k for k in value if k not in headers]
        return cols, [[refined_json(value[h]) if value.get(h) is not None else "" for h in cols]]
    if isinstance(value, list) and value and all(isinstance(v, str) for v in value) and set(value) <= set(headers):
        return headers, [["Y" if h in value else "" for h in headers]]
    if isinstance(value, list) and value and all(isinstance(v, dict) and "item_id" not in v for v in value):
        cols = refined_edit.table_columns(value)
        labels = [s or k for k, s in cols]
        if set(labels) <= set(headers):
            order = [cols[labels.index(h)] for h in headers if h in labels]
            return [s or k for k, s in order], [
                [refined_json(v) if (v := ((r.get(k) or {}).get(s) if s else r.get(k))) not in (None, [], {}) else ""
                 for k, s in order] for r in value]
        return _refined_rows(value) if overridden else _raw_table_data(raw)
    if isinstance(value, list) and all(isinstance(v, dict) and "item_id" in v for v in value) and not overridden:
        return _raw_table_data(raw)  # 참조 목록(일반 건조 도시 등) — 원본 표(지역별 행)가 같은 내용
    return refined_value(value, ftype, names)


def _acquisition_tables(acquisitions: list[dict], raw_tables: list[dict]) -> list[dict]:
    """획득처를 종류별 표로 — 원본 '획득 방법' 표의 헤더 순서를 쓰고, 출처 칸(장소·퀘스트 …)에 정제한 링크를 넣는다.
    채집/조달 구분과 '원본 표에 없음'(레시피 생산품에서 보완)은 '비고' 칸."""
    import draft_adventure_schema  # noqa: F401 — 보물지도 획득 방법 표 모양('지역/필드' 등)을 ACQ_KINDS에 등록
    from draft_item_schema import ACQ_KINDS  # 헤더 모양 → (종류, 출처 칸)
    kinds: dict[str, list[dict]] = {}
    for a in acquisitions:
        kinds.setdefault(a["종류"], []).append(a)
    shapes = {}
    for t in raw_tables:
        kind = ACQ_KINDS.get(frozenset(t["headers"]))
        if kind and kind[0] not in shapes:
            shapes[kind[0]] = (t["headers"], kind[1])
    key_of = {name: key for name, key in ACQ_KINDS.values()}
    out = []
    for kind, rows in kinds.items():
        headers, key = shapes.get(kind, (None, key_of.get(kind)))
        if headers is None:
            detail_keys = [k for r in rows for k in (r["상세"] or {})]
            headers = ([key] if key else []) + list(dict.fromkeys(detail_keys))
        note = any(r["원본 표에 없음"] or r["종류"] == "채집/조달" for r in rows)
        body = []
        for r in rows:
            cells = [refined_json(r["출처"]) if h == key else escape((r["상세"] or {}).get(h, "")) for h in headers]
            if note:
                marks = []
                if r["원본 표에 없음"]:
                    marks.append(Markup('<span class="badge text-bg-warning">원본 표에 없음</span>'))
                if r["종류"] == "채집/조달":
                    marks.append(Markup('<span class="badge {}">채집 구분: {}</span>').format(
                        "text-bg-success" if r["채집 구분"] else "text-bg-light border", r["채집 구분"] or "미정"))
                cells.append(Markup(" ").join(marks))
            body.append(cells)
        entry = _table_entry(f"획득 방법 — {kind}", headers + (["비고"] if note else []), body)
        if kind in ("레시피 생산", "변성연금"):
            # 생산 페이지로 바로 가는 칸 — 상세 화면용 html에만 붙인다(비교 화면이 쓰는 헤더·행은 그대로)
            entry["html"] = _table_html(entry["headers"] + ["생산"],
                                        [cells + [_produce_button(r["출처"])] for cells, r in zip(body, rows)])
        out.append(entry)
    return out


def _produce_button(sources: list[dict] | None) -> Markup:
    """획득처 출처의 레시피·변성연금 → 그 생산 페이지로 가는 버튼. 링크가 없으면 빈칸."""
    recipe = next((s for s in sources or [] if s.get("category") in ("recipe", "transmutation")), None)
    return Markup('<a class="btn btn-sm btn-primary py-0" href="{}">생산</a>').format(
        url_for(f"{recipe['category']}_produce", item_id=recipe["item_id"])) if recipe else Markup("")


def refined_display(rows: list[dict], fields: list[dict], rec: dict, names: dict, overridden: set,
                    sections: dict) -> list[dict]:
    """원본 화면 배치(속성·표 순서와 모양)는 그대로 두고 값만 정제 데이터로 바꾼 표시 목록(2026-11-14 사용자 요청).
    정제 칸은 원본 표기(source)가 가리키는 첫 원본 속성·표 자리에 놓는다. 원본에 짝이 없는 정제 칸은 맨 끝에.
    항목: {type: attr|table|raw|section, ...} — raw는 정제 칸이 없는 원본 그대로, section은 획득처·판매 표 자리."""
    info = [{"f": f, "parts": _source_parts(f["source"]), "value": rec.get(f["name"]),
             "empty": rec.get(f["name"]) in (None, [], {}, False), "overridden": f["name"] in overridden}
            for f in fields]
    placed: set[str] = set()
    out: list[dict] = []
    done_sections: set[str] = set()

    def attr_row(i):
        return {"type": "attr", "label": i["f"]["name"], "overridden": i["overridden"],
                "html": refined_value(i["value"], i["f"]["type"], names)}

    # 항목 이름에서 만든 칸(가나돌 '표시 이름', 판매NPC '역할')은 원본에 짝 속성이 없어 맨 위에
    for i in info:
        if any(k == "attr" and lab == "이름" for k, lab, _ in i["parts"]):
            placed.add(i["f"]["name"])
            if not i["empty"]:
                out.append(attr_row(i))

    for r in rows:
        if r["type"] == "attr":
            # 원본 표기가 이 속성을 가리키거나, 정제 칸 이름이 원본 속성 이름과 같으면(퀘스트 '난이도') 이 자리에 둔다
            def matches(i):
                return i["f"]["name"] == r["label"] or any(
                    k == "attr" and _attr_matches(lab, r["label"], i["value"]) for k, lab, _ in i["parts"])
            hits = [i for i in info if i["f"]["name"] not in placed and matches(i)]
            covered = any(matches(i) for i in info)
            for i in hits:
                placed.add(i["f"]["name"])
                if not i["empty"]:
                    out.append(attr_row(i))
            if not covered and ((r.get("text") or "").strip() or r.get("images")):  # 빈 원본 속성(아이콘이 빠진 칸)은 숨김
                out.append({"type": "raw", "row": r})
            continue

        label = r.get("label")
        whole = [i for i in info if i["f"]["name"] not in placed
                 and any(k == "table" and lab == label and sub is None for k, lab, sub in i["parts"])]
        subs = [i for i in info if i["f"]["name"] not in placed
                and any(k == "table" and lab == label and sub is not None for k, lab, sub in i["parts"])]
        for i in whole:
            placed.add(i["f"]["name"])
            if not i["empty"]:
                heading = r["heading"] if len(whole) == 1 else i["f"]["name"]
                data = _whole_table_data(i["value"], i["f"]["type"], names, r, i["overridden"])
                out.append(_table_entry(heading, *data, i["overridden"]) if isinstance(data, tuple) else
                           {"type": "table", "heading": heading, "overridden": i["overridden"], "html": data})
        if subs:
            for i in subs:
                placed.add(i["f"]["name"])
            if r["headers"][:2] == ["종류", "내용"]:
                # 종류/내용 표: '필요 표 · 스킬' → 스킬 행, '필요 표 · 그 외' → 남은 조건 행들
                body = []
                for i in subs:
                    sub = next(s for k, lab, s in i["parts"] if k == "table" and lab == label)
                    if i["empty"]:
                        continue
                    if sub in ("그 외",) and isinstance(i["value"], list):
                        body += [[escape(d.get("종류") or ""),
                                  prereq_html(d["내용"], d.get("대상")) if d.get("종류") == PREREQ_LABEL and d.get("내용")
                                  else refined_json(d["대상"]) if d.get("대상") else escape(d.get("내용") or "")]
                                 for d in i["value"]]
                    else:
                        body.append([escape(i["f"]["name"] if sub in body_labels(subs, label) else sub),
                                     refined_value(i["value"], i["f"]["type"], names)])
                if body:
                    out.append(_table_entry(r["heading"], ["종류", "내용"], body, any(i["overridden"] for i in subs)))
            else:
                # 한 줄 표(기본 성능 등): 원본 헤더 그대로, 정제 칸이 있는 칸만 정제 값
                by_col = {next(s for k, lab, s in i["parts"] if k == "table" and lab == label): i for i in subs}
                raw_row = r["rows"][0] if r["rows"] else []
                cells = [refined_value(by_col[h]["value"], by_col[h]["f"]["type"], names) if h in by_col
                         else (_raw_cell(raw_row[n]) if n < len(raw_row) else "") for n, h in enumerate(r["headers"])]
                out.append(_table_entry(r["heading"], r["headers"], [cells], any(i["overridden"] for i in subs)))
        if whole or subs:
            continue
        if label == "획득 방법" and sections.get("acquisitions"):
            if "acquisitions" not in done_sections:  # 원본 '획득 방법' 표들(모양별로 여러 개) 자리에 종류별 표
                done_sections.add("acquisitions")
                out += _acquisition_tables(sections["acquisitions"], [t for t in rows if t.get("label") == "획득 방법"])
            continue
        if label == "판매 아이템" and sections.get("sales"):
            if "sales" not in done_sections:
                done_sections.add("sales")
                out.append({"type": "section", "name": "sales", "raw": [t for t in rows if t.get("label") == "판매 아이템"]})
            continue
        out.append({"type": "raw", "row": r})

    if sections.get("sales") and "sales" not in done_sections:
        out.append({"type": "section", "name": "sales"})
    if sections.get("acquisitions") and "acquisitions" not in done_sections:  # 원본 표 없이 레시피에서 보완한 획득처
        out += _acquisition_tables(sections["acquisitions"], [])
    for i in info:  # 원본에 짝이 없는 정제 칸(최대 조타 숙련도, 보너스 장비 등)
        if i["f"]["name"] not in placed and not i["empty"]:
            if isinstance(i["value"], list) and i["value"] and all(isinstance(v, dict) and "item_id" not in v for v in i["value"]):
                out.append(_table_entry(i["f"]["name"], *_refined_rows(i["value"]), i["overridden"]))
            else:
                out.append(attr_row(i))
    return out


def body_labels(subs: list[dict], label: str) -> set[str]:
    """같은 하위 행(예: '보상 표 · 두캇' — 보상금·선금)에 정제 칸이 여러 개면 행 이름을 칸 이름으로 쓴다."""
    seen: dict[str, int] = {}
    for i in subs:
        for k, lab, s in i["parts"]:
            if k == "table" and lab == label:
                seen[s] = seen.get(s, 0) + 1
    return {s for s, n in seen.items() if n > 1}


# 아이템 분류 표시 — '카테고리 >> 분류' (2026-11-14 사용자 요청). 카테고리별로 분류에 해당하는 정제 칸(주, 세부).
ITEM_CLASS_FIELDS = {
    "consumable": ("분류", "세부 분류"), "equipment": ("장비 부위", "무기 종류"), "itemEffect": ("분류", "세부 분류"),
    "recipe": ("생산 분류", None), "recipeBook": ("생산 분류", None), "furniture": ("수납 종류", None),
    "certificate": ("분류", None), "itemShop": ("분류", None), "transmutation": ("정책", None),
    "ship": ("용도", "선박 크기"), "cannon": ("포 위치", "포탄 종류"), "studdingSail": ("돛 종류", None),
    "shipMaterial": ("재료 종류", None),
}


def item_classes(db: psycopg.Connection, refs: list[tuple[str, int]]) -> dict[tuple[str, int], str]:
    """(카테고리, item_id) → '소비품 >> 전투 (해상 전투)', 교역품은 '교역품 >> 의약품 ( 카테고리 1 )'.
    분류 칸이 없는 카테고리는 카테고리 이름만."""
    by_cat: dict[str, set[int]] = {}
    for c, i in refs:
        if c and i is not None:
            by_cat.setdefault(c, set()).add(i)
    out = {}
    for cat, ids in by_cat.items():
        label = get_category_label(db, cat)
        if cat == "tradeGoods" and _refined_table_exists(db, "tradeGoods"):
            for r in db.execute('SELECT item_id, "품목 종류", "교역품 카테고리" FROM refined."tradeGoods" WHERE item_id = ANY(%s)',
                                (list(ids),)):
                out[(cat, r["item_id"])] = (f"{label} >> {r['품목 종류']} ( 카테고리 {r['교역품 카테고리']} )"
                                            if r["품목 종류"] else label)
        elif cat in ITEM_CLASS_FIELDS and _refined_table_exists(db, cat):
            main, sub = ITEM_CLASS_FIELDS[cat]
            cols = pgsql.SQL(", ").join(pgsql.Identifier(c) for c in (main, sub) if c)
            for r in db.execute(pgsql.SQL("SELECT item_id, {} FROM {} WHERE item_id = ANY(%s)").format(
                    cols, pgsql.Identifier("refined", cat)), (list(ids),)):
                text = f"{label} >> {r[main]}" if r[main] else label
                if sub and r[sub]:
                    text += f" ({r[sub]})"
                out[(cat, r["item_id"])] = text
        for i in ids:
            out.setdefault((cat, i), label)
    return out


def _refined_table_exists(db: psycopg.Connection, table: str) -> bool:
    # 테이블 이름에 대문자가 있어서('tradeGoods') 따옴표로 감싸야 소문자로 바뀌지 않는다
    return db.execute("SELECT to_regclass(%s) IS NOT NULL AS ok", (f'refined."{table}"',)).fetchone()["ok"]


# 교환 대가 단위 — draft_npc_schema.EXCHANGE_UNITS와 같은 값(웹앱은 정제 스크립트를 import하지 않는다)
EXCHANGE_UNITS = {"로마 코인": "개", "산업 공헌도": "점", "문화 공헌도": "점", "대형 금괴": "g"}


def npc_sales_by_seller(db: psycopg.Connection, where: str, param) -> list[dict]:
    """refined.npc_sales 행을 판매NPC별로 묶는다. 각 행에 화면용 '값'(두캇 가격 또는 교환 대가)과 '조건'을 붙인다."""
    sellers: dict[int, dict] = {}
    for r in db.execute(f'SELECT * FROM refined.npc_sales WHERE {where} ORDER BY "역할", "판매자", "순서"', (param,)):
        if r["거래 수단"] == "두캇":
            cost = f"{r['가격']:,} 두캇" if r["가격"] is not None else None
        else:
            cost = f"{r['교환 대가']:,} {EXCHANGE_UNITS.get(r['거래 수단'], '')} ({r['거래 수단']})" if r["교환 대가"] is not None else None
        cond = [refined_json(r["구매 조건"], True)] if r["구매 조건"] else []
        cond += [escape(_format_eras(r["시대"]))] if r["시대"] else []
        cond += [escape("중심 도시")] if r["중심 도시"] else []
        cond += [escape(f"그룹 {r['그룹']}")] if r["그룹"] is not None else []
        s = sellers.setdefault(r["판매자"], {"id": r["판매자"], "name": r["판매자 이름"], "role": r["역할"],
                                            "currency": r["거래 수단"], "rows": []})
        s["rows"].append({**r, "cost": cost, "cond": Markup(", ").join(cond)})
    return list(sellers.values())


def attach_image_fields(db: psycopg.Connection, rows: list[dict]) -> None:
    """원본 이미지가 필드 지도와 같은 파일이면 이미지에 field_id를 붙인다. 퀘스트·보물지도·발견물의 '공략' 그림은
    모두 필드 지도 그림이라, 화면과 위키가 사라진 원본 대신 field_map으로 그릴 수 있다."""
    images = [img for r in rows for img in r.get("images") or []]
    if not images:
        return
    fields = {img["src"]: r["item_id"] for r in db.execute(
        "SELECT item_id, images_json FROM raw_attrs WHERE category = 'field' AND label = '이미지' AND images_json IS NOT NULL")
        for img in json.loads(r["images_json"])}
    for img in images:
        if img["src"] in fields:
            img["field_id"] = fields[img["src"]]


def load_item_rows(db: psycopg.Connection, category: str, item_id: int) -> list[dict]:
    """원본 속성·표를 원본 문서 순서(position)대로 한 목록으로 — 항목 상세와 비교(정제 배치)가 같이 쓴다."""
    # attrs/tables를 원본 문서 순서(position)대로 하나의 리스트로 합쳐서 렌더링한다.
    # (예전엔 속성 전부 -> 표 전부 순으로 따로 렌더링해서, 원본에서는 "필요"/"보상" 표가
    # "분류"/"난이도" 바로 다음에 나오는데 여기선 맨 아래로 밀려나는 문제가 있었음)
    rows: list[dict] = []

    for row in db.execute(
        "SELECT label, text, links_json, images_json, position FROM raw_attrs "
        "WHERE category = %s AND item_id = %s ORDER BY position, insert_seq",
        (category, item_id),
    ):
        rows.append(
            {
                "type": "attr",
                "position": row["position"],
                "label": row["label"],
                "text": row["text"],
                "links": _parse_links(row["links_json"]),
                "images": json.loads(row["images_json"]) if row["images_json"] else [],
            }
        )
    attach_image_fields(db, rows)

    table_rows = db.execute(
        "SELECT label, headers_json, rows_json, position FROM raw_tables "
        "WHERE category = %s AND item_id = %s ORDER BY position, insert_seq",
        (category, item_id),
    ).fetchall()

    # 같은 label이 여러 표로 나올 수 있음(예: 획득 방법이 퀘스트/해상 NPC 등으로 나뉨) ->
    # 첫 헤더로 구분되는 이름을 붙여서 헤딩만 봐도 어떤 표인지 알 수 있게 함
    label_counts: dict[str, int] = {}
    for tr in table_rows:
        label_counts[tr["label"]] = label_counts.get(tr["label"], 0) + 1
    for tr in table_rows:
        headers = json.loads(tr["headers_json"])
        heading = tr["label"]
        if label_counts[tr["label"]] > 1 and headers:
            heading = f"{tr['label']} — {headers[0]}"
        rows.append(
            {
                "type": "table",
                "position": tr["position"],
                "label": tr["label"],  # 정제 칸 원본 표기('기본 성능 표 · 내구도')와 맞출 때 쓴다
                "heading": heading,
                "headers": headers,
                "rows": json.loads(tr["rows_json"]),
            }
        )

    rows.sort(key=lambda r: r["position"])
    return rows


@app.route("/field-maps/<name>")
def field_map_image(name):
    """필드 지도 그림(field_map.IMAGE_DIR) — field_maps.json에 있는 파일만."""
    if name not in field_map.FILES:
        abort(404)
    return send_from_directory(field_map.IMAGE_DIR, name, max_age=7 * 86400)


@app.route("/field-maps/<int:field_id>.svg")
def field_map_svg(field_id):
    """깃발과 이름표까지 그린 필드 지도 한 장 — 위키 문서(build_wikijs_pages.py)가 이미지로 넣는다.
    이미지로 불린 SVG는 다른 파일을 못 읽으므로 지도 PNG를 안에 담는다."""
    fm = field_map.field_map("field", field_id)
    if fm is None:
        abort(404)
    png = base64.b64encode((field_map.IMAGE_DIR / fm["file"]).read_bytes()).decode()
    response = make_response(render_template("_field_map_svg.html", fm=fm, fm_name=fm["name"],
                                             fm_href=f"data:image/png;base64,{png}"))
    response.mimetype = "image/svg+xml"
    response.cache_control.max_age = 86400
    return response


@app.route("/<category>/<int:item_id>")
def item_detail(category, item_id):
    db = get_db()
    item = db.execute(
        "SELECT category, item_id, name, title, description FROM items_core "
        "WHERE category = %s AND item_id = %s",
        (category, item_id),
    ).fetchone()
    if item is None:
        abort(404)

    rows = load_item_rows(db, category, item_id)
    refined = refined_detail(db, category, item_id, rows)
    if category == "recipe" and not (refined and refined["display"]):
        build_recipe_plan(rows)  # 정제 데이터가 없으면 원본 표로 계획(정제가 있으면 refined_detail이 정제 레시피로 붙임)

    try:
        wiki_list = wiki_comments.fetch_comments(WIKIJS_URL, category, item_id)
    except wiki_comments.CommentError:
        app.logger.warning("위키 댓글 조회 실패: %s/%s", category, item_id, exc_info=True)
        wiki_list = None  # 템플릿에서 "위키 댓글을 불러오지 못함"만 표시하고 webapp 댓글은 그대로 보여준다
    comment_rows = db.execute(
        "SELECT c.id, c.user_id, c.content, c.render_html, c.wiki_synced, c.wiki_comment_id, c.deleted_at, "
        "c.created_at, c.sync_attempted_at, COALESCE(NULLIF(u.name, ''), split_part(u.email, '@', 1)) AS author "
        "FROM item_comments c JOIN users u ON u.id = c.user_id "
        "WHERE c.category = %s AND c.item_id = %s ORDER BY c.created_at",
        (category, item_id),
    ).fetchall()
    user = current_user()
    comments = wiki_comments.merge_comments(
        [r for r in comment_rows if r["deleted_at"] is None],
        wiki_list,
        {r["wiki_comment_id"] for r in comment_rows if r["wiki_comment_id"]},
        user["id"] if user else None,
    )
    retry_comment_sync(comment_rows)

    return render_template(
        "item.html",
        item=item,
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
        rows=rows,
        refined=refined,
        backlinks=get_backlinks(db, category, item_id),
        has_goal_guide=goal_guide_available(db, category, item_id),
        completion=character_completion(db, category, item_id),
        wiki_url=f"{WIKIJS_PUBLIC_URL}/{wiki_comments.LOCALE}/{wiki_comments.page_path(category, item_id)}",
        comments=comments,
        wiki_comments_failed=wiki_list is None,
        comment_error=request.args.get("comment_error"),
        comment_max_chars=wiki_comments.MAX_CONTENT_CHARS,
    )


def sync_comments(comment_ids: list[int]) -> None:
    """webapp 댓글들을 위키 사본에 반영한다. 실패하면 행이 미반영으로 남고 나중에 retry_comment_sync가
    다시 시도한다 — 사용자 요청은 실패로 돌리지 않는다."""
    if not comment_ids or not (WIKI_DATABASE_URL and wiki_comment_bot.email and wiki_comment_bot.password):
        return
    with psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=True) as conn:
        for cid in comment_ids:
            result = wiki_comments.sync_comment(conn, cid, wiki_comment_bot, wiki_comment_db)
            if result not in ("synced", "deleted", "busy", "rate"):
                app.logger.warning("위키 댓글 사본 반영 실패: comment_id=%s %s", cid, result)


def retry_comment_sync(comment_rows: list[dict]) -> None:
    """항목 페이지를 열 때, 위키에 아직 반영 안 된 댓글이 있으면 백그라운드로 다시 시도한다.
    페이지 렌더링은 기다리지 않는다. 같은 댓글은 COMMENT_RETRY_SECONDS에 한 번만."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=COMMENT_RETRY_SECONDS)
    pending = [
        r["id"] for r in comment_rows
        if (not r["wiki_synced"] or r["deleted_at"] is not None)
        and (r["sync_attempted_at"] is None or r["sync_attempted_at"] < cutoff)
    ]
    if pending:
        threading.Thread(target=sync_comments, args=(pending,), daemon=True).start()


def _comment_user(category: str, item_id: int):
    """댓글 작성/수정/삭제 공통 — (사용자, 항목 주소). 비로그인이면 로그인 후 항목 페이지로 돌아오게 한다."""
    item_url = url_for("item_detail", category=category, item_id=item_id)
    user = current_user()
    if user is None:
        if not LOGIN_ENABLED:
            abort(403)
        abort(redirect(url_for("login", next=item_url)))
    return user, item_url


def _comment_fail(item_url: str, code: str):
    return redirect(f"{item_url}?{urlencode({'comment_error': code})}#wiki-comments")


def _own_comment(category: str, item_id: int, comment_id: int, user: dict) -> None:
    """본인 댓글이 아니면 404/403."""
    row = get_db().execute(
        "SELECT user_id FROM item_comments WHERE id = %s AND category = %s AND item_id = %s AND deleted_at IS NULL",
        (comment_id, category, item_id),
    ).fetchone()
    if row is None:
        abort(404)
    if row["user_id"] != user["id"]:
        abort(403)


@app.route("/<category>/<int:item_id>/comments", methods=["POST"])
def item_comment_create(category, item_id):
    """항목 페이지 하단 폼 — webapp 계정으로 댓글을 저장하고 위키 문서에 봇 사본을 올린다.
    Google 로그인 사용자 누구나."""
    user, item_url = _comment_user(category, item_id)
    db = get_db()
    if db.execute("SELECT 1 FROM items_core WHERE category = %s AND item_id = %s", (category, item_id)).fetchone() is None:
        abort(404)
    try:
        content = wiki_comments.validate_content(request.form.get("content"))
    except wiki_comments.CommentError as e:
        return _comment_fail(item_url, e.code)
    comment_id = db.execute(
        "INSERT INTO item_comments (category, item_id, user_id, content) VALUES (%s, %s, %s, %s) RETURNING id",
        (category, item_id, user["id"], content),
    ).fetchone()["id"]
    db.commit()
    sync_comments([comment_id])
    return redirect(f"{item_url}#comment-{comment_id}")


@app.route("/<category>/<int:item_id>/comments/<int:comment_id>/edit", methods=["POST"])
def item_comment_edit(category, item_id, comment_id):
    """본인 댓글 수정 — 저장 후 위키 사본도 고친다."""
    user, item_url = _comment_user(category, item_id)
    _own_comment(category, item_id, comment_id, user)
    try:
        content = wiki_comments.validate_content(request.form.get("content"))
    except wiki_comments.CommentError as e:
        return _comment_fail(item_url, e.code)
    db = get_db()
    db.execute(
        "UPDATE item_comments SET content = %s, wiki_synced = false, updated_at = now() WHERE id = %s",
        (content, comment_id),
    )
    db.commit()
    sync_comments([comment_id])
    return redirect(f"{item_url}#comment-{comment_id}")


@app.route("/<category>/<int:item_id>/comments/<int:comment_id>/delete", methods=["POST"])
def item_comment_delete(category, item_id, comment_id):
    """본인 댓글 삭제 — webapp 목록에선 바로 사라지고, 위키 사본이 지워지면 행도 지운다."""
    user, item_url = _comment_user(category, item_id)
    _own_comment(category, item_id, comment_id, user)
    db = get_db()
    db.execute("UPDATE item_comments SET deleted_at = now() WHERE id = %s", (comment_id,))
    db.commit()
    sync_comments([comment_id])
    return redirect(f"{item_url}#wiki-comments")


COMMENT_IMAGE_ERRORS = {
    "image_type": "PNG, JPEG, GIF, WebP 이미지만 올릴 수 있습니다.",
    "image_too_large": "이미지는 5MB까지 올릴 수 있습니다.",
    "image_empty": "이미지가 비어 있습니다.",
    "not_configured": "이 서버에서는 댓글 이미지 업로드가 설정되지 않았습니다.",
}


@app.route("/<category>/<int:item_id>/comments/image", methods=["POST"])
def item_comment_image(category, item_id):
    """댓글 입력칸에 붙여넣은 이미지(static/comment_paste_image.js)를 위키 문서별 에셋 폴더에 올리고
    댓글에 넣을 Markdown을 돌려준다. 올리는 건 댓글봇 계정이다."""
    if current_user() is None:
        return {"error": "로그인이 필요합니다."}, 401
    exists = get_db().execute(
        "SELECT 1 FROM items_core WHERE category = %s AND item_id = %s", (category, item_id)
    ).fetchone()
    if exists is None:
        abort(404)
    file = request.files.get("image")
    if file is None:
        return {"error": COMMENT_IMAGE_ERRORS["image_empty"]}, 400
    data = file.read(wiki_comments.MAX_IMAGE_BYTES + 1)
    try:
        markdown = wiki_comment_bot.upload_image(category, item_id, data, file.mimetype, WIKIJS_PUBLIC_URL)
    except wiki_comments.CommentError as e:
        if e.code not in COMMENT_IMAGE_ERRORS:
            app.logger.warning("댓글 이미지 업로드 실패: %s/%s %s", category, item_id, e)
            return {"error": "이미지를 올리지 못했습니다. 잠시 후 다시 시도하세요."}, 502
        return {"error": COMMENT_IMAGE_ERRORS[e.code]}, 400
    return {"markdown": markdown}


@app.route("/recipe/<int:item_id>/produce")
def recipe_produce(item_id):
    """레시피 생산 계획 — 하위 재료 재귀 전개 + 구매 목록 + 도시 방문 순서.
    입력(제작 횟수/출발 도시/재료별 조달 방법 src_<category>_<id>/제외할 재료 skip/보유량 have_<category>_<id>/
    창고 슬롯 slot1~4)은 전부 쿼리 파라미터."""
    return render_produce(item_id)


@app.route("/transmutation/<int:item_id>/produce")
def transmutation_produce(item_id):
    """변성연금 생산 계획 — 계산과 입력은 레시피 생산과 같다(plan-transmutation-produce.md)."""
    return render_produce(f"t{item_id}")


def render_produce(item_id: int | str):
    db = get_db()
    ends = produce_ends()
    data = recipe_produce_data(item_id, ends)
    if data is None:
        abort(404)
    category = data["recipe"]["category"]
    response = make_response(render_template(
        "produce.html", **data,
        group_title=get_group_title(db, category),
        category_label=get_category_label(db, category),
    ))
    save_produce_ends(response, ends)
    return response


def recipe_produce_data(item_id: int | str, ends: dict) -> dict | None:
    """레시피 생산 계산 — 화면(recipe_produce)과 API가 같이 쓴다. 입력은 request.args, 출발/도착은 ends. 없는 레시피면 None."""
    db = get_db()
    cache: dict = {}
    recipe = load_produce_recipe(db, item_id, cache)
    if recipe is None:
        return None
    count = max(1, request.args.get("count", 1, type=int))
    choices, skip, given, slot_caps = parse_produce_args()

    def build(n):
        have = {"given": given, "left": dict(given), "shown": set()}
        tree = build_produce_tree(db, item_id, n, choices, skip, have, cache)
        return tree, have, collect_purchases(tree)

    max_crafts = None
    caps = [cap for cap in slot_caps if cap is not None]
    if caps:
        max_crafts = find_max_storage_crafts(lambda n: build(n)[2], caps)
        if request.args.get("fill") and max_crafts:  # 슬롯을 입력하면 제작 횟수를 최대값으로 채운다
            count = max_crafts
    tree, have, purchases = build(count)
    storage = plan_storage_slots(purchases, count, slot_caps, max_crafts)
    cities = get_place_coords(db)
    made = collect_productions(tree, dict([top_production(recipe, count, tree)]))
    productions = route_productions(made)
    stop_penalty = get_produce_stop_penalty(db)
    route = plan_route(purchases, cities, ends["start"], productions, ends["end"], stop_penalty, parse_route_pins())
    top_book = recipe["book"] if recipe["book"] and not recipe["npcs"] else None
    books = collect_recipe_books(tree, {top_book["item_id"]: top_book} if top_book else {})
    return dict(
        recipe=recipe,
        count=count,
        sophia=sophia_total(made),
        tree=tree,
        purchases=list(purchases.values()),
        route=route,
        stop_penalty=stop_penalty,
        books=list(books.values()),
        start_options=sorted(n for n, c in cities.items() if c["category"] == "city" and c["xy"] and not c["via"]),
        start=ends["start"],
        end=ends["end"],
        # 지금 트리에 안 보이는 재료(구매로 바꿔 접힌 하위 재료 등)의 보유량도 다시 펼칠 때를 위해 유지
        hidden_have={k: v for k, v in given.items() if k not in have["shown"]},
        slot_caps=slot_caps,
        has_storage_goods=bool(caps) or bool(storage_goods(purchases)),
        storage=storage,
    )


@app.route("/quest/<int:item_id>/route")
def quest_route(item_id):
    """퀘스트 공략 동선 — 공략을 정류지(장소) 순서로 묶은 목록과 지도(정제 적재 때 만든 refined.quest_route).
    번호 단계가 없는 자유 서술 공략은 원문만 보여준다."""
    data = quest_route_data(item_id)
    if data is None:
        abort(404)
    db = get_db()
    return render_template(
        # partial=1: 퀘스트 상세의 공략 팝업이 fetch로 불러가는 본문만 (quest_route_popup.js)
        "_quest_route_body.html" if request.args.get("partial") else "quest_route.html",
        **data,
        colors=QUEST_MARK_COLORS,
        group_title=get_group_title(db, "quest"),
        category_label=get_category_label(db, "quest"),
    )


def name_quest_steps(stops: list[dict], quest_of) -> None:
    """수주·보고 줄에 어떤 퀘스트인지 '"계열:이름" 퀘스트 수주'처럼 붙인다. quest_of(단계) = 그 단계의 퀘스트 행.
    행동 꼬리표는 resolve_quest_stops가 원래 문구로 붙인 뒤라 이름 속 '조사' 등이 꼬리표가 되지 않는다."""
    for st in (x for s in stops for x in s["steps"]):
        if st["text"] in ("퀘스트 수주", "퀘스트 보고"):
            q = quest_of(st)
            st["text"] = f'"{q["계열"]}:{q["name"]}" {st["text"]}' if q.get("계열") else f'"{q["name"]}" {st["text"]}'


def quest_route_data(item_id: int) -> dict | None:
    """퀘스트 하나의 공략 동선 계산 — 화면(quest_route)과 API가 같이 쓴다. 정제 데이터가 없거나 없는 퀘스트면 None."""
    db = get_db()
    if not _refined_on(db, "quest", "quest_route", "field", "dungeon", "sea"):
        return None
    guide = quest_guide(db, item_id)
    if guide is None:
        return None
    stops = attach_point_maps(db, attach_place_maps(db, guide["stops"]))
    name_quest_steps(stops, lambda st: guide["quest"])
    return dict(
        quest=guide["quest"],
        stops=stops,
        guide_mode=guide["mode"],
        purchases=guide["purchases"],
        step_count=sum(len(s["steps"]) for s in stops),
        route_map=build_quest_map(stops),
    )


# 목표 공략(plan-goal-guide.md) — 목표 항목까지 해야 할 발견물·퀘스트를 정제 데이터로 거슬러 올라가 순서대로
GOAL_GUIDE_CATEGORIES = {"pet", "quest", "discovery", "treasureMap", "job"}  # 그 외는 정제 '획득처'에 따라갈 출처가 있을 때만


def goal_fetcher(db: psycopg.Connection):
    """goal_guide가 쓰는 fetch(category, item_id) → 정제 레코드(dict) 또는 None. 이름은 items_core 이름으로 맞춘다.
    아이템의 '획득처'는 카테고리 표가 아니라 refined.item_acquisitions 행이라 순서대로 붙인다."""
    tables: dict[str, bool] = {}
    has_acq = _refined_table_exists(db, "item_acquisitions")

    def fetch(category: str, item_id: int) -> dict | None:
        if category not in tables:
            tables[category] = _refined_table_exists(db, category)
        if not tables[category]:
            return None
        rec = db.execute(
            pgsql.SQL("SELECT * FROM {} WHERE item_id = %s").format(pgsql.Identifier("refined", category)), (item_id,)
        ).fetchone()
        if rec is not None and has_acq:
            rec["획득처"] = db.execute(
                'SELECT "종류", "출처", "상세" FROM refined.item_acquisitions '
                'WHERE category = %s AND item_id = %s ORDER BY "순서"', (category, item_id)).fetchall()
        return rec
    return fetch


def goal_rewarders(db: psycopg.Connection):
    """goal_guide가 쓰는 rewarders(category, item_id) → 그 아이템을 '보상 아이템'으로 주는 퀘스트 참조 목록.
    권리서처럼 아이템 획득 방법 표에는 없고 퀘스트 보상으로만 적힌 경우를 잇는다."""
    on = _refined_table_exists(db, "quest")

    def rewarders(category: str, item_id: int) -> list[dict]:
        if not on:
            return []
        want = json.dumps([{"아이템": {"category": category, "item_id": item_id}}], ensure_ascii=False)
        return [{"category": "quest", "item_id": r["item_id"], "name": r["name"]} for r in db.execute(
            'SELECT item_id, name FROM refined.quest WHERE "보상 아이템" @> %s::jsonb ORDER BY item_id', (want,))]
    return rewarders


def goal_guide_available(db: psycopg.Connection, category: str, item_id: int) -> bool:
    """항목 상세에 '목표 공략' 버튼을 띄울지 — 따라갈 선행·출처(획득처 또는 보상으로 주는 퀘스트)가 하나라도 있으면."""
    if category in GOAL_GUIDE_CATEGORIES:
        return _refined_table_exists(db, category)
    rec = goal_fetcher(db)(category, item_id)
    if not rec:
        return False
    return any(
        isinstance(r, dict) and r.get("종류") in goal_guide.FOLLOW_ACQ and r.get("출처") for r in rec.get("획득처") or []
    ) or bool(goal_rewarders(db)(category, item_id))


def parse_goal_picks() -> dict[str, str]:
    """?pick=노드>선택지 (여러 개) → {노드: 선택지}."""
    out = {}
    for v in request.args.getlist("pick"):
        node, sep, opt = v.partition(">")
        if sep and node and opt:
            out[node] = opt
    return out


def goal_guide_data(category: str, item_id: int, picks: dict[str, str]) -> dict | None:
    db = get_db()
    item = db.execute(
        "SELECT category, item_id, COALESCE(name, title) AS name FROM items_core WHERE category = %s AND item_id = %s",
        (category, item_id),
    ).fetchone()
    if item is None:
        return None
    plan = goal_guide.build(goal_fetcher(db), goal_guide.key_of(category, item_id), picks, goal_rewarders(db))
    labels = goal_steps_decorate(db, plan["steps"])
    plan["summary"] = goal_guide.summarize(plan["steps"])  # 이름·주소를 붙인 뒤 다시(템플릿 첫 화면용)
    for s in plan["steps"]:
        for o in s["option_nodes"]:
            o["name"] = labels.get(o["key"], o["name"])
            # 이 선택지로 바꾸는 주소 — 다른 선택은 유지
            o["url"] = url_for("goal_guide_page", category=category, item_id=item_id,
                               pick=[f"{k}>{v}" for k, v in {**picks, s["key"]: o["key"]}.items()])
    # 체크를 바꿀 때 요약을 다시 그리는 데 쓰는 단계 정보(static/goal_guide.js)
    steps_json = [{k: s[k] for k in ("key", "no", "name", "kind", "deps", "conds")}
                  | {"skills": [{k: sk[k] for k in ("skill", "name", "level", "url")} for sk in s["skills"]]}
                  for s in plan["steps"]]
    return dict(item=item, plan=plan, picks=picks, goal_steps_json=steps_json,
                pick_args=[f"{k}>{v}" for k, v in picks.items()])  # 한눈에 보기 ↔ 목표 공략 주소에 선택 유지


def goal_steps_decorate(db: psycopg.Connection, steps: list[dict]) -> dict[str, str]:
    """목표 공략·할 일 계획 단계에 items_core 이름·번호·상세 주소·선행 이름·생산 계획 주소를 붙인다. 키 → 이름을 돌려준다."""
    names = _item_names(db, [(s["category"], s["item_id"]) for s in steps if s["category"]])
    for s in steps:
        if s["category"] and (s["category"], s["item_id"]) in names:
            s["name"] = names[(s["category"], s["item_id"])] or s["name"]
    labels = {s["key"]: s["name"] for s in steps}
    public = public_mode()  # 공개 화면은 레시피 외 상세가 없어 글자만 보인다(item_link와 같은 규칙)
    for n, s in enumerate(steps, 1):
        s["no"] = n
        s["url"] = url_for("item_detail", category=s["category"], item_id=s["item_id"]) \
            if s["category"] and (not public or s["category"] == "recipe") else None
        for sk in s["skills"]:
            sk["url"] = None if public else url_for("item_detail", category="skill", item_id=sk["item_id"])
        s["dep_names"] = [labels[d] for d in s["deps"]]
        if s["makes"]:
            # 레시피 단계 → 기존 생산 계획(재료·구입 동선). 횟수 = 준비 수량(대성공이면 더 나와 최대치)
            s["makes"]["name"] = labels.get(s["makes"]["key"], s["makes"]["name"])
            s["produce_url"] = url_for("recipe_produce", item_id=s["item_id"], count=s["makes"]["amount"] or 1)
    return labels


def _goal_stop(place: dict | None, label: str | None, steps: list[dict]) -> dict:
    """한눈에 보기 정류지(퀘스트 공략 정류지와 같은 모양, resolve_quest_stops 전)."""
    return {"place": place, "label": label, "xy": None, "steps": steps}


def _goal_step(text: str, badge: str | None = None, refs: list | None = None) -> dict:
    return {"no": 0, "text": text, "notes": [], "refs": refs or [], "tags": [], "auto": False, "badge": badge}


def goal_route_data(category: str, item_id: int, picks: dict[str, str]) -> dict | None:
    """목표 공략 한눈에 보기(plan-goal-route.md) — 처음에 레시피 재료를 한 번에 사는 구입 동선, 그 뒤 공략 단계 순서대로
    퀘스트 정류지(+보고)·획득처 장소·생산·획득을 이어 붙인 하나의 동선과 지도."""
    data = goal_guide_data(category, item_id, picks)
    if data is None:
        return None
    steps = data["plan"]["steps"]
    return dict(data, **goal_route_build(get_db(), steps, {steps[-1]["key"]}))


def goal_route_build(db: psycopg.Connection, steps: list[dict], goal_keys: set[str]) -> dict:
    """단계 목록(번호 no가 붙은 목표 공략·할 일 계획 단계) → 재료 구입 동선 + 단계 순서대로 이은 정류지·지도.
    goal_keys의 단계에는 '— 목표'를 붙인다. category가 None인 단계(획득처 끝·직접 쓴 할 일)는 이름만 적는다."""
    cities = get_place_coords(db)
    cache: dict = {}

    # 1) 준비 — 레시피 단계(만들 수량만큼) 재료를 합쳐 구입 동선. 맨 위 레시피 생산은 레시피 책을 얻은 뒤라 단계 자리에서
    recipes = []
    for s in steps:
        r = load_produce_recipe(db, s["item_id"], cache) if s["category"] == "recipe" and s["makes"] else None
        if r:
            recipes.append({"step": s, "recipe": r, "count": s["makes"]["amount"] or 1})
    have = {"given": {}, "left": {}, "shown": set()}
    purchases, productions, books = {}, {}, {}
    for e in recipes:
        tree = build_produce_tree(db, e["recipe"]["item_id"], e["count"], {}, set(), have, cache)
        collect_purchases(tree, purchases)
        collect_productions(tree, productions)
        collect_recipe_books(tree, books)  # 중간 재료를 레시피 책으로 만들 때 필요한 책
    start = produce_ends()["start"]
    supply = (plan_route(purchases, cities, start, route_productions(productions), None, get_produce_stop_penalty(db))
              if purchases or productions else None)

    raw: list[dict] = []
    for st in supply["stops"] if supply else []:
        c = st["city"] or {}
        place = {"category": c["category"], "item_id": c["item_id"], "name": st["name"]} if c.get("item_id") else None
        items = [_goal_step(f"구입 — {b['purchase']['name']} {b['purchase']['total']:,}"
                            if b["purchase"]["total"] is not None else f"구입 — {b['purchase']['name']}", "준비",
                            [b["purchase"]["link"]] if b["purchase"]["link"] else None) for b in st["buys"]]
        items += [_goal_step(f"생산 — {p['recipe']['name']} {p['crafts']:,}회 · 생산 NPC", "준비") for p in st["produces"]]
        raw.append(_goal_stop(place, st["name"], items or [_goal_step("출발", "준비")]))
    # 중간 재료 중 레시피 책으로 만드는 것 — 정류지가 없어 구입을 마친 자리에서(하위 재료부터)
    for p in sorted((p for p in productions.values() if not p["recipe"]["npcs"]), key=lambda p: -p["depth"]):
        book = p["recipe"]["book"]
        if not raw:
            raw.append(_goal_stop(None, "어디서나", []))
        raw[-1]["steps"].append(_goal_step(
            f"제작 — {p['recipe']['name']} {p['crafts']:,}회 · 레시피 책{' ' + book['text'] if book and book.get('text') else ''}",
            "준비"))

    def here(step: dict):
        """직전 정류지에 단계를 붙인다(이동 없음). 아직 정류지가 없으면 장소 미상 정류지를 만든다."""
        if not raw:
            raw.append(_goal_stop(None, "어디서나", []))
        raw[-1]["steps"].append(step)

    names = {(p["category"], p["item_id"]): n for n, p in cities.items()}

    def place_of(ref: dict) -> dict | None:
        """참조가 지도에 있는 장소(도시·개인 농장)면 정류지 장소로."""
        name = names.get((ref.get("category"), ref.get("item_id")))
        return {"category": ref["category"], "item_id": ref["item_id"], "name": name} if name else None

    # 2) 공략 단계 순서대로
    guides = []
    for s in steps:
        badge = f"{s['no']}"
        if s["category"] == "quest" and not s["missing"]:
            g = quest_guide(db, s["item_id"])
            if g and g["stops"]:
                guides.append(g)
                # 여러 퀘스트가 이어지므로 수주·보고 줄에 어떤 퀘스트인지 "계열:이름"을 넣는다
                named = f"{g['quest']['계열']}:{s['name']}" if g["quest"].get("계열") else s["name"]
                for qs in with_report_stop(g, None):
                    raw.append({**qs, "steps": [{**x, "badge": badge, "quest_name": s["name"], "quest_label": named}
                                                for x in qs["steps"]]})
                continue
            here(_goal_step(f"퀘스트 {s['name']} — 동선 정보가 없어 공략 페이지 참고", badge,
                            [{"category": "quest", "item_id": s["item_id"], "name": s["name"]}]))
        elif s["category"] is None:  # 획득처 끝 단계(투자 답례·판매NPC …) — 출처가 장소면 그곳으로
            spot = next((p for p in map(place_of, s.get("links") or []) if p), None)
            if spot:
                raw.append(_goal_stop(spot, spot["name"], [_goal_step(s["name"], badge)]))
            else:
                here(_goal_step(s["name"], badge, s.get("links")))
        elif s["category"] == "recipe" and s["makes"]:
            r = load_produce_recipe(db, s["item_id"], cache)
            text = f"제작 — {s['name']} {s['makes']['amount'] or 1:,}회 ({s['makes']['name']} {s['makes']['amount'] or ''}개)"
            npc_places = [{"category": cities[n["place"]]["category"], "item_id": cities[n["place"]]["item_id"], "name": n["place"]}
                          for n in (r or {}).get("npcs") or [] if n["place"] in cities]
            if npc_places:
                # 직전 정류지(좌표 아는 곳)에서 가장 가까운 생산 NPC 도시
                last_xy = next((cities[x["place"]["name"]]["xy"] for x in reversed(raw)
                                if x["place"] and (cities.get(x["place"]["name"]) or {}).get("xy")), None)
                spot = min(npc_places, key=lambda p: sea_distance(last_xy, cities[p["name"]]["xy"])
                           if last_xy and cities[p["name"]]["xy"] else 10**9)
                raw.append(_goal_stop(spot, spot["name"], [_goal_step(text + " · 생산 NPC", badge)]))
            else:
                here(_goal_step(text + " · 레시피 책으로 어디서나", badge))
        elif s["category"] == "city":  # 할 일 계획에 담은 도시 — 그곳에 들러 적어 둔 할 일을 한다
            spot = place_of(s)
            todo_steps = [{**_goal_step(t["name"], badge), "todo": t["key"]} for t in s.get("todos") or []] \
                or [_goal_step(f"{s['name']} 방문", badge)]
            if spot:
                raw.append(_goal_stop(spot, spot["name"], todo_steps))
            else:
                for x in todo_steps:
                    here({**x, "text": f"{s['name']} — {x['text']}"} if x.get("todo") else x)
        else:
            ref = [{"category": s["category"], "item_id": s["item_id"], "name": s["name"]}] if s["category"] else None
            here(_goal_step(f"{s['kind']} {s['name']}{' — 목표' if s['key'] in goal_keys else ''}", badge, ref))

    # 같은 곳 연달아면 한 정류지로, 단계 번호는 처음부터
    merged: list[dict] = []
    for s in raw:
        prev = merged[-1] if merged else None
        if prev and _place_key(prev) and _place_key(prev) == _place_key(s) and prev.get("xy") == s.get("xy"):
            prev["steps"] = prev["steps"] + s["steps"]
        else:
            merged.append(dict(s))
    no = 0
    for s in merged:
        renumbered = []
        for x in s["steps"]:
            no += 1
            renumbered.append({**x, "no": no, "sub": None})  # 이어 붙인 번호라 공략의 '1-2.' 가지 번호는 뗀다
        s["steps"] = renumbered
    stops = attach_point_maps(db, attach_place_maps(db, resolve_quest_stops(db, merged)))
    for st in (x for s in stops for x in s["steps"]):  # 행동 꼬리표는 원래 문구로 붙인 뒤에(퀘스트 이름 속 '조사' 등이 꼬리표가 되지 않게)
        if st.get("quest_label") and st["text"] in ("퀘스트 수주", "퀘스트 보고"):
            st["text"] = f'"{st["quest_label"]}" {st["text"]}'
    return dict(
        stops=stops,
        step_count=no,
        route_map=build_quest_map(stops),
        purchases=list(purchases.values()),
        supply=supply,
        # 중간 재료용 레시피 책 중 목표 공략 단계에 없는 것(따로 구해야 함)
        extra_books=[b for b in books.values() if goal_guide.key_of("recipeBook", b["item_id"]) not in {s["key"] for s in steps}],
        start=start,
        start_options=sorted(n for n, c in cities.items() if c["category"] == "city" and c["xy"] and not c["via"]),
        produce_cart_url=url_for("produce_cart", items=",".join(str(e["recipe"]["item_id"]) for e in recipes),
                                 **{f"count_{e['recipe']['item_id']}": e["count"] for e in recipes}) if recipes else None,
        no_route_quests=[s for s in steps if s["category"] == "quest" and not s["missing"]
                         and s["item_id"] not in {g["quest"]["item_id"] for g in guides}],
    )


@app.route("/<category>/<int:item_id>/guide/route")
def goal_route_page(category, item_id):
    """목표 공략 한눈에 보기 — 재료 한 번에 구입 + 공략 순서대로 이은 동선·지도(plan-goal-route.md)."""
    picks = parse_goal_picks()
    data = goal_route_data(category, item_id, picks)
    if data is None:
        abort(404)
    db = get_db()
    response = make_response(render_template(
        "goal_route.html", **data, category=category, colors=QUEST_MARK_COLORS,
        category_label=get_category_label(db, category), group_title=get_group_title(db, category)))
    save_produce_ends(response, produce_ends())  # 출발 도시를 바꿨으면 생산 계획과 같이 저장
    return response


@app.route("/<category>/<int:item_id>/guide")
def goal_guide_page(category, item_id):
    """목표 공략 — 위에 요약(남은 단계·필요 스킬 최고 레벨·기타 조건·지금 할 수 있는 단계), 아래에 시작부터 목표까지 체크 목록.
    체크하면 그 단계의 선행도 모두 완료로 보고 요약을 남은 단계 기준으로 다시 그린다(static/goal_guide.js)."""
    data = goal_guide_data(category, item_id, parse_goal_picks())
    if data is None:
        abort(404)
    db = get_db()
    return render_template(
        "goal_guide.html",
        **data,
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
    )


@app.route("/quest/route")
def quest_combo():
    """퀘스트 통합 공략(plan-quest-combo.md) — 담은 퀘스트(items=id 쉼표, 최대 QUEST_COMBO_MAX개)의 공략 정류지를
    각 퀘스트 단계 순서는 지키면서 항로가 가장 짧게 끼워 넣은 동선과 지도. 담기 목록은 static/quest_cart.js."""
    data = quest_combo_data()
    if data is None:
        abort(404)
    return render_template("quest_combo.html", **data, colors=QUEST_MARK_COLORS)


def quest_combo_data() -> dict | None:
    """퀘스트 통합 공략 계산 — 화면(quest_combo)과 API가 같이 쓴다. 입력은 request.args. 정제 데이터가 없으면 None."""
    db = get_db()
    if not _refined_on(db, "quest", "quest_route", "field", "dungeon", "sea"):
        return None
    guides, seen = [], set()
    for part in request.args.get("items", "").split(","):
        qid = int(part) if part.strip().isdigit() else None
        guide = quest_guide(db, qid) if qid and qid not in seen and len(guides) < QUEST_COMBO_MAX else None
        if guide:
            seen.add(qid)
            guides.append(guide)
    # 보고 옵션 — return=1: 퀘스트마다 의뢰 장소로 돌아가 보고, report=도시: 그 도시에서 보고(돌아가기를 고르면 무시)
    back = request.args.get("return") == "1"
    coords = get_place_coords(db)
    report_options = sorted(n for n, c in coords.items() if c["category"] == "city" and c["xy"] and not c["via"])
    report = request.args.get("report", "").strip()
    report = report if not back and report in report_options else None
    seqs = [g["stops"] for g in guides]
    if back or report:
        target = None
        if report:
            c = coords[report]
            target = resolve_quest_stops(db, [{"place": {"category": "city", "item_id": c["item_id"], "name": report},
                                               "label": report, "xy": None, "steps": []}])[0]
        seqs = [with_report_stop(g, target) for g in guides]
    stops = attach_point_maps(db, attach_place_maps(db, merge_quest_stops(seqs, sea_distance, QUEST_STOP_PENALTY)))
    name_quest_steps(stops, lambda st: guides[st["quest"]]["quest"])
    return dict(
        guides=guides,
        back=back,
        report=report,
        report_options=report_options,
        combo_max=QUEST_COMBO_MAX,
        stops=stops,
        step_count=sum(len(s["steps"]) for s in stops),
        route_map=build_quest_map(stops),
    )


@app.route("/produce")
def produce_cart():
    """생산 담기 — 담은 레시피 여러 개를 레시피별 제작 횟수만큼 같이 생산하는 계획. items=레시피 id(쉼표, 담은 순서),
    count_<id>=제작 횟수. 나머지 입력은 단일 생산 페이지와 같고 조달·제외·보유량은 레시피끼리 공유한다(보유량은
    담은 순서대로 한 번만 차감). 구매 목록·생산(같은 중간재는 합산)을 합쳐 동선을 한 번 짠다. 창고 슬롯은 적재 확인만."""
    ends = produce_ends()
    response = make_response(render_template("produce_cart.html", **produce_cart_data(ends)))
    save_produce_ends(response, ends)
    return response


def produce_cart_data(ends: dict) -> dict:
    """생산 담기 계산 — 화면(produce_cart)과 API가 같이 쓴다. 입력은 request.args, 출발/도착은 ends."""
    db = get_db()
    cache: dict = {}
    entries, seen = [], set()
    for part in request.args.get("items", "").split(","):
        rid = parse_produce_id(part)
        recipe = load_produce_recipe(db, rid, cache) if rid and rid not in seen else None
        if recipe:
            seen.add(rid)
            entries.append({"recipe": recipe, "count": max(1, request.args.get(f"count_{rid}", 1, type=int))})
    choices, skip, given, slot_caps = parse_produce_args()
    have = {"given": given, "left": dict(given), "shown": set()}
    purchases, productions, books = {}, {}, {}
    for e in entries:
        r = e["recipe"]
        e["tree"] = build_produce_tree(db, r["item_id"], e["count"], choices, skip, have, cache)
        collect_purchases(e["tree"], purchases)
        key, entry = top_production(r, 0, e["tree"])
        top = productions.setdefault(key, entry)
        top["crafts"] += e["count"]
        top["deps"] |= entry["deps"]
        collect_productions(e["tree"], productions)
        if r["book"] and not r["npcs"]:
            books.setdefault(r["book"]["item_id"], r["book"])
        collect_recipe_books(e["tree"], books)
    sophia = sophia_total(productions)
    productions = route_productions(productions)
    cities = get_place_coords(db)
    stop_penalty = get_produce_stop_penalty(db)
    goods = storage_goods(purchases)
    caps = [cap for cap in slot_caps if cap is not None]
    # 교역품이 창고를 넘을 때만 중간 제작을 계산에 넣는다. 다 들어가면 기존 동선 그대로다.
    cargo = ({"steps": collect_craft_steps(entries), "caps": caps}
             if caps and sum(p["total"] for p in goods) > sum(caps) else None)
    route = plan_route(purchases, cities, ends["start"], productions, ends["end"], stop_penalty, parse_route_pins(), cargo)
    storage = {"goods": goods, "total": sum(p["total"] for p in goods), "cap_sum": sum(caps),
               "unknown": any(is_storage_material(p) and p["total"] is None for p in purchases.values())} if caps else None
    return dict(
        entries=entries,
        sophia=sophia,
        cart=[f"{e['recipe']['item_id']}:{e['count']}" for e in entries],
        purchases=list(purchases.values()),
        route=route,
        stop_penalty=stop_penalty,
        books=list(books.values()),
        start_options=sorted(n for n, c in cities.items() if c["category"] == "city" and c["xy"] and not c["via"]),
        start=ends["start"],
        end=ends["end"],
        hidden_have={k: v for k, v in given.items() if k not in have["shown"]},
        slot_caps=slot_caps,
        has_storage_goods=bool(caps) or bool(goods),
        storage=storage,
    )


def parse_produce_args() -> tuple[dict, set, dict, list]:
    """생산 페이지 공통 입력 — 재료별 조달 방법(src_<key>), 제외할 재료(skip), 보유량(have_<key>), 창고 슬롯(slot1~4)."""
    choices = {k[4:]: v for k, v in request.args.items() if k.startswith("src_")}
    skip = set(request.args.getlist("skip"))
    given = {}
    for k, v in request.args.items():
        if k.startswith("have_") and v.strip().isdigit() and int(v) > 0:
            given[k[5:]] = int(v)
    slot_caps = []
    for i in range(1, 5):
        v = (request.args.get(f"slot{i}") or "").strip()
        slot_caps.append(int(v) if v.isdigit() else None)
    return choices, skip, given, slot_caps


def parse_route_pins() -> dict:
    """사용자가 고른 구입 도시(buy_at_<구매 키>), NPC 생산 도시(make_at_<레시피 id>), 구입처 없는 재료를 싣는
    도시(join_at_<구매 키>). 빈 값 = 자동(싣는 도시는 동선에 넣지 않음)."""
    pins = {"buy": {}, "make": {}, "join": {}}
    for k, v in request.args.items():
        if k.startswith("buy_at_") and v:
            pins["buy"][k[7:]] = v
        elif k.startswith("join_at_") and v:
            pins["join"][k[8:]] = v
        elif k.startswith("make_at_") and k[8:].isdigit() and v:
            pins["make"][int(k[8:])] = v
    return pins


def produce_ends() -> dict:
    """출발/도착 도시는 쿼리에 있으면 그 값을 쓰고 저장(빈 값 = 자동/없음이면 삭제),
    없으면 지난번에 저장한 값을 쓴다 — 다른 레시피 생산 페이지·생산 담기에서도 이어서 쓰도록.
    로그인 사용자는 계정(user_settings)에, 비로그인은 쿠키에 저장한다. 로그인 사용자도 계정에
    값이 없으면 쿠키를 읽어서, 로그인 전에 고른 도시가 그대로 이어진다."""
    ends = {}
    for param in ("start", "end"):
        arg = request.args.get(param)
        if arg is None:
            mine = get_user_setting(f"produce_{param}")
            arg = mine if mine is not None else unquote(request.cookies.get(f"produce_{param}", ""))
        ends[param] = arg or None
    return ends


def save_produce_ends(response, ends: dict) -> None:
    if g.get("snapshot"):  # 저장 목록용으로 다시 그릴 때는 사용자의 현재 출발/도착지를 건드리지 않는다
        return
    for param in ("start", "end"):
        if param not in request.args:
            continue
        if current_user() is not None:
            # 빈 값(자동)도 ""로 남겨야 다음 요청에서 예전 쿠키 값으로 되살아나지 않는다
            set_user_setting(f"produce_{param}", ends[param] or "")
        elif ends[param]:
            response.set_cookie(f"produce_{param}", quote(ends[param]), max_age=365 * 24 * 3600, samesite="Lax")
        else:
            response.delete_cookie(f"produce_{param}")


def _require_admin_token() -> None:
    if not _has_admin_token():
        abort(403)


@app.route("/api/sell-prices/meta", methods=["GET"])
def sell_prices_meta():
    """sell_price_app의 항구 선택 필드·품목 매칭 목록. `Authorization: Bearer <ADMIN_TOKEN>` 필요."""
    _require_admin_token()
    db = get_db()
    cities = db.execute(
        'SELECT c.item_id, c.name, c."문화권" AS culture_id, cu.name AS culture FROM refined.city c '
        "LEFT JOIN items_core cu ON cu.category = 'culture' AND cu.item_id = c.\"문화권\" ORDER BY c.name"
    ).fetchall()
    goods = db.execute("SELECT item_id, name FROM items_core WHERE category = 'tradeGoods' ORDER BY name").fetchall()
    return {"cities": cities, "goods": goods}, 200


def _sell_price_rows(db, where: str, params: tuple):
    return db.execute(
        "SELECT p.city_id, c.name AS city, p.culture_id, cu.name AS culture, p.goods_id, g.name AS goods, "
        "p.base_price, p.observed_price, p.observed_percent, p.updated_by, p.updated_at "
        "FROM trade_sell_prices p "
        "LEFT JOIN items_core c ON c.category = 'city' AND c.item_id = p.city_id "
        "LEFT JOIN items_core cu ON cu.category = 'culture' AND cu.item_id = p.culture_id "
        "LEFT JOIN items_core g ON g.category = 'tradeGoods' AND g.item_id = p.goods_id "
        f"WHERE {where} ORDER BY c.name, g.name", params
    ).fetchall()


@app.route("/api/sell-prices", methods=["GET", "POST"])
def sell_prices_api():
    """교역품 100% 매각 단가 조회(GET ?city_id= 또는 ?culture_id=)와 저장(POST).
    POST 본문: {"city_id": n, "entries": [{"goods_id": n, "price": 722, "percent": 74}], "by": "앱 이름(선택)"}
    100% 단가 = round(price × 100 / percent), 문화권은 refined.city에서 채운다. `Authorization: Bearer <ADMIN_TOKEN>` 필요."""
    _require_admin_token()
    db = get_db()
    if request.method == "GET":
        for key, col in (("city_id", "p.city_id"), ("culture_id", "p.culture_id")):
            if request.args.get(key, "").isdigit():
                return {"prices": _sell_price_rows(db, f"{col} = %s", (int(request.args[key]),))}, 200
        return {"prices": _sell_price_rows(db, "TRUE", ())}, 200

    body = request.get_json(silent=True) or {}
    city_id, entries = body.get("city_id"), body.get("entries")
    if not isinstance(city_id, int) or not isinstance(entries, list) or not entries:
        return {"error": "city_id(정수)와 entries(목록)가 필요합니다"}, 400
    city = db.execute('SELECT "문화권" AS culture_id FROM refined.city WHERE item_id = %s', (city_id,)).fetchone()
    if city is None:
        return {"error": f"없는 항구: {city_id}"}, 400
    rows = []
    for e in entries:
        goods_id, price, percent = (e.get(k) if isinstance(e, dict) else None for k in ("goods_id", "price", "percent"))
        if not all(isinstance(v, int) and v > 0 for v in (goods_id, price, percent)):
            return {"error": f"goods_id·price·percent는 양의 정수여야 합니다: {e}"}, 400
        rows.append((goods_id, price, percent, round(price * 100 / percent)))
    goods_ids = [r[0] for r in rows]
    known = {r["item_id"] for r in db.execute(
        "SELECT item_id FROM items_core WHERE category = 'tradeGoods' AND item_id = ANY(%s)", (goods_ids,))}
    if missing := sorted(set(goods_ids) - known):
        return {"error": f"없는 교역품: {missing}"}, 400
    by = str(body.get("by") or "api")[:100]
    for goods_id, price, percent, base in rows:
        db.execute(
            "INSERT INTO trade_sell_prices (city_id, culture_id, goods_id, base_price, observed_price, observed_percent, updated_by) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (city_id, goods_id) DO UPDATE SET "
            "culture_id = EXCLUDED.culture_id, base_price = EXCLUDED.base_price, observed_price = EXCLUDED.observed_price, "
            "observed_percent = EXCLUDED.observed_percent, updated_by = EXCLUDED.updated_by, updated_at = now()",
            (city_id, city["culture_id"], goods_id, base, price, percent, by),
        )
    db.commit()
    return {"saved": _sell_price_rows(db, "p.city_id = %s AND p.goods_id = ANY(%s)", (city_id, goods_ids))}, 200


@app.route("/sell-prices")
def sell_prices_page():
    """sell_price_app으로 저장한 교역품 100% 매각 단가 표. 항구·문화권·교역품 이름으로 거른다(허용 계정 전용, 게이트)."""
    db = get_db()
    city_id, culture_id = request.args.get("city", ""), request.args.get("culture", "")
    goods = request.args.get("goods", "").strip()
    where, params = ["TRUE"], []
    if city_id.isdigit():
        where.append("p.city_id = %s")
        params.append(int(city_id))
    if culture_id.isdigit():
        where.append("p.culture_id = %s")
        params.append(int(culture_id))
    if goods:
        where.append("replace(g.name, ' ', '') LIKE %s")
        params.append("%" + goods.replace(" ", "").replace("%", r"\%").replace("_", r"\_") + "%")
    rows = _sell_price_rows(db, " AND ".join(where), tuple(params))
    # 거르기 선택지는 저장된 데이터에 있는 항구·문화권만
    cities = db.execute(
        "SELECT DISTINCT p.city_id AS id, c.name FROM trade_sell_prices p "
        "JOIN items_core c ON c.category = 'city' AND c.item_id = p.city_id ORDER BY c.name").fetchall()
    cultures = db.execute(
        "SELECT DISTINCT p.culture_id AS id, cu.name FROM trade_sell_prices p "
        "JOIN items_core cu ON cu.category = 'culture' AND cu.item_id = p.culture_id ORDER BY cu.name").fetchall()
    total = db.execute("SELECT COUNT(*) AS n FROM trade_sell_prices").fetchone()["n"]
    return render_template("sell_prices.html", rows=rows, cities=cities, cultures=cultures, total=total,
                           city_id=city_id, culture_id=culture_id, goods=goods)


def _read_json(name: str):
    return json.loads((Path(__file__).parent / name).read_text(encoding="utf-8"))


@app.route("/exp-calc")
def exp_calc():
    """레벨업 계산 — 퀘스트·전투보고 경험치로 오르는 레벨과 보고 시점(plan-exp-calc.md)."""
    levels, reports = _read_json("exp_table.json"), _read_json("battle_reports.json")
    bonus = _read_json("exp_bonus.json")
    return render_template(
        "exp_calc.html", bonus=bonus, reports=reports,
        labels={"이벤트": {k: f"{k}({v}배)" for k, v in bonus["이벤트"].items() if v > 1},
                "펜던트": {k: f"{k}({round((v - 1) * 100)}%)" for k, v in bonus["펜던트"].items() if v > 1},
                "세계 타롯": {k: f"{k}({round(v * 100)}%)" for k, v in bonus["세계 타롯"].items() if v > 0}},
        table={kind: [row[kind] for row in levels.values()] for kind in ("캐릭터", "부관")},
        seas={r["해역"]: r["경험치"]["1척당"] for r in reports})


def _wiki_cors(resp):
    """Wiki.js 페이지(WIKIJS_PUBLIC_URL)에 주입된 static/wiki_refine.js만 호출할 수 있게 한다."""
    parts = urlsplit(WIKIJS_PUBLIC_URL)
    resp.headers["Access-Control-Allow-Origin"] = f"{parts.scheme}://{parts.netloc}"
    resp.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
    resp.headers["Vary"] = "Origin"
    return resp


@app.route("/wiki/refine", methods=["POST", "OPTIONS"])
def wiki_refine_route():
    """Wiki.js 보기 페이지의 "AI 다듬기" 버튼(static/wiki_refine.js)이 호출한다. 문서
    Markdown을 DeepSeek으로 다듬고 본문에 나온 DHO 항목에 위키 링크를 걸어서 돌려준다.
    저장은 하지 않는다 — 브라우저가 사용자 확인 후 사용자 JWT로 Wiki.js에 직접 저장.
    `Authorization: Bearer <Wiki.js JWT>` 필요(편집 그룹 사용자만, API 비용 보호)."""
    if request.method == "OPTIONS":
        return _wiki_cors(make_response("", 204))
    if not DEEPSEEK_API_KEY:
        return _wiki_cors(make_response({"error": "서버에 DEEPSEEK_API_KEY가 설정되지 않았어요."}, 503))
    if not wiki_refine.is_wiki_editor(WIKIJS_URL, request.headers.get("Authorization", ""), WIKI_EDITOR_GROUPS):
        return _wiki_cors(make_response({"error": "위키 편집 그룹 사용자만 쓸 수 있어요."}, 401))
    payload = request.get_json(silent=True) or {}
    items = get_db().execute(
        "SELECT c.category, c.item_id, COALESCE(c.name, c.title) AS name, "
        "COALESCE(l.label_ko, c.category) AS label "
        "FROM items_core c LEFT JOIN category_localization l ON l.slug = c.category"
    ).fetchall()
    result: dict = {}

    def work():
        try:
            result.update(wiki_refine.refine(
                payload.get("content") or "", payload.get("path") or "", items,
                DEEPSEEK_API_BASE_URL, DEEPSEEK_API_KEY, DEEPSEEK_MODEL,
            ))
        except wiki_refine.RefineError as e:
            result["error"] = str(e)
        except Exception:
            app.logger.exception("wiki refine 실패")
            result["error"] = "AI 다듬기 중 서버 오류가 났어요."

    # 실서비스는 Cloudflare(응답 시작까지 100초 제한, 무료 플랜은 변경 불가) → nginx(기본 60초)
    # 뒤에 있는데, DeepSeek 응답이 실측 70초 가까이 걸려서 끊길 수 있음 — 응답을 바로 시작하고
    # 10초마다 공백을 보내 연결을 유지한 뒤 마지막에 JSON을 보낸다(앞 공백은 JSON 파싱 시 무시됨).
    # 그래서 오류도 상태 코드 대신 200 + {"error"}로 돌려준다.
    def stream():
        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        yield " "  # 응답 헤더를 즉시 내보내도록 첫 바이트를 바로 보냄
        while True:
            worker.join(10)
            if not worker.is_alive():
                break
            yield " "
        yield json.dumps(result, ensure_ascii=False)

    resp = app.response_class(stream(), mimetype="application/json")
    resp.headers["X-Accel-Buffering"] = "no"  # nginx가 버퍼링하지 않고 공백을 바로 흘려보내게
    return _wiki_cors(resp)


@app.route("/<category>/new", methods=["GET", "POST"])
@allowed_required
def item_new(category):
    request.max_form_memory_size = PASTE_MAX_BYTES
    db = get_db()
    if not db.execute("SELECT 1 FROM items_core WHERE category = %s LIMIT 1", (category,)).fetchone():
        abort(404)

    # 카테고리마다 정해진 정제 칸으로 입력받는다(plan-new-item-form.md). 자유 형식(원본 속성·표)은 ?raw=1
    refined_meta = None if request.args.get("raw") == "1" else refined_category(db, category)
    if refined_meta:
        return refined_item_new(db, category, refined_meta)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            abort(400)
        title = request.form.get("title", "").strip() or name
        description = request.form.get("description", "").strip() or None
        attrs = _parse_attrs_form(request.form)
        tables = _parse_tables_form(request.form)

        wdb = get_write_db()
        try:
            item_id = next_item_id(wdb, category)
            _save_item(wdb, category, item_id, name, title, description, attrs, tables)
        finally:
            wdb.close()
        run_pipeline_async(category)
        return redirect(url_for("item_detail", category=category, item_id=item_id))

    return render_template(
        "item_form.html",
        mode="new",
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
        item=None,
        attrs=[],
        tables=[],
    )


# ---------------------------------------------------------------------------
# 정제 데이터 수정 — 고친 칸은 refined.overrides에 저장(재적재해도 남음)하고 정제 행을 바로 고친다.
# 고치지 않은 칸은 크롤링 원본이 바뀌면 재적재로 따라간다(plan-refined-source.md, 선택지 나).
# ---------------------------------------------------------------------------
SAMPLE_VALUES = 2000  # jsonb 칸 종류(표 칸 구성 등)를 정할 때 보는 같은 카테고리 값 수


def refined_field_specs(db: psycopg.Connection, category: str, fields: list[dict], extra: dict | None = None) -> dict[str, dict]:
    """칸 이름 → 수정 화면 종류(refined_edit.field_kind). jsonb 칸은 같은 카테고리 실제 값으로 정한다.
    extra: 아직 저장하지 않은 값(붙여넣은 HTML에서 읽은 칸) — 기존 값에 없던 표 칸도 화면에 나오게 같이 본다."""
    specs = {}
    for f in fields:
        samples = []
        if f["column_type"] == "jsonb":
            col = pgsql.Identifier(f["name"])
            samples = [r["v"] for r in db.execute(pgsql.SQL("SELECT {} AS v FROM {} WHERE {} IS NOT NULL LIMIT {}").format(
                col, pgsql.Identifier("refined", category), col, pgsql.Literal(SAMPLE_VALUES)))]
            if (extra or {}).get(f["name"]) is not None:
                samples.append(extra[f["name"]])
        specs[f["name"]] = refined_edit.field_kind(f, samples)
    return specs


def refined_resolver(db: psycopg.Connection):
    """수정 화면의 이름 → 참조. '이름#123'은 번호로, 아니면 지금 값의 참조(원본 링크 글자) → 항목 이름 순으로 찾는다."""
    def resolve(text: str, cats: list[str], known: list[dict]) -> dict:
        m = re.fullmatch(r"(.*?)#(\d+)", text)
        cat_filter = " AND category = ANY(%s)" if cats else ""
        cat_args = [cats] if cats else []
        if m:
            rows = db.execute("SELECT category, item_id, COALESCE(name, title) AS name FROM items_core WHERE item_id = %s"
                              + cat_filter, [int(m.group(2)), *cat_args]).fetchall()
        else:
            for r in known:
                if r.get("name") == text:
                    return r
            rows = db.execute("SELECT category, item_id, COALESCE(name, title) AS name FROM items_core "
                              "WHERE (name = %s OR title = %s)" + cat_filter, [text, text, *cat_args]).fetchall()
        if len(rows) == 1:
            return {"category": rows[0]["category"], "item_id": rows[0]["item_id"], "name": rows[0]["name"]}
        if not rows:
            raise refined_edit.NotFoundError(f"'{text}' 항목을 찾을 수 없음")
        raise refined_edit.EditError(f"같은 이름이 여러 개 — 번호로 지정: "
                                     + ", ".join(f"{r['name']}#{r['item_id']}" for r in rows[:6]))
    return resolve


def refresh_quest_route(wdb: psycopg.Connection, item_id: int) -> None:
    """수정 화면에서 퀘스트 공략을 고치면 그 퀘스트 동선만 다시 만든다(plan-quest-route-images.md).
    정제 적재(build_refined_adventure.write_quest_routes)와 같은 규칙 — 글·장소 모두 정제 데이터(plan-quest-route-refined.md)."""
    cur = wdb.cursor(row_factory=dict_row)
    quest = cur.execute('SELECT "공략", "의뢰 장소" FROM refined.quest WHERE item_id = %s', (item_id,)).fetchone()
    cities = [c for c in (quest["의뢰 장소"] or []) if c.get("category") == "city"] if quest else []
    stops = parse_quest_route(quest["공략"], quest_place_index(wdb), cities) if quest else None
    cur.execute("DELETE FROM refined.quest_route WHERE item_id = %s", (item_id,))
    if stops:
        cur.execute("INSERT INTO refined.quest_route (item_id, stops) VALUES (%s, %s)", (item_id, Jsonb(stops)))


PASTE_MAX_BYTES = 5_000_000  # 붙여넣는 HTML 크기 한도(Flask 기본 500KB로는 큰 화면을 못 받는다)


def all_item_names(db: psycopg.Connection) -> dict[tuple[str, int], str]:
    return {(r["category"], r["item_id"]): r["name"]
            for r in db.execute("SELECT category, item_id, COALESCE(name, title) AS name FROM items_core")}


def load_raw(db: psycopg.Connection, category: str, item_id: int) -> dict:
    """항목의 원본 속성·표 — ssjoy_html.parse 결과와 같은 모양."""
    attrs = db.execute("SELECT label, text, links_json, images_json, position FROM raw_attrs "
                       "WHERE category = %s AND item_id = %s ORDER BY position, insert_seq", (category, item_id))
    tables = db.execute("SELECT label, headers_json, rows_json, position FROM raw_tables "
                        "WHERE category = %s AND item_id = %s ORDER BY position, insert_seq", (category, item_id))
    return {"attrs": [{"label": r["label"], "text": r["text"] or "", "links": json.loads(r["links_json"] or "[]"),
                       "images": json.loads(r["images_json"] or "[]"), "position": r["position"]} for r in attrs],
            "tables": [{"label": r["label"], "headers": json.loads(r["headers_json"]), "rows": json.loads(r["rows_json"]),
                        "position": r["position"]} for r in tables]}


def read_paste(db: psycopg.Connection, category: str, names: dict, errors: dict) -> dict | None:
    """등록·수정 화면에 붙여넣은 HTML(paste_html)을 읽는다. 없으면 None, 못 쓰는 내용이면 errors["paste"]에 이유를 넣고 None."""
    html = request.form.get("paste_html", "")
    if not html.strip():
        if "fill" in request.form:
            errors["paste"] = "HTML을 붙여넣어 주세요."
        return None
    try:
        pasted = ssjoy_html.parse(html, names)
    except ssjoy_html.PasteError as e:
        errors["paste"] = str(e)
        return None
    slug = pasted["category"]
    if not slug:  # 로그인하지 않은 화면에는 카테고리가 이름으로만 있다('해상 NPC' = 해상NPC)
        row = db.execute("SELECT slug FROM category_localization WHERE replace(label_ko, ' ', '') = %s",
                         (pasted["kind"].replace(" ", ""),)).fetchone()
        slug = row["slug"] if row else category
    if slug != category:
        errors["paste"] = (f"붙여넣은 내용은 '{pasted['kind']}' 항목입니다. 지금 화면은 "
                           f"'{get_category_label(db, category)}'입니다.")
        return None
    if category == "city":  # 도시 분류('에스파니아 영지')에서 국가를 찾는 표
        ssjoy_html.draft_world_schema.NATIONS.update({n: i for (c, i), n in names.items() if c == "nation"})
    links = [l for x in pasted["attrs"] for l in x["links"]]
    links += [l for t in pasted["tables"] for row in t["rows"] for cell in row for l in cell["links"]]
    pasted["missing"] = sorted({f"{l['text']}#{l['item_id']}" for l in links if (l["category"], l["item_id"]) not in names})
    return pasted


def paste_difficulty(category: str, pasted: dict) -> int | None:
    """퀘스트 난이도 — 정제 규칙은 다른 페이지의 참조에서 읽지만, 붙여넣은 화면에는 별 개수로 나온다."""
    if category != "quest":
        return None
    return next((int(a["text"]) for a in pasted["attrs"] if a["label"] == "난이도" and a["text"].isdigit()), None)


def refined_item_edit(db: psycopg.Connection, item: dict, meta: dict):
    category, item_id = item["category"], item["item_id"]
    table = pgsql.Identifier("refined", category)
    rec = db.execute(pgsql.SQL("SELECT * FROM {} WHERE item_id = %s").format(table), (item_id,)).fetchone()
    if rec is None:
        abort(409, "정제 데이터에 아직 없는 항목입니다(정제 적재 이후 추가됨). 원본 수정(?raw=1) 후 재적재를 기다려 주세요.")
    names = all_item_names(db)
    errors: dict = {}
    pasted = read_paste(db, category, names, errors)
    if pasted and pasted["item_id"] not in (None, item_id):
        errors["paste"] = f"붙여넣은 내용은 다른 항목입니다: {pasted['title']}#{pasted['item_id']}"
        pasted = None
    filling = "fill" in request.form  # 붙여넣은 값으로 칸만 채우고 저장은 하지 않는다
    # base: 사용자가 따로 고치지 않으면 재적재 뒤 정제 데이터가 가질 값. 붙여넣은 HTML이 원본을 바꾸면 그 값, 아니면 지금 값
    base, unread = {f["name"]: rec[f["name"]] for f in meta["fields"]}, {}
    raw, changed_tables = None, []
    if pasted:
        old_raw = load_raw(db, category, item_id)
        raw = ssjoy_html.merge(old_raw, pasted)
        changed_tables = ssjoy_html.changed_tables(old_raw, raw)
        old_values, old_unread = ssjoy_html.refine(category, item_id, item["name"], old_raw)
        new_values, new_unread = ssjoy_html.refine(category, item_id, item["name"], raw)
        unread = {k: v for k, v in new_unread.items() if k not in old_unread}
        for f in meta["fields"]:
            k = f["name"]
            if k in new_values and refined_edit.canonical(new_values[k]) != refined_edit.canonical(old_values.get(k)):
                base[k] = new_values[k]
    specs = refined_field_specs(db, category, meta["fields"], base)
    dups = refined_edit.name_counts((k[0], v) for k, v in names.items())  # 이름이 겹치면 '이름#번호'로
    overridden = {r["field"] for r in db.execute(
        "SELECT field FROM refined.overrides o WHERE category = %s AND item_id = %s "
        # 직접 등록한 항목은 되돌릴 원본이 없어 '수정됨'과 되돌리기를 보이지 않는다
        "AND (EXISTS (SELECT 1 FROM raw_attrs r WHERE r.category = o.category AND r.item_id = o.item_id) "
        "OR EXISTS (SELECT 1 FROM raw_tables r WHERE r.category = o.category AND r.item_id = o.item_id))", (category, item_id))}
    gathers = db.execute(
        'SELECT "순서", "출처", "상세", "채집 구분" FROM refined.item_acquisitions '
        "WHERE category = %s AND item_id = %s AND \"종류\" = '채집/조달' ORDER BY \"순서\"", (category, item_id),
    ).fetchall() if _refined_table_exists(db, "item_acquisitions") else []

    fields, kept = [], []
    for n, f in enumerate(meta["fields"]):
        spec = specs[f["name"]]
        changed = refined_edit.canonical(base[f["name"]], spec) != refined_edit.canonical(rec[f["name"]], spec)
        if changed and f["name"] in overridden:  # 직접 고친 칸은 붙여넣은 값으로 바꾸지 않는다
            kept.append(f"{f['name']}({refined_edit.encode(base[f['name']], spec, names, dups=dups) or '빈 값'})")
            base[f["name"]], changed = rec[f["name"]], False
        base_text = refined_edit.encode(base[f["name"]], spec, names, dups=dups)
        text = base_text
        if pasted and f["name"] == "난이도" and not text:
            text = str(paste_difficulty(category, pasted) or "")
        if request.method == "POST" and not filling:
            # 브라우저는 여러 줄 입력칸 줄바꿈을 CRLF로 보낸다 — 그대로 비교하면 손대지 않은 칸도 바뀐 값으로 저장됨
            text = request.form.get(f"f{n}", "").replace("\r\n", "\n")
        fields.append({"n": n, "name": f["name"], "rule": f["rule"], "source": f["source"], "kind": spec["kind"],
                       "text": text, "base_text": base_text, "overridden": f["name"] in overridden, "changed": changed,
                       "columns": [s or k for k, s in spec.get("cols", [])]})

    if request.method == "POST" and not filling:
        resolve = refined_resolver(db)
        changes, reverts, overrides = {}, [], []
        for fld, f in zip(fields, meta["fields"]):
            spec = specs[f["name"]]
            if request.form.get(f"revert{fld['n']}"):
                reverts.append(f["name"])
                continue
            try:
                # 손대지 않은 칸은 글자를 다시 해석하지 않는다 — 우리 DB에 없는 항목을 가리키는 참조도 번호 그대로 남게
                value = (base[f["name"]] if fld["text"] == fld["base_text"]
                         else refined_edit.decode(fld["text"], spec, resolve, base[f["name"]]))
            except refined_edit.EditError as e:
                errors[fld["n"]] = str(e)
                continue
            same_as_base = refined_edit.canonical(value, spec) == refined_edit.canonical(base[f["name"]], spec)
            if refined_edit.canonical(value, spec) != refined_edit.canonical(rec[f["name"]], spec):
                changes[f["name"]] = (value, f["column_type"])
            if not same_as_base or (f["name"] in unread and value not in (None, False)):
                overrides.append((f["name"], value))
        name = request.form.get("name", "").strip()
        if not name:
            errors["name"] = "이름은 비울 수 없습니다"
        if not errors:
            user = current_user()
            wdb = get_write_db()
            try:
                with wdb.transaction():
                    title = request.form.get("title", "").strip() or name
                    description = request.form.get("description", "").replace("\r\n", "\n").strip() or None
                    if (name, title, description) != (item["name"], item["title"], item["description"]):
                        wdb.execute("UPDATE items_core SET name = %s, title = %s, description = %s "
                                    "WHERE category = %s AND item_id = %s", (name, title, description, category, item_id))
                        wdb.execute(pgsql.SQL("UPDATE {} SET name = %s WHERE item_id = %s").format(table), (name, item_id))
                    if pasted:
                        _write_raw(wdb, category, item_id, raw["attrs"], raw["tables"])
                    for fname, value in overrides:
                        wdb.execute(
                            "INSERT INTO refined.overrides (category, item_id, field, value, updated_by) VALUES (%s, %s, %s, %s, %s) "
                            "ON CONFLICT (category, item_id, field) DO UPDATE SET value = EXCLUDED.value, "
                            "updated_by = EXCLUDED.updated_by, updated_at = now()",
                            (category, item_id, fname, Jsonb(value), user["email"] if user else None))
                    for fname, (value, ctype) in changes.items():
                        wdb.execute(pgsql.SQL("UPDATE {} SET {} = %s WHERE item_id = %s").format(
                            table, refined_db.param_ident(fname)), (refined_db.to_db(value, ctype), item_id))
                    if category == "quest" and "공략" in changes and _refined_table_exists(db, "quest_route"):
                        refresh_quest_route(wdb, item_id)  # 공략 팝업 동선에 수정본(이미지 포함) 반영
                    for fname in reverts:
                        wdb.execute("DELETE FROM refined.overrides WHERE category = %s AND item_id = %s AND field = %s",
                                    (category, item_id, fname))
                    gather_changed = False
                    for g_row in gathers:
                        choice = request.form.get(f"gather{g_row['순서']}", "") or None
                        if choice != g_row["채집 구분"]:
                            gather_changed = True
                            wdb.execute('UPDATE refined.item_acquisitions SET "채집 구분" = %s '
                                        'WHERE category = %s AND item_id = %s AND "순서" = %s',
                                        (choice, category, item_id, g_row["순서"]))
                    renamed = (name, title, description) != (item["name"], item["title"], item["description"])
                    if pasted or changes or reverts or gather_changed or renamed:  # 최근 수정순 목록에 쓰는 시각
                        wdb.execute("UPDATE items_core SET updated_at = now() WHERE category = %s AND item_id = %s",
                                    (category, item_id))
                    if pasted or changes or renamed:
                        wdb.row_factory = dict_row
                        refined_index.refresh_item(wdb, category, item_id)  # 검색 글자·이 항목이 건 역링크
            finally:
                wdb.close()
            if pasted:
                run_pipeline_async(category)  # 원본이 바뀌었으니 획득처·관계·위키까지 다시 만든다
            elif reverts:
                # 되돌린 칸은 원본에서 만든 값으로 돌아가야 하므로 정제 데이터를 다시 만든다(백그라운드, 약 30초)
                run_pipeline_async(category, full=False)
            return redirect(url_for("item_detail", category=category, item_id=item_id))

    form_description = item["description"] or ""
    if filling:
        # 이미지를 넣어 둔 설명은 붙여넣은 글자로 바꾸지 않는다
        if pasted and pasted["description"] and "](" not in form_description:
            form_description = pasted["description"]
    elif request.method == "POST":
        form_description = request.form.get("description", form_description)
    return render_template(
        "refined_form.html",
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
        item=item,
        form_name=item["name"] if filling else request.form.get("name", item["name"]),
        form_title=item["title"] if filling else request.form.get("title", item["title"]),
        form_description=form_description,
        pasted=pasted,
        unread=unread,
        kept=kept,
        changed_tables=changed_tables,
        from_new=filling and "item_id" in request.form,  # 새 항목 화면에서 이미 있는 항목이라 넘어왔다
        fields=fields,
        errors=errors,
        image_url=url_for("item_comment_image", category=category, item_id=item_id),  # 붙여넣은 이미지 업로드
        gathers=[{**g_row, "출처": refined_json(g_row["출처"]), "상세": refined_json(g_row["상세"])} for g_row in gathers],
    )


ENUM_OPTIONS = 100  # 등록 화면에서 분류 칸에 골라 쓰라고 보여줄 기존 값 수
CELL_HINTS = {"int": "숫자", "bool": "예/아니오", "ref": "항목 이름", "refs": "이름 / 이름", "lines": "값 / 값",
              "eras": "15세기 4·5기", "dict": "키 값, 키 값"}


def refined_item_new(db: psycopg.Connection, category: str, meta: dict):
    """새 항목 등록 — 수정 화면(refined_item_edit)과 같은 정제 칸으로 입력받는다. 원본 속성·표가 없으므로 채운 칸을 모두
    refined.overrides에 남겨 재적재 뒤에도 유지한다. 게임 ID를 비우면 자동 번호(next_item_id).
    HTML을 붙여넣어 채웠으면 그 원본도 저장하고, 원본에서 나오는 값과 다른 칸만 refined.overrides에 남긴다."""
    table = pgsql.Identifier("refined", category)
    form = {k: request.form.get(k, "").replace("\r\n", "\n").strip() for k in ("item_id", "name", "title", "description")}
    fields, errors = [], {}
    names = all_item_names(db) if request.form.get("paste_html") else {}
    pasted = read_paste(db, category, names, errors)
    filling = "fill" in request.form  # 붙여넣은 값으로 칸만 채우고 저장은 하지 않는다
    if pasted and filling:
        form = {"item_id": str(pasted["item_id"] or form["item_id"]), "name": pasted["title"], "title": "",
                "description": pasted["description"]}
        if form["item_id"].isdigit() and (category, int(form["item_id"])) in names:
            # 이미 있는 항목 — 붙여넣은 내용을 들고 수정 화면으로
            return redirect(url_for("item_edit", category=category, item_id=int(form["item_id"])), code=307)
    base, unread = {}, {}
    if pasted:
        ref_id = int(form["item_id"]) if re.fullmatch(r"[0-9]{1,9}", form["item_id"]) else None
        base, unread = ssjoy_html.refine(category, ref_id, form["name"], pasted)
    specs = refined_field_specs(db, category, meta["fields"], base)
    dups = refined_edit.name_counts((k[0], v) for k, v in names.items())
    for n, f in enumerate(meta["fields"]):
        spec = specs[f["name"]]
        options = []
        if f["type"] == "enum":
            col = pgsql.Identifier(f["name"])
            options = [r["v"] for r in db.execute(pgsql.SQL(
                "SELECT {} AS v FROM {} WHERE {} IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT {}").format(
                    col, table, col, pgsql.Literal(ENUM_OPTIONS)))]
        cols = spec.get("cols", [])
        base_text = refined_edit.encode(base.get(f["name"]), spec, names, dups=dups)
        text = request.form.get(f"f{n}", "").replace("\r\n", "\n")
        if filling:
            text = base_text
            if pasted and f["name"] == "난이도" and not text:
                text = str(paste_difficulty(category, pasted) or "")
        fields.append({"n": n, "name": f["name"], "rule": f["rule"], "source": f["source"], "kind": spec["kind"],
                       "text": text, "base_text": base_text, "overridden": False,
                       "options": options, "long": f["type"] == "text", "key_names": spec.get("keys", []), "columns": [s or k for k, s in cols],
                       "hints": [CELL_HINTS.get(spec["cells"][c]["kind"], "") for c in cols]})

    if request.method == "POST" and not filling:
        name = form["name"]
        if not name:
            errors["name"] = "이름은 비울 수 없습니다"
        user = current_user()
        wdb = get_write_db()
        try:
            if not form["item_id"]:
                item_id = next_item_id(wdb, category)
            elif re.fullmatch(r"[0-9]{1,9}", form["item_id"]) and 0 < int(form["item_id"]) < NEW_ITEM_ID_BASE:
                item_id = int(form["item_id"])
                if db.execute("SELECT 1 FROM items_core WHERE category = %s AND item_id = %s", (category, item_id)).fetchone():
                    errors["item_id"] = "이미 등록된 ID입니다"
            else:
                item_id = None
                errors["item_id"] = f"1부터 {NEW_ITEM_ID_BASE - 1:,}까지의 숫자로 입력해 주세요"

            find = refined_resolver(db)

            def resolve(text: str, cats: list[str], known: list[dict]) -> dict:
                """등록 중인 항목 자신(연속 퀘스트 칸 등)도 이름으로 쓸 수 있게 한다."""
                me = {"category": category, "item_id": item_id, "name": name}
                mine = not cats or category in cats
                if mine and text == f"{name}#{item_id}":
                    return me
                try:
                    return find(text, cats, known)
                except refined_edit.NotFoundError:
                    if mine and text == name:
                        return me
                    raise

            values, overrides = {}, []
            for fld, f in zip(fields, meta["fields"]):
                spec, origin = specs[f["name"]], base.get(f["name"])
                try:
                    # 손대지 않은 칸은 글자를 다시 해석하지 않는다 — 우리 DB에 없는 항목을 가리키는 참조도 번호 그대로 남게
                    value = (origin if pasted and fld["text"] == fld["base_text"]
                             else refined_edit.decode(fld["text"], spec, resolve, origin))
                except refined_edit.EditError as e:
                    errors[fld["n"]] = str(e)
                    continue
                if value is False and not origin:
                    continue
                if value is not None:
                    values[f["name"]] = (value, f["column_type"])
                if refined_edit.canonical(value, spec) != refined_edit.canonical(origin, spec):
                    overrides.append((f["name"], value))
            if not errors:
                try:
                    with wdb.transaction():
                        wdb.execute("INSERT INTO items_core (category, item_id, name, title, description, url, updated_at) "
                                    "VALUES (%s, %s, %s, %s, %s, NULL, now())",
                                    (category, item_id, name, form["title"] or name, form["description"] or None))
                        wdb.execute(pgsql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                            table, pgsql.SQL(", ").join(map(refined_db.param_ident, ("item_id", "name", *values))),
                            pgsql.SQL(", ").join(pgsql.Placeholder() * (len(values) + 2))),
                            (item_id, name, *(refined_db.to_db(v, t) for v, t in values.values())))
                        if pasted:
                            _write_raw(wdb, category, item_id, pasted["attrs"], pasted["tables"])
                        for fname, value in overrides:
                            wdb.execute("INSERT INTO refined.overrides (category, item_id, field, value, updated_by) "
                                        "VALUES (%s, %s, %s, %s, %s)",
                                        (category, item_id, fname, Jsonb(value), user["email"] if user else None))
                        if category == "quest" and "공략" in values and _refined_table_exists(db, "quest_route"):
                            refresh_quest_route(wdb, item_id)
                        wdb.row_factory = dict_row
                        refined_index.refresh_item(wdb, category, item_id)
                    wdb.commit()  # 자동 번호를 찾을 때 이미 트랜잭션이 열려 위 블록만으로는 확정되지 않는다
                except psycopg.errors.UniqueViolation:  # 확인과 저장 사이에 같은 번호가 먼저 등록됨
                    errors["item_id"] = "이미 등록된 ID입니다"
        finally:
            wdb.close()
        if not errors:
            run_pipeline_async(category)
            return redirect(url_for("item_detail", category=category, item_id=item_id))

    return render_template(
        "refined_form.html",
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
        item=None,
        form_item_id=form["item_id"],
        form_name=form["name"],
        form_title=form["title"],
        form_description=form["description"],
        pasted=pasted,
        unread=unread,
        fields=fields,
        errors=errors,
        image_url=None,  # 이미지는 항목별 위키 폴더에 올라가므로 등록한 뒤 수정 화면에서 붙여넣는다
        gathers=[],
    )


@app.route("/sea/<int:item_id>/survey/edit")
@allowed_required
def sea_survey_edit(item_id):
    """해역조사 경로 편집 화면 — 지도에서 점 추가·이동·삭제 후 통째로 저장(sea_survey_save)."""
    db = get_db()
    sea = db.execute('SELECT item_id, name, "경계" FROM refined.sea WHERE item_id = %s', (item_id,)).fetchone()
    if sea is None:
        abort(404)
    return render_template("sea_survey_edit.html", sea=sea, data=sea_survey_editor_data(db, item_id, sea["경계"]))


@app.route("/sea/<int:item_id>/survey", methods=["PUT"])
@allowed_required
def sea_survey_save(item_id):
    """편집 화면이 보낸 점 목록으로 해역 한 곳의 refined.sea_survey 행을 바꾼다(DB가 원본 — build_sea_survey.py)."""
    if get_db().execute("SELECT 1 FROM refined.sea WHERE item_id = %s", (item_id,)).fetchone() is None:
        abort(404)
    body = request.get_json(silent=True)
    wdb = get_write_db()
    try:
        error = save_sea_survey(wdb, item_id, body.get("points") if isinstance(body, dict) else None)
        if error:
            wdb.rollback()
            return {"error": error}, 400
        wdb.commit()
    finally:
        wdb.close()
    return {"ok": True}


GLYPH_CHARS = set("0123456789()")
GLYPH_SHAPE = re.compile(r"^([1-9]\d?)x([1-9]\d?):([0-9a-f]+)$")


def valid_glyph(sample) -> tuple[str, str] | None:
    """글자 샘플 {"shape": "<w>x<h>:<행 우선 비트 hex>", "ch": 글자} 검사 — 크기 1~64, hex 길이 = ceil(w·h/4)."""
    if not isinstance(sample, dict):
        return None
    shape, ch = sample.get("shape"), sample.get("ch")
    m = GLYPH_SHAPE.match(shape) if isinstance(shape, str) else None
    if m is None or ch not in GLYPH_CHARS:
        return None
    w, h = int(m[1]), int(m[2])
    if w > 64 or h > 64 or len(m[3]) != -(-w * h // 4):
        return None
    return shape, ch


@app.route("/sea/survey/glyphs", methods=["GET", "POST"])
@allowed_required
def sea_survey_glyphs():
    """화면 캡처 좌표 읽기 글자 샘플 — GET은 전체 [[shape, ch]], POST {"samples": [{shape, ch}]}는 넣거나 덮어쓴다."""
    if request.method == "GET":
        rows = get_db().execute("SELECT shape, ch FROM sea_survey_glyphs ORDER BY shape").fetchall()
        return {"samples": [[r["shape"], r["ch"]] for r in rows]}
    body = request.get_json(silent=True)
    samples = body.get("samples") if isinstance(body, dict) else None
    if not isinstance(samples, list) or not 0 < len(samples) <= 64:
        return {"error": "samples는 1~64개 목록이어야 합니다."}, 400
    rows = [valid_glyph(x) for x in samples]
    if None in rows:
        return {"error": "잘못된 글자 샘플이 있습니다."}, 400
    wdb = get_write_db()
    try:
        with wdb.cursor() as cur:
            cur.executemany(
                "INSERT INTO sea_survey_glyphs (shape, ch, updated_by) VALUES (%s, %s, %s) "
                "ON CONFLICT (shape) DO UPDATE SET ch = EXCLUDED.ch, updated_by = EXCLUDED.updated_by, updated_at = now()",
                [(shape, ch, current_user()["email"]) for shape, ch in dict(rows).items()])
        wdb.commit()
    finally:
        wdb.close()
    return {"saved": len(dict(rows))}


@app.route("/<category>/<int:item_id>/edit", methods=["GET", "POST"])
@allowed_required
def item_edit(category, item_id):
    request.max_form_memory_size = PASTE_MAX_BYTES
    db = get_db()
    item = db.execute(
        "SELECT category, item_id, name, title, description FROM items_core "
        "WHERE category = %s AND item_id = %s",
        (category, item_id),
    ).fetchone()
    if item is None:
        abort(404)

    # 정제 데이터가 웹앱의 원본 — 수정도 정제 데이터에(plan-refined-source.md). 크롤링 원본 수정은 ?raw=1
    refined_meta = None if request.args.get("raw") == "1" else refined_category(db, category)
    if refined_meta:
        return refined_item_edit(db, item, refined_meta)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            abort(400)
        title = request.form.get("title", "").strip() or name
        description = request.form.get("description", "").strip() or None
        attrs = _parse_attrs_form(request.form)
        tables = _parse_tables_form(request.form)

        wdb = get_write_db()
        try:
            _save_item(wdb, category, item_id, name, title, description, attrs, tables)
        finally:
            wdb.close()
        run_pipeline_async(category)
        return redirect(url_for("item_detail", category=category, item_id=item_id))

    attrs = [
        {"label": r["label"], "text": r["text"] or ""}
        for r in db.execute(
            "SELECT label, text FROM raw_attrs WHERE category = %s AND item_id = %s ORDER BY position, insert_seq",
            (category, item_id),
        )
    ]
    tables = []
    for r in db.execute(
        "SELECT label, headers_json, rows_json FROM raw_tables WHERE category = %s AND item_id = %s "
        "ORDER BY position, insert_seq",
        (category, item_id),
    ):
        headers = json.loads(r["headers_json"])
        grid_lines = ["\t".join(headers)]
        for row in json.loads(r["rows_json"]):
            grid_lines.append("\t".join(cell.get("text", "") for cell in row))
        tables.append({"label": r["label"], "grid": "\n".join(grid_lines)})

    return render_template(
        "item_form.html",
        mode="edit",
        category=category,
        category_label=get_category_label(db, category),
        group_title=get_group_title(db, category),
        item=item,
        attrs=attrs,
        tables=tables,
    )


# ---------------------------------------------------------------------------
# 저장 목록 — 계산 결과를 입력과 함께 저장해 두고, 목록에서 열면 다시 계산하지 않고 그때 화면을
# 그대로 보여준다. "다시 계산"하면 새 버전이 쌓인다.
# ---------------------------------------------------------------------------

# 저장할 수 있는 페이지(엔드포인트) → 종류 이름
SAVE_KINDS = {"produce_cart": "생산 담기", "recipe_produce": "레시피 생산",
              "transmutation_produce": "변성연금 생산", "compare_page": "비교",
              "quest_combo": "퀘스트 통합 공략", "goal_guide_page": "목표 공략"}
# 지금은 저장하지 않지만 예전에 저장·공유한 항목이 남아 있을 수 있는 종류(목록·화면 이름표만)
SAVE_KIND_LABELS = {**SAVE_KINDS, "goal_route_page": "목표 공략 한눈에 보기"}
# 저장 목록에 같이 보이는 내 선박 빌드(ship_builds — 입력 JSON 저장이라 버전·다시 계산 없이 빌드 화면으로 간다)
SAVED_SHIP_KIND = "ship_build"
SAVED_PLAN_KIND = "progress_plan"  # 저장 목록에 같이 보이는 내 할 일 계획(progress_plans)


def save_kind(endpoint: str | None) -> str | None:
    """저장할 수 있는 페이지의 종류. 공개 페이지(public.*)도 같은 종류로 저장한다."""
    kind = (endpoint or "").removeprefix("public.")
    return kind if kind in SAVE_KINDS else None
_SNAPSHOT_RE = re.compile(r"<!--snapshot-start-->(.*)<!--snapshot-end-->", re.S)
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
_SITE_TITLE_SUFFIX = " - DHO 아카이브 미러"


def login_required(view):
    """로그인 사용자만. 비로그인 GET은 로그인 후 그 페이지로, POST는 로그인 후 저장 목록으로."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is not None:
            return view(*args, **kwargs)
        if not LOGIN_ENABLED:
            abort(403)
        target = request.full_path.rstrip("?") if request.method == "GET" else url_for("saved_list")
        return redirect(url_for("login", next=target))
    return wrapper


def _normalized_query(endpoint: str) -> str:
    """저장할 입력. saved는 빼고, 생산 페이지는 출발/도착지를 항상 명시한다 — 계정 설정이
    나중에 바뀌어도 같은 입력으로 다시 계산되게."""
    args = request.args.copy()
    args.pop("saved", None)
    if endpoint in ("produce_cart", "recipe_produce", "transmutation_produce"):
        ends = produce_ends()
        for param in ("start", "end"):
            args.setlist(param, [ends[param] or ""])
    return urlencode(list(args.items(multi=True)))


def _default_saved_title(endpoint: str, page_title: str) -> str:
    db = get_db()
    if endpoint == "produce_cart":
        ids = [("transmutation", int(i[1:])) if isinstance(i, str) else ("recipe", i)
               for i in map(parse_produce_id, request.args.get("items", "").split(",")) if i]
        by_id = _item_names(db, ids)
        names = [by_id[i] for i in ids if i in by_id]
    elif endpoint == "quest_combo":
        ids = [int(x) for x in request.args.get("items", "").split(",") if x.strip().isdigit()][:QUEST_COMBO_MAX]
        by_id = {r["item_id"]: r["name"] for r in db.execute(
            "SELECT item_id, COALESCE(name, title) AS name FROM items_core WHERE category = 'quest' AND item_id = ANY(%s)",
            (ids,))}
        names = [by_id[i] for i in ids if i in by_id]
    elif endpoint == "compare_page":
        names = []
        for c, i in parse_compare_keys(request.args.get("items")):
            row = db.execute(
                "SELECT COALESCE(name, title) AS name FROM items_core WHERE category = %s AND item_id = %s", (c, i)
            ).fetchone()
            if row:
                names.append(row["name"])
    else:
        return page_title
    if not names:
        return SAVE_KINDS[endpoint]
    head = ", ".join(names[:3]) + (f" 외 {len(names) - 3}개" if len(names) > 3 else "")
    return f"{SAVE_KINDS[endpoint]}: {head}"


def render_snapshot(path: str, query: str) -> dict:
    """path?query 페이지를 지금 사용자로 서버에서 한 번 그려서 결과 블록 HTML을 뜬다.
    브라우저가 보낸 HTML을 저장하지 않는 이유는 그걸 다시 보여주면 XSS가 되기 때문."""
    user = current_user()
    with app.test_request_context(path, query_string=query, base_url=request.host_url):
        endpoint = save_kind(request.url_rule.endpoint if request.url_rule else None)
        if endpoint is None:
            abort(400)
        g.user = user
        g.snapshot = True
        try:
            html_text = app.make_response(app.dispatch_request()).get_data(as_text=True)
            normalized = _normalized_query(endpoint)
            m = _TITLE_RE.search(html_text)
            page_title = html_lib.unescape(m.group(1)).replace(_SITE_TITLE_SUFFIX, "").strip() if m else ""
            default_title = _default_saved_title(endpoint, page_title)
        finally:
            g.pop("snapshot", None)
    body = _SNAPSHOT_RE.search(html_text)
    if body is None:
        abort(500)
    return {
        "kind": endpoint, "path": path, "query": normalized, "page_title": page_title or SAVE_KINDS[endpoint],
        "default_title": default_title, "html": body.group(1),
    }


def _add_version(wdb, saved_id: int, snap: dict) -> None:
    wdb.execute(
        "INSERT INTO saved_versions (saved_id, path, query, page_title, snapshot_html) VALUES (%s, %s, %s, %s, %s)",
        (saved_id, snap["path"], snap["query"], snap["page_title"], snap["html"]),
    )
    wdb.execute("UPDATE saved_results SET updated_at = now() WHERE id = %s", (saved_id,))


def get_owned_saved(saved_id: int) -> dict:
    row = get_db().execute(
        "SELECT id, kind, title, route_done FROM saved_results WHERE id = %s AND user_id = %s",
        (saved_id, current_user()["id"]),
    ).fetchone()
    if row is None:
        abort(404)
    return row


def _form_path_query() -> tuple[str, str]:
    path = request.form.get("path", "")
    if not path.startswith("/") or path.startswith("//"):
        abort(400)
    return path, request.form.get("query", "")


@app.context_processor
def inject_save_bar():
    """저장할 수 있는 페이지 위쪽 저장 막대. saved=<id>로 들어왔으면 그 항목에 새 버전 저장도 보인다."""
    kind = save_kind(request.endpoint)
    if kind is None or g.get("snapshot"):
        return {"save_bar": None}
    target = None
    saved_arg = request.args.get("saved", "")
    if current_user() is not None and saved_arg.isdigit():
        target = get_db().execute(
            "SELECT id, title FROM saved_results WHERE id = %s AND user_id = %s AND kind = %s",
            (int(saved_arg), current_user()["id"], kind),
        ).fetchone()
    return {"save_bar": {"kind": SAVE_KINDS[kind], "target": target}}


@app.route("/saved")
@login_required
def saved_list():
    kinds = {**SAVE_KINDS, SAVED_SHIP_KIND: "선박 빌드", SAVED_PLAN_KIND: "할 일 계획"}
    kind = request.args.get("kind")
    if kind not in kinds:
        kind = None
    db, user_id = get_db(), current_user()["id"]
    rows = []
    if kind not in (SAVED_SHIP_KIND, SAVED_PLAN_KIND):
        rows += db.execute(
            "SELECT s.id, s.kind, s.title, s.updated_at, COUNT(v.id) AS versions, MAX(v.computed_at) AS computed_at "
            "FROM saved_results s JOIN saved_versions v ON v.saved_id = s.id "
            "WHERE s.user_id = %s AND (%s::text IS NULL OR s.kind = %s) "
            "GROUP BY s.id ORDER BY s.updated_at DESC",
            (user_id, kind, kind),
        ).fetchall()
    if kind in (None, SAVED_SHIP_KIND):
        rows += db.execute(
            "SELECT b.id, %s AS kind, b.name AS title, b.updated_at, b.is_public, ic.name AS ship_name "
            "FROM ship_builds b LEFT JOIN items_core ic ON ic.category = 'ship' AND ic.item_id = b.ship_id "
            "WHERE b.user_id = %s ORDER BY b.updated_at DESC",
            (SAVED_SHIP_KIND, user_id),
        ).fetchall()
    if kind in (None, SAVED_PLAN_KIND):
        rows += db.execute(
            "SELECT id, %s AS kind, title, updated_at, is_public FROM progress_plans WHERE user_id = %s ORDER BY updated_at DESC",
            (SAVED_PLAN_KIND, user_id),
        ).fetchall()
    rows.sort(key=lambda r: r["updated_at"], reverse=True)
    return render_template("saved_list.html", rows=rows, kind=kind, kinds=kinds, labels={**SAVE_KIND_LABELS, **kinds},
                           ship_kind=SAVED_SHIP_KIND, plan_kind=SAVED_PLAN_KIND)


@app.route("/saved", methods=["POST"])
@login_required
def saved_create():
    snap = render_snapshot(*_form_path_query())
    title = request.form.get("title", "").strip()[:200] or snap["default_title"]
    wdb = get_write_db()
    try:
        saved_id = wdb.execute(
            "INSERT INTO saved_results (user_id, kind, title) VALUES (%s, %s, %s) RETURNING id",
            (current_user()["id"], snap["kind"], title),
        ).fetchone()[0]
        _add_version(wdb, saved_id, snap)
        wdb.commit()
    finally:
        wdb.close()
    return redirect(url_for("saved_view", saved_id=saved_id))


@app.route("/saved/<int:saved_id>")
@login_required
def saved_view(saved_id):
    saved = get_owned_saved(saved_id)
    db = get_db()
    versions = db.execute(
        "SELECT id, path, query, page_title, computed_at FROM saved_versions WHERE saved_id = %s ORDER BY id DESC",
        (saved_id,),
    ).fetchall()
    selected = next((v for v in versions if str(v["id"]) == request.args.get("v")), versions[0])
    snapshot = db.execute("SELECT snapshot_html FROM saved_versions WHERE id = %s", (selected["id"],)).fetchone()
    live_url = selected["path"] + "?" + urlencode([*parse_qsl(selected["query"], keep_blank_values=True), ("saved", saved_id)])
    return render_template(
        "saved_view.html", saved=saved, kind_label=SAVE_KIND_LABELS.get(saved["kind"], saved["kind"]), versions=versions,
        selected=selected, snapshot=Markup(snapshot["snapshot_html"]), live_url=live_url,
    )


@app.route("/saved/<int:saved_id>/versions", methods=["POST"])
@login_required
def saved_add_version(saved_id):
    """원래 페이지에서 입력을 바꿔 계산한 결과를 이 항목의 새 버전으로 저장."""
    saved = get_owned_saved(saved_id)
    snap = render_snapshot(*_form_path_query())
    if snap["kind"] != saved["kind"]:
        abort(400)
    wdb = get_write_db()
    try:
        _add_version(wdb, saved_id, snap)
        wdb.commit()
    finally:
        wdb.close()
    return redirect(url_for("saved_view", saved_id=saved_id))


@app.route("/saved/<int:saved_id>/recompute", methods=["POST"])
@login_required
def saved_recompute(saved_id):
    """보고 있던 버전의 입력 그대로 지금 데이터·설정으로 다시 계산해 새 버전으로 쌓는다."""
    get_owned_saved(saved_id)
    base = get_db().execute(
        "SELECT path, query FROM saved_versions WHERE saved_id = %s AND id = %s",
        (saved_id, request.form.get("version_id", type=int)),
    ).fetchone()
    if base is None:
        abort(400)
    snap = render_snapshot(base["path"], base["query"])
    wdb = get_write_db()
    try:
        _add_version(wdb, saved_id, snap)
        wdb.commit()
    finally:
        wdb.close()
    return redirect(url_for("saved_view", saved_id=saved_id))


@app.route("/saved/<int:saved_id>/rename", methods=["POST"])
@login_required
def saved_rename(saved_id):
    get_owned_saved(saved_id)
    title = request.form.get("title", "").strip()[:200]
    if title:
        wdb = get_write_db()
        try:
            wdb.execute("UPDATE saved_results SET title = %s WHERE id = %s", (title, saved_id))
            wdb.commit()
        finally:
            wdb.close()
    return redirect(url_for("saved_view", saved_id=saved_id, v=request.form.get("v")))


@app.route("/saved/<int:saved_id>/delete", methods=["POST"])
@login_required
def saved_delete(saved_id):
    get_owned_saved(saved_id)
    wdb = get_write_db()
    try:
        wdb.execute("DELETE FROM saved_results WHERE id = %s", (saved_id,))
        wdb.commit()
    finally:
        wdb.close()
    return redirect(url_for("saved_list"))


@app.route("/saved/<int:saved_id>/route-done", methods=["PUT"])
def saved_route_done(saved_id):
    """저장 화면의 생산 동선 정류지 체크 저장 — static/route_check.js가 [{route, done}] 전체를 보낸다."""
    if current_user() is None:
        return {"error": "login required"}, 401
    get_owned_saved(saved_id)
    value = request.get_json(silent=True)
    ok = isinstance(value, list) and len(value) <= 100 and all(
        isinstance(r, dict) and isinstance(r.get("route"), str) and len(r["route"]) <= 20_000
        and isinstance(r.get("done"), list) and all(isinstance(d, str) and len(d) <= 2_000 for d in r["done"])
        for r in value
    )
    if not ok:
        abort(400)
    wdb = get_write_db()
    try:
        wdb.execute(
            "UPDATE saved_results SET route_done = %s WHERE id = %s",
            (json.dumps([{"route": r["route"], "done": r["done"]} for r in value], ensure_ascii=False), saved_id),
        )
        wdb.commit()
    finally:
        wdb.close()
    return "", 204


# 결과 공유 링크(plan-share-link.md). 누구나 만들 수 있어서 같은 결과는 재사용하고, 사이트 전체
# 시간당 건수와 스냅샷 크기에 상한을 둔다(클라이언트 IP를 믿을 수 있는지 확인되지 않아 IP별 제한은 안 함).
SHARE_LIMIT_PER_HOUR = int(os.environ.get("SHARE_LIMIT_PER_HOUR", "100"))
SHARE_MAX_HTML_BYTES = 2_000_000


def _saved_version_snapshot(version_id) -> dict:
    """저장 결과 화면의 공유하기 — 내 저장 항목의 그 버전. 공개 화면에서 저장한 버전은 저장된 결과를
    그대로 쓰고, 기존 webapp 화면에서 저장한 버전(허용 계정만 있음)은 스냅샷 안 링크가 /public 밖을
    가리키므로 같은 입력으로 공개 화면 기준으로 다시 그린다."""
    user = current_user()
    if user is None:
        return {"error": "login required"}, 401
    if not isinstance(version_id, int) or isinstance(version_id, bool):
        abort(400)
    row = get_db().execute(
        "SELECT s.kind, s.title, v.path, v.query, v.snapshot_html, v.computed_at "
        "FROM saved_versions v JOIN saved_results s ON s.id = v.saved_id WHERE v.id = %s AND s.user_id = %s",
        (version_id, user["id"]),
    ).fetchone()
    if row is None:
        abort(404)
    if row["path"].startswith("/public/"):
        return {"kind": row["kind"], "path": row["path"], "query": row["query"], "default_title": row["title"],
                "html": row["snapshot_html"], "computed_at": row["computed_at"]}
    snap = render_snapshot("/public" + row["path"], row["query"])
    return {**snap, "default_title": row["title"], "computed_at": None}


def share_create():
    """저장 막대의 "공유하기"(static/share.js). 입력(path+query)을 공개 화면 경로로 바꿔 서버가 다시 그려서
    저장하고 공유 주소를 준다. 기존 webapp 화면에서 눌러도 공개 화면 기준으로 그려 링크가 /public 안에 머문다.
    저장 결과 화면에서는 {saved_version_id}로 그 버전을 공유한다(_saved_version_snapshot)."""
    body = request.get_json(silent=True) or {}
    if "saved_version_id" in body:
        snap = _saved_version_snapshot(body["saved_version_id"])
        if isinstance(snap, tuple):
            return snap
    else:
        path, query = body.get("path"), body.get("query", "")
        if not isinstance(path, str) or not isinstance(query, str) or not path.startswith("/") or path.startswith("//"):
            abort(400)
        if not path.startswith("/public/"):
            path = "/public" + path
        snap = {**render_snapshot(path, query), "computed_at": None}
    html_text = snap["html"]
    if len(html_text.encode("utf-8")) > SHARE_MAX_HTML_BYTES:
        return {"error": "too_large"}, 413
    html_hash = hashlib.sha256(html_text.encode("utf-8")).hexdigest()
    db = get_db()
    row = db.execute("SELECT token FROM shared_results WHERE html_hash = %s", (html_hash,)).fetchone()
    if row is None:
        recent = db.execute(
            "SELECT COUNT(*) AS n FROM shared_results WHERE created_at > now() - interval '1 hour'"
        ).fetchone()["n"]
        if recent >= SHARE_LIMIT_PER_HOUR:
            return {"error": "rate_limited"}, 429
        user = current_user()
        wdb = get_write_db()
        try:
            for _ in range(5):  # 토큰 충돌은 거의 없지만 나면 다시 뽑는다
                token = secrets.token_urlsafe(6)
                cur = wdb.execute(
                    "INSERT INTO shared_results (token, kind, path, query, title, snapshot_html, html_hash, created_by, "
                    "computed_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING token",
                    (token, snap["kind"], snap["path"], snap["query"], snap["default_title"][:200], html_text,
                     html_hash, user["id"] if user else None, snap["computed_at"]),
                )
                if cur.fetchone():
                    break
                # 같은 결과를 동시에 공유한 경우(html_hash 충돌)면 그 행을 쓴다
                existing = wdb.execute("SELECT token FROM shared_results WHERE html_hash = %s", (html_hash,)).fetchone()
                if existing:
                    token = existing[0]
                    break
            else:
                abort(500)
            wdb.commit()
        finally:
            wdb.close()
    else:
        token = row["token"]
    return {"url": url_for("public.share_view", token=token, _external=True)}


def share_view(token):
    row = get_db().execute(
        "SELECT kind, path, query, title, snapshot_html, COALESCE(computed_at, created_at) AS computed_at "
        "FROM shared_results WHERE token = %s", (token,)
    ).fetchone()
    if row is None:
        abort(404)
    live_url = row["path"] + ("?" + row["query"] if row["query"] else "")
    return render_template(
        "share_view.html", shared=row, kind_label=SAVE_KIND_LABELS.get(row["kind"], row["kind"]), live_url=live_url,
        snapshot=Markup(row["snapshot_html"]),
    )


# 외부 공개 페이지 — 기존 뷰를 /public 아래에 다시 등록한다(plan-public-page.md).
# 공개 화면 안 링크는 DhoFlask.url_for가 public.* 주소로 바꾸고, base.html이 공개용 메뉴를 쓴다.
public_bp = Blueprint("public", __name__, url_prefix="/public")


@public_bp.route("/")
def index():
    return render_template("public_index.html")


@public_bp.route("/goal")
def goal_search():
    """목표 공략 입구 — 공개 화면에는 직업·면허장 등의 상세가 없어서 이름으로 찾아 목표 공략으로 보낸다."""
    q = request.args.get("q", "").strip()
    results = []
    if q:
        db = get_db()
        rows = goal_search_rows(db, q)
        places = quest_place_labels(db, [r["item_id"] for r in rows if r["category"] == "quest"])
        results = [r | {"place": places.get(r["item_id"]) if r["category"] == "quest" else None}
                   for r in rows if goal_guide_available(db, r["category"], r["item_id"])][:GOAL_SEARCH_MAX]
    return render_template("goal_search.html", q=q, results=results)


GOAL_SEARCH_SCAN, GOAL_SEARCH_MAX = 100, 30  # 이름이 맞는 후보 중 목표 공략이 되는 것만 남긴다


def goal_search_rows(db: psycopg.Connection, q: str) -> list[dict]:
    """이름에 q가 든 항목 후보(같은 이름 → 앞이 같은 이름 → 짧은 이름 순). 목표 공략 입구와 할 일 계획 담기가 같이 쓴다."""
    return db.execute(
        "SELECT ic.category, ic.item_id, COALESCE(ic.name, ic.title) AS name, cl.label_ko "
        "FROM items_core ic LEFT JOIN category_localization cl ON cl.slug = ic.category "
        "WHERE COALESCE(ic.name, ic.title) ILIKE %s "
        "ORDER BY COALESCE(ic.name, ic.title) = %s DESC, COALESCE(ic.name, ic.title) ILIKE %s DESC, "
        "length(COALESCE(ic.name, ic.title)), ic.category, ic.item_id LIMIT %s",
        (f"%{q}%", q, f"{q}%", GOAL_SEARCH_SCAN),
    ).fetchall()


@public_bp.route("/sea-survey/draw")
def sea_survey_draw():
    """내 지도에 해역조사 경로 그리기 — 공개 사이트는 페이지로(전체 사이트는 base.html 전역 팝업)."""
    return render_template("sea_survey_draw.html")


@public_bp.route("/sea-survey/draw.json")
def sea_survey_draw_json():
    """그리기 경로 데이터 — 공개 페이지와 전체 사이트 팝업이 같이 쓴다(이미지를 고를 때 한 번 받아 감)."""
    return sea_survey_draw_data(get_db())


for _rule, _endpoint, _view, _methods, _defaults in [
    ("/compare", "compare_page", compare_page, None, None),
    ("/compare/search", "compare_search", compare_search, None, None),
    ("/produce", "produce_cart", produce_cart, None, None),
    ("/quest/route", "quest_combo", quest_combo, None, None),
    ("/<category>/<int:item_id>/guide", "goal_guide_page", goal_guide_page, None, None),
    ("/<category>/<int:item_id>/guide/route", "goal_route_page", goal_route_page, None, None),
    ("/recipe", "category_list", category_list, None, {"category": "recipe"}),
    ("/recipe/<int:item_id>", "item_detail", item_detail, None, {"category": "recipe"}),
    ("/recipe/<int:item_id>/produce", "recipe_produce", recipe_produce, None, None),
    ("/transmutation/<int:item_id>/produce", "transmutation_produce", transmutation_produce, None, None),
    ("/me/state/<key>", "me_state", me_state, ["PUT"], None),
    ("/saved", "saved_list", saved_list, None, None),
    ("/saved", "saved_create", saved_create, ["POST"], None),
    ("/saved/<int:saved_id>", "saved_view", saved_view, None, None),
    ("/saved/<int:saved_id>/versions", "saved_add_version", saved_add_version, ["POST"], None),
    ("/saved/<int:saved_id>/recompute", "saved_recompute", saved_recompute, ["POST"], None),
    ("/saved/<int:saved_id>/rename", "saved_rename", saved_rename, ["POST"], None),
    ("/saved/<int:saved_id>/delete", "saved_delete", saved_delete, ["POST"], None),
    ("/saved/<int:saved_id>/route-done", "saved_route_done", saved_route_done, ["PUT"], None),
    ("/share", "share_create", share_create, ["POST"], None),
    ("/s/<token>", "share_view", share_view, None, None),
    ("/ship-build", "ship_build", ship_build, None, None),
    ("/ship-build/new", "ship_build_new", ship_build_new, None, None),
    ("/ship-build/<int:build_id>", "ship_build_view", ship_build_view, None, None),
    ("/ship-build/save", "ship_build_save", ship_build_save, ["POST"], None),
    ("/ship-build/<int:build_id>/copy", "ship_build_copy", ship_build_copy, ["POST"], None),
    ("/ship-build/<int:build_id>/delete", "ship_build_delete", ship_build_delete, ["POST"], None),
    ("/ship-build/favorites", "ship_build_favorites", ship_build_favorites, ["POST"], None),
    ("/rate-calc/bases", "rate_calc_bases", rate_calc_bases, ["GET", "POST"], None),
    ("/plan", "plan_list", plan_list, None, None),
    ("/plan/new", "plan_new", plan_new, None, None),
    ("/plan/<int:plan_id>", "plan_view", plan_view, None, None),
    ("/plan/compute", "plan_compute", plan_compute, ["POST"], None),
    ("/plan/route", "plan_route_page", plan_route_page, ["GET", "POST"], None),
    ("/plan/search", "plan_search", plan_search, None, None),
    ("/plan/records", "plan_record_save", plan_record_save, ["POST"], None),
    ("/plan/save", "plan_save", plan_save, ["POST"], None),
    ("/plan/<int:plan_id>/copy", "plan_copy", plan_copy, ["POST"], None),
    ("/plan/<int:plan_id>/delete", "plan_delete", plan_delete, ["POST"], None),
    ("/today", "today_page", today_page, None, None),
    ("/today/search", "today_search", today_search, None, None),
    ("/today/items", "today_add", today_add, ["POST"], None),
    ("/today/order", "today_order", today_order, ["POST"], None),
    ("/today/items/<int:todo_id>/postpone", "today_postpone", today_postpone, ["POST"], None),
    ("/today/items/<int:todo_id>", "today_update", today_update, ["PATCH"], None),
    ("/today/items/<int:todo_id>", "today_delete", today_delete, ["DELETE"], None),
]:
    public_bp.add_url_rule(_rule, _endpoint, _view, methods=_methods, **({"defaults": _defaults} if _defaults else {}))
app.register_blueprint(public_bp)


# ---- 외부 개발자용 JSON API(plan-public-api.md) ----
# 계산 API는 웹앱 화면과 같은 쿼리 파라미터를 받는다. 화면 URL의 경로만 /api/v1/... 로 바꾸면 같은 결과를 JSON으로 준다.
api_bp = Blueprint("api", __name__, url_prefix="/api/v1")
API_PER_PAGE_MAX = 100
API_KEY_TOUCH_SECONDS = 60  # last_used_at은 이 간격으로만 갱신(요청마다 쓰지 않게)


def _api_value(value):
    """계산 결과(dict·list·set·Markup·날짜·Decimal 섞임) → JSON으로 바꿀 수 있는 값."""
    if isinstance(value, dict):  # (카테고리, id) 튜플 키는 비교 API의 items와 같은 "카테고리:id"로
        return {":".join(map(str, k)) if isinstance(k, tuple) else str(k): _api_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_api_value(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_api_value(v) for v in value), key=str)
    if isinstance(value, Markup):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def api_json(payload, status: int = 200):
    body = json.dumps(_api_value(payload), ensure_ascii=False, default=str)
    return app.response_class(body, status=status, mimetype="application/json")


def api_error(message: str, status: int):
    return api_json({"error": message}, status)


@api_bp.errorhandler(HTTPException)
def api_http_error(e):
    return api_error(e.description or e.name, e.code or 500)


@api_bp.before_request
def require_api_key():
    auth = request.headers.get("Authorization", "")
    row = api_key_row(auth[len("Bearer "):].strip() if auth.startswith("Bearer ") else "")
    if row is None:
        return api_error("유효한 API 키가 필요합니다 (Authorization: Bearer <키>)", 401)
    if row["scope"] != "api":
        return api_error("챗봇 전용 키로는 /api/v1을 쓸 수 없습니다", 403)
    return None


def _api_ends() -> dict:
    """생산 API의 출발/도착 도시 — 쿼리로만 받는다(화면처럼 사용자 설정·쿠키를 읽거나 저장하지 않는다)."""
    return {p: (request.args.get(p) or None) for p in ("start", "end")}


def _api_pick(data: dict, drop: tuple) -> dict:
    """화면 전용 값을 뺀 계산 결과."""
    return {k: v for k, v in data.items() if k not in drop}


@api_bp.route("/categories")
def api_categories():
    rows = get_db().execute(
        "SELECT ic.category, cl.label_ko AS label, cl.group_title_ko AS \"group\", COUNT(*) AS count "
        "FROM items_core ic LEFT JOIN category_localization cl ON cl.slug = ic.category "
        "GROUP BY ic.category, cl.label_ko, cl.group_title_ko ORDER BY ic.category"
    ).fetchall()
    return api_json({"categories": rows})


@api_bp.route("/categories/<category>/items")
def api_category_items(category):
    db = get_db()
    if db.execute("SELECT 1 FROM items_core WHERE category = %s LIMIT 1", (category,)).fetchone() is None:
        return api_error(f"없는 카테고리: {category}", 404)
    q = request.args.get("q", "").strip()[:100]
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(API_PER_PAGE_MAX, max(1, request.args.get("per_page", 50, type=int)))
    where, params = "category = %s", [category]
    if q:
        where += " AND COALESCE(name, title) ILIKE %s"
        params.append("%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
    total = db.execute(f"SELECT COUNT(*) AS n FROM items_core WHERE {where}", params).fetchone()["n"]
    items = db.execute(
        f"SELECT item_id, COALESCE(name, title) AS name FROM items_core WHERE {where} ORDER BY item_id LIMIT %s OFFSET %s",
        [*params, per_page, (page - 1) * per_page],
    ).fetchall()
    return api_json({"category": category, "total": total, "page": page, "per_page": per_page, "items": items})


@api_bp.route("/items/<category>/<int:item_id>")
def api_item(category, item_id):
    """항목 상세 — fields(정제 레코드, 없으면 null) + attrs/tables(비교 화면과 같은 글자+링크 형식, 정제 우선)."""
    db = get_db()
    item = load_compare_item(db, category, item_id)
    if item is None:
        return api_error(f"없는 항목: {category}/{item_id}", 404)
    description = db.execute("SELECT description FROM items_core WHERE category = %s AND item_id = %s",
                             (category, item_id)).fetchone()["description"]
    fields = db.execute(
        pgsql.SQL("SELECT * FROM {} WHERE item_id = %s").format(pgsql.Identifier("refined", category)), (item_id,)
    ).fetchone() if refined_category(db, category) else None
    return api_json({
        "category": category, "item_id": item_id, "name": item["name"], "category_label": item["category_label"],
        "description": description, "refined": bool(item.get("refined")), "fields": fields,
        "attrs": item["attrs"], "tables": item["tables"], "backlinks": get_backlinks(db, category, item_id),
    })


@api_bp.route("/search")
def api_search():
    q = request.args.get("q", "").strip()
    if not q:
        return api_error("q(검색어)가 필요합니다", 400)
    return api_json({"q": q, **get_search_results(get_db(), q)})


@api_bp.route("/compare")
def api_compare():
    return api_json(compare_data())


@api_bp.route("/recipes/<int:item_id>/produce")
def api_recipe_produce(item_id):
    data = recipe_produce_data(item_id, _api_ends())
    if data is None:
        return api_error(f"없는 레시피: {item_id}", 404)
    return api_json(_api_pick(data, ("hidden_have", "has_storage_goods")))


@api_bp.route("/produce")
def api_produce_cart():
    return api_json(_api_pick(produce_cart_data(_api_ends()), ("hidden_have", "has_storage_goods", "cart")))


@api_bp.route("/quests/<int:item_id>/route")
def api_quest_route(item_id):
    data = quest_route_data(item_id)
    if data is None:
        return api_error(f"공략 동선이 없는 퀘스트: {item_id}", 404)
    return api_json(data)


@api_bp.route("/quests/route")
def api_quest_combo():
    data = quest_combo_data()
    if data is None:
        return api_error("퀘스트 공략 데이터가 아직 적재되지 않았습니다", 404)
    return api_json(data)


app.register_blueprint(api_bp)


@app.route("/api/docs")
def api_docs():
    """외부 개발자용 API 문서(인증 없음)."""
    return render_template("api_docs.html", base_url=request.host_url.rstrip("/") + api_bp.url_prefix)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)
