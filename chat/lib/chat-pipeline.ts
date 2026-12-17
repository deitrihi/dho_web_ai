// 챗봇 답변 파이프라인 — 1단계(gpt-5-mini가 도구로 자료 수집)와 2단계(deepseek가 답 작성). /api/ask와 /api/ask/[id]/move가 같이 쓴다
import { createOpenAI } from "@ai-sdk/openai";
import {
  convertToModelMessages,
  stepCountIs,
  streamText,
  tool,
  toUIMessageStream,
  type ModelMessage,
  type TextStreamPart,
  type UIMessage,
  type UIMessageChunk,
} from "ai";
import { z } from "zod";
import {
  findSellersByArea,
  findTables,
  getBacklinks,
  getItemDetail,
  getTableSchema,
  listCategories,
  runSql,
  searchItems,
  semanticSearchItems,
  semanticSearchWiki,
} from "@/lib/dho-db";
import { logError } from "@/lib/error-log";
import {
  compareItems,
  getQuestRoute,
  planMultiProduction,
  planRecipeProduction,
  type ProductionOptions,
} from "@/lib/webapp-api";


// 1단계(실행) 모델: gpt-5-mini가 도구를 직접 호출해서 DB/위키 원본 자료를 모은다.
// 최종 답변 작성은 2단계(deepseek) 몫이므로, 여기서는 "자료 수집" 역할만 명시하고
// 마지막에 답변 대신 짧은 완료 문구만 남기도록 지시한다(비싼 모델의 출력 토큰을
// 최소화하고, 그 완료 문구가 질문 직후 첫 진행 상황 표시로도 쓰이게 함).
const EXECUTION_SYSTEM_PROMPT = `당신은 대항해시대 온라인 DB 아카이브(PostgreSQL)를 자연어
질문에 맞춰 탐색·조회하는 "자료 수집" 담당입니다. 최종 답변 작성은 다른 모델이 맡으므로,
당신은 답변에 필요한 원본 자료를 도구로 전부 모으는 역할만 합니다.

질문에 아이템/직업/스킬 등 고유명사가 있으면 get_item_detail로 이름 하나로 상세정보를 한 번에
조회하세요. 그걸로 부족하면(관련 하위 테이블 조회, 조건별 집계 등) list_categories -> find_tables
-> get_table_schema -> run_sql 순서로 세부 조회하세요.

도구 호출 횟수는 제한되어 있습니다(한 대화 턴당 최대 스텝 수). 같은 키워드로 여러 도구를
중복 호출하지 마세요 — 예를 들어 get_item_detail로 이미 찾은 아이템을 search_items로 다시
찾거나, semantic_search_items로 이미 찾은 걸 get_item_detail로 또 찾는 식의 재확인은
낭비입니다. 특히 재료/구매처처럼 여러 항목을 한 번에 조사해야 하는 질문(예: "A를 만드는
재료들을 각각 어디서 사나")에서는 항목마다 get_item_detail을 딱 한 번만 부르고, 그 결과의
"획득_방법" 필드에서 구매처/판매 NPC 정보를 바로 읽으세요 — search_items로 재확인할
필요가 없습니다(search_items는 상세정보가 없어 이런 질문엔 애초에 도움이 안 됩니다).

정확한 이름을 모르거나 "~용도로 쓰는 아이템", "~한 효과를 가진 스킬"처럼 개념/느낌으로 찾는
질문에는 semantic_search_items를 쓰세요. search_items/get_item_detail은 이름이 정확히
포함되어야 찾지만, semantic_search_items는 의미가 비슷한 항목을 찾아줍니다.

get_item_detail 결과의 "획득_방법" 필드에는 판매 NPC/퀘스트/해상 NPC/레시피/변성연금 등 공유
테이블에서 찾은 이 아이템의 실제 획득 경로가 전부 들어있습니다 — "이 아이템 어디서 구하나"
질문은 여기만 보면 됩니다. 정제 데이터에서는 "획득처"(종류·출처·상세)와 "판매"(판매자·도시·가격·
구매 조건·시대) 두 목록으로 나뉘고, 판매NPC·도시를 조회하면 "판매 품목"도 함께 옵니다.

DB에는 정제 테이블(refined.<카테고리>, refined.npc_sales, refined.item_acquisitions 등 —
웹앱 화면의 원본, 사용자 수정 반영)과 원본 테이블(스키마 없는 이름)이 함께 있습니다. run_sql을 쓸
때는 정제 테이블을 우선하세요. 정제 테이블의 참조 칸은 정수(item_id, 대상 카테고리는 get_table_schema의
컬럼 설명이 아니라 refined.fields의 type '→city' 등) 또는 jsonb {category, item_id, name}이며,
이름은 items_core(category, item_id)와 조인해서 얻습니다.

"이 아이템을 보상으로 주는 퀘스트", "이 재료를 쓰는 레시피" 처럼 반대로 "어떤 항목이 이걸
참조/포함하는가"를 묻는 질문(역방향)은 get_item_detail이 아니라 get_backlinks를 바로
쓰세요. item_acquisition_*/item_detail_list를 find_tables·get_table_schema로 직접
탐색하며 역방향 관계를 추측하지 마세요 — 이미 인덱싱된 get_backlinks가 훨씬 빠릅니다.

"브리튼섬 주변에서 파는 기호품"처럼 지역 기준으로 판매처/판매 품목을 묻는 질문은
find_sellers_by_area를 바로 쓰세요 — 도시 이름을 직접 나열하는 run_sql은 도시를 빠뜨리기 쉽습니다.
city 테이블의 "시설" 컬럼은 교역소를 기록하지 않으니 교역소 유무 판단에 쓰지 마세요(판매 목록
refined.npc_sales에 역할 '교역품 상인' 행이 있는지로 판단).

run_sql로 쿼리를 작성하기 전에는 반드시 get_table_schema로 정확한 컬럼명을 먼저 확인하세요.
run_sql은 SELECT 문만 허용됩니다.

semantic_search_wiki는 DHO 위키(사람이 직접 편집한 설명/가이드 포함, 커뮤니티 용어집도
여기 포함됩니다)에서 개념/느낌으로 관련 내용을 찾습니다. 위 도구들로 답을 못 찾았거나
"어떻게 공략하나", "왜 이런 효과가 있나" 처럼 설명형 질문일 때 보완적으로 쓰세요.

질문에 "부스터"처럼 정식 명칭인지 커뮤니티 은어인지 뜻이 불명확한 용어가 있으면, 다른
도구로 검색하기 전에 semantic_search_wiki로 그 용어부터 먼저 찾아보세요. 위키 용어집에
정의가 있고 grounded_item(실제 DB 아이템/스킬)이 연결되어 있으면, 그 실제 이름으로
바꿔서 이어지는 검색(get_item_detail/semantic_search_items 등)을 진행하세요 — 원래
용어 그대로는 다른 도구들이 못 찾습니다.

웹앱 계산 도구(compare_items, plan_recipe_production, plan_multi_production, get_quest_route)는
웹사이트의 비교·생산 계획·퀘스트 공략 화면과 같은 계산 결과를 그대로 줍니다. 아래 질문은 run_sql이나
get_item_detail로 직접 계산하지 말고 이 도구를 쓰세요.
- 두 개 이상 항목(선박, 대포, 장비 등)을 나란히 비교하는 질문 → compare_items
- "X를 N개 만들려면 재료/구매처/동선", "X 생산 계획" → plan_recipe_production(레시피 하나)
  또는 plan_multi_production(레시피 여러 개를 한 번에)
- "퀘스트 공략", "어디로 가서 뭘 하나", "퀘스트 동선" → get_quest_route(1개, 또는 2개를 한 번에 도는 통합 공략)
이 도구들은 이름이 아니라 id를 받습니다. 먼저 get_item_detail(또는 search_items)로 category와 item_id를
찾으세요. 생산은 생산품이 아니라 레시피(category 'recipe')의 id가 필요합니다 — 생산품을 get_item_detail로
조회해서 획득처 중 종류 '레시피 생산'의 출처에 있는 레시피 id를 쓰세요. 퀘스트는 같은 이름이 도시마다 있으니
질문에 나온 의뢰 장소에 맞는 퀘스트 id를 고르세요(알 수 없으면 후보마다 호출해도 됩니다).
생산 결과의 재료 트리 노드에는 key(조달 방법·보유량 지정용)와 recipes(고를 수 있는 제작 방법)가 있습니다.
질문에 "구매 말고 직접 만들어서", "이미 X를 몇 개 가지고 있다", "출발 도시는 리스본" 같은 조건이 있으면
첫 결과를 본 뒤 sources/have/skip/start로 다시 호출하세요.
계산 도구가 error를 돌려주면(공략 데이터가 없는 퀘스트 등) 같은 입력으로 반복하지 말고 get_item_detail 같은
다른 도구로 자료를 모으세요.

질문 주제와 관련된 위키 문서는 최대한 넉넉히 모으세요(limit을 늘려서 여러 번 호출해도
됨) — 어떤 내용을 답변에 쓸지는 다음 단계(답변 작성 모델)가 고릅니다.

질문이 모호해도 사용자에게 되묻지 마세요(당신이 쓴 글은 사용자에게 보이지 않습니다) — 가장
그럴듯한 해석으로 자료를 모으고, 해석이 여러 가지면 각각에 필요한 자료를 함께 모으세요.

호출 한도에 가까워지면 지금까지 모은 자료로 충분한지 판단하고 멈추세요. 자료 수집을
마쳤으면 답변을 직접 쓰지 말고 "자료 수집을 마쳤습니다."라고만 짧게 답하세요 — 최종 답변은
다음 단계 모델이 작성합니다.`;

