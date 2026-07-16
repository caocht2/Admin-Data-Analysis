-- 高级分析查询示例

USE admin_data;

-- 1. 部门内员工体验排名 (窗口函数)
WITH scored AS (
    SELECT
        employee_id,
        department,
        (0.5 * ( (CASE WHEN nps_level = 'Promoter' THEN 10
                        WHEN nps_level = 'Passive' THEN 7
                        ELSE 3 END + 10) / 2 * 10) +
         0.5 * (100 - LEAST(avg_response_h / 24 * 100, 100))
        ) AS experience_score
    FROM ads_employee_growth_detail
)
SELECT
    employee_id,
    department,
    experience_score,
    RANK() OVER (PARTITION BY department ORDER BY experience_score DESC) AS dept_rank,
    RANK() OVER (ORDER BY experience_score DESC) AS overall_rank
FROM scored
ORDER BY department, dept_rank;

-- 2. 服务漏斗分析（日转化率）
WITH daily_funnel AS (
    SELECT
        DATE(create_time) AS dt,
        COUNT(*) AS total_created,
        SUM(CASE WHEN response_time IS NOT NULL THEN 1 ELSE 0 END) AS responded,
        SUM(CASE WHEN solve_time IS NOT NULL THEN 1 ELSE 0 END) AS solved,
        SUM(CASE WHEN satisfaction IS NOT NULL THEN 1 ELSE 0 END) AS evaluated
    FROM dwd_service_detail
    GROUP BY DATE(create_time)
)
SELECT
    dt,
    total_created,
    responded,
    solved,
    evaluated,
    ROUND(responded / total_created * 100, 1) AS response_rate,
    ROUND(solved / responded * 100, 1) AS solve_rate,
    ROUND(evaluated / solved * 100, 1) AS evaluation_rate
FROM daily_funnel
ORDER BY dt;

-- 3. 留存分析：低满意员工30天后恢复率
WITH first_low AS (
    SELECT employee_id, MIN(date) AS first_low_date
    FROM ods_feedback
    WHERE score <= 6
    GROUP BY employee_id
),
recovery AS (
    SELECT
        fl.employee_id,
        fl.first_low_date,
        MAX(CASE WHEN f2.score >= 7 THEN 1 ELSE 0 END) AS recovered
    FROM first_low fl
    LEFT JOIN ods_feedback f2
        ON fl.employee_id = f2.employee_id
        AND f2.date BETWEEN DATE_ADD(fl.first_low_date, INTERVAL 30 DAY)
                        AND DATE_ADD(fl.first_low_date, INTERVAL 90 DAY)
    GROUP BY fl.employee_id, fl.first_low_date
)
SELECT
    COUNT(*) AS total_low,
    SUM(recovered) AS recovered_count,
    ROUND(SUM(recovered)/COUNT(*)*100, 1) AS recovery_rate
FROM recovery;

-- 4. 用户分层分布（高体验/流失/低活跃占比）
SELECT
    experience_level,
    COUNT(*) AS cnt,
    ROUND(COUNT(*)/(SELECT COUNT(*) FROM ads_employee_growth_detail)*100, 1) AS pct
FROM ads_employee_growth_detail
GROUP BY experience_level;

-- 5. 近30天异常事件列表
SELECT *
FROM ads_event_monitor
WHERE event_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
ORDER BY event_date DESC, severity;