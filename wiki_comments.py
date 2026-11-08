# webapp 항목 페이지에서 Wiki.js 문서 댓글을 읽고 쓰는 GraphQL 클라이언트
"""DB 접속 없이 동작하는 Wiki.js 댓글 연동 로직 — dho_webapp.py는 import 시점에 DB에 접속하므로
테스트 가능한 부분을 여기로 분리했다(wiki_refine.py와 같은 이유).

- 읽기: 인증 없이 호출한다(Wiki.js Guests 그룹에 read:pages/read:comments가 있음).
- 쓰기: 댓글 전용 봇 계정(setup_wiki_comment_bot.py로 생성)으로 로그인해서 올린다. 페이지 id 조회와
  작성자 이름을 webapp 사용자로 바꾸는 wikidb 작업은 호출하는 쪽(dho_webapp.py)이 한다.
- 이미지: 댓글 입력칸에 붙여넣은 이미지를 봇 계정으로 문서별 에셋 폴더에 올린다(plan-comment-paste-image.md).
"""
import re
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
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # Wiki.js 업로드 기본 상한(uploads.maxFileSize)과 같게
# SVG는 스크립트를 담을 수 있어 받지 않는다
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}

# Wiki.js 에셋 폴더 이름 제한 — static/wiki_paste_image.js의 DISALLOWED/LOCALE과 같은 규칙
_FOLDER_DISALLOWED_RE = re.compile(r"[A-Z()=.!@#$%?&*+`~<>,;:\\/\[\]¬{| ]")
_LOCALE_RE = re.compile(r"^[a-z]{2}(-[a-z]{2})?$", re.I)

LIST_QUERY = (
    "query($locale:String!,$path:String!){ comments { list(locale:$locale, path:$path) "
    "{ id render authorName createdAt } } }"
)
LOGIN_MUTATION = (
    'mutation($u:String!,$p:String!){ authentication { login(username:$u, password:$p, strategy:"local") '
    "{ responseResult { succeeded message } jwt } } }"
)
FOLDERS_QUERY = "query($p:Int!){ assets { folders(parentFolderId:$p) { id slug } } }"
CREATE_FOLDER_MUTATION = (
    "mutation($p:Int!,$s:String!){ assets { createFolder(parentFolderId:$p, slug:$s) "
    "{ responseResult { succeeded message } } } }"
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


def folder_slugs(category: str, item_id: int) -> list[str]:
    """문서 경로(dho/<category>/<item_id>)를 Wiki.js 에셋 폴더 이름 목록으로 바꾼다."""
    slugs = []
    for part in page_path(category, item_id).split("/"):
        s = _FOLDER_DISALLOWED_RE.sub("-", part.lower())
        if len(s) < 2 or _LOCALE_RE.match(s):
            s += "_"
        slugs.append(s)
    return slugs


def image_file_name(mimetype: str, now: datetime | None = None) -> str:
    """paste-YYYYMMDD-HHMMSS-mmm.<ext> (한국 시각) — 위키 편집기 붙여넣기와 같은 형식."""
    if mimetype not in IMAGE_TYPES:
        raise CommentError("image_type")
    now = (now or datetime.now(KST)).astimezone(KST)
    return f"paste-{now:%Y%m%d-%H%M%S}-{now.microsecond // 1000:03d}.{IMAGE_TYPES[mimetype]}"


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

    def _folder_id(self, parent_id: int, slug: str, token: str) -> int | None:
        data = _gql(self.wikijs_url, FOLDERS_QUERY, {"p": parent_id}, token)
        folders = ((data.get("data") or {}).get("assets") or {}).get("folders")
        if folders is None:
            raise CommentError("upload_failed", str(data.get("errors")))
        return next((f["id"] for f in folders if f["slug"] == slug), None)

    def _ensure_folder_path(self, slugs: list[str], token: str) -> int:
        parent_id = 0
        for slug in slugs:
            folder_id = self._folder_id(parent_id, slug, token)
            if folder_id is None:
                data = _gql(self.wikijs_url, CREATE_FOLDER_MUTATION, {"p": parent_id, "s": slug}, token)
                result = (((data.get("data") or {}).get("assets") or {}).get("createFolder") or {}).get("responseResult") or {}
                if not result.get("succeeded"):
                    raise CommentError("upload_failed", str(result or data.get("errors")))
                folder_id = self._folder_id(parent_id, slug, token)
                if folder_id is None:
                    raise CommentError("upload_failed", f"폴더 생성 후 못 찾음: {slug}")
            parent_id = folder_id
        return parent_id

    def upload_image(self, category: str, item_id: int, data: bytes, mimetype: str, public_wiki_url: str) -> str:
        """이미지를 문서별 에셋 폴더에 올리고 댓글에 넣을 Markdown(절대 주소)을 돌려준다."""
        name = image_file_name(mimetype)
        if not data:
            raise CommentError("image_empty")
        if len(data) > MAX_IMAGE_BYTES:
            raise CommentError("image_too_large")
        token = self._token()
        slugs = folder_slugs(category, item_id)
        folder_id = self._ensure_folder_path(slugs, token)
        try:
            # 위키 편집기 미디어 창(FilePond)과 같은 형식 — 같은 필드 이름에 메타 JSON과 파일을 차례로 넣는다
            resp = requests.post(
                f"{self.wikijs_url}/u",
                headers={"Authorization": f"Bearer {token}"},
                files=[
                    ("mediaUpload", (None, f'{{"folderId":{folder_id}}}')),
                    ("mediaUpload", (name, data, mimetype)),
                ],
                timeout=30,
            )
        except requests.RequestException as e:
            raise CommentError("upload_failed", str(e)) from e
        if not resp.ok:
            raise CommentError("upload_failed", f"{resp.status_code} {resp.text[:200]}")
        return f"![{name}]({public_wiki_url.rstrip('/')}/{'/'.join(slugs)}/{name})"
