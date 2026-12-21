// 답을 찾는 동안 실행된 도구 호출들을 한 줄 진행 표시로 접어 두고, 누르면 호출마다 입력과 결과를 펼쳐 보여 주는 컴포넌트
"use client";

import { JsonValue } from "./rich-content";

export type ToolPart = {
  type: string;
  toolName?: string;
  state: string;
  input?: unknown;
  output?: unknown;
  errorText?: string;
};

const FAILED = new Set(["output-error", "output-denied"]);
const STATE_LABEL: Record<string, string> = {
  "output-available": "완료",
  "output-error": "실패",
  "output-denied": "거부됨",
};

function isFinished(p: ToolPart) {
  return p.state === "output-available" || FAILED.has(p.state);
}

// active: 이 메시지가 지금 답을 받는 중이고 도구 묶음이 맨 끝(아직 답 글이 안 나옴)일 때
export function ToolSteps({ parts, active }: { parts: ToolPart[]; active: boolean }) {
  const done = parts.filter(isFinished).length;
  const failed = parts.filter((p) => FAILED.has(p.state)).length;

  return (
    <details className="chat-tools my-1 rounded border bg-body-tertiary">
      <summary className="chat-tools-summary px-2 py-2 text-body-secondary">
        {active ? (
          <>
            <span className="spinner-border spinner-border-sm flex-shrink-0" aria-hidden="true" />
            <span>자료 찾는 중 · {done}번 조회함</span>
          </>
        ) : (
          <span>
            자료 {parts.length}번 조회함{failed > 0 && <span className="text-danger"> · {failed}번 실패</span>}
          </span>
        )}
      </summary>
      <div className="d-flex flex-column gap-1 border-top p-2">
        {parts.map((p, i) => {
          const name = p.toolName ?? p.type.replace(/^tool-/, "");
          const finished = isFinished(p);
          return (
            <details key={i} className="chat-tool rounded border bg-body">
              <summary className="chat-tools-summary px-2 py-1 font-monospace">
                <span className="text-break">{name}</span>
                <span className={FAILED.has(p.state) ? "text-danger" : "text-body-secondary"}>
                  · {STATE_LABEL[p.state] ?? "실행 중"}
                </span>
              </summary>
              <div className="chat-tool-body border-top px-2 py-2">
                {p.input !== undefined && (
                  <pre className="mb-2 font-monospace text-body-secondary">{JSON.stringify(p.input, null, 1)}</pre>
                )}
                {finished && p.state === "output-available" && <JsonValue value={p.output} />}
                {finished && p.state !== "output-available" && <span className="text-danger">{p.errorText}</span>}
              </div>
            </details>
          );
        })}
      </div>
    </details>
  );
}
