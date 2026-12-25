-- Signup takes a shared configuration lock before inserting the account.
ALTER TABLE accounts ALTER COLUMN created_at SET DEFAULT clock_timestamp();

CREATE TABLE model_configuration_notices (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    issued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    hosted_roles jsonb NOT NULL
);

CREATE TABLE model_configuration (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    revision uuid NOT NULL DEFAULT gen_random_uuid(),
    selection jsonb NOT NULL DEFAULT '{}',
    active_notice uuid REFERENCES model_configuration_notices
);
INSERT INTO model_configuration DEFAULT VALUES;

CREATE TABLE model_notice_deliveries (
    user_id uuid NOT NULL REFERENCES accounts ON DELETE CASCADE,
    notice_id uuid NOT NULL REFERENCES model_configuration_notices,
    delivered_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (user_id, notice_id)
);
ALTER TABLE model_notice_deliveries ENABLE ROW LEVEL SECURITY;
CREATE POLICY owned ON model_notice_deliveries TO poweragent
    USING (user_id = nullif(current_setting('poweragent.user_id', true), '')::uuid);

GRANT SELECT, UPDATE ON model_configuration TO poweragent;
GRANT SELECT, INSERT ON model_configuration_notices, model_notice_deliveries TO poweragent;
