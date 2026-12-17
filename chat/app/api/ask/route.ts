// POST /api/ask — 질문 하나를 받아 서버가 이어갈 대화를 고르고(auto) 답을 스트림으로 보낸다(VOICE_API.md)
import { answerStream, apiError, isBusy, MAX_QUESTION_CHARS, newQuestion, replayAnswer, userEmail } from "@/lib/ask";
import { ConversationNotFound, routeQuestion } from "@/lib/conversation-router";
import { findByClientMsgId, type Via } from "@/lib/conversations";
import { logError } from "@/lib/error-log";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(req: Request) {
  const email = userEmail(req);
  if (!email) return apiError(401, "unauthorized", "로그인이 필요합니다.");
  try {
    const body = (await req.json().catch(() => ({}))) as {
      question?: unknown;
      conversation?: unknown;
      client_msg_id?: unknown;
      via?: unknown;
    };
    const question = typeof body.question === "string" ? body.question.trim() : "";
    if (!question || question.length > MAX_QUESTION_CHARS) {
      return apiError(422, "empty_question", `질문은 1~${MAX_QUESTION_CHARS}자여야 합니다.`);
    }
    const requested = typeof body.conversation === "string" && body.conversation ? body.conversation : "auto";
    const via: Via = body.via === "voice" ? "voice" : "web";
    const clientMsgId = typeof body.client_msg_id === "string" && body.client_msg_id ? body.client_msg_id.slice(0, 100) : null;

    // 같은 client_msg_id로 다시 온 질문: 답이 있으면 그 답을 다시 보내고, 없으면 그 질문에 다시 답한다
    if (clientMsgId) {
      const prev = await findByClientMsgId(email, clientMsgId);
      if (prev) {
        const route = {
          conversation: prev.conversation,
          created: false,
          reason: "explicit" as const,
          confidence: 1,
          candidates: [],
          question,
        };
        if (prev.answer) return replayAnswer(route, prev.question, prev.answer);
        if (isBusy(prev.conversation.id)) return apiError(409, "busy", "이 질문에 아직 답하는 중입니다.");
        return answerStream({ route, question: prev.question, saved: true, via, clientMsgId });
      }
    }

    const route = await routeQuestion(email, question, requested);
    if (isBusy(route.conversation.id)) return apiError(409, "busy", "이 대화는 앞 질문에 답하는 중입니다.");
    return answerStream({ route, question: newQuestion(route.question), saved: false, via, clientMsgId });
  } catch (error) {
    if (error instanceof ConversationNotFound) return apiError(404, "not_found", "대화를 찾을 수 없습니다.");
    logError(error, { route: "/api/ask" });
    return apiError(500, "server_error", "서버 에러가 발생했습니다.");
  }
}
