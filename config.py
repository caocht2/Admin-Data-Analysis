"""
config.py
项目全局配置文件
包含数据库连接信息、路径常量等。
使用时请修改 DB_CONFIG 中的 password 为实际密码。
"""

# ==================== 数据库配置 ====================
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': 'pass_word',   # 请替换为实际密码
    'database': 'admin_data',
    'charset': 'utf8mb4'
}

# ==================== 路径配置 ====================
# 数据文件目录
DATA_DIR = 'scripts/data'
# SQL 脚本目录
SQL_DIR = 'sql'
# 输出目录
OUTPUT_DIR = 'scripts/output'
# 图表输出子目录
FIGURES_DIR = 'scripts/output/figures'

# ==================== 其他常量 ====================
# 数据生成随机种子，保证可复现性
RANDOM_SEED = 42
# 公司员工总数（用于部分指标计算）
TOTAL_EMPLOYEES = 5000
# 总工位数
TOTAL_SEATS = 2000
# 总会议室数
TOTAL_ROOMS = 80