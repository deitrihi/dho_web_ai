// POST /api/ask/{질문 id}/move — 서버가 고른 대화가 틀렸을 때, 그 질문(과 답)을 새 대화로 옮겨 다시 답한다
import { answerStream, apiError, userEmail } from "@/lib/ask";
import { moveQuestionToNewConversation } from "@/lib/conversations";
import { logError } from "@/lib/error-log";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function POST(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const email = userEmail(req);
  if (!email) return apiError(401, "unauthorized", "로그인이 필요합니다.");
  try {
    const { id } = await ctx.params;
    const moved = await moveQuestionToNewConversation(email, id);
    if (!moved) return apiError(404, "not_found", "질문을 찾을 수 없습니다.");
    const text = moved.question.parts.flatMap((p) => (p.type === "text" ? [p.text] : [])).join("\n");
    return answerStream({
      route: { conversation: moved.conversation, created: true, reason: "new", confidence: 1, candidates: [], question: text },
      question: moved.question,
      saved: true,
      via: moved.question.via ?? "web",
      clientMsgId: null,
    });
  } catch (error) {
    logError(error, { route: "/api/ask/move" });
    return apiError(500, "server_error", "서버 에러가 발생했습니다.");
  }
}
