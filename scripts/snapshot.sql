-- Used on both the paused source and the restored copy. Keep row data inside
-- PostgreSQL. Include duplicates and sort hashes so heap order is immaterial.
SET LOCAL timezone = 'UTC';
SET LOCAL lock_timeout = '10s';
CREATE FUNCTION pg_temp.snapshot() RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    relation regclass;
    digest text;
    state jsonb := '{}'::jsonb;
BEGIN
    FOR relation IN
        SELECT oid::regclass FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r','p')
        ORDER BY relname
    LOOP
        EXECUTE format('LOCK TABLE %s IN SHARE MODE', relation);
        EXECUTE format($query$
            SELECT encode(sha256(convert_to(string_agg(h, '' ORDER BY h), 'UTF8')), 'hex')
            FROM (SELECT encode(sha256(convert_to(t::text, 'UTF8')), 'hex') h FROM %s t) rows
        $query$, relation) INTO digest;
        state := state || jsonb_build_object(relation::text, digest);
    END LOOP;
    RETURN state;
END $$;
