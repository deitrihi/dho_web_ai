// PostgreSQL(구조화 데이터가 이관된 서빙 DB)을 조회하는 Text-to-SQL 도구 함수 모음
// (openwebui_tool_dho_sql.py의 6개 함수를 TypeScript로 그대로 포팅, 이후 Postgres로 전환)
import { createOpenAI } from "@ai-sdk/openai";
import { embed } from "ai";
import { Pool, types, type QueryResultRow } from "pg";

const EMBEDDING_MODEL = process.env.OPENAI_EMBEDDING_MODEL ?? "text-embedding-3-small";

// pg는 bigint(int8, COUNT/SUM 등의 기본 반환 타입)를 오버플로 방지 차원에서 기본적으로
// 문자열로 반환한다. run_sql이 임의의 집계 쿼리를 실행할 수 있는데, 문자열로 오면
// formatRow()의 콤마 포맷팅이 안 먹고 LLM의 숫자 연산도 꼬일 수 있다. 이 프로젝트의 값
// 범위(아이템 수/수량 등)는 Number.MAX_SAFE_INTEGER를 넘을 일이 없으므로 전역으로 숫자
// 변환하도록 오버라이드한다.
types.setTypeParser(20 /* int8 */, (val) => parseInt(val, 10));

const MAX_ROWS = Number(process.env.DHO_MAX_ROWS ?? 200);
// get_backlinks 전용: qty로 재정렬하기 전에 넉넉히 가져올 상한 / 정렬 후 최종 반환 상한
// (흔한 재료는 backlink가 수천 건까지 있어 무제한으로 가져오면 응답이 지나치게 커짐).
const RAW_ENTRY_FETCH_CAP = 500;
const ENTRY_OUTPUT_CAP = 50;

let pool: Pool | undefined;
function getPool(): Pool {
  if (!pool) pool = new Pool({ connectionString: process.env.DATABASE_URL });
  return pool;
}

async function query<T extends QueryResultRow = QueryResultRow>(
  sql: string,
  params: unknown[] = []
): Promise<T[]> {
  const result = await getPool().query<T>(sql, params);
  return result.rows;
}

function quoteIdent(identifier: string): string {
  return `"${identifier.replace(/"/g, '""')}"`;
}

// ---------------------------------------------------------------------------
// 정제 데이터(refined 스키마) — 웹앱 화면의 원본(plan-chat-refined.md). 크롤링 원본에서 만든 값에 웹앱 사용자
// 수정을 덮어쓴 것이라 챗봇도 이걸 읽는다. 아직 적재 전인 DB에서는 원본 파생 테이블을 그대로 쓴다.
// ---------------------------------------------------------------------------
type Ref = { category: string; item_id: number; name?: string | null };
type RefinedField = { name: string; type: string; column_type: string };

let refinedCheck: { at: number; ok: Promise<boolean> } | undefined;
async function refinedOn(): Promise<boolean> {
  // 재적재 중 잠깐 없을 수 있어 1분마다 다시 확인한다
  if (!refinedCheck || Date.now() - refinedCheck.at > 60_000) {
    refinedCheck = {
      at: Date.now(),
      ok: query<{ ok: boolean }>(
        `SELECT to_regclass('refined.search') IS NOT NULL AND to_regclass('refined.backlinks') IS NOT NULL
                AND to_regclass('refined.item_acquisitions') IS NOT NULL AND to_regclass('refined.npc_sales') IS NOT NULL AS ok`
      ).then((r) => r[0].ok),
    };
  }
  return refinedCheck.ok;
}

function isRef(v: unknown): v is Ref {
  return typeof v === "object" && v !== null && "item_id" in v && "category" in v;
}

function collectRefs(v: unknown, out: Ref[]): void {
  if (isRef(v)) out.push(v);
  else if (Array.isArray(v)) v.forEach((x) => collectRefs(x, out));
  else if (typeof v === "object" && v !== null) Object.values(v).forEach((x) => collectRefs(x, out));
}

// 참조의 이름은 원본 링크 글자일 수 있어('관석의 펜던트 1') 항목 이름(items_core)을 다시 읽는다
async function refNames(refs: Ref[]): Promise<Map<string, string>> {
  const keys = [...new Map(refs.map((r) => [`${r.category}:${r.item_id}`, r])).values()];
  if (keys.length === 0) return new Map();
  const rows = await query<{ category: string; item_id: number; name: string }>(
    `SELECT category, item_id, COALESCE(name, title) AS name FROM items_core
     WHERE (category, item_id) IN (SELECT * FROM unnest($1::text[], $2::int[]))`,
    [keys.map((k) => k.category), keys.map((k) => k.item_id)]
  );
  return new Map(rows.map((r) => [`${r.category}:${r.item_id}`, r.name]));
}

