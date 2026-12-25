-- Use a typed owner-qualified reference so deleting a source also deletes its history.
CREATE TABLE source_revisions (
    user_id uuid NOT NULL,
    workout_id uuid,
    weight_id uuid,
    measurement_id uuid,
    nutrition_id uuid,
    revision bigint NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    origin text NOT NULL CHECK (origin IN ('edit','restore','assignment')),
    snapshot jsonb NOT NULL,
    CHECK (num_nonnulls(workout_id, weight_id, measurement_id, nutrition_id) = 1),
    UNIQUE NULLS NOT DISTINCT (user_id, workout_id, weight_id, measurement_id, nutrition_id, revision),
    FOREIGN KEY (user_id, workout_id) REFERENCES workouts (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, weight_id) REFERENCES weigh_ins (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, measurement_id) REFERENCES circumferences (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, nutrition_id) REFERENCES nutrition (user_id, id) ON DELETE CASCADE
);

-- The installation key survives a restore, independently of login password changes.
CREATE TABLE source_fingerprint_key (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    secret uuid NOT NULL DEFAULT gen_random_uuid()
);
INSERT INTO source_fingerprint_key DEFAULT VALUES;

CREATE TABLE deleted_source_markers (
    user_id uuid NOT NULL REFERENCES accounts,
    kind text NOT NULL CHECK (kind IN ('workouts','bodyweight','measurements','nutrition')),
    fingerprint bytea NOT NULL CHECK (octet_length(fingerprint) = 32),
    PRIMARY KEY (user_id, kind, fingerprint)
);

ALTER TABLE source_revisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE deleted_source_markers ENABLE ROW LEVEL SECURITY;
CREATE POLICY owned ON source_revisions TO poweragent
    USING (user_id = nullif(current_setting('poweragent.user_id', true), '')::uuid);
CREATE POLICY owned ON deleted_source_markers TO poweragent
    USING (user_id = nullif(current_setting('poweragent.user_id', true), '')::uuid);
GRANT SELECT, INSERT ON source_revisions, deleted_source_markers TO poweragent;
GRANT SELECT ON source_fingerprint_key TO poweragent;

-- Invalidate acknowledgements whose payload refers to a deleted record.
-- The submission identity alone prevents a delayed retry from recreating it.
ALTER TABLE period_submissions ADD COLUMN invalidated boolean NOT NULL DEFAULT false;
GRANT UPDATE (workout_id, operation, result, invalidated) ON period_submissions TO poweragent;
