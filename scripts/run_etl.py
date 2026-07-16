"""
run_etl.py（修复版 - 完整 ETL：ODS → DWD → ADS）
功能：先清空 DWD/ADS 目标表，再执行 SQL 文件中的 INSERT 语句
"""

import os, sys, time
from sqlalchemy import create_engine, text

# ---------- 路径与配置 ----------
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
SQL_DIR = os.path.join(PROJECT_ROOT, 'sql')
sys.path.extend([PROJECT_ROOT, CURRENT_DIR])

try:
    from config import DB_CONFIG
except ImportError:
    DB_CONFIG = {
        'host': 'localhost', 'port': 3306,
        'user': 'root', 'password': 'your_password',
        'database': 'admin_data', 'charset': 'utf8mb4'
    }

engine = create_engine(
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
    f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
)

# ---------- 通用函数：只执行 SQL 文件中的 INSERT 语句 ----------
def execute_inserts_from_file(filepath, description):
    """仅执行 .sql 文件中以 INSERT 开头的语句"""
    if not os.path.exists(filepath):
        print(f"❌ 文件不存在: {filepath}")
        return False

    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # 提取所有 INSERT 语句（忽略大小写）
    statements = []
    for stmt in content.split(';'):
        stmt = stmt.strip()
        if stmt.upper().startswith('INSERT'):
            statements.append(stmt)

    print(f"\n📄 {description} ({len(statements)} 条 INSERT)")
    with engine.connect() as conn:
        for idx, stmt in enumerate(statements, 1):
            preview = stmt.replace('\n', ' ')[:100]
            print(f"  ⏳ [{idx}] {preview}...", end='', flush=True)
            try:
                t0 = time.time()
                result = conn.execute(text(stmt))
                conn.commit()
                rows = result.rowcount if result.rowcount >= 0 else 0
                print(f" ✅ {rows} 行, {time.time()-t0:.1f}s")
            except Exception as e:
                print(f"\n  ❌ 失败: {e}")
                return False
    print(f"✅ {description} 完成\n")
    return True

# ---------- 手动清空表 ----------
def truncate_tables():
    tables = [
        'dwd_employee_daily',
        'dwd_service_detail',
        'dwd_resource_detail',
        'ads_employee_growth_detail',
        'ads_daily_kpi',
        'ads_experience_index'
    ]
    print("🧹 清空 DWD / ADS 目标表...")
    with engine.connect() as conn:
        for t in tables:
            try:
                conn.execute(text(f"TRUNCATE TABLE {t}"))
                conn.commit()
                print(f"  ✅ {t}")
            except Exception as e:
                print(f"  ⚠️ {t} 清空失败（可能不存在）: {e}")
    print()

# ---------- 主流程 ----------
def main():
    dwd_file = os.path.join(SQL_DIR, '04_etl_dwd.sql')
    ads_file = os.path.join(SQL_DIR, '05_etl_ads.sql')

    # 1. 清空目标表
    truncate_tables()

    # 2. 执行 DWD 层 INSERT
    print("🚀 开始执行 DWD 层 INSERT")
    if not execute_inserts_from_file(dwd_file, "DWD 层"):
        print("⛔ DWD 层失败，终止。")
        return

    # 3. 执行 ADS 层 INSERT
    print("🚀 开始执行 ADS 层 INSERT")
    if not execute_inserts_from_file(ads_file, "ADS 层"):
        print("⛔ ADS 层失败，终止。")
        return

    print("\n🎉 全部 SQL ETL 完成！")
    print("⚠️  请运行 Python 分析脚本填充剩余 ADS 表：")
    print("    python scripts/analysis/employee_segmentation.py")
    print("    python scripts/analysis/anomaly_detection.py")

if __name__ == '__main__':
    main()