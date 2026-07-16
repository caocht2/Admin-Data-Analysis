-- ODS 层：原始业务数据存储
-- 包含员工基础信息、行为、工单、反馈、资源使用

CREATE DATABASE IF NOT EXISTS admin_data
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE admin_data;

-- 员工基础表
CREATE TABLE IF NOT EXISTS ods_employee (
    employee_id   INT PRIMARY KEY,
    name          VARCHAR(20),
    department    VARCHAR(30),
    location      VARCHAR(20),
    job_level     VARCHAR(20),
    entry_date    DATE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 员工每日行为表
CREATE TABLE IF NOT EXISTS ods_employee_behavior (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    employee_id     INT NOT NULL,
    department      VARCHAR(30),
    location        VARCHAR(20),
    date            DATE NOT NULL,
    online_duration DECIMAL(5,2) COMMENT '在线时长(小时)',
    office_duration DECIMAL(5,2) COMMENT '在办公室时长(小时)',
    activity_level  ENUM('高','中','低'),
    load_time       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_emp_date (employee_id, date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 服务工单表
CREATE TABLE IF NOT EXISTS ods_service_order (
    ticket_id        BIGINT AUTO_INCREMENT PRIMARY KEY,
    employee_id      INT NOT NULL,
    service_type     VARCHAR(20) NOT NULL COMMENT 'IT/保洁/维修/办公用品/门禁等',
    priority         ENUM('低','中','高','紧急') DEFAULT '中',
    create_time      DATETIME NOT NULL,
    response_time    DATETIME,
    solve_time       DATETIME,
    satisfaction     TINYINT COMMENT '1-5评分',
    status           ENUM('已完成','处理中','已关闭') DEFAULT '处理中',
    experiment_group ENUM('A','B') COMMENT 'AB实验分组',
    load_time        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_emp (employee_id),
    INDEX idx_create (create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 反馈表（NPS/满意度）
CREATE TABLE IF NOT EXISTS ods_feedback (
    feedback_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    score       INT COMMENT 'NPS分数 0-10',
    comment     TEXT,
    date        DATE NOT NULL,
    load_time   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_emp_date (employee_id, date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 资源使用表
CREATE TABLE IF NOT EXISTS ods_resource_usage (
    usage_id       BIGINT AUTO_INCREMENT PRIMARY KEY,
    resource_id    INT NOT NULL COMMENT '资源编号(会议室/工位)',
    type           ENUM('会议室','工位','其他') NOT NULL,
    usage_time     DATETIME NOT NULL,
    occupancy_rate DECIMAL(5,2) COMMENT '使用率 0-100',
    load_time      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_res_type_time (type, usage_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;