type Era = { 세기?: number; 기?: number; 특수?: string };

function isEras(v: unknown): v is Era[] {
  return (
    Array.isArray(v) &&
    v.length > 0 &&
    v.every((e) => typeof e === "object" && e !== null && ("세기" in e || "특수" in e))
  );
}

// [{세기, 기}] → '15세기 4·5기, 16세기 1기' (웹앱 표시와 같은 표기)
function formatEras(eras: Era[]): string {
  const parts = new Map<string | number, (number | undefined)[]>();
  for (const e of eras) {
    const k = e.특수 ?? e.세기 ?? "";
    parts.set(k, [...(parts.get(k) ?? []), e.기]);
  }
  return [...parts.entries()]
    .map(([k, v]) =>
      typeof k === "string" ? k : v.every((x) => x === undefined) ? `${k}세기` : `${k}세기 ${v.join("·")}기`
    )
    .join(", ");
}

// 정제 값을 모델이 읽기 쉽게 — 참조는 항목 이름, 시대는 '15세기 4·5기', 빈 값·거짓은 뺀다
function compact(v: unknown, names: Map<string, string>): unknown {
  if (v === null || v === undefined || v === "" || v === false) return undefined;
  if (isRef(v)) return names.get(`${v.category}:${v.item_id}`) ?? v.name ?? `${v.category}#${v.item_id}`;
  if (isEras(v)) return formatEras(v);
  if (Array.isArray(v)) {
    const list = v.map((x) => compact(x, names)).filter((x) => x !== undefined);
    return list.length ? list : undefined;
  }
  if (typeof v === "object") {
    const entries = Object.entries(v)
      .map(([k, x]) => [k, compact(x, names)] as const)
      .filter(([, x]) => x !== undefined);
    return entries.length ? Object.fromEntries(entries) : undefined;
  }
  return formatNumber(v);
}

// 정수로 저장된 단일 참조(→city 등)를 참조로 바꾼다
function fieldValue(value: unknown, field: RefinedField): unknown {
  const m = /^→(\w+)$/.exec(field.type);
  if (m && field.column_type === "integer" && typeof value === "number") return { category: m[1], item_id: value };
  return value;
}

function cityRef(rows: Record<string, unknown>[]): void {
  for (const r of rows) if (typeof r["도시"] === "number") r["도시"] = { category: "city", item_id: r["도시"] };
}

// 정제 테이블에서 한 항목의 상세 + 획득 방법(획득처·판매) — 값은 compact()로 이름·글자로 바꾼다
async function refinedItemDetail(category: string, itemId: number): Promise<Record<string, unknown> | null> {
  const exists = await query("SELECT 1 FROM refined.categories WHERE category = $1", [category]);
  if (exists.length === 0) return null;
  const fields = await query<RefinedField>(
    "SELECT name, type, column_type FROM refined.fields WHERE category = $1 ORDER BY position",
    [category]
  );
  const rows = await query(`SELECT * FROM refined.${quoteIdent(category)} WHERE item_id = $1`, [itemId]);
  if (!rows[0]) return null;
  const detail: Record<string, unknown> = {};
  for (const f of fields) detail[f.name] = fieldValue(rows[0][f.name], f);

  const acquisitions = await query<Record<string, unknown>>(
    `SELECT "종류", "출처", "상세", "채집 구분" FROM refined.item_acquisitions
     WHERE category = $1 AND item_id = $2 ORDER BY "순서"`,
    [category, itemId]
  );
  // 이 항목을 파는 NPC — 가격·교환 대가·구매 조건(발전도·투자)·시대까지
  const sales = await query<Record<string, unknown>>(
    `SELECT "판매자 이름" AS "판매자", "역할", "소속 도시" AS "도시", "거래 수단", "가격", "교환 대가", "수량",
            "구매 조건", "시대" FROM refined.npc_sales
     WHERE "품목 카테고리" = $1 AND "품목" = $2 ORDER BY "판매자", "순서" LIMIT $3`,
    [category, itemId, MAX_ROWS]
  );
  // 판매NPC·도시 자신이 파는 품목
  let sold: Record<string, unknown>[] = [];
  if (category === "sellerNpc") {
    sold = await query(
      `SELECT "품목 이름" AS "품목", "분류", "거래 수단", "가격", "교환 대가", "수량", "구매 조건", "시대"
       FROM refined.npc_sales WHERE "판매자" = $1 ORDER BY "순서" LIMIT $2`,
      [itemId, MAX_ROWS]
    );
  } else if (category === "city") {
    sold = await query(
      `SELECT "판매자 이름" AS "판매자", "역할", "품목 이름" AS "품목", "분류", "거래 수단", "가격", "교환 대가",
              "구매 조건", "시대" FROM refined.npc_sales WHERE "소속 도시" = $1
       ORDER BY "역할", "판매자", "순서" LIMIT $2`,
      [itemId, MAX_ROWS]
    );
  }
  cityRef(sales);

  const refs: Ref[] = [];
  collectRefs([detail, acquisitions, sales, sold], refs);
  const names = await refNames(refs);
  const out: Record<string, unknown> = { detail: compact(detail, names) ?? {} };
  // 판매 목록이 있으면 획득처의 '판매NPC' 줄(가격·조건 없음)은 겹쳐서 뺀다
  const acq = sales.length ? acquisitions.filter((a) => a["종류"] !== "판매NPC") : acquisitions;
  const how: Record<string, unknown> = {};
  if (acq.length) how["획득처"] = compact(acq, names);
  if (sales.length) how["판매"] = compact(sales, names);
  if (Object.keys(how).length) out["획득_방법"] = how;
  if (sold.length) {
    out["판매 품목"] = compact(sold, names);
    if (sold.length >= MAX_ROWS) out["판매 품목_잘림"] = `${MAX_ROWS}행에서 잘림 — run_sql로 refined.npc_sales를 직접 조회`;
  }
  return out;
}

