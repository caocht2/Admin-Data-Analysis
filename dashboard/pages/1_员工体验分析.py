"""
1_员工体验分析.py（优化版）
功能：员工体验分群概览、部门 NPS 排名、月度体验指数趋势
数据源：ads_employee_segment, ads_employee_growth_detail, ads_experience_index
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
st.set_page_config(page_title="员工体验分析", page_icon="👥", layout="wide")
st.title("👥 员工体验分析")

# ------------------------------ 数据库连接 ------------------------------
@st.cache_resource
def get_engine():
    url = f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@" \
          f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?" \
          f"charset={DB_CONFIG['charset']}"
    return create_engine(url)

engine = get_engine()

# ------------------------------ 数据加载函数 ------------------------------
@st.cache_data(ttl=300)
def load_segment_data():
    """加载员工分群统计"""
    try:
        df = pd.read_sql("SELECT segment, COUNT(*) as cnt FROM ads_employee_segment GROUP BY segment", engine)
        return df
    except Exception as e:
        st.warning(f"无法读取分群数据: {e}")
        return pd.DataFrame(columns=['segment', 'cnt'])

@st.cache_data(ttl=300)
def load_dept_nps():
    """加载部门 NPS 排名（从宽表计算平均 NPS 数值）"""
    try:
        df = pd.read_sql("""
            SELECT department,
                   ROUND(AVG(CASE WHEN nps_level='Promoter' THEN 10
                                  WHEN nps_level='Passive' THEN 7
                                  ELSE 3 END), 2) AS avg_nps
            FROM ads_employee_growth_detail
            GROUP BY department
            ORDER BY avg_nps DESC
        """, engine)
        return df
    except Exception as e:
        st.warning(f"无法读取部门 NPS: {e}")
        return pd.DataFrame(columns=['department', 'avg_nps'])

@st.cache_data(ttl=300)
def load_experience_trend():
    """加载月度体验指数趋势"""
    try:
        df = pd.read_sql("SELECT month, experience_index, nps FROM ads_experience_index ORDER BY month", engine)
        return df
    except Exception as e:
        st.warning(f"无法读取体验指数: {e}")
        return pd.DataFrame(columns=['month', 'experience_index', 'nps'])

# ------------------------------ 加载数据 ------------------------------
df_seg = load_segment_data()
df_dept = load_dept_nps()
df_trend = load_experience_trend()

# ------------------------------ 指标卡片（员工分群概览） ------------------------------
st.subheader("员工体验分群概览")
if not df_seg.empty:
    seg_map = {row['segment']: row['cnt'] for _, row in df_seg.iterrows()}
    total = sum(seg_map.values())
    col1, col2, col3 = st.columns(3)
    col1.metric("高体验员工", seg_map.get('高体验员工', 0),
                f"{seg_map.get('高体验员工', 0)/total*100:.1f}%" if total > 0 else "0%")
    col2.metric("潜在流失员工", seg_map.get('潜在流失员工', 0),
                f"{seg_map.get('潜在流失员工', 0)/total*100:.1f}%" if total > 0 else "0%",
                delta_color="inverse")
    col3.metric("低活跃员工", seg_map.get('低活跃员工', 0),
                f"{seg_map.get('低活跃员工', 0)/total*100:.1f}%" if total > 0 else "0%")
else:
    st.info("暂无分群数据，请先运行 employee_segmentation.py 生成分群结果。")

st.divider()

# ------------------------------ 分群饼图 + 部门 NPS 排行 ------------------------------
row1_col1, row1_col2 = st.columns([1, 2])

with row1_col1:
    st.subheader("分群占比")
    if not df_seg.empty:
        fig_pie = px.pie(df_seg, names='segment', values='cnt',
                         color='segment',
                         color_discrete_map={
                             '高体验员工': '#2ca02c',
                             '潜在流失员工': '#d62728',
                             '低活跃员工': '#1f77b4'
                         })
        fig_pie.update_traces(textinfo='percent+label')
        st.plotly_chart(fig_pie, width='stretch')
    else:
        st.info("暂无数据")

with row1_col2:
    st.subheader("部门 NPS 排名")
    if not df_dept.empty:
        fig_bar = px.bar(df_dept, x='avg_nps', y='department', orientation='h',
                         color='avg_nps', color_continuous_scale='Blues',
                         text='avg_nps')
        fig_bar.update_layout(yaxis={'categoryorder':'total ascending'})
        st.plotly_chart(fig_bar, width='stretch')
    else:
        st.info("暂无部门 NPS 数据")

st.divider()

# ------------------------------ 月度趋势 ------------------------------
st.subheader("月度体验指数与 NPS 趋势")
if not df_trend.empty:
    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(x=df_trend['month'], y=df_trend['experience_index'],
                                   mode='lines+markers', name='体验指数',
                                   line=dict(color='royalblue', width=3)))
    fig_trend.add_trace(go.Scatter(x=df_trend['month'], y=df_trend['nps'],
                                   mode='lines+markers', name='NPS',
                                   line=dict(color='green', width=2)))
    fig_trend.update_layout(hovermode='x unified', xaxis_tickangle=-45)
    st.plotly_chart(fig_trend, width='stretch')
else:
    st.info("暂无趋势数据，请先运行 ETL 填充 ads_experience_index 表。")

# ------------------------------ 员工明细（可展开） ------------------------------
with st.expander("查看员工体验详情（前100条）"):
    try:
        df_detail = pd.read_sql("""
            SELECT employee_id, department, activity_score, service_count, 
                   avg_response_h, avg_solve_h, avg_satisfaction, nps_level, experience_level
            FROM ads_employee_growth_detail
            LIMIT 100
        """, engine)
        st.dataframe(df_detail, width='stretch')
    except Exception as e:
        st.warning(f"无法加载员工详情: {e}")

# ------------------------------ 刷新按钮 ------------------------------
st.sidebar.button("🔄 刷新数据", on_click=st.cache_data.clear)