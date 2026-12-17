// DHO 아카이브 AI 챗봇 메인 페이지 — 왼쪽 대화 목록, 오른쪽 대화(서버에 저장, /api/ask로 질문)
"use client";

import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport, type UIMessage } from "ai";
import { useCallback, useEffect, useRef, useState } from "react";
import { JsonValue, MarkdownText } from "./components/rich-content";

const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const LAST_KEY = "dho-chat-last-conversation";

type Conversation = { id: string; title: string; summary: string | null; last_used_at: string; message_count: number };

export default function Home() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [currentId, setCurrentId] = useState<string | null>(null);
  // 새 대화 화면에서 "알맞은 대화 찾기"를 켜면 서버가 이어갈 대화를 고른다(음성 비서와 같은 방식)
  const [autoFind, setAutoFind] = useState(false);
  const [showList, setShowList] = useState(false);
  // onFinish에서 지금 대화를 읽으려고 둔다(렌더링 중에는 읽지 않는다)
  const currentRef = useRef<string | null>(null);
  useEffect(() => {
    currentRef.current = currentId;
  }, [currentId]);

  const { messages, setMessages, sendMessage, status, error } = useChat({
    transport: new DefaultChatTransport({
      api: `${basePath}/api/ask`,
      // 대화 전체가 아니라 새 질문 하나만 보낸다(앞 대화는 서버에 저장돼 있다)
      prepareSendMessagesRequest: ({ messages, body }) => {
        const last = messages[messages.length - 1];
        const question = last.parts.flatMap((p) => (p.type === "text" ? [p.text] : [])).join("\n");
        return { body: { ...body, question, client_msg_id: last.id, via: "web" } };
      },
    }),
    onData: (part) => {
      if (part.type === "data-route") {
        const id = (part.data as { conversation_id: string }).conversation_id;
        currentRef.current = id;
        setCurrentId(id);
        localStorage.setItem(LAST_KEY, id);
      }
    },
    onFinish: () => {
      void loadList();
      if (currentRef.current) void openConversation(currentRef.current);
    },
  });

  const busy = status === "submitted" || status === "streaming";
  const [input, setInput] = useState("");

  const loadList = useCallback(async () => {
    const res = await fetch(`${basePath}/api/conversations`, { cache: "no-store" });
    if (res.ok) setConversations(((await res.json()) as { conversations: Conversation[] }).conversations);
  }, []);

  const openConversation = useCallback(
    async (id: string) => {
      const res = await fetch(`${basePath}/api/conversations/${id}/messages`, { cache: "no-store" });
      if (!res.ok) {
        localStorage.removeItem(LAST_KEY);
        return;
      }
      const data = (await res.json()) as { messages: UIMessage[] };
      setCurrentId(id);
      setMessages(data.messages);
      localStorage.setItem(LAST_KEY, id);
      setShowList(false);
    },
    [setMessages]
  );

  useEffect(() => {
    void loadList();
    const last = localStorage.getItem(LAST_KEY);
    if (last) void openConversation(last);
  }, [loadList, openConversation]);

  function newConversation() {
    setCurrentId(null);
    setMessages([]);
    localStorage.removeItem(LAST_KEY);
    setShowList(false);
  }

  async function rename(c: Conversation) {
    const title = window.prompt("대화 이름", c.title)?.trim();
    if (!title || title === c.title) return;
    await fetch(`${basePath}/api/conversations/${c.id}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ title }),
    });
    void loadList();
  }

  async function remove(c: Conversation) {
    if (!window.confirm(`"${c.title}" 대화를 지울까요?`)) return;
    await fetch(`${basePath}/api/conversations/${c.id}`, { method: "DELETE" });
    if (c.id === currentId) newConversation();
    void loadList();
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    sendMessage({ text }, { body: { conversation: currentId ?? (autoFind ? "auto" : "new") } });
    setInput("");
  }

  const current = conversations.find((c) => c.id === currentId);

  return (
    <div className="d-flex flex-grow-1 bg-body text-body" style={{ minHeight: 0 }}>
      <aside
        className={(showList ? "d-flex" : "d-none") + " d-md-flex flex-column border-end bg-body-tertiary flex-shrink-0"}
        style={{ width: "16rem" }}
      >
        <div className="p-2 border-bottom">
          <button type="button" className="btn btn-sm btn-primary w-100" onClick={newConversation} disabled={busy}>
            + 새 대화
          </button>
        </div>
        <nav className="flex-grow-1 overflow-auto p-1">
          {conversations.length === 0 && <p className="small text-body-secondary p-2 mb-0">아직 대화가 없어요.</p>}
          {conversations.map((c) => (
            <div
              key={c.id}
              className={"d-flex align-items-center rounded small " + (c.id === currentId ? "bg-primary-subtle" : "")}
            >
              <button
                type="button"
                className="btn btn-sm btn-link text-body text-decoration-none text-start text-truncate flex-grow-1"
                onClick={() => openConversation(c.id)}
                disabled={busy}
                title={c.summary ?? c.title}
              >
                {c.title}
              </button>
              <button type="button" className="btn btn-sm btn-link link-secondary px-1" onClick={() => rename(c)} disabled={busy} title="이름 바꾸기">
                ✏️
              </button>
              <button type="button" className="btn btn-sm btn-link link-secondary px-1" onClick={() => remove(c)} disabled={busy} title="지우기">
                🗑
              </button>
            </div>
          ))}
        </nav>
      </aside>

      <div className="d-flex flex-column flex-grow-1" style={{ minWidth: 0 }}>
      <header className="d-flex align-items-center justify-content-between gap-2 border-bottom bg-body px-3 py-2">
        <button type="button" className="btn btn-sm btn-outline-secondary d-md-none" onClick={() => setShowList((v) => !v)}>
          ☰
        </button>
        <div className="flex-grow-1" style={{ minWidth: 0 }}>
          <h1 className="fs-6 fw-bold mb-0">대항해시대 온라인 DB 아카이브 — AI 검색</h1>
          <p className="small text-body-secondary mb-0 text-truncate">{current?.title ?? "새 대화"}</p>
        </div>
        <a href={`${basePath}/logs`} className="small link-secondary">
          에러 로그
        </a>
      </header>

      <main className="mx-auto w-100 flex-grow-1 overflow-auto p-3 d-flex flex-column gap-3" style={{ maxWidth: "48rem" }}>
        {messages.length === 0 && (
          <p className="small text-body-secondary">
            예: &quot;준사관 우대 스킬 알려줘&quot;, &quot;코모두스 황제의 검 어디서 구해?&quot;
          </p>
        )}
        {messages.map((m, idx) => {
          const hasText = m.parts.some((part) => part.type === "text");
          const stalled =
            m.role === "assistant" &&
            ((!hasText && !busy && idx === messages.length - 1) || (m as { status?: string }).status === "incomplete");
          return (
          <div key={m.id} className={"d-flex " + (m.role === "user" ? "justify-content-end" : "justify-content-start")}>
            <div style={{ maxWidth: "85%" }}>
              <div
                className={
                  "rounded-3 px-3 py-2 small " +
                  (m.role === "user" ? "bg-primary text-white" : "bg-body-secondary border")
                }
              >
                {m.parts.map((part, i) => {
                  if (part.type === "text") {
                    return <MarkdownText key={i} text={part.text} />;
                  }
                  if (part.type === "dynamic-tool" || part.type.startsWith("tool-")) {
                    const p = part as {
                      type: string;
                      toolName?: string;
                      state: string;
                      input?: unknown;
                      output?: unknown;
                      errorText?: string;
                    };
                    const name = p.toolName ?? p.type.replace(/^tool-/, "");
                    const finished = p.state === "output-available" || p.state === "output-error";
                    return (
                      <details key={i} className="my-1 rounded border bg-body-tertiary">
                        <summary className="chat-tool-summary px-2 py-1 font-monospace text-body-secondary" style={{ fontSize: "0.7rem" }}>
                          🔧 {name}
                          {p.input ? ` ${JSON.stringify(p.input)}` : ""} — {p.state}
                        </summary>
                        {finished && (
                          <div className="border-top px-2 py-2" style={{ fontSize: "0.7rem" }}>
                            {p.state === "output-available" && <JsonValue value={p.output} />}
                            {p.state === "output-error" && (
                              <span className="text-danger">{p.errorText}</span>
                            )}
                          </div>
                        )}
                      </details>
                    );
                  }
                  return null;
                })}
              </div>
              {stalled && (
                <p className="mt-1 small text-warning">
                  ⚠️ 도구 호출 한도에 도달해 답변을 끝맺지 못했습니다. 질문을 좀 더 구체적으로
                  나눠서 다시 물어봐 주세요.
                </p>
              )}
            </div>
          </div>
          );
        })}
        {error && (
          <p className="small text-danger">오류가 발생했습니다: {error.message}</p>
        )}
      </main>

      <form onSubmit={handleSubmit} className="border-top p-3">
        <div className="mx-auto d-flex gap-2" style={{ maxWidth: "48rem" }}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="질문을 입력하세요"
            className="form-control"
            disabled={busy}
          />
          <button type="submit" disabled={busy || !input.trim()} className="btn btn-primary">
            전송
          </button>
        </div>
        {currentId === null && (
          <div className="mx-auto form-check small mt-2" style={{ maxWidth: "48rem" }}>
            <input
              id="auto-find"
              type="checkbox"
              className="form-check-input"
              checked={autoFind}
              onChange={(e) => setAutoFind(e.target.checked)}
            />
            <label htmlFor="auto-find" className="form-check-label text-body-secondary">
              이어 묻는 질문이면 알맞은 대화를 찾아서 이어가기
            </label>
          </div>
        )}
      </form>
      </div>
    </div>
  );
}
