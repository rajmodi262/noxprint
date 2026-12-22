-- 24 questions, asked of the same clean tables and views that the Power BI report uses. database.py runs them all and writes answers.txt.
-- level = grams of NOx per kg of CO2 at 250 to 300 C. above_limit = 1 when level is over 0.5942, which 95% of the 146 engines in the 2016 to 2021 files stay under.

-- 1. Do engines from recalled families let out more NOx than others tested in the same years?
SELECT test_group, COUNT(level) AS engines, SUM(above_limit) AS above_limit, ROUND(100.0 * SUM(above_limit) / COUNT(level)) AS pct
FROM engines GROUP BY test_group ORDER BY pct DESC;

-- 2. Which engine families have the most engines above the limit?
SELECT e.family, f.recalled, COUNT(level) AS engines, SUM(above_limit) AS above_limit, ROUND(AVG(level)::numeric, 2) AS mean_level
FROM engines e JOIN families f USING (family) GROUP BY e.family, f.recalled HAVING SUM(e.above_limit) > 0 ORDER BY 1.0 * SUM(e.above_limit) / COUNT(level) DESC, COUNT(level) DESC, mean_level DESC;

-- 3. The worst engine in each test group (window function)
SELECT test_group, engine, level FROM
  (SELECT test_group, engine, ROUND(level::numeric, 2) AS level, ROW_NUMBER() OVER (PARTITION BY test_group ORDER BY level DESC) AS place FROM engines WHERE level IS NOT NULL) w
WHERE place = 1 ORDER BY test_group;

-- 4. Does NOx rise with mileage? Compared inside fixed mileage bands, so old and new engines are not mixed.
SELECT CASE WHEN miles < 100000 THEN '1. under 100,000' WHEN miles < 200000 THEN '2. 100,000 to 200,000' ELSE '3. over 200,000' END AS miles_band, recalled, COUNT(*) AS engines, ROUND(AVG(level)::numeric, 2) AS mean_level
FROM engines JOIN families USING (family) WHERE level IS NOT NULL AND miles IS NOT NULL AND test_group LIKE '%2011%' GROUP BY 1, 2 ORDER BY 1, 2;

-- 5. Do engines above the limit fail the official NOx test more often? (a pass ratio under 0.9 is a fail)
SELECT above_limit, COUNT(*) AS engines, COUNT(*) FILTER (WHERE nox_pass_ratio < 0.9) AS failed, ROUND(100.0 * COUNT(*) FILTER (WHERE nox_pass_ratio < 0.9) / COUNT(*), 1) AS failed_pct
FROM engines WHERE level IS NOT NULL AND nox_pass_ratio IS NOT NULL GROUP BY above_limit ORDER BY above_limit;

-- 6. Which parts have stored fault codes most often?
SELECT part, COUNT(*) AS engines, ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM engines), 1) AS pct_of_engines FROM codes GROUP BY part ORDER BY engines DESC, part;

-- 7. Engines to check first: above the limit, and a stored code for the catalyst, a NOx sensor or the urea system
SELECT e.engine, e.miles, ROUND(e.level::numeric, 2) AS level, e.nox_pass_ratio, STRING_AGG(c.part, ', ' ORDER BY c.part) AS codes_for
FROM clean.engines e JOIN clean.codes c USING (engine) WHERE e.above_limit = 1 AND c.part IN ('Catalyst', 'NOx sensor', 'Urea system') GROUP BY e.engine ORDER BY e.level DESC;

-- 8. How much better is NOxPrint than a fixed limit? (self-join, simulated faults)
SELECT n.fault, n.size, n.flagged_pct AS noxprint, x.flagged_pct AS fixed_limit, n.flagged_pct - x.flagged_pct AS points_more
FROM detection n JOIN detection x ON x.fault = n.fault AND x.size = n.size AND x.method = 'Fixed limit' WHERE n.method = 'NOxPrint' ORDER BY points_more DESC;

-- 9. How few engines make half of the total level? (running total)
WITH s AS (SELECT level, SUM(level) OVER (ORDER BY level DESC, engine) AS running, SUM(level) OVER () AS total FROM engines WHERE level IS NOT NULL)
SELECT COUNT(*) FILTER (WHERE running - level < total / 2) AS engines_for_half, COUNT(*) AS engines FROM s;

-- 10. What is missing?
SELECT COUNT(*) AS engines, COUNT(*) FILTER (WHERE level IS NULL) AS no_level, COUNT(*) FILTER (WHERE miles IS NULL) AS no_miles, COUNT(*) FILTER (WHERE nox_pass_ratio IS NULL) AS no_official_result FROM engines;

-- 11. Ship engine: which cylinders changed most against the other five, year by year? (LAG)
WITH y AS (SELECT no AS cylinder, year, AVG(gap_c) AS gap FROM clean.ship_gaps GROUP BY no, year),
c AS (SELECT cylinder, year, gap, gap - LAG(gap) OVER (PARTITION BY cylinder ORDER BY year) AS change FROM y)
SELECT cylinder, year, ROUND(gap::numeric, 1) AS gap_c, ROUND(change::numeric, 1) AS change_c FROM c WHERE ABS(change) >= 10 ORDER BY ABS(change) DESC;

