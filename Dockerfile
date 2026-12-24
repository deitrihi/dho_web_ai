# dho_webapp.py 배포용 Dockerfile (Flask + gunicorn, NAS docker-compose에서 사용)
# DB는 PostgreSQL(postgres 서비스)이라 이미지에 안 담고 DATABASE_URL로 접속한다.
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# /import가 탭 UI 뒤에 숨은 데이터(scrape_hidden_tabs.py)를 즉석에서 수집할 때 쓰는
# 헤드리스 브라우저. --with-deps로 apt 시스템 의존성까지 같이 설치한다(Chromium이라
# 이미지가 수백MB 커짐 — /import에서 숨은 탭이 있는 항목을 등록할 때만 실제로 씀).
RUN playwright install --with-deps chromium

COPY dho_webapp.py pg_conn.py build_structured_db.py scrape_hidden_tabs.py wiki_refine.py wiki_comments.py setup_wiki_comment_bot.py migrate_wiki_bot_comments.py fix_ship_skill_headers.py ship_material_order.py ship_list_filter.py ssjoy_html.py job_list_filter.py list_filter.py compare.py completion.py goal_guide.py produce_cargo.py field_map.py field_maps.json sea_distances.json sea_paths.json ./
COPY templates/ ./templates/
COPY static/ ./static/

# webapp이 항목 저장 후 백그라운드 스레드에서 서브프로세스로 순서대로 재실행하는
# 파생 테이블/임베딩/Wiki.js 문서 생성 스크립트들 (run_pipeline_async, dho_webapp.py)
COPY build_backlinks.py build_acquisition.py materialize_generic.py materialize_cannon.py \
     materialize_recipe.py materialize_consumable.py materialize_tarotcard.py \
     build_search_index.py build_embeddings.py build_wikijs_pages.py build_wiki_chunks.py ./

# 정제 데이터(웹앱 화면의 원본) — webapp이 수정 화면에서 쓰는 변환기(refined_edit, refined_db, schema_draft), 검색·역링크(refined_index)와
# 원본이 바뀐 뒤 파이프라인 마지막 단계로 도는 재적재 스크립트(build_refined_all → 그룹별 build/draft) (plan-refined-source.md)
COPY schema_draft.py refined_db.py refined_edit.py refined_index.py build_refined_all.py \
     build_refined_world.py build_refined_npc.py build_refined_item.py build_refined_ship.py \
     build_refined_person.py build_refined_adventure.py \
     draft_world_schema.py draft_npc_schema.py draft_item_schema.py draft_ship_schema.py \
     draft_person_schema.py draft_adventure_schema.py quest_route.py ./

# 해역조사 경로(외부 데이터) — build_refined_all 마지막 단계가 refined.sea_survey로 다시 적재한다
COPY build_sea_survey.py ./
COPY sea_survey/links.csv ./sea_survey/

EXPOSE 5050
# --timeout: /wiki/refine이 DeepSeek 응답을 기다리는 동안(긴 문서는 1분 이상) gunicorn 기본
# 30초에 워커가 죽지 않게 늘림 — wiki_refine.call_deepseek의 timeout(180초)보다 길게.
CMD ["gunicorn", "--bind", "0.0.0.0:5050", "--workers", "2", "--timeout", "200", "dho_webapp:app"]
