// 사용자별 대화 목록과 메시지를 PostgreSQL에 저장하고 읽는 함수 모음(plan-chat-conversations.md)
import type { UIMessage } from "ai";
import { Pool, type PoolClient, type QueryResultRow } from "pg";

export const DEFAULT_TITLE = "새 대화";

let pool: Pool | undefined;
function getPool(): Pool {
  if (!pool) pool = new Pool({ connectionString: process.env.DATABASE_URL });
  return pool;
}

// 테이블은 처음 쓸 때 한 번 만든다(웹앱이 아니라 챗봇만 쓰는 테이블). 실패하면 다음 요청에서 다시 시도.
let schemaReady: Promise<void> | undefined;
function ensureSchema(): Promise<void> {
  if (!schemaReady) {
    schemaReady = (async () => {
      const c = await getPool().connect();
      try {
        await c.query("BEGIN");
        // 두 컨테이너·요청이 동시에 만들지 않게 잠금(이미 있으면 IF NOT EXISTS라 금방 끝난다)
        await c.query("SELECT pg_advisory_xact_lock(hashtext('chat_conversations_schema'))");
        await c.query(`CREATE TABLE IF NOT EXISTS chat_conversations (
          id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
          user_email TEXT NOT NULL,
          title TEXT NOT NULL DEFAULT '${DEFAULT_TITLE}',
          title_set BOOLEAN NOT NULL DEFAULT false,
          summary TEXT,
          summary_embedding vector(1536),
          last_used_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          created_at TIMESTAMPTZ NOT NULL DEFAULT now())`);
        await c.query(
          "CREATE INDEX IF NOT EXISTS chat_conversations_user_idx ON chat_conversations (user_email, last_used_at DESC)"
        );
        await c.query(`CREATE TABLE IF NOT EXISTS chat_messages (
          id TEXT PRIMARY KEY,
          conversation_id UUID NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
          seq BIGSERIAL,
          role TEXT NOT NULL,
          parts JSONB NOT NULL,
          via TEXT NOT NULL DEFAULT 'web',
          client_msg_id TEXT,
          status TEXT,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now())`);
        await c.query("CREATE INDEX IF NOT EXISTS chat_messages_conv_idx ON chat_messages (conversation_id, seq)");
        await c.query(
          "CREATE UNIQUE INDEX IF NOT EXISTS chat_messages_client_msg_idx ON chat_messages (client_msg_id) WHERE client_msg_id IS NOT NULL"
        );
        await c.query("COMMIT");
      } catch (e) {
        await c.query("ROLLBACK").catch(() => {});
        schemaReady = undefined;
        throw e;
      } finally {
        c.release();
      }
    })();
  }
  return schemaReady;
}

async function q<T extends QueryResultRow = QueryResultRow>(sql: string, params: unknown[] = []): Promise<T[]> {
  await ensureSchema();
  return (await getPool().query<T>(sql, params)).rows;
}

async function tx<T>(fn: (c: PoolClient) => Promise<T>): Promise<T> {
  await ensureSchema();
  const c = await getPool().connect();
  try {
    await c.query("BEGIN");
    const result = await fn(c);
    await c.query("COMMIT");
    return result;
  } catch (e) {
    await c.query("ROLLBACK").catch(() => {});
    throw e;
  } finally {
    c.release();
  }
}

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export function isUuid(s: string): boolean {
  return UUID_RE.test(s);
}

export type ConversationSummary = {
  id: string;
  title: string;
  summary: string | null;
  last_used_at: string;
  message_count: number;
};

export type Via = "web" | "voice";

export type StoredMessage = UIMessage & {
  via?: Via;
  status?: string | null;
  created_at?: string;
};

export function vectorLiteral(vec: number[]): string {
  return `[${vec.join(",")}]`;
}

export async function listConversations(email: string): Promise<ConversationSummary[]> {
  return q<ConversationSummary>(
    `SELECT c.id, c.title, c.summary, c.last_used_at,
            (SELECT COUNT(*) FROM chat_messages m WHERE m.conversation_id = c.id)::int AS message_count
     FROM chat_conversations c WHERE c.user_email = $1 ORDER BY c.last_used_at DESC`,
    [email]
  );
}

