-- Preserve entered scale. Extra decimal places on the dividend keep the
-- precision of even very small inputs when dividing by a conversion factor.
CREATE DOMAIN amount AS numeric CHECK (VALUE >= 0 AND VALUE < 'Infinity'::numeric);
CREATE DOMAIN weight_unit AS text CHECK (VALUE IN ('lb','kg'));
CREATE DOMAIN length_unit AS text CHECK (VALUE IN ('in','cm'));

CREATE FUNCTION canonical(value amount, unit text) RETURNS numeric
IMMUTABLE STRICT LANGUAGE plpgsql AS $$
DECLARE
    precise numeric := value * 1.000000000000000000000000;
BEGIN
    CASE unit
        WHEN 'kg' THEN RETURN precise / 0.45359237;
        WHEN 'cm' THEN RETURN precise / 2.54;
        WHEN 'ft' THEN RETURN value * 12;
        WHEN 'km' THEN RETURN precise / 1.609344;
        WHEN 'm' THEN RETURN precise / 1609.344;
        WHEN 'lb','in','mi','s','g','kcal' THEN RETURN value;
        ELSE RAISE EXCEPTION 'unsupported unit' USING ERRCODE = '23514';
    END CASE;
END $$;

-- Keep fractional seconds and the original notation independently.
CREATE FUNCTION elapsed_seconds(entered text) RETURNS numeric
IMMUTABLE STRICT LANGUAGE plpgsql AS $$
DECLARE
    parts text[] := string_to_array(entered, ':');
BEGIN
    IF entered !~ '^[0-9]+(:[0-5][0-9]){0,2}([.][0-9]+)?$' THEN
        RAISE EXCEPTION 'invalid duration' USING ERRCODE = '23514';
    END IF;
    CASE cardinality(parts)
        WHEN 1 THEN RETURN parts[1]::numeric;
        WHEN 2 THEN RETURN 60 * parts[1]::numeric + parts[2]::numeric;
        WHEN 3 THEN RETURN 3600 * parts[1]::numeric + 60 * parts[2]::numeric + parts[3]::numeric;
    END CASE;
END $$;

CREATE TABLE profiles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL UNIQUE REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    display_units text CHECK (display_units IN ('imperial','metric')),
    import_weight_unit weight_unit NOT NULL DEFAULT 'lb',
    height amount,
    height_unit length_unit,
    height_feet integer,
    height_in numeric GENERATED ALWAYS AS
        (canonical(height, height_unit) + canonical(coalesce(height_feet, 0), 'ft')) STORED,
    CHECK ((height IS NULL) = (height_unit IS NULL)),
    CHECK (height_feet IS NULL OR
           (height_feet >= 0 AND height IS NOT NULL AND height_unit = 'in' AND height < 12)),
    CHECK (height_in > 0)
);

CREATE TABLE weigh_ins (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    logged_on date NOT NULL,
    date_precision text NOT NULL DEFAULT 'exact' CHECK (date_precision IN ('exact','approximate','month')),
    CHECK (date_precision <> 'month' OR extract(day FROM logged_on) = 1),
    recorded_at time,
    weight amount NOT NULL CHECK (weight > 0),
    unit weight_unit NOT NULL,
    weight_lb numeric GENERATED ALWAYS AS (canonical(weight, unit)) STORED,
    approximate boolean NOT NULL DEFAULT false,
    notes text,
    UNIQUE (user_id, id)
);
CREATE INDEX weigh_ins_by_date ON weigh_ins (user_id, logged_on, recorded_at);

CREATE TABLE circumferences (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    logged_on date NOT NULL,
    approximate_date boolean NOT NULL DEFAULT false,
    site text NOT NULL CHECK (btrim(site) <> ''),
    side text CHECK (side IN ('left','right','both')),
    flexed boolean,
    measurement amount NOT NULL CHECK (measurement > 0),
    unit length_unit NOT NULL,
    measurement_in numeric GENERATED ALWAYS AS (canonical(measurement, unit)) STORED,
    approximate boolean NOT NULL DEFAULT false,
    notes text,
    UNIQUE (user_id, id)
);

