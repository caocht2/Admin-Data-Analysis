"""
5_AB实验.py
功能：展示 IT 服务智能分派 AB 实验的结果
包括分组对比、统计检验、效应量及业务建议
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
from sqlalchemy import create_engine
import sys, os

# 路径处理
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
try:
    from config import DB_CONFIG
except ImportError:
    st.error("未找到 config.py，请检查项目配置。")
    st.stop()

# ------------------------------ 页面配置 ------------------------------
st.set_page_config(page_title="AB 实验", page_icon="🧪", layout="wide")
st.title("🧪 IT 服务智能分派 AB 实验")

st.markdown("""
**实验背景**：为验证智能分派系统对 IT 工单响应效率的提升，将 2000 名员工随机分为两组：
- **对照组 A (1000人)**：维持人工分派
- **实验组 B (1000人)**：使用算法自动分派  
**实验周期**：最近 6 个月内
""")

# ------------------------------ 数据库连接 ------------------------------
@st.cache_resource
def get_engine():
    url = f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@" \
          f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?" \
          f"charset={DB_CONFIG['charset']}"
    return create_engine(url)

engine = get_engine()

# ------------------------------ 数据加载 ------------------------------
@st.cache_data(ttl=300)
def load_experiment_data():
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
    try:
        df = pd.read_sql(query, engine)
        return df
    except Exception as e:
        st.error(f"数据加载失败: {e}")
        return pd.DataFrame()

df = load_experiment_data()

if df.empty:
    st.warning("暂无实验数据，请先运行 generate_data_v3.py 并导入 ODS 层。")
    st.stop()

# 分离两组
df_a = df[df['experiment_group'] == 'A']
df_b = df[df['experiment_group'] == 'B']

# 仅用于满意度分析（去除缺失）
df_sat = df.dropna(subset=['satisfaction'])
df_sat_a = df_sat[df_sat['experiment_group'] == 'A']
df_sat_b = df_sat[df_sat['experiment_group'] == 'B']

# ------------------------------ 核心指标卡片 ------------------------------
st.subheader("核心指标对比")

col1, col2, col3 = st.columns(3)
col1.metric(
    "平均响应时间 (分钟)",
    f"{df_a['response_min'].mean():.1f}",
    delta=f"{df_b['response_min'].mean() - df_a['response_min'].mean():.1f}",
    delta_color="inverse"
)
col2.metric(
    "平均解决时间 (分钟)",
    f"{df_a['solve_min'].mean():.1f}",
    delta=f"{df_b['solve_min'].mean() - df_a['solve_min'].mean():.1f}",
    delta_color="inverse"
)
col3.metric(
    "平均满意度 (1-5)",
    f"{df_sat_a['satisfaction'].mean():.2f}",
    delta=f"{df_sat_b['satisfaction'].mean() - df_sat_a['satisfaction'].mean():.2f}"
)

st.divider()

# ------------------------------ 分组对比图表 ------------------------------
st.subheader("分布对比")
tab1, tab2, tab3 = st.tabs(["响应时间", "解决时间", "满意度"])

with tab1:
    fig = px.box(df, x='experiment_group', y='response_min', color='experiment_group',
                 title='响应时间分布 (分钟)')
    st.plotly_chart(fig, use_container_width=True)

with tab2:
    fig = px.box(df, x='experiment_group', y='solve_min', color='experiment_group',
                 title='解决时间分布 (分钟)')
    st.plotly_chart(fig, use_container_width=True)

with tab3:
    if not df_sat.empty:
        fig = px.box(df_sat, x='experiment_group', y='satisfaction', color='experiment_group',
                     title='满意度分布')
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("满意度数据不足，无法绘图")

# ------------------------------ 统计检验 ------------------------------
st.subheader("统计显著性检验")

# 响应时间 t 检验
t_resp, p_resp = stats.ttest_ind(df_a['response_min'], df_b['response_min'])
mean_a_resp = df_a['response_min'].mean()
mean_b_resp = df_b['response_min'].mean()
cohen_d_resp = (mean_b_resp - mean_a_resp) / np.sqrt((df_a['response_min'].std()**2 + df_b['response_min'].std()**2) / 2)

# 满意度 t 检验
if not df_sat_a.empty and not df_sat_b.empty:
    t_sat, p_sat = stats.ttest_ind(df_sat_a['satisfaction'], df_sat_b['satisfaction'])
    cohen_d_sat = (df_sat_b['satisfaction'].mean() - df_sat_a['satisfaction'].mean()) / \
                  np.sqrt((df_sat_a['satisfaction'].std()**2 + df_sat_b['satisfaction'].std()**2) / 2)
else:
    t_sat, p_sat, cohen_d_sat = np.nan, np.nan, np.nan

# 显示结果表
result_df = pd.DataFrame({
    "指标": ["响应时间", "满意度"],
    "对照组均值": [mean_a_resp, df_sat_a['satisfaction'].mean()],
    "实验组均值": [mean_b_resp, df_sat_b['satisfaction'].mean()],
    "提升比例": [f"{(1 - mean_b_resp/mean_a_resp)*100:.1f}%", f"{df_sat_b['satisfaction'].mean() - df_sat_a['satisfaction'].mean():.2f} 分"],
    "Cohen's d": [f"{cohen_d_resp:.3f}", f"{cohen_d_sat:.3f}"],
    "p值": [f"{p_resp:.4f}", f"{p_sat:.4f}"],
    "显著性": ["显著" if p_resp < 0.05 else "不显著", "显著" if p_sat < 0.05 else "不显著"]
})
st.table(result_df)

# ------------------------------ 业务结论与建议 ------------------------------
st.subheader("实验结论与建议")

if p_resp < 0.05 and cohen_d_resp < -0.2:
    conclusion = f"""
    ✅ **实验组响应时间显著降低**：智能分派将平均响应时间从 {mean_a_resp:.1f} 分钟降至 {mean_b_resp:.1f} 分钟，
    降幅 {(1 - mean_b_resp/mean_a_resp)*100:.1f}%（Cohen's d = {cohen_d_resp:.3f}，效果量中等/大）。
    """
elif p_resp < 0.05:
    conclusion = "✅ 响应时间差异显著，但效果量较小，需结合业务考量。"
else:
    conclusion = "⛔ 响应时间差异不显著，实验未达到预期效果。"

if not np.isnan(p_sat) and p_sat < 0.05:
    conclusion += f"\n✅ 满意度同样显著提升，平均提升 {df_sat_b['satisfaction'].mean() - df_sat_a['satisfaction'].mean():.2f} 分。"

conclusion += "\n\n**建议**：若关键指标均显著，可将智能分派系统全量推广至所有 IT 工单，并监控长期效果。"
st.markdown(conclusion)

# 可选：查看数据样本
with st.expander("查看原始数据样本"):
    st.dataframe(df.sample(min(100, len(df))), use_container_width=True)