-- Step 1 of 2: raw text in, clean tables out. Every raw table holds the file as it came, all columns as text, with its line number.
-- Rows are dropped or flagged only here, and clean.log says how many and why.

CREATE FUNCTION clean.num(t text) RETURNS double precision LANGUAGE sql IMMUTABLE AS  -- a number, or NULL when a person typed something else
$$ SELECT CASE WHEN trim(t) ~ '^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$' THEN trim(t)::double precision END $$;

CREATE FUNCTION clean.rnd(x double precision, places int) RETURNS double precision LANGUAGE sql IMMUTABLE AS
$$ SELECT round(x * 10 ^ places) / 10 ^ places $$;

-- ---- Truck engines ----
CREATE TABLE clean.recordings AS
SELECT r.line, r.file, r.family, r.status, r.codes,
       COALESCE(q.engine, regexp_replace(replace(split_part(replace(r.file, '.parquet', ''), '__', 1), '2016-', ''), '-[12]$', '')) AS engine,
       CASE WHEN r.set = 'recall' AND q.recalled = 'True' THEN 'Recalled families, tested 2011 to 2015'
            WHEN r.set = 'recall' THEN 'Other families, tested 2011 to 2015'
            WHEN r.set = 'sealed' THEN 'Sealed test data, 2019 and 2021'
            ELSE 'Training data, 2016 and 2018' END AS test_group,
       COALESCE(q.recalled = 'True', false) AS recalled,
       clean.num(r.level) AS level, clean.num(r.miles) AS miles, clean.num(r.nox_pass_ratio) AS nox_pass_ratio
FROM raw.recordings r LEFT JOIN raw.recall q USING (file);

-- one row per engine: the middle level of its recordings, the highest mileage, the worst official result
CREATE TABLE clean.engines AS
WITH g AS (
  SELECT engine, (array_agg(family ORDER BY line))[1] AS family, (array_agg(test_group ORDER BY line))[1] AS test_group,
         COUNT(*) AS recordings, MAX(miles) AS miles, percentile_cont(0.5) WITHIN GROUP (ORDER BY level) AS level, MIN(nox_pass_ratio) AS nox_pass_ratio,
         CASE WHEN bool_or(status = 'pattern') THEN 'Pattern found' WHEN bool_or(status = 'none') THEN 'No pattern' ELSE 'Not enough data' END AS trip_check
  FROM clean.recordings GROUP BY engine)
SELECT g.*, COALESCE(level > l.value, false)::int AS above_limit
FROM g CROSS JOIN (SELECT clean.num(value) AS value FROM raw.limits WHERE name = 'peer limit, g NOx per kg CO2') l;
ALTER TABLE clean.engines ADD PRIMARY KEY (engine);

CREATE TABLE clean.codes AS  -- which parts have a stored fault code, found by words in the code text
SELECT e.engine, w.part FROM (SELECT engine, string_agg(codes, ' ') AS codes FROM clean.recordings GROUP BY engine) e JOIN raw.code_words w ON e.codes ~* w.pattern;
ALTER TABLE clean.codes ADD PRIMARY KEY (engine, part), ADD FOREIGN KEY (engine) REFERENCES clean.engines;

-- ---- Ship: hourly rounds written down by hand ----
CREATE TABLE clean.ship_all AS
SELECT line, year::int AS year, clean.num(engine_rpm) AS engine_rpm,
       CASE WHEN date ~ '^\d\d/\d\d/\d{4}$' AND time ~ '^\d\d:\d\d' THEN to_timestamp(date || ' ' || left(time, 5), 'DD/MM/YYYY HH24:MI')::timestamp END AS logged_at,
       clean.num(cylinder_1) AS cylinder_1, clean.num(cylinder_2) AS cylinder_2, clean.num(cylinder_3) AS cylinder_3,
       clean.num(cylinder_4) AS cylinder_4, clean.num(cylinder_5) AS cylinder_5, clean.num(cylinder_6) AS cylinder_6
FROM raw.ship_rounds;

CREATE TABLE clean.ship_rounds AS  -- the engine runs and all six cylinders have a believable temperature
SELECT row_number() OVER (ORDER BY year, logged_at NULLS LAST, line) AS round, *
FROM clean.ship_all
WHERE engine_rpm BETWEEN 400 AND 1000 AND LEAST(cylinder_1, cylinder_2, cylinder_3, cylinder_4, cylinder_5, cylinder_6) >= 100
  AND GREATEST(cylinder_1, cylinder_2, cylinder_3, cylinder_4, cylinder_5, cylinder_6) <= 600
  AND num_nulls(cylinder_1, cylinder_2, cylinder_3, cylinder_4, cylinder_5, cylinder_6) = 0;

