"""
2_服务运营分析.py
功能：展示服务运营核心指标 —— 工单漏斗、SLA 达成率、响应/解决时间趋势
数据源：dwd_service_detail, ads_daily_kpi
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine
import sys, os

# 路径处理，确保可以导入 config
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
try:
    from config import DB_CONFIG
except ImportError:
    st.error("未找到 config.py，请检查项目配置。")
    st.stop()

# ------------------------------ 页面配置 ------------------------------
st.set_page_config(page_title="服务运营分析", page_icon="⚙️", layout="wide")
st.title("⚙️ 服务运营分析")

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
def load_funnel_data():
    """工单漏斗：按日统计创建→响应→解决→评价的数量"""
    try:
        df = pd.read_sql("""
            SELECT 
                DATE(create_time) AS dt,
                COUNT(*) AS created,
                SUM(CASE WHEN response_time IS NOT NULL THEN 1 ELSE 0 END) AS responded,
                SUM(CASE WHEN solve_time IS NOT NULL THEN 1 ELSE 0 END) AS solved,
                SUM(CASE WHEN satisfaction IS NOT NULL THEN 1 ELSE 0 END) AS evaluated
            FROM dwd_service_detail
            GROUP BY dt
            ORDER BY dt
        """, engine)
        return df
    except Exception as e:
        st.warning(f"读取漏斗数据失败: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=300)
def load_sla_data():
    """SLA 达成率：各服务类型的超时率"""
    try:
        df = pd.read_sql("""
            SELECT 
                service_type,
                COUNT(*) AS total,
                SUM(is_overtime) AS overtime_count,
                ROUND(SUM(is_overtime)/COUNT(*)*100, 2) AS overtime_rate
            FROM dwd_service_detail
            GROUP BY service_type
            ORDER BY overtime_rate DESC
        """, engine)
        return df
    except Exception as e:
        st.warning(f"读取 SLA 数据失败: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=300)
def load_response_trend():
    """响应/解决时间趋势（按日）"""
    try:
        df = pd.read_sql("""
            SELECT 
                DATE(create_time) AS dt,
                AVG(response_minutes) AS avg_response_min,
                AVG(solve_minutes) AS avg_solve_min
            FROM dwd_service_detail
            WHERE response_minutes IS NOT NULL
            GROUP BY dt
            ORDER BY dt
        """, engine)
        return df
    except Exception as e:
        st.warning(f"读取趋势数据失败: {e}")
        return pd.DataFrame()

# 加载数据
df_funnel = load_funnel_data()
df_sla = load_sla_data()
df_trend = load_response_trend()

# ------------------------------ 1. 工单漏斗 ------------------------------
st.subheader("📊 工单漏斗分析")
if not df_funnel.empty:
    # 选择最近30天或总体，这里显示总体聚合漏斗
    total_created = df_funnel['created'].sum()
    total_responded = df_funnel['responded'].sum()
    total_solved = df_funnel['solved'].sum()
    total_evaluated = df_funnel['evaluated'].sum()

    # 构建漏斗图数据
    stages = ['提交工单', '已响应', '已解决', '已评价']
    values = [total_created, total_responded, total_solved, total_evaluated]
    # 计算转化率（相对于上一阶段）
    rates = [100]
    for i in range(1, len(values)):
        if values[i-1] > 0:
            rates.append(round(values[i]/values[i-1]*100, 1))
        else:
            rates.append(0)

    fig_funnel = go.Figure()
    fig_funnel.add_trace(go.Funnel(
        y=stages,
        x=values,
        textinfo="value+percent previous",
        marker=dict(color=["#636efa", "#00cc96", "#ab63fa", "#ffa15a"]),
        connector=dict(line=dict(color="royalblue", width=2))
    ))
    fig_funnel.update_layout(title_text="整体工单转化漏斗", height=400)
    st.plotly_chart(fig_funnel, use_container_width=True)

    # 展示各阶段转化率表格
    st.caption("各阶段转化率 (相对于上一阶段)")
    rate_df = pd.DataFrame({
        '阶段': stages,
        '数量': values,
        '转化率(%)': rates
    })
    st.dataframe(rate_df, use_container_width=True)

else:
    st.info("暂无工单数据，请检查 dwd_service_detail 表。")

st.divider()

# ------------------------------ 2. SLA 达成率 ------------------------------
st.subheader("📋 各服务类型 SLA 达成率 (超时率)")
if not df_sla.empty:
    # 显示为横向柱状图，用颜色表示高低
    fig_sla = px.bar(df_sla, x='overtime_rate', y='service_type', orientation='h',
                     color='overtime_rate', color_continuous_scale='Reds',
                     text=df_sla['overtime_rate'].apply(lambda x: f'{x:.1f}%'),
                     title='各服务类型超时率')
    fig_sla.update_layout(xaxis_title="超时率 (%)", yaxis_title="")
    st.plotly_chart(fig_sla, use_container_width=True)
else:
    st.info("暂无 SLA 数据。")

st.divider()

# ------------------------------ 3. 响应与解决时间趋势 ------------------------------
st.subheader("⏱️ 平均响应时间与解决时间趋势")
if not df_trend.empty:
    # 允许用户选择时间范围
    min_date = df_trend['dt'].min()
    max_date = df_trend['dt'].max()
    if min_date != max_date:
        date_range = st.date_input("选择日期范围", [min_date, max_date], min_value=min_date, max_value=max_date)
        if len(date_range) == 2:
            start, end = date_range[0], date_range[1]
            # df_trend['dt'] 已经是 date 类型，直接比较即可
            mask = (df_trend['dt'] >= start) & (df_trend['dt'] <= end)
            df_plot = df_trend[mask]          # ← 缩进必须和上一行对齐
        else:
            df_plot = df_trend
    else:
        df_plot = df_trend
    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(x=df_plot['dt'], y=df_plot['avg_response_min'],
                                   mode='lines', name='平均响应时间(分钟)',
                                   line=dict(color='#ff7f0e')))
    fig_trend.add_trace(go.Scatter(x=df_plot['dt'], y=df_plot['avg_solve_min'],
                                   mode='lines', name='平均解决时间(分钟)',
                                   line=dict(color='#d62728')))
    fig_trend.update_layout(hovermode='x unified', xaxis_tickangle=-45,
                            title='每日工单响应/解决时间变化')
    st.plotly_chart(fig_trend, use_container_width=True)

    # 显示近7天平均数值
    st.caption("近7天平均指标")
    recent7 = df_trend.tail(7)
    if not recent7.empty:
        avg_resp = recent7['avg_response_min'].mean()
        avg_solve = recent7['avg_solve_min'].mean()
        col1, col2 = st.columns(2)
        col1.metric("平均响应时间(分钟)", f"{avg_resp:.1f}")
        col2.metric("平均解决时间(分钟)", f"{avg_solve:.1f}")
else:
    st.info("暂无趋势数据。")