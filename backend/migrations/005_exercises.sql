ALTER TABLE accounts ADD COLUMN library_revision bigint NOT NULL DEFAULT 1;
GRANT UPDATE (library_revision) ON accounts TO poweragent;

ALTER TABLE exercises
    ADD COLUMN creation_key uuid,
    ADD UNIQUE (user_id, creation_key),
    ADD COLUMN manufacturer text,
    ADD COLUMN machine text,
    ADD COLUMN grip text,
    ADD COLUMN execution text CHECK (execution IN ('unilateral','bilateral')),
    ADD COLUMN distinguishing_label text,
    ADD COLUMN resistance text NOT NULL DEFAULT 'unknown'
        CHECK (resistance IN ('unknown','weight','setting','band','fixed')),
    ADD COLUMN bodyweight boolean NOT NULL DEFAULT false,
    ADD COLUMN load_meaning text CHECK (load_meaning IN ('total','per_hand','per_side','added','assistance')),
    ADD COLUMN import_weight_unit weight_unit,
    ADD CHECK (load_meaning IS NULL OR resistance = 'weight');

CREATE TABLE exercise_aliases (
    user_id uuid NOT NULL,
    exercise_id uuid NOT NULL,
    label text NOT NULL CHECK (btrim(label) <> ''),
    alias_key text NOT NULL CHECK (btrim(alias_key) <> ''),
    PRIMARY KEY (user_id, alias_key),
    FOREIGN KEY (user_id, exercise_id) REFERENCES exercises (user_id, id) ON DELETE CASCADE
);
CREATE INDEX exercise_aliases_by_exercise ON exercise_aliases (user_id, exercise_id);

-- Independent timelines allow changes to one setting without copying another
-- setting forward. A baseline at -infinity covers dates before signup.
CREATE TABLE exercise_settings (
    user_id uuid NOT NULL,
    exercise_id uuid NOT NULL,
    setting text NOT NULL CHECK (setting IN ('type','muscles')),
    effective_on date NOT NULL,
    value jsonb NOT NULL,
    CHECK (
        (setting = 'type' AND (value = 'null'::jsonb OR value #>> '{}' IN
            ('competition','variation','accessory','hypertrophy','strength','health')))
        OR (setting = 'muscles' AND value ?& ARRAY['primary','secondary']
            AND jsonb_typeof(value->'primary')='array' AND jsonb_typeof(value->'secondary')='array')
    ),
    PRIMARY KEY (user_id, exercise_id, setting, effective_on),
    FOREIGN KEY (user_id, exercise_id) REFERENCES exercises (user_id, id) ON DELETE CASCADE
);

CREATE TABLE exercise_links (
    user_id uuid NOT NULL,
    exercise_id uuid NOT NULL,
    target_id uuid NOT NULL,
    effective_on date NOT NULL,
    linked boolean NOT NULL,
    CHECK (exercise_id <> target_id),
    PRIMARY KEY (user_id, exercise_id, target_id, effective_on),
    FOREIGN KEY (user_id, exercise_id) REFERENCES exercises (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, target_id) REFERENCES exercises (user_id, id)
);
CREATE INDEX exercise_links_by_target ON exercise_links (user_id, target_id);