export async function getConversation(email: string, id: string): Promise<ConversationSummary | null> {
  if (!isUuid(id)) return null;
  const rows = await q<ConversationSummary>(
    `SELECT c.id, c.title, c.summary, c.last_used_at,
            (SELECT COUNT(*) FROM chat_messages m WHERE m.conversation_id = c.id)::int AS message_count
     FROM chat_conversations c WHERE c.user_email = $1 AND c.id = $2`,
    [email, id]
  );
  return rows[0] ?? null;
}

export async function createConversation(email: string): Promise<ConversationSummary> {
  const rows = await q<ConversationSummary>(
    `INSERT INTO chat_conversations (user_email) VALUES ($1)
     RETURNING id, title, summary, last_used_at, 0 AS message_count`,
    [email]
  );
  return rows[0];
}

export async function renameConversation(email: string, id: string, title: string): Promise<ConversationSummary | null> {
  if (!isUuid(id)) return null;
  const rows = await q<{ id: string }>(
    "UPDATE chat_conversations SET title = $3, title_set = true WHERE user_email = $1 AND id = $2 RETURNING id",
    [email, id, title]
  );
  return rows.length ? getConversation(email, id) : null;
}

export async function deleteConversation(email: string, id: string): Promise<boolean> {
  if (!isUuid(id)) return false;
  const rows = await q("DELETE FROM chat_conversations WHERE user_email = $1 AND id = $2 RETURNING id", [email, id]);
  return rows.length > 0;
}

export async function getMessages(conversationId: string): Promise<StoredMessage[]> {
  const rows = await q<{ id: string; role: UIMessage["role"]; parts: UIMessage["parts"]; via: Via; status: string | null; created_at: string }>(
    "SELECT id, role, parts, via, status, created_at FROM chat_messages WHERE conversation_id = $1 ORDER BY seq",
    [conversationId]
  );
  return rows.map((r) => ({ id: r.id, role: r.role, parts: r.parts, via: r.via, status: r.status, created_at: r.created_at }));
}

export async function addMessage(
  conversationId: string,
  message: UIMessage,
  via: Via,
  clientMsgId: string | null,
  status: string | null = null
): Promise<void> {
  await q(
    `INSERT INTO chat_messages (id, conversation_id, role, parts, via, client_msg_id, status)
     VALUES ($1, $2, $3, $4, $5, $6, $7)`,
    [message.id, conversationId, message.role, JSON.stringify(message.parts), via, clientMsgId, status]
  );
  // last_used_at은 마지막 질문 시각(대화 고르기의 "이어 묻기" 기준)
  if (message.role === "user") await q("UPDATE chat_conversations SET last_used_at = now() WHERE id = $1", [conversationId]);
}

// 같은 client_msg_id로 다시 온 질문 — 그 질문과(있으면) 바로 뒤 답
export async function findByClientMsgId(
  email: string,
  clientMsgId: string
): Promise<{ conversation: ConversationSummary; question: StoredMessage; answer: StoredMessage | null } | null> {
  const rows = await q<{ id: string; conversation_id: string; seq: string }>(
    `SELECT m.id, m.conversation_id, m.seq FROM chat_messages m
     JOIN chat_conversations c ON c.id = m.conversation_id
     WHERE m.client_msg_id = $1 AND c.user_email = $2`,
    [clientMsgId, email]
  );
  if (!rows.length) return null;
  const conversation = await getConversation(email, rows[0].conversation_id);
  const messages = await getMessages(rows[0].conversation_id);
  const i = messages.findIndex((m) => m.id === rows[0].id);
  if (!conversation || i < 0) return null;
  const next = messages[i + 1];
  return { conversation, question: messages[i], answer: next && next.role === "assistant" ? next : null };
}

