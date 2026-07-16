-- DWD 层：明细宽表，经清洗与维度关联

USE admin_data;

-- 员工每日明细宽表：行为 + 服务次数 + 反馈
CREATE TABLE IF NOT EXISTS dwd_employee_daily (
    employee_id    INT,
    department     VARCHAR(30),
    location       VARCHAR(20),
    date           DATE,
    online_hours   DECIMAL(5,2),
    office_hours   DECIMAL(5,2),
    activity_level VARCHAR(10),
    ticket_count   INT DEFAULT 0,
    avg_satisfaction DECIMAL(3,2),
    avg_nps        DECIMAL(3,1),
    PRIMARY KEY (employee_id, date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 服务工单明细宽表
CREATE TABLE IF NOT EXISTS dwd_service_detail (
    ticket_id        BIGINT PRIMARY KEY,
    employee_id      INT,
    department       VARCHAR(30),
    location         VARCHAR(20),
    service_type     VARCHAR(20),
    priority         VARCHAR(10),
    create_time      DATETIME,
    response_time    DATETIME,
    solve_time       DATETIME,
    satisfaction     TINYINT,
    status           VARCHAR(10),
    experiment_group VARCHAR(2),
    response_minutes INT COMMENT '响应时长(分钟)',
    solve_minutes    INT COMMENT '解决时长(分钟)',
    is_overtime      TINYINT DEFAULT 0 COMMENT '是否超时(1:是)'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 资源使用明细表
CREATE TABLE IF NOT EXISTS dwd_resource_detail (
    resource_id    INT,
    type           VARCHAR(10),
    usage_date     DATE,
    usage_minutes  INT COMMENT '当日使用时长(分钟)',
    occupancy_rate DECIMAL(5,2),
    PRIMARY KEY (resource_id, type, usage_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;