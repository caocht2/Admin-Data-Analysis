"""
generate_report.py
功能：从数据库读取运营数据，自动生成 Word 月度报告和 Excel 多页数据报告
输出：output/monthly_report.docx, output/dashboard_report.xlsx
"""

import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sqlalchemy import create_engine
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from docx import Document
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from io import BytesIO
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# ------------------------------ 配置 ------------------------------
try:
    from config import DB_CONFIG
except ImportError:
    print("未找到 config.py，使用默认数据库配置（请按需修改）")
    DB_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': 'your_password',
        'database': 'admin_data',
        'charset': 'utf8mb4'
    }

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'output')
FIGURES_DIR = os.path.join(OUTPUT_DIR, 'figures')

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei']
plt.rcParams['axes.unicode_minus'] = False

# ------------------------------ 数据库连接 ------------------------------
engine = create_engine(
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
    f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}?charset={DB_CONFIG['charset']}"
)

# ------------------------------ 工具函数 ------------------------------
def save_fig_to_bytes(fig, dpi=150):
    buf = BytesIO()
    fig.savefig(buf, format='png', dpi=dpi, bbox_inches='tight')
    buf.seek(0)
    plt.close(fig)
    return buf

def add_image_to_sheet(ws, img_bytes, anchor_cell, width=600, height=300):
    img = XLImage(img_bytes)
    img.width = width
    img.height = height
    ws.add_image(img, anchor_cell)

# ------------------------------ 数据读取 ------------------------------
print("📥 读取运营数据...")
# 每日 KPI
df_kpi = pd.read_sql("SELECT * FROM ads_daily_kpi ORDER BY dt", engine)
# 月度体验指数
df_exp = pd.read_sql("SELECT * FROM ads_experience_index ORDER BY month", engine)
# 员工分群统计
try:
    df_seg = pd.read_sql("SELECT segment, COUNT(*) as cnt FROM ads_employee_segment GROUP BY segment", engine)
except:
    df_seg = pd.DataFrame(columns=['segment', 'cnt'])
# 异常事件
try:
    df_event = pd.read_sql("SELECT * FROM ads_event_monitor ORDER BY event_date DESC LIMIT 20", engine)
except:
    df_event = pd.DataFrame()
# 部门 NPS (从宽表取)
try:
    df_dept_nps = pd.read_sql("SELECT department, nps_level FROM ads_employee_growth_detail", engine)
    df_dept_nps['nps_num'] = df_dept_nps['nps_level'].map({'Promoter':10, 'Passive':7, 'Detractor':3})
    dept_nps_agg = df_dept_nps.groupby('department')['nps_num'].mean().reset_index()
    dept_nps_agg.columns = ['department', 'avg_nps']
except:
    dept_nps_agg = pd.DataFrame()

# ------------------------------ 生成图表 ------------------------------
print("📈 生成图表...")

# 图1：每日体验指数趋势
fig1, ax1 = plt.subplots(figsize=(8, 3))
if not df_kpi.empty:
    ax1.plot(df_kpi['dt'], df_kpi['health_index'], marker='o', markersize=2)
    ax1.set_title('每日运营健康指数趋势')
    ax1.tick_params(axis='x', rotation=45)
    fig1.tight_layout()
img1 = save_fig_to_bytes(fig1)

# 图2：月度 NPS 趋势
fig2, ax2 = plt.subplots(figsize=(8, 3))
if not df_exp.empty:
    ax2.plot(df_exp['month'], df_exp['nps'], marker='o', color='green')
    ax2.set_title('月度 NPS 趋势')
    ax2.tick_params(axis='x', rotation=45)
    fig2.tight_layout()
img2 = save_fig_to_bytes(fig2)

# 图3：员工分群饼图
fig3, ax3 = plt.subplots(figsize=(5, 4))
if not df_seg.empty:
    ax3.pie(df_seg['cnt'], labels=df_seg['segment'], autopct='%1.1f%%', startangle=90)
    ax3.set_title('员工体验分群占比')
    fig3.tight_layout()
img3 = save_fig_to_bytes(fig3)

# 图4：部门 NPS 柱状图
fig4, ax4 = plt.subplots(figsize=(7, 3))
if not dept_nps_agg.empty:
    dept_nps_agg = dept_nps_agg.sort_values('avg_nps', ascending=False)
    ax4.bar(dept_nps_agg['department'], dept_nps_agg['avg_nps'], color='skyblue')
    ax4.set_title('各部门平均 NPS')
    ax4.tick_params(axis='x', rotation=45)
    fig4.tight_layout()
img4 = save_fig_to_bytes(fig4)

# ------------------------------ 生成 Word 报告 ------------------------------
print("📄 生成 Word 报告...")
doc = Document()

# 标题
title = doc.add_heading('行政运营月报', level=0)
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph(f'报告生成日期：{datetime.now().strftime("%Y-%m-%d")}')
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

