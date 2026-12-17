// /api/ask 공통 처리 — 고른 대화에 질문을 저장하고 답을 스트림으로 보내며(data-route → 답 → data-done) 답을 저장한다
import { after } from "next/server";
import {
  createUIMessageStream,
  createUIMessageStreamResponse,
  generateId,
  readUIMessageStream,
  type UIMessage,
  type UIMessageChunk,
} from "ai";
import { runPipeline, toModelHistory } from "@/lib/chat-pipeline";
import { updateSummary, type RouteResult } from "@/lib/conversation-router";
import { addMessage, getMessages, type StoredMessage, type Via } from "@/lib/conversations";
import { logError } from "@/lib/error-log";

export const MAX_QUESTION_CHARS = 1000;

// 답을 쓰는 중인 대화(한 대화에 두 질문이 겹치면 409). 챗 서버가 한 프로세스라 메모리로 충분하다.
const busy = new Set<string>();
export const isBusy = (conversationId: string) => busy.has(conversationId);

export function apiError(status: number, code: string, message: string): Response {
  return Response.json({ error: { code, message } }, { status });
}

// proxy.ts가 /auth/check로 확인한 사용자 이메일을 넣어 준다. 없으면 proxy를 거치지 않은 요청이다.
export function userEmail(req: Request): string | null {
  return req.headers.get("x-dho-user");
}

export function newQuestion(text: string): UIMessage {
  return { id: `q_${generateId()}`, role: "user", parts: [{ type: "text", text }] };
}

function routeData(route: RouteResult) {
  return {
    conversation_id: route.conversation.id,
    title: route.conversation.title,
    created: route.created,
    reason: route.reason,
    confidence: route.confidence,
    candidates: route.candidates,
  };
}

// 이미 저장된 답을 다시 보낸다(같은 client_msg_id로 다시 온 질문)
export function replayAnswer(route: RouteResult, question: StoredMessage, answer: StoredMessage): Response {
  const stream = createUIMessageStream({
    execute: ({ writer }) => {
      writer.write({ type: "start", messageId: answer.id });
      writer.write({ type: "data-route", data: routeData(route), transient: true });
      for (const p of answer.parts) {
        if (p.type !== "text") continue;
        const id = generateId();
        writer.write({ type: "text-start", id });
        writer.write({ type: "text-delta", id, delta: p.text });
        writer.write({ type: "text-end", id });
      }
      writer.write({
        type: "data-done",
        data: { question_id: question.id, answer_id: answer.id, status: answer.status ?? "complete" },
        transient: true,
      });
      writer.write({ type: "finish" });
    },
  });
  return createUIMessageStreamResponse({ stream });
}

// 질문(saved=false면 지금 저장)에 답한다. 부르는 쪽에서 isBusy를 먼저 확인한다.
export function answerStream(opts: {
  route: RouteResult;
  question: UIMessage;
  saved: boolean;
  via: Via;
  clientMsgId: string | null;
}): Response {
  const { route, question, via } = opts;
  const conversationId = route.conversation.id;
  const answerId = `a_${generateId()}`;
  busy.add(conversationId);

  const stream = createUIMessageStream({
    execute: async ({ writer }) => {
      try {
        writer.write({ type: "start", messageId: answerId });
        writer.write({ type: "data-route", data: routeData(route), transient: true });
        if (!opts.saved) await addMessage(conversationId, question, via, opts.clientMsgId);
        const history = await toModelHistory(await getMessages(conversationId));

        // 화면으로 보내는 조각을 그대로 모아 저장할 답 메시지를 만든다
        let feed!: ReadableStreamDefaultController<UIMessageChunk>;
        const copy = new ReadableStream<UIMessageChunk>({ start: (c) => void (feed = c) });
        let answer: UIMessage | undefined;
        const assembled = (async () => {
          for await (const m of readUIMessageStream<UIMessage>({ stream: copy })) answer = m;
        })();
        const emit = (chunk: UIMessageChunk) => {
          writer.write(chunk);
          feed.enqueue(chunk);
        };
        feed.enqueue({ type: "start", messageId: answerId });
        const { incomplete } = await runPipeline(history, emit, { conversationId, via });
        feed.enqueue({ type: "finish" });
        feed.close();
        await assembled;

        const status = incomplete ? "incomplete" : "complete";
        const saved: UIMessage = { id: answerId, role: "assistant", parts: answer?.parts ?? [] };
        await addMessage(conversationId, saved, via, null, status);
        writer.write({ type: "data-done", data: { question_id: question.id, answer_id: answerId, status }, transient: true });
        writer.write({ type: "finish" });
        after(() => updateSummary(conversationId, question, saved).catch((e) => logError(e, { phase: "summary", conversationId })));
      } finally {
        busy.delete(conversationId);
      }
    },
    onError: (error) => {
      logError(error, { route: "/api/ask", conversationId, via });
      return "서버 에러가 발생했습니다.";
    },
  });
  return createUIMessageStreamResponse({ stream });
}
