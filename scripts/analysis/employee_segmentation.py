"""
employee_segmentation.py (优化版)
功能：基于员工体验宽表，使用 KMeans 聚类识别员工分群（高体验 / 潜在流失 / 低活跃）
输入：ads_employee_growth_detail 表
输出：ads_employee_segment 表，PCA 散点图
"""

import os
import sys
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
import matplotlib
matplotlib.use('Agg')                     # 非交互后端，避免命令行报错
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine, text

# ------------------------------ 路径与配置 ------------------------------
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(CURRENT_DIR)          # scripts/
sys.path.insert(0, PARENT_DIR)

try:
    from config import DB_CONFIG
except ImportError:
    print("未找到 config.py，使用默认数据库配置（请按需修改）")
    DB_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': 'pass_word',
        'database': 'admin_data',
        'charset': 'utf8mb4'
    }

OUTPUT_DIR = os.path.join(PARENT_DIR, 'output', 'figures')
os.makedirs(OUTPUT_DIR, exist_ok=True)

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
plt.rcParams['axes.unicode_minus'] = False

# ------------------------------ 数据库连接 ------------------------------
engine = create_engine(
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
    f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
)

# ------------------------------ 读取数据 ------------------------------
print("📥 读取员工体验宽表...")
df = pd.read_sql("SELECT * FROM ads_employee_growth_detail", engine)
print(f"共 {len(df)} 名员工")

# ------------------------------ 特征选择与预处理 ------------------------------
features = ['activity_score', 'service_count', 'avg_response_h', 'avg_solve_h', 'avg_satisfaction']
X = df[features].copy()

# 处理缺失值（避免 inplace 警告）
for col in features:
    if X[col].isnull().any():
        median_val = X[col].median()
        X[col] = X[col].fillna(median_val)
        print(f"  列 {col} 存在缺失值，已用中位数 {median_val:.2f} 填充")

# 标准化
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# ------------------------------ KMeans 聚类 ------------------------------
kmeans = KMeans(n_clusters=3, random_state=42, n_init=10)
df['cluster'] = kmeans.fit_predict(X_scaled)

# ------------------------------ 聚类结果分析 ------------------------------
cluster_profile = df.groupby('cluster')[features].mean()
print("\n各聚类中心特征均值：")
print(cluster_profile)

# 根据簇中心的相对高低自动分配标签
cluster_labels = {}
sat = cluster_profile['avg_satisfaction']
resp = cluster_profile['avg_response_h']
act = cluster_profile['activity_score']

# 高体验：满意度最高 且 响应时间最低（优先考虑满意度）
best_sat_idx = sat.idxmax()
best_resp_idx = resp.idxmin()
if best_sat_idx == best_resp_idx:
    high_idx = best_sat_idx
else:
    # 选择满意度最高的簇作为高体验
    high_idx = best_sat_idx

# 潜在流失：满意度最低 或 响应时间最高（优先考虑满意度最低）
worst_sat_idx = sat.idxmin()
worst_resp_idx = resp.idxmax()
if worst_sat_idx == worst_resp_idx:
    churn_idx = worst_sat_idx
else:
    churn_idx = worst_sat_idx

# 剩余簇为低活跃
other_idx = list(set(cluster_profile.index) - {high_idx, churn_idx})[0]

cluster_labels[high_idx] = '高体验员工'
cluster_labels[churn_idx] = '潜在流失员工'
cluster_labels[other_idx] = '低活跃员工'

df['segment'] = df['cluster'].map(cluster_labels)
print("\n各分群人数：")
print(df['segment'].value_counts())

# ------------------------------ PCA 降维可视化 ------------------------------
pca = PCA(n_components=2)
X_pca = pca.fit_transform(X_scaled)
df['pca1'] = X_pca[:, 0]
df['pca2'] = X_pca[:, 1]

plt.figure(figsize=(10, 6))
sns.scatterplot(data=df, x='pca1', y='pca2', hue='segment', palette='Set1', s=60, alpha=0.8)
plt.title('员工体验画像聚类 (KMeans + PCA)')
plt.xlabel('主成分1')
plt.ylabel('主成分2')
plt.legend(title='分群')
plt.tight_layout()
plot_path = os.path.join(OUTPUT_DIR, 'employee_segmentation.png')
plt.savefig(plot_path, dpi=150)
print(f"📈 聚类散点图已保存至 {plot_path}")
plt.close()

# ------------------------------ 结果写入数据库 ------------------------------
with engine.connect() as conn:
    # 建表（如果不存在）
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS ads_employee_segment (
            employee_id INT PRIMARY KEY,
            segment VARCHAR(20)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """))
    conn.commit()

    # 清空旧数据
    conn.execute(text("TRUNCATE TABLE ads_employee_segment;"))
    conn.commit()

# 写入新数据（to_sql 直接使用 engine）
df[['employee_id', 'segment']].to_sql(
    'ads_employee_segment', engine, if_exists='append', index=False
)
print("✅ 分群结果已写入 ads_employee_segment 表")
print("\n员工分群分析完成。")