-- Existing conversation IDs and request checkpoints remain valid. A new draft
-- has its own predecessor chain. Retired IDs reject delayed writes without text.
DROP INDEX chat_generating;
CREATE UNIQUE INDEX chat_generating ON chat_requests(user_id,conversation_id) WHERE status='active';
ALTER TABLE chat_requests ADD COLUMN excluded boolean NOT NULL DEFAULT false,
    ADD COLUMN evidence_version text,
    ADD COLUMN exercise_id uuid,
    ADD FOREIGN KEY (user_id,exercise_id) REFERENCES exercises(user_id,id);

CREATE TABLE chat_retired (
    user_id uuid REFERENCES accounts, id uuid, PRIMARY KEY (user_id,id)
);

CREATE TABLE memories (
    user_id uuid REFERENCES accounts, id uuid DEFAULT gen_random_uuid(), revision bigint NOT NULL DEFAULT 1,
    kind text NOT NULL CHECK (kind IN ('decision','preference','interpretation','pin','correction','meaning')),
    statement text NOT NULL CHECK (btrim(statement)<>''),
    discussed date NOT NULL DEFAULT current_date,
    origin text NOT NULL, status text NOT NULL DEFAULT 'active'
        CHECK (status IN ('active','historical','needs_review')),
    exercise_id uuid, scope jsonb NOT NULL DEFAULT '{}',
    evidence jsonb NOT NULL DEFAULT '[]', evidence_version text,
    wording text, context text, note_id uuid, field text,
    PRIMARY KEY (user_id,id),
    FOREIGN KEY (user_id,exercise_id) REFERENCES exercises(user_id,id)
);
CREATE TRIGGER identity_guard BEFORE INSERT OR UPDATE ON memories FOR EACH ROW EXECUTE FUNCTION protect_identity();
CREATE UNIQUE INDEX one_pin ON memories(user_id,exercise_id) WHERE kind='pin';
CREATE UNIQUE INDEX one_correction ON memories(user_id,note_id,field,wording) WHERE kind='correction';

-- Only first-hand assertions or the actual interpretation are support.
-- Derived answers reference their inputs in chat_requests.dependencies.
CREATE TABLE memory_support (
    user_id uuid, memory_id uuid, request_id uuid,
    PRIMARY KEY(user_id,memory_id,request_id),
    FOREIGN KEY(user_id,memory_id) REFERENCES memories(user_id,id) ON DELETE CASCADE,
    FOREIGN KEY(user_id,request_id) REFERENCES chat_requests(user_id,id) ON DELETE CASCADE
);
CREATE INDEX supported_by ON memory_support(user_id,request_id);
CREATE TABLE memory_actions (
    user_id uuid REFERENCES accounts, id uuid, result_id uuid,
    PRIMARY KEY(user_id,id)
);
DO $$
DECLARE tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['memories','memory_support','chat_retired','memory_actions'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tbl);
        EXECUTE format('CREATE POLICY owned ON %I TO poweragent USING
            (user_id = nullif(current_setting(''poweragent.user_id'',true), '''')::uuid)',tbl);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO poweragent',tbl);
    END LOOP;
END $$;

ALTER TABLE search_passages
    DROP CONSTRAINT search_passages_check1, DROP CONSTRAINT search_passages_check4,
    ADD COLUMN request_id uuid, ADD COLUMN memory_id uuid,
    ADD FOREIGN KEY(user_id,request_id) REFERENCES chat_requests(user_id,id) ON DELETE CASCADE,
    ADD FOREIGN KEY(user_id,memory_id) REFERENCES memories(user_id,id) ON DELETE CASCADE,
    ADD CHECK (num_nonnulls(workout_id,weight_id,measurement_id,nutrition_id,block_id,phase_id,request_id,memory_id)=1),
    ADD CHECK (note_id=coalesce(set_id,activity_id,workout_id,weight_id,measurement_id,nutrition_id,block_id,phase_id,request_id,memory_id));

ALTER VIEW search_notes RENAME TO training_notes;
CREATE VIEW search_notes WITH (security_invoker=true) AS
    SELECT * FROM training_notes
    UNION ALL
    SELECT r.user_id,'conversations',r.id,1,r.anchor,r.anchor,NULL,r.id,NULL,NULL,r.exercise_id,
           t.field,t.content,true,md5(t.content)::uuid
    FROM chat_requests r CROSS JOIN LATERAL (
        SELECT 'user' AS field,r.question AS content
        UNION ALL
        SELECT 'assistant',string_agg(line->>'text',E'\n' ORDER BY pos)
        FROM jsonb_array_elements((r.reply->'lines') || (r.reply->'evidence')) WITH ORDINALITY x(line,pos)
        WHERE r.status='complete'
    ) t WHERE NOT r.excluded AND t.content ~ '\w'
    UNION ALL
    SELECT m.user_id,'memories',m.id,m.revision,m.discussed,m.discussed,NULL,m.id,NULL,NULL,m.exercise_id,
           m.kind,t.content,true,md5(t.content)::uuid
    FROM memories m CROSS JOIN LATERAL (SELECT concat_ws(' · ',m.wording,m.statement,m.context) AS content) t;
GRANT SELECT ON search_notes TO poweragent;
