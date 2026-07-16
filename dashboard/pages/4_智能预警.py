"""
4_智能预警.py（修复后）
功能：异常事件监控、最新事件日期、事件分类统计、实时预警列表
数据源：ads_event_monitor（自动适配列缺失）
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import create_engine
from datetime import date
import sys, os

# 路径处理
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
try:
    from config import DB_CONFIG
except ImportError:
    st.error("未找到 config.py，请检查项目配置。")
    st.stop()

# ------------------------------ 页面配置 ------------------------------
st.set_page_config(page_title="智能预警", page_icon="🚨", layout="wide")
st.title("🚨 智能预警中心")

# ------------------------------ 数据库连接 ------------------------------
@st.cache_resource
def get_engine():
    url = f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@" \
          f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?" \
          f"charset={DB_CONFIG['charset']}"
    return create_engine(url)

engine = get_engine()

# ------------------------------ 数据加载（增强版，自动补全缺失列） ------------------------------
@st.cache_data(ttl=300)
def load_events():
    """加载所有预警事件，自动处理缺失的列"""
    try:
        # 直接 SELECT * 避免指定不存在的列
        df = pd.read_sql("SELECT * FROM ads_event_monitor ORDER BY event_date DESC", engine)
        # 确保 event_date 转为日期类型
        if 'event_date' in df.columns:
            df['event_date'] = pd.to_datetime(df['event_date']).dt.date
        # 如果缺少 severity 列，则补充默认值
        if 'severity' not in df.columns:
            df['severity'] = '中'  # 默认中等严重度
        # 如果缺少 status 列，则补充默认值
        if 'status' not in df.columns:
            df['status'] = '未处理'  # 默认未处理
        return df
    except Exception as e:
        st.error(f"加载预警事件失败: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=300)
def load_event_stats():
    """加载事件类型统计"""
    try:
        df = pd.read_sql("""
            SELECT event_type, COUNT(*) as cnt 
            FROM ads_event_monitor 
            GROUP BY event_type 
            ORDER BY cnt DESC
        """, engine)
        return df
    except Exception as e:
        st.warning(f"无法加载事件统计: {e}")
        return pd.DataFrame()

# ------------------------------ 加载数据 ------------------------------
df_events = load_events()
df_stats = load_event_stats()

# ------------------------------ 指标卡片 ------------------------------
st.subheader("预警概览")
col1, col2, col3, col4 = st.columns(4)

# 卡片1：事件总数
total_events = len(df_events)
col1.metric("总预警事件", total_events)

# 卡片2：未处理事件数（现在一定存在 status 列）
unresolved = df_events[df_events['status'] == '未处理'].shape[0] if not df_events.empty else 0
col2.metric("未处理事件", unresolved, delta_color="inverse")

# 卡片3：高严重度事件数（severity 列已自动补全）
high_sev = df_events[df_events['severity'] == '高'].shape[0] if not df_events.empty else 0
col3.metric("高严重度事件", high_sev, delta_color="inverse")

# 卡片4：最新事件日期（修复类型错误 + 自动兼容）
if not df_events.empty and 'event_date' in df_events.columns:
    latest_date = df_events['event_date'].iloc[0]
    days_ago = (date.today() - latest_date).days
    col4.metric("最新事件距今", f"{days_ago}天", delta=str(latest_date), delta_color="off")
else:
    col4.metric("最新事件日期", "无")

# ------------------------------ 事件类型分布 ------------------------------
st.divider()
st.subheader("预警事件分类")
col_chart1, col_chart2 = st.columns(2)

with col_chart1:
    if not df_stats.empty:
        fig_bar = px.bar(df_stats, x='event_type', y='cnt',
                         color='cnt', color_continuous_scale='Reds',
                         title="事件类型分布")
        fig_bar.update_layout(xaxis_tickangle=-45)
        st.plotly_chart(fig_bar, width='stretch')
    else:
        st.info("暂无事件统计数据")

with col_chart2:
    if not df_events.empty and 'event_date' in df_events.columns:
        trend_df = df_events.groupby('event_date').size().reset_index(name='count')
        fig_line = px.line(trend_df, x='event_date', y='count',
                           markers=True, title="每日预警事件趋势")
        st.plotly_chart(fig_line, width='stretch')
    else:
        st.info("暂无事件趋势数据")

# ------------------------------ 事件详细列表 ------------------------------
st.divider()
st.subheader("最近预警事件列表")
if not df_events.empty:
    # 根据实际存在的列动态选择显示字段
    display_cols = []
    for col in ['event_date', 'event_type', 'description', 'severity', 'status']:
        if col in df_events.columns:
            display_cols.append(col)
    if display_cols:
        st.dataframe(
            df_events.head(20)[display_cols],
            width='stretch',
            hide_index=True
        )
    else:
        st.dataframe(df_events.head(20), width='stretch', hide_index=True)
else:
    st.info("当前没有任何预警事件，系统运行良好。")

# ------------------------------ 刷新按钮 ------------------------------
st.sidebar.button("🔄 刷新数据", on_click=st.cache_data.clear)