# 🏢 行政运营数据分析与可视化平台

**员工体验增长指数 × 数据驱动运营决策**

![Version](https://img.shields.io/badge/version-3.0-blue)
![Python](https://img.shields.io/badge/Python-3.8+-green)
![MySQL](https://img.shields.io/badge/MySQL-8.0+-orange)
![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red)

---

## 📖 目录

- [项目简介](#项目简介)
- [业务背景](#业务背景)
- [数据架构](#数据架构)
- [指标体系](#指标体系)
- [目录结构详解](#目录结构详解)
- [环境要求](#环境要求)
- [快速开始](#快速开始)
- [模块说明](#模块说明)
- [驾驶舱功能概览](#驾驶舱功能概览)
- [AB 实验设计](#ab-实验设计)
- [常见问题](#常见问题)
- [改进方向](#改进方向)

---

## 项目简介

本项目以一家拥有 **5 个办公园区、5000 名员工、80 间会议室、2000 个共享工位** 的互联网公司为原型，搭建了一套完整的 **行政运营数据仓库与分析平台**。通过模拟 **12 个月、超过 500 万条** 的真实业务数据，构建 **Employee Experience Growth Index（员工体验增长指数）**，实现从数据采集、清洗、建模、分析到可视化决策的全流程闭环。

**核心亮点**

- 企业级数据分层：ODS → DWD → ADS
- 多维度运营指标体系（效率、满意度、活跃度）
- 机器学习驱动分析：员工分群、因素回归、异常检测
- 智能预警与 AB 实验框架
- 可交互的 Streamlit 驾驶舱 + 自动化 Word 报告

---

## 业务背景

行政运营部门每天产生海量数据，但通常仅用于被动统计。本平台旨在**主动量化员工体验**，将分散的门禁、工位、会议、工单、NPS 等数据整合为一个统一的“体验指数”，并支持：

- 发现服务瓶颈（哪些服务响应慢？）
- 识别高风险员工群体（谁可能流失？）
- 评估资源使用效率（会议室和工位是否浪费？）
- 通过 AB 实验验证优化策略效果（如智能分派 IT 工单）

---

## 数据架构

遵循数据仓库分层理念：\
数据源 (Python Faker)\
│\
▼\
ODS 层 (原始业务表，保持粒度，仅添加 load_time)\
│\
▼\
DWD 层 (数据清洗、多表关联、指标明细宽表)\
│\
▼\
ADS 层 (面向应用的主题指标汇总表)\
│\
▼\
[Python 分析脚本] [Streamlit Dashboard] [Word 报告]

### ODS 层（4 张核心表）

| 表名                    | 主要字段                                                                                  | 说明         |
|-------------------------|------------------------------------------------------------------------------------------|--------------|
| `ods_employee_behavior` | `employee_id`, `department`, `location`, `date`, `online_duration`, `office_duration`, `activity_level` | 员工每日行为 |
| `ods_service_order`     | `ticket_id`, `employee_id`, `service_type`, `create_time`, `response_time`, `solve_time`, `satisfaction`, `status`, `experiment_group` | 服务工单     |
| `ods_feedback`          | `feedback_id`, `employee_id`, `score`, `comment`, `date`                                  | NPS/满意度   |
| `ods_resource_usage`    | `usage_id`, `resource_id`, `type`, `usage_time`, `occupancy_rate`                         | 资源使用流水 |

### DWD 层（核心宽表）

- **dwd_employee_daily**：员工日粒度行为 + 服务 + 反馈
- **dwd_service_detail**：工单带部门、响应/解决时长、是否超时
- **dwd_resource_detail**：资源使用按日聚合

### ADS 层（应用指标表）

- **ads_employee_growth_detail**：员工级体验宽表（含体验等级）
- **ads_daily_kpi**：每日运营核心 KPI
- **ads_experience_index**：月度体验指数及各分量得分
- **ads_employee_segment**：KMeans 聚类分群结果
- **ads_event_monitor**：异常事件汇总

---

## 指标体系

**Employee Experience Growth Index** 计算公式：
体验指数 = 0.35 × NPS_norm + 0.25 × 服务效率得分 + 0.2 × 资源效率得分 + 0.2 × 活跃度得分

text

- **NPS_norm**：将原始 NPS（-100~100）归一化到 0~100
- **服务效率得分**：综合平均响应时间、解决周期、一次解决率
- **资源效率得分**：会议室利用率与工位占用率的均值
- **活跃度得分**：月均到岗率与月均服务使用次数的综合

所有分量均从 ADS 表直接查询，确保 Dashboard 秒级响应。

---

## 目录结构详解
Admin-Data-Analysis/  
│  
├── data/ # 原始模拟数据 (CSV)  
│ ├── employee.csv # 5000 条员工信息\
│ ├── employee_behavior.csv # 300万 条日行为\
│ ├── service_order.csv # 50万 条工单\
│ ├── meeting_record.csv # 80万 条会议\
│ ├── feedback.csv # 10万 条反馈\
│ └── resource_usage.csv # 120万 条资源使用\
│\
├── sql/ # SQL 脚本 (按执行顺序命名)\
│ ├── 01_create_tables_ods.sql # ODS 建表\
│ ├── 02_create_views_dwd.sql # DWD 视图/物化表\
│ ├── 03_create_tables_ads.sql # ADS 指标表\
│ ├── 04_etl_dwd.sql # ODS → DWD 转换\
│ ├── 05_etl_ads.sql # DWD → ADS 聚合\
│ └── 06_analysis_advanced.sql # 高级分析查询示例\
│\
├── scripts/ # Python 脚本\
│ ├── config.py # 数据库连接、常量等\
│ ├── generate_data_v3.py # 核心数据生成 (Faker+NumPy)\
│ ├── import_ods.py # CSV 批量导入 ODS\
│ ├── run_etl.py # 一键执行全部 ETL\
│ ├── analysis/ # 分析模块 (每个可独立运行)\
│ │ ├── employee_segmentation.py # KMeans 用户画像\
│ │ ├── satisfaction_regression.py # 相关+多元回归\
│ │ ├── anomaly_detection.py # 异常检测 (3σ & Isolation Forest)\
│ │ └── ab_test_analysis.py # AB 实验统计检验\
│ ├── generate_report.py # 生成 Word 月报 + Excel 数据报告\
│ └── run_pipeline.py # (可选) 一键执行全流程\
│\
├── dashboard/ # Streamlit 多页应用\
│ ├── app.py # 首页：运营驾驶舱\
│ ├── utils.py # 数据库连接、缓存、格式化函数\
│ └── pages/\
│ ├── 1_员工体验分析.py # 用户分层、部门排名、趋势\
│ ├── 2_服务运营分析.py # 工单漏斗、SLA、响应趋势\
│ ├── 3_资源效率分析.py # 会议室热力图、工位使用率\
│ ├── 4_智能预警.py # 异常事件列表、AI 简报\
│ └── 5_AB实验.py # IT 智能分派实验结果\
│\
├── output/ # 输出文件\
│ ├── figures/ # 分析图表 PNG\
│ ├── dashboard_report.xlsx # Excel 多页报表\
│ └── monthly_report.docx # Word 运营月报\
│\
├── requirements.txt # Python 依赖包\
└── README.md # 本文件\

## 环境要求

- **Python**：3.8 及以上
- **MySQL**：8.0 及以上（需支持窗口函数、CTE）
- **操作系统**：Windows / macOS / Linux 均可

### Python 依赖

请使用以下命令安装：

```bash
pip install -r requirements.txt
requirements.txt 内容：

text
pandas>=1.3
numpy>=1.21
Faker>=13.0
sqlalchemy>=1.4
pymysql>=1.0
matplotlib>=3.4
seaborn>=0.11
scikit-learn>=1.0
statsmodels>=0.13
streamlit>=1.28
plotly>=5.0
openpyxl>=3.0
python-docx>=0.8
快速开始
1. 配置 MySQL
启动 MySQL 服务，创建一个空数据库（例如 admin_db），或使用 config.py 中指定的库名。

修改 scripts/config.py：

python
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': 'your_password',
    'database': 'admin_db',
    'charset': 'utf8mb4'
}
2. 建表（ODS / DWD / ADS）
按顺序执行 SQL 脚本（可通过命令行或 Navicat 等工具）：

bash
mysql -u root -p admin_db < sql/01_create_tables_ods.sql
mysql -u root -p admin_db < sql/02_create_views_dwd.sql
mysql -u root -p admin_db < sql/03_create_tables_ads.sql
3. 生成模拟数据
bash
cd scripts
python generate_data_v3.py
生成的数据将保存在 ../data/ 下，耗时约 5-10 分钟（取决于机器性能）。

4. 导入数据至 ODS
bash
python import_ods.py
该脚本读取 CSV，逐批次写入 MySQL 的 ODS 表，并自动转换日期格式，处理缺失值。

5. 执行 ETL（填充 DWD & ADS）
bash
python run_etl.py
该脚本将：

清洗 ODS 数据，生成 DWD 层宽表

聚合 DWD 数据，刷新 ADS 层指标表（包括体验指数、员工分群标签等）

6. (可选) 运行独立分析(顺序进行)
bash
cd analysis
python employee_segmentation.py       # 生成聚类散点图并更新 ads_employee_segment
python anomaly_detection.py           # 检测异常日期并记录 event_log
python satisfaction_regression.py     # 输出回归模型摘要
python ab_test_analysis.py            # AB 实验 t 检验结论
生成的图表默认保存在 ../../output/figures/。

7. 启动 Streamlit 驾驶舱
bash
cd dashboard\ 
streamlit run app.py
浏览器访问 http://localhost:8501，即可看到实时运营中心。

8. 生成静态报告
bash
cd ../scripts
python generate_report.py
将在 output/ 下生成 monthly_report.docx（月报）和 dashboard_report.xlsx（多 Sheet 数据报告）。

模块说明
🧪 数据生成 (generate_data_v3.py)
使用 Faker 生成中文姓名、部门、办公区

利用 NumPy 模拟真实分布：在线时长（偏左）、工单响应时间（对数正态）、NPS（双峰）

特意注入脏数据：NULL、非法日期、超时工单、爽约会议

生成 AB 实验分组字段，实验组响应时间显著低于对照组

🔄 ETL (run_etl.py)
执行 sql/04_etl_dwd.sql：清洗、去重、关联维表，生成明细宽表

执行 sql/05_etl_ads.sql：聚合日/月指标，计算体验指数、服务效率得分等

📊 分析模块
脚本	                        功能	                输出
employee_segmentation.py	KMeans 聚类 (3类)	员工分群标签，PCA 散点图
satisfaction_regression.py	相关性 + OLS 回归	热力图、回归系数表
anomaly_detection.py	        3σ + Isolation Forest	异常日期、event_log 表
ab_test_analysis.py	        t 检验、效应量	        箱线图、p 值、业务结论
🖥️ Streamlit 驾驶舱
页面	内容
首页	体验指数大屏、KPI 卡片、健康度矩阵
员工体验	分群饼图、部门 NPS 排名、个人详情列表
服务运营	工单漏斗、SLA 达成率、响应时间趋势
资源效率	会议室利用率热力图、工位占用曲线
智能预警	异常事件卡片、AI 生成原因分析及建议
AB 实验	实验分组对比指标、统计显著性结论
📑 自动报告 (generate_report.py)
Word 报告：包含体验指数趋势、影响因素摘要、用户分群特征、异常事件列表、优化建议

Excel 报告：导出所有 ADS 表数据及图表，便于二次分析

驾驶舱功能概览
首页：顶部四个大数字（体验指数 82、NPS 58、工单完成率 94%、异常 3），下方月度趋势折线图

员工体验：左侧是三类员工占比饼图，右侧部门 NPS 柱状图，下方筛选表格

服务运营：漏斗图显示响应率 88%、解决率 95%、评价率 72%

资源效率：热力图显示“北京-A”园区周三、周四为红色高负荷

智能预警：红色卡片 “⚠️ 2025-03-15 IT 服务满意度下降 22%，主因响应时间增加 35%”，附带建议

AB 实验：双箱线图对比，响应时间从 150 分钟降至 72 分钟，p<0.001

AB 实验设计
我们模拟了一次真实的 IT 服务智能分派 实验：

对照组 A (1000 人)：人工分派，平均响应 2.5 小时

实验组 B (1000 人)：算法自动分派，平均响应 1.2 小时

实验周期 30 天，结束后通过独立样本 t 检验发现：响应时间降低 52%（p<0.001），满意度提升 0.4 分（p<0.05），NPS 提升 15 个百分点

该结论直接支撑业务决策：将智能分派系统全量上线

常见问题
Q: 数据生成太慢怎么办？
A: 可在 generate_data_v3.py 中将 NUM_DAYS 或 NUM_EMPLOYEES 调小，或使用多进程批量生成。

Q: 导入 ODS 时出现字符编码错误？
A: 确保 MySQL 数据库字符集为 utf8mb4，并在连接字符串中添加 charset=utf8mb4。

Q: Streamlit 页面报错 missing ScriptRunContext？
A: 必须使用 streamlit run app.py 命令启动，不能直接运行 python app.py。

Q: 回归分析中某些变量不显著？
A: 属于正常现象，可根据 p 值剔除无关变量，重新拟合模型。

Q: 如何调整 AB 实验参数？
A: 修改 generate_data_v3.py 中实验组的响应时间分布参数，重新生成数据即可。

改进方向
引入实时数据流（Kafka）替代静态 CSV 模拟

使用 Airflow 编排 ETL 任务调度

部署 Streamlit 到服务器，供团队访问

增加更多机器学习模型（如 XGBoost 预测员工流失概率）

本项目为数据科学/数据分析岗位求职作品集核心项目，如需源码讲解或进一步完善，欢迎提交 Issue 或邮件联系。祝你面试成功！ 🚀