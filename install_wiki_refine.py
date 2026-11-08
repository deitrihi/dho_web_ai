#!/usr/bin/env python3
# Wiki.js 사이트 Body HTML 주입 설정에 "AI 다듬기" 스크립트(static/wiki_refine.js) 태그를 설치하는 스크립트
"""Wiki.js 관리자 → 테마 → 코드 주입(Body)에 webapp이 내려주는 static/wiki_refine.js와
static/wiki_paste_image.js(보기 페이지 댓글 입력칸 이미지 붙여넣기)를 <script> 태그로 넣는다. 표식 주석 사이 블록만 교체하므로 재실행해도 안전하고, 관리자가
직접 넣어둔 다른 주입 코드는 보존된다.

사용법
------
    python install_wiki_refine.py
    (DATABASE_URL, WIKIJS_URL, WIKI_ADMIN_EMAIL, WIKI_ADMIN_PASS, WEBAPP_PUBLIC_URL 환경변수 필요 —
     DATABASE_URL은 WikiClient를 가져오는 build_wikijs_pages.py가 import 시점에 읽어서 필요,
     WEBAPP_PUBLIC_URL은 브라우저가 webapp에 접속하는 주소, 예: https://dho.example.com)
"""
import os
import re

from build_wikijs_pages import WikiClient

WEBAPP_PUBLIC_URL = os.environ["WEBAPP_PUBLIC_URL"].rstrip("/")
BEGIN = "<!-- dho:wiki-refine begin -->"
END = "<!-- dho:wiki-refine end -->"

THEMING_QUERY = (
    "{ theming { config { theme iconset darkMode tocPosition injectCSS injectHead injectBody } } }"
)
THEMING_SET = """
mutation($theme:String!,$iconset:String!,$darkMode:Boolean!,$tocPosition:String,
         $injectCSS:String,$injectHead:String,$injectBody:String){
  theming {
    setConfig(theme:$theme, iconset:$iconset, darkMode:$darkMode, tocPosition:$tocPosition,
              injectCSS:$injectCSS, injectHead:$injectHead, injectBody:$injectBody) {
      responseResult { succeeded message }
    }
  }
}
"""


def main() -> None:
    client = WikiClient()
    config = client.gql(THEMING_QUERY)["data"]["theming"]["config"]
    # wiki_paste_image.js — 보기 페이지 댓글 입력칸 이미지 붙여넣기(편집기 쪽은 nginx가 따로 넣음)
    block = (
        f'{BEGIN}\n<script src="{WEBAPP_PUBLIC_URL}/static/wiki_refine.js" defer></script>\n'
        f'<script src="{WEBAPP_PUBLIC_URL}/static/wiki_paste_image.js" defer></script>\n{END}'
    )
    body = config.get("injectBody") or ""
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    new_body = pattern.sub(lambda _: block, body) if pattern.search(body) else f"{body.rstrip()}\n{block}".lstrip()
    if new_body == body:
        print("[wiki-refine] 이미 설치되어 있음 (변경 없음)")
        return
    result = client.gql(THEMING_SET, {**config, "injectBody": new_body})["data"]["theming"]["setConfig"]["responseResult"]
    if not result["succeeded"]:
        raise RuntimeError(f"테마 설정 저장 실패: {result['message']}")
    print(f"[wiki-refine] 설치 완료: {WEBAPP_PUBLIC_URL}/static/wiki_refine.js")


if __name__ == "__main__":
    main()