// items_search(pg_trgm GIN 인덱스)로 name/title/description/raw_attrs 속성값까지
// 부분일치 검색한다. 트라이그램은 짧은 키워드일수록 정확도가 떨어지므로 3글자 미만은
// 기존과 동일하게 LIKE 방식으로 폴백한다.
const FTS_MIN_LENGTH = 3;

type ItemMatch = { category: string; item_id: number; name: string | null; title: string | null };

async function findMatchingItems(keyword: string, limit: number): Promise<ItemMatch[]> {
  if ([...keyword].length >= FTS_MIN_LENGTH) {
    const table = (await refinedOn()) ? "refined.search" : "items_search";
    return query<ItemMatch>(
      `SELECT category, item_id, name, title FROM ${table}
       WHERE search_text ILIKE $1
       -- 이름이 키워드와 같거나 키워드를 담은 항목을 먼저(정제 검색 글자는 표 내용까지 담아 다른 항목도 많이 걸린다)
       ORDER BY COALESCE(name, title) = $2 DESC, COALESCE(name, title) ILIKE $1 DESC,
                word_similarity($2, search_text) DESC
       LIMIT $3`,
      [`%${keyword}%`, keyword, limit]
    );
  }
  return query<ItemMatch>(
    `SELECT category, item_id, name, title FROM items_core
     WHERE name ILIKE $1 OR title ILIKE $1
     ORDER BY COALESCE(name, title) = $3 DESC, length(COALESCE(name, title)) LIMIT $2`,
    [`%${keyword}%`, limit, keyword]
  );
}

// item_id/row_index/position이나 "{라벨}_id" 외래키 컬럼은 수량이 아니라 식별자라서
// 콤마를 붙이면 "12,345" 같은 값처럼 오해할 수 있다 -> formatNumber 대상에서 제외한다.
const ID_LIKE_NAMES = new Set(["item_id", "row_index", "position"]);

// 숫자 값을 세자리마다 콤마를 넣은 문자열로 바꾼다. 숫자가 아니면 그대로 반환한다.
function formatNumber(value: unknown): unknown {
  return typeof value === "number" ? value.toLocaleString("en-US") : value;
}

function formatRow(row: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(row).map(([k, v]) => [
      k,
      ID_LIKE_NAMES.has(k) || k.endsWith("_id") ? v : formatNumber(v),
    ])
  );
}

