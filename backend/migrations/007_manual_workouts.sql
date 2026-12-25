-- Keep the entered date even when a later date correction moves the workout.
ALTER TABLE workouts ADD COLUMN original_logged_on date;

ALTER TABLE activities
    ADD COLUMN kind text NOT NULL DEFAULT 'exercise' CHECK (kind IN ('exercise','cardio')),
    ADD COLUMN skipped boolean NOT NULL DEFAULT false;

ALTER TABLE activity_sets
    ADD COLUMN outcome text CHECK (outcome IN ('completed','partial','missed','skipped','unknown')),
    ADD COLUMN result_text text,
    ADD COLUMN rpe_input text,
    ADD COLUMN setting_kind text CHECK (setting_kind IS NULL OR
        (resistance IS NOT DISTINCT FROM 'setting' AND setting_kind IN ('machine','band'))),
    ADD COLUMN approximate_duration boolean NOT NULL DEFAULT false CHECK (NOT approximate_duration OR duration_input IS NOT NULL),
    ADD COLUMN approximate_distance boolean NOT NULL DEFAULT false CHECK (NOT approximate_distance OR distance IS NOT NULL),
    ADD COLUMN intensity text;
