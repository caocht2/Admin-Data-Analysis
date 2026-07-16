-- ADS 层：面向应用的主题指标表

USE admin_data;

-- 员工体验宽表（含体验等级）
CREATE TABLE IF NOT EXISTS ads_employee_growth_detail (
    employee_id       INT PRIMARY KEY,
    department        VARCHAR(30),
    location          VARCHAR(20),
    activity_score    DECIMAL(5,2),
    service_count     INT,
    avg_response_h    DECIMAL(6,2),
    avg_solve_h       DECIMAL(6,2),
    avg_satisfaction  DECIMAL(3,2),
    nps_level         VARCHAR(10),
    experience_level  VARCHAR(10) COMMENT '高/中/低'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 每日运营核心KPI
CREATE TABLE IF NOT EXISTS ads_daily_kpi (
    dt                    DATE PRIMARY KEY,
    nps                   DECIMAL(5,2),
    meeting_utilization   DECIMAL(5,4),
    seat_utilization      DECIMAL(5,4),
    ticket_completion_rate DECIMAL(5,4),
    avg_response_min      DECIMAL(6,1),
    avg_solve_min         DECIMAL(6,1),
    event_count           INT,
    health_index          DECIMAL(4,1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 月度体验指数
CREATE TABLE IF NOT EXISTS ads_experience_index (
    month               VARCHAR(7) PRIMARY KEY,
    nps                 DECIMAL(5,2),
    satisfaction_avg    DECIMAL(3,2),
    complaint_rate      DECIMAL(5,4),
    avg_response_h      DECIMAL(6,2),
    avg_solve_h         DECIMAL(6,2),
    first_resolution_rate DECIMAL(5,4),
    office_freq         DECIMAL(4,2),
    service_usage_rate  DECIMAL(5,4),
    meeting_utilization DECIMAL(5,4),
    space_utilization   DECIMAL(5,4),
    experience_index    DECIMAL(5,2)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 员工聚类分群标签
CREATE TABLE IF NOT EXISTS ads_employee_segment (
    employee_id INT PRIMARY KEY,
    segment     VARCHAR(20) COMMENT '高体验员工/潜在流失员工/低活跃员工'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 异常事件监控表
CREATE TABLE IF NOT EXISTS ads_event_monitor (
    event_id    BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_type  VARCHAR(30) COMMENT 'NPS骤降/工单激增/会议室爽约率异常',
    event_date  DATE,
    metric_value DECIMAL(10,2),
    threshold   DECIMAL(10,2),
    severity    ENUM('高','中','低'),
    description VARCHAR(200),
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;