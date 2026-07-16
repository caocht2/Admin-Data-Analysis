"""
generate_data_v3.py (优化版)
功能：生成 12 个月、5000 员工的行政运营模拟数据（约 440 万行）
输出：scripts/data/ 目录下的 CSV 文件
"""

import os
import csv
import random
import numpy as np
import pandas as pd
from faker import Faker
from datetime import datetime, timedelta

# ===================== 全局配置 =====================
fake = Faker('zh_CN')
random.seed(42)
np.random.seed(42)

# 时间范围：最近 12 个月
END_DATE = datetime.today()
START_DATE = END_DATE - timedelta(days=365)

# 基本参数
NUM_EMPLOYEES = 5000
NUM_ROOMS = 80
NUM_SEATS = 2000
CAMPUSES = ['北京-A', '北京-B', '上海-A', '深圳-A', '成都-A']
DEPARTMENTS = ['技术', '产品', '设计', '市场', '运营', '行政', 'HR', '财务']
JOB_LEVELS = ['初级', '中级', '高级', '资深', '专家', '总监']
SERVICE_TYPES = ['IT', '保洁', '维修', '办公用品', '门禁']
MEETING_STATUSES = ['已签到', '迟到', '已取消', '已预约']
PRIORITIES = ['低', '中', '高', '紧急']
ACTIVITY_LEVELS = ['高', '中', '低']

# AB 实验参数（IT 服务智能分派）
EXPERIMENT_START = END_DATE - timedelta(days=180)
EXPERIMENT_EMPLOYEES = np.random.choice(range(1, NUM_EMPLOYEES + 1), size=2000, replace=False)
GROUP_A = EXPERIMENT_EMPLOYEES[:1000]
GROUP_B = EXPERIMENT_EMPLOYEES[1000:]

# 输出目录（项目根目录/data）
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ===================== 工具函数 =====================
def rand_datetime(start, end):
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))

# ===================== 1. 员工表 =====================
print("1. 生成员工表...")
employees = []
for eid in range(1, NUM_EMPLOYEES + 1):
    dept = random.choice(DEPARTMENTS)
    employees.append({
        'employee_id': eid,
        'name': fake.name(),
        'department': dept,
        'location': random.choice(CAMPUSES),
        'job_level': random.choice(JOB_LEVELS),
        'entry_date': fake.date_between(start_date='-5y', end_date='today')
    })
df_emp = pd.DataFrame(employees)
df_emp.to_csv(os.path.join(OUTPUT_DIR, 'employee.csv'), index=False)
print(f"   完成，{len(df_emp)} 条")

# ===================== 2. 员工行为表（csv.DictWriter 流式写入） =====================
print("2. 生成员工行为表（目标约 300 万条）...")
behavior_file = os.path.join(OUTPUT_DIR, 'employee_behavior.csv')
fieldnames = ['employee_id', 'department', 'location', 'date',
              'online_duration', 'office_duration', 'activity_level']
