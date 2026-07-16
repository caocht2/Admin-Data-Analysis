"""
satisfaction_regression.py
功能：分析影响 NPS 的关键因素（相关分析 + 多元线性回归）
输入：ads_employee_growth_detail 表
输出：相关性热力图、回归模型摘要、影响权重系数图
"""

import pandas as pd
import numpy as np
import statsmodels.api as sm
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine
import os, sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(CURRENT_DIR)        # scripts/
sys.path.insert(0, PARENT_DIR)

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

# ✅ 修改点：图表保存到项目根目录/output/figures
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'output', 'figures')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
plt.rcParams['axes.unicode_minus'] = False

# ------------------------------ 数据库连接 ------------------------------
engine = create_engine(
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
    f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
)

# ------------------------------ 数据准备 ------------------------------
print("📥 读取员工体验宽表...")
df = pd.read_sql("SELECT * FROM ads_employee_growth_detail", engine)

# 构造回归用数据：将 nps_level 转换为数值
def nps_to_numeric(level):
    if level == 'Promoter':
        return 10
    elif level == 'Passive':
        return 7
    else:
        return 3

df['nps_numeric'] = df['nps_level'].apply(nps_to_numeric)

# 选择自变量和因变量
features = ['activity_score', 'service_count', 'avg_response_h', 'avg_solve_h', 'avg_satisfaction']
target = 'nps_numeric'

# 确保所有列都是数值类型，无法转换的变为 NaN，再丢弃
df_model = df[features + [target]].copy()
for col in df_model.columns:
    df_model[col] = pd.to_numeric(df_model[col], errors='coerce')
df_model = df_model.dropna()
print(f"用于回归的样本数：{len(df_model)}")

# ------------------------------ 1. 相关性分析 ------------------------------
corr_matrix = df_model.corr()

plt.figure(figsize=(8, 6))
sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0,
            linewidths=0.5, fmt='.2f', square=True)
plt.title('特征相关性热力图')
plt.tight_layout()
corr_path = os.path.join(OUTPUT_DIR, 'correlation_heatmap.png')
plt.savefig(corr_path, dpi=150)
print(f"📈 相关性热力图已保存至 {corr_path}")
plt.close()

# 提取与 NPS 的相关性
nps_corr = corr_matrix[target].drop(target).sort_values(ascending=False)
print("\n各因素与 NPS 的相关性：")
print(nps_corr)

# ------------------------------ 2. 多元线性回归 ------------------------------
X = df_model[features]
y = df_model[target]
X_sm = sm.add_constant(X)

model = sm.OLS(y, X_sm).fit()
print("\n" + "="*50)
print("多元线性回归结果 (OLS)")
print("="*50)
print(model.summary())

# 提取系数
coeff_df = pd.DataFrame({
    '变量': ['截距'] + features,
    '系数': model.params.values,
    'P值': model.pvalues.values
}).sort_values('系数', ascending=False)

print("\n各变量影响权重（回归系数）：")
print(coeff_df.to_string(index=False))

# 可视化系数（去除截距）
coeff_no_intercept = coeff_df[coeff_df['变量'] != '截距'].copy()
coeff_no_intercept['abs_coef'] = coeff_no_intercept['系数'].abs()
coeff_no_intercept = coeff_no_intercept.sort_values('abs_coef', ascending=True)

plt.figure(figsize=(10, 5))
colors = ['red' if c < 0 else 'green' for c in coeff_no_intercept['系数']]
plt.barh(coeff_no_intercept['变量'], coeff_no_intercept['系数'], color=colors, alpha=0.7)
plt.axvline(0, color='black', linewidth=0.8)
plt.xlabel('回归系数')
plt.title('各因素对 NPS 的影响权重')
plt.tight_layout()
coeff_path = os.path.join(OUTPUT_DIR, 'regression_coefficients.png')
plt.savefig(coeff_path, dpi=150)
print(f"📈 回归系数图已保存至 {coeff_path}")
plt.close()

# ------------------------------ 3. 业务解读 ------------------------------
print("\n" + "="*50)
print("业务解读：")
for _, row in coeff_no_intercept.iterrows():
    var = row['变量']
    coef = row['系数']
    pval = row['P值']
    sig = "显著" if pval < 0.05 else "不显著"
    direction = "提高" if coef > 0 else "降低"
    if var == 'avg_response_h':
        print(f"• 响应时间每增加1小时，NPS {direction} {abs(coef):.2f} 分 ({sig})")
    elif var == 'avg_solve_h':
        print(f"• 解决时间每增加1小时，NPS {direction} {abs(coef):.2f} 分 ({sig})")
    elif var == 'service_count':
        print(f"• 服务次数每增加1次，NPS {direction} {abs(coef):.2f} 分 ({sig})")
    elif var == 'activity_score':
        print(f"• 活跃度每增加0.1，NPS {direction} {abs(coef):.2f} 分 ({sig})")
    elif var == 'avg_satisfaction':
        print(f"• 满意度每增加1分，NPS {direction} {abs(coef):.2f} 分 ({sig})")

print("\n✅ 满意度影响因素分析完成。")