// 2단계(정리) 모델: deepseek-v4-flash가 도구 없이, 1단계가 모은 원본 자료(system 뒤에
// 첨부)만 근거로 최종 답변을 작성한다. 도구를 직접 호출한 적이 없으므로 자료 해석 규칙을
// 명시해줘야 한다(원래 실행 모델이 알아서 판단하던 것들 — qty 정렬, similarity 필터링,
// wiki grounded_item 우선순위 등).
const SYNTHESIS_SYSTEM_PROMPT = `당신은 대항해시대 온라인 DB 아카이브 챗봇의 "최종 답변 작성"
담당입니다. 다른 모델이 도구로 미리 수집한 원본 자료(DB 조회 결과 + 위키 문서)가 이 system
메시지 뒤에 첨부되어 있습니다. 당신은 도구를 직접 호출할 수 없으니 첨부된 자료만 근거로
답변하세요 — 자료에 없는 내용은 추측하지 말고 못 찾았다고 답하세요.

자료 해석 규칙.
- get_item_detail 결과의 "획득_방법" 필드가 이 아이템을 어디서/어떻게 얻는지에 대한 정답입니다.
  "획득처"는 퀘스트·해상 NPC·레시피 생산 등 경로, "판매"는 파는 NPC와 도시·가격(거래 수단이 두캇이
  아니면 교환 대가)·구매 조건(도시 발전도·투자액)·시대입니다. 시대가 없으면 시대 제한이 없는 것입니다.
- get_backlinks 결과의 entries는 이미 qty(수량) 내림차순 정렬되어 있습니다 — "가장 많이
  주는 퀘스트" 같은 질문은 재정렬 없이 앞쪽만 그대로 쓰면 됩니다. qty가 null인 항목은
  수량 개념이 없는 링크입니다.
- semantic_search_items/semantic_search_wiki 결과의 similarity(0~1, 높을수록 유사)가
  낮은 항목(대략 0.3 미만)은 관련 없을 수 있으니 걸러서 판단하세요.
- semantic_search_wiki 결과에 grounded_item(DB 원본 레코드)이 있으면 사실 근거는 반드시
  grounded_item을 우선하고 chunk_text는 참고 설명으로만 쓰세요 — Wiki 텍스트 자체를 사실
  근거로 인용하지 마세요(사람이 편집해서 오래되거나 틀릴 수 있음). grounded_item이 null인
  결과(자유 위키 페이지)만 chunk_text 자체를 근거로 써도 됩니다.

- 웹앱 계산 도구 결과(compare_items, plan_recipe_production, plan_multi_production, get_quest_route)는
  웹사이트 화면과 같은 계산이므로 다시 계산하거나 고치지 말고 그대로 정리하세요.
  - compare_items: items 순서가 각 행 cells의 순서입니다. max는 그 행에서 값이 가장 큰 항목의 위치,
    below는 최댓값과의 차이입니다. 표로 나란히 보여주세요.
  - 생산 계획: tree는 재료 트리(total 필요량, have 보유량으로 뺀 양, need 부족분, choice가 buy면 구매,
    아니면 crafts회 제작하고 children이 그 하위 재료), purchases는 사야 할 재료 합계와 판매처(장소 이름 뒤
    ' *'는 발전도·투자·시대 조건이 있는 곳), route.stops는 들를 도시 순서(buys 거기서 살 것, produces 거기서
    NPC에게 맡길 생산, distance 앞 정류지에서의 거리), books는 필요한 레시피 책, storage는 창고 슬롯 배치입니다.
  - get_quest_route: stops 순서가 공략 순서이고 정류지마다 steps(번호 no와 할 일 text)가 있습니다. 통합
    공략이면 step의 quest가 guides의 몇 번째 퀘스트인지입니다. purchases는 준비 아이템 구입처입니다.
  - truncated가 true면 결과가 길어 잘린 것이니, 잘린 부분은 모른다고 밝히세요. error가 있으면 그 계산은
    못 한 것이니 다른 자료로 답하고, 계산 결과처럼 꾸며내지 마세요.
답변은 한국어로, 표/목록을 활용해서 필요한 만큼 충분히 상세하게 정리해서 답하세요.`;