total_behaviors = 0
with open(behavior_file, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for eid in range(1, NUM_EMPLOYEES + 1):
        dept = df_emp.loc[eid-1, 'department']
        loc = df_emp.loc[eid-1, 'location']
        for day_offset in range(365):
            dt = (START_DATE + timedelta(days=day_offset)).strftime('%Y-%m-%d')
            # 第一条记录
            online_h = round(np.random.triangular(0, 6, 12), 1)
            office_h = round(np.random.triangular(0, 4, 10), 1) if np.random.rand() < 0.6 else 0.0
            activity = np.random.choice(ACTIVITY_LEVELS, p=[0.3, 0.5, 0.2])
            writer.writerow({
                'employee_id': eid,
                'department': dept,
                'location': loc,
                'date': dt,
                'online_duration': online_h,
                'office_duration': office_h,
                'activity_level': activity
            })
            total_behaviors += 1
            # 追加第二条（概率 0.7）
            if np.random.rand() < 0.7:
                online_h2 = round(np.random.triangular(0, 5, 10), 1)
                office_h2 = round(np.random.triangular(0, 3, 9), 1) if np.random.rand() < 0.6 else 0.0
                activity2 = np.random.choice(ACTIVITY_LEVELS, p=[0.3, 0.5, 0.2])
                writer.writerow({
                    'employee_id': eid,
                    'department': dept,
                    'location': loc,
                    'date': dt,
                    'online_duration': online_h2,
                    'office_duration': office_h2,
                    'activity_level': activity2
                })
                total_behaviors += 1
            if total_behaviors % 500000 == 0:
                print(f"   已生成 {total_behaviors} 条...")
print(f"   完成，共 {total_behaviors} 条")

# ===================== 3. 服务工单 =====================
print("3. 生成服务工单（50 万条）...")
tickets = []
for _ in range(500000):
    eid = random.randint(1, NUM_EMPLOYEES)
    create_t = rand_datetime(START_DATE, END_DATE)
    resp_h = np.random.lognormal(mean=0.8, sigma=0.6)
    solve_h = resp_h + np.random.lognormal(mean=1.2, sigma=0.8)
    resp_time = create_t + timedelta(hours=resp_h)
    solve_time = create_t + timedelta(hours=solve_h)
    satisfaction = round(np.clip(np.random.normal(3.8, 1.0), 1, 5))
    status = np.random.choice(['已完成', '处理中', '已关闭'], p=[0.6, 0.3, 0.1])

    exp_group = None
    svc_type = random.choice(SERVICE_TYPES)
    if svc_type == 'IT' and EXPERIMENT_START <= create_t <= END_DATE:
        if eid in GROUP_A:
            exp_group = 'A'
        elif eid in GROUP_B:
            exp_group = 'B'
            resp_h = np.random.lognormal(mean=0.4, sigma=0.5)
            solve_h = resp_h + np.random.lognormal(mean=0.8, sigma=0.6)
            resp_time = create_t + timedelta(hours=resp_h)
            solve_time = create_t + timedelta(hours=solve_h)
            satisfaction = round(np.clip(np.random.normal(4.2, 0.8), 1, 5))

    tickets.append({
        'ticket_id': _ + 1,
        'employee_id': eid,
        'service_type': svc_type,
        'priority': random.choice(PRIORITIES),
        'create_time': create_t.strftime('%Y-%m-%d %H:%M:%S'),
        'response_time': resp_time.strftime('%Y-%m-%d %H:%M:%S') if resp_time else '',
        'solve_time': solve_time.strftime('%Y-%m-%d %H:%M:%S') if solve_time else '',
        'satisfaction': satisfaction if status != '已关闭' else None,
        'status': status,
        'experiment_group': exp_group
    })
    if (_ + 1) % 100000 == 0:
        print(f"   已生成 {_+1} 条...")

df_ticket = pd.DataFrame(tickets)
# 注入脏数据：空响应时间
null_idx = np.random.choice(df_ticket.index, size=200, replace=False)
df_ticket.loc[null_idx, 'response_time'] = np.nan
df_ticket.loc[null_idx[:50], 'solve_time'] = np.nan
df_ticket.to_csv(os.path.join(OUTPUT_DIR, 'service_order.csv'), index=False)
print(f"   完成，共 {len(df_ticket)} 条")

# ===================== 4. 会议记录 =====================
print("4. 生成会议记录（80 万条）...")
meetings = []
for _ in range(800000):
    rid = random.randint(1, NUM_ROOMS)
    eid = random.randint(1, NUM_EMPLOYEES)
    start = rand_datetime(START_DATE, END_DATE)
    duration = timedelta(minutes=random.choice([30, 60, 90, 120, 180]))
    end = start + duration
    reserve = start - timedelta(hours=random.randint(1, 72))
    status = random.choices(MEETING_STATUSES, weights=[0.55, 0.1, 0.2, 0.15])[0]
    if status == '已取消':
        end = start
    meetings.append({
        'meeting_id': _ + 1,
        'room_id': rid,
        'employee_id': eid,
        'reserve_time': reserve.strftime('%Y-%m-%d %H:%M:%S'),
        'start_time': start.strftime('%Y-%m-%d %H:%M:%S'),
        'end_time': end.strftime('%Y-%m-%d %H:%M:%S'),
        'status': status
    })
    if (_ + 1) % 200000 == 0:
        print(f"   已生成 {_+1} 条...")

df_meet = pd.DataFrame(meetings)
null_idx = np.random.choice(df_meet.index, size=100, replace=False)
df_meet.loc[null_idx, 'status'] = ''
df_meet.to_csv(os.path.join(OUTPUT_DIR, 'meeting_record.csv'), index=False)
print(f"   完成，共 {len(df_meet)} 条")

# ===================== 5. 反馈表 =====================
print("5. 生成反馈表（10 万条）...")
feedbacks = []
score_pool = list(range(0, 11))
weights = [0.02, 0.03, 0.05, 0.05, 0.08, 0.1, 0.15, 0.2, 0.15, 0.1, 0.07]
for _ in range(100000):
    eid = random.randint(1, NUM_EMPLOYEES)
    score = np.random.choice(score_pool, p=weights)
    comment = fake.sentence() if random.random() > 0.5 else ''
    dt = fake.date_between(start_date=START_DATE, end_date=END_DATE)
    feedbacks.append({
        'feedback_id': _ + 1,
        'employee_id': eid,
        'score': score,
        'comment': comment,
        'date': dt.strftime('%Y-%m-%d')
    })
df_fb = pd.DataFrame(feedbacks)
# 注入脏数据：空分数（用 NaN）
null_idx = np.random.choice(df_fb.index, size=50, replace=False)
df_fb.loc[null_idx, 'score'] = np.nan          # 修复：改用 NaN
df_fb.loc[null_idx[:10], 'date'] = np.nan
df_fb.to_csv(os.path.join(OUTPUT_DIR, 'feedback.csv'), index=False)
print(f"   完成，共 {len(df_fb)} 条")

# ===================== 6. 资源使用表 =====================
print("6. 生成资源使用表（120 万条）...")
resource_rows = []
for _ in range(1200000):
    res_type = random.choice(['会议室', '工位'])
    if res_type == '会议室':
        res_id = random.randint(1, NUM_ROOMS)
    else:
        res_id = random.randint(1, NUM_SEATS)
    usage_date = fake.date_between(start_date=START_DATE, end_date=END_DATE)
    h = random.randint(8, 20)
    m = random.randint(0, 59)
    usage_dt = datetime.combine(usage_date, datetime.min.time()) + timedelta(hours=h, minutes=m)
    occupancy = round(random.uniform(0.2, 1.0) * 100, 1)
    resource_rows.append({
        'usage_id': _ + 1,
        'resource_id': res_id,
        'type': res_type,
        'usage_time': usage_dt.strftime('%Y-%m-%d %H:%M:%S'),
        'occupancy_rate': occupancy
    })
    if (_ + 1) % 200000 == 0:
        print(f"   已生成 {_+1} 条...")
df_res = pd.DataFrame(resource_rows)
df_res.to_csv(os.path.join(OUTPUT_DIR, 'resource_usage.csv'), index=False)
print(f"   完成，共 {len(df_res)} 条")

print("\n✅ 所有模拟数据已生成至 项目根目录/data/ 目录。")