"""
3_资源效率分析.py
功能：展示会议室利用率热力图、工位占用率趋势、资源使用明细
数据源：dwd_resource_detail, ods_resource_usage
"""

import streamlit as st
import pandas as pd
import numpy as np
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
st.set_page_config(page_title="资源效率分析", page_icon="🏢", layout="wide")
st.title("🏢 资源效率分析")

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
def load_meeting_utilization():
    """加载会议室利用率数据（按日期和资源）"""
    try:
        df = pd.read_sql("""
            SELECT 
                resource_id,
                usage_date,
                occupancy_rate
            FROM dwd_resource_detail
            WHERE type = '会议室'
        """, engine)
        return df
    except Exception as e:
        st.warning(f"读取会议室数据失败: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=300)
def load_seat_utilization():
    """加载工位利用率数据（按日期）"""
    try:
        df = pd.read_sql("""
            SELECT 
                usage_date,
                AVG(occupancy_rate) AS avg_occupancy
            FROM dwd_resource_detail
            WHERE type = '工位'
            GROUP BY usage_date
            ORDER BY usage_date
        """, engine)
        return df
    except Exception as e:
        st.warning(f"读取工位数据失败: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=300)
def load_room_list():
    """获取所有会议室ID，以便选择"""
    try:
        df = pd.read_sql("SELECT DISTINCT resource_id FROM dwd_resource_detail WHERE type='会议室'", engine)
        return sorted(df['resource_id'].tolist())
    except:
        return []

# 加载数据
df_meeting = load_meeting_utilization()
df_seat = load_seat_utilization()
room_list = load_room_list()

# ------------------------------ 1. 会议室利用率热力图 ------------------------------
st.subheader("🔥 会议室利用率热力图")
if not df_meeting.empty and room_list:
    # 用户选择会议室范围
    selected_rooms = st.multiselect("选择会议室 (可多选，留空显示全部)", room_list, default=room_list[:5])
    if not selected_rooms:
        st.info("请选择至少一个会议室")
    else:
        # 筛选数据，并添加“星期几”和“日期”维度
        df_filtered = df_meeting[df_meeting['resource_id'].isin(selected_rooms)].copy()
        df_filtered['usage_date'] = pd.to_datetime(df_filtered['usage_date'])
        df_filtered['weekday'] = df_filtered['usage_date'].dt.day_name()
        # 确保星期顺序
        weekday_order = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
        df_filtered['weekday'] = pd.Categorical(df_filtered['weekday'], categories=weekday_order, ordered=True)

        # 透视表：行=会议室ID, 列=星期几, 值=平均利用率
        pivot = df_filtered.pivot_table(
            index='resource_id', columns='weekday',
            values='occupancy_rate', aggfunc='mean'
        ).fillna(0)  # 直接使用 0~100 的百分比数值

        # 热力图
        fig = px.imshow(
            pivot,
            labels=dict(x="星期", y="会议室ID", color="利用率(%)"),
            x=weekday_order,
            aspect="auto",
            color_continuous_scale="YlOrRd",
            title="各会议室不同星期平均利用率热力图",
            text_auto='.1f'
        )
        fig.update_xaxes(side="bottom")
        st.plotly_chart(fig, use_container_width=True)

        # 所选会议室总体平均利用率
        avg_util = df_filtered.groupby('resource_id')['occupancy_rate'].mean().reset_index()
        # 直接使用原始值，无需再乘 100
        fig_bar = px.bar(avg_util, x='resource_id', y='occupancy_rate',
                         title='所选会议室总体平均利用率',
                         labels={'occupancy_rate': '利用率(%)'})
        st.plotly_chart(fig_bar, use_container_width=True)
else:
    st.info("暂无会议室数据，请检查 dwd_resource_detail 表。")

st.divider()

# ------------------------------ 2. 工位使用率趋势 ------------------------------
st.subheader("🪑 工位使用率趋势")
if not df_seat.empty:
    df_seat['usage_date'] = pd.to_datetime(df_seat['usage_date'])
    df_seat = df_seat.sort_values('usage_date')

    # 允许选择时间范围
    min_date = df_seat['usage_date'].min()
    max_date = df_seat['usage_date'].max()
    if min_date != max_date:
        date_range = st.date_input("选择日期范围", [min_date, max_date],
                                   min_value=min_date, max_value=max_date, key='seat_date')
        if len(date_range) == 2:
            mask = (df_seat['usage_date'] >= pd.Timestamp(date_range[0])) & \
                   (df_seat['usage_date'] <= pd.Timestamp(date_range[1]))
            df_plot = df_seat[mask]
        else:
            df_plot = df_seat
    else:
        df_plot = df_seat

    # 面积图
    fig_area = px.area(df_plot, x='usage_date', y='avg_occupancy',
                       title='每日工位平均使用率 (%)',
                       labels={'avg_occupancy': '使用率 (%)', 'usage_date': '日期'})
    fig_area.update_yaxes(range=[0, max(df_plot['avg_occupancy'].max() * 1.1, 100)])
    st.plotly_chart(fig_area, use_container_width=True)

    # 近7天均值
    recent7 = df_seat.tail(7)
    if not recent7.empty:
        avg_seat = recent7['avg_occupancy'].mean()
        st.metric("近7天平均工位使用率", f"{avg_seat:.2f}%")

else:
    st.info("暂无工位数据。")

st.divider()

# ------------------------------ 3. 资源使用明细 ------------------------------
st.subheader("📋 资源使用明细 (最近100条)")
try:
    df_raw = pd.read_sql("""
        SELECT usage_id, resource_id, type, usage_time, occupancy_rate
        FROM ods_resource_usage
        ORDER BY usage_time DESC
        LIMIT 100
    """, engine)
    st.dataframe(df_raw, use_container_width=True)
except Exception as e:
    st.warning(f"无法读取原始资源使用记录: {e}")