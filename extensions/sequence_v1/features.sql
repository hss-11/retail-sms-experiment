WITH events AS (
      SELECT t.client_id, ts_min AS ts, ln(1+sum(receipt_max)) AS x
      FROM transactions t JOIN population USING(client_id)
      WHERE ts_min < DATE '2019-03-19' GROUP BY 1,2
    ), recent AS (
      SELECT *, row_number() OVER (PARTITION BY client_id ORDER BY ts DESC) AS back
      FROM events QUALIFY back<=8
    ), pairs AS (
      SELECT *, lag(x) OVER w AS prev_x, epoch(ts-lag(ts) OVER w)/86400 AS gap
      FROM recent WINDOW w AS (PARTITION BY client_id ORDER BY ts)
    )
    SELECT client_id, count(*) AS n_tail, (count(*)<8)::INT AS short_tail,
      avg(x) AS mean_x, stddev_pop(x) AS sd_x,min(x) AS min_x,max(x) AS max_x,
      avg(gap) AS mean_gap,stddev_pop(gap) AS sd_gap,
      epoch(max(ts)-min(ts))/86400 AS span_days,(count(*)=1)::INT AS no_gap,
      CASE WHEN count(*)>=2 THEN max(x) FILTER(WHERE back=1)-avg(x) END AS last_deviation,
      CASE WHEN count(*)=8 THEN avg(x) FILTER(WHERE back<=4)-avg(x) FILTER(WHERE back>4) END AS half_change,
      CASE WHEN count(*)>=3 THEN regr_slope(x,-back) END AS amount_slope,
      avg(abs(x-prev_x)) AS neighbor_change,
      CASE WHEN count(*)=8 THEN avg(gap) FILTER(WHERE back<=3)-avg(gap) FILTER(WHERE back>3) END AS gap_change,
      CASE WHEN count(gap)>=3 THEN regr_slope(gap,-back) END AS gap_slope
    FROM pairs GROUP BY client_id ORDER BY client_id