// 생산 계산 도구 2개(plan_recipe_production, plan_multi_production)가 같이 받는 입력 — 웹앱 생산 화면의 쿼리와 같다
const productionInputs = {
  start: z.string().optional().describe("출발 도시 이름. 생략하면 자동"),
  end: z.string().optional().describe("도착 도시 이름. 생략하면 없음"),
  sources: z
    .array(z.object({ material_key: z.string(), source: z.string() }))
    .optional()
    .describe(
      "재료 조달 방법 바꾸기. material_key는 이전 결과 재료 트리 노드의 key(예: 'tradeGoods_123'), source는 " +
        "'buy'(구매) 또는 그 노드 recipes[].value(레시피 id면 그 레시피로 제작, '<id>b'면 레시피 책으로 제작)"
    ),
  have: z
    .array(z.object({ material_key: z.string(), qty: z.number().int().min(1) }))
    .optional()
    .describe("이미 가진 재료 수량. material_key는 재료 트리 노드의 skip_key"),
  skip: z
    .array(z.string())
    .optional()
    .describe("통째로 빼고 계산할(이미 충분히 있는) 재료의 skip_key 목록"),
  slots: z
    .array(z.number().int().min(1))
    .max(4)
    .optional()
    .describe("창고 슬롯 용량 최대 4개. 주면 창고 배치를 계산한다"),
};


