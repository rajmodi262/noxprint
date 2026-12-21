-- Step 2 of 2: the views that Power BI reads, one for each table of the report. raw.drawings holds the pictures that Python draws.

CREATE VIEW report.engines AS
SELECT e.engine, e.family, e.test_group, e.recordings, e.miles, e.level, e.nox_pass_ratio, e.above_limit, e.trip_check, d.svg AS nox_print, clean.num(p.x) AS plume,
       CASE WHEN e.level IS NOT NULL THEN clean.rnd(log(GREATEST(e.level, 0.02)), 3) END AS height,
       CASE WHEN e.level IS NULL THEN 'Not measured' WHEN e.above_limit = 1 THEN 'Above limit' ELSE 'Under limit' END AS nox_result,
       CASE WHEN e.level IS NULL THEN 'no data' WHEN e.level <= 0.1 THEN '1. under 0.1' WHEN e.level <= 0.2 THEN '2. 0.1 to 0.2' WHEN e.level <= 0.4 THEN '3. 0.2 to 0.4'
            WHEN e.level <= 0.6 THEN '4. 0.4 to 0.6' WHEN e.level <= 1 THEN '5. 0.6 to 1' WHEN e.level <= 2 THEN '6. 1 to 2' ELSE '7. over 2' END AS level_band,
       CASE WHEN e.level IS NULL THEN 'no data' WHEN e.level <= 0.1 THEN 'under 0.1' WHEN e.level <= 0.2 THEN '0.1 to 0.2' WHEN e.level <= 0.4 THEN '0.2 to 0.4' WHEN e.level <= 0.6 THEN '0.4 to 0.6' WHEN e.level <= 1 THEN '0.6 to 1' WHEN e.level <= 2 THEN '1 to 2' ELSE 'over 2' END AS nox_level,
       CASE WHEN e.level IS NULL THEN 9 ELSE width_bucket(e.level, ARRAY[0.1, 0.2, 0.4, 0.6, 1, 2]) END AS level_no
FROM clean.engines e LEFT JOIN raw.drawings d ON d.kind = 'engine' AND d.key = e.engine LEFT JOIN raw.plume p USING (engine);

CREATE VIEW report.families AS  -- the first letter of an EPA family is the model year, the next three are the maker
SELECT e.family, COUNT(*) AS engines, CASE WHEN r.recalled THEN 'Yes' ELSE 'No' END AS recalled, 2010 + ascii(e.family) - ascii('A') AS model_year, substr(e.family, 2, 3) AS maker_code
FROM clean.engines e JOIN (SELECT family, bool_or(recalled) AS recalled FROM clean.recordings GROUP BY family) r USING (family) GROUP BY e.family, r.recalled;

CREATE VIEW report.codes AS SELECT engine, part FROM clean.codes;
CREATE VIEW report.parts AS SELECT part, clean.num(x) AS x, clean.num(y) AS y FROM raw.parts;
CREATE VIEW report.detection AS SELECT fault, clean.num(size) AS size, method, clean.num(flagged_pct) AS flagged_pct,
       replace(replace(replace(replace(fault, 'Nothing added', 'Nothing wrong'), 'Catalyst loses ', 'Catalyst −'), 'Sensor drifts ', 'Drift '), ' per hour', '/h') AS problem,
       (CASE WHEN fault LIKE 'Nothing%' THEN 0 WHEN fault LIKE 'Catalyst%' THEN 10 WHEN fault LIKE '%drifts%' THEN 100 ELSE 900 END + clean.num(size))::int AS problem_no
FROM raw.detection;
CREATE VIEW report.losses AS SELECT size::int AS points, method, flagged_pct FROM report.detection WHERE fault LIKE 'Catalyst%' OR fault = 'Nothing added';

CREATE VIEW report.ship_years AS SELECT key AS year, svg AS drawing FROM raw.drawings WHERE kind = 'ship year';
CREATE VIEW report.ship_trend AS  -- the mean of every 100 rounds
SELECT dense_rank() OVER (ORDER BY year, part) AS step, year::text AS year, 'Cylinder ' || no AS cylinder, no::text AS no, clean.rnd(AVG(gap_c), 1) AS gap_c FROM clean.ship_gaps GROUP BY year, part, no;
CREATE VIEW report.sensor_hours AS
SELECT hour, to_char(start, 'YYYY-MM-DD') AS day, start::date - MIN(start::date) OVER () + 1 AS day_no, to_char(date_trunc('week', start), 'MM-DD') AS week, to_char(start, 'MM Mon') AS month,
       round(rpm) AS speed_rpm, round(rpm / 20)::int * 20 AS speed_20, CASE WHEN rpm <= 650 THEN '1. Under 650 rpm' WHEN rpm <= 700 THEN '2. 650 to 700' ELSE '3. Over 700' END AS speed,
       'Cylinder ' || no AS cylinder, no::text AS no, clean.rnd(temp_c, 1) AS temp_c, clean.rnd(change_c, 1) AS change_c
