-- 05_etl_ads.sql（重构版 - 消除笛卡尔积）
-- 原则：先将多行表聚合成一行一维度，再 LEFT JOIN

USE admin_data;

-- ============================================================
-- 1. 员工体验成长宽表（每人一行）
-- ============================================================
TRUNCATE TABLE ads_employee_growth_detail;
INSERT INTO ads_employee_growth_detail
SELECT
    e.employee_id,
    e.department,
    e.location,
    COALESCE(beh.activity_score, 0) AS activity_score,
    COALESCE(svc.service_count, 0) AS service_count,
    COALESCE(svc.avg_response_h, 0) AS avg_response_h,
    COALESCE(svc.avg_solve_h, 0) AS avg_solve_h,
    COALESCE(svc.avg_satisfaction, 0) AS avg_satisfaction,
    CASE
        WHEN fb.avg_score IS NULL THEN 'Unknown'
        WHEN fb.avg_score >= 9 THEN 'Promoter'
        WHEN fb.avg_score >= 7 THEN 'Passive'
        ELSE 'Detractor'
    END AS nps_level,
    CASE
        WHEN (0.35 * (COALESCE(fb.avg_score, 0) + 10) / 2 * 10
            + 0.25 * (100 - LEAST(COALESCE(svc.avg_response_h, 0) / 24 * 100, 100))
            + 0.2 * COALESCE(beh.avg_office_hours, 0) / 8 * 100
            + 0.2 * LEAST(COALESCE(svc.service_count, 0) / 3.0 * 100, 100)
        ) >= 80 THEN '高'
        WHEN (0.35 * (COALESCE(fb.avg_score, 0) + 10) / 2 * 10
            + 0.25 * (100 - LEAST(COALESCE(svc.avg_response_h, 0) / 24 * 100, 100))
            + 0.2 * COALESCE(beh.avg_office_hours, 0) / 8 * 100
            + 0.2 * LEAST(COALESCE(svc.service_count, 0) / 3.0 * 100, 100)
        ) >= 60 THEN '中'
        ELSE '低'
    END AS experience_level
FROM ods_employee e
-- 行为聚合（每人平均在线时长、平均办公室时长）
LEFT JOIN (
    SELECT
        employee_id,
        ROUND(AVG(online_hours) / 8, 2) AS activity_score,
        ROUND(AVG(office_hours), 2) AS avg_office_hours
    FROM dwd_employee_daily
    GROUP BY employee_id
) beh ON e.employee_id = beh.employee_id
-- 工单聚合（每人服务次数、平均响应/解决时间、平均满意度）
LEFT JOIN (
    SELECT
        employee_id,
        COUNT(*) AS service_count,
        ROUND(AVG(response_minutes) / 60, 2) AS avg_response_h,
        ROUND(AVG(solve_minutes) / 60, 2) AS avg_solve_h,
        ROUND(AVG(satisfaction), 2) AS avg_satisfaction
    FROM dwd_service_detail
    GROUP BY employee_id
) svc ON e.employee_id = svc.employee_id
-- 反馈聚合（每人平均 NPS 分数）
LEFT JOIN (
    SELECT
        employee_id,
        AVG(score) AS avg_score
    FROM ods_feedback
    GROUP BY employee_id
) fb ON e.employee_id = fb.employee_id;

-- ============================================================
-- 2. 每日运营核心 KPI（每天一行）
-- ============================================================
TRUNCATE TABLE ads_daily_kpi;
INSERT INTO ads_daily_kpi
    (dt, nps, meeting_utilization, seat_utilization, ticket_completion_rate,
     avg_response_min, avg_solve_min, event_count, health_index)