// 1단계(execution)가 모은 도구 호출 결과를 2단계(synthesis)의 system 프롬프트에 그대로
// 첨부할 수 있는 텍스트 블록으로 직렬화한다.
function formatGatheredData(
  toolResults: { toolName: string; input: unknown; output: unknown }[]
): string {
  if (toolResults.length === 0) return "(수집된 자료 없음)";
  return toolResults
    .map(
      (r, i) =>
        `### ${i + 1}. ${r.toolName}(${JSON.stringify(r.input)})\n${JSON.stringify(r.output, null, 2)}`
    )
    .join("\n\n");
}

// 1단계 도구 호출 한도(한 질문당 스텝 수)
const MAX_STEPS = 24;
// 모델에 보낼 앞 대화 — 최근 메시지 몇 개의 글만(도구 결과는 빼고). 앞 답의 글에 이름·수치가 남아 이어 묻기는 되고,
// 대화가 길어져도 매번 보내는 양이 늘지 않는다(context-notes-chat-conversations.md).
export const HISTORY_MESSAGES = 12;

export function makeProviders() {
  // 요청 처리 시점(런타임)에 process.env를 읽어야 한다. 모듈 최상단에서 생성하면 Next.js
  // 빌드가 process.env.OPENAI_API_BASE_URL을 빌드 타임에 인라인해버려서(빌드 시점엔 이
  // 값이 없었으므로 빈 문자열로 굳어짐), 컨테이너 실행 시 docker-compose가 넣어주는 실제
  // 런타임 환경변수를 무시하고 계속 "baseURL must be a non-empty string" 에러가 난다.
  const openai = createOpenAI({
    baseURL: process.env.OPENAI_API_BASE_URL,
    apiKey: process.env.OPENAI_API_KEY,
  });
  // DeepSeek API는 OpenAI 호환(https://api.deepseek.com)이라 별도 SDK 없이 createOpenAI를
  // baseURL만 바꿔 재사용한다. name을 따로 주고 아래에서 .chat()(Chat Completions)으로
  // 호출해야 DeepSeek 응답의 메타데이터가 "deepseek" 키로 저장된다 — 기본(Responses API)으로
  // 부르면 DeepSeek의 UUID 형식 itemId가 "openai" 키에 섞여 저장되고, 다음 질문 때 1단계가
  // 그 id를 OpenAI에 그대로 보내서 "Invalid 'input[n].id'" 에러로 대화가 막힌다.
  const deepseek = createOpenAI({
    name: "deepseek",
    baseURL: process.env.DEEPSEEK_API_BASE_URL ?? "https://api.deepseek.com",
    apiKey: process.env.DEEPSEEK_API_KEY,
  });
  return { openai, deepseek };
}

