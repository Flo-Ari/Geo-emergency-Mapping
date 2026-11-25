-- Read-only on the real POI table; small data may correctly choose a sequential scan.
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, name FROM pois
WHERE ST_Covers(ST_MakeEnvelope(114.28, 30.55, 114.33, 30.61, 4326), geom);

-- Isolated synthetic benchmark: temporary table only; no persistent data is changed.
BEGIN;
CREATE TEMP TABLE benchmark_pois ON COMMIT DROP AS
SELECT n AS id,
 ST_SetSRID(ST_MakePoint(113 + (n % 1000) * 0.002,
                         30 + (n / 1000) * 0.002),4326) AS geom
FROM generate_series(1,100000) n;
CREATE INDEX benchmark_pois_gist ON benchmark_pois USING gist(geom);
ANALYZE benchmark_pois;
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM benchmark_pois
WHERE ST_Covers(ST_MakeEnvelope(114.28,30.05,114.30,30.07,4326),geom);
ROLLBACK;
