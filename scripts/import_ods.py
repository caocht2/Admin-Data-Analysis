"""
import_ods.py
功能：将 data/ 目录下的 CSV 批量导入 MySQL ODS 层
"""

import os
import sys
import pandas as pd
from sqlalchemy import create_engine, text

# ---------- 路径与配置 ----------
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
sys.path.extend([PROJECT_ROOT, CURRENT_DIR])

try:
    from config import DB_CONFIG
except ImportError:
    DB_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': 'pass_word',
        'database': 'admin_data',
        'charset': 'utf8mb4'
    }

# import_ods.py 中
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')

engine_url = f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@" \
             f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
engine = create_engine(engine_url)

# ---------- 建表 SQL（字典，必须包含所有表） ----------
CREATE_TABLE_SQLS = {
    'employee': """
        CREATE TABLE IF NOT EXISTS ods_employee (
            employee_id   INT PRIMARY KEY,
            name          VARCHAR(20),
            department    VARCHAR(30),
            location      VARCHAR(20),
            job_level     VARCHAR(20),
            entry_date    DATE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    'employee_behavior': """
        CREATE TABLE IF NOT EXISTS ods_employee_behavior (
            id              BIGINT AUTO_INCREMENT PRIMARY KEY,
            employee_id     INT NOT NULL,
            department      VARCHAR(30),
            location        VARCHAR(20),
            date            DATE NOT NULL,
            online_duration DECIMAL(5,2),
            office_duration DECIMAL(5,2),
            activity_level  VARCHAR(10),
            load_time       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    'service_order': """
        CREATE TABLE IF NOT EXISTS ods_service_order (
            ticket_id        BIGINT PRIMARY KEY,
            employee_id      INT NOT NULL,
            service_type     VARCHAR(20) NOT NULL,
            priority         VARCHAR(10) DEFAULT '中',
            create_time      DATETIME NOT NULL,
            response_time    DATETIME,
            solve_time       DATETIME,
            satisfaction     TINYINT,
            status           VARCHAR(10),
            experiment_group VARCHAR(2),
            load_time        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    'meeting_record': """
        CREATE TABLE IF NOT EXISTS ods_meeting_record (
            meeting_id      BIGINT PRIMARY KEY,
            room_id         INT,
            employee_id     INT,
            reserve_time    DATETIME,
            start_time      DATETIME,
            end_time        DATETIME,
            status          VARCHAR(10),
            load_time       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    'feedback': """
        CREATE TABLE IF NOT EXISTS ods_feedback (
            feedback_id BIGINT PRIMARY KEY,
            employee_id INT NOT NULL,
            score       INT,
            comment     TEXT,
            date        DATE NOT NULL,
            load_time   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """,
    'resource_usage': """
        CREATE TABLE IF NOT EXISTS ods_resource_usage (
            usage_id        BIGINT PRIMARY KEY,
            resource_id     INT NOT NULL,
            type            VARCHAR(10) NOT NULL,
            usage_time      DATETIME NOT NULL,
            occupancy_rate  DECIMAL(5,2),
            load_time       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """
}

# ---------- 导入任务 ----------
IMPORT_TASKS = [
    ('employee.csv', 'ods_employee', ['entry_date']),
    ('employee_behavior.csv', 'ods_employee_behavior', ['date']),
    ('service_order.csv', 'ods_service_order', ['create_time', 'response_time', 'solve_time']),
    ('meeting_record.csv', 'ods_meeting_record', ['reserve_time', 'start_time', 'end_time']),
    ('feedback.csv', 'ods_feedback', ['date']),
    ('resource_usage.csv', 'ods_resource_usage', ['usage_time']),
]

def safe_date_convert(df, date_cols):
    for col in date_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
    return df

def import_table(csv_file, table_name, date_cols, default_date='2025-01-01'):
    csv_path = os.path.join(DATA_DIR, csv_file)
    if not os.path.exists(csv_path):
        print(f"⚠️ 文件不存在，跳过：{csv_path}")
        return
    print(f"📥 正在导入 {csv_file} -> {table_name} ...")
    try:
        with engine.connect() as conn:
            conn.execute(text(f"TRUNCATE TABLE {table_name}"))
            conn.commit()
        chunk_size = 5000
        total_rows = 0
        for i, chunk in enumerate(pd.read_csv(csv_path, chunksize=chunk_size, low_memory=False)):
            for col in chunk.columns:
                chunk = chunk[chunk[col] != col]
            if date_cols:
                chunk = safe_date_convert(chunk, date_cols)
                # 只对 NOT NULL 的列填充默认日期，可空列保持 NaT
                # 定义每张表中不允许为 NULL 的日期列（需与 ODS 表结构一致）
                not_null_cols = {
                    'ods_employee': ['entry_date'],
                    'ods_employee_behavior': ['date'],
                    'ods_service_order': ['create_time'],  # response_time, solve_time 可为空，不填充
                    'ods_meeting_record': ['reserve_time'],  # 按实际表结构调整
                    'ods_feedback': ['date'],
                    'ods_resource_usage': ['usage_time']
                }
                fill_cols = not_null_cols.get(table_name, [])
                for col in fill_cols:
                    if col in chunk.columns and chunk[col].isna().any():
                        chunk[col] = chunk[col].fillna(pd.Timestamp(default_date))
            chunk.to_sql(table_name, engine, if_exists='append', index=False)
            total_rows += len(chunk)
            if (i+1) % 20 == 0:
                print(f"  已导入 {total_rows} 行...")
        print(f"✅ {table_name} 导入完成，共 {total_rows} 行。")
    except Exception as e:
        print(f"❌ {table_name} 导入失败：{e}")
        engine.dispose()

def main():
    print("🔧 检查并创建 ODS 表 ...")
    for table_name, sql in CREATE_TABLE_SQLS.items():
        try:
            with engine.connect() as conn:
                conn.execute(text(sql))
                conn.commit()
            print(f"  ✓ 表 {table_name} 已就绪")
        except Exception as e:
            print(f"  ✗ 表 {table_name} 创建失败：{e}")

    print("\n🚀 开始导入数据...")
    for csv_file, table_name, date_cols in IMPORT_TASKS:
        import_table(csv_file, table_name, date_cols)
    print("\n🎉 全部数据导入完成！")

if __name__ == '__main__':
    main()