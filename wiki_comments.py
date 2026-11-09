# webapp 항목 페이지에서 Wiki.js 문서 댓글을 읽고 쓰는 GraphQL 클라이언트
"""DB 접속 없이 동작하는 Wiki.js 댓글 연동 로직 — dho_webapp.py는 import 시점에 DB에 접속하므로
테스트 가능한 부분을 여기로 분리했다(wiki_refine.py와 같은 이유).

- 읽기: 인증 없이 호출한다(Wiki.js Guests 그룹에 read:pages/read:comments가 있음).
- 쓰기: webapp 댓글의 원본은 webapp DB `item_comments`이고(작성자 = webapp 계정, plan-webapp-comments.md),
  위키에는 댓글 전용 봇 계정(setup_wiki_comment_bot.py로 생성)이 사본을 올리고/고치고/지운다(sync_comment).
  페이지 id 조회와 사본 작성자 이름 변경은 wikidb를 직접 쓴다(WikiDb).
- 이미지: 댓글 입력칸에 붙여넣은 이미지를 봇 계정으로 문서별 에셋 폴더에 올린다(plan-comment-paste-image.md).
"""
import re
import threading
import time
from datetime import datetime, timedelta, timezone

import psycopg
import requests

LOCALE = "ko"
MIN_CONTENT_CHARS = 2  # Wiki.js가 2자 미만 댓글을 거절한다(CommentContentMissing)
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
# update/delete는 manage:comments 권한이 필요하다(작성자 본인인지는 보지 않음, Wiki.js models/comments.js)
UPDATE_MUTATION = (
    "mutation($id:Int!,$content:String!){ comments { update(id:$id, content:$content) "
    "{ responseResult { succeeded message } render } } }"
)
DELETE_MUTATION = "mutation($id:Int!){ comments { delete(id:$id) { responseResult { succeeded message } } } }"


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


def parse_time(iso: str | datetime | None) -> datetime | None:
    """Wiki.js의 ISO 시각 문자열(GraphQL 응답, wikidb 컬럼)을 aware datetime으로."""
    if isinstance(iso, datetime):
        return iso if iso.tzinfo else iso.replace(tzinfo=timezone.utc)
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def format_time(value: str | datetime | None) -> str:
    """Wiki.js의 UTC ISO 시각(또는 datetime)을 한국 시각 'YYYY-MM-DD HH:MM'으로."""
    dt = parse_time(value)
    if dt is None:
        return value or ""
    return dt.astimezone(KST).strftime("%Y-%m-%d %H:%M")


def wiki_author_name(name: str) -> str:
    """위키 사본의 작성자 이름 — webapp에서 쓴 댓글임을 표시한다."""
    return f"{name} (webapp)"


def merge_comments(webapp_rows: list[dict], wiki_list: list[dict] | None, mirrored_ids: set[int],
                   user_id: int | None) -> list[dict]:
    """webapp 댓글과 위키에서 직접 쓴 댓글을 시간순으로 합친다. 봇이 올린 사본(mirrored_ids)은 webapp
    댓글과 중복이라 뺀다. webapp 댓글은 위키 반영 전이면 render(html) 대신 원문(text)을 쓴다."""
    merged = [
        {
            "kind": "webapp",
            "id": r["id"],
            "author": r["author"],
            "created": format_time(r["created_at"]),
            "created_at": r["created_at"],
            "html": r["render_html"] if r["wiki_synced"] and r["render_html"] else None,
            "text": r["content"],
            "synced": bool(r["wiki_synced"]),
            "mine": user_id is not None and r["user_id"] == user_id,
        }
        for r in webapp_rows
    ]
    for c in wiki_list or []:
        if c["id"] not in mirrored_ids:
            merged.append({**c, "kind": "wiki", "mine": False})
    far_past = datetime.min.replace(tzinfo=timezone.utc)
    merged.sort(key=lambda c: c["created_at"] or far_past)
    return merged


def validate_content(content: str | None) -> str:
    text = (content or "").strip()
    if not text:
        raise CommentError("empty")
    if len(text) < MIN_CONTENT_CHARS:
        raise CommentError("too_short")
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
            "created_at": parse_time(c.get("createdAt")),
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

    def _mutate(self, mutation: str, variables: dict, field: str) -> dict:
        data = _gql(self.wikijs_url, mutation, variables, self._token())
        result = ((data.get("data") or {}).get("comments") or {}).get(field)
        if not result or not (result.get("responseResult") or {}).get("succeeded"):
            raise CommentError("failed", str((result or {}).get("responseResult") or data.get("errors")))
        return result

    def update_comment(self, comment_id: int, content: str) -> str:
        """위키 댓글 내용을 바꾸고 Wiki.js가 정리한 render HTML을 돌려준다."""
        result = self._mutate(UPDATE_MUTATION, {"id": comment_id, "content": validate_content(content)}, "update")
        return result.get("render") or ""

    def delete_comment(self, comment_id: int) -> None:
        self._mutate(DELETE_MUTATION, {"id": comment_id}, "delete")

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


