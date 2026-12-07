WITH base AS (
 SELECT client_id,COUNT(*) receipts,SUM(receipt_max) amount,AVG(receipt_max) mean_receipt,
 MEDIAN(receipt_max) median_receipt,MAX(receipt_max) max_receipt,
 COALESCE(STDDEV_SAMP(receipt_max),0) sd_receipt,
 date_diff('day',MAX(ts_min),TIMESTAMP '2019-03-19') recency_days,
 date_diff('day',MIN(ts_min),TIMESTAMP '2019-03-19') observed_days,
 COUNT(DISTINCT CAST(ts_min AS DATE)) active_days,
 COUNT(*) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 7 DAY) receipts_7,COALESCE(SUM(receipt_max) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 7 DAY),0) amount_7,COUNT(DISTINCT CAST(ts_min AS DATE)) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 7 DAY) active_days_7,COUNT(*) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 28 DAY) receipts_28,COALESCE(SUM(receipt_max) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 28 DAY),0) amount_28,COUNT(DISTINCT CAST(ts_min AS DATE)) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 28 DAY) active_days_28,COUNT(*) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 56 DAY) receipts_56,COALESCE(SUM(receipt_max) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 56 DAY),0) amount_56,COUNT(DISTINCT CAST(ts_min AS DATE)) FILTER(WHERE ts_min >= TIMESTAMP '2019-03-19' - INTERVAL 56 DAY) active_days_56
 FROM transactions GROUP BY client_id
), diversity AS (
 SELECT p.client_id,COUNT(*) line_count,COUNT(DISTINCT p.product_id) unique_products,
 COUNT(DISTINCT p.store_id) unique_stores,COUNT(DISTINCT d.level_2) unique_categories,
 COUNT(DISTINCT CASE WHEN product_quantity>0 THEN p.product_id END) positive_qty_products,
 AVG(CASE WHEN product_quantity=0 THEN 1.0 ELSE 0 END) zero_quantity_share,
 AVG(CASE WHEN d.brand_id IS NULL THEN 1.0 ELSE 0 END) missing_brand_share,
 AVG(CAST(d.is_own_trademark AS DOUBLE)) own_brand_line_share,
 AVG(CAST(d.is_alcohol AS DOUBLE)) alcohol_line_share
 FROM purchases p JOIN uplift_train u USING(client_id) LEFT JOIN products d USING(product_id) GROUP BY p.client_id
)
SELECT b.*,d.* EXCLUDE(client_id),
 b.receipts_7/7.0-b.receipts_28/28.0 recent_frequency_change,
 b.amount_28/28.0-b.amount_56/56.0 recent_amount_change,
 b.active_days/b.observed_days::DOUBLE active_day_share,
 CAST(b.observed_days<56 AS INTEGER) short_history,
 t.treatment_flg,t.target
FROM base b JOIN diversity d USING(client_id) JOIN uplift_train t USING(client_id)
ORDER BY client_id