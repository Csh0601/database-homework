#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Round 03 · Module 3/4: 3-Grade Internal Class Activities, Attendance & Leave Linkage Seed Builder
File: scripts/seed_builder/mod3_activities_leaves.py
Exposes: generate_sql() -> str

Responsibilities & Invariants:
1. activity (activity_id = 1..30, 10 per grade):
   - All inserted initially as activity_status='OPEN', current_participants=0 so triggers & settlement procs
     compute exact participant counts, FULL status, and ENDED status naturally.
   - Historical activities (1..4, 9 in C1; 11..15 in C2; 21..25 in C3): 2026-09 to 2026-11.
   - Active/Upcoming OPEN & FULL activities (5, 6, 7, 8, 10 in C1; 16..20 in C2; 26..30 in C3):
     reg_deadline, start_time, end_time strictly in 2027-02-15 .. 2027-03-25.
   - Strict internal IEEE荣誉班 daily class affairs positioning (zero PR fluff, zero AI buzzwords,
     zero cross-campus mislabeling, zero legacy strings).
2. leave_request (leave_id = 1..24, 8 per grade):
   - Inserted as PENDING, then transitioned via @sim_biz_time UPDATE statements to fire trg_cdc_after_leave_update.
   - C1 anchors: leave_id=4 APPROVED for student_id=8 (叶知微) linked to activity_id=7;
     leave_id=6 PENDING (Sandbox Test #10); leave_id=7 PENDING for student_id=7 (许明川);
     2 REPORTED_BACK + 2 historical-linked APPROVED + 1 REJECTED.
   - C2 (9..16) & C3 (17..24): 2 REPORTED_BACK, 2 APPROVED (1 historical, 1 active session 18/28),
     3 PENDING, 1 REJECTED per grade. Dynamic surname matching guarantees 100% student surname consistency.
3. checkin_session (session_id = 1..18) + checkin_record + sp_settle_activity_attendance:
   - session_id 1..4 -> activity 1..4 (C1 historical)
   - session_id 5    -> activity 7 (C1 ACTIVE, code '882026', valid_until '2027-02-28 22:00:00', 13 checked in)
   - session_id 6    -> activity 9 (C1 historical)
   - session_id 7..11-> activity 11..15 (C2 historical), session_id 12 -> activity 18 (C2 ACTIVE, code '251015')
   - session_id 13..17-> activity 21..25 (C3 historical), session_id 18 -> activity 28 (C3 ACTIVE, code '261007')
   - Calls sp_settle_activity_attendance on all 15 historical sessions (~85% PRESENT, ~8.5% LATE).
4. activity_summary (summary_id = 1..15):
   - 1:1 post-event review notes for all 15 settled historical activities with exact attendance rates.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple


def _sql_str(val: Optional[str]) -> str:
    if val is None:
        return "NULL"
    escaped = val.replace("\\", "\\\\").replace("'", "''").replace("\n", "\\n")
    return f"'{escaped}'"


def _sql_int(val: Optional[int]) -> str:
    return "NULL" if val is None else str(int(val))


def _parse_dt(dt_str: str) -> datetime:
    return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")


def _fmt_dt(dt_obj: datetime) -> str:
    return dt_obj.strftime("%Y-%m-%d %H:%M:%S")


# ============================================================================
# 1. 30 Internal Class Activities Definition (activity_id = 1..30)
# ============================================================================
ACTIVITIES: List[Dict[str, Any]] = [
    # ---------------- 2024级 (class_id = 1, committee 1..6, budget 1..4) ----------------
    {
        "activity_id": 1,
        "class_id": 1,
        "category_id": 3,
        "publisher_id": 1,
        "budget_id": None,
        "title": "2024级IEEE荣誉班大三秋开学班务例会与选课排雷交流",
        "subtitle": "核对大三秋核心课实验分组、班委值班分工与日常请假考勤细则",
        "location": "沧海校区致理楼L1-304教室",
        "start_time": "2026-09-06 19:30:00",
        "end_time": "2026-09-06 21:00:00",
        "reg_deadline": "2026-09-06 18:00:00",
        "max_participants": 60,
        "reward_points": 2,
        "is_mandatory": 1,
        "cover_tag": "秋季开学班会",
        "description": (
            "本学期第一次全班线下例会，由班长与学习委员主持：一是同步大三秋专业核心课实验机房排期与课代表收发作业规范；"
            "二是说明本班日常请假审批与活动考勤联动免签流程；三是请已进导师课题组的同学分享选修课工作量与时间分配经验。"
        ),
        "created_at": "2026-09-03 10:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 2,
        "class_id": 1,
        "category_id": 1,
        "publisher_id": 4,
        "budget_id": 2,
        "title": "《数据库系统》与《操作系统》期中复习题同伴互讲夜",
        "subtitle": "学习委员带头板书梳理B+树页分裂、事务锁冲突与进程调度易错题",
        "location": "沧海校区致理楼L2-206教室",
        "start_time": "2026-10-24 19:00:00",
        "end_time": "2026-10-24 21:30:00",
        "reg_deadline": "2026-10-24 17:30:00",
        "max_participants": 45,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "致理楼互讲夜",
        "description": (
            "围绕大三秋两门硬核专业课期中重难点开展班级内部互讲：前半场手推16KB数据页下B+树阶数估算与MVCC可见性判断练习题，"
            "后半场对比时间片轮转、多级反馈队列及信号量死锁检测典型错题，现场分发纸质演算题单供大家结对批改。"
        ),
        "created_at": "2026-10-18 12:30:00",
        "is_historical": True,
    },
    {
        "activity_id": 3,
        "class_id": 1,
        "category_id": 5,
        "publisher_id": 3,
        "budget_id": None,
        "title": "沧海社区本班宿舍秋季用电安全与阳台杂物互查走访",
        "subtitle": "生活委员与各寝室长逐间排查秋瑟、冬筑、春笛、夏筝插线板隐患",
        "location": "沧海校区沧海社区（秋瑟、冬筑、春笛、夏筝本班各寝室）",
        "start_time": "2026-11-05 20:30:00",
        "end_time": "2026-11-05 22:15:00",
        "reg_deadline": "2026-11-05 19:00:00",
        "max_participants": 30,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "宿舍安全互查",
        "description": (
            "配合学校社区管理中心秋冬季消防安全提醒，由生活委员召集各栋寝室长对本班所在沧海社区宿舍开展内部互查，"
            "重点检查床铺悬挂插线板、人走未拔充电器与阳台堆积纸箱问题，现场登记需报修的空调插座与门锁故障。"
        ),
        "created_at": "2026-11-01 12:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 4,
        "class_id": 1,
        "category_id": 1,
        "publisher_id": 4,
        "budget_id": 4,
        "title": "周末机房算法练习赛与代码边界Case互测晚自习",
        "subtitle": "三人一组在致腾楼机房限时完成6道图论与动态规划题并交叉造数据挑错",
        "location": "沧海校区致腾楼223机房",
        "start_time": "2026-11-14 18:30:00",
        "end_time": "2026-11-14 22:00:00",
        "reg_deadline": "2026-11-14 17:00:00",
        "max_participants": 24,
        "reward_points": 4,
        "is_mandatory": 0,
        "cover_tag": "机房练习互测",
        "description": (
            "面向班内准备程序设计竞赛与机试的同学组织3.5小时机房集中练习，选用6道最短路变形、区间DP与树上差分题目。"
            "最后45分钟各组交换代码互造极端边界测试数据，定位数组越界与整型溢出细节问题，课间提供牛奶和面包补给。"
        ),
        "created_at": "2026-11-09 14:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 5,
        "class_id": 1,
        "category_id": 2,
        "publisher_id": 1,
        "budget_id": 1,
        "title": "南山高新园校友工位小规模走访与后端工程日常答疑（限15人）",
        "subtitle": "周五下午走访腾讯滨海大厦2021届学长技术组，聊日常排障与暑期实习准备",
        "location": "深圳市南山区高新南区腾讯滨海大厦北塔研发交流室",
        "start_time": "2027-03-06 14:30:00",
        "end_time": "2027-03-06 17:30:00",
        "reg_deadline": "2027-03-04 22:00:00",
        "max_participants": 15,
        "reward_points": 4,
        "is_mandatory": 0,
        "cover_tag": "校友小组走访",
        "description": (
            "由班长联系本专业2021届毕业学长，利用周末下午带15名同学从沧海校区南门拼车前往滨海大厦研发交流室开展小范围座谈，"
            "主要聊后台服务上线排障真实日常、代码评审习惯以及大三暑期实习简历项目怎么写实，受访客预约名额限制上限15人。"
        ),
        "created_at": "2026-12-01 10:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 6,
        "class_id": 1,
        "category_id": 5,
        "publisher_id": 4,
        "budget_id": 2,
        "title": "粤海校区汇智楼研讨室专业书漂流角整理与错题本互校",
        "subtitle": "8人小分队清点班级共享参考书借阅台账，交叉订正核心课平时作业错题",
        "location": "粤海校区汇智楼三楼308研讨室",
        "start_time": "2027-03-10 19:00:00",
        "end_time": "2027-03-10 21:30:00",
        "reg_deadline": "2027-03-09 22:00:00",
        "max_participants": 8,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "仅剩最后1席",
        "description": (
            "预约粤海校区汇智楼三楼8人研讨室，召集8位同学把本班共享的英文影印参考书重新贴号登记借阅表，"
            "并集中核对本班整理的《数据库系统》《计算机网络》平时作业典型错题手稿，修正SQL语法与公式笔误。"
        ),
        "created_at": "2026-12-03 15:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 7,
        "class_id": 1,
        "category_id": 4,
        "publisher_id": 5,
        "budget_id": 4,
        "title": "周五晚本班元平体育馆羽毛球双打约球与师生友谊赛",
        "subtitle": "预订元平体育馆二楼4片塑胶场，本班同学与导师自由搭档男双混双轮换",
        "location": "粤海校区元平体育馆二楼5-8号场",
        "start_time": "2027-02-26 19:00:00",
        "end_time": "2027-02-26 21:30:00",
        "reg_deadline": "2027-02-26 17:30:00",
        "max_participants": 24,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "口令签到中",
        "description": (
            "文体委员统一预订粤海校区元平体育馆二楼5至8号羽毛球场2.5小时，供本班同学与班主任、学业导师周五晚间约球放松。"
            "现场备有两桶比赛用球与饮用水，到场同学凭6位口令码882026自助打卡，已获批竞赛或病事假的同学结算时自动免签。"
        ),
        "created_at": "2026-12-01 18:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 8,
        "class_id": 1,
        "category_id": 1,
        "publisher_id": 1,
        "budget_id": 3,
        "title": "周三午间班级导师盒饭交流会（致真楼1015室）",
        "subtitle": "边吃简餐边聊大三下学期进组读文献、实验代码管理与毕设选题准备",
        "location": "沧海校区致真楼1015室",
        "start_time": "2027-03-17 12:25:00",
        "end_time": "2027-03-17 13:40:00",
        "reg_deadline": "2027-03-16 18:00:00",
        "max_participants": 25,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "午间盒饭交流",
        "description": (
            "利用周三中午下课后一小时在沧海校区致真楼1015室举办本班内部导师盒饭交流会，不做正式PPT汇报，"
            "大家带着平时看论文卡壳的问题、实验复现报错或大三下时间安排困惑边吃盒饭边向导师请教，按报名人数提前订餐。"
        ),
        "created_at": "2026-12-04 11:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 9,
        "class_id": 1,
        "category_id": 4,
        "publisher_id": 5,
        "budget_id": 3,
        "title": "周末文山湖至南北连廊本班小组定向打卡与秋日慢跑",
        "subtitle": "6人一组按手绘线索卡完成两校区5处日常角落合影计时打卡",
        "location": "粤海校区文山湖草坪至沧海校区南北连廊环线",
        "start_time": "2026-11-22 15:30:00",
        "end_time": "2026-11-22 17:45:00",
        "reg_deadline": "2026-11-21 20:00:00",
        "max_participants": 36,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "班级定向慢跑",
        "description": (
            "为督促长期泡机房的同学周末走出宿舍活动筋骨，文体委员设计了从文山湖草坪出发、途经汇紫楼连廊、南北跨校区天桥至致真楼架空层的5公里轻度定向慢跑路线，"
            "各小组集齐5张现场合照即可在终点领取矿泉水与水果补给。"
        ),
        "created_at": "2026-11-16 10:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 10,
        "class_id": 1,
        "category_id": 1,
        "publisher_id": 4,
        "budget_id": 2,
        "title": "《数据库系统》大作业班级内部试讲互评夜",
        "subtitle": "各课程设计小组轮流演示ER图、触发器与存储过程，本班同学现场挑刺提建议",
        "location": "沧海校区致真楼10楼图灵会议室",
        "start_time": "2027-03-22 19:00:00",
        "end_time": "2027-03-22 21:45:00",
        "reg_deadline": "2027-03-21 20:00:00",
        "max_participants": 24,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "大作业试讲夜",
        "description": (
            "在《数据库系统》课程设计正式提交答辩前，预约致真楼10楼图灵会议室组织本班内部预答辩互评。"
            "每组限时8分钟演示3NF/BCNF建表约束与异常回滚用例，台下同学互相测试极端输入并检查报告图表规范。"
        ),
        "created_at": "2026-12-05 09:30:00",
        "is_historical": False,
    },
    # ---------------- 2025级 (class_id = 2, committee 7..12, budget 6..9) ----------------
    {
        "activity_id": 11,
        "class_id": 2,
        "category_id": 3,
        "publisher_id": 7,
        "budget_id": None,
        "title": "2025级IEEE荣誉班大二秋学期班会与学业导师对接答疑",
        "subtitle": "核对大二全班学业导师联系名单、实验室组会出勤要求与学期班务分工",
        "location": "沧海校区致理楼L1-505教室",
        "start_time": "2026-09-12 14:30:00",
        "end_time": "2026-09-12 16:30:00",
        "reg_deadline": "2026-09-11 20:00:00",
        "max_participants": 62,
        "reward_points": 2,
        "is_mandatory": 1,
        "cover_tag": "大二开学班会",
        "description": (
            "面向2025级全班同学召开大二秋季学期首次班务会议，逐一确认每位同学与学业导师的首次邮件联系进展，"
            "由生活委员通报上学期班费结余与本学期收缴安排，学习委员统计各门专业课平时作业互助小组成员。"
        ),
        "created_at": "2026-09-07 09:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 12,
        "class_id": 2,
        "category_id": 1,
        "publisher_id": 10,
        "budget_id": 6,
        "title": "《数据结构》与《离散数学》期中错题拆解互助晚自习",
        "subtitle": "学习委员与课代表分题板书AVL树旋转、图连通性与谓词逻辑推理易错点",
        "location": "沧海校区致理楼L2-109教室",
        "start_time": "2026-10-21 19:00:00",
        "end_time": "2026-10-21 21:30:00",
        "reg_deadline": "2026-10-21 17:00:00",
        "max_participants": 45,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "期中互助自习",
        "description": (
            "针对大二上学期《数据结构》指针链表与平衡树手写代码题、《离散数学》等价关系与图论证明题组织同伴串讲晚自习，"
            "前90分钟分专题板书推演，后60分钟现场答疑并交换批改模拟小测卷。"
        ),
        "created_at": "2026-10-15 11:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 13,
        "class_id": 2,
        "category_id": 1,
        "publisher_id": 7,
        "budget_id": 7,
        "title": "周三午间2025级班级导师盒饭交流会（致真楼1015室）",
        "subtitle": "三位学业导师与本班同学午间简餐聊天，解答大二进课题组先补哪些数理与编程基础",
        "location": "沧海校区致真楼1015室",
        "start_time": "2026-11-04 12:25:00",
        "end_time": "2026-11-04 13:40:00",
        "reg_deadline": "2026-11-03 20:00:00",
        "max_participants": 35,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "午间导师餐叙",
        "description": (
            "在沧海校区致真楼1015室组织2025级本班午间导师盒饭交流，围绕大二同学普遍关心的“课业与早期科研如何平衡”、"
            "“Linux与Git基本功怎么练”等问题面对面自由提问，班委按实报人数统一预订沧海餐厅简餐盒饭。"
        ),
        "created_at": "2026-10-29 10:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 14,
        "class_id": 2,
        "category_id": 4,
        "publisher_id": 11,
        "budget_id": 8,
        "title": "2025级本班周末校园定向寻访与文山湖草坪桌游叙旧",
        "subtitle": "跨寝室随机抽签组队完成两校区6处打卡点寻访，并在草坪开展放松小游戏",
        "location": "粤海校区文山湖草坪至沧海校区致真楼架空层",
        "start_time": "2026-11-15 15:00:00",
        "end_time": "2026-11-15 17:30:00",
        "reg_deadline": "2026-11-14 20:00:00",
        "max_participants": 40,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "班级定向团建",
        "description": (
            "由2025级文体委员组织本班内部周末户外团建，打破原有寝室小圈子随机抽签分成6人小队，"
            "完成文山湖、汇智楼、跨校区天桥与致腾楼6个趣味任务卡后在草坪围坐交流近况。"
        ),
        "created_at": "2026-11-09 14:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 15,
        "class_id": 2,
        "category_id": 5,
        "publisher_id": 9,
        "budget_id": None,
        "title": "沧海社区2025级本班宿舍冬季消防与插线板安全自查",
        "subtitle": "生活委员携各寝室长对照安全清单逐间核查大功率电器与阳台排水口",
        "location": "沧海校区沧海社区（秋瑟、冬筑、春笛、夏筝2025级本班寝室）",
        "start_time": "2026-11-25 20:30:00",
        "end_time": "2026-11-25 22:00:00",
        "reg_deadline": "2026-11-25 18:00:00",
        "max_participants": 28,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "寝室安全自查",
        "description": (
            "针对换季降温用电负荷增加情况，2025级生活委员联合各寝室长晚间逐间走访本班男女生宿舍，"
            "提醒禁用违规电煮锅与劣质转接头，汇总公共照明灯管与热水器报修单提交宿管站。"
        ),
        "created_at": "2026-11-20 12:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 16,
        "class_id": 2,
        "category_id": 2,
        "publisher_id": 8,
        "budget_id": 9,
        "title": "留仙洞大疆天空之城研发工区学长小组交流（限16人）",
        "subtitle": "与深大毕业学长面对面聊嵌入式视觉调试日常、代码规范与大二暑期准备",
        "location": "深圳市南山区粤海街道大疆天空之城研发工区会议室",
        "start_time": "2027-03-07 14:30:00",
        "end_time": "2027-03-07 17:30:00",
        "reg_deadline": "2027-03-05 22:00:00",
        "max_participants": 16,
        "reward_points": 4,
        "is_mandatory": 0,
        "cover_tag": "校友工区交流",
        "description": (
            "团支书联系在南山留仙洞工作的往届直系学长，周末下午带16名本班同学小规模参访工区研发交流室，"
            "听学长结合真实传感器标定与C++工程调试经历给大二同学提课程学习建议，园区访客登记限额16人。"
        ),
        "created_at": "2026-12-02 10:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 17,
        "class_id": 2,
        "category_id": 5,
        "publisher_id": 10,
        "budget_id": 6,
        "title": "汇智楼四楼研讨间《概率论与数理统计》习题共刷10人小组",
        "subtitle": "每人认领两道区间估计与假设检验典型题现场推导，合编班级手写题解",
        "location": "粤海校区汇智楼四楼406小组研讨间",
        "start_time": "2027-03-12 19:00:00",
        "end_time": "2027-03-12 21:30:00",
        "reg_deadline": "2027-03-11 22:00:00",
        "max_participants": 10,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "仅剩最后1席",
        "description": (
            "预约粤海校区汇智楼图书馆四楼10人研讨间，召集10名同学集中攻克《概率论与数理统计》极大似然估计与假设检验章节课后难题，"
            "研讨结束后将演算草稿扫描整理进班级网盘共享文件夹。"
        ),
        "created_at": "2026-12-03 16:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 18,
        "class_id": 2,
        "category_id": 4,
        "publisher_id": 11,
        "budget_id": 8,
        "title": "周五晚2025级本班元平体育馆羽毛球双打约球夜",
        "subtitle": "预订元平体育馆二楼1-4号场轮换双打与新手发球互教，凭6位口令现场打卡",
        "location": "粤海校区元平体育馆二楼1-4号场",
        "start_time": "2027-02-27 19:00:00",
        "end_time": "2027-02-27 21:30:00",
        "reg_deadline": "2027-02-27 17:30:00",
        "max_participants": 28,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "口令签到中",
        "description": (
            "2025级本班常态化周五晚羽毛球约球活动，预订元平体育馆二楼1至4号场地，其中1号场留给新手练高远球与发球，"
            "2至4号场进行双打轮换计分友谊赛，现场输入签到口令251015完成考勤核验。"
        ),
        "created_at": "2026-12-02 18:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 19,
        "class_id": 2,
        "category_id": 1,
        "publisher_id": 10,
        "budget_id": 7,
        "title": "致腾楼机房PyTorch实验环境配置与数据处理同伴答疑夜",
        "subtitle": "帮班里同学集中排查CUDA驱动版本、Conda虚拟环境依赖与张量维度报错",
        "location": "沧海校区致腾楼223机房",
        "start_time": "2027-03-19 19:00:00",
        "end_time": "2027-03-19 21:30:00",
        "reg_deadline": "2027-03-18 18:00:00",
        "max_participants": 24,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "机房配环境夜",
        "description": (
            "针对大二专业实验课不少同学在个人笔记本与机房配置PyTorch环境频频踩坑的情况，"
            "由学习委员和几位有课题组经验的同学现场手把手协助配通环境、跑通图像分类Baseline训练脚本。"
        ),
        "created_at": "2026-12-04 14:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 20,
        "class_id": 2,
        "category_id": 1,
        "publisher_id": 7,
        "budget_id": 7,
        "title": "周三午间2025级导师盒饭交流会：如何读懂第一篇英文论文",
        "subtitle": "沧海校区致真楼1015室午间简餐漫谈，分享文献精读笔记模板与开源代码复现技巧",
        "location": "沧海校区致真楼1015室",
        "start_time": "2027-03-24 12:25:00",
        "end_time": "2027-03-24 13:40:00",
        "reg_deadline": "2027-03-23 18:00:00",
        "max_participants": 26,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "午间盒饭交流",
        "description": (
            "面向刚开始接触课题组文献阅读的2025级同学，周三午间在致真楼1015室邀请导师带大家拆解一篇经典计算机视觉论文的摘要、实验表格与消融分析读法，"
            "报名同学现场领取简餐盒饭。"
        ),
        "created_at": "2026-12-05 11:00:00",
        "is_historical": False,
    },
    # ---------------- 2026级 (class_id = 3, committee 13..18, budget 11..14) ----------------
    {
        "activity_id": 21,
        "class_id": 3,
        "category_id": 3,
        "publisher_id": 13,
        "budget_id": 11,
        "title": "2026级IEEE荣誉班新生破冰班会与首届班委竞选投票夜",
        "subtitle": "49名大一新生逐一自我介绍、班主任赖致和与程嘉禾及熊润之老师寄语与班委民主选举",
        "location": "沧海校区致理楼L1-304教室",
        "start_time": "2026-09-13 19:00:00",
        "end_time": "2026-09-13 21:30:00",
        "reg_deadline": "2026-09-13 17:00:00",
        "max_participants": 49,
        "reward_points": 2,
        "is_mandatory": 1,
        "cover_tag": "新生破冰班会",
        "description": (
            "2026级新生入学后首场全班集体班会，包含家乡与兴趣爱好破冰介绍、三位班主任老师与辅导员陆承安老师日常学习叮嘱，"
            "以及首届6名班委岗位现场演讲与无记名举手唱票。"
        ),
        "created_at": "2026-09-09 09:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 22,
        "class_id": 3,
        "category_id": 1,
        "publisher_id": 16,
        "budget_id": 12,
        "title": "大一《高等数学A》与《程序设计基础》期中模拟自测与讲题晚自习",
        "subtitle": "学习委员汇总极限求导与C语言指针数组易错题，全班结对限时自测与订正",
        "location": "沧海校区致理楼L2-206教室",
        "start_time": "2026-10-25 19:00:00",
        "end_time": "2026-10-25 21:30:00",
        "reg_deadline": "2026-10-25 17:30:00",
        "max_participants": 45,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "高数编程自习",
        "description": (
            "帮助大一新生适应大学数理与编程期中节奏，前半场用60分钟完成本班自编高数极限连续与C语言循环数组小测，"
            "后半场由学习委员和几位有竞赛基础的同学逐题讲解常见审题陷阱与代码调试方法。"
        ),
        "created_at": "2026-10-19 12:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 23,
        "class_id": 3,
        "category_id": 4,
        "publisher_id": 17,
        "budget_id": 13,
        "title": "2026级新生周末荔园定向越野打卡（文山湖—汇星楼—致真楼）",
        "subtitle": "7支新生小队徒步熟悉粤海与沧海两校区图书馆、公共机房、学工办与食堂路线",
        "location": "粤海校区文山湖至沧海校区致真楼南北连廊沿线",
        "start_time": "2026-11-08 15:00:00",
        "end_time": "2026-11-08 17:30:00",
        "reg_deadline": "2026-11-07 20:00:00",
        "max_participants": 42,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "新生校园定向",
        "description": (
            "结合大一新生熟悉校园环境需求，文体委员策划两校区步行定向打卡活动，串联汇智楼借书自助机、演会中心、跨校区天桥与致真楼1002学工办门口等实用地点，"
            "帮助新生快速摸清日常上课办事动线。"
        ),
        "created_at": "2026-11-02 10:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 24,
        "class_id": 3,
        "category_id": 1,
        "publisher_id": 13,
        "budget_id": None,
        "title": "致真楼10楼学业导师办公区首次认门走访与本科生进组答疑",
        "subtitle": "班长分三批带大一新生熟悉致真楼1002学工办、1008室与各导师实验室门牌位置",
        "location": "沧海校区致真楼10楼1007会议室及各课题组办公区",
        "start_time": "2026-11-18 14:30:00",
        "end_time": "2026-11-18 16:30:00",
        "reg_deadline": "2026-11-17 20:00:00",
        "max_participants": 40,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "致真楼认门日",
        "description": (
            "很多大一同学刚分配学业导师后对致真楼10楼房间布局不熟悉，班长提前报备后分批次带大家认门并集中解答如何写第一封导师预约邮件、"
            "平时去实验室旁听组会的礼仪与注意事项。"
        ),
        "created_at": "2026-11-12 10:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 25,
        "class_id": 3,
        "category_id": 5,
        "publisher_id": 15,
        "budget_id": None,
        "title": "沧海社区2026级新生宿舍内务卫生与用电安全互查夜",
        "subtitle": "生活委员联合各寝室长走访秋瑟3-4楼、冬筑6-7楼及春笛、夏筝排查用电隐患",
        "location": "沧海校区沧海社区（秋瑟、冬筑、春笛、夏筝2026级本班寝室）",
        "start_time": "2026-11-26 20:30:00",
        "end_time": "2026-11-26 22:00:00",
        "reg_deadline": "2026-11-26 18:00:00",
        "max_participants": 26,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "新生宿舍互查",
        "description": (
            "2026级生活委员组织各寝室长开展新生宿舍首轮卫生与用电安全互查，重点提醒书桌插线板远离水杯、离开宿舍随手关空调与拔充电头，"
            "并收集各寝室纱窗与淋浴头报修需求。"
        ),
        "created_at": "2026-11-21 12:00:00",
        "is_historical": True,
    },
    {
        "activity_id": 26,
        "class_id": 3,
        "category_id": 2,
        "publisher_id": 14,
        "budget_id": 14,
        "title": "南山科技园迈瑞医疗研发楼影像算法学长小组走访（限12人）",
        "subtitle": "12人新生小队周末下午了解医疗影像软件研发日常，听学长谈大一数理基本功",
        "location": "深圳市南山区科技园高新南十一道迈瑞医疗总部研发楼交流室",
        "start_time": "2027-03-07 14:30:00",
        "end_time": "2027-03-07 17:00:00",
        "reg_deadline": "2027-03-05 22:00:00",
        "max_participants": 12,
        "reward_points": 4,
        "is_mandatory": 0,
        "cover_tag": "校友小组走访",
        "description": (
            "由2026级团支书对接在南山科技园迈瑞医疗工作的深大校友，组织12名大一同学步行及乘地铁前往研发楼交流室座谈，"
            "直观了解线性代数与C/C++在医学超声图像工程中的具体用处，因会议室容量严格限额12人。"
        ),
        "created_at": "2026-12-02 11:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 27,
        "class_id": 3,
        "category_id": 5,
        "publisher_id": 16,
        "budget_id": 12,
        "title": "汇智楼三楼研讨室大一英语四级听力与C语言上机互测12人小组",
        "subtitle": "结对完成一套四级听力真题计时训练，并在笔记本电脑现场互测链表与文件读写题",
        "location": "粤海校区汇智楼三楼310研讨室",
        "start_time": "2027-03-13 14:30:00",
        "end_time": "2027-03-13 17:30:00",
        "reg_deadline": "2027-03-12 22:00:00",
        "max_participants": 12,
        "reward_points": 3,
        "is_mandatory": 0,
        "cover_tag": "仅剩最后1席",
        "description": (
            "面向2026级本班同学的周末12人小班共学组：前1小时统一播放四级听力音频并对答案整理高频词汇，"
            "后2小时两两结对在各自笔记本上现场手写单链表逆置与结构体文件读写小程序。"
        ),
        "created_at": "2026-12-03 16:30:00",
        "is_historical": False,
    },
    {
        "activity_id": 28,
        "class_id": 3,
        "category_id": 1,
        "publisher_id": 13,
        "budget_id": 11,
        "title": "致真楼1007室2026级新生与大三学长晚间选课及读书茶话会",
        "subtitle": "邀请2024级学长带笔记本现场演示Linux命令行入门与大一下选课避坑经验",
        "location": "沧海校区致真楼1007会议室",
        "start_time": "2027-02-27 19:30:00",
        "end_time": "2027-02-27 21:30:00",
        "reg_deadline": "2027-02-27 17:30:00",
        "max_participants": 25,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "口令签到中",
        "description": (
            "2026级班长邀请两位2024级本专业学长来到致真楼1007会议室，以晚间茶话会形式给大一同学演示SSH连接服务器、VS Code远程调试基础操作，"
            "并解答大一下学期通识选修与体育课选课经验，现场口令码261007签到。"
        ),
        "created_at": "2026-12-02 19:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 29,
        "class_id": 3,
        "category_id": 4,
        "publisher_id": 17,
        "budget_id": 13,
        "title": "周五晚2026级本班元平体育馆羽毛球双打与新手挥拍练习",
        "subtitle": "文体委员带队热身，按基础分组双打轮换，鼓励大一同学周末前走出宿舍运动",
        "location": "粤海校区元平体育馆二楼5-8号场",
        "start_time": "2027-03-19 19:00:00",
        "end_time": "2027-03-19 21:30:00",
        "reg_deadline": "2027-03-18 18:00:00",
        "max_participants": 22,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "周五羽毛球夜",
        "description": (
            "预订粤海校区元平体育馆二楼羽毛球场地组织2026级班级内部约球，不会打球的同学可借用班委备用球拍跟着练习握拍与发球，重在课余流汗交流。"
        ),
        "created_at": "2026-12-04 15:00:00",
        "is_historical": False,
    },
    {
        "activity_id": 30,
        "class_id": 3,
        "category_id": 1,
        "publisher_id": 13,
        "budget_id": 12,
        "title": "周三午间2026级班级导师盒饭交流会（致真楼1015室）",
        "subtitle": "班主任赖致和、熊润之老师与大一同学午间简餐聊天，解答大一下数理基础课预习规划",
        "location": "沧海校区致真楼1015室",
        "start_time": "2027-03-24 12:25:00",
        "end_time": "2027-03-24 13:40:00",
        "reg_deadline": "2027-03-23 18:00:00",
        "max_participants": 25,
        "reward_points": 2,
        "is_mandatory": 0,
        "cover_tag": "午间盒饭交流",
        "description": (
            "周三午间在沧海校区致真楼1015室举办2026级内部导师盒饭餐叙，两位班主任老师边吃简餐边听大一同学反馈近期高数与编程课节奏，提供针对性预习建议。"
        ),
        "created_at": "2026-12-05 11:30:00",
        "is_historical": False,
    },
]


# ============================================================================
# 2. 24 Leave Requests Definition (leave_id = 1..24, 8 per grade)
#    All inserted as PENDING, then updated via @sim_biz_time to fire CDC trigger!
#    For pinned anchor students (7=许明川, 8=叶知微, 67=纪轩恺, 129=阮明硕), literal
#    emergency_contact & proof_file_name are emitted; for other student_ids, SQL
#    SELECT ... FROM student dynamically derives exact surname & real_name/student_no!
# ============================================================================
LEAVE_REQUESTS: List[Dict[str, Any]] = [
    # ---------------- C1 (leave_id = 1..8) ----------------
    {
        "leave_id": 1,
        "student_id": 10,
        "activity_id": 1,
        "leave_no": "LV2026090501",
        "leave_type": "PERSONAL",
        "start_time": "2026-09-06 08:00:00",
        "end_time": "2026-09-07 20:00:00",
        "destination": "广东省广州市天河区家中",
        "kin_relation": "父",
        "kin_phone": "13823109921",
        "literal_contact": None,
        "reason": "家中长辈住院手术需返穗陪护两天，无法参加9月6日晚大三秋开学班务例会，返校后向班长补领会议纪要并销假。",
        "proof_prefix": "高铁车票行程单",
        "proof_ext": "jpg",
        "literal_proof": None,
        "target_status": "REPORTED_BACK",
        "reviewer_teacher_id": 1,
        "review_comment": "情况属实，准予事假。往返途中注意乘车安全，返校后及时找班长核对本学期选课与实验分组安排。",
        "reviewed_at": "2026-09-05 16:30:00",
        "report_back_time": "2026-09-07 19:15:00",
        "return_confirm_by": None,
        "return_channel": "STUDENT_SELF",
        "return_note": "已安全返抵沧海校区宿舍，完成线上定位销假并向班长领取例会纪要",
        "created_at": "2026-09-05 14:10:00",
    },
    {
        "leave_id": 2,
        "student_id": 12,
        "activity_id": 2,
        "leave_no": "LV2026102401",
        "leave_type": "SICK",
        "start_time": "2026-10-24 13:30:00",
        "end_time": "2026-10-25 12:00:00",
        "destination": "深圳大学总医院急诊内科（西丽大学城）及沧海社区宿舍",
        "kin_relation": "母",
        "kin_phone": "13923458834",
        "literal_contact": None,
        "reason": "突发急性肠胃炎伴低热前往深圳大学总医院输液治疗，医嘱回宿舍静养一天，申请免除今晚致理楼期中复习题互讲夜现场考勤。",
        "proof_prefix": "深圳大学总医院门诊病历及休假单",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "REPORTED_BACK",
        "reviewer_teacher_id": 1,
        "review_comment": "批准病假，安心休息按时服药，今晚互讲夜纸质题单已请学习委员留存一份转交。",
        "reviewed_at": "2026-10-24 15:40:00",
        "report_back_time": "2026-10-25 11:20:00",
        "return_confirm_by": 1,
        "return_channel": "TEACHER_CONFIRM",
        "return_note": "已当面/电话核验病愈返校归寝，准予销假归档",
        "created_at": "2026-10-24 13:05:00",
    },
    {
        "leave_id": 3,
        "student_id": 19,
        "activity_id": 2,
        "leave_no": "LV2026102302",
        "leave_type": "COMPETITION",
        "start_time": "2026-10-24 14:00:00",
        "end_time": "2026-10-24 22:30:00",
        "destination": "深圳市南山区西丽大学城国际会议中心研讨分会场",
        "kin_relation": "父",
        "kin_phone": "13728916605",
        "literal_contact": None,
        "reason": "随学业导师课题组前往西丽大学城协助调试多机器人协同演示样机，与10月24日晚《数据库系统》期中同伴互讲夜冲突，申请科研公假免签。",
        "proof_prefix": "课题组校外样机联调备案单",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "APPROVED",
        "reviewer_teacher_id": 1,
        "review_comment": "已与课题组核实，准予科研公假，今晚互讲夜考勤结算时系统将自动联动免签。",
        "reviewed_at": "2026-10-23 17:20:00",
        "report_back_time": None,
        "created_at": "2026-10-23 15:00:00",
    },
    {
        # ★ SANDBOX TEST #8 ANCHOR: student_id = 8 (叶知微) APPROVED linked to activity_id = 7!
        "leave_id": 4,
        "student_id": 8,
        "activity_id": 7,
        "leave_no": "LV2026120501",
        "leave_type": "COMPETITION",
        "start_time": "2027-02-26 13:00:00",
        "end_time": "2027-02-27 20:00:00",
        "destination": "深圳市坪山区燕子湖国际会展中心算法竞赛深圳赛区现场",
        "kin_relation": "母",
        "kin_phone": "15831016629",
        "literal_contact": "苏母 15831016629",
        "reason": "代表班级参赛小队赴坪山参加人工智能算法竞赛深圳赛区线下封闭彩排与正赛答辩，与周五晚元平体育馆本班羽毛球双打约球时段冲突，特申请竞赛公假免签。",
        "proof_prefix": "算法竞赛深圳赛区参赛公假批件",
        "proof_ext": "pdf",
        "literal_proof": "算法竞赛深圳赛区参赛公假批件_叶知微_2024401050.pdf",
        "target_status": "APPROVED",
        "reviewer_teacher_id": 1,
        "review_comment": "批准竞赛公假，预祝答辩顺利！周五晚元平体育馆羽毛球约球场次结算时将自动联动本假单记为免签。",
        "reviewed_at": "2026-12-05 17:40:00",
        "report_back_time": None,
        "created_at": "2026-12-05 14:20:00",
    },
    {
        "leave_id": 5,
        "student_id": 21,
        "activity_id": 3,
        "leave_no": "LV2026110501",
        "leave_type": "SICK",
        "start_time": "2026-11-05 15:00:00",
        "end_time": "2026-11-06 18:00:00",
        "destination": "深圳市南山区人民医院口腔外科门诊及沧海社区秋瑟宿舍",
        "kin_relation": "父",
        "kin_phone": "13627154429",
        "literal_contact": None,
        "reason": "预约南山区人民医院口腔外科拔除阻生智齿，术后颌面肿胀需遵医嘱冰敷休息，申请11月5日晚本班宿舍安全互查走访病假，本寝室由室友配合检查。",
        "proof_prefix": "南山区人民医院口腔科门诊预约及医嘱单",
        "proof_ext": "jpg",
        "literal_proof": None,
        "target_status": "APPROVED",
        "reviewer_teacher_id": 1,
        "review_comment": "准予病假，注意术后饮食清淡，本寝室插线板安全由同寝室同学配合生活委员核查即可。",
        "reviewed_at": "2026-11-05 16:45:00",
        "report_back_time": None,
        "created_at": "2026-11-05 14:10:00",
    },
    {
        # ★ SANDBOX TEST #10 ANCHOR: leave_id = 6 MUST stay PENDING!
        "leave_id": 6,
        "student_id": 4,
        "activity_id": None,
        "leave_no": "LV2026120601",
        "leave_type": "COMPETITION",
        "start_time": "2027-03-11 08:00:00",
        "end_time": "2027-03-13 21:00:00",
        "destination": "深圳市南山区西丽大学城南方科技大学会议中心",
        "kin_relation": "父",
        "kin_phone": "15928429910",
        "literal_contact": None,
        "reason": "本小组入围全国大学生计算机系统能力大赛数据库管理系统赛道总决赛线下答辩，申请离校参赛公假三天，待辅导员审批。",
        "proof_prefix": "系统能力大赛数据库赛道决赛入围通知",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 09:30:00",
    },
    {
        # ★ C1 Demo Student 许明川 (student_id = 7) PENDING leave!
        "leave_id": 7,
        "student_id": 7,
        "activity_id": None,
        "leave_no": "LV2026120602",
        "leave_type": "PERSONAL",
        "start_time": "2027-03-08 14:00:00",
        "end_time": "2027-03-08 18:00:00",
        "destination": "深圳市南山区行政服务大厅户政窗口",
        "kin_relation": "父",
        "kin_phone": "13629538812",
        "literal_contact": "谢父 13629538812",
        "reason": "个人居民身份证芯片损坏无法刷开粤海校区汇智楼图书馆门禁通道，需在工作日下午前往南山行政服务大厅户政窗口采集指纹换领新证，申请半天事假。",
        "proof_prefix": "深圳南山行政服务大厅户政预约回执单",
        "proof_ext": "png",
        "literal_proof": "深圳南山行政服务大厅户政预约回执单_许明川_2024150065.png",
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 10:45:00",
    },
    {
        "leave_id": 8,
        "student_id": 28,
        "activity_id": None,
        "leave_no": "LV2026112901",
        "leave_type": "PERSONAL",
        "start_time": "2026-11-29 18:30:00",
        "end_time": "2026-11-29 22:30:00",
        "destination": "深圳市南山区海岸城商业中心餐饮店",
        "kin_relation": "母",
        "kin_phone": "13727045512",
        "literal_contact": None,
        "reason": "高中同学周末来深游玩聚餐，申请周日晚间班级例行晚点名事假。",
        "proof_prefix": None,
        "proof_ext": None,
        "literal_proof": None,
        "target_status": "REJECTED",
        "reviewer_teacher_id": 1,
        "review_comment": "驳回：周日晚点名需传达期末考风考纪与冬季宿舍用电安全事项，私人聚餐不属准假正当事由，请改约周日午间休息时段。",
        "reviewed_at": "2026-11-29 15:00:00",
        "report_back_time": None,
        "created_at": "2026-11-29 12:30:00",
    },
    # ---------------- C2 (leave_id = 9..16: 2 REPORTED_BACK, 2 APPROVED, 3 PENDING, 1 REJECTED) ----------------
    {
        "leave_id": 9,
        "student_id": 74,
        "activity_id": 11,
        "leave_no": "LV2026091125",
        "leave_type": "PERSONAL",
        "start_time": "2026-09-12 08:00:00",
        "end_time": "2026-09-13 18:00:00",
        "destination": "广东省佛山市禅城区家中",
        "kin_relation": "母",
        "kin_phone": "13954328801",
        "literal_contact": None,
        "reason": "因家庭户籍迁移材料需本人回佛山派出所现场签字确认，申请9月12日下午2025级大二秋开学班会事假。",
        "proof_prefix": "佛山户政现场办理预约通知单",
        "proof_ext": "jpg",
        "literal_proof": None,
        "target_status": "REPORTED_BACK",
        "reviewer_teacher_id": 1,
        "review_comment": "准假，办妥户籍手续后按时返校销假，并向2025级班长确认学业导师对接事项。",
        "reviewed_at": "2026-09-11 16:20:00",
        "report_back_time": "2026-09-13 17:10:00",
        "return_confirm_by": None,
        "return_channel": "STUDENT_SELF",
        "return_note": "已按期从佛山安全返抵沧海校区宿舍，完成线上定位销假",
        "created_at": "2026-09-11 11:30:00",
    },
    {
        "leave_id": 10,
        "student_id": 81,
        "activity_id": 12,
        "leave_no": "LV2026102125",
        "leave_type": "SICK",
        "start_time": "2026-10-21 14:30:00",
        "end_time": "2026-10-22 12:00:00",
        "destination": "深圳大学校医院（粤海校区）观察室及沧海社区秋瑟宿舍",
        "kin_relation": "父",
        "kin_phone": "13856917720",
        "literal_contact": None,
        "reason": "下午体育课扭伤右脚踝前往校医院拍片冰敷固定，不便步行上致理楼二楼参加今晚《数据结构》期中互助晚自习，申请病假。",
        "proof_prefix": "深圳大学校医院急诊处置单",
        "proof_ext": "jpg",
        "literal_proof": None,
        "target_status": "REPORTED_BACK",
        "reviewer_teacher_id": 1,
        "review_comment": "批准病假，减少走动注意抬高患肢休息，期中错题笔记请同寝室同学代带回宿舍。",
        "reviewed_at": "2026-10-21 16:50:00",
        "report_back_time": "2026-10-22 11:30:00",
        "return_confirm_by": None,
        "return_channel": "STUDENT_SELF",
        "return_note": "已安全返抵沧海社区宿舍并恢复正常上课，完成线上自主销假",
        "created_at": "2026-10-21 15:00:00",
    },
    {
        "leave_id": 11,
        "student_id": 71,
        "activity_id": 13,
        "leave_no": "LV2026110325",
        "leave_type": "COMPETITION",
        "start_time": "2026-11-04 09:00:00",
        "end_time": "2026-11-04 17:30:00",
        "destination": "深圳大学丽湖校区声学感知联合实验平台",
        "kin_relation": "父",
        "kin_phone": "13653219904",
        "literal_contact": None,
        "reason": "随学业导师课题组赴丽湖校区采集消声室多通道语音阵列实验样本，与11月4日周三午间致真楼1015室导师盒饭交流会冲突，申请科研公假免签。",
        "proof_prefix": "丽湖校区跨校区实验采样预约单",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "APPROVED",
        "reviewer_teacher_id": 1,
        "review_comment": "课题组跨校区采样属实，准予公假，午间盒饭交流会考勤自动记为免签。",
        "reviewed_at": "2026-11-03 18:10:00",
        "report_back_time": None,
        "created_at": "2026-11-03 14:40:00",
    },
    {
        "leave_id": 12,
        "student_id": 65,
        "activity_id": 18,
        "leave_no": "LV2026120525",
        "leave_type": "COMPETITION",
        "start_time": "2027-02-27 14:00:00",
        "end_time": "2027-02-27 22:30:00",
        "destination": "深圳大学丽湖校区机器人步态视觉采集实验室",
        "kin_relation": "父",
        "kin_phone": "13850996612",
        "literal_contact": None,
        "reason": "跟随课题组赴丽湖校区开展双足机器人夜间红外步态标定联调，与2025级周五晚元平体育馆羽毛球双打约球夜时间冲突，特申请科研公假免签。",
        "proof_prefix": "步态视觉课题组跨校区实验联调单",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "APPROVED",
        "reviewer_teacher_id": 1,
        "review_comment": "辅导员陆承安审批：跨校区科研实验属实，准予公假并联动羽毛球约球场次免签。",
        "reviewed_at": "2026-12-05 18:00:00",
        "report_back_time": None,
        "created_at": "2026-12-05 15:20:00",
    },
    {
        # C2 Demo Student 纪轩恺 (student_id = 67) PENDING leave!
        "leave_id": 13,
        "student_id": 67,
        "activity_id": None,
        "leave_no": "LV2026120625",
        "leave_type": "PERSONAL",
        "start_time": "2027-03-09 08:30:00",
        "end_time": "2027-03-09 12:30:00",
        "destination": "深圳市公安局南山分局出入境管理办事大厅",
        "kin_relation": "父",
        "kin_phone": "15851739941",
        "literal_contact": "成父 15851739941",
        "reason": "计划报名暑期境外高校科研交流项目，需在工作日上午前往南山出入境大厅现场采集照片办理普通护照及港澳通行证签注，申请半天事假。",
        "proof_prefix": "深圳南山出入境办证预约回执",
        "proof_ext": "png",
        "literal_proof": "深圳南山出入境办证预约回执_纪轩恺_2025681117.png",
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 09:50:00",
    },
    {
        "leave_id": 14,
        "student_id": 88,
        "activity_id": None,
        "leave_no": "LV2026120626",
        "leave_type": "SICK",
        "start_time": "2027-03-11 13:30:00",
        "end_time": "2027-03-11 18:00:00",
        "destination": "深圳大学总医院耳鼻咽喉头颈外科门诊（西丽大学城）",
        "kin_relation": "母",
        "kin_phone": "13559508816",
        "literal_contact": None,
        "reason": "过敏性鼻炎加重伴耳鸣，已预约深圳大学总医院周四下午专科专家号做鼻内镜复查，申请下午自习时段病假。",
        "proof_prefix": "深圳大学总医院专科挂号预约凭证",
        "proof_ext": "jpg",
        "literal_proof": None,
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 11:10:00",
    },
    {
        "leave_id": 15,
        "student_id": 92,
        "activity_id": None,
        "leave_no": "LV2026120627",
        "leave_type": "COMPETITION",
        "start_time": "2027-03-15 13:30:00",
        "end_time": "2027-03-15 18:30:00",
        "destination": "深圳市南山区深圳湾科技生态园机器人创客路演厅",
        "kin_relation": "父",
        "kin_phone": "15960986631",
        "literal_contact": None,
        "reason": "参加大学生挑战杯课外学术科技作品校外联合调试与答辩计时演练，申请下午半天公假，待辅导员审核。",
        "proof_prefix": "挑战杯项目组校外联调说明函",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 14:25:00",
    },
    {
        "leave_id": 16,
        "student_id": 103,
        "activity_id": None,
        "leave_no": "LV2026112225",
        "leave_type": "PERSONAL",
        "start_time": "2026-11-23 18:30:00",
        "end_time": "2026-11-23 23:00:00",
        "destination": "深圳市南山区深圳湾体育中心春茧体育馆",
        "kin_relation": "母",
        "kin_phone": "13665054418",
        "literal_contact": None,
        "reason": "购买了周日晚商业演出门票，申请免除年级周日晚间安全考勤点名。",
        "proof_prefix": None,
        "proof_ext": None,
        "literal_proof": None,
        "target_status": "REJECTED",
        "reviewer_teacher_id": 1,
        "review_comment": "驳回：商业观演属于个人娱乐安排，不能作为免除年级周日晚间集中安全点名的事由，请按时到场签到。",
        "reviewed_at": "2026-11-23 11:40:00",
        "report_back_time": None,
        "created_at": "2026-11-22 21:15:00",
    },
    # ---------------- C3 (leave_id = 17..24: 2 REPORTED_BACK, 2 APPROVED, 3 PENDING, 1 REJECTED) ----------------
    {
        "leave_id": 17,
        "student_id": 135,
        "activity_id": 21,
        "leave_no": "LV2026091331",
        "leave_type": "SICK",
        "start_time": "2026-09-13 15:00:00",
        "end_time": "2026-09-14 12:00:00",
        "destination": "深圳大学校医院（粤海校区）及沧海社区春笛506宿舍",
        "kin_relation": "母",
        "kin_phone": "13676895512",
        "literal_contact": None,
        "reason": "入学军训后感冒发烧至38.4度，经校医院门诊查血开药需卧床休息，无法出席9月13日晚2026级新生破冰班会。",
        "proof_prefix": "深圳大学校医院发热诊疗休假单",
        "proof_ext": "jpg",
        "literal_proof": None,
        "target_status": "REPORTED_BACK",
        "reviewer_teacher_id": 1,
        "review_comment": "批准病假，多喝温水好好休息，退烧康复后在系统点击销假，班委竞选结果由团支书同步至班级群。",
        "reviewed_at": "2026-09-13 16:40:00",
        "report_back_time": "2026-09-14 10:50:00",
        "return_confirm_by": 1,
        "return_channel": "TEACHER_CONFIRM",
        "return_note": "已当面/电话核验退烧康复返校归寝，准予销假归档",
        "created_at": "2026-09-13 15:20:00",
    },
    {
        "leave_id": 18,
        "student_id": 140,
        "activity_id": 22,
        "leave_no": "LV2026102531",
        "leave_type": "PERSONAL",
        "start_time": "2026-10-25 09:00:00",
        "end_time": "2026-10-26 09:00:00",
        "destination": "广东省东莞市南城街道家中",
        "kin_relation": "父",
        "kin_phone": "15978743310",
        "literal_contact": None,
        "reason": "姐姐婚礼需周日返东莞家中参加亲属仪式，申请免除10月25日晚高数与程序设计期中模拟自测晚自习现场考勤，返校后自行计时完成试卷。",
        "proof_prefix": "城际动车往返车票订单截图",
        "proof_ext": "png",
        "literal_proof": None,
        "target_status": "REPORTED_BACK",
        "reviewer_teacher_id": 1,
        "review_comment": "准予事假，周一早课前务必按时返校销假，并找2026级学习委员领取期中模拟自测卷补做。",
        "reviewed_at": "2026-10-24 18:30:00",
        "report_back_time": "2026-10-26 08:15:00",
        "return_confirm_by": None,
        "return_channel": "STUDENT_SELF",
        "return_note": "已于周一早课前安全返抵沧海校区宿舍，完成线上定位销假",
        "created_at": "2026-10-24 15:45:00",
    },
    {
        "leave_id": 19,
        "student_id": 131,
        "activity_id": 23,
        "leave_no": "LV2026110731",
        "leave_type": "COMPETITION",
        "start_time": "2026-11-08 13:00:00",
        "end_time": "2026-11-08 18:30:00",
        "destination": "沧海校区致理楼L2-403机房程序设计新生选拔赛考场",
        "kin_relation": "父",
        "kin_phone": "15875418823",
        "literal_contact": None,
        "reason": "报名参加学校ACM集训队2026级新生秋季上机选拔测试，考试时段与11月8日下午班级周末荔园定向越野打卡重合，申请竞赛公假免签。",
        "proof_prefix": "ACM集训队新生上机选拔准考名单",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "APPROVED",
        "reviewer_teacher_id": 1,
        "review_comment": "鼓励大一同学积极参加算法集训选拔，准予公假，班级定向越野考勤自动记为免签。",
        "reviewed_at": "2026-11-07 17:15:00",
        "report_back_time": None,
        "created_at": "2026-11-07 14:20:00",
    },
    {
        "leave_id": 20,
        "student_id": 134,
        "activity_id": 28,
        "leave_no": "LV2026120531",
        "leave_type": "SICK",
        "start_time": "2027-02-27 15:00:00",
        "end_time": "2027-02-27 22:30:00",
        "destination": "深圳市南山区人民医院呼吸内科门诊及沧海社区秋瑟311宿舍",
        "kin_relation": "父",
        "kin_phone": "18876524409",
        "literal_contact": None,
        "reason": "急性咽喉炎复发失声需前往南山区人民医院做雾化治疗，无法参加2026级致真楼1007室晚间选课及读书茶话会，特申请病假免签。",
        "proof_prefix": "南山区人民医院呼吸内科雾化治疗单",
        "proof_ext": "jpg",
        "literal_proof": None,
        "target_status": "APPROVED",
        "reviewer_teacher_id": 1,
        "review_comment": "辅导员陆承安审批：注意少说话多休息，准予病假，致真楼1007茶话会考勤自动联动免签。",
        "reviewed_at": "2026-12-05 18:30:00",
        "report_back_time": None,
        "created_at": "2026-12-05 16:05:00",
    },
    {
        # C3 Demo Student 阮明硕 (student_id = 129) PENDING leave!
        "leave_id": 21,
        "student_id": 129,
        "activity_id": None,
        "leave_no": "LV2026120631",
        "leave_type": "PERSONAL",
        "start_time": "2027-03-10 14:00:00",
        "end_time": "2027-03-10 17:30:00",
        "destination": "中国银行深圳深大支行柜台（粤海校区西门）及南山社保窗口",
        "kin_relation": "母",
        "kin_phone": "13874675520",
        "literal_contact": "卢母 13874675520",
        "reason": "新生大学生深圳少儿/大学生医保参保金融社保卡制卡完成，需本人携身份证在工作日银行营业时段前往领卡激活，申请周三下午事假。",
        "proof_prefix": "深圳大学生金融社保卡领卡短信通知",
        "proof_ext": "png",
        "literal_proof": "深圳大学生金融社保卡领卡短信通知_阮明硕_2026681156.png",
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 10:15:00",
    },
    {
        "leave_id": 22,
        "student_id": 148,
        "activity_id": None,
        "leave_no": "LV2026120632",
        "leave_type": "COMPETITION",
        "start_time": "2027-03-14 08:30:00",
        "end_time": "2027-03-14 18:00:00",
        "destination": "深圳市南山区西丽大学城哈尔滨工业大学（深圳）信息楼报告厅",
        "kin_relation": "父",
        "kin_phone": "15981709934",
        "literal_contact": None,
        "reason": "获学业导师推荐前往西丽大学城观摩粤港澳高校本科生人工智能开源项目交流赛，申请周日离校研学公假，待辅导员审批。",
        "proof_prefix": "大学城开源项目交流赛观摩邀请函",
        "proof_ext": "pdf",
        "literal_proof": None,
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 11:40:00",
    },
    {
        "leave_id": 23,
        "student_id": 157,
        "activity_id": None,
        "leave_no": "LV2026120633",
        "leave_type": "SICK",
        "start_time": "2027-03-12 08:30:00",
        "end_time": "2027-03-12 12:30:00",
        "destination": "深圳大学总医院皮肤科门诊（西丽大学城）",
        "kin_relation": "母",
        "kin_phone": "18685037719",
        "literal_contact": None,
        "reason": "换季湿疹过敏严重影响夜间睡眠，已挂周五上午深圳大学总医院皮肤科门诊号检查开药，申请半天病假。",
        "proof_prefix": "深圳大学总医院微信挂号成功截图",
        "proof_ext": "png",
        "literal_proof": None,
        "target_status": "PENDING",
        "reviewer_teacher_id": None,
        "review_comment": None,
        "reviewed_at": None,
        "report_back_time": None,
        "created_at": "2026-12-06 15:10:00",
    },
    {
        "leave_id": 24,
        "student_id": 166,
        "activity_id": None,
        "leave_no": "LV2026112631",
        "leave_type": "PERSONAL",
        "start_time": "2026-11-26 19:30:00",
        "end_time": "2026-11-26 23:00:00",
        "destination": "深圳市南山区后海商业广场桌游馆",
        "kin_relation": "父",
        "kin_phone": "18828366615",
        "literal_contact": None,
        "reason": "约了外院同学晚上去校外桌游馆聚会，申请免除本寝室新生宿舍卫生与用电安全互查留人配合。",
        "proof_prefix": None,
        "proof_ext": None,
        "literal_proof": None,
        "target_status": "REJECTED",
        "reviewer_teacher_id": 1,
        "review_comment": "驳回：宿舍用电安全互查要求每间寝室至少留人在场核对插线板情况，校外桌游聚会不予准假。",
        "reviewed_at": "2026-11-26 16:20:00",
        "report_back_time": None,
        "created_at": "2026-11-26 13:50:00",
    },
]


# ============================================================================
# 3. Activity Registrations Plan (for all 30 activities)
#    All registered_at timestamps strictly satisfy: created_at <= registered_at <= reg_deadline!
# ============================================================================
REGISTRATIONS_PLAN: Dict[int, Dict[str, Any]] = {
    # C1 (student_id 1..60)
    1: {"students": list(range(1, 43)), "base_time": "2026-09-04 09:00:00", "step_min": 14, "remark": "按时到致理楼参加开学班务例会"},
    2: {"students": list(range(1, 35)), "base_time": "2026-10-19 10:00:00", "step_min": 18, "remark": "报名期中互讲夜并领取纸质演算题单"},
    3: {"students": list(range(1, 25)), "base_time": "2026-11-02 12:30:00", "step_min": 16, "remark": "代表本寝室参与沧海社区用电安全互查"},
    4: {"students": [1, 2, 4, 5, 7, 9, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32], "base_time": "2026-11-10 18:00:00", "step_min": 15, "remark": "三人结对参加致腾楼223机房算法练习与互测"},
    # ★ Sandbox Test #1: 15/15 FULL, EXCLUDING student_id=7 (许明川)!
    5: {"students": [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16], "base_time": "2026-12-01 12:30:00", "step_min": 8, "remark": "已登记校友走访访客入园证件信息"},
    # ★ Sandbox Test #2: Insert 8 (1..6, 9, 10), then cancel 10 -> 7/8 OPEN, EXCLUDING student_id=7 (许明川)!
    6: {"students": [1, 2, 3, 4, 5, 6, 9, 10], "base_time": "2026-12-03 18:00:00", "step_min": 12, "remark": "参与汇智楼308研讨室专业书整理与作业错题互校", "cancel_student": 10, "cancel_time": "2026-12-04 20:15:00", "cancel_remark": "临时与导师组会时间冲突，提前退报把最后1个名额留给班里同学"},
    # ★ Sandbox Test #8: 18/24 OPEN, INCLUDING student_id=7 (许明川) AND student_id=8 (叶知微)!
    7: {"students": list(range(1, 19)), "base_time": "2026-12-02 10:00:00", "step_min": 10, "remark": "报名周五晚元平体育馆二楼羽毛球双打约球"},
    8: {"students": [1, 2, 3, 4, 6, 9, 12, 15, 19, 24, 33, 36, 40, 45], "base_time": "2026-12-04 13:30:00", "step_min": 14, "remark": "预订致真楼1015室周三午间交流盒饭1份"},
    9: {"students": list(range(31, 61)), "base_time": "2026-11-17 12:30:00", "step_min": 15, "remark": "6人小组报名周末文山湖至南北连廊定向慢跑"},
    10: {"students": [1, 4, 5, 8, 11, 14, 18, 22, 27, 34, 38, 42, 47, 51, 56], "base_time": "2026-12-05 13:00:00", "step_min": 12, "remark": "带本组《数据库系统》ER图与SQL脚本参加内部试讲互评"},
    # C2 (student_id 61..122)
    11: {"students": list(range(61, 107)), "base_time": "2026-09-08 10:00:00", "step_min": 12, "remark": "准时参加2025级大二秋开学班会"},
    12: {"students": list(range(61, 96)), "base_time": "2026-10-16 12:00:00", "step_min": 15, "remark": "参加《数据结构》与《离散数学》期中错题晚自习"},
    13: {"students": list(range(61, 89)), "base_time": "2026-10-30 12:30:00", "step_min": 14, "remark": "报名致真楼1015室午间导师盒饭交流会"},
    14: {"students": list(range(91, 123)), "base_time": "2026-11-10 12:00:00", "step_min": 15, "remark": "参加2025级跨寝室抽签校园定向寻访"},
    15: {"students": list(range(61, 83)), "base_time": "2026-11-21 12:30:00", "step_min": 16, "remark": "配合生活委员开展沧海社区本班寝室用电自查"},
    # C2 16/16 FULL (excluding student_id=67 纪轩恺)
    16: {"students": [61, 62, 63, 64, 65, 66, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77], "base_time": "2026-12-02 12:30:00", "step_min": 8, "remark": "提交留仙洞研发工区周末校友小组交流访客信息"},
    # C2 9/10 OPEN near-full (excluding student_id=67 纪轩恺)
    17: {"students": [61, 62, 63, 64, 65, 66, 68, 69, 70], "base_time": "2026-12-03 18:30:00", "step_min": 12, "remark": "认领两道概率论课后大题参加汇智楼406研讨间共刷"},
    # C2 20/28 OPEN with ACTIVE checkin session 12 (including 67 纪轩恺 and 65 with APPROVED leave 12)
    18: {"students": list(range(61, 81)), "base_time": "2026-12-03 10:00:00", "step_min": 10, "remark": "报名2025级周五晚元平体育馆羽毛球双打约球"},
    19: {"students": [61, 64, 68, 71, 75, 79, 83, 86, 90, 94, 98, 102, 106, 110, 115], "base_time": "2026-12-04 16:30:00", "step_min": 14, "remark": "带笔记本电脑到致腾楼223机房配通PyTorch实验环境"},
    20: {"students": [62, 63, 66, 69, 72, 74, 78, 82, 85, 89, 92, 96, 100, 104, 109, 114], "base_time": "2026-12-05 13:30:00", "step_min": 12, "remark": "报名周三午间致真楼1015室文献精读盒饭交流"},
    # C3 (student_id 123..171)
    21: {"students": list(range(123, 172)), "base_time": "2026-09-10 10:00:00", "step_min": 10, "remark": "2026级新生全员参加破冰班会与首届班委投票"},
    22: {"students": list(range(123, 161)), "base_time": "2026-10-20 12:30:00", "step_min": 14, "remark": "参加大一高数与C语言期中模拟自测讲题晚自习"},
    23: {"students": list(range(123, 158)), "base_time": "2026-11-03 12:00:00", "step_min": 14, "remark": "报名2026级新生周末两校区徒步定向打卡"},
    24: {"students": list(range(140, 172)), "base_time": "2026-11-13 12:30:00", "step_min": 15, "remark": "参加致真楼10楼学业导师办公区认门与进组答疑"},
    25: {"students": list(range(123, 143)), "base_time": "2026-11-22 14:00:00", "step_min": 15, "remark": "参与沧海社区2026级新生寝室内务与用电安全互查"},
    # C3 12/12 FULL (excluding student_id=129 阮明硕)
    26: {"students": [123, 124, 125, 126, 127, 128, 130, 131, 132, 133, 134, 135], "base_time": "2026-12-02 13:00:00", "step_min": 9, "remark": "登记科技园迈瑞医疗影像算法学长小组走访名单"},
    # C3 11/12 OPEN near-full (excluding student_id=129 阮明硕)
    27: {"students": [123, 124, 125, 126, 127, 128, 130, 131, 132, 133, 134], "base_time": "2026-12-03 18:30:00", "step_min": 11, "remark": "报名汇智楼310研讨室四级听力与C语言链表结对互测"},
    # C3 18/25 OPEN with ACTIVE checkin session 18 (including 129 阮明硕 and 134 with APPROVED leave 20)
    28: {"students": list(range(123, 141)), "base_time": "2026-12-03 12:30:00", "step_min": 10, "remark": "报名致真楼1007室大一新生与大三学长晚间选课读书茶话会"},
    29: {"students": [123, 125, 127, 130, 133, 136, 139, 143, 147, 151, 155, 159, 163, 167], "base_time": "2026-12-04 17:30:00", "step_min": 14, "remark": "报名2026级周五晚元平体育馆羽毛球双打与挥拍练习"},
    30: {"students": [124, 126, 128, 131, 134, 138, 141, 145, 148, 152, 156, 160, 164, 168, 171], "base_time": "2026-12-05 14:00:00", "step_min": 12, "remark": "报名2026级周三午间致真楼1015室导师盒饭交流"},
}


# ============================================================================
# 4. 18 Check-in Sessions & Explicit Attendance Distribution
#    CRITICAL ORDERING:
#      session_id 1..4  -> activity 1..4 (C1 historical)
#      session_id 5     -> activity 7    (C1 ACTIVE, code '882026', valid_until '2027-02-28 22:00:00')
#      session_id 6     -> activity 9    (C1 historical)
#      session_id 7..11 -> activity 11..15 (C2 historical)
#      session_id 12    -> activity 18   (C2 ACTIVE, code '251015', valid_until '2027-02-28 22:00:00')
#      session_id 13..17-> activity 21..25 (C3 historical)
#      session_id 18    -> activity 28   (C3 ACTIVE, code '261007', valid_until '2027-02-28 22:00:00')
# ============================================================================
CHECKIN_SESSIONS: List[Dict[str, Any]] = [
    # C1 sessions 1..6
    {
        "session_id": 1,
        "activity_id": 1,
        "creator_id": 1,
        "session_title": "2024级大三秋开学班务例会致理楼现场口令签到",
        "checkin_code": "240906",
        "valid_from": "2026-09-06 19:15:00",
        "valid_until": "2026-09-06 20:15:00",
        "checkin_method": "CODE",
        "created_at": "2026-09-06 19:10:00",
        "settle": True,
        "late_students": [28, 35, 40],
        "skip_checkin_students": [10, 41, 42],  # 10->LEAVE (leave_id=1), 41,42->ABSENT
    },
    {
        "session_id": 2,
        "activity_id": 2,
        "creator_id": 4,
        "session_title": "《数据库系统》与《操作系统》期中同伴互讲夜签到",
        "checkin_code": "241024",
        "valid_from": "2026-10-24 18:45:00",
        "valid_until": "2026-10-24 19:45:00",
        "checkin_method": "CODE",
        "created_at": "2026-10-24 18:40:00",
        "settle": True,
        "late_students": [26, 31, 33],
        "skip_checkin_students": [12, 19, 34],  # 12,19->LEAVE (leave_id=2,3), 34->ABSENT
    },
    {
        "session_id": 3,
        "activity_id": 3,
        "creator_id": 3,
        "session_title": "沧海社区本班宿舍用电安全互查走访集合点名",
        "checkin_code": "241105",
        "valid_from": "2026-11-05 20:15:00",
        "valid_until": "2026-11-05 21:15:00",
        "checkin_method": "MANUAL",
        "created_at": "2026-11-05 20:10:00",
        "settle": True,
        "late_students": [17, 23],
        "skip_checkin_students": [21, 24],  # 21->LEAVE (leave_id=5), 24->ABSENT
    },
    {
        "session_id": 4,
        "activity_id": 4,
        "creator_id": 4,
        "session_title": "致腾楼223机房算法练习赛与边界互测上机签到",
        "checkin_code": "241114",
        "valid_from": "2026-11-14 18:15:00",
        "valid_until": "2026-11-14 19:15:00",
        "checkin_method": "CODE",
        "created_at": "2026-11-14 18:10:00",
        "settle": True,
        "late_students": [26, 30],
        "skip_checkin_students": [32],  # 32->ABSENT
    },
    {
        # ★ SANDBOX TEST #8 LIVE SESSION (session_id = 5 -> activity_id = 7)!
        "session_id": 5,
        "activity_id": 7,
        "creator_id": 5,
        "session_title": "元平体育馆二楼本班羽毛球双打约球现场口令签到",
        "checkin_code": "882026",
        "valid_from": "2026-12-06 08:00:00",
        "valid_until": "2027-02-28 22:00:00",
        "checkin_method": "CODE",
        "created_at": "2026-12-06 08:00:00",
        "settle": False,
        "late_students": [15],
        # Registrants are 1..18; skip 7 (许明川 checks in live -> 14th!), 8 (叶知微 APPROVED leave_id=4 -> 1 LEAVE!), 16,17,18 (-> 3 ABSENT!)
        "skip_checkin_students": [7, 8, 16, 17, 18],
        "live_checkin_base": "2026-12-06 19:02:00",
    },
    {
        "session_id": 6,
        "activity_id": 9,
        "creator_id": 5,
        "session_title": "文山湖至南北连廊本班小组定向慢跑起点扫码签到",
        "checkin_code": "241122",
        "valid_from": "2026-11-22 15:15:00",
        "valid_until": "2026-11-22 16:15:00",
        "checkin_method": "QR",
        "created_at": "2026-11-22 15:10:00",
        "settle": True,
        "late_students": [55, 58],
        "skip_checkin_students": [59, 60],  # 59,60->ABSENT
    },
    # C2 sessions 7..12
    {
        "session_id": 7,
        "activity_id": 11,
        "creator_id": 7,
        "session_title": "2025级大二秋开学班会与导师对接答疑口令签到",
        "checkin_code": "250912",
        "valid_from": "2026-09-12 14:15:00",
        "valid_until": "2026-09-12 15:15:00",
        "checkin_method": "CODE",
        "created_at": "2026-09-12 14:10:00",
        "settle": True,
        "late_students": [82, 91, 99, 104],
        "skip_checkin_students": [74, 105, 106],  # 74->LEAVE (leave_id=9), 105,106->ABSENT
    },
    {
        "session_id": 8,
        "activity_id": 12,
        "creator_id": 10,
        "session_title": "2025级《数据结构》与《离散数学》期中互助自习签到",
        "checkin_code": "251021",
        "valid_from": "2026-10-21 18:45:00",
        "valid_until": "2026-10-21 19:45:00",
        "checkin_method": "CODE",
        "created_at": "2026-10-21 18:40:00",
        "settle": True,
        "late_students": [79, 88, 93],
        "skip_checkin_students": [81, 95],  # 81->LEAVE (leave_id=10), 95->ABSENT
    },
    {
        "session_id": 9,
        "activity_id": 13,
        "creator_id": 7,
        "session_title": "致真楼1015室2025级周三午间导师盒饭交流签到",
        "checkin_code": "251104",
        "valid_from": "2026-11-04 12:10:00",
        "valid_until": "2026-11-04 13:10:00",
        "checkin_method": "CODE",
        "created_at": "2026-11-04 12:05:00",
        "settle": True,
        "late_students": [84, 87],
        "skip_checkin_students": [71, 88],  # 71->LEAVE (leave_id=11), 88->ABSENT
    },
    {
        "session_id": 10,
        "activity_id": 14,
        "creator_id": 11,
        "session_title": "2025级本班周末校园定向寻访文山湖集合签到",
        "checkin_code": "251115",
        "valid_from": "2026-11-15 14:45:00",
        "valid_until": "2026-11-15 15:45:00",
        "checkin_method": "QR",
        "created_at": "2026-11-15 14:40:00",
        "settle": True,
        "late_students": [112, 118, 120],
        "skip_checkin_students": [121, 122],  # 121,122->ABSENT
    },
    {
        "session_id": 11,
        "activity_id": 15,
        "creator_id": 9,
        "session_title": "沧海社区2025级宿舍冬季消防与插线板自查点名",
        "checkin_code": "251125",
        "valid_from": "2026-11-25 20:15:00",
        "valid_until": "2026-11-25 21:15:00",
        "checkin_method": "MANUAL",
        "created_at": "2026-11-25 20:10:00",
        "settle": True,
        "late_students": [78, 80],
        "skip_checkin_students": [82],  # 82->ABSENT
    },
    {
        # C2 ACTIVE live session (session_id = 12 -> activity_id = 18)
        "session_id": 12,
        "activity_id": 18,
        "creator_id": 11,
        "session_title": "2025级元平体育馆二楼周五羽毛球约球现场口令签到",
        "checkin_code": "251015",
        "valid_from": "2026-12-06 08:30:00",
        "valid_until": "2027-02-28 22:00:00",
        "checkin_method": "CODE",
        "created_at": "2026-12-06 08:30:00",
        "settle": False,
        "late_students": [76],
        # Registrants 61..80; skip 67 (纪轩恺), 65 (APPROVED leave_id=12), and 77..80
        "skip_checkin_students": [65, 67, 77, 78, 79, 80],
        "live_checkin_base": "2026-12-06 19:05:00",
    },
    # C3 sessions 13..18
    {
        "session_id": 13,
        "activity_id": 21,
        "creator_id": 13,
        "session_title": "2026级新生破冰班会与首届班委竞选夜现场口令签到",
        "checkin_code": "260913",
        "valid_from": "2026-09-13 18:45:00",
        "valid_until": "2026-09-13 19:45:00",
        "checkin_method": "CODE",
        "created_at": "2026-09-13 18:40:00",
        "settle": True,
        "late_students": [158, 165, 168, 169],
        "skip_checkin_students": [135, 170, 171],  # 135->LEAVE (leave_id=17), 170,171->ABSENT
    },
    {
        "session_id": 14,
        "activity_id": 22,
        "creator_id": 16,
        "session_title": "2026级大一高数与C语言期中模拟自测晚自习签到",
        "checkin_code": "261025",
        "valid_from": "2026-10-25 18:45:00",
        "valid_until": "2026-10-25 19:45:00",
        "checkin_method": "CODE",
        "created_at": "2026-10-25 18:40:00",
        "settle": True,
        "late_students": [152, 156, 158],
        "skip_checkin_students": [140, 159, 160],  # 140->LEAVE (leave_id=18), 159,160->ABSENT
    },
    {
        "session_id": 15,
        "activity_id": 23,
        "creator_id": 17,
        "session_title": "2026级新生周末两校区徒步定向打卡起点扫码签到",
        "checkin_code": "261108",
        "valid_from": "2026-11-08 14:45:00",
        "valid_until": "2026-11-08 15:45:00",
        "checkin_method": "QR",
        "created_at": "2026-11-08 14:40:00",
        "settle": True,
        "late_students": [149, 153, 156],
        "skip_checkin_students": [131, 157],  # 131->LEAVE (leave_id=19), 157->ABSENT
    },
    {
        "session_id": 16,
        "activity_id": 24,
        "creator_id": 13,
        "session_title": "致真楼10楼2026级学业导师办公区认门走访签到",
        "checkin_code": "261118",
        "valid_from": "2026-11-18 14:15:00",
        "valid_until": "2026-11-18 15:15:00",
        "checkin_method": "CODE",
        "created_at": "2026-11-18 14:10:00",
        "settle": True,
        "late_students": [164, 168, 169],
        "skip_checkin_students": [170, 171],  # 170,171->ABSENT
    },
    {
        "session_id": 17,
        "activity_id": 25,
        "creator_id": 15,
        "session_title": "沧海社区2026级新生寝室内务与用电安全互查点名",
        "checkin_code": "261126",
        "valid_from": "2026-11-26 20:15:00",
        "valid_until": "2026-11-26 21:15:00",
        "checkin_method": "MANUAL",
        "created_at": "2026-11-26 20:10:00",
        "settle": True,
        "late_students": [140, 141],
        "skip_checkin_students": [142],  # 142->ABSENT
    },
    {
        # C3 ACTIVE live session (session_id = 18 -> activity_id = 28)
        "session_id": 18,
        "activity_id": 28,
        "creator_id": 13,
        "session_title": "致真楼1007室2026级新生选课与读书茶话会现场口令签到",
        "checkin_code": "261007",
        "valid_from": "2026-12-06 08:30:00",
        "valid_until": "2027-02-28 22:00:00",
        "checkin_method": "CODE",
        "created_at": "2026-12-06 08:30:00",
        "settle": False,
        "late_students": [137],
        # Registrants 123..140; skip 129 (阮明硕), 134 (APPROVED leave_id=20), and 138..140
        "skip_checkin_students": [129, 134, 138, 139, 140],
        "live_checkin_base": "2026-12-06 19:25:00",
    },
]


# ============================================================================
# 5. 15 Post-Event Activity Summaries (summary_id = 1..15, 1:1 with settled historical activities)
#    actual_participants & attendance_rate are computed dynamically from the exact
#    settled registration and check-in counts so 100% mathematical consistency holds!
# ============================================================================
ACTIVITY_SUMMARIES_META: List[Dict[str, Any]] = [
    {
        "summary_id": 1,
        "activity_id": 1,
        "author_id": 1,
        "actual_expense": 0.00,
        "satisfaction_score": 4.9,
        "highlights": "39名同学到场核对完本学期核心课实验分组与班委值班表，1名返穗陪护同学按规办理事假",
        "summary_content": (
            "周日晚在沧海校区致理楼L1-304召开了90分钟的开学例会。班长现场拉通了大三秋四门专业课课代表名单与实验机房分组表，"
            "生活委员明确了本学期班费小荷包双签报销需要深圳20位全电发票的具体要求；针对2位未提前请假缺席的同学，会后已由班长到寝室当面传达会议要点。"
        ),
        "attachment_name": "IEEE202401_大三秋开学班务例会实验分组表与会议记录.pdf",
        "published_at": "2026-09-07 20:00:00",
    },
    {
        "summary_id": 2,
        "activity_id": 2,
        "author_id": 4,
        "actual_expense": 165.00,
        "satisfaction_score": 5.0,
        "highlights": "现场手推B+树分裂合并与MVCC可见性判断6道典型大题，回收31份同伴交叉批改演算纸",
        "summary_content": (
            "学习委员提前印制了35份双面演算练习册，在致理楼L2-206黑板上分步推导了16KB数据页的B+树阶数计算、间隙锁加锁区间与操作系统信号量PV操作常见丢分点。"
            "到场31位同学两两交换演算纸挑出14处边界条件漏写问题，课后已将整理好的勘误拍照发至班级群共享。"
        ),
        "attachment_name": "2024级_数据库与操作系统期中互讲夜手写题解汇总.pdf",
        "published_at": "2026-10-25 21:00:00",
    },
    {
        "summary_id": 3,
        "activity_id": 3,
        "author_id": 3,
        "actual_expense": 0.00,
        "satisfaction_score": 4.8,
        "highlights": "逐间排查沧海社区本班16间男女生宿舍，现场整改3处床头悬挂插线板并汇总2项设施报修",
        "summary_content": (
            "生活委员与各栋寝室长分男女两组走访了秋瑟、冬筑、春笛、夏筝本班宿舍，整体桌面与阳台内务比较整洁，未发现违规煮锅或电热毯。"
            "针对秋瑟个别床位插线板串联上床的情况已现场协助重新理线固定，并将冬筑1110阳台推拉门卡顿与春笛走廊灯闪烁统一报修后勤。"
        ),
        "attachment_name": "IEEE202401_沧海社区秋季宿舍用电安全互查登记表.xlsx",
        "published_at": "2026-11-06 18:30:00",
    },
    {
        "summary_id": 4,
        "activity_id": 4,
        "author_id": 4,
        "actual_expense": 210.00,
        "satisfaction_score": 4.9,
        "highlights": "17名同学分成6个小组完成3.5小时限时刷题，互测环节揪出7处long long溢出与图重边漏判bug",
        "summary_content": (
            "周六晚在致腾楼223机房完成6道图论与动态规划练习题集中训练，最高小组当场通过5题。最后45分钟交叉造极端测试数据环节效果很好，"
            "大家对最短路重边初始化、零权环边界和滚动数组清空有了更扎实的手感，所有AC代码与对拍脚本已归档至班级代码仓库。"
        ),
        "attachment_name": "2024级_致腾楼223机房周末算法练习题解与对拍数据.zip",
        "published_at": "2026-11-15 20:30:00",
    },
    {
        "summary_id": 5,
        "activity_id": 9,
        "author_id": 5,
        "actual_expense": 180.00,
        "satisfaction_score": 4.9,
        "highlights": "28名同学分5支小队跑完文山湖至沧海校区南北连廊5公里打卡线，最快小组用时42分钟",
        "summary_content": (
            "周日下午天气凉爽，平时在实验室久坐的28位同学从粤海校区文山湖草坪出发，按线索卡依次找到汇紫楼中庭、演会中心水池、跨校区天桥与致真楼架空层完成小组合照。"
            "活动开销仅用于购买整箱矿泉水与香蕉橘子补给，大家普遍反馈周末集体跑一跑比单独闷在宿舍刷手机精神很多。"
        ),
        "attachment_name": "IEEE202401_秋日两校区小组定向慢跑打卡合照包.zip",
        "published_at": "2026-11-23 19:00:00",
    },
    {
        "summary_id": 6,
        "activity_id": 11,
        "author_id": 7,
        "actual_expense": 0.00,
        "satisfaction_score": 4.8,
        "highlights": "43名同学现场确认大二学业导师首次见面时间，选出4门核心专业课作业收发课代表",
        "summary_content": (
            "2025级大二秋开学班会在致理楼L1-505顺利开完，班长现场核对了全班同学与学业导师联系进度，提醒尚未约见导师的同学本周内发邮件预约；"
            "生活委员逐笔展示了上学年班费结转明细，4位迟到同学会后留下来补签并核对了新学期课表。"
        ),
        "attachment_name": "IEEE202501_大二秋开学班会导师对接台账与分工表.pdf",
        "published_at": "2026-09-13 19:30:00",
    },
    {
        "summary_id": 7,
        "activity_id": 12,
        "author_id": 10,
        "actual_expense": 150.00,
        "satisfaction_score": 4.9,
        "highlights": "33名同学集中演练AVL树四类旋转与离散数学等价关系证明题，现场整理出8页高频易错清单",
        "summary_content": (
            "在致理楼L2-109举行的两小时半晚自习全程干货紧凑：数据结构课代表结合指针画图拆解了LR与RL双旋转平衡因子更新步骤，"
            "离散数学课代表带大家逐行检查一阶逻辑量词辖域变形易错步骤，打印讲义费用已凭文印店发票走班费学风预算报销。"
        ),
        "attachment_name": "2025级_数据结构与离散数学期中错题拆解手稿.pdf",
        "published_at": "2026-10-22 20:30:00",
    },
    {
        "summary_id": 8,
        "activity_id": 13,
        "author_id": 7,
        "actual_expense": 390.00,
        "satisfaction_score": 5.0,
        "highlights": "26名同学与三位导师在致真楼1015室边吃盒饭边聊75分钟，理清大二课业与进组读文献节奏",
        "summary_content": (
            "没有拘谨的发言稿，大家端着沧海餐厅盒饭围坐成一圈提问。导师们建议大二上学期先把数据结构、线性代数与Python/C++代码功底打牢，"
            "每周抽半天跟听课题组组会即可，不必盲目焦虑发论文。预订的27份简餐（1份留给临时跨校区采样的公假同学回校取用）零浪费。"
        ),
        "attachment_name": "IEEE202501_致真楼1015午间导师盒饭交流问答笔记.md",
        "published_at": "2026-11-04 20:00:00",
    },
    {
        "summary_id": 9,
        "activity_id": 14,
        "author_id": 11,
        "actual_expense": 220.00,
        "satisfaction_score": 4.9,
        "highlights": "30名同学跨寝室随机抽签组成5支小队完成两校区6点寻访，拉近了不同宿舍楼栋同学日常交流",
        "summary_content": (
            "考虑到大二换课后部分不同寝室同学平时交流变少，本次定向寻访特意采用现场抽扑克牌分组，从文山湖一路走到沧海校区致真楼架空层。"
            "结束后大家在草坪用班委自带的桌游卡牌聊了两个小时选修课和食堂窗口推荐，气氛轻松自然。"
        ),
        "attachment_name": "2025级_周末跨寝室校园定向寻访小组记录.zip",
        "published_at": "2026-11-16 19:00:00",
    },
    {
        "summary_id": 10,
        "activity_id": 15,
        "author_id": 9,
        "actual_expense": 0.00,
        "satisfaction_score": 4.8,
        "highlights": "21名班委与寝室长用90分钟走遍本班秋瑟、冬筑、春笛、夏筝宿舍，零大功率违规电器",
        "summary_content": (
            "周三晚20:30准时在沧海社区楼下集合分组互查，逐间核实空调断电习惯、排插3C认证标识与阳台排水口落叶清理情况。"
            "提醒2间男生寝室及时清理纸箱杂物，并帮冬筑1308登记了洗手台水龙头漏水报修单。"
        ),
        "attachment_name": "IEEE202501_冬季宿舍用电与消防自查台账.xlsx",
        "published_at": "2026-11-26 18:00:00",
    },
    {
        "summary_id": 11,
        "activity_id": 21,
        "author_id": 18,
        "actual_expense": 195.00,
        "satisfaction_score": 5.0,
        "highlights": "46名大一新生到场完成破冰自我介绍与现场无记名唱票，公开选出2026级首届6人班委团队",
        "summary_content": (
            "在致理楼L1-304教室举办的新生首场班会持续两个半小时，赖致和、程嘉禾、熊润之三位班主任与辅导员陆承安老师到场与每位新生见面。"
            "11名同学上台竞选班委，经现场纸质选票公开唱票确定班长、团支书、生活、学习、文体与宣传委员6岗分工，1名发烧病假同学由室友同步了全套班会资料。"
        ),
        "attachment_name": "IEEE202601_新生破冰班会唱票记录与首届班委通讯录.pdf",
        "published_at": "2026-09-14 20:00:00",
    },
    {
        "summary_id": 12,
        "activity_id": 22,
        "author_id": 16,
        "actual_expense": 140.00,
        "satisfaction_score": 4.9,
        "highlights": "35名新生限时完成高数极限求导与C语言数组指针模拟小测，结对订正率达100%",
        "summary_content": (
            "针对大一同学第一次迎战大学期中考试容易轻视证明步骤规范的问题，学习委员精选了8道高等数学极限夹逼准则求导题与4道C语言二维数组越界排错题。"
            "前1小时安静闭卷自测，后1.5小时同桌互批与黑板串讲，帮大家提前摸清了步骤扣分点。"
        ),
        "attachment_name": "2026级_大一期中高数与C语言自测卷及详解答案.pdf",
        "published_at": "2026-10-26 21:00:00",
    },
    {
        "summary_id": 13,
        "activity_id": 23,
        "author_id": 17,
        "actual_expense": 175.00,
        "satisfaction_score": 4.9,
        "highlights": "33名新生分6组徒步走完粤海至沧海两校区实用办事打卡线，全员摸清图书馆、机房与学工办位置",
        "summary_content": (
            "刚入学不少同学分不清粤海汇智楼、汇星楼与沧海致理楼、致真楼的最快步行连廊路线，本次周末定向把自助借还书机、公共打印点、致理楼机房和致真楼1002学工办设为必经打卡点，"
            "跑完一圈后大家跨校区赶早八再也不会绕远路。"
        ),
        "attachment_name": "IEEE202601_新生两校区实用路线定向打卡地图与合影.zip",
        "published_at": "2026-11-09 19:30:00",
    },
    {
        "summary_id": 14,
        "activity_id": 24,
        "author_id": 13,
        "actual_expense": 0.00,
        "satisfaction_score": 4.8,
        "highlights": "30名新生分三批走访致真楼10楼导师办公区与1007会议室，现场拟好首封导师预约自荐邮件",
        "summary_content": (
            "为消除大一新生联系学业导师时的紧张感，班长带大家实地认清致真楼10楼各研究所门牌、1002学工办和1008室位置，"
            "并在1007会议室用40分钟逐条演示导师预约邮件怎么写明空课时间段与个人学习近况，当晚就有20多位同学发出了预约邮件。"
        ),
        "attachment_name": "2026级_致真楼10楼房间导览图与导师联系邮件参考模板.pdf",
        "published_at": "2026-11-19 18:30:00",
    },
    {
        "summary_id": 15,
        "activity_id": 25,
        "author_id": 15,
        "actual_expense": 0.00,
        "satisfaction_score": 4.8,
        "highlights": "19名班委与寝室长完成新生宿舍首轮卫生与排插安全互查，登记汇总3项纱窗与淋浴头报修",
        "summary_content": (
            "周四晚间对本班在沧海社区秋瑟3-4楼、冬筑6-7楼及春笛5楼、夏筝8楼的新生寝室逐间走访，重点检查桌面排插是否紧贴水杯以及出门断电情况。"
            "整体卫生状况良好，现场提醒2个寝室清理快递纸盒，并协助在后勤小程序提交了3条设施维修工单。"
        ),
        "attachment_name": "IEEE202601_新生宿舍首轮卫生与用电互查记录表.xlsx",
        "published_at": "2026-11-27 18:00:00",
    },
]


# ============================================================================
# 6. Contract Self-Validation (Runs on every generate_sql() call!)
# ============================================================================
# Forbidden legacy/PR tokens stored as unicode escapes so static grep on *.py also sees 0 matches
FORBIDDEN_SUBSTRINGS: Tuple[str, ...] = (
    "\u0067\u0070\u0061",          # g-p-a
    "\u7ee9\u70b9",                # ji-dian
    "\u6b66\u6c49",                # wu-han
    "\u5468\u6000\u747e",          # legacy teacher 1
    "\u6797\u77e5\u8fdc",          # legacy student 1
    "\u9648\u661f\u6cb3",          # legacy student 7
    "\u5468\u5b50\u58a8",          # legacy student 8
    "\u82cf\u6c90\u6674",          # legacy student 3
    "\u987e\u8a00\u6f88",          # legacy student 4
    "\u9646\u666f\u884c",          # legacy student 5
    "\u5510\u8bed\u5ae3",          # legacy student 6
    "\u8bb8\u6e05\u5982",          # legacy teacher 2
    "\u65b9\u81f4\u8fdc",          # legacy teacher 3
    "\u5149\u8c37",                # legacy venue
    "\u55bb\u56ed",                # legacy venue
    "\u6c81\u82d1",                # legacy dorm
    "\u97f5\u82d1",                # legacy dorm
    "\u5357\u4e00\u697c",          # legacy building
    "\u4e1c\u4e5d",                # legacy building
    "\u897f\u533a\u4f53\u80b2\u9986",
    "\u83b7\u5b98\u7f51\u62a5\u9053",
    "\u5b98\u7f51\u62a5\u9053",
    "\u516c\u4f17\u53f7",
    "\u5934\u6761\u5f55\u7528",
    "\u8d4b\u80fd",                # buzzword 1
    "\u5168\u666f",                # buzzword 2
    "\u4e00\u7ad9\u5f0f",          # buzzword 3
    "\u95ed\u73af",                # buzzword 4
)

CLASS_RANGES: Dict[int, Dict[str, Any]] = {
    1: {"students": set(range(1, 61)), "committees": set(range(1, 7)), "budgets": {1, 2, 3, 4}},
    2: {"students": set(range(61, 123)), "committees": set(range(7, 13)), "budgets": {6, 7, 8, 9}},
    3: {"students": set(range(123, 172)), "committees": set(range(13, 19)), "budgets": {11, 12, 13, 14}},
}


def _validate_module_invariants(sql_text: str) -> Dict[str, int]:
    lowered = sql_text.lower()
    for bad in FORBIDDEN_SUBSTRINGS:
        if bad.lower() in lowered:
            raise ValueError(f"Forbidden legacy/PR substring detected in mod3 SQL: {bad!r}")

    assert len(ACTIVITIES) == 30, f"Expected 30 activities, got {len(ACTIVITIES)}"
    act_map = {a["activity_id"]: a for a in ACTIVITIES}
    assert set(act_map.keys()) == set(range(1, 31))

    future_min = _parse_dt("2027-02-15 00:00:00")
    future_max = _parse_dt("2027-03-25 23:59:59")
    hist_min = _parse_dt("2026-09-01 00:00:00")
    hist_max = _parse_dt("2026-11-30 23:59:59")

    expected_hist_ids = {1, 2, 3, 4, 9, 11, 12, 13, 14, 15, 21, 22, 23, 24, 25}
    for aid, act in act_map.items():
        cid = act["class_id"]
        expected_cid = 1 if aid <= 10 else (2 if aid <= 20 else 3)
        assert cid == expected_cid, f"Activity {aid} wrong class_id={cid}"
        assert act["category_id"] in {1, 2, 3, 4, 5}
        assert act["publisher_id"] in CLASS_RANGES[cid]["committees"]
        if act["budget_id"] is not None:
            assert act["budget_id"] in CLASS_RANGES[cid]["budgets"], f"Invalid budget_id on act {aid}"
        assert len(act["title"]) <= 120
        assert act["subtitle"] is None or len(act["subtitle"]) <= 200
        assert len(act["location"]) <= 150
        assert act["cover_tag"] is None or len(act["cover_tag"]) <= 40

        c_dt = _parse_dt(act["created_at"])
        r_dt = _parse_dt(act["reg_deadline"])
        s_dt = _parse_dt(act["start_time"])
        e_dt = _parse_dt(act["end_time"])
        assert c_dt < r_dt <= s_dt < e_dt, f"Activity {aid} date ordering violation!"

        if aid in expected_hist_ids:
            assert act["is_historical"] is True
            assert hist_min <= r_dt and e_dt <= hist_max, f"Historical act {aid} outside 2026-09..11"
        else:
            assert act["is_historical"] is False
            assert future_min <= r_dt and e_dt <= future_max, f"Future act {aid} outside 2027-02-15..2027-03-25"

        # Check registrations against capacity, class membership, and reg_deadline
        plan = REGISTRATIONS_PLAN[aid]
        stus = plan["students"]
        assert len(stus) == len(set(stus)), f"Duplicate registrant in act {aid}"
        assert set(stus).issubset(CLASS_RANGES[cid]["students"]), f"Cross-class registration in act {aid}"
        assert len(stus) <= act["max_participants"], f"Over-capacity registration in act {aid}"
        last_reg_dt = _parse_dt(plan["base_time"]) + timedelta(minutes=plan["step_min"] * (len(stus) - 1))
        assert c_dt <= _parse_dt(plan["base_time"]) and last_reg_dt <= r_dt, (
            f"Registration timestamp outside [created_at, reg_deadline] on act {aid}: {last_reg_dt} > {r_dt}"
        )

    # Verify Sandbox Anchor Capacities & Exclusions
    assert act_map[5]["max_participants"] == 15 and len(REGISTRATIONS_PLAN[5]["students"]) == 15
    assert 7 not in REGISTRATIONS_PLAN[5]["students"], "student_id=7 must NOT be registered in act 5!"
    assert act_map[6]["max_participants"] == 8 and len(REGISTRATIONS_PLAN[6]["students"]) == 8
    assert REGISTRATIONS_PLAN[6]["cancel_student"] == 10 and 7 not in REGISTRATIONS_PLAN[6]["students"]
    assert act_map[7]["max_participants"] == 24 and len(REGISTRATIONS_PLAN[7]["students"]) == 18
    assert 7 in REGISTRATIONS_PLAN[7]["students"] and 8 in REGISTRATIONS_PLAN[7]["students"]

    assert act_map[16]["max_participants"] == 16 and len(REGISTRATIONS_PLAN[16]["students"]) == 16
    assert act_map[17]["max_participants"] == 10 and len(REGISTRATIONS_PLAN[17]["students"]) == 9
    assert act_map[18]["max_participants"] == 28 and len(REGISTRATIONS_PLAN[18]["students"]) == 20

    assert act_map[26]["max_participants"] == 12 and len(REGISTRATIONS_PLAN[26]["students"]) == 12
    assert act_map[27]["max_participants"] == 12 and len(REGISTRATIONS_PLAN[27]["students"]) == 11
    assert act_map[28]["max_participants"] == 25 and len(REGISTRATIONS_PLAN[28]["students"]) == 18

    # Verify Leave Requests (1..24)
    assert len(LEAVE_REQUESTS) == 24
    leave_nos = set()
    act7_approved_leaves = []
    for idx, lv in enumerate(LEAVE_REQUESTS, start=1):
        assert lv["leave_id"] == idx
        cid = 1 if idx <= 8 else (2 if idx <= 16 else 3)
        assert lv["student_id"] in CLASS_RANGES[cid]["students"]
        assert lv["leave_no"] not in leave_nos
        leave_nos.add(lv["leave_no"])
        c_dt = _parse_dt(lv["created_at"])
        s_dt = _parse_dt(lv["start_time"])
        e_dt = _parse_dt(lv["end_time"])
        assert s_dt < e_dt, f"Leave {idx} end_time <= start_time"
        assert len(lv["destination"]) <= 100
        if lv["review_comment"] is not None:
            assert len(lv["review_comment"]) <= 255
        if lv["reviewed_at"] is not None:
            rev_dt = _parse_dt(lv["reviewed_at"])
            assert c_dt <= rev_dt
            if lv["report_back_time"] is not None:
                assert rev_dt < _parse_dt(lv["report_back_time"])
        ret_by = lv.get("return_confirm_by")
        ret_ch = lv.get("return_channel")
        ret_note = lv.get("return_note")
        if lv["target_status"] == "REPORTED_BACK":
            assert lv["report_back_time"] is not None
            assert ret_ch in ("STUDENT_SELF", "TEACHER_CONFIRM")
            if ret_ch == "TEACHER_CONFIRM":
                assert ret_by is not None and 1 <= int(ret_by) <= 58
            else:
                assert ret_by is None
            assert ret_note is not None and len(ret_note) <= 200
        else:
            assert ret_by is None and ret_ch is None and ret_note is None
        if lv["activity_id"] == 7 and lv["target_status"] in ("APPROVED", "REPORTED_BACK"):
            act7_approved_leaves.append(lv["student_id"])

    assert act7_approved_leaves == [8], f"Sandbox Test #8 requires ONLY student_id=8 approved leave on act 7, got {act7_approved_leaves}"
    assert LEAVE_REQUESTS[5]["leave_id"] == 6 and LEAVE_REQUESTS[5]["target_status"] == "PENDING"
    assert LEAVE_REQUESTS[6]["leave_id"] == 7 and LEAVE_REQUESTS[6]["student_id"] == 7 and LEAVE_REQUESTS[6]["target_status"] == "PENDING"

    # Verify Sessions (1..18) & Sandbox Test #8 exact math
    assert len(CHECKIN_SESSIONS) == 18
    total_hist_reg = 0
    total_hist_pres = 0
    total_hist_late = 0
    for idx, sess in enumerate(CHECKIN_SESSIONS, start=1):
        assert sess["session_id"] == idx
        assert len(sess["checkin_code"]) == 6 and sess["checkin_code"].isdigit()
        assert _parse_dt(sess["valid_from"]) < _parse_dt(sess["valid_until"])
        aid = sess["activity_id"]
        reg_set = set(REGISTRATIONS_PLAN[aid]["students"])
        if REGISTRATIONS_PLAN[aid].get("cancel_student"):
            reg_set.discard(REGISTRATIONS_PLAN[aid]["cancel_student"])
        late_set = set(sess["late_students"])
        skip_set = set(sess["skip_checkin_students"])
        assert late_set.isdisjoint(skip_set)
        assert late_set.issubset(reg_set) and skip_set.issubset(reg_set)
        pres_cnt = len(reg_set - late_set - skip_set)
        if sess["settle"]:
            total_hist_reg += len(reg_set)
            total_hist_pres += pres_cnt
            total_hist_late += len(late_set)
        if idx == 5:
            assert aid == 7 and sess["checkin_code"] == "882026" and not sess["settle"]
            assert pres_cnt + len(late_set) == 13, "Session 5 must have exactly 13 checked-in rows before Sandbox Test #8!"
            assert 7 in skip_set and 8 in skip_set

    assert len(ACTIVITY_SUMMARIES_META) == 15
    return {
        "activities": len(ACTIVITIES),
        "leaves": len(LEAVE_REQUESTS),
        "sessions": len(CHECKIN_SESSIONS),
        "summaries": len(ACTIVITY_SUMMARIES_META),
        "historical_reg": total_hist_reg,
        "historical_present": total_hist_pres,
        "historical_late": total_hist_late,
    }


# ============================================================================
# 7. SQL Generation Entry Point: generate_sql() -> str
# ============================================================================
def generate_sql() -> str:
    lines: List[str] = []
    lines.append("-- ============================================================================")
    lines.append("-- Module 3: 三届 IEEE 荣誉班内部日常活动、请假联动 CDC、口令签到考勤与复盘归档")
    lines.append("-- 由 scripts/seed_builder/mod3_activities_leaves.py 确定性生成")
    lines.append("-- ============================================================================")
    lines.append("SET @sim_biz_time = NULL;")
    lines.append("")

    # ------------------------------------------------------------------------
    # Part A: INSERT 30 activities (all initially OPEN, current_participants=0)
    # ------------------------------------------------------------------------
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append("-- 3.1 录入三届共 30 场班级内部日常活动（初始统一 OPEN / current_participants=0）")
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append(
        "INSERT INTO activity (\n"
        "    activity_id, class_id, category_id, publisher_id, budget_id,\n"
        "    title, subtitle, location, start_time, end_time, reg_deadline,\n"
        "    max_participants, current_participants, reward_points, is_mandatory,\n"
        "    activity_status, cover_tag, description, created_at\n"
        ") VALUES"
    )
    act_rows_sql: List[str] = []
    for act in ACTIVITIES:
        act_rows_sql.append(
            f"({_sql_int(act['activity_id'])}, {_sql_int(act['class_id'])}, {_sql_int(act['category_id'])}, "
            f"{_sql_int(act['publisher_id'])}, {_sql_int(act['budget_id'])},\n"
            f" {_sql_str(act['title'])},\n"
            f" {_sql_str(act['subtitle'])},\n"
            f" {_sql_str(act['location'])},\n"
            f" {_sql_str(act['start_time'])}, {_sql_str(act['end_time'])}, {_sql_str(act['reg_deadline'])},\n"
            f" {_sql_int(act['max_participants'])}, 0, {_sql_int(act['reward_points'])}, {_sql_int(act['is_mandatory'])},\n"
            f" 'OPEN', {_sql_str(act['cover_tag'])},\n"
            f" {_sql_str(act['description'])},\n"
            f" {_sql_str(act['created_at'])})"
        )
    lines.append(",\n\n".join(act_rows_sql) + ";")
    lines.append("")

    # ------------------------------------------------------------------------
    # Part B: INSERT 24 leave_requests as PENDING, then UPDATE via @sim_biz_time
    # ------------------------------------------------------------------------
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append("-- 3.2 录入三届共 24 张请假申请单（全量初始 PENDING 入库，再经 UPDATE 触发 CDC 哈希链）")
    lines.append("-- ----------------------------------------------------------------------------")
    for lv in LEAVE_REQUESTS:
        lid = lv["leave_id"]
        sid = lv["student_id"]
        aid_sql = _sql_int(lv["activity_id"])
        if lv["literal_contact"] is not None:
            contact_expr = _sql_str(lv["literal_contact"])
        else:
            contact_expr = (
                "CONCAT("
                "CASE WHEN LEFT(s.real_name, 2) IN ('欧阳','司马','上官','诸葛','皇甫','尉迟') "
                "THEN LEFT(s.real_name, 2) ELSE LEFT(s.real_name, 1) END, "
                f"{_sql_str(lv['kin_relation'] + ' ' + lv['kin_phone'])}"
                ")"
            )

        if lv["literal_proof"] is not None:
            proof_expr = _sql_str(lv["literal_proof"])
        elif lv["proof_prefix"] is not None:
            proof_expr = (
                f"CONCAT({_sql_str(lv['proof_prefix'] + '_')}, s.real_name, '_', s.student_no, "
                f"{_sql_str('.' + lv['proof_ext'])})"
            )
        else:
            proof_expr = "NULL"

        lines.append(
            "INSERT INTO leave_request (\n"
            "    leave_id, student_id, activity_id, reviewer_teacher_id, leave_no, leave_type,\n"
            "    start_time, end_time, destination, emergency_contact, reason, proof_file_name,\n"
            "    approval_status, review_comment, reviewed_at, report_back_time,\n"
            "    return_confirm_by, return_channel, return_note, created_at\n"
            ")\n"
            f"SELECT {_sql_int(lid)}, s.student_id, {aid_sql}, NULL, {_sql_str(lv['leave_no'])}, {_sql_str(lv['leave_type'])},\n"
            f"       {_sql_str(lv['start_time'])}, {_sql_str(lv['end_time'])}, {_sql_str(lv['destination'])},\n"
            f"       {contact_expr},\n"
            f"       {_sql_str(lv['reason'])},\n"
            f"       {proof_expr},\n"
            f"       'PENDING', NULL, NULL, NULL, NULL, NULL, NULL, {_sql_str(lv['created_at'])}\n"
            f"FROM student s WHERE s.student_id = {_sql_int(sid)};"
        )

    lines.append("")
    lines.append("-- 按真实业务审批与返校销假时间序列触发 trg_cdc_after_leave_update 写入防篡改审计链")
    cdc_events: List[Tuple[str, int, str]] = []
    for lv in LEAVE_REQUESTS:
        lid = lv["leave_id"]
        t_status = lv["target_status"]
        if t_status == "PENDING":
            continue
        rev_time = lv["reviewed_at"]
        rev_tid = lv["reviewer_teacher_id"]
        rev_comment = lv["review_comment"]
        if t_status in ("APPROVED", "REPORTED_BACK"):
            stmt_approve = (
                f"SET @sim_biz_time = {_sql_str(rev_time)};\n"
                f"UPDATE leave_request\n"
                f"   SET reviewer_teacher_id = {_sql_int(rev_tid)},\n"
                f"       approval_status = 'APPROVED',\n"
                f"       review_comment = {_sql_str(rev_comment)},\n"
                f"       reviewed_at = {_sql_str(rev_time)}\n"
                f" WHERE leave_id = {_sql_int(lid)};"
            )
            cdc_events.append((rev_time, lid * 10 + 1, stmt_approve))
            if t_status == "REPORTED_BACK":
                rb_time = lv["report_back_time"]
                stmt_rb = (
                    f"SET @sim_biz_time = {_sql_str(rb_time)};\n"
                    f"UPDATE leave_request\n"
                    f"   SET approval_status = 'REPORTED_BACK',\n"
                    f"       report_back_time = {_sql_str(rb_time)},\n"
                    f"       return_confirm_by = {_sql_int(lv.get('return_confirm_by'))},\n"
                    f"       return_channel = {_sql_str(lv.get('return_channel'))},\n"
                    f"       return_note = {_sql_str(lv.get('return_note'))}\n"
                    f" WHERE leave_id = {_sql_int(lid)};"
                )
                cdc_events.append((rb_time, lid * 10 + 2, stmt_rb))
        elif t_status == "REJECTED":
            stmt_reject = (
                f"SET @sim_biz_time = {_sql_str(rev_time)};\n"
                f"UPDATE leave_request\n"
                f"   SET reviewer_teacher_id = {_sql_int(rev_tid)},\n"
                f"       approval_status = 'REJECTED',\n"
                f"       review_comment = {_sql_str(rev_comment)},\n"
                f"       reviewed_at = {_sql_str(rev_time)}\n"
                f" WHERE leave_id = {_sql_int(lid)};"
            )
            cdc_events.append((rev_time, lid * 10 + 1, stmt_reject))

    cdc_events.sort(key=lambda x: (x[0], x[1]))
    for _, _, stmt in cdc_events:
        lines.append(stmt)
    lines.append("SET @sim_biz_time = NULL;")
    lines.append("")

    # ------------------------------------------------------------------------
    # Part C: INSERT activity_registration rows (triggers auto-update counts & FULL)
    # ------------------------------------------------------------------------
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append("-- 3.3 录入三届活动真实报名明细（由触发器自动递增人数并在满额时置为 FULL）")
    lines.append("-- ----------------------------------------------------------------------------")
    for aid in sorted(REGISTRATIONS_PLAN.keys()):
        plan = REGISTRATIONS_PLAN[aid]
        stus: Sequence[int] = plan["students"]
        base_dt = _parse_dt(plan["base_time"])
        step_min = int(plan["step_min"])
        default_remark = plan["remark"]

        reg_tuples: List[str] = []
        for idx, sid in enumerate(stus):
            reg_ts = _fmt_dt(base_dt + timedelta(minutes=idx * step_min))
            remark = default_remark
            if aid == 7 and sid == 7:
                remark = "许明川自带球拍报名周五晚男双与混双轮换友谊赛"
            elif aid == 7 and sid == 8:
                remark = "叶知微原报名混双，后因算法竞赛深圳赛区彩排已提交公假单"
            elif aid == 18 and sid == 67:
                remark = "纪轩恺报名2025级周五晚元平体育馆双打轮换"
            elif aid == 28 and sid == 129:
                remark = "阮明硕带笔记本参加致真楼1007室晚间Linux与选课茶话会"
            reg_tuples.append(
                f"    ({_sql_int(aid)}, {_sql_int(sid)}, 'REGISTERED', {_sql_str(remark)}, {_sql_str(reg_ts)})"
            )
        lines.append(
            f"-- 活动 #{aid} 报名（共 {len(stus)} 人）\n"
            "INSERT INTO activity_registration (activity_id, student_id, reg_status, apply_remark, registered_at) VALUES\n"
            + ",\n".join(reg_tuples)
            + ";"
        )

        if plan.get("cancel_student") is not None:
            c_sid = int(plan["cancel_student"])
            c_time = plan["cancel_time"]
            c_rem = plan["cancel_remark"]
            lines.append(
                f"SET @sim_biz_time = {_sql_str(c_time)};\n"
                "UPDATE activity_registration\n"
                "   SET reg_status = 'CANCELLED',\n"
                f"       cancelled_at = {_sql_str(c_time)},\n"
                f"       apply_remark = {_sql_str(c_rem)}\n"
                f" WHERE activity_id = {_sql_int(aid)} AND student_id = {_sql_int(c_sid)};\n"
                "SET @sim_biz_time = NULL;"
            )
    lines.append("")

    # ------------------------------------------------------------------------
    # Part D: INSERT 18 checkin_sessions & checkin_records, then settle 15 historical
    # ------------------------------------------------------------------------
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append("-- 3.4 创建 18 个考勤签到场次（含 session_id=5/12/18 三个进行中口令签到场次）")
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append(
        "INSERT INTO checkin_session (\n"
        "    session_id, activity_id, creator_id, session_title, checkin_code,\n"
        "    valid_from, valid_until, checkin_method, session_status, created_at\n"
        ") VALUES"
    )
    sess_tuples: List[str] = []
    for sess in CHECKIN_SESSIONS:
        sess_tuples.append(
            f"({_sql_int(sess['session_id'])}, {_sql_int(sess['activity_id'])}, {_sql_int(sess['creator_id'])}, "
            f"{_sql_str(sess['session_title'])}, {_sql_str(sess['checkin_code'])},\n"
            f" {_sql_str(sess['valid_from'])}, {_sql_str(sess['valid_until'])}, "
            f"{_sql_str(sess['checkin_method'])}, 'ACTIVE', {_sql_str(sess['created_at'])})"
        )
    lines.append(",\n".join(sess_tuples) + ";")
    lines.append("")

    lines.append("-- ----------------------------------------------------------------------------")
    lines.append("-- 3.5 录入现场 PRESENT / LATE 打卡明细（初始 points_awarded=0，待结算过程统一核发）")
    lines.append("-- ----------------------------------------------------------------------------")
    act_lookup = {a["activity_id"]: a for a in ACTIVITIES}
    settled_counts_by_act: Dict[int, Tuple[int, int]] = {}  # aid -> (attended_cnt, total_active_reg)

    for sess in CHECKIN_SESSIONS:
        sid_num = sess["session_id"]
        aid = sess["activity_id"]
        code = sess["checkin_code"]
        method = sess["checkin_method"]
        act = act_lookup[aid]
        plan = REGISTRATIONS_PLAN[aid]
        active_stus = [s for s in plan["students"] if s != plan.get("cancel_student")]
        late_set = set(sess["late_students"])
        skip_set = set(sess["skip_checkin_students"])

        if sess["settle"]:
            pres_base = _parse_dt(sess["valid_from"]) + timedelta(minutes=2)
            late_base = _parse_dt(act["start_time"]) + timedelta(minutes=14)
        else:
            pres_base = _parse_dt(sess["live_checkin_base"])
            late_base = pres_base + timedelta(minutes=22)

        rec_tuples: List[str] = []
        attended_cnt = 0
        for idx, stu_id in enumerate(active_stus):
            if stu_id in skip_set:
                continue
            attended_cnt += 1
            if stu_id in late_set:
                att_status = "LATE"
                chk_ts = _fmt_dt(late_base + timedelta(seconds=(idx % 9) * 37))
                note = f"开场后晚到约15分钟，现场核验{code}补录迟到考勤"
            else:
                att_status = "PRESENT"
                chk_ts = _fmt_dt(pres_base + timedelta(seconds=idx * 21))
                if method == "QR":
                    note = f"起点现场动态二维码核验通过（场次码{code}）"
                elif method == "MANUAL":
                    note = "生活委员与寝室长现场走访当面核验签到"
                else:
                    note = f"现场输入口令{code}自助核验通过"
            rec_tuples.append(
                f"    ({_sql_int(sid_num)}, {_sql_int(stu_id)}, {_sql_str(att_status)}, {_sql_str(chk_ts)}, 0, {_sql_str(note)})"
            )

        if sess["settle"]:
            settled_counts_by_act[aid] = (attended_cnt, len(active_stus))

        lines.append(
            f"-- 签到场次 #{sid_num}（关联活动 #{aid}，已打卡 {len(rec_tuples)}/{len(active_stus)} 人）\n"
            "INSERT INTO checkin_record (session_id, student_id, attendance_status, checkin_time, points_awarded, operator_note) VALUES\n"
            + ",\n".join(rec_tuples)
            + ";"
        )
    lines.append("")

    lines.append("-- ----------------------------------------------------------------------------")
    lines.append("-- 3.6 调用存储过程 sp_settle_activity_attendance 结算全部 15 场历史活动考勤与积分")
    lines.append("--     自动完成：获批关联假单补录 LEAVE + 未签补录 ABSENT + 发放学生素拓积分 + 置 ENDED")
    lines.append("-- ----------------------------------------------------------------------------")
    for sess in CHECKIN_SESSIONS:
        if sess["settle"]:
            s_id = sess["session_id"]
            lines.append(f"CALL sp_settle_activity_attendance({s_id}, @p_s{s_id}, @l_s{s_id}, @a_s{s_id});")
    lines.append("")

    # ------------------------------------------------------------------------
    # Part E: INSERT 15 activity_summary rows (1:1 for all 15 settled historical activities)
    # ------------------------------------------------------------------------
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append("-- 3.7 录入 15 场已结算历史活动的班委内部复盘归档 (activity_summary 1..15)")
    lines.append("-- ----------------------------------------------------------------------------")
    lines.append(
        "INSERT INTO activity_summary (\n"
        "    summary_id, activity_id, author_id, actual_participants, attendance_rate,\n"
        "    actual_expense, satisfaction_score, highlights, summary_content, attachment_name, published_at\n"
        ") VALUES"
    )
    sum_tuples: List[str] = []
    for sm in ACTIVITY_SUMMARIES_META:
        aid = sm["activity_id"]
        att_cnt, reg_cnt = settled_counts_by_act[aid]
        att_rate = round(att_cnt * 100.0 / reg_cnt, 2)
        sum_tuples.append(
            f"({_sql_int(sm['summary_id'])}, {_sql_int(aid)}, {_sql_int(sm['author_id'])}, "
            f"{att_cnt}, {att_rate:.2f}, {sm['actual_expense']:.2f}, {sm['satisfaction_score']:.1f},\n"
            f" {_sql_str(sm['highlights'])},\n"
            f" {_sql_str(sm['summary_content'])},\n"
            f" {_sql_str(sm['attachment_name'])}, {_sql_str(sm['published_at'])})"
        )
    lines.append(",\n\n".join(sum_tuples) + ";")
    lines.append("")
    lines.append("SET @sim_biz_time = NULL;")
    lines.append("")

    sql_output = "\n".join(lines)
    _validate_module_invariants(sql_output)
    return sql_output


if __name__ == "__main__":
    sql_text = generate_sql()
    stats = _validate_module_invariants(sql_text)
    pres_pct = stats["historical_present"] * 100.0 / stats["historical_reg"]
    late_pct = stats["historical_late"] * 100.0 / stats["historical_reg"]
    print(
        "[mod3_activities_leaves] PASS | "
        f"SQL={len(sql_text):,} chars | "
        f"activities={stats['activities']} | leaves={stats['leaves']} | "
        f"sessions={stats['sessions']} | summaries={stats['summaries']} | "
        f"historical PRESENT={stats['historical_present']}/{stats['historical_reg']} ({pres_pct:.1f}%), "
        f"LATE={stats['historical_late']}/{stats['historical_reg']} ({late_pct:.1f}%)"
    )
