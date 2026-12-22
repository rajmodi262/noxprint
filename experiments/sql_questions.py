"""Ordinary analyst questions answered with SQL on the trip tables, using SQLite from the standard library. Writes sql_questions.txt"""

import sqlite3
import pandas as pd

a, r = pd.read_csv("experiments/data_audit.csv"), pd.read_csv("experiments/all_trips.csv")
a["trip_no"] = a.truck + "__" + a.test.astype(str)
r["trip_no"] = r.Trip
a["family"] = a.truck.str.replace("2016-", "", regex=False).str.split("_").str[0]
assert set(a.trip_no) == set(r.trip_no) and a.trip_no.is_unique, "a trip is missing in one table"
r = r.rename(
    columns={"Result": "result", "Pattern": "pattern", "First alarm (h)": "first_h", "Checks flagged (%)": "flagged"}
)[["trip_no", "result", "pattern", "first_h", "flagged"]]
db = sqlite3.connect(":memory:")
a.to_sql("trips", db, index=False)
r.to_sql("results", db, index=False)
Q = {
    "Trips per result": "SELECT result, COUNT(*) AS trips FROM results GROUP BY result ORDER BY trips DESC",
    "Families with the most unusual trips": "SELECT t.family, SUM(r.result = 'Unusual pattern') AS unusual, COUNT(*) AS trips FROM trips t JOIN results r USING (trip_no) GROUP BY t.family HAVING unusual > 0 ORDER BY unusual DESC, t.family",
    "Dirtiest trip of each file set (window function)": "SELECT * FROM (SELECT files, truck, ROUND(ratio_median, 2) AS ratio, RANK() OVER (PARTITION BY files ORDER BY ratio_median DESC) AS place FROM trips) WHERE place = 1",
    "Hours by result": "SELECT r.result, ROUND(SUM(t.hours)) AS hours, ROUND(AVG(t.usable_pct)) AS usable_pct FROM trips t JOIN results r USING (trip_no) GROUP BY r.result",
    "Why trips were too short": "SELECT CASE WHEN cold_pct > 60 THEN 'mostly cold' WHEN hours < 4 THEN 'short recording' WHEN regen_pct > 10 THEN 'filter cleaning' ELSE 'other' END AS reason, COUNT(*) AS trips FROM trips JOIN results USING (trip_no) WHERE result = 'Not enough data' GROUP BY reason ORDER BY trips DESC",
    "Trucks with more than one trip": "SELECT COUNT(*) AS trucks FROM (SELECT truck_name FROM (SELECT CASE WHEN truck LIKE '%-1' OR truck LIKE '%-2' THEN SUBSTR(truck, 1, LENGTH(truck) - 2) ELSE truck END AS truck_name FROM trips) GROUP BY truck_name HAVING COUNT(*) > 1)",
    "Trips above the mean of their own family by 3 times": "SELECT COUNT(*) AS trips FROM trips t WHERE ratio_median > 3 * (SELECT AVG(ratio_median) FROM trips x WHERE x.family = t.family)",
    "Running total of NOx: trips until half": "WITH s AS (SELECT nox_total_g, SUM(nox_total_g) OVER (ORDER BY nox_total_g DESC, trip_no) AS run, SUM(nox_total_g) OVER () AS total FROM trips) SELECT COUNT(*) AS trips FROM s WHERE run - nox_total_g < total / 2",
    "Missing power by file set": "SELECT files, ROUND(AVG(missing_power_kw_pct), 1) AS pct, SUM(missing_power_kw_pct > 50) AS trips_over_half FROM trips GROUP BY files",
    "NULL check": "SELECT SUM(efficiency IS NULL) AS no_efficiency, SUM(cold_reference IS NULL) AS no_reference FROM trips",
}
text = "\n\n".join(f"{n}\n{q}\n{pd.read_sql(q, db).to_string(index=False)}" for n, q in Q.items())
open("experiments/sql_questions.txt", "w").write(text)
print(text)