// item_acquisition_*/item_transmutation_*/item_detail_list 공유 테이블에서 이 아이템의
// 획득처/변성연금 정보를 전부 모아 온다. 이 테이블들은 카테고리 전용 테이블(예: certificate)과
// 별도로 존재해서, item_id로 직접 조인하지 않으면 검색에서 누락되기 쉽다.
async function acquisitionInfo(category: string, itemId: number): Promise<Record<string, unknown[]>> {
  const sharedTables = await query<{ table_name: string }>(
    `SELECT table_name FROM information_schema.tables
     WHERE table_schema = 'public' AND (
       table_name LIKE 'item_acquisition_%' OR
       table_name LIKE 'item_transmutation_%' OR
       table_name = 'item_detail_list'
     )`
  );

  const info: Record<string, unknown[]> = {};
  for (const { table_name: table } of sharedTables) {
    const cols = await query<{ column_name: string }>(
      `SELECT column_name FROM information_schema.columns
       WHERE table_schema = 'public' AND table_name = $1`,
      [table]
    );
    const colNames = new Set(cols.map((c) => c.column_name));
    if (!colNames.has("category") || !colNames.has("item_id")) continue;
    const rows = await query(
      `SELECT * FROM ${quoteIdent(table)} WHERE category = $1 AND item_id = $2`,
      [category, itemId]
    );
    if (rows.length > 0) info[table] = rows;
  }
  return info;
}

export async function listCategories(): Promise<{ category: string; count: number }[]> {
  return query<{ category: string; count: number }>(
    "SELECT category, COUNT(*)::int as count FROM items_core GROUP BY category ORDER BY category"
  );
}

export async function getItemDetail(keyword: string): Promise<unknown[]> {
  const matches = await findMatchingItems(keyword, 10);

  return Promise.all(
    matches.map(async (m) => {
      const entry: Record<string, unknown> = { ...m };
      const descRows = await query<{ description: string | null }>(
        "SELECT description FROM items_core WHERE category = $1 AND item_id = $2",
        [m.category, m.item_id]
      );
      if (descRows[0]) entry.description = descRows[0].description;

      if (await refinedOn()) {
        const refined = await refinedItemDetail(m.category, m.item_id);
        if (refined) return { ...entry, ...refined };
      }

      const tableExists = await query(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = $1",
        [m.category]
      );
      if (tableExists.length > 0) {
        const rows = await query(
          `SELECT * FROM ${quoteIdent(m.category)} WHERE item_id = $1`,
          [m.item_id]
        );
        if (rows[0]) entry.detail = rows[0];
      }
      const acquisition = await acquisitionInfo(m.category, m.item_id);
      if (Object.keys(acquisition).length > 0) entry["획득_방법"] = acquisition;
      return entry;
    })
  );
}

export async function searchItems(keyword: string): Promise<unknown[]> {
  return findMatchingItems(keyword, 30);
}

// 요청 처리 시점(런타임)에 process.env를 읽어야 한다 — route.ts의 createOpenAI() 호출과
// 동일한 이유(모듈 최상단에서 만들면 Next.js가 빌드 타임 값을 인라인해버림).
export async function embedQuery(text: string): Promise<number[]> {
  const openai = createOpenAI({
    baseURL: process.env.OPENAI_API_BASE_URL,
    apiKey: process.env.OPENAI_API_KEY,
  });
  const { embedding } = await embed({
    model: openai.textEmbeddingModel(EMBEDDING_MODEL),
    value: text,
  });
  return embedding;
}

function vectorLiteral(vec: number[]): string {
  return `[${vec.join(",")}]`;
}

type SemanticMatch = {
  category: string;
  item_id: number;
  name: string | null;
  title: string | null;
  similarity: number;
};

// build_embeddings.py가 만든 item_embeddings(pgvector)에서 코사인 유사도로 가장 가까운
// 아이템을 찾는다. 정확한 이름을 모르거나 "~용도의 아이템", "~한 효과를 가진 스킬"처럼
// 개념/느낌으로 찾을 때 search_items/get_item_detail(정확한 이름 매칭)보다 유리하다.
export async function semanticSearchItems(text: string, limit = 10): Promise<SemanticMatch[]> {
  const embedding = await embedQuery(text);
  return query<SemanticMatch>(
    `SELECT ie.category, ie.item_id, ic.name, ic.title,
            1 - (ie.embedding <=> $1::vector) AS similarity
     FROM item_embeddings ie
     JOIN items_core ic ON ic.category = ie.category AND ic.item_id = ie.item_id
     ORDER BY ie.embedding <=> $1::vector
     LIMIT $2`,
    [vectorLiteral(embedding), limit]
  );
}

type WikiChunkMatch = {
  page_path: string;
  category: string | null;
  item_id: number | null;
  chunk_text: string;
  similarity: number;
};

