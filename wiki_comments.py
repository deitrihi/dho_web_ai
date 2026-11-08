# webapp 항목 페이지에서 Wiki.js 문서 댓글을 읽고 쓰는 GraphQL 클라이언트
"""DB 접속 없이 동작하는 Wiki.js 댓글 연동 로직 — dho_webapp.py는 import 시점에 DB에 접속하므로
테스트 가능한 부분을 여기로 분리했다(wiki_refine.py와 같은 이유).

- 읽기: 인증 없이 호출한다(Wiki.js Guests 그룹에 read:pages/read:comments가 있음).
- 쓰기: 댓글 전용 봇 계정(setup_wiki_comment_bot.py로 생성)으로 로그인해서 올린다. 페이지 id 조회와
  작성자 이름을 webapp 사용자로 바꾸는 wikidb 작업은 호출하는 쪽(dho_webapp.py)이 한다.
"""
import threading
import time
from datetime import datetime, timedelta, timezone

import requests

LOCALE = "ko"
MAX_CONTENT_CHARS = 2000
REQUEST_TIMEOUT = 5
READ_TIMEOUT = 3  # 항목 페이지 렌더링을 막으므로 짧게 — 넘으면 댓글 영역만 "불러오지 못함"
JWT_REFRESH_SECONDS = 20 * 60  # Wiki.js 토큰 만료(30분)보다 여유 있게 재로그인
KST = timezone(timedelta(hours=9))

LIST_QUERY = (
    "query($locale:String!,$path:String!){ comments { list(locale:$locale, path:$path) "
    "{ id render authorName createdAt } } }"
)
LOGIN_MUTATION = (
    'mutation($u:String!,$p:String!){ authentication { login(username:$u, password:$p, strategy:"local") '
    "{ responseResult { succeeded message } jwt } } }"
)
CREATE_MUTATION = (
    "mutation($pageId:Int!,$content:String!){ comments { create(pageId:$pageId, content:$content) "
    "{ responseResult { succeeded message } id } } }"
)


class CommentError(Exception):
    """사용자에게 보여줄 수 있는 실패 사유(code)를 담는다."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"{code}: {detail}")
        self.code = code


def page_path(category: str, item_id: int) -> str:
    return f"dho/{category}/{item_id}"


def format_time(iso: str) -> str:
    """Wiki.js의 UTC ISO 시각을 한국 시각 'YYYY-MM-DD HH:MM'으로."""
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return iso or ""
    return dt.astimezone(KST).strftime("%Y-%m-%d %H:%M")


def validate_content(content: str | None) -> str:
    text = (content or "").strip()
    if not text:
        raise CommentError("empty")
    if len(text) > MAX_CONTENT_CHARS:
        raise CommentError("too_long")
    return text


def _gql(wikijs_url: str, query: str, variables: dict, token: str | None = None,
         timeout: float = REQUEST_TIMEOUT) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        resp = requests.post(
            f"{wikijs_url}/graphql",
            json={"query": query, "variables": variables},
            headers=headers,
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as e:
        raise CommentError("unavailable", str(e)) from e


def fetch_comments(wikijs_url: str, category: str, item_id: int) -> list[dict]:
    """위키 문서 댓글(오래된 순). 문서가 없으면 빈 목록, 위키에 못 닿으면 CommentError."""
    data = _gql(wikijs_url, LIST_QUERY, {"locale": LOCALE, "path": page_path(category, item_id)},
                timeout=READ_TIMEOUT)
    comments = ((data.get("data") or {}).get("comments") or {}).get("list")
    if comments is None:
        raise CommentError("unavailable", str(data.get("errors")))
    return [
        {
            "id": c["id"],
            "author": c.get("authorName") or "",
            "created": format_time(c.get("createdAt")),
            "html": c.get("render") or "",
        }
        for c in comments
    ]


class BotClient:
    """댓글 봇 계정의 JWT를 프로세스 안에서 캐시한다."""

    def __init__(self, wikijs_url: str, email: str | None, password: str | None):
        self.wikijs_url = wikijs_url
        self.email = email
        self.password = password
        self._jwt: str | None = None
        self._jwt_at = 0.0
        self._lock = threading.Lock()

    def _token(self) -> str:
        if not self.email or not self.password:
            raise CommentError("not_configured")
        with self._lock:
            if self._jwt is None or time.time() - self._jwt_at > JWT_REFRESH_SECONDS:
                data = _gql(self.wikijs_url, LOGIN_MUTATION, {"u": self.email, "p": self.password})
                login = (((data.get("data") or {}).get("authentication") or {}).get("login")) or {}
                if not (login.get("responseResult") or {}).get("succeeded") or not login.get("jwt"):
                    raise CommentError("not_configured", str(login or data.get("errors")))
                self._jwt = login["jwt"]
                self._jwt_at = time.time()
            return self._jwt

    def post_comment(self, page_id: int, content: str) -> int:
        """봇 계정으로 위키 문서(page_id)에 댓글을 올리고 새 댓글 id를 돌려준다.
        page_id는 호출하는 쪽이 wikidb에서 찾는다 — GraphQL pages.singleByPath는 manage:pages
        권한이 있어야 해서 댓글 전용 봇으로는 못 쓴다."""
        text = validate_content(content)
        data = _gql(self.wikijs_url, CREATE_MUTATION, {"pageId": page_id, "content": text}, self._token())
        created = ((data.get("data") or {}).get("comments") or {}).get("create")
        if not created or not (created.get("responseResult") or {}).get("succeeded") or not created.get("id"):
            detail = str((created or {}).get("responseResult") or data.get("errors"))
            # minDelay("time limit")와 GraphQL @rateLimit("Too many requests") — 봇 계정을 모두가 같이 써서 생김
            code = "rate" if ("time limit" in detail or "Too many" in detail) else "failed"
            raise CommentError(code, detail)
        return created["id"]
