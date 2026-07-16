"""
ab_test_analysis.py
功能：分析 IT 服务智能分派 AB 实验结果
比较对照组(A)与实验组(B)在响应时间、满意度上的差异，
使用独立样本 t 检验，计算效应量，输出可视化图表和业务结论。
"""

import pandas as pd
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine
import os

# ------------------------------ 配置 ------------------------------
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

# 图表输出到项目根目录/output/figures
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'output', 'figures')
os.makedirs(OUTPUT_DIR, exist_ok=True)

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
plt.rcParams['axes.unicode_minus'] = False

# ------------------------------ 数据库连接 ------------------------------
engine = create_engine(
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
    f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
)

# ------------------------------ 读取实验数据 ------------------------------
print("📥 读取 AB 实验数据（IT 服务工单）...")
query = """
SELECT 
    employee_id,
    experiment_group,
    TIMESTAMPDIFF(MINUTE, create_time, response_time) AS response_min,
    TIMESTAMPDIFF(MINUTE, create_time, solve_time) AS solve_min,
    satisfaction
FROM ods_service_order
WHERE service_type = 'IT'
  AND experiment_group IN ('A', 'B')
  AND response_time IS NOT NULL
  AND create_time IS NOT NULL
"""
df = pd.read_sql(query, engine)
print(f"共读取 {len(df)} 条工单记录")

# 清洗满意度缺失行
df_sat = df.dropna(subset=['satisfaction'])

# ------------------------------ 描述统计 ------------------------------
print("\n===== 分组描述统计 =====")
desc = df.groupby('experiment_group').agg(
    样本量=('response_min', 'count'),
    平均响应时间_分钟=('response_min', 'mean'),
    响应时间标准差=('response_min', 'std'),
    平均解决时间_分钟=('solve_min', 'mean'),
    解决时间标准差=('solve_min', 'std')
).round(2)
print(desc)

sat_desc = df_sat.groupby('experiment_group').agg(
    满意度样本量=('satisfaction', 'count'),
    平均满意度=('satisfaction', 'mean'),
    满意度标准差=('satisfaction', 'std')
).round(2)
print(sat_desc)

# ------------------------------ 可视化 ------------------------------
fig, axes = plt.subplots(1, 3, figsize=(16, 5))

# 响应时间箱线图
sns.boxplot(x='experiment_group', y='response_min', data=df, ax=axes[0],
            hue='experiment_group', palette='Set2', legend=False)
axes[0].set_title('响应时间对比 (分钟)')
axes[0].set_xlabel('实验组别')
axes[0].set_ylabel('响应时间（分钟）')
axes[0].set_ylim(bottom=0)   # 强制 Y 轴从 0 开始

# 解决时间箱线图
sns.boxplot(x='experiment_group', y='solve_min', data=df, ax=axes[1],
            hue='experiment_group', palette='Set2', legend=False)
axes[1].set_title('解决时间对比 (分钟)')
axes[1].set_xlabel('实验组别')
axes[1].set_ylabel('解决时间（分钟）')
axes[1].set_ylim(bottom=0)

# 满意度箱线图
sns.boxplot(x='experiment_group', y='satisfaction', data=df_sat, ax=axes[2],
            hue='experiment_group', palette='Set2', legend=False)
axes[2].set_title('满意度对比 (1-5)')
axes[2].set_xlabel('实验组别')
axes[2].set_ylabel('满意度评分')

plt.tight_layout()
box_path = os.path.join(OUTPUT_DIR, 'ab_test_boxplot.png')
plt.savefig(box_path, dpi=150)
print(f"📈 箱线图已保存至 {box_path}")
plt.close()

# 响应时间分布直方图
fig, ax = plt.subplots(figsize=(10, 5))
for grp, color in zip(['A', 'B'], ['red', 'blue']):
    subset = df[df['experiment_group'] == grp]['response_min']
    ax.hist(subset, bins=50, alpha=0.5, label=f'组 {grp}', color=color, density=True)
ax.set_title('响应时间分布对比')
ax.set_xlabel('响应时间（分钟）')
ax.set_ylabel('概率密度')
ax.legend()
plt.tight_layout()
hist_path = os.path.join(OUTPUT_DIR, 'ab_test_histogram.png')
plt.savefig(hist_path, dpi=150)
print(f"📈 分布直方图已保存至 {hist_path}")
plt.close()

# ------------------------------ 统计检验 ------------------------------
print("\n===== 独立样本 t 检验 =====")

# 响应时间
group_a_resp = df[df['experiment_group'] == 'A']['response_min']
group_b_resp = df[df['experiment_group'] == 'B']['response_min']
t_resp, p_resp = stats.ttest_ind(group_a_resp, group_b_resp)
print(f"响应时间 t 检验：t = {t_resp:.3f}, p = {p_resp:.5f}")
if p_resp < 0.05:
    print("  → 结果显著，实验组响应时间显著低于对照组")
else:
    print("  → 结果不显著")

mean_a, mean_b = group_a_resp.mean(), group_b_resp.mean()
std_pooled = np.sqrt((group_a_resp.std()**2 + group_b_resp.std()**2) / 2)
cohen_d_resp = (mean_b - mean_a) / std_pooled
print(f"  Cohen's d (响应时间) = {cohen_d_resp:.3f}")

# 满意度
group_a_sat = df_sat[df_sat['experiment_group'] == 'A']['satisfaction']
group_b_sat = df_sat[df_sat['experiment_group'] == 'B']['satisfaction']
t_sat, p_sat = stats.ttest_ind(group_a_sat, group_b_sat)
print(f"\n满意度 t 检验：t = {t_sat:.3f}, p = {p_sat:.5f}")
if p_sat < 0.05:
    print("  → 结果显著，实验组满意度显著高于对照组")
else:
    print("  → 结果不显著")

mean_sat_a, mean_sat_b = group_a_sat.mean(), group_b_sat.mean()
std_pooled_sat = np.sqrt((group_a_sat.std()**2 + group_b_sat.std()**2) / 2)
cohen_d_sat = (mean_sat_b - mean_sat_a) / std_pooled_sat
print(f"  Cohen's d (满意度) = {cohen_d_sat:.3f}")

# ------------------------------ 业务结论 ------------------------------
print("\n===== 业务结论 =====")
print(f"• 对照组 A（人工分派）平均响应时间：{mean_a:.1f} 分钟")
print(f"• 实验组 B（智能分派）平均响应时间：{mean_b:.1f} 分钟")
print(f"• 响应时间降低幅度：{(1 - mean_b/mean_a)*100:.1f}%")
print(f"• 满意度提升：{mean_sat_b - mean_sat_a:.2f} 分")
print(f"• 统计显著性：响应时间 p={p_resp:.4f}，满意度 p={p_sat:.4f}")
print("\n建议：若指标均显著，可将智能分派系统全量上线，并扩展至其他服务类型。")

print("\n✅ AB 实验分析完成。")