// build_wiki_chunks.py가 만든 wiki_chunks(Wiki.js 페이지를 헤더 단위로 청킹한 벡터)에서
// 코사인 유사도로 가장 가까운 청크를 찾는다. Wiki.js는 사람이 직접 편집할 수 있는
// 콘텐츠(설명/가이드 등)까지 포함하므로 item_embeddings(구조화 데이터 전용)로는 못 찾는
// 질문에 보완적으로 쓴다. page_path가 "dho/<category>/<item_id>" 형식인 청크(카테고리
// 페이지 자동 생성분)는 items_core 원본 레코드를 함께 조인해서 반환한다 — 최종 답변의
// 사실 근거는 항상 이 grounded_item(DB 원본)을 우선하고, chunk_text는 참고/설명 보조로만
// 쓴다. category/item_id가 없는 청크(자유 위키 페이지, 예: 공략/개요 글)는 grounded_item이
// null이며 chunk_text 자체가 근거다.
export async function semanticSearchWiki(text: string, limit = 5): Promise<unknown[]> {
  const embedding = await embedQuery(text);
  const chunks = await query<WikiChunkMatch>(
    `SELECT page_path, category, item_id, chunk_text,
            1 - (embedding <=> $1::vector) AS similarity
     FROM wiki_chunks
     ORDER BY embedding <=> $1::vector
     LIMIT $2`,
    [vectorLiteral(embedding), limit]
  );

  return Promise.all(
    chunks.map(async (c) => {
      if (c.category === null || c.item_id === null) {
        return {
          page_path: c.page_path,
          chunk_text: c.chunk_text,
          similarity: c.similarity,
          grounded_item: null,
        };
      }
      const grounded = await query<{
        name: string | null;
        title: string | null;
        description: string | null;
      }>(
        "SELECT name, title, description FROM items_core WHERE category = $1 AND item_id = $2",
        [c.category, c.item_id]
      );
      return {
        page_path: c.page_path,
        category: c.category,
        item_id: c.item_id,
        chunk_text: c.chunk_text,
        similarity: c.similarity,
        grounded_item: grounded[0] ?? null,
      };
    })
  );
}

type RawLink = { category: string; item_id: number; text: string };
type RawCell = { text: string; links: RawLink[] };

// raw_tables 셀 텍스트("구입 발주서(카테고리 1) 5")에서 링크 자체의 표시 텍스트
// ("구입 발주서(카테고리 1)")를 뺀 나머지가 숫자만 남으면 그게 수량이다. 링크 텍스트가
// 앞부분과 정확히 일치하지 않거나(레이아웃이 다른 경우) 남는 텍스트가 숫자가 아니면
// 수량이 명시되지 않은 것으로 보고 null을 반환한다.
function extractQuantity(cellText: string, linkText: string): number | null {
  if (!cellText.startsWith(linkText)) return null;
  const suffix = cellText.slice(linkText.length).trim();
  return /^\d+$/.test(suffix) ? Number(suffix) : null;
}

// item_backlinks는 "누가 참조하는가"만 알려주고 수량은 없다(애초에 그런 개념이 없는
// 링크도 섞여 있어서). "종류/내용"(필요/보상 등) 표에서 온 backlink는 원본 raw_tables
// 셀 텍스트에 수량이 그대로 남아있으므로, 같은 (category,item_id,label) 키로 raw_tables를
// 찾아 대상 아이템 링크가 있는 셀에서 수량을 뽑아 entries에 붙여준다.
async function attachQuantities(
  sourceCategory: string,
  sourceLabel: string,
  entries: { source_item_id: number; name: string | null; title: string | null; source_label: string }[],
  target: { category: string; item_id: number }
): Promise<((typeof entries)[number] & { qty: number | null })[]> {
  const ids = [...new Set(entries.map((e) => e.source_item_id))];
  const tables = ids.length
    ? await query<{ item_id: number; rows_json: string }>(
        `SELECT item_id, rows_json FROM raw_tables
         WHERE category = $1 AND label = $2 AND item_id = ANY($3::int[])`,
        [sourceCategory, sourceLabel, ids]
      )
    : [];

  const qtyByItem = new Map<number, number>();
  for (const { item_id, rows_json } of tables) {
    if (qtyByItem.has(item_id)) continue;
    const rows = JSON.parse(rows_json) as RawCell[][];
    findQty: for (const row of rows) {
      for (const cell of row) {
        const link = cell.links.find(
          (l) => l.category === target.category && l.item_id === target.item_id
        );
        if (!link) continue;
        const qty = extractQuantity(cell.text, link.text);
        if (qty !== null) {
          qtyByItem.set(item_id, qty);
          break findQty;
        }
      }
    }
  }

  return entries.map((e) => ({ ...e, qty: qtyByItem.get(e.source_item_id) ?? null }));
}