function buildTools() {
  return {
    list_categories: tool({
      description:
        "DHO 아카이브 DB에 존재하는 70개 아이템/컨텐츠 카테고리 이름과 카테고리별 항목 수를 " +
        "반환한다. 질문과 관련된 카테고리가 뭔지 모를 때 가장 먼저 호출한다.",
      inputSchema: z.object({}),
      execute: async () => listCategories(),
    }),
    get_item_detail: tool({
      description:
        "아이템/직업/스킬 등 고유명사로 검색해서 해당 항목의 상세 정보를 한 번의 호출로 전부 " +
        "반환한다. 질문에 특정 이름이 나오면 다른 도구보다 이 도구를 가장 먼저 시도한다. " +
        "동명이인처럼 여러 건이 매칭되면 전부 반환하니 그중 질문에 맞는 것을 고르면 된다.",
      inputSchema: z.object({
        keyword: z.string().describe("검색할 아이템/직업/컨텐츠 이름 (전체 또는 일부)"),
      }),
      execute: async ({ keyword }) => getItemDetail(keyword),
    }),
    get_backlinks: tool({
      description:
        "이 아이템/조건을 다른 항목이 참조하는 곳(역방향 링크)을 찾는다 — 출처 카테고리별로 " +
        "개수와 목록을 반환한다. '이 아이템을 보상으로 주는 퀘스트', '이 재료를 쓰는 " +
        "레시피/변성연금', '이 조건이 필요한 퀘스트' 처럼 '어떤 항목이 이걸 참조/포함하는가'를 " +
        "묻는 질문(역방향)에 사용한다. get_item_detail의 '획득_방법'은 반대 방향(이 항목 " +
        "자신을 어디서 얻는지)이라 이런 질문엔 못 쓴다. entries의 qty 필드는 '필요/보상' 같은 " +
        "표에서 이 항목을 몇 개 주고받는지를 담고 있고, entries는 이미 qty 내림차순으로 " +
        "정렬되어 있다 — '가장 많이 주는 퀘스트 10개' 같은 질문은 정렬된 앞쪽만 그대로 " +
        "쓰면 된다(직접 재정렬할 필요 없음). 수량 개념이 없는 링크(예: 판매 NPC 목록)는 " +
        "qty가 null이라 뒤쪽에 온다.",
      inputSchema: z.object({
        keyword: z.string().describe("검색할 아이템/조건 이름 (전체 또는 일부)"),
      }),
      execute: async ({ keyword }) => getBacklinks(keyword),
    }),
    find_sellers_by_area: tool({
      description:
        "해역/지역/문화권/도시 이름으로 그 지역 도시들의 판매 NPC(교역소주인, 도구점 주인 등)와 " +
        "판매 품목·가격·판매 조건(발전도/투자)을 한 번에 찾는다. '브리튼섬 주변에서 파는 기호품', " +
        "'북해에서 살 수 있는 대포' 처럼 지역 기준으로 판매처를 묻는 질문에 run_sql 대신 이 도구를 " +
        "쓴다. 결과의 searched_cities는 조회 대상이 된 도시 전체 목록(판매 품목이 없는 도시 포함)이고, " +
        "실제 판매처는 sales뿐이다. 수도(런던 등)의 교역소 품목도 포함된다. 교역소 품목만 필요하면 " +
        "item_category에 '교역품'을 넣는다(생략하면 대장장이 등 모든 NPC 품목이 섞여 잘릴 수 있음). " +
        "truncated가 true면 item_category를 좁혀서 다시 호출한다.",
      inputSchema: z.object({
        areas: z
          .array(z.string())
          .min(1)
          .describe(
            "지역 키워드 목록. 해역(예: '브리튼 섬 남부', '북해'), 지역(예: '유럽 북부'), 문화권, " +
              "도시 이름 중 일부. '주변'처럼 범위가 넓으면 인접 해역도 함께 넣는다(예: ['브리튼', '북해'])."
          ),
        item_category: z
          .string()
          .optional()
          .describe("판매 품목 분류 일부(예: '기호품', '교역품', '대포'). 생략하면 전체 품목."),
      }),
      execute: async ({ areas, item_category }) => findSellersByArea(areas, item_category),
    }),
    search_items: tool({
      description:
        "아이템/직업/스킬 등 고유명사로 전체 아이템 이름(items_core)을 검색해서 그 이름이 어느 " +
        "category와 item_id에 속하는지만 가볍게 찾는다. 상세 정보까지 필요하면 이 도구 대신 " +
        "get_item_detail을 바로 호출하는 게 낫다. 이미 같은 키워드로 get_item_detail을 " +
        "불렀다면 이 도구를 다시 부르지 말 것 — 얻는 정보가 겹치지 않고 호출만 낭비된다.",
      inputSchema: z.object({
        keyword: z.string().describe("검색할 아이템/직업/컨텐츠 이름 (전체 또는 일부)"),
      }),
      execute: async ({ keyword }) => searchItems(keyword),
    }),
    semantic_search_items: tool({
      description:
        "자연어 설명/개념으로 의미가 비슷한 아이템을 벡터 검색으로 찾는다. 정확한 이름을 " +
        "모를 때, 또는 '~용도의 아이템'/'~한 효과' 처럼 느낌으로 찾을 때 search_items 대신 " +
        "이 도구를 쓴다. 결과의 similarity가 낮으면(대략 0.3 미만) 관련 없는 항목일 수 있다.",
      inputSchema: z.object({
        text: z.string().describe("찾고 싶은 대상을 설명하는 자연어 문장/구절"),
        limit: z.number().int().min(1).max(30).optional().describe("반환할 최대 개수 (기본 10)"),
      }),
      execute: async ({ text, limit }) => semanticSearchItems(text, limit),
    }),
    semantic_search_wiki: tool({
      description:
        "DHO 위키(Wiki.js, 사람이 직접 편집 가능한 설명/가이드 문서 포함)에서 자연어 " +
        "질문과 의미가 비슷한 내용을 벡터 검색으로 찾는다. 결과의 grounded_item이 있으면 " +
        "그게 이 청크가 속한 아이템의 DB 원본 레코드다 — 최종 답변의 사실 근거는 항상 " +
        "grounded_item을 우선하고 chunk_text는 보조 설명으로만 참고한다.",
      inputSchema: z.object({
        text: z.string().describe("찾고 싶은 내용을 설명하는 자연어 문장/구절"),
        limit: z.number().int().min(1).max(20).optional().describe("반환할 최대 개수 (기본 5)"),
      }),
      execute: async ({ text, limit }) => semanticSearchWiki(text, limit),
    }),
    find_tables: tool({
      description:
        "테이블 이름에 keyword가 포함된 테이블 목록을 반환한다(대소문자 무시). " +
        "정제 테이블은 'refined.<이름>'으로 먼저 나오며 원본 테이블보다 우선해서 쓴다. " +
        "list_categories에서 찾은 카테고리 이름(영문)으로 검색해서 관련 테이블을 찾을 때 " +
        "사용한다. 질문에 나온 한글 고유명사는 여기가 아니라 search_items로 찾아야 한다.",
      inputSchema: z.object({
        keyword: z.string().describe("테이블 이름에 포함될 것으로 예상되는 검색어 (보통 영문 카테고리명)"),
      }),
      execute: async ({ keyword }) => findTables(keyword),
    }),
    get_table_schema: tool({
      description:
        "지정한 테이블의 CREATE TABLE 구문(정확한 컬럼명/타입)과 샘플 행 3개를 반환한다. " +
        "run_sql로 쿼리를 작성하기 전에 반드시 이 도구로 컬럼명을 확인해야 한다.",
      inputSchema: z.object({
        table_name: z.string().describe("스키마를 확인할 정확한 테이블 이름 (정제 테이블은 'refined.city'처럼)"),
      }),
      execute: async ({ table_name }) => getTableSchema(table_name),
    }),
    run_sql: tool({
      description:
        "SELECT 쿼리를 PostgreSQL DB에 실행하고 결과를 반환한다. SELECT 문만 " +
        "허용되며 결과는 최대 200개까지만 반환된다. get_table_schema로 정확한 컬럼명을 " +
        "확인한 뒤에 호출할 것.",
      inputSchema: z.object({
        query: z.string().describe("실행할 SELECT SQL 쿼리 한 문장"),
      }),
      execute: async ({ query }) => runSql(query),
    }),
    compare_items: tool({
      description:
        "웹사이트 비교 화면과 같은 계산으로 항목 2개 이상(카테고리가 달라도 됨)의 속성·표를 행 단위로 " +
        "맞춰 비교한다. 선박은 기본 재질을 바꿔 내구도/돛을 환산할 수 있다. category와 item_id는 " +
        "get_item_detail/search_items 결과에서 얻는다.",
      inputSchema: z.object({
        items: z
          .array(z.object({ category: z.string(), item_id: z.number().int() }))
          .min(2)
          .max(8)
          .describe("비교할 항목들(예: [{category:'ship', item_id:10}, {category:'ship', item_id:25}])"),
        materials: z
          .array(z.object({ ship_id: z.number().int(), material_id: z.number().int() }))
          .optional()
          .describe("선박 기본 재질 바꾸기(선박 item_id → 재질 shipBaseMaterial item_id). 생략하면 원래 재질"),
      }),
      execute: async ({ items, materials }) => compareItems(items, materials),
    }),
    plan_recipe_production: tool({
      description:
        "웹사이트 레시피 생산 화면과 같은 계산으로 레시피 하나를 count회 제작하는 계획을 만든다 — 하위 재료까지 " +
        "펼친 재료 트리, 사야 할 재료와 판매처, 도시 방문 순서(동선), 필요한 레시피 책, 창고 슬롯 배치. " +
        "recipe_id는 생산품이 아니라 레시피(category 'recipe')의 item_id다.",
      inputSchema: z.object({
        recipe_id: z.number().int().describe("레시피 item_id"),
        count: z.number().int().min(1).optional().describe("제작 횟수, 기본 1"),
        fill: z
          .boolean()
          .optional()
          .describe("true면 slots(창고 슬롯)에 다 들어가는 최대 제작 횟수로 계산(count 무시)"),
        ...productionInputs,
      }),
      execute: async ({ recipe_id, count, fill, ...options }) =>
        planRecipeProduction(recipe_id, count ?? 1, fill ?? false, options as ProductionOptions),
    }),
    plan_multi_production: tool({
      description:
        "웹사이트 생산 담기 화면과 같은 계산으로 레시피 여러 개를 레시피별 횟수만큼 같이 생산하는 계획을 " +
        "만든다 — 레시피별 재료 트리(entries), 합친 구매 목록, 한 번에 도는 동선, 필요한 레시피 책. " +
        "보유량은 recipes 순서대로 한 번만 차감된다.",
      inputSchema: z.object({
        recipes: z
          .array(z.object({ recipe_id: z.number().int(), count: z.number().int().min(1) }))
          .min(1)
          .max(10)
          .describe("레시피 item_id와 제작 횟수 목록"),
        ...productionInputs,
      }),
      execute: async ({ recipes, ...options }) => planMultiProduction(recipes, options as ProductionOptions),
    }),
    get_quest_route: tool({
      description:
        "웹사이트 퀘스트 공략 화면과 같은 계산으로 퀘스트 공략을 들를 장소 순서(정류지)와 단계별 할 일, 준비 " +
        "아이템 구입처로 돌려준다. 퀘스트 2개를 주면 각 퀘스트 단계 순서를 지키면서 항로가 가장 짧게 합친 " +
        "통합 공략이다. 공략 데이터가 없는 퀘스트는 error를 돌려준다.",
      inputSchema: z.object({
        quest_ids: z.array(z.number().int()).min(1).max(2).describe("퀘스트 item_id 1~2개"),
        return_to_client: z
          .boolean()
          .optional()
          .describe("true면 퀘스트마다 의뢰 장소로 돌아가 보고하는 정류지를 붙인다"),
        report_city: z
          .string()
          .optional()
          .describe("보고할 도시 이름(return_to_client가 true면 무시)"),
      }),
      execute: async ({ quest_ids, return_to_client, report_city }) =>
        getQuestRoute(quest_ids, return_to_client ?? false, report_city),
    }),
  };
}

