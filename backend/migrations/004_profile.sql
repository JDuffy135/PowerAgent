ALTER TABLE profiles
    ADD COLUMN birth_date date CHECK (birth_date <= current_date),
    ADD COLUMN gender text CHECK (btrim(gender) <> ''),
    ADD COLUMN background jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(background) = 'object'),
    ADD COLUMN proportions jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(proportions) = 'object'),
    ADD COLUMN proportion_thresholds jsonb NOT NULL DEFAULT '{}'
        CHECK (jsonb_typeof(proportion_thresholds) = 'object');

-- An editable display name is independent of the signup identity.
ALTER TABLE exercises ADD COLUMN starter_key text;
ALTER TABLE exercises ADD CONSTRAINT exercise_starter_key UNIQUE (user_id, starter_key);

ALTER TABLE profiles ADD COLUMN competition_squat uuid,
    ADD COLUMN competition_bench uuid,
    ADD COLUMN competition_deadlift uuid,
    ADD FOREIGN KEY (user_id, competition_squat) REFERENCES exercises (user_id, id),
    ADD FOREIGN KEY (user_id, competition_bench) REFERENCES exercises (user_id, id),
    ADD FOREIGN KEY (user_id, competition_deadlift) REFERENCES exercises (user_id, id);

GRANT UPDATE (setup_complete) ON accounts TO poweragent;

ALTER TABLE profiles
    ADD COLUMN torso_in numeric GENERATED ALWAYS AS
        (canonical((proportions #>> '{torso,measurement,value}')::amount,
                   proportions #>> '{torso,measurement,unit}')) STORED,
    ADD COLUMN femur_in numeric GENERATED ALWAYS AS
        (canonical((proportions #>> '{femur,measurement,value}')::amount,
                   proportions #>> '{femur,measurement,unit}')) STORED,
    ADD COLUMN wingspan_in numeric GENERATED ALWAYS AS
        (canonical((proportions #>> '{wingspan,measurement,value}')::amount,
                   proportions #>> '{wingspan,measurement,unit}')) STORED,
    ADD COLUMN weight_class_lb numeric GENERATED ALWAYS AS
        (canonical((background #>> '{weight_class,value}')::amount,
                   background #>> '{weight_class,unit}')) STORED;
