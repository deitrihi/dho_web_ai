// GET /api/conversations/{id}/messages — 대화의 질문과 답(화면에 그대로 그리는 UIMessage 모양)
import { apiError, userEmail } from "@/lib/ask";
import { getConversation, getMessages } from "@/lib/conversations";
import { logError } from "@/lib/error-log";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const email = userEmail(req);
  if (!email) return apiError(401, "unauthorized", "로그인이 필요합니다.");
  try {
    const { id } = await ctx.params;
    const conv = await getConversation(email, id);
    if (!conv) return apiError(404, "not_found", "대화를 찾을 수 없습니다.");
    return Response.json({ conversation: conv, messages: await getMessages(id) });
  } catch (error) {
    logError(error, { route: "/api/conversations/messages" });
    return apiError(500, "server_error", "서버 에러가 발생했습니다.");
  }
}