# 1. 核心指标摘要
doc.add_heading('一、核心指标摘要', level=1)
if not df_kpi.empty:
    latest = df_kpi.iloc[-1]
    doc.add_paragraph(f'最近一天（{latest["dt"]}）的运营数据：')
    table = doc.add_table(rows=5, cols=2, style='Table Grid')
    metrics = [
        ('运营健康指数', f'{latest["health_index"]:.1f}'),
        ('NPS', f'{latest["nps"]:.1f}'),
        ('工单完成率', f'{latest["ticket_completion_rate"]*100:.1f}%'),
        ('会议室利用率', f'{latest["meeting_utilization"]*100:.1f}%'),
        ('平均响应时间（分钟）', f'{latest["avg_response_min"]:.1f}')
    ]
    for i, (k, v) in enumerate(metrics):
        table.cell(i, 0).text = k
        table.cell(i, 1).text = v
else:
    doc.add_paragraph('暂无 KPI 数据。')

# 2. 趋势分析
doc.add_heading('二、趋势分析', level=1)
doc.add_paragraph('以下是近期运营健康指数变化趋势：')
doc.add_picture(BytesIO(img1.getvalue()), width=Inches(6))
doc.add_paragraph('月度 NPS 变化趋势：')
doc.add_picture(BytesIO(img2.getvalue()), width=Inches(6))

# 3. 员工体验分群
doc.add_heading('三、员工体验分群', level=1)
if not df_seg.empty:
    doc.add_paragraph('基于 KMeans 聚类，员工分为三类：')
    doc.add_picture(BytesIO(img3.getvalue()), width=Inches(4))
    for _, row in df_seg.iterrows():
        doc.add_paragraph(f'{row["segment"]}: {row["cnt"]} 人')
else:
    doc.add_paragraph('暂无分群数据。')

# 4. 异常事件
doc.add_heading('四、近期异常事件', level=1)
if not df_event.empty:
    for _, ev in df_event.iterrows():
        doc.add_paragraph(
            f'• {ev["event_date"]}  {ev["event_type"]} (严重程度: {ev["severity"]}) - {ev["description"]}'
        )
else:
    doc.add_paragraph('过去30天无异常事件。')

# 5. 优化建议
doc.add_heading('五、优化建议', level=1)
suggestions = [
    '根据回归分析，响应时间是影响 NPS 的关键因素，建议持续优化 IT 服务响应流程。',
    '会议室利用率在工作日差异较大，可考虑优化预定策略，减少爽约率。',
    '潜在流失员工应重点关注，可通过定向访谈或改进对应服务提升满意度。'
]
for s in suggestions:
    doc.add_paragraph(s, style='List Bullet')

# 保存 Word
word_path = os.path.join(OUTPUT_DIR, 'monthly_report.docx')
doc.save(word_path)
print(f"✅ Word 报告已保存至 {word_path}")

# ------------------------------ 生成 Excel 报告 ------------------------------
print("📊 生成 Excel 报告...")
wb = Workbook()
ws = wb.active
ws.title = "数据概览"
# 写入概览表
if not df_kpi.empty:
    # 写入数据
    for c_idx, col in enumerate(df_kpi.columns, 1):
        ws.cell(row=1, column=c_idx, value=col)
    for r_idx, row in df_kpi.iterrows():
        for c_idx, val in enumerate(row, 1):
            ws.cell(row=r_idx+2, column=c_idx, value=val)
    # 插入图表
    add_image_to_sheet(ws, img1, 'K1')

# Sheet2: 体验指数
ws2 = wb.create_sheet("体验指数")
if not df_exp.empty:
    for c_idx, col in enumerate(df_exp.columns, 1):
        ws2.cell(row=1, column=c_idx, value=col)
    for r_idx, row in df_exp.iterrows():
        for c_idx, val in enumerate(row, 1):
            ws2.cell(row=r_idx+2, column=c_idx, value=val)
    add_image_to_sheet(ws2, img2, 'J1')

# Sheet3: 员工分群
ws3 = wb.create_sheet("员工分群")
if not df_seg.empty:
    ws3.cell(row=1, column=1, value="分群")
    ws3.cell(row=1, column=2, value="人数")
    for r_idx, row in df_seg.iterrows():
        ws3.cell(row=r_idx+2, column=1, value=row['segment'])
        ws3.cell(row=r_idx+2, column=2, value=row['cnt'])
    add_image_to_sheet(ws3, img3, 'E1')

# Sheet4: 异常事件
ws4 = wb.create_sheet("异常事件")
if not df_event.empty:
    for c_idx, col in enumerate(df_event.columns, 1):
        ws4.cell(row=1, column=c_idx, value=col)
    for r_idx, row in df_event.iterrows():
        for c_idx, val in enumerate(row, 1):
            ws4.cell(row=r_idx+2, column=c_idx, value=val)

# Sheet5: 部门 NPS
ws5 = wb.create_sheet("部门NPS")
if not dept_nps_agg.empty:
    for c_idx, col in enumerate(dept_nps_agg.columns, 1):
        ws5.cell(row=1, column=c_idx, value=col)
    for r_idx, row in dept_nps_agg.iterrows():
        for c_idx, val in enumerate(row, 1):
            ws5.cell(row=r_idx+2, column=c_idx, value=val)
    add_image_to_sheet(ws5, img4, 'E1')

excel_path = os.path.join(OUTPUT_DIR, 'dashboard_report.xlsx')
wb.save(excel_path)
print(f"✅ Excel 报告已保存至 {excel_path}")

print("\n🎉 报告生成完成。")