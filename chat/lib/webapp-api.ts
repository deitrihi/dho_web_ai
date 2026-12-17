// 웹앱 /api/v1 계산 API(비교·생산·퀘스트 동선)를 챗봇 도구로 부르고, 2단계 답변 모델에 넘길 만큼 결과를 줄이는 함수 모음
import { logError } from "@/lib/error-log";

const TIMEOUT_MS = 30_000;
// 2단계(deepseek) system에 JSON으로 붙는다 — 이보다 길면 잘라서 넘긴다
const MAX_CHARS = 60_000;

// 지도·화면 선택지처럼 답변에 쓰지 않는 큰 값(웹앱 화면 전용)
const DROP_KEYS = new Set([
  "route_map", "map", "map_xy", "point_map", "maps", "tiles",
  "start_options", "report_options", "material_groups", "buy_options", "buy_pins", "join_pins", "productions",
  "hidden_have", "has_storage_goods", "cart", "slot_caps", "stop_penalty", "combo_max",
  "have_input", "have_given", "position", "orig", "links",
]);

type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
type Obj = { [key: string]: Json };
export type ApiResult = Json | { error: string };

function isObj(v: unknown): v is Obj {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

async function callApi(path: string, params: [string, string][]): Promise<ApiResult> {
  // 런타임 환경변수는 요청 처리 시점에 읽는다(route.ts의 createOpenAI 주석 참고)
  const base = (process.env.WEBAPP_INTERNAL_URL ?? "http://localhost:5050").replace(/\/$/, "");
  const key = process.env.DHO_CHAT_API_KEY;
  if (!key) return { error: "웹앱 계산 API 키(DHO_CHAT_API_KEY)가 설정되지 않아 계산 도구를 쓸 수 없습니다." };
  const query = params.length ? `?${new URLSearchParams(params)}` : "";
  try {
    const res = await fetch(`${base}/api/v1${path}${query}`, {
      headers: { Authorization: `Bearer ${key}` },
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    const body = (await res.json().catch(() => null)) as Json;
    if (!res.ok) {
      const message = isObj(body) && typeof body.error === "string" ? body.error : `HTTP ${res.status}`;
      if (res.status >= 500 || res.status === 401) {
        logError(new Error(`webapp API ${path} ${res.status}: ${message}`), { route: "/api/chat", phase: "webapp-api" });
      }
      return { error: `웹앱 계산 API 오류(${res.status}): ${message}` };
    }
    return body;
  } catch (error) {
    logError(error, { route: "/api/chat", phase: "webapp-api", path });
    return { error: `웹앱 계산 API에 연결하지 못했습니다: ${error instanceof Error ? error.message : String(error)}` };
  }
}

// 화면 전용 키를 빼고, 글자+링크 칸({text, links})은 글자만 남긴다
export function compact(value: Json): Json {
  if (Array.isArray(value)) return value.map(compact);
  if (!isObj(value)) return value;
  const keys = Object.keys(value);
  if (typeof value.text === "string" && keys.every((k) => k === "text" || k === "links" || k === "orig")) {
    return value.text;
  }
  const out: Obj = {};
  for (const k of keys) if (!DROP_KEYS.has(k)) out[k] = compact(value[k]);
  return out;
}

function limit(value: Json): ApiResult {
  const text = JSON.stringify(value);
  if (text.length <= MAX_CHARS) return value;
  return {
    truncated: true,
    note: `결과가 길어 앞 ${MAX_CHARS.toLocaleString()}자만 담았습니다(JSON이 중간에 끊김).`,
    partial: text.slice(0, MAX_CHARS),
  };
}

function asList(v: Json | undefined): Json[] {
  return Array.isArray(v) ? v : [];
}

function names(v: Json | undefined, key: string): Json[] {
  return asList(v).map((x) => (isObj(x) ? (x[key] ?? null) : x));
}

// ---- 비교 ----

// 비교표 칸(줄 목록 → 조각 목록)을 "조각 조각 / 다음 줄" 한 줄 글자로
function cellText(cell: Json): Json {
  if (!Array.isArray(cell)) return cell;
  return cell.map((line) => (Array.isArray(line) ? line.join(" ") : String(line))).join(" / ");
}

export async function compareItems(
  items: { category: string; item_id: number }[],
  materials?: { ship_id: number; material_id: number }[]
): Promise<ApiResult> {
  const params: [string, string][] = [["items", items.map((i) => `${i.category}:${i.item_id}`).join(",")]];
  if (materials?.length) params.push(["materials", materials.map((m) => `${m.ship_id}:${m.material_id}`).join(",")]);
  const data = await callApi("/compare", params);
  if (!isObj(data) || "error" in data) return data;
  const c = compact(data) as Obj;
  return limit({
    items: asList(c.items).map((it) =>
      isObj(it) ? { category: it.category, item_id: it.item_id, name: it.name, category_label: it.category_label,
                    ...(it.material ? { material: it.material } : {}) } : it
    ),
    sections: asList(c.sections).map((s) =>
      isObj(s) ? { title: s.title, rows: asList(s.rows).map((r) =>
        isObj(r) ? { ...r, cells: asList(r.cells).map(cellText) } : r) } : s
    ),
  });
}

// ---- 생산 ----

export type ProductionOptions = {
  start?: string;
  end?: string;
  sources?: { material_key: string; source: string }[];
  have?: { material_key: string; qty: number }[];
  skip?: string[];
  slots?: number[];
};

function productionParams(o: ProductionOptions): [string, string][] {
  const p: [string, string][] = [];
  if (o.start) p.push(["start", o.start]);
  if (o.end) p.push(["end", o.end]);
  for (const s of o.sources ?? []) p.push([`src_${s.material_key}`, s.source]);
  for (const h of o.have ?? []) p.push([`have_${h.material_key}`, String(h.qty)]);
  for (const k of o.skip ?? []) p.push(["skip", k]);
  (o.slots ?? []).slice(0, 4).forEach((cap, i) => p.push([`slot${i + 1}`, String(cap)]));
  return p;
}

// 재료 트리 노드의 판매처는 빼고(구매 목록 purchases에 같은 판매처가 있다) 하위 재료를 따라간다
function compactTree(nodes: Json | undefined): Json[] {
  return asList(nodes).map((n) => {
    if (!isObj(n)) return n;
    const { sellers: _sellers, children, recipe, ...rest } = n;
    void _sellers;
    return {
      ...rest,
      ...(isObj(recipe) ? { recipe: { item_id: recipe.item_id, name: recipe.name, npcs: recipe.npcs } } : {}),
      children: children == null ? null : compactTree(children),
    };
  });
}

// 동선 정류지 — 구매는 재료 이름·수량·그 도시 판매자만, 생산은 레시피 이름·횟수·생산 NPC만
function compactRoute(route: Json | undefined): Json {
  if (!isObj(route)) return route ?? null;
  return {
    ...route,
    stops: asList(route.stops).map((s) => {
      if (!isObj(s)) return s;
      const { city: _city, buys, produces, ...rest } = s;
      void _city;
      return {
        ...rest,
        buys: asList(buys).map((b) => {
          const p = isObj(b) && isObj(b.purchase) ? b.purchase : {};
          return { key: p.key ?? null, name: p.name ?? null, total: p.total ?? null,
                   sellers: names(isObj(b) ? b.sellers : [], "seller_npc") };
        }),
        produces: asList(produces).map((p) =>
          isObj(p) ? { recipe: isObj(p.recipe) ? p.recipe.name : null, crafts: p.crafts ?? null,
                       npcs: names(p.npcs, "npc") } : p),
      };
    }),
    no_seller: asList(route.no_seller).map((p) => (isObj(p) ? { key: p.key, name: p.name, total: p.total } : p)),
  };
}

function compactProduction(data: Obj): ApiResult {
  const c = compact(data) as Obj;
  const out: Obj = { ...c, route: compactRoute(c.route) };
  if ("tree" in c) out.tree = compactTree(c.tree);
  if ("entries" in c) {
    out.entries = asList(c.entries).map((e) => (isObj(e) ? { ...e, tree: compactTree(e.tree) } : e));
  }
  return limit(out);
}

export async function planRecipeProduction(
  recipeId: number,
  count: number,
  fill: boolean,
  options: ProductionOptions
): Promise<ApiResult> {
  const params: [string, string][] = [["count", String(count)], ...productionParams(options)];
  if (fill) params.push(["fill", "1"]);
  const data = await callApi(`/recipes/${recipeId}/produce`, params);
  return isObj(data) && !("error" in data) ? compactProduction(data) : data;
}

export async function planMultiProduction(
  recipes: { recipe_id: number; count: number }[],
  options: ProductionOptions
): Promise<ApiResult> {
  const params: [string, string][] = [
    ["items", recipes.map((r) => r.recipe_id).join(",")],
    ...recipes.map((r): [string, string] => [`count_${r.recipe_id}`, String(r.count)]),
    ...productionParams(options),
  ];
  const data = await callApi("/produce", params);
  return isObj(data) && !("error" in data) ? compactProduction(data) : data;
}

// ---- 퀘스트 동선 ----

export async function getQuestRoute(
  questIds: number[],
  returnToClient: boolean,
  reportCity?: string
): Promise<ApiResult> {
  const combo = questIds.length > 1 || returnToClient || !!reportCity;
  const data = combo
    ? await callApi("/quests/route", [
        ["items", questIds.join(",")],
        ...(returnToClient ? [["return", "1"] as [string, string]] : []),
        ...(reportCity ? [["report", reportCity] as [string, string]] : []),
      ])
    : await callApi(`/quests/${questIds[0]}/route`, []);
  if (!isObj(data) || "error" in data) return data;
  const c = compact(data) as Obj;
  if (combo) {
    // 퀘스트별 공략(guides)의 정류지는 합친 stops와 겹치므로 퀘스트 정보·준비물만 남긴다
    c.guides = asList(c.guides).map((g) =>
      isObj(g) ? { quest: g.quest, purchases: g.purchases, mode: g.mode } : g);
    if (reportCity && !returnToClient && !c.report) {
      c.note = `보고 도시 목록에서 찾지 못한 이름: ${reportCity}. 보고 정류지 없이 계산했습니다.`;
    }
  }
  return limit(c);
}