// 이 아이템/조건을 다른 항목이 참조하는 곳(역방향 링크)을 찾는다 — 웹앱 상세 페이지의
// "이 항목을 참조하는 곳" 섹션과 같은 데이터(item_backlinks). "이 아이템을 보상으로 주는
// 퀘스트", "이 재료를 쓰는 레시피"처럼 "어떤 항목이 이걸 참조/포함하는가"를 묻는 질문은
// get_item_detail(정방향: 이 항목 자신의 획득처)로는 못 찾고 이 함수로 찾아야 한다.
// entries의 qty는 "종류/내용"(필요/보상 등) 표에서 온 backlink에서만 채워지고, 그 외
// (판매 NPC 목록 등 수량 개념이 없는 링크)는 null이다.
export async function getBacklinks(keyword: string): Promise<unknown[]> {
  const matches = await findMatchingItems(keyword, 10);
  // 정제 역링크 = 정제 참조 + 원본 링크(사용자가 그 자리를 안 고친 동안) — 라벨이 원본과 같아 수량 찾기도 그대로 된다
  const table = (await refinedOn()) ? "refined.backlinks" : "item_backlinks";

  return Promise.all(
    matches.map(async (m) => {
      const bySource = await query<{ source_category: string; count: number }>(
        `SELECT source_category, COUNT(*)::int as count FROM ${table}
         WHERE target_category = $1 AND target_item_id = $2
         GROUP BY source_category ORDER BY count DESC`,
        [m.category, m.item_id]
      );

      const backlinks = await Promise.all(
        bySource.map(async (g) => {
          const rawEntries = await query<{
            source_item_id: number;
            name: string | null;
            title: string | null;
            source_label: string;
          }>(
            `SELECT b.source_item_id, ic.name, ic.title, b.source_label FROM ${table} b
             JOIN items_core ic ON ic.category = b.source_category AND ic.item_id = b.source_item_id
             WHERE b.target_category = $1 AND b.target_item_id = $2 AND b.source_category = $3
             -- 수량(qty)순으로 최종 정렬해서 상위 ENTRY_OUTPUT_CAP개를 뽑아야 하므로,
             -- SQL 단계에서는 정렬 기준(qty)을 아직 몰라 source_item_id 순으로 넉넉히
             -- 가져온 뒤(RAW_ENTRY_FETCH_CAP) 아래에서 qty로 재정렬한다.
             ORDER BY b.source_item_id LIMIT $4`,
            [m.category, m.item_id, g.source_category, RAW_ENTRY_FETCH_CAP]
          );

          const byLabel = new Map<string, typeof rawEntries>();
          for (const e of rawEntries) {
            const list = byLabel.get(e.source_label) ?? [];
            list.push(e);
            byLabel.set(e.source_label, list);
          }
          const grouped = await Promise.all(
            [...byLabel.entries()].map(([label, list]) =>
              attachQuantities(g.source_category, label, list, {
                category: m.category,
                item_id: m.item_id,
              })
            )
          );
          const entries = grouped
            .flat()
            // qty가 있으면 큰 순서로("가장 많이 주는" 류 질문에 바로 답할 수 있게), qty가
            // 없는 항목(수량 개념이 없는 링크)은 뒤로 보낸다.
            .sort((a, b) => (b.qty ?? -1) - (a.qty ?? -1))
            .slice(0, ENTRY_OUTPUT_CAP);

          return { source_category: g.source_category, count: g.count, entries };
        })
      );

      return { category: m.category, item_id: m.item_id, name: m.name, title: m.title, backlinks };
    })
  );
}

// 해역/지역/문화권/도시 이름 키워드로 그 지역 도시들의 판매 NPC와 판매 품목을 한 번에 찾는다.
// "브리튼섬 주변에서 파는 기호품" 같은 지역 기준 판매처 질문용. city__판매 아이템은 수도(본거지)
// 교역품이 빠져 있어서 sellerNpc__판매 아이템을 기준으로 한다. 판매 NPC 장소("런던",
// "런던 런던 상인조합", "상트 페테르부르크")는 앞부분이 도시 이름이라, 장소와 같거나 장소의
// 앞부분과 일치하는 도시 중 이름이 가장 긴 것을 그 NPC의 도시로 본다. 키워드는 공백을 무시하고
// 비교한다("브리튼섬" = "브리튼 섬").
export async function findSellersByArea(
  areas: string[],
  itemCategory?: string
): Promise<
  { searched_cities: unknown[]; sales: unknown[]; truncated: boolean; note: string } | { error: string }
