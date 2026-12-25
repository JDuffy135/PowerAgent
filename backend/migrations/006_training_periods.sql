-- Earlier workouts had no way to record an explicit decision to stay outside a
-- block. Keep their existing membership and leave that decision unset.
ALTER TABLE workouts ADD COLUMN explicitly_unassigned boolean NOT NULL DEFAULT false,
    ADD CHECK (NOT explicitly_unassigned OR block_id IS NULL);

-- A confirmed write and its outcome commit together for retry after a lost
-- response. Draft previews are read-only and do not need stored state.
CREATE TABLE period_submissions (
    user_id uuid NOT NULL REFERENCES accounts,
    submission_id uuid NOT NULL,
    operation text NOT NULL,
    result jsonb NOT NULL,
    workout_id uuid,
    PRIMARY KEY (user_id, submission_id),
    FOREIGN KEY (user_id, workout_id) REFERENCES workouts (user_id, id) ON DELETE CASCADE
);
ALTER TABLE period_submissions ENABLE ROW LEVEL SECURITY;
CREATE POLICY owned ON period_submissions TO poweragent
    USING (user_id = nullif(current_setting('poweragent.user_id', true), '')::uuid);
GRANT SELECT, INSERT ON period_submissions TO poweragent;
