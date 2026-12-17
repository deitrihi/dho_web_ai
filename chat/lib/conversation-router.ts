// 질문이 이어질 대화를 고르고(이름 → 최근 → 요약 유사도 → gpt-5-mini → 새 대화), 답한 뒤 대화 제목·요약을 갱신한다
import { generateText, Output, type UIMessage } from "ai";
import { z } from "zod";
import { makeProviders } from "@/lib/chat-pipeline";
import {
  conversationsForNaming,
  createConversation,
  getConversation,
  getMeta,
  isUuid,
  lastUsedConversation,
  saveSummary,
  similarConversations,
  type Candidate,
  type ConversationSummary,
} from "@/lib/conversations";
import { embedQuery } from "@/lib/dho-db";

// 고르는 기준(VOICE_API.md 대화 고르기)
export const RECENT_SECONDS = 5 * 60;
export const SIMILAR_MIN = 0.75;
export const SIMILAR_GAP = 0.05;
export const LLM_MIN = 0.5;

export type RouteReason = "explicit" | "named" | "recent" | "similar" | "llm" | "new";

export type RouteResult = {
  conversation: ConversationSummary;
  created: boolean;
  reason: RouteReason;
  confidence: number;
  candidates: { id: string; title: string; score: number }[];
  // "OO 대화에서 …" 앞말을 뗀 질문
  question: string;
};

export class ConversationNotFound extends Error {}

const NAMED_RE = /^\s*(.+?)\s*대화(?:에서|로|에)\s*[,.]?\s+([\s\S]+)$/;

function norm(s: string): string {
  return s.replace(/\s+/g, "").toLowerCase();
}

// "<이름> 대화에서 …"의 이름에 맞는 대화(정확히 같은 제목 먼저, 없으면 제목에 이름이 든 대화 중 최근 것)
export function matchNamed(
  question: string,
  conversations: { id: string; title: string }[]
): { target: "new" | { id: string; title: string }; rest: string } | null {
  const m = NAMED_RE.exec(question);
  if (!m) return null;
  const name = norm(m[1]);
  const rest = m[2].trim();
  if (name === "새") return { target: "new", rest };
  const exact = conversations.find((c) => norm(c.title) === name);
  const partial = conversations.find((c) => norm(c.title).includes(name));
  const hit = exact ?? partial;
  return hit ? { target: hit, rest } : null;
}

// 유사도 상위 후보만으로 정할 수 있으면 정한다. llm이면 gpt-5-mini에 묻는다.
export function decideBySimilarity(candidates: Candidate[]): { kind: "similar" | "llm" | "new"; top?: Candidate } {
  const [top, second] = candidates;
  if (!top || top.score < LLM_MIN) return { kind: "new" };
  if (top.score >= SIMILAR_MIN && (!second || top.score - second.score >= SIMILAR_GAP)) return { kind: "similar", top };
  return { kind: "llm", top };
}

async function askLlm(question: string, candidates: Candidate[]): Promise<string | null> {
  const { openai } = makeProviders();
  const list = candidates
    .map((c, i) => `${i + 1}. id=${c.id} 제목: ${c.title}\n   요약: ${c.summary ?? "(없음)"}`)
    .join("\n");
  const { output } = await generateText({
    model: openai(process.env.OPENAI_MODEL ?? "gpt-5-mini"),
    output: Output.object({
      schema: z.object({ choice: z.string().describe("이어갈 대화의 id, 맞는 대화가 없으면 new") }),
    }),
    prompt:
      "게임(대항해시대 온라인) 질문 비서다. 사용자의 새 질문이 아래 대화 중 하나를 이어 묻는 것이면 그 대화의 id를, " +
      `주제가 다르면 new를 골라라.\n\n새 질문: ${question}\n\n대화 후보:\n${list}`,
  });
  const choice = output?.choice?.trim();
  return choice && candidates.some((c) => c.id === choice) ? choice : null;
}

const brief = (c: Candidate[]) => c.map(({ id, title, score }) => ({ id, title, score: Math.round(score * 1000) / 1000 }));

