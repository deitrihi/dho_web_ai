// chat 접근 제한 — webapp 로그인 세션(같은 도메인 쿠키)이나 챗봇 키(Authorization: Bearer)를 webapp /auth/check로 확인해 허용 이메일만 통과시킨다
import { NextResponse, type NextRequest } from "next/server";

function page(status: number, message: string, loginUrl: string | null): NextResponse {
  // chat은 webapp /assistant 안의 iframe으로 열리므로, 로그인 링크는 iframe이 아니라 바깥 창(_top)에서 연다
  // (Google 로그인 화면은 iframe 안에 뜰 수 없다)
  const link = loginUrl ? `<p><a href="${loginUrl}" target="_top">로그인하기</a></p>` : "";
  const html = `<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>DHO 챗봇</title>
<style>body{font-family:system-ui,sans-serif;display:flex;min-height:90vh;align-items:center;justify-content:center;
text-align:center;color:#ddd;background:#111}a{color:#6ea8fe}</style></head>
<body><div><p>${message}</p>${link}</div></body></html>`;
  return new NextResponse(html, { status, headers: { "content-type": "text/html; charset=utf-8" } });
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

export async function proxy(request: NextRequest) {
  // 런타임 환경변수는 요청 처리 시점에 읽는다(모듈 최상단에서 읽으면 빌드 때 값이 굳을 수 있음, lib/chat-pipeline.ts makeProviders 참고)
  const webapp = process.env.WEBAPP_INTERNAL_URL ?? "http://localhost:5050";
  const publicUrl = (process.env.WEBAPP_PUBLIC_URL ?? "").replace(/\/$/, "");

  let status = 503;
  let email = "";
  try {
    const headers: Record<string, string> = { cookie: request.headers.get("cookie") ?? "" };
    // 음성 비서 같은 프로그램은 쿠키 대신 챗봇 키(설정 > API 키, 쓰임새 "챗봇")를 보낸다
    const authorization = request.headers.get("authorization");
    if (authorization) headers.authorization = authorization;
    const res = await fetch(`${webapp}/auth/check`, {
      headers,
      cache: "no-store",
    });
    status = res.status;
    email = ((await res.json()) as { email?: string }).email ?? "";
  } catch {
    status = 503;
  }
  if (status === 200) {
    // API 라우트가 사용자를 알 수 있게 확인한 이메일을 넘긴다(밖에서 온 같은 이름 헤더는 덮어쓴다)
    const forwarded = new Headers(request.headers);
    forwarded.set("x-dho-user", email);
    return NextResponse.next({ request: { headers: forwarded } });
  }

  const message =
    status === 401
      ? "챗봇은 로그인한 뒤 쓸 수 있어요."
      : status === 403
        ? `${escapeHtml(email)} 계정은 챗봇 사용 권한이 없어요.`
        : "로그인 상태를 확인하지 못했어요. 잠시 뒤 다시 시도해 주세요.";

  // API 요청(대화 전송)은 화면 대신 JSON으로 거절 — 비용이 드는 모델 호출을 막는 곳
  if (request.nextUrl.pathname.startsWith("/api/")) {
    const code = status === 401 ? "unauthorized" : status === 403 ? "forbidden" : "server_error";
    return NextResponse.json({ error: { code, message } }, { status });
  }
  // 돌아갈 곳은 webapp의 챗봇 래퍼 페이지 /assistant — "/chat"으로 시작하는 경로(/chat-ai 등)는
  // nginx `location /chat` 접두어 매칭에 걸려 chat 컨테이너로 가서 404가 난다(dho_webapp.py chat_ai 참고)
  return page(status, message, status === 401 ? `${publicUrl}/login?next=/assistant` : null);
}

export const config = {
  // 정적 파일(JS/CSS/이미지)은 검사하지 않는다 — 막으면 안내 화면도 못 그림.
  // basePath(/chat) 루트는 아래 패턴에 안 걸려서(실측: 쿠키 없이 /chat이 200) "/"를 따로 넣는다.
  matcher: ["/", "/((?!_next/static|_next/image|favicon.ico).*)"],
};