CREATE TABLE nutrition (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES accounts,
    revision bigint NOT NULL DEFAULT 1,
    logged_on date NOT NULL,
    protein_g amount,
    carbohydrate_g amount,
    fat_g amount,
    supplied_kcal amount,
    estimated_kcal numeric GENERATED ALWAYS AS
        (CASE WHEN supplied_kcal IS NULL THEN 4 * protein_g + 4 * carbohydrate_g + 9 * fat_g END) STORED,
    CHECK (supplied_kcal IS NOT NULL OR estimated_kcal IS NOT NULL),
    UNIQUE (user_id, id),
    UNIQUE (user_id, logged_on)
);

ALTER TABLE activities ADD UNIQUE (user_id, workout_id, id, group_id);

CREATE TABLE activity_sets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL,
    workout_id uuid NOT NULL,
    activity_id uuid NOT NULL,
    revision bigint NOT NULL DEFAULT 1,
    position integer NOT NULL CHECK (position > 0),
    group_id uuid,
    round_number integer CHECK (round_number > 0),
    purpose text,
    notes text,
    straps boolean,
    belt boolean,
    elbow_wraps boolean,
    execution_side text,
    resistance text CHECK (resistance IN ('weight','setting','fixed','unknown')),
    setting text,
    load amount,
    load_unit weight_unit,
    load_lb numeric GENERATED ALWAYS AS (canonical(load, load_unit)) STORED,
    load_meaning text CHECK (load_meaning IN ('total','per_hand','per_side','added','assistance')),
    approximate_load boolean NOT NULL DEFAULT false,
    reported_reps amount,
    full_reps integer CHECK (full_reps >= 0),
    partial boolean,
    partial_fraction amount CHECK (partial_fraction > 0 AND partial_fraction < 1),
    missed boolean,
    duration_input text,
    duration_seconds numeric GENERATED ALWAYS AS (elapsed_seconds(duration_input)) STORED,
    distance amount,
    distance_unit text CHECK (distance_unit IN ('mi','km','m')),
    distance_mi numeric GENERATED ALWAYS AS (canonical(distance, distance_unit)) STORED,
    rpe amount CHECK (rpe <= 10),
    rpe_kind text CHECK (rpe_kind IN ('exact','approximate','range','<','<=','>','>=')),
    rpe_end amount CHECK (rpe_end <= 10 AND rpe_end >= rpe),
    CHECK ((rpe IS NULL) = (rpe_kind IS NULL)),
    CHECK ((rpe_end IS NOT NULL) = (rpe_kind IS NOT DISTINCT FROM 'range')),
    CHECK (NOT (rpe_kind = '<' AND rpe = 0 OR rpe_kind = '>' AND rpe = 10)),
    CHECK ((distance IS NULL) = (distance_unit IS NULL)),
    CHECK (partial_fraction IS NULL OR partial IS TRUE),
    CHECK ((load IS NULL) = (load_unit IS NULL) AND (load IS NULL) = (load_meaning IS NULL)),
    CHECK ((load IS NOT NULL) = (resistance IS NOT DISTINCT FROM 'weight')),
    CHECK ((setting IS NOT NULL) = (resistance IS NOT DISTINCT FROM 'setting')),
    CHECK (load_meaning <> 'assistance' OR load > 0),
    CHECK ((group_id IS NULL) = (round_number IS NULL)),
    UNIQUE (user_id, id),
    UNIQUE (user_id, activity_id, position) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (user_id, workout_id, activity_id)
        REFERENCES activities (user_id, workout_id, id) ON DELETE CASCADE,
    FOREIGN KEY (user_id, workout_id, activity_id, group_id)
        REFERENCES activities (user_id, workout_id, id, group_id) DEFERRABLE INITIALLY DEFERRED
);

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['profiles','weigh_ins','circumferences','nutrition','activity_sets'] LOOP
        EXECUTE format('CREATE TRIGGER identity_guard BEFORE INSERT OR UPDATE ON %I
            FOR EACH ROW EXECUTE FUNCTION protect_identity()', t);
    END LOOP;
END $$;
CREATE TRIGGER revise_parent AFTER INSERT OR UPDATE OR DELETE ON activity_sets
    FOR EACH ROW EXECUTE FUNCTION touch_workout();

GRANT SELECT, INSERT, UPDATE, DELETE ON profiles, weigh_ins, circumferences, nutrition, activity_sets
    TO poweragent;
