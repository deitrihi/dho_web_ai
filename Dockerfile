# dho_webapp.py 배포용 Dockerfile (Flask + gunicorn, NAS docker-compose에서 사용)
# DB는 PostgreSQL(postgres 서비스)이라 이미지에 안 담고 DATABASE_URL로 접속한다.
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY dho_webapp.py pg_conn.py build_structured_db.py ./
COPY templates/ ./templates/
COPY static/ ./static/

# webapp이 항목 저장 후 백그라운드 스레드에서 서브프로세스로 순서대로 재실행하는
# 파생 테이블/임베딩/Wiki.js 문서 생성 스크립트들 (run_pipeline_async, dho_webapp.py)
COPY build_backlinks.py build_acquisition.py materialize_generic.py materialize_cannon.py \
     materialize_recipe.py materialize_consumable.py materialize_tarotcard.py \
     build_search_index.py build_embeddings.py build_wikijs_pages.py build_wiki_chunks.py ./

EXPOSE 5050
CMD ["gunicorn", "--bind", "0.0.0.0:5050", "--workers", "2", "dho_webapp:app"]