FROM clean.sensor_hours;

CREATE VIEW report.bench AS
SELECT b.line - 1 AS run, b.fault, b.load || '%' AS load, b.load::int AS load_pct, (b.alarm = 'True')::int AS alarm, (b.false_alarm = 'True')::int AS false_alarm, (b.named = b.fault)::int AS named_right,
       clean.num(b.minutes_to_alarm) AS minutes_to_alarm, d.svg AS strip
FROM raw.bench b JOIN raw.drawings d ON d.kind = 'bench run' AND d.key = (b.line - 1)::text;
CREATE VIEW report.bench_parts AS SELECT key AS part, svg AS drawing FROM raw.drawings WHERE kind = 'bench part';
CREATE VIEW report.injector AS
SELECT i.kind, i.run, i.minute::int AS minute, round(clean.num(i.torque))::int AS torque_nm, round(clean.num(i.torque) / 1000) || '000' AS load, CASE i.kind WHEN 'One hole blocked' THEN 'One hole' WHEN 'Two holes blocked' THEN 'Two holes' ELSE i.kind END AS state, 'Cylinder ' || c.no AS cylinder,
       clean.num(c.v) AS change_pct, round(clean.num(c.v)) AS bin_pct
FROM raw.injector i CROSS JOIN LATERAL (VALUES (1, cylinder_1), (2, cylinder_2), (3, cylinder_3)) c (no, v);
CREATE VIEW report.new_engine AS  -- nine measured signs of each run, from columns to rows
SELECT n.fault, n.system, lpad(n.load, 3) || '%' AS load, s.sign, clean.rnd(clean.num(s.v), 1) AS change_pct, s.sign_order, n.named, n.named_system, (n.alarm = 'True')::int AS found, (n.system = n.named_system)::int AS right_system
FROM raw.new_engine n CROSS JOIN LATERAL (VALUES (0, 'Boost', boost), (1, 'Air cooler', "cooler loss"), (2, 'Compressor', "compressor heat"), (3, 'Exhaust', "exhaust heat"), (4, 'Back pressure', "turbine back pressure"),
     (5, 'Peak pressure', "peak pressure"), (6, 'Peak temp.', "peak temperature"), (7, 'Power', power), (8, 'Fuel use', "fuel per kWh")) s (sign_order, sign, v);
CREATE VIEW report.engine_tests AS
SELECT t.place::int AS place, t.engine, t.about, t.faults, t.tested, t.first_pct::int AS first_pct, t.first_rule, t.first_words, clean.num(t.later_pct) AS later_pct, t.later_words, t.also, t.also_rule, d.svg AS drawing
FROM raw.engine_tests t JOIN raw.drawings d ON d.kind = 'engine test' AND d.key = t.engine;
CREATE VIEW report.mtu AS
SELECT m.model, replace(m.tier, ' (Final or Phase In)', '') AS tier, (m.scr = 'True')::int AS scr, m.first::int AS first_year, m.last::int AS last_year, m.tests::int AS tests, clean.num(m.nox) AS nox, clean.num(m.co2) AS co2, clean.num(m.ratio) AS g_per_kg,
       m.line AS place, substring(m.model FROM '1600|2000|4000') AS series, d.svg AS drawing,
       m.model || CASE WHEN COUNT(*) OVER (PARTITION BY m.model) > 1 THEN ', ' || split_part(m.tier, ' (', 1) ELSE '' END AS test
FROM raw.mtu m JOIN raw.drawings d ON d.kind = 'mtu' AND d.key = m.line::text;