CREATE TABLE clean.ship_gaps AS  -- one row per round and cylinder: degrees above the average of the other five
SELECT r.round, r.year, (row_number() OVER (PARTITION BY r.year, c.no ORDER BY r.round) - 1) / 100 AS part, c.no, c.temp_c - (SUM(c.temp_c) OVER (PARTITION BY r.round) - c.temp_c) / 5 AS gap_c
FROM clean.ship_rounds r CROSS JOIN LATERAL (VALUES (1, cylinder_1), (2, cylinder_2), (3, cylinder_3), (4, cylinder_4), (5, cylinder_5), (6, cylinder_6)) c (no, temp_c);

CREATE TABLE clean.generator_rounds AS  -- typing errors are flagged, not deleted
SELECT side, year::int AS year, clean.num(rpm) AS rpm, clean.num(kw) AS kw, clean.num(oil_pressure) AS oil_pressure, clean.num(fuel_pressure) AS fuel_pressure,
       clean.num(exhaust_temp) AS exhaust_temp, clean.num(battery_voltage) AS battery_voltage,
       COALESCE(clean.num(fuel_pressure) > 150 AND clean.num(exhaust_temp) < 150, false) AS wrong_columns, COALESCE(clean.num(battery_voltage) > 30, false) AS impossible_voltage
FROM raw.generator_rounds WHERE clean.num(rpm) > 1000;

-- ---- Ship: the engine's own sensors ----
CREATE TABLE clean.sensor_hours AS
WITH t AS (
  SELECT s.line AS hour, s.start::timestamp AS start, clean.num(s.engine_rpm) AS rpm, c.no, clean.num(c.v) AS temp_c
  FROM raw.sensor_hours s CROSS JOIN LATERAL (VALUES (1, cyl_1_temp_c), (2, cyl_2_temp_c), (3, cyl_3_temp_c), (4, cyl_4_temp_c), (5, cyl_5_temp_c), (6, cyl_6_temp_c)) c (no, v)),
g AS (SELECT *, temp_c - (SUM(temp_c) OVER (PARTITION BY hour) - temp_c) / 5 AS gap_c FROM t),
usual AS (SELECT no, percentile_cont(0.5) WITHIN GROUP (ORDER BY gap_c) AS gap_c FROM g WHERE start < '2025-10-01' GROUP BY no)  -- its own normal: September
SELECT g.hour, g.start, g.rpm, g.no, g.temp_c, g.gap_c - u.gap_c AS change_c FROM g JOIN usual u USING (no);

-- ---- What was dropped or flagged ----
CREATE TABLE clean.log (step int, data text, rows_in bigint, rows_out bigint, what text, why text);
INSERT INTO clean.log
SELECT 1, 'Truck recordings', (SELECT COUNT(*) FROM raw.recordings), (SELECT COUNT(*) FROM clean.engines), 'Joined into one row per engine', 'Some engines were recorded more than once' UNION ALL
SELECT 2, 'Truck engines', (SELECT COUNT(*) FROM clean.engines), (SELECT COUNT(level) FROM clean.engines), 'Kept, but without a NOx level', 'Not enough warm driving to measure one' UNION ALL
SELECT 3, 'Ship main engine', (SELECT COUNT(*) FROM raw.ship_rounds), (SELECT COUNT(*) FROM clean.ship_rounds), 'Dropped', 'Engine stopped, or a cylinder without a believable temperature' UNION ALL
SELECT 4, 'Ship generators', (SELECT COUNT(*) FROM raw.generator_rounds), (SELECT COUNT(*) FROM clean.generator_rounds), 'Dropped', 'Generator not running' UNION ALL
SELECT 5, 'Generator typing errors', (SELECT COUNT(*) FROM clean.generator_rounds), (SELECT COUNT(*) FROM clean.generator_rounds WHERE NOT wrong_columns AND NOT impossible_voltage), 'Flagged, not dropped', 'Numbers in the wrong column, or a battery above 30 volts' UNION ALL
SELECT 6, 'Ship sensors', (SELECT COUNT(*) FROM raw.sensor_hours), (SELECT COUNT(DISTINCT hour) FROM clean.sensor_hours), 'Nothing dropped', 'Only complete running hours were in the file' UNION ALL
SELECT 7, 'Truck fleet', (SELECT COUNT(*) FROM raw.trucks), (SELECT COUNT(DISTINCT truck) FROM raw.trucks), 'Nothing dropped', 'Every truck is there once';