SELECT
    d.date AS dt,
    COALESCE(fb.nps, 0) AS nps,
    COALESCE(res.meeting_utilization, 0) AS meeting_utilization,
    COALESCE(res.seat_utilization, 0) AS seat_utilization,
    COALESCE(svc.completion_rate, 0) AS ticket_completion_rate,
    COALESCE(svc.avg_response_min, 0) AS avg_response_min,
    COALESCE(svc.avg_solve_min, 0) AS avg_solve_min,
    COALESCE(evt.event_count, 0) AS event_count,
    -- 健康指数（复合计算）
    LEAST(100, GREATEST(0,
        0.35 * ((COALESCE(fb.nps, 0) + 100) / 2)
        + 0.25 * (100 - LEAST(COALESCE(svc.avg_response_min, 0) / 60 / 24 * 100, 100))
        + 0.2 * (COALESCE(res.meeting_utilization, 0) * 100 + COALESCE(res.seat_utilization, 0) * 100) / 2
        + 0.2 * LEAST(COALESCE(svc.active_users, 0) / 5000.0 * 100, 100)
    )) AS health_index
FROM (SELECT DISTINCT date FROM dwd_employee_daily) d
-- 每日 NPS 聚合
LEFT JOIN (
    SELECT
        date,
        (SUM(score >= 9) - SUM(score <= 6)) * 100.0 / NULLIF(COUNT(*), 0) AS nps
    FROM ods_feedback
    GROUP BY date
) fb ON d.date = fb.date
-- 每日工单聚合
LEFT JOIN (
    SELECT
        DATE(create_time) AS dt,
        COUNT(*) AS total_tickets,
        SUM(CASE WHEN status = '已完成' THEN 1 ELSE 0 END) AS completed,
        SUM(CASE WHEN status = '已完成' THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(*), 0) AS completion_rate,
        AVG(response_minutes) AS avg_response_min,
        AVG(solve_minutes) AS avg_solve_min,
        COUNT(DISTINCT employee_id) AS active_users
    FROM dwd_service_detail
    GROUP BY DATE(create_time)
) svc ON d.date = svc.dt
-- 每日资源利用聚合
LEFT JOIN (
    SELECT
        usage_date,
        AVG(CASE WHEN type = '会议室' THEN occupancy_rate END) / 100 AS meeting_utilization,
        AVG(CASE WHEN type = '工位' THEN occupancy_rate END) / 100 AS seat_utilization
    FROM dwd_resource_detail
    GROUP BY usage_date
) res ON d.date = res.usage_date
-- 每日异常事件计数
LEFT JOIN (
    SELECT
        event_date,
        COUNT(*) AS event_count
    FROM ads_event_monitor
    GROUP BY event_date
) evt ON d.date = evt.event_date;

-- 3. 月度体验指数（每月一行）
TRUNCATE TABLE ads_experience_index;
INSERT INTO ads_experience_index
SELECT
    kpi.month,
    AVG(kpi.nps) AS nps,
    AVG(kpi.ticket_completion_rate) AS satisfaction_avg,
    NULL AS complaint_rate,
    AVG(kpi.avg_response_min) / 60 AS avg_response_h,
    AVG(kpi.avg_solve_min) / 60 AS avg_solve_h,
    NULL AS first_resolution_rate,
    MAX(COALESCE(beh.office_freq, 0)) AS office_freq,            -- 修复点
    MAX(COALESCE(svc.service_usage_rate, 0)) AS service_usage_rate,  -- 修复点
    AVG(kpi.meeting_utilization) AS meeting_utilization,
    AVG(kpi.seat_utilization) AS space_utilization,
    AVG(kpi.health_index) AS experience_index
FROM (
    SELECT
        DATE_FORMAT(dt, '%Y-%m') AS month,
        nps,
        ticket_completion_rate,
        avg_response_min,
        avg_solve_min,
        meeting_utilization,
        seat_utilization,
        health_index
    FROM ads_daily_kpi
) kpi
LEFT JOIN (
    SELECT
        DATE_FORMAT(date, '%Y-%m') AS month,
        AVG(office_hours / 8) AS office_freq
    FROM dwd_employee_daily
    GROUP BY month
) beh ON kpi.month = beh.month
LEFT JOIN (
    SELECT
        DATE_FORMAT(create_time, '%Y-%m') AS month,
        COUNT(DISTINCT employee_id) * 1.0 / 5000 AS service_usage_rate
    FROM dwd_service_detail
    GROUP BY month
) svc ON kpi.month = svc.month
GROUP BY kpi.month;