export async function routeQuestion(email: string, rawQuestion: string, requested: string): Promise<RouteResult> {
  if (requested === "new") {
    return { conversation: await createConversation(email), created: true, reason: "new", confidence: 1, candidates: [], question: rawQuestion };
  }
  if (requested !== "auto") {
    const conv = isUuid(requested) ? await getConversation(email, requested) : null;
    if (!conv) throw new ConversationNotFound(requested);
    return { conversation: conv, created: false, reason: "explicit", confidence: 1, candidates: [], question: rawQuestion };
  }

  // 1) 이름으로 부른 대화
  const named = matchNamed(rawQuestion, await conversationsForNaming(email));
  if (named) {
    if (named.target === "new") {
      return { conversation: await createConversation(email), created: true, reason: "named", confidence: 1, candidates: [], question: named.rest };
    }
    const conv = await getConversation(email, named.target.id);
    if (conv) return { conversation: conv, created: false, reason: "named", confidence: 1, candidates: [], question: named.rest };
  }

  // 2) 몇 분 안에 이어 묻는 질문
  const last = await lastUsedConversation(email);
  if (last && last.age_seconds <= RECENT_SECONDS) {
    const conv = await getConversation(email, last.id);
    if (conv) return { conversation: conv, created: false, reason: "recent", confidence: 1, candidates: [], question: rawQuestion };
  }

  // 3) 요약 임베딩이 가까운 대화, 애매하면 4) gpt-5-mini가 고름, 아니면 5) 새 대화
  const candidates = await similarConversations(email, await embedQuery(rawQuestion), 3);
  const decided = decideBySimilarity(candidates);
  if (decided.kind === "similar" && decided.top) {
    const conv = await getConversation(email, decided.top.id);
    if (conv) return { conversation: conv, created: false, reason: "similar", confidence: decided.top.score, candidates: brief(candidates), question: rawQuestion };
  }
  if (decided.kind === "llm") {
    const choice = await askLlm(rawQuestion, candidates).catch(() => null);
    const chosen = candidates.find((c) => c.id === choice);
    const conv = chosen ? await getConversation(email, chosen.id) : null;
    if (conv && chosen) return { conversation: conv, created: false, reason: "llm", confidence: chosen.score, candidates: brief(candidates), question: rawQuestion };
  }
  // 새 대화의 확신도: 가장 가까운 대화와 멀수록 높고, gpt-5-mini가 새 대화를 고른 애매한 경우는 0.5
  const top = candidates[0]?.score ?? 0;
  return {
    conversation: await createConversation(email),
    created: true,
    reason: "new",
    confidence: decided.kind === "llm" ? 0.5 : Math.round((1 - top) * 1000) / 1000,
    candidates: brief(candidates),
    question: rawQuestion,
  };
}

function textOf(m: UIMessage): string {
  return m.parts.flatMap((p) => (p.type === "text" ? [p.text] : [])).join("\n").trim();
}

// 답을 저장한 뒤 부른다 — 요약(대화 고르기용)과 임베딩을 갱신하고, 제목이 아직 없으면 한 번 붙인다.
export async function updateSummary(conversationId: string, question: UIMessage, answer: UIMessage): Promise<void> {
  const meta = await getMeta(conversationId);
  if (!meta) return;
  const { openai } = makeProviders();
  const { output } = await generateText({
    model: openai(process.env.OPENAI_MODEL ?? "gpt-5-mini"),
    output: Output.object({
      schema: z.object({
        summary: z.string().describe("대화 전체 요약. 다룬 아이템·퀘스트·도시 이름을 빠짐없이, 3문장 이내"),
        title: z.string().describe("대화 제목. 15자 이내 명사구"),
      }),
    }),
    prompt:
      "대항해시대 온라인 질문 대화의 요약을 갱신하라. 요약은 나중에 새 질문이 이 대화를 이어 묻는지 가리는 데 쓴다.\n\n" +
      `지금까지 요약: ${meta.summary ?? "(없음)"}\n\n새 질문: ${textOf(question).slice(0, 2000)}\n\n새 답: ${textOf(answer).slice(0, 4000)}`,
  });
  if (!output?.summary) return;
  const embedding = await embedQuery(output.summary);
  await saveSummary(conversationId, output.summary, embedding, meta.title_set ? null : output.title.slice(0, 40));
}