> {
  const patterns = areas.map((a) => `%${a.replace(/\s+/g, "")}%`);
  if (patterns.length === 0) return { error: "areas에 지역 키워드를 하나 이상 넣어주세요." };
  if (await refinedOn()) return findSellersByAreaRefined(areas, patterns, itemCategory);

  const cities = await query<{ city: string; 해역: string | null; 지역: string | null; 분류: string | null }>(
    `SELECT name AS city, "해역", "지역", "분류" FROM city
     WHERE replace(coalesce("해역", ''), ' ', '') ILIKE ANY($1)
        OR replace(coalesce("지역", ''), ' ', '') ILIKE ANY($1)
        OR replace(coalesce("문화", ''), ' ', '') ILIKE ANY($1)
        OR replace(name, ' ', '') ILIKE ANY($1)
     ORDER BY "해역", name`,
    [patterns]
  );
  if (cities.length === 0) return { error: `'${areas.join(", ")}'에 해당하는 도시를 찾지 못했습니다.` };

  const sales = await query(
    `SELECT c.name AS city, c."해역", n.name AS seller, n."장소" AS place,
            s."분류_text" AS item_category, s."아이템_text" AS item, s."가격_text" AS price,
            s."발전도_text" AS required_development, s."투자_text" AS required_investment,
            s."시대_text" AS era
     FROM "sellerNpc" n
     JOIN LATERAL (
       SELECT ci.name, ci."해역" FROM city ci
       WHERE n."장소" = ci.name OR n."장소" LIKE ci.name || ' %'
       ORDER BY length(ci.name) DESC LIMIT 1
     ) c ON true
     JOIN "sellerNpc__판매 아이템" s ON s.item_id = n.item_id
     WHERE c.name = ANY($1) AND ($2::text IS NULL OR s."분류_text" ILIKE $2)
     ORDER BY c."해역", c.name, n.name, s.row_index
     LIMIT $3`,
    [cities.map((c) => c.city), itemCategory ? `%${itemCategory}%` : null, MAX_ROWS + 1]
  );
  const truncated = sales.length > MAX_ROWS;
  return {
    searched_cities: cities,
    sales: sales.slice(0, MAX_ROWS).map((r) => formatRow(r as Record<string, unknown>)),
    truncated,
    note:
      "searched_cities는 조회 대상 도시 전체이며, 그 도시가 해당 품목을 판다는 뜻이 아니다. " +
      "실제로 파는 곳은 sales에 있는 행뿐이다." +
      (truncated
        ? ` sales가 ${MAX_ROWS}행에서 잘렸다(모든 판매 NPC의 품목 합계 기준) — item_category를 좁혀서 다시 조회해야 전체를 볼 수 있다.`
        : ""),
  };
}

// 정제 도시(해역·지역·문화권 참조)와 정제 판매 목록(refined.npc_sales — 판매NPC의 '소속 도시'가 이미 정해져 있음)으로 찾는다
async function findSellersByAreaRefined(
  areas: string[],
  patterns: string[],
  itemCategory?: string
): Promise<{ searched_cities: unknown[]; sales: unknown[]; truncated: boolean; note: string } | { error: string }> {
  const cities = await query<{ item_id: number; city: string; 해역: string | null; 지역: string | null; 문화권: string | null; 도시_종류: string | null }>(
    `SELECT c.item_id, ic.name AS city, s.name AS "해역", r.name AS "지역", cu.name AS "문화권", c."도시 종류" AS "도시_종류"
     FROM refined.city c
     JOIN items_core ic ON ic.category = 'city' AND ic.item_id = c.item_id
     LEFT JOIN items_core s ON s.category = 'sea' AND s.item_id = c."해역"
     LEFT JOIN items_core r ON r.category = 'region' AND r.item_id = c."지역"
     LEFT JOIN items_core cu ON cu.category = 'culture' AND cu.item_id = c."문화권"
     WHERE replace(coalesce(s.name, ''), ' ', '') ILIKE ANY($1)
        OR replace(coalesce(r.name, ''), ' ', '') ILIKE ANY($1)
        OR replace(coalesce(cu.name, ''), ' ', '') ILIKE ANY($1)
        OR replace(ic.name, ' ', '') ILIKE ANY($1)
     ORDER BY s.name, ic.name`,
    [patterns]
  );
  if (cities.length === 0) return { error: `'${areas.join(", ")}'에 해당하는 도시를 찾지 못했습니다.` };

  const sales = await query<Record<string, unknown>>(
    `SELECT ic.name AS city, n."판매자 이름" AS seller, n."역할" AS role, n."분류" AS item_category,
            n."품목 이름" AS item, n."거래 수단" AS currency, n."가격" AS price, n."교환 대가" AS exchange_cost,
            n."구매 조건" AS purchase_condition, n."시대" AS era
     FROM refined.npc_sales n
     JOIN items_core ic ON ic.category = 'city' AND ic.item_id = n."소속 도시"
     WHERE n."소속 도시" = ANY($1) AND ($2::text IS NULL OR n."분류" ILIKE $2)
     ORDER BY ic.name, n."판매자", n."순서"
     LIMIT $3`,
    [cities.map((c) => c.item_id), itemCategory ? `%${itemCategory}%` : null, MAX_ROWS + 1]
  );
  const truncated = sales.length > MAX_ROWS;
  const names = new Map<string, string>();
  return {
    searched_cities: cities.map((c) => ({
      city: c.city, 해역: c.해역, 지역: c.지역, 문화권: c.문화권, 도시_종류: c.도시_종류,
    })),
    sales: sales.slice(0, MAX_ROWS).map((r) => compact(r, names)),
    truncated,
    note:
      "searched_cities는 조회 대상 도시 전체이며, 그 도시가 해당 품목을 판다는 뜻이 아니다. " +
      "실제로 파는 곳은 sales에 있는 행뿐이다. currency가 두캇이 아니면 exchange_cost가 그 화폐로 낸 값이다. " +
      "purchase_condition은 구매에 필요한 도시 발전도·투자액이다." +
      (truncated
        ? ` sales가 ${MAX_ROWS}행에서 잘렸다(모든 판매 NPC의 품목 합계 기준) — item_category를 좁혀서 다시 조회해야 전체를 볼 수 있다.`
        : ""),
  };
}

