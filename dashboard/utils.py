"""
utils.py
Dashboard 公共工具模块
提供数据库连接、NPS 计算、颜色常量等
"""

import os
import sys
from sqlalchemy import create_engine

# 将项目根目录和 scripts 目录加入搜索路径，确保可以导入 config
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.join(current_dir, '..')
scripts_dir = os.path.join(root_dir, 'scripts')
sys.path.extend([root_dir, scripts_dir])

try:
    from config import DB_CONFIG
except ImportError:
    # 若 config.py 不存在，使用默认配置（部署时请修改）
    DB_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': 'your_password',
        'database': 'admin_data',
        'charset': 'utf8mb4'
    }


def get_db_engine():
    """创建 SQLAlchemy 数据库引擎（未加缓存，由调用方使用 st.cache_resource 装饰）"""
    url = (
        f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
        f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
        f"?charset={DB_CONFIG['charset']}"
    )
    return create_engine(url)


def calculate_nps(scores):
    """
    计算 NPS 值（-100 ~ 100）
    scores 可以是 list 或 pandas Series
    """
    import pandas as pd
    if isinstance(scores, list):
        scores = pd.Series(scores)
    promoters = (scores >= 9).sum()
    detractors = (scores <= 6).sum()
    total = len(scores)
    if total == 0:
        return 0
    return (promoters - detractors) / total * 100


def classify_nps(score):
    """根据 0~10 分返回 NPS 分类：Promoter / Passive / Detractor"""
    if score >= 9:
        return 'Promoter'
    elif score >= 7:
        return 'Passive'
    else:
        return 'Detractor'


# 常用配色方案
COLORS = {
    'primary': '#1f77b4',
    'success': '#2ca02c',
    'warning': '#ff7f0e',
    'danger': '#d62728',
    'info': '#17becf'
}