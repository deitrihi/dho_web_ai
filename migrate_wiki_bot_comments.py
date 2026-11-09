#!/usr/bin/env python3
# 봇 계정이 위키에 직접 올렸던 webapp 댓글을 webapp item_comments(원본)로 옮기는 1회성 이전 스크립트
"""2026-11-08~09에는 webapp 댓글이 위키 댓글 그 자체였다(봇이 올리고 wikidb에서 이름만 사용자로 바꿈).
이제 원본은 webapp `item_comments`라서(plan-webapp-comments.md) 그 댓글들을 옮겨 쓴 사람이 수정/삭제할 수
있게 한다. 위키 댓글은 그대로 두고 webapp 행의 위키 사본으로 연결하며, 위키 작성자 이름은
`이름 (webapp)`으로 바꾼다. wiki_comment_id UNIQUE라 여러 번 실행해도 된다.

사용법
------
    python migrate_wiki_bot_comments.py [--dry-run]
    (DATABASE_URL, WIKI_DATABASE_URL, WIKI_COMMENT_BOT_EMAIL 환경변수 필요 — webapp 컨테이너엔 다 있음)
"""
import os
import sys

import psycopg
from psycopg.rows import dict_row

import wiki_comments

sys.stdout.reconfigure(encoding="utf-8")


def main() -> None:
    dry_run = "--dry-run" in sys.argv
    bot_email = os.environ["WIKI_COMMENT_BOT_EMAIL"]
    with psycopg.connect(os.environ["WIKI_DATABASE_URL"], row_factory=dict_row) as wconn, \
            psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        rows = wconn.execute(
            'SELECT c.id, c.content, c.render, c.email, c."createdAt", c."updatedAt", p.path '
            'FROM comments c JOIN pages p ON p.id = c."pageId" JOIN users u ON u.id = c."authorId" '
            'WHERE lower(u.email) = lower(%s) AND p."localeCode" = %s AND p.path LIKE %s ORDER BY c.id',
            (bot_email, wiki_comments.LOCALE, "dho/%/%"),
        ).fetchall()
        print(f"봇이 쓴 위키 댓글 {len(rows)}건")
        moved = skipped = 0
        for r in rows:
            _, category, item_id = r["path"].split("/", 2)
            user = conn.execute(
                "SELECT id, COALESCE(NULLIF(name, ''), split_part(email, '@', 1)) AS author "
                "FROM users WHERE lower(email) = lower(%s)",
                (r["email"] or "",),
            ).fetchone()
            if user is None or not item_id.isdigit():
                print(f"  건너뜀 wiki#{r['id']} {r['path']} — webapp 사용자 없음({r['email']})")
                skipped += 1
                continue
            created = wiki_comments.parse_time(r["createdAt"])
            updated = wiki_comments.parse_time(r["updatedAt"]) or created
            print(f"  wiki#{r['id']} {r['path']} → {user['author']}")
            if dry_run:
                continue
            inserted = conn.execute(
                "INSERT INTO item_comments (category, item_id, user_id, content, render_html, wiki_comment_id, "
                "wiki_synced, created_at, updated_at) VALUES (%s, %s, %s, %s, %s, %s, true, %s, %s) "
                "ON CONFLICT (wiki_comment_id) DO NOTHING RETURNING id",
                (category, int(item_id), user["id"], r["content"], r["render"], r["id"], created, updated),
            ).fetchone()
            conn.commit()
            wconn.execute("UPDATE comments SET name = %s WHERE id = %s",
                          (wiki_comments.wiki_author_name(user["author"]), r["id"]))
            wconn.commit()
            moved += inserted is not None
        print(f"이전 {moved}건, 건너뜀 {skipped}건{' (dry-run)' if dry_run else ''}")


if __name__ == "__main__":
    main()