// 정제 테이블은 'refined.<이름>'으로 먼저 보여준다(웹앱 화면의 원본 — 원본 테이블보다 값이 깨끗하고 사용자 수정이 반영됨)
export async function findTables(keyword: string): Promise<string[]> {
  const rows = await query<{ table_name: string }>(
    `SELECT CASE WHEN table_schema = 'refined' THEN 'refined.' || table_name ELSE table_name END AS table_name
     FROM information_schema.tables
     WHERE table_schema IN ('public', 'refined') AND lower(table_name) LIKE $1
     ORDER BY table_schema = 'refined' DESC, table_name`,
    [`%${keyword.toLowerCase()}%`]
  );
  return rows.map((r) => r.table_name);
}

function splitTableName(tableName: string): { schema: string; table: string } {
  return tableName.startsWith("refined.")
    ? { schema: "refined", table: tableName.slice("refined.".length).replace(/^"(.*)"$/, "$1") }
    : { schema: "public", table: tableName };
}

export async function getTableSchema(
  tableName: string
): Promise<{ create_table: string; sample_rows: unknown[] } | { error: string }> {
  const { schema, table } = splitTableName(tableName);
  const cols = await query<{ column_name: string; data_type: string; is_nullable: "YES" | "NO" }>(
    `SELECT column_name, data_type, is_nullable FROM information_schema.columns
     WHERE table_schema = $1 AND table_name = $2 ORDER BY ordinal_position`,
    [schema, table]
  );
  if (cols.length === 0) return { error: `table '${tableName}' not found` };

  // Postgres엔 SQLite의 sqlite_master.sql 같은 원본 CREATE TABLE 텍스트가 없어서
  // information_schema.columns로부터 동등한 형태를 재구성한다.
  const columnLines = cols.map(
    (c) => `  ${quoteIdent(c.column_name)} ${c.data_type}${c.is_nullable === "NO" ? " NOT NULL" : ""}`
  );
  const qualified = schema === "public" ? quoteIdent(table) : `${schema}.${quoteIdent(table)}`;
  const create_table = `CREATE TABLE ${qualified} (\n${columnLines.join(",\n")}\n)`;
  const sample_rows = await query(`SELECT * FROM ${qualified} LIMIT 3`);
  return { create_table, sample_rows };
}

export async function runSql(
  sqlText: string
): Promise<{ row_count: number; rows: unknown[] } | { error: string }> {
  const stripped = sqlText.trim().replace(/;+$/, "");
  if (!stripped.toLowerCase().startsWith("select")) {
    return { error: "SELECT 문만 실행할 수 있습니다." };
  }
  try {
    const rows = await query(`SELECT * FROM (${stripped}) AS sub LIMIT $1`, [MAX_ROWS]);
    return { row_count: rows.length, rows: rows.map((r) => formatRow(r as Record<string, unknown>)) };
  } catch (e) {
    return { error: e instanceof Error ? e.message : String(e) };
  }
}