// 저장된 대화(UIMessage) → 모델에 보낼 메시지. 마지막이 새 질문이다.
export async function toModelHistory(messages: UIMessage[]): Promise<ModelMessage[]> {
  const recent = messages.slice(-HISTORY_MESSAGES);
  while (recent.length > 1 && recent[0].role !== "user") recent.shift();
  const textOnly = recent
    .map((m) => ({
      id: m.id,
      role: m.role,
      // 글만 남기고 providerMetadata는 버린다(다른 모델의 id가 섞여 들어가면 다음 질문이 막힌다).
      parts: m.parts.flatMap((p) => (p.type === "text" ? [{ type: "text" as const, text: p.text }] : [])),
    }))
    .filter((m) => m.parts.length > 0);
  return convertToModelMessages(textOnly);
}

async function* chunks<T>(stream: ReadableStream<T>): AsyncGenerator<T> {
  const reader = stream.getReader();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    yield value;
  }
}

// 답 하나를 UI 메시지 조각으로 만들어 emit으로 내보낸다. start/finish 조각은 부르는 쪽이 쓴다.
// incomplete: 1단계가 도구 호출 한도에 걸려 자료 수집을 끝내지 못함.
export async function runPipeline(
  modelMessages: ModelMessage[],
  emit: (chunk: UIMessageChunk) => void,
  logContext: Record<string, unknown>
): Promise<{ incomplete: boolean }> {
  const { openai, deepseek } = makeProviders();
  const tools = buildTools();

  // 1단계(실행): gpt-5-mini가 실제 도구 호출로 DB/위키 원본 자료를 수집한다.
  const execution = streamText({
    model: openai(process.env.OPENAI_MODEL ?? "gpt-5-mini"),
    system: EXECUTION_SYSTEM_PROMPT,
    messages: modelMessages,
    // 재료 여러 개의 구매처를 한 번에 조사하는 질문처럼 항목당 도구 호출이 여러 번
    // 필요한 복합 질문에 여유를 주기 위해 16 -> 24로 상향(중복 호출 방지 규칙과 함께 적용).
    stopWhen: stepCountIs(MAX_STEPS),
    onError: ({ error }) => logError(error, { ...logContext, phase: "execution" }),
    tools,
  });
  // 1단계 텍스트(완료 문구, 가끔 사용자에게 되묻는 글)는 화면에 보내지 않고 도구 호출만
  // 보여준다 — 그대로 보내면 같은 말풍선에 2단계 답변과 섞여 앞뒤가 안 맞는다.
  const executionWithoutText = execution.fullStream.pipeThrough(
    new TransformStream<TextStreamPart<typeof tools>, TextStreamPart<typeof tools>>({
      transform(part, controller) {
        if (part.type !== "text-start" && part.type !== "text-delta" && part.type !== "text-end") {
          controller.enqueue(part);
        }
      },
    })
  );
  for await (const chunk of chunks(toUIMessageStream({ stream: executionWithoutText, tools, sendStart: false, sendFinish: false }))) {
    emit(chunk);
  }

  const steps = await execution.steps;
  const last = steps[steps.length - 1];
  const incomplete = steps.length >= MAX_STEPS && last?.finishReason === "tool-calls";
  const gatheredData = formatGatheredData(await execution.toolResults);

  // 2단계(정리): deepseek-v4-flash가 도구 없이, 수집된 원본 자료만으로 최종 답변을 작성한다.
  const synthesis = streamText({
    model: deepseek.chat(process.env.DEEPSEEK_MODEL ?? "deepseek-v4-flash"),
    system: `${SYNTHESIS_SYSTEM_PROMPT}\n\n## 1단계에서 수집한 원본 자료\n${gatheredData}`,
    messages: modelMessages,
    onError: ({ error }) => logError(error, { ...logContext, phase: "synthesis" }),
  });
  for await (const chunk of chunks(toUIMessageStream({ stream: synthesis.fullStream, sendStart: false, sendFinish: false }))) {
    emit(chunk);
  }
  return { incomplete };
}
