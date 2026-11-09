#!/usr/bin/env python3
# webapp에서 위키 댓글을 대신 올릴 Wiki.js 봇 그룹·계정을 만드는 1회성 설정 스크립트
"""관리자 계정으로 Wiki.js에 접속해서 다음을 만든다(이미 있으면 그대로 둔다 — 여러 번 실행해도 됨).

- 그룹 "댓글봇": 전체 경로에 read:pages, read:comments, write:comments, manage:comments, read:assets, write:assets만 허용
- 사용자 WIKI_COMMENT_BOT_EMAIL / WIKI_COMMENT_BOT_PASS (local 로그인, 그룹 "댓글봇")

사용법
------
    python setup_wiki_comment_bot.py
    (WIKIJS_URL, WIKI_ADMIN_EMAIL, WIKI_ADMIN_PASS, WIKI_COMMENT_BOT_EMAIL, WIKI_COMMENT_BOT_PASS 환경변수 필요)
"""
import os
import sys

import requests

sys.stdout.reconfigure(encoding="utf-8")

WIKIJS_URL = os.environ.get("WIKIJS_URL", "http://localhost:3001")
GROUP_NAME = "댓글봇"
BOT_NAME = "webapp 댓글봇"
# read/write:assets — 댓글 입력칸에 붙여넣은 이미지 업로드(plan-comment-paste-image.md)
# manage:comments — webapp 댓글을 고치거나 지울 때 위키 사본도 고친다(Wiki.js comments.update/delete가
# 작성자 본인이어도 이 권한을 요구함, plan-webapp-comments.md)
ROLES = ["read:pages", "read:comments", "write:comments", "manage:comments", "read:assets", "write:assets"]


def gql(query: str, variables: dict | None = None, token: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    r = requests.post(f"{WIKIJS_URL}/graphql", json={"query": query, "variables": variables or {}},
                      headers=headers, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        raise RuntimeError(f"GraphQL 오류: {data['errors']}")
    return data["data"]


def check(result: dict, what: str) -> None:
    if not result["responseResult"]["succeeded"]:
        raise RuntimeError(f"{what} 실패: {result['responseResult']['message']}")


def main() -> None:
    bot_email = os.environ["WIKI_COMMENT_BOT_EMAIL"]
    bot_pass = os.environ["WIKI_COMMENT_BOT_PASS"]

    login = gql(
        'mutation($u:String!,$p:String!){ authentication { login(username:$u, password:$p, strategy:"local") '
        "{ responseResult { succeeded message } jwt } } }",
        {"u": os.environ["WIKI_ADMIN_EMAIL"], "p": os.environ["WIKI_ADMIN_PASS"]},
    )["authentication"]["login"]
    check(login, "관리자 로그인")
    token = login["jwt"]

    groups = gql("{ groups { list { id name } } }", token=token)["groups"]["list"]
    group = next((g for g in groups if g["name"] == GROUP_NAME), None)
    if group is None:
        created = gql(
            "mutation($n:String!){ groups { create(name:$n) { responseResult { succeeded message } group { id } } } }",
            {"n": GROUP_NAME}, token,
        )["groups"]["create"]
        check(created, "그룹 생성")
        group_id = created["group"]["id"]
        print(f"그룹 생성: {GROUP_NAME} (id={group_id})")
    else:
        group_id = group["id"]
        print(f"그룹 있음: {GROUP_NAME} (id={group_id})")

    # 새로 만든 그룹은 기본 권한이 넓으므로 매번 최소 권한으로 덮어쓴다
    updated = gql(
        "mutation($id:Int!,$n:String!,$perms:[String]!,$rules:[PageRuleInput]!){ groups { "
        'update(id:$id, name:$n, redirectOnLogin:"/", permissions:$perms, pageRules:$rules) '
        "{ responseResult { succeeded message } } } }",
        {
            "id": group_id, "n": GROUP_NAME, "perms": ROLES,
            "rules": [{"id": "comment-bot", "deny": False, "match": "START", "roles": ROLES, "path": "", "locales": []}],
        },
        token,
    )["groups"]["update"]
    check(updated, "그룹 권한 설정")

    users = gql("query($q:String!){ users { search(query:$q) { id email } } }", {"q": bot_email}, token)["users"]["search"]
    if any(u["email"].lower() == bot_email.lower() for u in users):
        print(f"봇 계정 있음: {bot_email}")
    else:
        created = gql(
            "mutation($e:String!,$n:String!,$p:String!,$g:[Int]!){ users { create(email:$e, name:$n, passwordRaw:$p, "
            'providerKey:"local", groups:$g, mustChangePassword:false, sendWelcomeEmail:false) '
            "{ responseResult { succeeded message } } } }",
            {"e": bot_email, "n": BOT_NAME, "p": bot_pass, "g": [group_id]}, token,
        )["users"]["create"]
        check(created, "봇 계정 생성")
        print(f"봇 계정 생성: {bot_email}")

    bot_login = gql(
        'mutation($u:String!,$p:String!){ authentication { login(username:$u, password:$p, strategy:"local") '
        "{ responseResult { succeeded message } } } }",
        {"u": bot_email, "p": bot_pass},
    )["authentication"]["login"]
    check(bot_login, "봇 계정 로그인 확인")
    print("완료 — 봇 계정 로그인 확인됨")


if __name__ == "__main__":
    main()
