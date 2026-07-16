# -- ETL：ODS → DWD 清洗与宽表生成
#
# USE admin_data;
#
# -- 1. 生成员工每日明细宽表
# TRUNCATE TABLE dwd_employee_daily;
# INSERT INTO dwd_employee_daily
# SELECT
#     b.employee_id,
#     e.department,
#     e.location,
#     b.date,
#     b.online_duration,
#     b.office_duration,
#     b.activity_level,
#     COUNT(DISTINCT s.ticket_id) AS ticket_count,
#     ROUND(AVG(s.satisfaction), 2) AS avg_satisfaction,
#     ROUND(AVG(f.score), 1) AS avg_nps
# FROM ods_employee_behavior b
# LEFT JOIN ods_employee e ON b.employee_id = e.employee_id
# LEFT JOIN ods_service_order s
#     ON b.employee_id = s.employee_id AND DATE(s.create_time) = b.date
# LEFT JOIN ods_feedback f
#     ON b.employee_id = f.employee_id AND f.date = b.date
# WHERE b.date IS NOT NULL
# GROUP BY b.employee_id, e.department, e.location, b.date,
#          b.online_duration, b.office_duration, b.activity_level;
#
# -- 2. 生成服务工单明细宽表
# TRUNCATE TABLE dwd_service_detail;
# INSERT INTO dwd_service_detail
# SELECT
#     s.ticket_id,
#     s.employee_id,
#     e.department,
#     e.location,
#     s.service_type,
#     s.priority,
#     s.create_time,
#     s.response_time,
#     s.solve_time,
#     s.satisfaction,
#     s.status,
#     s.experiment_group,
#     TIMESTAMPDIFF(MINUTE, s.create_time, s.response_time) AS response_minutes,
#     TIMESTAMPDIFF(MINUTE, s.create_time, s.solve_time) AS solve_minutes,
#     CASE
#         WHEN TIMESTAMPDIFF(MINUTE, s.create_time, s.solve_time) >
#              CASE s.priority WHEN '紧急' THEN 120 ELSE 480 END
#         THEN 1 ELSE 0
#     END AS is_overtime
# FROM ods_service_order s
# LEFT JOIN ods_employee e ON s.employee_id = e.employee_id
# WHERE s.create_time IS NOT NULL;
#
# -- 3. 生成资源使用明细表
# TRUNCATE TABLE dwd_resource_detail;
# INSERT INTO dwd_resource_detail
# SELECT
#     resource_id,
#     type,
#     DATE(usage_time) AS usage_date,
#     SUM(TIMESTAMPDIFF(MINUTE, usage_time, DATE_ADD(usage_time, INTERVAL 1 HOUR))) AS usage_minutes,
#     AVG(occupancy_rate) AS occupancy_rate
# FROM ods_resource_usage
# WHERE usage_time IS NOT NULL
# GROUP BY resource_id, type, DATE(usage_time);

-- 04_etl_dwd.sql（优化版 - 消除笛卡尔积）
-- ETL：ODS → DWD 清洗与宽表生成
-- 原则：多行明细表先按维度聚合，再与主表关联

USE admin_data;

-- ============================================================
-- 1. 生成员工每日明细宽表
-- ============================================================
TRUNCATE TABLE dwd_employee_daily;
INSERT INTO dwd_employee_daily
SELECT
    b.employee_id,
    b.department,
    b.location,
    b.date,
    b.avg_online_hours AS online_duration,
    b.avg_office_hours AS office_duration,
    b.activity_level,
    COALESCE(svc.ticket_count, 0) AS ticket_count,
    COALESCE(svc.avg_satisfaction, 0) AS avg_satisfaction,
    COALESCE(fb.avg_score, 0) AS avg_nps
FROM (
    -- 先聚合行为表，确保每人每天唯一
    SELECT
        employee_id,
        MAX(department) AS department,
        MAX(location) AS location,
        date,
        ROUND(AVG(online_duration), 2) AS avg_online_hours,
        ROUND(AVG(office_duration), 2) AS avg_office_hours,
        MAX(activity_level) AS activity_level
    FROM ods_employee_behavior
    WHERE date IS NOT NULL
    GROUP BY employee_id, date
) b
LEFT JOIN ods_employee e ON b.employee_id = e.employee_id
-- 工单聚合
LEFT JOIN (
    SELECT
        employee_id,
        DATE(create_time) AS dt,
        COUNT(*) AS ticket_count,
        ROUND(AVG(satisfaction), 2) AS avg_satisfaction
    FROM ods_service_order
    WHERE create_time IS NOT NULL
    GROUP BY employee_id, DATE(create_time)
) svc ON b.employee_id = svc.employee_id AND b.date = svc.dt
-- 反馈聚合
LEFT JOIN (
    SELECT
        employee_id,
        date,
        AVG(score) AS avg_score
    FROM ods_feedback
    GROUP BY employee_id, date
) fb ON b.employee_id = fb.employee_id AND b.date = fb.date;

-- ============================================================
-- 2. 生成服务工单明细宽表
-- ============================================================
TRUNCATE TABLE dwd_service_detail;
INSERT INTO dwd_service_detail
SELECT
    s.ticket_id,
    s.employee_id,
    e.department,
    e.location,
    s.service_type,
    s.priority,
    s.create_time,
    s.response_time,
    s.solve_time,
    s.satisfaction,
    s.status,
    s.experiment_group,
    TIMESTAMPDIFF(MINUTE, s.create_time, s.response_time) AS response_minutes,
    TIMESTAMPDIFF(MINUTE, s.create_time, s.solve_time) AS solve_minutes,
    CASE
        WHEN TIMESTAMPDIFF(MINUTE, s.create_time, s.solve_time) >
             CASE s.priority WHEN '紧急' THEN 120 ELSE 480 END
        THEN 1 ELSE 0
    END AS is_overtime
FROM ods_service_order s
LEFT JOIN ods_employee e ON s.employee_id = e.employee_id
WHERE s.create_time IS NOT NULL;

-- ============================================================
-- 3. 生成资源使用明细表
-- ============================================================
TRUNCATE TABLE dwd_resource_detail;
INSERT INTO dwd_resource_detail
SELECT
    resource_id,
    type,
    DATE(usage_time) AS usage_date,
    SUM(TIMESTAMPDIFF(MINUTE, usage_time, DATE_ADD(usage_time, INTERVAL 1 HOUR))) AS usage_minutes,
    AVG(occupancy_rate) AS occupancy_rate
FROM ods_resource_usage
WHERE usage_time IS NOT NULL
GROUP BY resource_id, type, DATE(usage_time);