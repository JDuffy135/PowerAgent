
-- An explicit answer applies to the candidates that were reviewed together.
CREATE TABLE weigh_in_order (
    user_id uuid NOT NULL,
    logged_on date NOT NULL,
    latest_id uuid NOT NULL,
    candidates uuid[] NOT NULL CHECK (cardinality(candidates) > 1 AND latest_id = ANY(candidates)),
    PRIMARY KEY (user_id, logged_on),
    FOREIGN KEY (user_id, latest_id)
        REFERENCES weigh_ins (user_id, id) ON DELETE CASCADE
);

ALTER TABLE nutrition ADD COLUMN notes text;
CREATE TABLE nutrition_revisions (
    user_id uuid NOT NULL,
    nutrition_id uuid NOT NULL,
    revision bigint NOT NULL,
    previous jsonb NOT NULL,
    replaced_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, nutrition_id, revision),
    FOREIGN KEY (user_id, nutrition_id) REFERENCES nutrition (user_id, id) ON DELETE CASCADE
);

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['weigh_in_order', 'nutrition_revisions'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('CREATE POLICY owned ON %I TO poweragent
             USING (user_id = nullif(current_setting(''poweragent.user_id'', true), '''')::uuid)', t);
    END LOOP;
END $$;
GRANT SELECT, INSERT, UPDATE, DELETE ON weigh_in_order TO poweragent;
GRANT SELECT, INSERT ON nutrition_revisions TO poweragent;