-- 12. Ship engine: how many hourly rounds repeat the six numbers of the round before? (LAG)
WITH p AS (SELECT round, year, ARRAY[cylinder_1, cylinder_2, cylinder_3, cylinder_4, cylinder_5, cylinder_6] AS now FROM clean.ship_rounds),
q AS (SELECT year, now, LAG(now) OVER (ORDER BY round) AS before FROM p)
SELECT year, COUNT(*) AS rounds, COUNT(*) FILTER (WHERE now = before) AS repeated, ROUND(100.0 * COUNT(*) FILTER (WHERE now = before) / COUNT(*)) AS repeated_pct FROM q GROUP BY year ORDER BY year;

-- 13. Ship generators: typing errors in the hand-written records
SELECT side, year, COUNT(*) AS rounds, COUNT(*) FILTER (WHERE wrong_columns) AS wrong_columns, COUNT(*) FILTER (WHERE impossible_voltage) AS impossible_voltage
FROM clean.generator_rounds GROUP BY side, year ORDER BY side, year;

-- 14. Ship generators at the same load (90 to 130 kW): did oil pressure or exhaust temperature move?
SELECT side, year, COUNT(*) AS rounds, ROUND(AVG(oil_pressure)::numeric, 1) AS oil_psi, ROUND(AVG(exhaust_temp)::numeric) AS exhaust_c
FROM clean.generator_rounds WHERE kw BETWEEN 90 AND 130 AND NOT wrong_columns GROUP BY side, year ORDER BY side, year;

-- 15. Real faults on the test engine: found, named correctly, and how fast
SELECT fault, COUNT(*) AS runs, SUM(alarm) AS found, SUM(named_right) AS named_right, SUM(false_alarm) AS false_alarms, ROUND(AVG(minutes_to_alarm)::numeric) AS mean_minutes
FROM bench GROUP BY fault ORDER BY SUM(alarm) * 1.0 / COUNT(*) DESC, fault;

-- 16. US emergency generators, 2013 to 2022: failures per generator per year
SELECT failure, events, ROUND(events / 2420.0, 3) AS per_generator_year, ROUND(100.0 * events / SUM(events) OVER (), 1) AS pct_of_failures FROM outages;

-- 17. All engines tested: which results failed under rules written first, and what changed later?
SELECT engine, CASE WHEN faults LIKE 'Real%' THEN 'real' ELSE 'made' END AS faults, tested, first_pct, first_rule, later_pct, later_pct - first_pct AS change FROM engine_tests ORDER BY first_rule, first_pct, place;

-- 18. mtu engines in official type tests: normal NOx level and the share removed by the catalyst on the same model (self-join)
SELECT a.model, ROUND(b.g_per_kg::numeric, 2) AS without_catalyst, ROUND(a.g_per_kg::numeric, 2) AS with_catalyst, ROUND((100 * (1 - a.g_per_kg / b.g_per_kg))::numeric) AS removed_pct, a.g_per_kg > 0.5942 AS above_truck_limit
FROM mtu a JOIN mtu b ON a.model = b.model WHERE a.scr = 1 AND b.scr = 0;

-- 19. Ship sensors: which cylinder moved most from its usual gap, month by month?
WITH m AS (SELECT month, cylinder, AVG(change_c) AS change FROM sensor_hours GROUP BY month, cylinder)
SELECT month, cylinder, ROUND(change::numeric, 1) AS change_c FROM (SELECT *, RANK() OVER (PARTITION BY month ORDER BY ABS(change) DESC) AS place FROM m) w WHERE place <= 2 ORDER BY month, place;

-- 20. Blocked injector: mean change of each cylinder's peak pressure against its usual gap
SELECT kind, ROUND(AVG(CASE WHEN cylinder = 'Cylinder 1' THEN change_pct END)::numeric, 1) AS cylinder_1, ROUND(AVG(CASE WHEN cylinder = 'Cylinder 2' THEN change_pct END)::numeric, 1) AS cylinder_2,
       ROUND(AVG(CASE WHEN cylinder = 'Cylinder 3' THEN change_pct END)::numeric, 1) AS cylinder_3, COUNT(*) / 3 AS minutes FROM injector GROUP BY kind ORDER BY kind;

-- 21. New engine: which faults are mistaken for which? (one row for each run)
SELECT fault, named, COUNT(*) AS runs FROM (SELECT DISTINCT fault, load, named FROM new_engine) w WHERE fault <> named GROUP BY fault, named ORDER BY runs DESC, fault, named;

-- 22. Truck fleet: repairs found in each tenth of the list, with a running share
SELECT tenth, COUNT(*) AS trucks, SUM(repair) AS repairs, ROUND(100.0 * SUM(SUM(repair)) OVER (ORDER BY tenth) / SUM(SUM(repair)) OVER (), 1) AS found_so_far_pct FROM trucks GROUP BY tenth ORDER BY tenth;


-- 23. Which engines have both elevated NOx and a relevant stored code?
WITH candidates AS (
  SELECT DISTINCT e.engine, e.level FROM clean.engines e
  JOIN clean.codes c ON c.engine = e.engine
  WHERE e.above_limit = 1 AND c.part IN ('Catalyst', 'NOx sensor', 'Urea system')
)
SELECT ROW_NUMBER() OVER (ORDER BY level DESC, engine) AS priority,
       engine, ROUND(level::numeric, 4) AS g_per_kg
FROM candidates ORDER BY priority;

-- 24. What share of measured engines exceeds the peer reference?
SELECT test_group, COUNT(level) AS measured, SUM(above_limit) AS high,
       ROUND(100.0 * SUM(above_limit) / NULLIF(COUNT(level), 0), 1) AS pct
FROM clean.engines GROUP BY test_group ORDER BY pct DESC;