// 질문 하나(그리고 바로 뒤 답)를 원래 대화에서 빼서 새 대화로 옮긴다 — "아니, 새 대화로".
// 옮긴 질문은 새 대화에서 다시 답하므로 답은 지운다. 원래 대화가 비면 원래 대화도 지운다.
export async function moveQuestionToNewConversation(
  email: string,
  messageId: string
): Promise<{ conversation: ConversationSummary; question: StoredMessage } | null> {
  return tx(async (c) => {
    const found = await c.query<{ conversation_id: string; seq: string; role: string; parts: UIMessage["parts"]; via: Via }>(
      `SELECT m.conversation_id, m.seq, m.role, m.parts, m.via FROM chat_messages m
       JOIN chat_conversations cv ON cv.id = m.conversation_id
       WHERE m.id = $1 AND cv.user_email = $2 FOR UPDATE OF m`,
      [messageId, email]
    );
    const row = found.rows[0];
    if (!row || row.role !== "user") return null;
    // 바로 뒤 답(다음 seq의 assistant)만 지운다 — 그 뒤 질문은 원래 대화에 남는다
    await c.query(
      `DELETE FROM chat_messages WHERE id = (
         SELECT id FROM chat_messages WHERE conversation_id = $1 AND seq > $2 ORDER BY seq LIMIT 1)
       AND role = 'assistant'`,
      [row.conversation_id, row.seq]
    );
    const created = await c.query<{ id: string }>("INSERT INTO chat_conversations (user_email) VALUES ($1) RETURNING id", [email]);
    const newId = created.rows[0].id;
    await c.query("UPDATE chat_messages SET conversation_id = $1, status = NULL WHERE id = $2", [newId, messageId]);
    await c.query(
      `DELETE FROM chat_conversations WHERE id = $1 AND NOT EXISTS (SELECT 1 FROM chat_messages WHERE conversation_id = $1)`,
      [row.conversation_id]
    );
    // 원래 대화의 요약은 다음 답 때 다시 쓴다(옮긴 질문 내용이 남아 있을 수 있음)
    return {
      conversation: { id: newId, title: DEFAULT_TITLE, summary: null, last_used_at: new Date().toISOString(), message_count: 1 },
      question: { id: messageId, role: "user", parts: row.parts, via: row.via },
    };
  });
}

export async function deleteMessage(id: string): Promise<void> {
  await q("DELETE FROM chat_messages WHERE id = $1", [id]);
}

export type ConversationMeta = { title: string; title_set: boolean; summary: string | null };

export async function getMeta(id: string): Promise<ConversationMeta | null> {
  const rows = await q<ConversationMeta>("SELECT title, title_set, summary FROM chat_conversations WHERE id = $1", [id]);
  return rows[0] ?? null;
}

export async function saveSummary(
  id: string,
  summary: string,
  embedding: number[] | null,
  title: string | null
): Promise<void> {
  await q(
    `UPDATE chat_conversations SET summary = $2, summary_embedding = $3::vector,
       title = CASE WHEN $4::text IS NOT NULL AND NOT title_set THEN $4 ELSE title END,
       title_set = title_set OR $4::text IS NOT NULL
     WHERE id = $1`,
    [id, summary, embedding ? vectorLiteral(embedding) : null, title]
  );
}

export type Candidate = { id: string; title: string; summary: string | null; score: number };

// 요약 임베딩이 질문과 가까운 내 대화 상위 n개(코사인 유사도)
export async function similarConversations(email: string, embedding: number[], n = 3): Promise<Candidate[]> {
  return q<Candidate>(
    `SELECT id, title, summary, 1 - (summary_embedding <=> $2::vector) AS score
     FROM chat_conversations WHERE user_email = $1 AND summary_embedding IS NOT NULL
     ORDER BY summary_embedding <=> $2::vector LIMIT $3`,
    [email, vectorLiteral(embedding), n]
  );
}

export async function lastUsedConversation(email: string): Promise<(ConversationSummary & { age_seconds: number }) | null> {
  const rows = await q<ConversationSummary & { age_seconds: number }>(
    `SELECT c.id, c.title, c.summary, c.last_used_at, 0 AS message_count,
            EXTRACT(EPOCH FROM now() - c.last_used_at)::float AS age_seconds
     FROM chat_conversations c
     WHERE c.user_email = $1 AND EXISTS (SELECT 1 FROM chat_messages m WHERE m.conversation_id = c.id)
     ORDER BY c.last_used_at DESC LIMIT 1`,
    [email]
  );
  return rows[0] ?? null;
}

export async function conversationsForNaming(email: string): Promise<{ id: string; title: string }[]> {
  return q<{ id: string; title: string }>(
    "SELECT id, title FROM chat_conversations WHERE user_email = $1 ORDER BY last_used_at DESC",
    [email]
  );
}
