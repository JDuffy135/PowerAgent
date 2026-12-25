-- Pre-existing development accounts keep their IDs and cannot be claimed.
ALTER TABLE accounts ADD COLUMN setup_complete boolean NOT NULL DEFAULT false;
REVOKE INSERT ON accounts FROM poweragent;
GRANT INSERT (user_id) ON accounts TO poweragent;

CREATE TABLE credentials (
    user_id uuid PRIMARY KEY REFERENCES accounts,
    username text NOT NULL UNIQUE,
    password_hash text NOT NULL
);

-- Only the host operator can issue codes. A new reset replaces the previous one.
CREATE TABLE invitations (
    digest bytea PRIMARY KEY,
    expires_at timestamptz NOT NULL
);
CREATE TABLE password_resets (
    user_id uuid PRIMARY KEY REFERENCES credentials,
    digest bytea NOT NULL UNIQUE,
    expires_at timestamptz NOT NULL
);
CREATE TABLE sessions (
    digest bytea PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES credentials,
    expires_at timestamptz NOT NULL
);
CREATE INDEX sessions_by_owner ON sessions(user_id);
CREATE TABLE login_attempts (
    username text PRIMARY KEY,
    failures integer NOT NULL,
    until_at timestamptz NOT NULL
);

GRANT SELECT, INSERT ON credentials TO poweragent;
GRANT UPDATE (password_hash) ON credentials TO poweragent;
GRANT SELECT, DELETE ON invitations, password_resets TO poweragent;
GRANT SELECT, INSERT, DELETE ON sessions TO poweragent;
GRANT SELECT, INSERT, UPDATE, DELETE ON login_attempts TO poweragent;

-- Fail closed even for a service query missing its owner predicate.
-- The API sets this transaction-local value from the validated session.
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['accounts','profiles','exercises','blocks','phases',
        'workouts','program_days','activities','activity_groups','activity_sets',
        'uploads','source_occurrences','workout_sources','weigh_ins',
        'circumferences','nutrition'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('CREATE POLICY owned ON %I TO poweragent USING
            (user_id = nullif(current_setting(''poweragent.user_id'', true), '''')::uuid)', t);
    END LOOP;
END $$;
