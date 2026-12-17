// GET /api/conversations — 내 대화 목록(최근 질문 순)
import { apiError, userEmail } from "@/lib/ask";
import { listConversations } from "@/lib/conversations";
import { logError } from "@/lib/error-log";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const email = userEmail(req);
  if (!email) return apiError(401, "unauthorized", "로그인이 필요합니다.");
  try {
    return Response.json({ conversations: await listConversations(email) });
  } catch (error) {
    logError(error, { route: "/api/conversations" });
    return apiError(500, "server_error", "서버 에러가 발생했습니다.");
  }
}