class WikiDb:
    """webapp이 wikidb에 직접 하는 일 — 봇 권한(manage:pages 없음)으로 GraphQL로는 못 하거나 없는 기능."""

    def __init__(self, url: str | None):
        self.url = url

    def _run(self, sql: str, params: tuple):
        if not self.url:
            raise CommentError("not_configured")
        try:
            with psycopg.connect(self.url) as conn:
                return conn.execute(sql, params).fetchone()
        except psycopg.Error as e:
            raise CommentError("unavailable", str(e)) from e

    def page_id(self, category: str, item_id: int) -> int | None:
        """GraphQL pages.singleByPath는 manage:pages가 있어야 해서 wikidb에서 찾는다."""
        row = self._run('SELECT id FROM pages WHERE path = %s AND "localeCode" = %s',
                        (page_path(category, item_id), LOCALE))
        return row[0] if row else None

    def comment_exists(self, comment_id: int) -> bool:
        return self._run("SELECT 1 FROM comments WHERE id = %s", (comment_id,)) is not None

    def set_author(self, comment_id: int, name: str, email: str) -> str | None:
        """위키 사본의 작성자 이름/이메일을 바꾸고 render를 돌려준다(comments.list의 authorName은 name 컬럼).
        이메일은 authorEmail이 manage:system 전용이라 다른 사용자에겐 안 보인다."""
        row = self._run("UPDATE comments SET name = %s, email = %s WHERE id = %s RETURNING render",
                        (wiki_author_name(name), email, comment_id))
        return row[0] if row else None


def sync_comment(conn, comment_id: int, bot: BotClient, wiki: WikiDb) -> str:
    """webapp 댓글 하나를 위키 사본에 반영한다. conn은 autocommit + dict_row인 webapp DB 연결.

    돌려주는 값: "synced" | "deleted" | "busy"(다른 워커가 처리 중이거나 이미 없음) | CommentError 코드.
    여러 gunicorn 워커가 같은 댓글을 동시에 올리지 않게 행을 FOR UPDATE SKIP LOCKED로 잡고 한다.
    """
    with conn.transaction():
        row = conn.execute(
            "SELECT c.*, COALESCE(NULLIF(u.name, ''), split_part(u.email, '@', 1)) AS author, u.email "
            "FROM item_comments c JOIN users u ON u.id = c.user_id "
            "WHERE c.id = %s FOR UPDATE OF c SKIP LOCKED",
            (comment_id,),
        ).fetchone()
        if row is None:
            return "busy"
        if row["wiki_synced"] and row["deleted_at"] is None:
            return "synced"
        conn.execute("UPDATE item_comments SET sync_attempted_at = now() WHERE id = %s", (comment_id,))
        try:
            wid = row["wiki_comment_id"]
            if row["deleted_at"] is not None:
                if wid and wiki.comment_exists(wid):
                    bot.delete_comment(wid)
                conn.execute("DELETE FROM item_comments WHERE id = %s", (comment_id,))
                return "deleted"
            if wid and not wiki.comment_exists(wid):
                wid = None  # 위키에서 사본이 지워졌으면 다시 올린다
            if wid:
                render = bot.update_comment(wid, row["content"])
            else:
                page_id = wiki.page_id(row["category"], row["item_id"])
                if page_id is None:
                    raise CommentError("no_page")
                wid = bot.post_comment(page_id, row["content"])
                render = None
                # 이름 변경이 실패해도 다음 재시도 때 같은 댓글을 또 올리지 않도록 위키 id부터 남긴다
                conn.execute("UPDATE item_comments SET wiki_comment_id = %s WHERE id = %s", (wid, comment_id))
            created_render = wiki.set_author(wid, row["author"], row["email"])
            conn.execute(
                "UPDATE item_comments SET render_html = %s, wiki_synced = true WHERE id = %s",
                (render or created_render, comment_id),
            )
            return "synced"
        except CommentError as e:
            return e.code
