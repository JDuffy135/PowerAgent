CREATE EXTENSION vector;

-- Only the migration operator owns schema objects. Every personal foreign
-- key includes user_id, even when its target UUID is globally unique.
CREATE TABLE accounts (
    user_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE exercises (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    name text NOT NULL CHECK (btrim(name) <> ''),
    UNIQUE (user_id, id)
);

CREATE TABLE blocks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    name text NOT NULL CHECK (btrim(name) <> ''),
    starts_on date NOT NULL CHECK (starts_on <= current_date),
    ends_on date CHECK (ends_on >= starts_on),
    goal text,
    notes text,
    UNIQUE (user_id, id)
);

CREATE TABLE phases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    name text NOT NULL CHECK (btrim(name) <> ''),
    starts_on date NOT NULL,
    ends_on date CHECK (ends_on >= starts_on),
    notes text,
    UNIQUE (user_id, id)
);

CREATE TABLE workouts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    logged_on date NOT NULL,
    approximate_date boolean NOT NULL DEFAULT false,
    description text NOT NULL DEFAULT '',
    started_at time,
    ended_at time,
    notes text,
    block_id uuid,
    week integer CHECK (week IS NULL OR (week > 0 AND block_id IS NOT NULL)),
    UNIQUE (user_id, id),
    UNIQUE (user_id, id, week),
    FOREIGN KEY (user_id, block_id) REFERENCES blocks (user_id, id)
);
CREATE INDEX workouts_by_date ON workouts (user_id, logged_on);
CREATE INDEX workouts_by_block ON workouts (user_id, block_id);

-- A day requires a week, but neither label identifies a session.
CREATE TABLE program_days (
    user_id uuid NOT NULL,
    workout_id uuid NOT NULL,
    week integer NOT NULL,
    day integer NOT NULL CHECK (day > 0),
    PRIMARY KEY (user_id, workout_id, day),
    FOREIGN KEY (user_id, workout_id, week) REFERENCES workouts (user_id, id, week)
        ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
);

-- Check the final assignment after a transaction can move a session and
-- adjust its block boundaries together. Serialize against boundary edits.
CREATE FUNCTION validate_membership() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    target uuid;
BEGIN
    IF TG_TABLE_NAME = 'workouts' THEN
        SELECT block_id INTO target FROM workouts WHERE id = NEW.id;
    ELSE
        target := NEW.id;
    END IF;
    IF target IS NOT NULL THEN
        PERFORM 1 FROM blocks WHERE id = target FOR UPDATE;
        IF EXISTS (
            SELECT 1 FROM workouts w JOIN blocks b ON w.block_id = b.id
            WHERE b.id = target AND (w.logged_on < b.starts_on OR w.logged_on > b.ends_on)
        ) THEN
            RAISE EXCEPTION 'workout outside assigned block' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER workout_membership
AFTER INSERT OR UPDATE OF block_id, logged_on ON workouts
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION validate_membership();
CREATE CONSTRAINT TRIGGER block_membership
AFTER UPDATE OF starts_on, ends_on ON blocks
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION validate_membership();

CREATE TABLE activity_groups (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL,
    workout_id uuid NOT NULL,
    revision bigint NOT NULL DEFAULT 1,
    kind text NOT NULL CHECK (kind IN ('superset', 'circuit')),
    UNIQUE (user_id, workout_id, id),
    FOREIGN KEY (user_id, workout_id) REFERENCES workouts (user_id, id) ON DELETE CASCADE
);

CREATE TABLE activities (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL,
    workout_id uuid NOT NULL,
    revision bigint NOT NULL DEFAULT 1,
    exercise_id uuid NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    group_id uuid,
    notes text,
    equipment text,
    UNIQUE (user_id, workout_id, id),
    UNIQUE (user_id, workout_id, position) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (user_id, workout_id) REFERENCES workouts (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, exercise_id) REFERENCES exercises (user_id, id),
    FOREIGN KEY (user_id, workout_id, group_id)
        REFERENCES activity_groups (user_id, workout_id, id)
);

-- Keep original evidence distinct from accepted values. Later import
-- migrations add matching, review decisions and workflow state.
CREATE TABLE uploads (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    record_type text NOT NULL CHECK (record_type IN ('workout','bodyweight','circumference','nutrition')),
    private_file uuid UNIQUE,
    UNIQUE (user_id, id)
);

CREATE TABLE source_occurrences (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL,
    upload_id uuid NOT NULL,
    revision bigint NOT NULL DEFAULT 1,
    excerpt text NOT NULL,
    original_date text,
    UNIQUE (user_id, id),
    FOREIGN KEY (user_id, upload_id) REFERENCES uploads (user_id, id)
);

CREATE TABLE workout_sources (
    user_id uuid NOT NULL,
    workout_id uuid NOT NULL,
    occurrence_id uuid NOT NULL,
    PRIMARY KEY (user_id, workout_id, occurrence_id),
    FOREIGN KEY (user_id, workout_id) REFERENCES workouts (user_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, occurrence_id) REFERENCES source_occurrences (user_id, id)
);

-- UUIDs and owners never change. A revision is an optimistic concurrency
-- token, not an edit count. One transaction may advance it several times.
CREATE FUNCTION protect_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        NEW.revision := 1;
    ELSE
        IF (NEW.id, NEW.user_id) IS DISTINCT FROM (OLD.id, OLD.user_id) THEN
            RAISE EXCEPTION 'immutable record identity' USING ERRCODE = '23514';
        END IF;
        NEW.revision := OLD.revision + 1;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION touch_workout() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        UPDATE workouts SET revision = revision + 1
        WHERE user_id = OLD.user_id AND id = OLD.workout_id;
    END IF;
    IF TG_OP = 'INSERT' OR (TG_OP = 'UPDATE' AND NEW.workout_id <> OLD.workout_id) THEN
        UPDATE workouts SET revision = revision + 1
        WHERE user_id = NEW.user_id AND id = NEW.workout_id;
    END IF;
    RETURN NULL;
END $$;

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['exercises','blocks','phases','workouts','activity_groups',
                             'activities','uploads','source_occurrences'] LOOP
        EXECUTE format('CREATE TRIGGER identity_guard BEFORE INSERT OR UPDATE ON %I
            FOR EACH ROW EXECUTE FUNCTION protect_identity()', t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['program_days','activity_groups','activities','workout_sources'] LOOP
        EXECUTE format('CREATE TRIGGER revise_parent AFTER INSERT OR UPDATE OR DELETE ON %I
            FOR EACH ROW EXECUTE FUNCTION touch_workout()', t);
    END LOOP;
END $$;

GRANT SELECT, INSERT ON accounts TO poweragent;
GRANT SELECT, INSERT, UPDATE, DELETE ON exercises, blocks, phases, workouts, program_days,
    activity_groups, activities, uploads, workout_sources TO poweragent;
GRANT SELECT, INSERT, DELETE ON source_occurrences TO poweragent;
