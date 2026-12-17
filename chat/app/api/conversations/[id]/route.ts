// PATCH /api/conversations/{id} — 제목 바꾸기, DELETE — 대화 지우기
import { apiError, userEmail } from "@/lib/ask";
import { deleteConversation, renameConversation } from "@/lib/conversations";
import { logError } from "@/lib/error-log";

export const runtime = "nodejs";

type Ctx = { params: Promise<{ id: string }> };

export async function PATCH(req: Request, ctx: Ctx) {
  const email = userEmail(req);
  if (!email) return apiError(401, "unauthorized", "로그인이 필요합니다.");
  try {
    const { id } = await ctx.params;
    const body = (await req.json().catch(() => ({}))) as { title?: unknown };
    const title = typeof body.title === "string" ? body.title.trim().slice(0, 40) : "";
    if (!title) return apiError(422, "empty_title", "제목을 입력하세요.");
    const conv = await renameConversation(email, id, title);
    return conv ? Response.json(conv) : apiError(404, "not_found", "대화를 찾을 수 없습니다.");
  } catch (error) {
    logError(error, { route: "/api/conversations PATCH" });
    return apiError(500, "server_error", "서버 에러가 발생했습니다.");
  }
}

export async function DELETE(req: Request, ctx: Ctx) {
  const email = userEmail(req);
  if (!email) return apiError(401, "unauthorized", "로그인이 필요합니다.");
  try {
    const { id } = await ctx.params;
    return (await deleteConversation(email, id))
      ? new Response(null, { status: 204 })
      : apiError(404, "not_found", "대화를 찾을 수 없습니다.");
  } catch (error) {
    logError(error, { route: "/api/conversations DELETE" });
    return apiError(500, "server_error", "서버 에러가 발생했습니다.");
  }
}
