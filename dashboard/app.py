"""
app.py (优化版)
Streamlit 多页应用主页 —— 运营驾驶舱
展示核心 KPI 卡片、运营健康指数趋势、部门健康度矩阵
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine
import os

# 导入自定义工具和配置
from utils import get_db_engine, COLORS

# ------------------------------ 页面配置 ------------------------------
st.set_page_config(
    page_title="Employee Experience Operation Center",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ------------------------------ 数据库引擎 ------------------------------
@st.cache_resource
def init_engine():
    return get_db_engine()

engine = init_engine()

# ------------------------------ 数据加载函数 ------------------------------
@st.cache_data(ttl=60, show_spinner=False)
def load_latest_kpi():
    """加载最新一天的 KPI"""
    try:
        df = pd.read_sql("SELECT * FROM ads_daily_kpi ORDER BY dt DESC LIMIT 1", engine)
        if not df.empty:
            return df.iloc[0].to_dict()
        return None
    except Exception as e:
        st.error(f"加载最新 KPI 失败：{e}")
        return None

@st.cache_data(ttl=300, show_spinner=False)
def load_health_trend(days=30):
    """加载近 N 天的健康指数、NPS 等趋势"""
    try:
        df = pd.read_sql(f"""
            SELECT dt, health_index, nps, ticket_completion_rate, 
                   meeting_utilization, seat_utilization, avg_response_min, event_count
            FROM ads_daily_kpi
            ORDER BY dt DESC
            LIMIT {days}
        """, engine)
        df = df.sort_values('dt')
        return df
    except Exception as e:
        st.warning(f"无法加载趋势数据：{e}")
        return pd.DataFrame()

@st.cache_data(ttl=300, show_spinner=False)
def load_dept_health():
    """加载部门健康度矩阵数据（避免列名依赖）"""
    try:
        # 检测会议表名
        tbl_check = pd.read_sql("SHOW TABLES LIKE 'meeting_record'", engine)
        if not tbl_check.empty:
            meeting_tbl = 'meeting_record'
        else:
            tbl_check = pd.read_sql("SHOW TABLES LIKE 'ods_meeting_record'", engine)
            meeting_tbl = 'ods_meeting_record' if not tbl_check.empty else None

        # 基础查询：工单数和 NPS（不依赖会议表）
        base_sql = """
            SELECT e.department,
                   COUNT(DISTINCT s.ticket_id) AS ticket_cnt,
                   ROUND(AVG(CASE WHEN e.nps_level = 'Promoter' THEN 10
                                  WHEN e.nps_level = 'Passive' THEN 7
                                  ELSE 3 END), 1) AS avg_nps
            FROM ads_employee_growth_detail e
            LEFT JOIN dwd_service_detail s ON e.employee_id = s.employee_id
            GROUP BY e.department
        """
        df_base = pd.read_sql(base_sql, engine)

        # 如果会议表存在，单独统计每个部门的会议数
        if meeting_tbl is not None:
            meeting_sql = f"""
                SELECT e.department, COUNT(*) AS meeting_cnt
                FROM ads_employee_growth_detail e
                INNER JOIN {meeting_tbl} m ON e.employee_id = m.employee_id
                WHERE m.status IN ('已签到','迟到')
                GROUP BY e.department
            """
            df_meeting = pd.read_sql(meeting_sql, engine)
            # 合并
            df_result = df_base.merge(df_meeting, on='department', how='left')
            df_result['meeting_cnt'] = df_result['meeting_cnt'].fillna(0).astype(int)
        else:
            # 没有会议表，会议数填0
            df_result = df_base
            df_result['meeting_cnt'] = 0

        return df_result

    except Exception as e:
        st.warning(f"无法加载部门健康度数据：{e}")
        return pd.DataFrame()

# ------------------------------ 顶部 KPI 卡片 ------------------------------
st.title("🏢 Employee Experience Operation Center")
st.caption("行政运营驾驶舱 · 员工体验增长指数实时监控")

latest = load_latest_kpi()

if latest:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "运营健康指数",
        f"{latest['health_index']:.1f}",
        help="综合 NPS、服务效率、资源效率、活跃度的加权得分"
    )
    col2.metric("NPS", f"{latest['nps']:.1f}")
    col3.metric("工单完成率", f"{latest['ticket_completion_rate']*100:.1f}%")
    col4.metric(
        "异常事件数",
        int(latest['event_count']) if latest['event_count'] is not None else 0,
        delta_color="inverse"
    )

    col5, col6, col7, col8 = st.columns(4)
    col5.metric("会议室利用率", f"{latest['meeting_utilization']*100:.1f}%")
    col6.metric("工位利用率", f"{latest['seat_utilization']*100:.1f}%")
    col7.metric("平均响应时间(分钟)", f"{latest['avg_response_min']:.1f}")
    col8.metric("平均解决时间(分钟)", f"{latest.get('avg_solve_min', 0):.1f}")
else:
    st.warning("暂无 KPI 数据，请先执行 ETL 流程。")

st.divider()

# ------------------------------ 趋势图 ------------------------------
st.subheader("📈 运营健康指数趋势（近30天）")
df_trend = load_health_trend(30)

if not df_trend.empty:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_trend['dt'], y=df_trend['health_index'],
        mode='lines+markers',
        name='健康指数',
        line=dict(color=COLORS['primary'], width=3),
        marker=dict(size=6)
    ))
    fig.add_trace(go.Scatter(
        x=df_trend['dt'], y=df_trend['nps'],
        mode='lines',
        name='NPS',
        line=dict(color=COLORS['success'], width=2, dash='dot'),
        yaxis='y2'
    ))
    fig.update_layout(
        hovermode='x unified',
        xaxis_tickangle=-45,
        yaxis=dict(title='健康指数'),
        yaxis2=dict(title='NPS', overlaying='y', side='right', range=[-100, 100]),
        legend=dict(x=0.01, y=0.99)
    )
    st.plotly_chart(fig, width='stretch')
else:
    st.info("无趋势数据")

st.divider()

# ------------------------------ 部门健康度矩阵 ------------------------------
st.subheader("🏥 部门健康度矩阵")
df_dept = load_dept_health()

if not df_dept.empty:
    fig_bubble = px.scatter(
        df_dept, x='ticket_cnt', y='avg_nps', size='meeting_cnt',
        color='department', text='department',
        title='部门健康度：工单数 vs NPS（气泡大小=会议数）',
        labels={'ticket_cnt': '工单数', 'avg_nps': '平均NPS', 'meeting_cnt': '会议数'},
        size_max=40
    )
    fig_bubble.update_traces(textposition='top center')
    fig_bubble.update_layout(showlegend=False)
    st.plotly_chart(fig_bubble, width='stretch')
else:
    st.info("无部门数据，请检查 ads_employee_growth_detail 表是否已填充。")

# ------------------------------ 侧边栏导航 ------------------------------
with st.sidebar:
    st.header("导航")
    st.page_link("app.py", label="🏠 运营驾驶舱", icon="🏠")
    st.page_link("pages/1_员工体验分析.py", label="👥 员工体验分析", icon="👥")
    st.page_link("pages/2_服务运营分析.py", label="⚙️ 服务运营分析", icon="⚙️")
    st.page_link("pages/3_资源效率分析.py", label="🏢 资源效率分析", icon="🏢")
    st.page_link("pages/4_智能预警.py", label="⚠️ 智能预警", icon="⚠️")
    st.page_link("pages/5_AB实验.py", label="🧪 AB实验", icon="🧪")
    st.divider()
    st.caption("数据刷新：每 60 秒自动更新")