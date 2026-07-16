"""
anomaly_detection.py
功能：基于每日运营指标（NPS、会议利用率、工单量）进行异常检测
方法：3σ（滚动窗口） + Isolation Forest（多维联合检测）
输入：ads_daily_kpi 表（或从数据库动态计算）
输出：异常事件写入 ads_event_monitor 表，异常点可视化图表
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine
import os, sys
from datetime import datetime
from sqlalchemy import create_engine, text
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

# 存到 项目根目录/output/figures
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

# ------------------------------ 读取数据 ------------------------------
print("📥 读取每日 KPI 数据...")
# 尝试从 ads_daily_kpi 读取，若表为空则从 DWD 层动态计算（此处简化，直接读取 ads 表）
try:
    df = pd.read_sql(
        "SELECT dt, nps, meeting_utilization, seat_utilization, ticket_completion_rate, avg_response_min, avg_solve_min, event_count, health_index FROM ads_daily_kpi ORDER BY dt",
        engine)
    if df.empty:
        raise ValueError("ads_daily_kpi 表为空，请先运行 ETL 填充数据。")
except Exception as e:
    print(f"⚠️ 无法读取 ads_daily_kpi，错误: {e}")
    print("尝试从 DWD 层动态聚合每日指标...")
    # 简单聚合示例（实际可根据项目调整）
    df = pd.read_sql("""
                     SELECT
                         DATE (d.date) AS dt, AVG (f.score) AS nps, AVG (r.occupancy_rate)/100 AS meeting_utilization, AVG (r2.occupancy_rate)/100 AS seat_utilization, COUNT (DISTINCT s.ticket_id) AS ticket_count
                     FROM (SELECT DISTINCT date FROM dwd_employee_daily) d
                         LEFT JOIN ods_feedback f
                     ON f.date = d.date
                         LEFT JOIN (SELECT usage_date, occupancy_rate FROM dwd_resource_detail WHERE type ='会议室') r ON r.usage_date = d.date
                         LEFT JOIN (SELECT usage_date, occupancy_rate FROM dwd_resource_detail WHERE type ='工位') r2 ON r2.usage_date = d.date
                         LEFT JOIN dwd_service_detail s ON DATE (s.create_time) = d.date
                     GROUP BY d.date
                     ORDER BY d.date
                     """, engine)
    df['nps'] = df['nps'].fillna(0)
    df['meeting_utilization'] = df['meeting_utilization'].fillna(0)
    df['seat_utilization'] = df['seat_utilization'].fillna(0)

df.set_index('dt', inplace=True)
print(f"共 {len(df)} 天的数据")


# ------------------------------ 1. 3σ 方法检测单指标异常 ------------------------------
def detect_anomalies_3sigma(series, window=7):
    """基于滚动窗口的 3σ 异常检测，返回异常标记布尔序列"""
    rolling_mean = series.rolling(window, min_periods=1).mean()
    rolling_std = series.rolling(window, min_periods=1).std().replace(0, np.nan)  # 避免除零
    upper = rolling_mean + 3 * rolling_std
    lower = rolling_mean - 3 * rolling_std
    anomalies = (series > upper) | (series < lower)
    return anomalies, upper, lower


# 对 NPS 进行 3σ 检测
anom_nps, up_nps, low_nps = detect_anomalies_3sigma(df['nps'])

# 可视化
fig, axes = plt.subplots(3, 1, figsize=(14, 12), sharex=True)

# NPS 异常
axes[0].plot(df.index, df['nps'], label='NPS', color='blue')
axes[0].plot(df.index, up_nps, 'r--', label='Upper 3σ')
axes[0].plot(df.index, low_nps, 'r--', label='Lower 3σ')
axes[0].scatter(df.index[anom_nps], df['nps'][anom_nps], color='red', s=40, label='异常点')
axes[0].set_title('NPS 3σ 异常检测')
axes[0].legend()

# 会议利用率
anom_meet, up_meet, low_meet = detect_anomalies_3sigma(df['meeting_utilization'])
axes[1].plot(df.index, df['meeting_utilization'], label='会议利用率', color='green')
axes[1].plot(df.index, up_meet, 'r--', label='Upper 3σ')
axes[1].plot(df.index, low_meet, 'r--', label='Lower 3σ')
axes[1].scatter(df.index[anom_meet], df['meeting_utilization'][anom_meet], color='red', s=40)
axes[1].set_title('会议利用率 3σ 异常检测')
axes[1].legend()

# 工单量（若存在 ticket_count 列，否则用 avg_response_min）
if 'ticket_count' in df.columns:
    anom_ticket, up_ticket, low_ticket = detect_anomalies_3sigma(df['ticket_count'])
    axes[2].plot(df.index, df['ticket_count'], label='工单量', color='orange')
    axes[2].plot(df.index, up_ticket, 'r--')
    axes[2].plot(df.index, low_ticket, 'r--')
    axes[2].scatter(df.index[anom_ticket], df['ticket_count'][anom_ticket], color='red', s=40)
    axes[2].set_title('工单量 3σ 异常检测')
else:
    anom_resp, up_resp, low_resp = detect_anomalies_3sigma(df['avg_response_min'])
    axes[2].plot(df.index, df['avg_response_min'], label='平均响应时间(分钟)', color='purple')
    axes[2].plot(df.index, up_resp, 'r--')
    axes[2].plot(df.index, low_resp, 'r--')
    axes[2].scatter(df.index[anom_resp], df['avg_response_min'][anom_resp], color='red', s=40)
    axes[2].set_title('平均响应时间 3σ 异常检测')
axes[2].legend()

plt.tight_layout()
sigma_plot_path = os.path.join(OUTPUT_DIR, 'anomaly_3sigma.png')
plt.savefig(sigma_plot_path, dpi=150)
print(f"📈 3σ 异常检测图已保存至 {sigma_plot_path}")
plt.close()

# ------------------------------ 2. Isolation Forest 多指标联合检测 ------------------------------
features = ['nps', 'meeting_utilization', 'avg_response_min'] if 'avg_response_min' in df.columns else ['nps',
                                                                                                        'meeting_utilization',
                                                                                                        'seat_utilization']
X = df[features].dropna()

iso_forest = IsolationForest(n_estimators=100, contamination=0.05, random_state=42)
preds = iso_forest.fit_predict(X)  # 1 正常，-1 异常
df['if_anomaly'] = pd.Series(preds, index=X.index)
df['if_anomaly'] = df['if_anomaly'].fillna(1)  # 缺失值视为正常

# 可视化 Isolation Forest 结果（散点图，两个维度）
fig, ax = plt.subplots(figsize=(10, 6))
normal = df[df['if_anomaly'] == 1]
anomalies = df[df['if_anomaly'] == -1]
ax.scatter(normal.index, normal['nps'], c='blue', label='正常', alpha=0.6)
ax.scatter(anomalies.index, anomalies['nps'], c='red', label='异常', s=80, alpha=0.8)
ax.set_title('Isolation Forest 多维异常检测 (NPS 视角)')
ax.legend()
plt.xticks(rotation=45)
plt.tight_layout()
if_plot_path = os.path.join(OUTPUT_DIR, 'anomaly_isolation_forest.png')
plt.savefig(if_plot_path, dpi=150)
print(f"📈 Isolation Forest 异常图已保存至 {if_plot_path}")
plt.close()

# ------------------------------ 3. 写入异常事件表 ------------------------------
# 合并所有异常日期（3σ 或 Isolation Forest）
anomaly_dates = set()

# NPS 3σ 异常
anomaly_dates.update(df.index[anom_nps].tolist())
# 会议利用率 3σ 异常
if 'meeting_utilization' in df.columns:
    anomaly_dates.update(df.index[anom_meet].tolist())
# 工单量异常（如果有）
if 'ticket_count' in df.columns and 'anom_ticket' in locals():
    anomaly_dates.update(df.index[anom_ticket].tolist())
# Isolation Forest 异常
anomaly_dates.update(df.index[df['if_anomaly'] == -1].tolist())

# 准备插入数据
event_records = []
for dt in sorted(anomaly_dates):
    row = df.loc[dt]
    # 确定异常类型
    reasons = []
    if dt in df.index[anom_nps]:
        reasons.append('NPS骤降' if row['nps'] < low_nps.loc[dt] else 'NPS异常升高')
    if 'anom_meet' in locals() and dt in df.index[anom_meet]:
        reasons.append('会议室利用率异常')
    if 'anom_ticket' in locals() and dt in df.index[anom_ticket]:
        reasons.append('工单量激增')
    if row.get('if_anomaly') == -1:
        reasons.append('多维指标联合异常')

    description = '；'.join(reasons) if reasons else '综合异常'

    event_records.append({
        'event_type': ','.join(reasons) if reasons else '未知',
        'event_date': dt,
        'metric_value': row['nps'],  # 主要展示 NPS
        'threshold': up_nps.loc[dt] if dt in up_nps.index else 0,
        'severity': '高' if row['if_anomaly'] == -1 or len(reasons) >= 2 else '中',
        'description': f"{dt.strftime('%Y-%m-%d')} {description}"
    })

# 写入 ads_event_monitor（先清空后插入）
with engine.connect() as conn:
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS ads_event_monitor (
            event_id INT AUTO_INCREMENT PRIMARY KEY,
            event_type VARCHAR(30),
            event_date DATE,
            metric_value DECIMAL(10,2),
            threshold DECIMAL(10,2),
            severity ENUM('高','中','低'),
            description VARCHAR(200),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    """))
    conn.commit()
    if event_records:
        event_df = pd.DataFrame(event_records)
        event_df.to_sql('ads_event_monitor', engine, if_exists='append', index=False)
        print(f"✅ 已写入 {len(event_records)} 条异常事件至 ads_event_monitor 表。")
    else:
        print("✅ 无异常事件产生。")

print("\n异常检测分析完成。")