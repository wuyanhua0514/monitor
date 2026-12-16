-- 每个名单有一到三次拨打，重拨沿用名单、Bot 和版本。
CREATE TABLE dmcall_records_online AS
WITH contacts AS (
    SELECT i, 'M' || i AS contact_id, 10001 + (i%2) AS robot_id,
           16 + hash(i,1)%3 AS v,
           current_date - (3 + hash(i,2)%28)::INT AS first_day
    FROM range(12000) t(i)
), attempts AS (
    SELECT *, i*3+j AS n, first_day + j::INT
        + INTERVAL 1 SECOND * (28800 + hash(i,j,3)%39600) AS local_start_time
    FROM contacts, LATERAL range(1+(hash(i,4)%3)::INT) r(j)
), outcomes AS (
    SELECT *, hash(n,5)%100 < 55 + (v-16)*9 AS is_connected,
           hash(n,6)%100 AS score
    FROM attempts
), calls AS (
    SELECT *,
           CASE WHEN NOT is_connected THEN NULL
                WHEN score<12 THEN 'G' WHEN score<26 THEN 'F'
                ELSE ['A','B','C','D','E'][1+(hash(n,7)%5)::INT] END AS intention,
           CASE WHEN is_connected THEN
             CASE WHEN score<26 OR hash(n,8)%5=0 THEN 1+hash(n,9)%12
                  ELSE 11+hash(n,10)%160 END END::INT AS bill_sec
    FROM outcomes
), turns AS (
    SELECT *,
           CASE WHEN NOT is_connected THEN NULL WHEN score<26 THEN 0
                ELSE 1 + bill_sec//(8+(hash(n,11)%9)::INT) END AS valid_talk_round
    FROM calls
), samples AS (
    SELECT *,
           list_transform(range(coalesce(valid_talk_round,0)),
               k -> (220 + (18-v)*65 + hash(n,k,12)%820)::INT) AS delays,
           CASE WHEN is_connected THEN (1+valid_talk_round+hash(n,13)%3)::INT ELSE 0 END AS llm_n,
           CASE WHEN is_connected THEN 1+valid_talk_round ELSE 0 END AS tts_n
    FROM turns
), totals AS (
    SELECT *, (llm_n*(100+hash(n,14)%700))::INT AS tokens,
           (tts_n-IF(tts_n>0 AND hash(n,15)%8=0,1,0))::INT AS cache_n
    FROM samples
)
SELECT 'Demo' AS company, robot_id, IF(robot_id=10001,'Renewal','Follow-up') AS robot_name,
       (robot_id*100+v)::BIGINT AS version_id, 'V'||v AS version_code,
       'CALL_'||n AS call_id, contact_id, 'Asia/Shanghai' AS time_zone,
       local_start_time AS start_time, local_start_time, local_start_time::DATE AS call_date,
       is_connected, intention, bill_sec, valid_talk_round,
       CASE WHEN bill_sec IS NOT NULL THEN
          ['[0,10)','[10,20)','[20,30)','[30,40)','[40,50)','[50,60)','[60,+∞)'][least(7,1+bill_sec//10)]
       END AS duration_bucket,
       tokens AS input_token_total, (tokens*(hash(n,16)%81)//100)::INT AS cached_input_token_total,
       to_json(delays)::VARCHAR AS e2e_latency_samples_ms,
       (llm_n*(120+hash(n,17)%240))::INT AS llm_ttft_samples_ms, llm_n AS llm_ttft_sample_count,
       (tts_n*(55+hash(n,18)%150))::INT AS tts_ttfa_samples_ms, tts_n AS tts_ttfa_sample_count,
       list_count(list_filter(range(cache_n), k -> hash(n,k,19)%100<54+(v-16)*8))::INT AS tts_cache_hit_turn_count,
       cache_n AS tts_cache_valid_turn_count
FROM totals;
