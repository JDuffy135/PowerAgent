-- One row per piece of text the lifter wrote. Search always reads it live, so an
-- edit or deletion takes effect at once. The view runs with the caller's row
-- security. Imported excerpts, paused reviews and pending proposals stay out.
CREATE VIEW search_notes WITH (security_invoker = true) AS
    SELECT n.*, md5(n.content)::uuid AS digest FROM (
        SELECT w.user_id, 'workouts' AS kind, w.id AS source_id, w.revision,
               w.logged_on AS first_on, w.logged_on AS last_on, w.block_id,
               t.note_id, t.activity_id, t.set_id, t.exercise_id, t.field, t.content, t.by_meaning
        FROM workouts w CROSS JOIN LATERAL (
            SELECT w.id AS note_id, NULL::uuid AS activity_id, NULL::uuid AS set_id, NULL::uuid AS exercise_id,
                   v.field, v.content, v.by_meaning
            FROM (VALUES ('description', w.description, false), ('notes', w.notes, true)) v(field, content, by_meaning)
            UNION ALL
            SELECT a.id, a.id, NULL, a.exercise_id, v.field, v.content, v.by_meaning
            FROM activities a CROSS JOIN LATERAL
                (VALUES ('notes', a.notes, true), ('equipment', a.equipment, false)) v(field, content, by_meaning)
            WHERE (a.user_id, a.workout_id) = (w.user_id, w.id)
            UNION ALL
            SELECT s.id, s.activity_id, s.id, a.exercise_id, 'notes', s.notes, true
            FROM activity_sets s JOIN activities a
                ON (a.user_id, a.workout_id, a.id) = (s.user_id, s.workout_id, s.activity_id)
            WHERE (s.user_id, s.workout_id) = (w.user_id, w.id)
        ) t
        UNION ALL
        SELECT b.user_id, 'blocks', b.id, b.revision, b.starts_on, b.ends_on, b.id,
               b.id, NULL, NULL, NULL, v.field, v.content, v.by_meaning
        FROM blocks b CROSS JOIN LATERAL
            (VALUES ('name', b.name, false), ('goal', b.goal, true), ('notes', b.notes, true)) v(field, content, by_meaning)
        UNION ALL
        SELECT p.user_id, 'phases', p.id, p.revision, p.starts_on, p.ends_on, NULL,
               p.id, NULL, NULL, NULL, v.field, v.content, v.by_meaning
        FROM phases p CROSS JOIN LATERAL
            (VALUES ('name', p.name, false), ('notes', p.notes, true)) v(field, content, by_meaning)
        UNION ALL
        SELECT user_id, 'bodyweight', id, revision, logged_on, logged_on, NULL, id, NULL, NULL, NULL, 'notes', notes, true
        FROM weigh_ins
        UNION ALL
        SELECT user_id, 'measurements', id, revision, logged_on, logged_on, NULL, id, NULL, NULL, NULL, 'notes', notes, true
        FROM circumferences
        UNION ALL
        SELECT user_id, 'nutrition', id, revision, logged_on, logged_on, NULL, id, NULL, NULL, NULL, 'notes', notes, true
        FROM nutrition
    ) n WHERE n.content ~ '\w';
GRANT SELECT ON search_notes TO poweragent;

-- Rebuildable meaning index. It holds positions and vectors, never a copy of the
-- text. A passage counts only while its digest matches the current note.
CREATE TABLE search_passages (
    user_id uuid NOT NULL REFERENCES accounts,
    note_id uuid NOT NULL,
    field text NOT NULL,
    digest uuid NOT NULL,
    method text NOT NULL,
    starts integer NOT NULL CHECK (starts >= 0),
    ends integer NOT NULL CHECK (ends > starts),
    embedding vector NOT NULL,
    workout_id uuid,
    activity_id uuid,
    set_id uuid,
    weight_id uuid,
    measurement_id uuid,
    nutrition_id uuid,
    block_id uuid,
    phase_id uuid,
    CHECK (num_nonnulls(workout_id, weight_id, measurement_id, nutrition_id, block_id, phase_id) = 1),
    CHECK (activity_id IS NULL OR workout_id IS NOT NULL),
    CHECK (set_id IS NULL OR activity_id IS NOT NULL),
    CHECK (note_id = coalesce(set_id, activity_id, workout_id, weight_id, measurement_id, nutrition_id, block_id, phase_id)),
    PRIMARY KEY (user_id, note_id, field, digest, method, starts),
    FOREIGN KEY (user_id, workout_id) REFERENCES workouts (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, workout_id, activity_id) REFERENCES activities (user_id, workout_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, set_id) REFERENCES activity_sets (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, weight_id) REFERENCES weigh_ins (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, measurement_id) REFERENCES circumferences (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, nutrition_id) REFERENCES nutrition (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, block_id) REFERENCES blocks (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, phase_id) REFERENCES phases (user_id, id) ON DELETE CASCADE
);
-- Deleting a source looks up its passages through these keys.
CREATE INDEX passages_by_workout ON search_passages (user_id, workout_id, activity_id);
CREATE INDEX passages_by_set ON search_passages (user_id, set_id) WHERE set_id IS NOT NULL;

ALTER TABLE search_passages ENABLE ROW LEVEL SECURITY;
CREATE POLICY owned ON search_passages TO poweragent
    USING (user_id = nullif(current_setting('poweragent.user_id', true), '')::uuid);
GRANT SELECT, INSERT, DELETE ON search_passages TO poweragent;