CREATE TABLE competition_preferences (
    user_id uuid NOT NULL REFERENCES accounts,
    slot text NOT NULL CHECK (slot IN ('squat','bench','deadlift')),
    effective_on date NOT NULL,
    exercise_id uuid NOT NULL,
    PRIMARY KEY (user_id, slot, effective_on),
    FOREIGN KEY (user_id, exercise_id) REFERENCES exercises (user_id, id)
);

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['exercise_aliases','exercise_settings','exercise_links','competition_preferences'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('CREATE POLICY owned ON %I TO poweragent USING
            (user_id = nullif(current_setting(''poweragent.user_id'', true), '''')::uuid)', t);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO poweragent', t);
    END LOOP;
END $$;

CREATE TABLE exercise_starters (
    starter_key text PRIMARY KEY,
    name text NOT NULL,
    muscle text NOT NULL,
    role text NOT NULL,
    resistance text NOT NULL,
    grip text,
    bodyweight boolean NOT NULL DEFAULT false
);
GRANT SELECT ON exercise_starters TO poweragent;

INSERT INTO exercise_starters(starter_key, name, muscle, role, resistance, grip, bodyweight) VALUES
    ('bench', 'Bench press', 'Pecs', 'variation', 'weight', NULL, false),
    ('incline_dumbbell_press', 'Incline dumbbell press', 'Pecs', 'hypertrophy', 'weight', NULL, false),
    ('overhead_press', 'Standing overhead press', 'Front delts', 'strength', 'weight', NULL, false),
    ('front_raise', 'Dumbbell front raise', 'Front delts', 'hypertrophy', 'weight', NULL, false),
    ('dumbbell_lateral_raise', 'Dumbbell lateral raise', 'Side delts', 'hypertrophy', 'weight', NULL, false),
    ('cable_lateral_raise', 'Cable lateral raise', 'Side delts', 'hypertrophy', 'weight', NULL, false),
    ('dumbbell_reverse_fly', 'Bent-over dumbbell reverse fly', 'Rear delts', 'hypertrophy', 'weight', NULL, false),
    ('cable_reverse_fly', 'Cable reverse fly', 'Rear delts', 'hypertrophy', 'weight', NULL, false),
    ('band_rotation', 'Band external rotation', 'Rotator cuff', 'health', 'band', NULL, false),
    ('cable_rotation', 'Cable external rotation', 'Rotator cuff', 'health', 'weight', NULL, false),
    ('pullup', 'Normal-grip pull-up', 'Lats', 'strength', 'weight', 'Normal', true),
    ('wide_pulldown', 'Wide-grip lat pulldown', 'Lats', 'hypertrophy', 'weight', 'Wide', false),
    ('barbell_row', 'Barbell row', 'Upper back', 'strength', 'weight', NULL, false),
    ('chest_supported_row', 'Chest-supported dumbbell row', 'Upper back', 'hypertrophy', 'weight', NULL, false),
    ('conventional', 'Conventional deadlift', 'Spinal erectors', 'variation', 'weight', NULL, false),
    ('back_extension', '45-degree back extension', 'Spinal erectors', 'accessory', 'weight', NULL, false),
    ('dumbbell_curl', 'Dumbbell curl', 'Biceps', 'hypertrophy', 'weight', NULL, false),
    ('cable_curl', 'Straight-bar cable curl', 'Biceps', 'hypertrophy', 'weight', NULL, false),
    ('rope_pushdown', 'Rope pushdown', 'Triceps', 'accessory', 'weight', NULL, false),
    ('triceps_extension', 'Overhead cable triceps extension', 'Triceps', 'hypertrophy', 'weight', NULL, false),
    ('barbell_hold', 'Mixed-grip barbell hold', 'Forearms', 'strength', 'weight', 'Mixed', false),
    ('wrist_curl', 'Wrist curl', 'Forearms', 'hypertrophy', 'weight', NULL, false),
    ('plank', 'Plank', 'Core', 'strength', 'fixed', NULL, true),
    ('cable_crunch', 'Cable crunch', 'Core', 'hypertrophy', 'weight', NULL, false),
    ('high_bar', 'High-bar squat', 'Quads', 'variation', 'weight', NULL, false),
    ('low_bar', 'Low-bar squat', 'Quads', 'variation', 'weight', NULL, false),
    ('romanian_deadlift', 'Romanian deadlift', 'Hamstrings', 'variation', 'weight', NULL, false),
    ('leg_curl', 'Lying leg curl', 'Hamstrings', 'accessory', 'weight', NULL, false),
    ('sumo', 'Sumo deadlift', 'Glutes', 'variation', 'weight', NULL, false),
    ('hip_thrust', 'Barbell hip thrust', 'Glutes', 'accessory', 'weight', NULL, false),
    ('copenhagen_plank', 'Copenhagen plank', 'Adductors', 'strength', 'fixed', NULL, true),
    ('hip_adduction', 'Seated hip adduction', 'Adductors', 'hypertrophy', 'weight', NULL, false),
    ('side_lying_abduction', 'Side-lying hip abduction', 'Abductors', 'hypertrophy', 'fixed', NULL, true),
    ('hip_abduction', 'Seated hip abduction', 'Abductors', 'hypertrophy', 'weight', NULL, false),
    ('standing_calf_raise', 'Standing calf raise', 'Calves', 'hypertrophy', 'weight', NULL, false),
    ('seated_calf_raise', 'Seated calf raise', 'Calves', 'hypertrophy', 'weight', NULL, false);

CREATE FUNCTION seed_exercise_library(owner uuid) RETURNS void LANGUAGE sql AS $$
    -- Phase 05 competition IDs already exist on upgraded accounts. Preserve
    -- their names and IDs while filling the previously unavailable settings.
    INSERT INTO exercises(user_id, starter_key, name, resistance, grip, bodyweight, load_meaning)
    SELECT owner, starter_key, name, resistance, grip, bodyweight,
        CASE WHEN resistance = 'weight' THEN CASE WHEN bodyweight THEN 'added' ELSE 'total' END END
    FROM exercise_starters
    ON CONFLICT (user_id, starter_key) DO NOTHING;

    UPDATE exercises e SET resistance=s.resistance, grip=s.grip, bodyweight=s.bodyweight,
        load_meaning=CASE WHEN s.bodyweight THEN 'added' ELSE 'total' END
    FROM exercise_starters s
    WHERE e.user_id=owner AND e.starter_key=s.starter_key AND s.starter_key IN
        ('bench','high_bar','low_bar','conventional','sumo') AND e.resistance='unknown'
        AND NOT EXISTS (SELECT 1 FROM exercise_settings h
                        WHERE (h.user_id,h.exercise_id)=(e.user_id,e.id));

    INSERT INTO competition_preferences(user_id, slot, effective_on, exercise_id)
    SELECT owner, choice.slot, '-infinity', choice.id
    FROM profiles p CROSS JOIN LATERAL (VALUES ('squat',p.competition_squat),
        ('bench',p.competition_bench),('deadlift',p.competition_deadlift)) AS choice(slot,id)
    WHERE p.user_id=owner AND choice.id IS NOT NULL
    ON CONFLICT DO NOTHING;

    INSERT INTO exercise_settings (user_id, exercise_id, setting, effective_on, value)
    SELECT owner, e.id, 'type', '-infinity', to_jsonb(
        CASE WHEN EXISTS (SELECT 1 FROM competition_preferences p WHERE p.user_id=owner
            AND p.exercise_id=e.id AND p.effective_on='-infinity')
        THEN 'competition' ELSE s.role END)
    FROM exercises e JOIN exercise_starters s USING(starter_key)
    WHERE e.user_id=owner
    ON CONFLICT DO NOTHING;

    INSERT INTO exercise_settings (user_id, exercise_id, setting, effective_on, value)
    SELECT owner, e.id, 'muscles', '-infinity',
        jsonb_build_object('primary', ARRAY[s.muscle], 'secondary', ARRAY[]::text[])
    FROM exercises e JOIN exercise_starters s USING(starter_key)
    WHERE e.user_id=owner
    ON CONFLICT DO NOTHING;
$$;
REVOKE ALL ON FUNCTION seed_exercise_library(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION seed_exercise_library(uuid) TO poweragent;

SELECT seed_exercise_library(user_id) FROM accounts WHERE setup_complete;
