-- Only unfinished uploads retain the entire selected-type preview. A completed
-- receipt contains counts only. The occurrence owns any remaining question.
ALTER TABLE uploads
    ADD COLUMN started_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN review jsonb,
    ADD COLUMN receipt jsonb,
    ADD CHECK (review IS NULL OR receipt IS NULL);

ALTER TABLE source_occurrences
    ADD COLUMN fingerprint bytea,
    ADD COLUMN decisions jsonb,
    ADD COLUMN pending jsonb,
    ADD COLUMN workout_id uuid,
    ADD COLUMN weight_id uuid,
    ADD COLUMN measurement_id uuid,
    ADD COLUMN nutrition_id uuid,
    ADD CHECK (num_nonnulls(workout_id,weight_id,measurement_id,nutrition_id) <= 1),
    ADD FOREIGN KEY (user_id,workout_id) REFERENCES workouts(user_id,id) ON DELETE CASCADE,
    ADD FOREIGN KEY (user_id,weight_id) REFERENCES weigh_ins(user_id,id) ON DELETE CASCADE,
    ADD FOREIGN KEY (user_id,measurement_id) REFERENCES circumferences(user_id,id) ON DELETE CASCADE,
    ADD FOREIGN KEY (user_id,nutrition_id) REFERENCES nutrition(user_id,id) ON DELETE CASCADE;
CREATE INDEX occurrence_match ON source_occurrences(user_id,fingerprint);
CREATE INDEX occurrence_review ON source_occurrences(user_id,upload_id) WHERE pending IS NOT NULL;
GRANT UPDATE (pending,decisions,workout_id,weight_id,measurement_id,nutrition_id)
    ON source_occurrences TO poweragent;