CREATE VIEW report.trucks AS  -- lane: repairs at the same place in the queue are stacked
WITH t AS (SELECT truck::int AS truck, clean.num(score) AS score, repair::int AS repair, clean.num(age) AS age, readings::int AS readings, replace(truck_type, 'Cat', 'Type ') AS truck_type, place::int AS place, COUNT(*) OVER () AS n FROM raw.trucks)
SELECT truck, score, repair, age, readings, truck_type, place, LEAST((place - 1) * 10 / n + 1, 10) AS tenth, ((place - 1) * 100 / n + 1)::int AS hundredth,
       CASE WHEN age <= 100 THEN '1. Under 100' WHEN age <= 200 THEN '2. 100 to 200' WHEN age <= 300 THEN '3. 200 to 300' ELSE '4. Over 300' END AS age_band, CASE WHEN age <= 100 THEN 'Under 100' WHEN age <= 200 THEN '100 to 200' WHEN age <= 300 THEN '200 to 300' ELSE 'Over 300' END AS service, width_bucket(age, ARRAY[100.000001, 200.000001, 300.000001]) AS service_no,
       CASE WHEN repair = 1 THEN row_number() OVER (PARTITION BY repair, place * 100 / n ORDER BY place) - 1 ELSE 0 END AS lane
FROM t;
CREATE VIEW report.outages AS SELECT failure, events::int AS events FROM raw.outages;

CREATE VIEW report.inventory AS SELECT i.kind, i.item, i.status, i.why, i.place::int AS place, d.svg AS drawing FROM raw.inventory i JOIN raw.drawings d ON d.kind = 'inventory' AND d.key = i.item;
CREATE VIEW report.puzzles AS
SELECT p.trip::int AS trip, p.truth, p.said, p."right"::int AS "right", p.size, a.svg AS alarm_path, d.svg AS drawing
FROM raw.puzzles p JOIN raw.drawings d ON d.kind = 'trip' AND d.key = p.trip JOIN raw.drawings a ON a.kind = 'trip alarm' AND a.key = p.trip;
CREATE VIEW report.guesses AS SELECT guess, place::int AS place FROM raw.guesses;

-- the values of the choice buttons
CREATE VIEW report.fleet AS SELECT * FROM (VALUES (10), (50), (100), (500)) v (generators);
CREATE VIEW report.hour_cost AS SELECT * FROM (VALUES (100), (500), (1000), (5000), (10000)) v (cost_per_hour);
CREATE VIEW report.prevented AS SELECT * FROM (VALUES (10), (20), (30), (50)) v (prevented_pct);
CREATE VIEW report.loss AS SELECT * FROM (VALUES (0), (2), (5), (10), (20)) v (points_lost);
CREATE VIEW report."check" AS SELECT * FROM (VALUES (2), (5), (10), (20), (30), (50)) v (check_pct);
CREATE VIEW report.gain AS SELECT generate_series(0, 100, 4) AS checked_pct;

CREATE VIEW report.sql_steps AS SELECT step, replace(data, 'Generator typing errors', 'Typing errors') AS data, rows_in, rows_out, rows_in - rows_out AS rows_less, what, why FROM clean.log;

CREATE VIEW report.rules AS SELECT rule, about, passed::int AS passed, what, result FROM raw.rules;
CREATE VIEW report.ship_gap AS SELECT year::text AS year, no::int AS no, round(percentile_cont(0.5) WITHIN GROUP (ORDER BY gap_c)::numeric)::int AS gap_c FROM clean.ship_gaps GROUP BY year, no ORDER BY year, no;

-- ---- Star model of the ship engine: one row per round and cylinder, filtered by months and cylinders ----
CREATE VIEW report.ship_log AS
SELECT g.round::int AS round, date_trunc('month', r.logged_at)::date AS month,
       g.no::int AS no, (CASE g.no WHEN 1 THEN r.cylinder_1 WHEN 2 THEN r.cylinder_2 WHEN 3 THEN r.cylinder_3 WHEN 4 THEN r.cylinder_4 WHEN 5 THEN r.cylinder_5 ELSE r.cylinder_6 END) AS temp_c,
       clean.rnd(g.gap_c, 1) AS gap_c, CASE WHEN r.engine_rpm < 600 THEN 'Under 600' WHEN r.engine_rpm < 750 THEN '600 to 750' ELSE 'Over 750' END AS speed, width_bucket(r.engine_rpm, ARRAY[600, 750]) AS speed_no
FROM clean.ship_gaps g JOIN clean.ship_rounds r USING (round);
CREATE VIEW report.months AS SELECT DISTINCT date_trunc('month', logged_at)::date AS month, year FROM clean.ship_rounds ORDER BY 1;
CREATE VIEW report.shares AS SELECT generate_series(1, 50) AS share;  -- percent of the trucks to check, for the slider
CREATE VIEW report.cylinders AS SELECT no, 'Cylinder ' || no AS cylinder FROM generate_series(1, 6) no;
