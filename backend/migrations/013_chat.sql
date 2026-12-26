-- A recoverable conversation. Only sent questions and finished answers are durable.
CREATE TABLE chat_requests (
    user_id uuid NOT NULL REFERENCES accounts,
    conversation_id uuid NOT NULL,
    id uuid NOT NULL,
    submitted timestamptz NOT NULL DEFAULT clock_timestamp(),
    anchor date NOT NULL,
    question text NOT NULL,
    selection jsonb NOT NULL,
    generation uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('active','stopped','waiting','complete','outdated')),
    plan jsonb,
    reply jsonb,
    dependencies uuid[] NOT NULL DEFAULT '{}',
    PRIMARY KEY (user_id,id)
);
CREATE INDEX chat_turns ON chat_requests (user_id,conversation_id,submitted);
CREATE UNIQUE INDEX chat_generating ON chat_requests (user_id) WHERE status='active';
ALTER TABLE chat_requests ENABLE ROW LEVEL SECURITY;
CREATE POLICY owned ON chat_requests TO poweragent
    USING (user_id = nullif(current_setting('poweragent.user_id', true), '')::uuid);
GRANT SELECT, INSERT, UPDATE, DELETE ON chat_requests TO poweragent;
