#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 5 Seed Builder — Activity Waitlist Queue & Mentor Consultation Records (v12.0)
File: scripts/seed_builder/mod5_waitlist_consultation.py

Targets:
  1. activity_waitlist   (~150 rows across 2024/2025/2026 grades: WAITING/PROMOTED/CANCELLED/EXPIRED)
  2. mentor_consultation (~168 rows across all 57 BDSC/AI academic mentors & paired virtual students)

Key Protections & Invariants:
  - 100% dynamic virtual names sourced exclusively from mod1_org_roster (zero hardcoded personal names).
  - 0 forbidden academic-score tokens, 0 legacy ghost tokens, 0 PR buzzwords.
  - Protects Sandbox Test #1 & frontend demo UX: student_id=7 (2024级 许明川) is strictly EXCLUDED from
    activity #5 waitlist & registration (and demo students 67/129 excluded from FULL activities #16/#26).
  - Strictly skips students with mentor_teacher_id IS NULL (student_id=122 魏瑞松).
  - Guarantees 0 overlapping time slots per mentor and per student across all consultations.
  - Emits mentor_consultation as initial REQUESTED INSERT + chronological @sim_biz_time UPDATE state
    transitions so trg_cdc_after_consult_update natively extends sys_audit_change_log with 0 breaks.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import random
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

RNG_MOD5 = random.Random(20261222)

PROTECTED_DEMO_STUDENTS: Set[int] = {7, 67, 129}

ENROLL_FLOOR_BY_CLASS: Dict[int, datetime] = {
    1: datetime(2024, 9, 1, 0, 0, 0),
    2: datetime(2025, 9, 1, 0, 0, 0),
    3: datetime(2026, 9, 1, 0, 0, 0),
}

WAITLIST_WAITING_NOTES: Tuple[str, ...] = (
    "希望能候补参加本次校友研发交流，已备齐访客入园核验资料",
    "对该方向工程实践非常感兴趣，如有同学临时退报愿第一时间补位",
    "已协调好当日课程与实验时间，申请加入候补队列等待递补名额",
    "希望随队观摩学习一线研发排障经验，随时可响应递补通知",
    "若名额释放可按时准点在沧海校区南门集合出发",
)

WAITLIST_PROMOTED_NOTES: Tuple[str, ...] = (
    "名额满员后提交候补申请，前序同学因组会冲突退报后按序自动递补成功",
    "加入候补队列排队后获系统按时间戳依次递补转正，已按期到场签到",
    "候补期间保持日程预留，收到名额递补确认后顺利完成活动报名",
    "从候补队列按先到先得规则成功转正，并提前阅读活动预习提纲",
)

WAITLIST_EXPIRED_NOTES: Tuple[str, ...] = (
    "截止前一直处于满员状态未能等到空余席位，活动截报后候补自动过期",
    "因场地与机房工位上限未能递补成功，已预约下期同主题活动优先报名",
    "活动报名截止时暂无退报释放名额，系统自动将该候补记录归档为过期",
)

WAITLIST_CANCELLED_NOTES: Tuple[str, ...] = (
    "候补期间临时与专业核心课实验答辩时间冲突，主动退出候补队列",
    "收到课题组临时加开讨论班通知，提前取消候补把排位让给其他同学",
    "个人周末行程调整，已主动撤回本次活动候补排队申请",
)

TOPIC_CATEGORIES: Tuple[str, ...] = (
    "ACADEMIC_PLAN",
    "RESEARCH_LAB",
    "COMPETITION",
    "CAREER_GROWTH",
    "CARE_CHECKIN",
)

# Per-topic realistic SZU AI / BDSC consultation content pools (zero GPA/score words, zero buzzwords)
TOPIC_TEMPLATES: Dict[str, List[Tuple[str, str, str, str]]] = {
    "ACADEMIC_PLAN": [
        (
            "大类核心数理与专业课学习节奏规划及选课建议",
            "梳理本学期《数据结构》《线性代数》《概率论与数理统计》与专业实验课的精力分配，请教如何在保证基础课推导扎实的前提下循序渐进阅读英文综述。",
            "与学生逐门核对了本学期核心课实验工作量与自主复习节奏，建议优先吃透矩阵分解、图算法与操作系统并发模型基础，每周固定安排半天整理代码笔记，避免贪多求快。",
            "一周内整理本学期课程实验时间表并与课题组旁听时段错峰对齐",
        ),
        (
            "IEEE荣誉班本科阶段培养路径与高阶选修课搭配咨询",
            "结合个人对人工智能系统与算法建模的兴趣，希望请导师把关下学期专业选修课与致腾楼实践课程的搭配顺序，并明确需要补充的数学工具书目。",
            "对照人工智能学院荣誉班培养方案分析了系统方向与算法方向的先修依赖关系，推荐优先夯实最优化方法与并行计算基础，同时给出了两本经典英文教材的精读章节清单。",
            "两周内完成最优化基础前三章推导习题并提交选课规划备忘录",
        ),
        (
            "课程大作业架构设计与代码规范复盘指导",
            "近期在《数据库系统》与《计算机网络》综合实验中遇到模块耦合度偏高、边界测试覆盖不足的问题，想向导师请教工程化拆分与性能剖析思路。",
            "现场走查了学生的实验代码目录与测试用例，指出需将核心算法层与存储接口解耦，并示范了如何编写可复现的自动化基准测试脚本来定位性能瓶颈。",
            "按代码审查建议重构实验模块并补充异常分支单元测试用例",
        ),
    ],
    "RESEARCH_LAB": [
        (
            "致真楼课题组文献精读方法与首篇顶会论文复现答疑",
            "首次跟读课题组推荐的CVPR/NeurIPS论文时，在公式推导细节与官方代码仓库数据预处理脚本处卡壳，希望当面向导师请教消融实验阅读技巧。",
            "带领学生逐节拆解了目标论文的问题定义、损失函数设计及消融对比表，指导其先在小型公开子集上跑通Baseline并记录随机种子与显存占用，再逐步复现核心改进模块。",
            "十日内在致腾楼实训环境跑通Baseline代码并在下次组会汇报复现日志",
        ),
        (
            "BDSC本科生科研轮转选题切入点与实验日志规范指导",
            "已完成两周课题组组会旁听，围绕导师所在研究所的核心研究方向整理了两个初步感兴趣的小课题，希望听取导师对可行性与数据集获取难度的评估。",
            "对比评估了学生提出的两个科研切入点，建议从数据链路清晰、算力需求可控的轻量模型评测子任务入手，同时示范了如何用Markdown维护每日实验超参对比表。",
            "确定科研轮转子任务目标，一周后提交文献调研对比表格与数据样例",
        ),
        (
            "实验结果波动排查与模型泛化瓶颈分析研讨",
            "近期在跨领域测试集上复现实验时发现验证指标波动明显，已排查学习率与数据增强策略但仍未定位根因，特预约导师面对面诊断实验曲线。",
            "一起查看了训练日志与特征可视化结果，发现样本归一化统计量存在数据分布偏移，建议固定验证划分、引入分层采样并补做三组对照消融以验证假设。",
            "修正数据预处理流水线并补跑三组消融实验，周五前邮件同步对比曲线",
        ),
    ],
    "COMPETITION": [
        (
            "国家级大创项目立项选题打磨与技术路线可行性论证",
            "团队拟结合深圳本地智慧医疗与具身感知场景申报本年度大学生创新创业训练计划，已起草立项申报书初稿，恳请导师审阅技术方案并把关工作量边界。",
            "逐段审阅了大创申报书与原型架构图，肯定了场景落地的实用价值，建议压缩过于宽泛的功能列表，聚焦核心算法指标与可验证的对比基线，明确三名队员的分工里程碑。",
            "根据导师批注修订大创技术路线图，并补充公开评测数据集基线指标",
        ),
        (
            "“挑战杯”与昇腾AI创新大赛原型系统优化及答辩演练",
            "距离校赛终审答辩还剩三周，目前端侧推理延迟与现场Demo稳定性仍有提升空间，希望向导师请教算子量化取舍以及答辩PPT技术亮点呈现逻辑。",
            "现场观摩了团队原型演示，针对模型端侧推理耗时提出FP16/INT8混合精度量化与异步流水线优化建议，并帮助重新梳理了答辩PPT中“痛点—方法—实测数据”的叙事主线。",
            "完成推理延迟压测对比图与答辩五分钟模拟讲稿，下周复盘演示",
        ),
        (
            "ICPC/蓝桥杯算法竞赛备赛策略与薄弱题型专项复盘",
            "近期在致腾楼机房模拟赛中发现图论建模与状态压缩动态规划耗时偏长，容易在边界条件处罚时，想请导师结合算法思维训练给出阶段刷题建议。",
            "分析了学生近五场模拟赛的提交记录，指出其读题建图阶段缺少复杂度预估习惯，建议按专题整理30道经典模板题并坚持赛后一小时内完成错题对拍复盘。",
            "建立个人算法错题与对拍模板库，两周内完成图论与DP专题复盘",
        ),
    ],
    "CAREER_GROWTH": [
        (
            "大三科研实习准备、开源履历沉淀与读研方向探索",
            "计划在大三暑期申请国内顶尖高校夏令营或科技企业研究院算法实习，希望了解导师对本科阶段科研产出、开源项目维护与个人技术主页建设的建议。",
            "结合往届IEEE荣誉班毕业生深造与就业案例，建议围绕1—2个扎实的可复现项目持续深耕，把GitHub文档、性能基准与技术总结做透，早做目标实验室研究方向调研。",
            "整理个人科研与开源项目清单，两周内打磨完一页中文/英文技术简历",
        ),
        (
            "人工智能产学研路径对比与本科生工程实践能力画像",
            "对未来选择继续攻读博士深耕基础理论，还是面向产业界从事大模型系统与具身机器人工程研发存在困惑，希望听取导师结合行业趋势的客观建议。",
            "从科研探索周期、工程落地节奏与个人兴趣特质三个维度做了坦诚剖析，建议利用本学期进组科研与寒暑假企业参访双线体验，以真实实践反馈作为最终路径依据。",
            "结合下阶段实验室轮转体验撰写阶段思考笔记，期末前再做一次复盘",
        ),
    ],
    "CARE_CHECKIN": [
        (
            "新学期适应状态关怀、沧海社区作息与时间管理交流",
            "进入新学期后课程实验、竞赛准备与班级活动交织，近期感到作息略显紧张、晚上容易熬夜调试代码，希望能和导师聊聊节奏平衡与减压方法。",
            "耐心倾听了学生近期的学习生活压力，强调科研与学习是长跑而非短跑，建议用番茄钟与周计划清单明确每日优先事项，保证充足睡眠并坚持每周两次元平体育馆运动。",
            "连续两周执行晚间11:30前熄灯作息打卡，并与同寝室同学结伴运动",
        ),
        (
            "期中阶段身心状态回访与实验室融入情况沟通",
            "刚加入导师课题组不久，在向博士生师兄师姐请教问题时有时会拘谨，加上期中复习节奏加快，想借常规关怀约谈向导师汇报近期适应情况。",
            "充分肯定了学生认真踏实的态度，主动将其对接给课题组两位热心博士生结成日常答疑对子，并鼓励大胆在组会提出基础疑问，及时反馈生活与学习中的困难。",
            "本周主动与课题组对接师兄沟通一次实验环境配置，保持每周简短汇报",
        ),
    ],
}

STUDENT_FEEDBACKS_5: Tuple[str, ...] = (
    "导师逐行帮我理清了论文核心公式与实验复现排查思路，收获非常大！",
    "指导特别细致务实，给出的阶段行动清单让我对接下来两周安排一目了然。",
    "面对面拆解了项目技术瓶颈与对比实验设计，解答了困扰许久的疑惑，非常感谢老师！",
    "老师结合致真楼课题组实际案例耐心点拨，既缓解了焦虑又明确了发力方向。",
    "不仅指出了代码与方案中的关键细节，还给出了可落地的复现时间表，点赞！",
)

STUDENT_FEEDBACKS_4: Tuple[str, ...] = (
    "交流节奏紧凑干货满满，回去先把老师推荐的先修资料和基线脚本补齐再约下次深化。",
    "老师对大创方案和分工边界的建议很中肯，团队准备按意见立刻修订初稿。",
    "明确了近期课程与科研轮转的时间平衡策略，接下来会按约定落实周报打卡。",
)


def _q(val: Optional[Any]) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, int):
        return str(val)
    text = str(val).replace("\\", "\\\\").replace("'", "''").replace("\n", "\\n")
    return f"'{text}'"


def _dt(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


def _fmt(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _batch_inserts(table_header: str, tuples: List[str], batch_size: int = 80) -> List[str]:
    out: List[str] = []
    for i in range(0, len(tuples), batch_size):
        chunk = tuples[i : i + batch_size]
        out.append(f"{table_header}\n" + ",\n".join(chunk) + ";")
    return out


def _extract_research_focus(research_area: Optional[str]) -> str:
    """Extract a concise research focus phrase from teacher.research_area without truncating awkwardly."""
    if not research_area:
        return "人工智能基础研究"
    text = research_area.split("：", 1)[-1].strip()
    parts = [p.strip() for p in text.split("、") if p.strip()]
    if not parts:
        return "人工智能前沿方向"
    focus = "、".join(parts[:2])
    return focus[:34]


def _make_location(office_room: str, status: str, cid_num: int) -> str:
    base = (office_room or "沧海校区致真楼10楼").strip()
    if "致真楼10楼" in base and "1008" not in base:
        room_no = 1009 + (cid_num % 18)
        base = f"沧海校区致真楼10楼{room_no}导师研究室"
    if status == "CONFIRMED":
        m1 = 210 + (cid_num * 17) % 780
        m2 = 105 + (cid_num * 29) % 890
        m3 = 110 + (cid_num * 43) % 880
        loc = f"{base}（同步腾讯会议 {m1:03d}-{m2:03d}-{m3:03d}）"
        return loc[:120]
    return base[:120]


# ============================================================================
# 1. Activity Waitlist Builder (~150 rows across 3 grades & 4 statuses)
# ============================================================================

def build_waitlist_data(
    roster: Dict[str, Any],
    activities: Sequence[Dict[str, Any]],
    reg_plan: Dict[int, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    rng = random.Random(20261222)
    class_students: Dict[int, List[int]] = {
        cid: list(sids) for cid, sids in roster["class_student_ids"].items()
    }
    students_by_id = {s["student_id"]: s for s in roster["students"]}

    waitlist_rows: List[Dict[str, Any]] = []
    seen_pairs: Set[Tuple[int, int]] = set()
    next_wid = 1

    # Part A: All current upcoming FULL activities (activity_id = 5, 16, 26)
    upcoming_full_acts = []
    hist_acts_by_class: Dict[int, List[Tuple[int, float, Dict[str, Any]]]] = {1: [], 2: [], 3: []}

    for act in activities:
        aid = int(act["activity_id"])
        cid = int(act["class_id"])
        plan = reg_plan[aid]
        active_stus = [s for s in plan["students"] if s != plan.get("cancel_student")]
        is_full = len(active_stus) == int(act["max_participants"])
        if act["is_historical"]:
            fill_rate = len(active_stus) / float(act["max_participants"])
            hist_acts_by_class[cid].append((1 if is_full else 0, fill_rate, act))
        elif is_full:
            upcoming_full_acts.append(act)

    upcoming_full_acts.sort(key=lambda a: int(a["activity_id"]))

    for act in upcoming_full_acts:
        aid = int(act["activity_id"])
        cid = int(act["class_id"])
        plan = reg_plan[aid]
        reg_all = set(plan["students"])
        last_reg_dt = _dt(plan["base_time"]) + timedelta(
            minutes=max(len(plan["students"]) - 1, 0) * int(plan["step_min"])
        )
        ddl_dt = _dt(act["reg_deadline"])
        join_anchor = min(last_reg_dt + timedelta(minutes=25), _dt("2026-12-18 18:00:00"), ddl_dt - timedelta(hours=4))

        # Strictly exclude PROTECTED_DEMO_STUDENTS (7, 67, 129) so TEST 1 & frontend "加入候补" stay 100% open!
        candidates = [
            s for s in class_students[cid]
            if s not in reg_all
            and s not in PROTECTED_DEMO_STUDENTS
            and students_by_id[s]["account_status"] == "ACTIVE"
        ]
        rng.shuffle(candidates)

        # 5 WAITING students per current FULL activity (15 WAITING total across 3 grades)
        waiting_picks = candidates[:5]
        for idx, sid in enumerate(waiting_picks):
            j_dt = join_anchor + timedelta(minutes=idx * 42 + (aid % 7) * 5)
            if j_dt > ddl_dt - timedelta(hours=1):
                j_dt = ddl_dt - timedelta(hours=1, minutes=(5 - idx) * 10)
            waitlist_rows.append({
                "waitlist_id": next_wid,
                "activity_id": aid,
                "student_id": sid,
                "waitlist_status": "WAITING",
                "queue_note": WAITLIST_WAITING_NOTES[(next_wid + idx) % len(WAITLIST_WAITING_NOTES)],
                "joined_at": _fmt(j_dt),
                "promoted_at": None,
                "cancelled_at": None,
            })
            seen_pairs.add((aid, sid))
            next_wid += 1

        # 2 CANCELLED waitlist entries per current FULL activity (6 CANCELLED total)
        cancelled_picks = candidates[5:7]
        for idx, sid in enumerate(cancelled_picks):
            j_dt = join_anchor + timedelta(minutes=20 + idx * 55)
            c_dt = j_dt + timedelta(hours=3 + idx * 2, minutes=15)
            if c_dt > _dt("2026-12-19 20:00:00"):
                j_dt = _dt("2026-12-17 14:00:00") + timedelta(minutes=idx * 45)
                c_dt = j_dt + timedelta(hours=4)
            waitlist_rows.append({
                "waitlist_id": next_wid,
                "activity_id": aid,
                "student_id": sid,
                "waitlist_status": "CANCELLED",
                "queue_note": WAITLIST_CANCELLED_NOTES[(next_wid + idx) % len(WAITLIST_CANCELLED_NOTES)],
                "joined_at": _fmt(j_dt),
                "promoted_at": None,
                "cancelled_at": _fmt(c_dt),
            })
            seen_pairs.add((aid, sid))
            next_wid += 1

    # Part B: Historical ENDED activities (10 high-demand activities per class = 30 activities)
    # Include all 7 historical FULL activities first, then top fill-rate historical activities across semesters.
    for cid in (1, 2, 3):
        hist_list = hist_acts_by_class[cid]
        hist_list.sort(key=lambda item: (-item[0], -item[1], int(item[2]["activity_id"])))
        selected_hist = [item[2] for item in hist_list[:10]]

        for a_idx, act in enumerate(selected_hist):
            aid = int(act["activity_id"])
            plan = reg_plan[aid]
            created_dt = _dt(act["created_at"])
            ddl_dt = _dt(act["reg_deadline"])
            base_reg_dt = _dt(plan["base_time"])
            step_m = int(plan["step_min"])

            active_pairs = [
                (idx, s) for idx, s in enumerate(plan["students"])
                if s != plan.get("cancel_student")
            ]
            reg_all = set(plan["students"])
            unreg_pool = [
                s for s in class_students[cid]
                if s not in reg_all and students_by_id[s]["account_status"] == "ACTIVE"
            ]
            rng.shuffle(unreg_pool)

            # 2 PROMOTED entries: strictly chosen from students who ARE REGISTERED in activity_registration!
            promoted_pairs = active_pairs[-2:]
            for k, (reg_idx, sid) in enumerate(promoted_pairs):
                if (aid, sid) in seen_pairs:
                    continue
                reg_dt = base_reg_dt + timedelta(minutes=reg_idx * step_m)
                j_dt = reg_dt - timedelta(minutes=50 + k * 35)
                if j_dt < created_dt + timedelta(minutes=15):
                    j_dt = created_dt + timedelta(minutes=15)
                if j_dt >= reg_dt:
                    j_dt = reg_dt - timedelta(minutes=5)
                waitlist_rows.append({
                    "waitlist_id": next_wid,
                    "activity_id": aid,
                    "student_id": sid,
                    "waitlist_status": "PROMOTED",
                    "queue_note": WAITLIST_PROMOTED_NOTES[(next_wid + k) % len(WAITLIST_PROMOTED_NOTES)],
                    "joined_at": _fmt(j_dt),
                    "promoted_at": _fmt(reg_dt),
                    "cancelled_at": None,
                })
                seen_pairs.add((aid, sid))
                next_wid += 1

            # Up to 2 EXPIRED entries from unregistered same-class students (0 if activity had 100% class registration)
            exp_quota = 2 if (a_idx < 6) else 1
            exp_picks = unreg_pool[:exp_quota]
            for k, sid in enumerate(exp_picks):
                if (aid, sid) in seen_pairs:
                    continue
                j_dt = ddl_dt - timedelta(minutes=75 - k * 25)
                if j_dt < created_dt + timedelta(hours=1):
                    j_dt = created_dt + timedelta(hours=1, minutes=k * 15)
                if j_dt > ddl_dt:
                    j_dt = ddl_dt - timedelta(minutes=10 + k * 5)
                waitlist_rows.append({
                    "waitlist_id": next_wid,
                    "activity_id": aid,
                    "student_id": sid,
                    "waitlist_status": "EXPIRED",
                    "queue_note": WAITLIST_EXPIRED_NOTES[(next_wid + k) % len(WAITLIST_EXPIRED_NOTES)],
                    "joined_at": _fmt(j_dt),
                    "promoted_at": None,
                    "cancelled_at": None,
                })
                seen_pairs.add((aid, sid))
                next_wid += 1

            # 1 CANCELLED entry from remaining unregistered same-class students
            canc_picks = unreg_pool[len(exp_picks) : len(exp_picks) + 1]
            for k, sid in enumerate(canc_picks):
                if (aid, sid) in seen_pairs:
                    continue
                j_dt = ddl_dt - timedelta(hours=6, minutes=(aid % 4) * 15)
                if j_dt < created_dt + timedelta(hours=1):
                    j_dt = created_dt + timedelta(hours=1)
                c_dt = j_dt + timedelta(hours=2, minutes=20)
                if c_dt > ddl_dt:
                    c_dt = ddl_dt - timedelta(minutes=15)
                    if j_dt >= c_dt:
                        j_dt = c_dt - timedelta(minutes=45)
                waitlist_rows.append({
                    "waitlist_id": next_wid,
                    "activity_id": aid,
                    "student_id": sid,
                    "waitlist_status": "CANCELLED",
                    "queue_note": WAITLIST_CANCELLED_NOTES[(next_wid + a_idx) % len(WAITLIST_CANCELLED_NOTES)],
                    "joined_at": _fmt(j_dt),
                    "promoted_at": None,
                    "cancelled_at": _fmt(c_dt),
                })
                seen_pairs.add((aid, sid))
                next_wid += 1

    return waitlist_rows


# ============================================================================
# 2. Mentor Consultation Builder (~168 rows across all 57 academic mentors)
# ============================================================================

class _SlotAllocator:
    """Guarantees zero overlapping consultation windows per mentor AND per student (with 15m buffer)."""

    def __init__(self) -> None:
        self.mentor_slots: Dict[int, List[Tuple[datetime, datetime]]] = {}
        self.student_slots: Dict[int, List[Tuple[datetime, datetime]]] = {}

    def _conflicts(self, existing: List[Tuple[datetime, datetime]], st: datetime, en: datetime) -> bool:
        buf = timedelta(minutes=15)
        for ex_s, ex_e in existing:
            if (st - buf) < ex_e and (en + buf) > ex_s:
                return True
        return False

    def allocate(
        self,
        mentor_id: int,
        student_id: int,
        preferred_start: datetime,
        duration_min: int = 45,
        min_dt: Optional[datetime] = None,
        max_dt: Optional[datetime] = None,
    ) -> Tuple[datetime, datetime]:
        slot_hours = ((9, 30), (10, 30), (14, 30), (15, 30), (16, 30), (19, 0))
        cand_start = preferred_start
        if min_dt is not None and cand_start < min_dt:
            cand_start = min_dt + timedelta(days=1)

        m_list = self.mentor_slots.setdefault(mentor_id, [])
        s_list = self.student_slots.setdefault(student_id, [])

        for attempt in range(400):
            if attempt > 0:
                day_shift = attempt // len(slot_hours)
                hr, mn = slot_hours[attempt % len(slot_hours)]
                base_day = preferred_start.replace(hour=hr, minute=mn, second=0) + timedelta(days=day_shift)
                if max_dt is not None and base_day > max_dt:
                    # Wrap backwards within window
                    back_days = (attempt % 25) + 1
                    base_day = max_dt.replace(hour=hr, minute=mn, second=0) - timedelta(days=back_days)
                cand_start = base_day

            cand_end = cand_start + timedelta(minutes=duration_min)
            if min_dt is not None and cand_start < min_dt:
                continue
            if max_dt is not None and cand_end > max_dt:
                continue
            if not self._conflicts(m_list, cand_start, cand_end) and not self._conflicts(s_list, cand_start, cand_end):
                m_list.append((cand_start, cand_end))
                s_list.append((cand_start, cand_end))
                return cand_start, cand_end

        raise RuntimeError(f"Failed to allocate non-overlapping slot for mentor={mentor_id}, student={student_id}")


def build_consultation_data(roster: Dict[str, Any]) -> List[Dict[str, Any]]:
    teachers_by_id = {t["teacher_id"]: t for t in roster["teachers"]}
    students_by_id = {s["student_id"]: s for s in roster["students"]}
    teacher_no_to_id = roster["teacher_no_to_id"]

    mentees_by_teacher: Dict[int, List[Dict[str, Any]]] = {}
    for s in roster["students"]:
        mtid = s["mentor_teacher_id"]
        if mtid is not None:
            mentees_by_teacher.setdefault(int(mtid), []).append(s)

    allocator = _SlotAllocator()
    consultations: List[Dict[str, Any]] = []
    used_nos: Set[str] = set()
    next_cid = 1

    def add_consultation(
        student_id: int,
        topic_category: str,
        target_status: str,
        preferred_start: datetime,
        duration_min: int = 45,
        custom_title: Optional[str] = None,
        custom_agenda: Optional[str] = None,
        custom_minutes: Optional[str] = None,
        custom_followup: Optional[str] = None,
        custom_location: Optional[str] = None,
        want_rating: bool = True,
        preferred_rating: Optional[int] = None,
        variant_idx: int = 0,
    ) -> None:
        nonlocal next_cid
        stu = students_by_id[student_id]
        mtid = stu["mentor_teacher_id"]
        assert mtid is not None, f"Cannot schedule consultation for student #{student_id} without mentor!"
        teacher = teachers_by_id[int(mtid)]
        cid_cls = int(stu["class_id"])
        enroll_floor = ENROLL_FLOOR_BY_CLASS[cid_cls]

        if target_status in ("REQUESTED", "CONFIRMED"):
            win_min = datetime(2027, 2, 20, 9, 0, 0)
            win_max = datetime(2027, 3, 28, 21, 0, 0)
        else:
            win_min = max(enroll_floor + timedelta(days=14), datetime(2024, 9, 20, 9, 0, 0))
            win_max = datetime(2026, 12, 16, 18, 0, 0)

        st_dt, en_dt = allocator.allocate(
            mentor_id=int(mtid),
            student_id=student_id,
            preferred_start=preferred_start,
            duration_min=duration_min,
            min_dt=win_min,
            max_dt=win_max,
        )

        tpl_pool = TOPIC_TEMPLATES[topic_category]
        base_title, base_agenda, base_minutes, base_followup = tpl_pool[variant_idx % len(tpl_pool)]
        focus = _extract_research_focus(teacher.get("research_area"))

        title = custom_title or (
            f"【{focus[:16]}】{base_title}" if topic_category == "RESEARCH_LAB" else base_title
        )
        title = title[:120]
        agenda = custom_agenda or f"结合导师{focus}方向及本学期学习进度：{base_agenda}"
        location = custom_location or _make_location(teacher["office_room"], target_status, next_cid)

        # Compute strictly valid timestamps: created_at < confirmed_at < scheduled_start < scheduled_end <= completed_at
        if target_status == "REQUESTED":
            created_dt = datetime(2026, 12, 12 + (next_cid % 7), 10 + (next_cid % 8), (next_cid * 11) % 55, 0)
            confirmed_dt = None
            completed_dt = None
            cancel_dt = None
            noshow_dt = None
        elif target_status == "CONFIRMED":
            created_dt = datetime(2026, 12, 8 + (next_cid % 6), 9 + (next_cid % 7), (next_cid * 13) % 55, 0)
            confirmed_dt = created_dt + timedelta(hours=5 + (next_cid % 14), minutes=20)
            if confirmed_dt > datetime(2026, 12, 19, 20, 0, 0):
                confirmed_dt = datetime(2026, 12, 18, 16, 30, 0)
            completed_dt = None
            cancel_dt = None
            noshow_dt = None
        elif target_status == "COMPLETED":
            created_dt = max(enroll_floor + timedelta(hours=12), st_dt - timedelta(days=4, hours=2))
            confirmed_dt = created_dt + timedelta(hours=6 + (next_cid % 12), minutes=15)
            if confirmed_dt >= st_dt:
                confirmed_dt = st_dt - timedelta(hours=4)
                if created_dt >= confirmed_dt:
                    created_dt = confirmed_dt - timedelta(hours=4)
            completed_dt = en_dt + timedelta(minutes=25 + (next_cid % 45))
            if completed_dt > datetime(2026, 12, 19, 21, 0, 0):
                completed_dt = datetime(2026, 12, 19, 20, 0, 0)
            cancel_dt = None
            noshow_dt = None
        elif target_status == "CANCELLED":
            created_dt = max(enroll_floor + timedelta(hours=12), st_dt - timedelta(days=5))
            cancel_dt = created_dt + timedelta(hours=10 + (next_cid % 18))
            if cancel_dt >= st_dt:
                cancel_dt = st_dt - timedelta(hours=3)
            confirmed_dt = None
            completed_dt = None
            noshow_dt = None
        else:  # NO_SHOW
            created_dt = max(enroll_floor + timedelta(hours=12), st_dt - timedelta(days=4))
            confirmed_dt = created_dt + timedelta(hours=8)
            if confirmed_dt >= st_dt:
                confirmed_dt = st_dt - timedelta(hours=3)
            noshow_dt = en_dt + timedelta(minutes=20)
            completed_dt = None
            cancel_dt = None

        minutes_val: Optional[str] = None
        followup_val: Optional[str] = None
        rating_val: Optional[int] = None
        feedback_val: Optional[str] = None

        if target_status == "COMPLETED":
            minutes_val = custom_minutes or (
                f"【{teacher['real_name']}导师指导纪要·{focus}】{base_minutes}"
            )
            followup_val = (custom_followup or base_followup)[:255]
            if want_rating:
                rating_val = preferred_rating if preferred_rating is not None else (5 if (next_cid % 5 != 0) else 4)
                fb_pool = STUDENT_FEEDBACKS_5 if rating_val == 5 else STUDENT_FEEDBACKS_4
                feedback_val = fb_pool[next_cid % len(fb_pool)][:255]
        elif target_status == "NO_SHOW":
            minutes_val = "学生因临时专业课实验调试超时未能按时到场，已电话沟通确认情况并提醒下次提前在系统取消或改期。"
            followup_val = "学生一周内重新提交线上约谈时段申请"

        cno = f"MC{st_dt.strftime('%Y%m%d')}{next_cid:03d}"
        assert cno not in used_nos
        used_nos.add(cno)

        consultations.append({
            "consultation_id": next_cid,
            "consultation_no": cno,
            "student_id": student_id,
            "mentor_teacher_id": int(mtid),
            "topic_category": topic_category,
            "topic_title": title,
            "student_agenda": agenda,
            "scheduled_start": _fmt(st_dt),
            "scheduled_end": _fmt(en_dt),
            "meeting_location": location,
            "target_status": target_status,
            "mentor_minutes": minutes_val,
            "follow_up_action": followup_val,
            "student_rating": rating_val,
            "student_feedback": feedback_val,
            "confirmed_at": _fmt(confirmed_dt) if confirmed_dt else None,
            "completed_at": _fmt(completed_dt) if completed_dt else None,
            "cancel_at": _fmt(cancel_dt) if cancel_dt else None,
            "noshow_at": _fmt(noshow_dt) if noshow_dt else None,
            "created_at": _fmt(created_dt),
        })
        next_cid += 1

    # ------------------------------------------------------------------------
    # Anchor 1: Demo student_id=7 (许明川) <-> 程砚秋 (T2024007, teacher_id=8)
    # Must have >=1 REQUESTED, >=1 CONFIRMED, >=2 COMPLETED!
    # Plus all other mentees of 程砚秋 across 2024/2025/2026 (total 15 rows)!
    # ------------------------------------------------------------------------
    cheng_tid = teacher_no_to_id["T2024007"]
    assert students_by_id[7]["mentor_teacher_id"] == cheng_tid, "student_id=7 must remain paired with T2024007!"

    # 许明川 (student_id=7, 2024级): 2 COMPLETED + 1 CONFIRMED + 1 REQUESTED
    add_consultation(
        student_id=7,
        topic_category="ACADEMIC_PLAN",
        target_status="COMPLETED",
        preferred_start=datetime(2025, 11, 12, 14, 30, 0),
        custom_title="大二学年具身视觉基础课选修与工业大数据科研轮转规划",
        custom_agenda="汇报大二秋《数据结构》与《机器学习导论》学习进度，请教程砚秋老师进组开展人体步态识别与智能感知课题需要优先补齐的开源工具栈。",
        custom_minutes="与学生详细梳理了计算机视觉与步态识别方向的先修知识图谱，建议先熟练掌握PyTorch分布式数据加载与OpenGait开源框架，每周三下午旁听致真楼10楼组会并在寒假前完成首个基线复现。",
        custom_followup="11月底前在致腾楼223机房跑通OpenGait基础模型并提交复现实验记录",
        preferred_rating=5,
    )
    add_consultation(
        student_id=7,
        topic_category="RESEARCH_LAB",
        target_status="COMPLETED",
        preferred_start=datetime(2026, 10, 21, 15, 0, 0),
        custom_title="人体步态识别跨视角特征对齐与VLA具身感知文献精读复盘",
        custom_agenda="汇报近期在CASIA-B与GREW步态数据集上复现跨视角特征对齐模块的实验结果，分析雨雾遮挡场景下轮廓提取噪声偏大的原因并请教改进方向。",
        custom_minutes="逐项核对了跨视角消融实验表格与特征热力图可视化，肯定了复现脚本的工程规范性；建议引入多尺度时序注意力抑制衣着与遮挡干扰，并尝试将轻量化视觉编码器接入课题组具身感知验证平台。",
        custom_followup="两周内完成遮挡鲁棒性消融实验补充，并在致真楼10楼课题组双周会做15分钟汇报",
        preferred_rating=5,
    )
    add_consultation(
        student_id=7,
        topic_category="COMPETITION",
        target_status="CONFIRMED",
        preferred_start=datetime(2027, 2, 26, 14, 30, 0),
        custom_title="“挑战杯”与国家级大创中期原型系统演示方案与消融指标打磨",
        custom_agenda="携带大创具身视觉感知原型系统的最新帧率压测数据与答辩演示脚本，请程砚秋老师现场把关创新点提炼与对比基线完整性。",
        custom_location="沧海校区致真楼10楼1018导师研究室（同步腾讯会议 882-406-915）",
    )
    add_consultation(
        student_id=7,
        topic_category="RESEARCH_LAB",
        target_status="REQUESTED",
        preferred_start=datetime(2027, 3, 4, 15, 0, 0),
        custom_title="大三下生成式视觉数据增强与暑期科研实习课题衔接咨询",
        custom_agenda="希望请教程砚秋老师如何利用生成式视觉模型扩充少样本步态异常姿态数据，并咨询大三暑期科研实践与论文投稿时间节点规划。",
        custom_location="沧海校区致真楼10楼导师研究室",
    )

    # Other mentees of 程砚秋 across 2025级 (65, 66, 110) and 2026级 (126)
    cheng_other_specs: List[Tuple[int, str, str, datetime, bool]] = [
        # 2025级 董瑞阳 (65)
        (65, "ACADEMIC_PLAN", "COMPLETED", datetime(2025, 10, 29, 14, 30, 0), True),
        (65, "RESEARCH_LAB", "COMPLETED", datetime(2026, 5, 14, 15, 30, 0), True),
        (65, "CAREER_GROWTH", "CONFIRMED", datetime(2027, 2, 25, 15, 30, 0), False),
        # 2025级 蒋柏枫 (66)
        (66, "CARE_CHECKIN", "COMPLETED", datetime(2025, 11, 20, 16, 0, 0), True),
        (66, "COMPETITION", "COMPLETED", datetime(2026, 11, 11, 14, 30, 0), False),
        (66, "RESEARCH_LAB", "REQUESTED", datetime(2027, 3, 5, 14, 30, 0), False),
        # 2025级 蔡星瑶 (110)
        (110, "RESEARCH_LAB", "COMPLETED", datetime(2026, 10, 28, 16, 0, 0), True),
        (110, "ACADEMIC_PLAN", "CONFIRMED", datetime(2027, 3, 2, 10, 0, 0), False),
        # 2026级 丁浩恒 (126)
        (126, "CARE_CHECKIN", "COMPLETED", datetime(2026, 10, 15, 14, 30, 0), True),
        (126, "ACADEMIC_PLAN", "CONFIRMED", datetime(2027, 2, 27, 10, 0, 0), False),
        (126, "RESEARCH_LAB", "REQUESTED", datetime(2027, 3, 9, 15, 0, 0), False),
    ]
    for idx, (sid, tcat, st, dt_pref, wr) in enumerate(cheng_other_specs):
        assert students_by_id[sid]["mentor_teacher_id"] == cheng_tid
        add_consultation(sid, tcat, st, dt_pref, want_rating=wr, variant_idx=idx)

    # ------------------------------------------------------------------------
    # Anchor 2: 2025级 Demo (student_id=67 纪轩恺) & 2026级 Demo (student_id=129 阮明硕)
    # ------------------------------------------------------------------------
    demo_specs: List[Tuple[int, str, str, datetime, bool]] = [
        (67, "RESEARCH_LAB", "COMPLETED", datetime(2026, 10, 14, 15, 0, 0), True),
        (67, "COMPETITION", "CONFIRMED", datetime(2027, 2, 26, 15, 30, 0), False),
        (67, "ACADEMIC_PLAN", "REQUESTED", datetime(2027, 3, 6, 14, 30, 0), False),
        (129, "CARE_CHECKIN", "COMPLETED", datetime(2026, 10, 18, 14, 30, 0), True),
        (129, "ACADEMIC_PLAN", "CONFIRMED", datetime(2027, 2, 28, 10, 0, 0), False),
        (129, "RESEARCH_LAB", "REQUESTED", datetime(2027, 3, 8, 15, 30, 0), False),
    ]
    for idx, (sid, tcat, st, dt_pref, wr) in enumerate(demo_specs):
        add_consultation(sid, tcat, st, dt_pref, want_rating=wr, variant_idx=idx + 1)

    # ------------------------------------------------------------------------
    # Anchor 3: Full coverage of ALL remaining 56 academic mentors (teacher_id = 2..58)
    # Target total ~168 rows (currently 15 + 6 = 21 -> add ~147 rows across other 56 mentors)
    # ------------------------------------------------------------------------
    other_mentor_ids = [
        t["teacher_id"] for t in roster["teachers"]
        if t["teacher_id"] != 1 and t["teacher_id"] != cheng_tid
    ]
    assert len(other_mentor_ids) == 56

    # Historical base date pools by student class_id (strictly >= cohort enrollment)
    hist_dates_by_class: Dict[int, List[datetime]] = {
        1: [
            datetime(2024, 10, 23, 14, 30, 0),
            datetime(2024, 12, 4, 15, 30, 0),
            datetime(2025, 3, 19, 14, 30, 0),
            datetime(2025, 5, 14, 16, 0, 0),
            datetime(2025, 10, 22, 14, 30, 0),
            datetime(2025, 12, 10, 15, 0, 0),
            datetime(2026, 4, 8, 14, 30, 0),
            datetime(2026, 6, 3, 15, 30, 0),
            datetime(2026, 10, 20, 14, 30, 0),
            datetime(2026, 11, 25, 15, 0, 0),
        ],
        2: [
            datetime(2025, 10, 16, 14, 30, 0),
            datetime(2025, 11, 27, 15, 30, 0),
            datetime(2026, 3, 18, 14, 30, 0),
            datetime(2026, 5, 6, 16, 0, 0),
            datetime(2026, 6, 24, 14, 30, 0),
            datetime(2026, 9, 23, 15, 0, 0),
            datetime(2026, 10, 28, 14, 30, 0),
            datetime(2026, 11, 19, 15, 30, 0),
            datetime(2026, 12, 2, 14, 30, 0),
        ],
        3: [
            datetime(2026, 9, 24, 14, 30, 0),
            datetime(2026, 10, 14, 15, 30, 0),
            datetime(2026, 10, 29, 14, 30, 0),
            datetime(2026, 11, 12, 16, 0, 0),
            datetime(2026, 11, 26, 14, 30, 0),
            datetime(2026, 12, 4, 15, 0, 0),
            datetime(2026, 12, 10, 14, 30, 0),
        ],
    }

    # Build deterministic status plan for the 56 other mentors:
    # 35 mentors get 3 consultations, 21 mentors get 2 consultations -> 105 + 42 = 147 -> total 168 rows!
    noshow_assigned_classes: Set[int] = set()
    for m_idx, mtid in enumerate(other_mentor_ids):
        mentees = mentees_by_teacher.get(mtid, [])
        assert len(mentees) >= 1, f"Academic mentor teacher_id={mtid} has 0 mentees!"
        # Avoid stacking too many extra rows on demo students 67/129 who already have 3 rows
        preferred_mentees = [s for s in mentees if s["student_id"] not in (67, 129)] or mentees
        quota = 3 if m_idx < 35 else 2

        for slot_i in range(quota):
            stu = preferred_mentees[(m_idx + slot_i) % len(preferred_mentees)]
            sid = int(stu["student_id"])
            cid_cls = int(stu["class_id"])
            tcat = TOPIC_CATEGORIES[(m_idx * 2 + slot_i) % len(TOPIC_CATEGORIES)]

            # Status mix across 147 rows: ~96 COMPLETED, ~19 CONFIRMED, ~20 REQUESTED, ~9 CANCELLED, 3 NO_SHOW
            if slot_i == 0:
                status = "COMPLETED"
            elif slot_i == 1:
                if m_idx % 6 == 0:
                    status = "CONFIRMED"
                elif m_idx % 6 == 1:
                    status = "REQUESTED"
                elif m_idx % 12 == 5:
                    status = "CANCELLED"
                elif cid_cls not in noshow_assigned_classes and m_idx >= 18:
                    status = "NO_SHOW"
                    noshow_assigned_classes.add(cid_cls)
                else:
                    status = "COMPLETED"
            else:  # slot_i == 2 (35 rows)
                mod = m_idx % 7
                if mod in (0, 1):
                    status = "CONFIRMED"
                elif mod in (2, 3):
                    status = "REQUESTED"
                elif mod == 4:
                    status = "CANCELLED"
                else:
                    status = "COMPLETED"

            if status in ("REQUESTED", "CONFIRMED"):
                pref_dt = datetime(2027, 2, 22, 14, 30, 0) + timedelta(
                    days=(m_idx * 3 + slot_i * 5) % 28,
                    hours=((m_idx + slot_i) % 3),
                )
            else:
                pool = hist_dates_by_class[cid_cls]
                pref_dt = pool[(m_idx + slot_i * 3) % len(pool)] + timedelta(
                    days=(m_idx % 5),
                    hours=(slot_i % 2),
                )

            want_rating = (status == "COMPLETED") and ((m_idx + slot_i) % 7 != 0)
            add_consultation(
                student_id=sid,
                topic_category=tcat,
                target_status=status,
                preferred_start=pref_dt,
                want_rating=want_rating,
                variant_idx=m_idx + slot_i,
            )

    return consultations


# ============================================================================
# 3. SQL Emitter (Waitlist Bypass Guard + Consultation Native CDC State Machine)
# ============================================================================

def emit_waitlist_and_consultation_sql(
    waitlist_rows: Sequence[Dict[str, Any]],
    consult_rows: Sequence[Dict[str, Any]],
) -> Tuple[List[str], int]:
    lines: List[str] = []

    # --- Part 1: activity_waitlist ---
    lines.append(
        f"-- [6/6-A] Activity Waitlist Queue ({len(waitlist_rows)} rows across 3 grades: WAITING/PROMOTED/CANCELLED/EXPIRED)"
    )
    lines.append("SET @seed_bypass_waitlist_guard = 1;")
    wl_tuples = [
        f"({w['waitlist_id']},{w['activity_id']},{w['student_id']},{_q(w['waitlist_status'])},"
        f"{_q(w['queue_note'])},{_q(w['joined_at'])},{_q(w['promoted_at'])},{_q(w['cancelled_at'])})"
        for w in waitlist_rows
    ]
    lines.extend(_batch_inserts(
        "INSERT INTO activity_waitlist (waitlist_id, activity_id, student_id, waitlist_status, queue_note, joined_at, promoted_at, cancelled_at) VALUES",
        wl_tuples,
        80,
    ))
    lines.append("SET @seed_bypass_waitlist_guard = NULL;")
    lines.append("")

    # --- Part 2: mentor_consultation (Initial REQUESTED bulk INSERT + chronological UPDATE state machine -> CDC) ---
    lines.append(
        f"-- [6/6-B] Mentor Consultations ({len(consult_rows)} rows across 57 BDSC/AI mentors; UPDATE transitions fire trg_cdc_after_consult_update)"
    )
    mc_tuples = [
        f"({c['consultation_id']},{_q(c['consultation_no'])},{c['student_id']},{c['mentor_teacher_id']},"
        f"{_q(c['topic_category'])},{_q(c['topic_title'])},{_q(c['student_agenda'])},"
        f"{_q(c['scheduled_start'])},{_q(c['scheduled_end'])},{_q(c['meeting_location'])},"
        f"'REQUESTED',NULL,NULL,NULL,NULL,NULL,NULL,{_q(c['created_at'])})"
        for c in consult_rows
    ]
    lines.extend(_batch_inserts(
        "INSERT INTO mentor_consultation (consultation_id, consultation_no, student_id, mentor_teacher_id, topic_category, topic_title, student_agenda, scheduled_start, scheduled_end, meeting_location, consultation_status, mentor_minutes, follow_up_action, student_rating, student_feedback, confirmed_at, completed_at, created_at) VALUES",
        mc_tuples,
        50,
    ))

    cdc_events: List[Tuple[str, int, str]] = []
    for c in consult_rows:
        cid_num = int(c["consultation_id"])
        tstat = c["target_status"]
        if tstat == "REQUESTED":
            continue
        if tstat == "CONFIRMED":
            ts_conf = c["confirmed_at"]
            cdc_events.append((
                ts_conf,
                cid_num * 10 + 1,
                f"SET @sim_biz_time={_q(ts_conf)}; UPDATE mentor_consultation SET consultation_status='CONFIRMED', confirmed_at={_q(ts_conf)} WHERE consultation_id={cid_num};",
            ))
        elif tstat == "COMPLETED":
            ts_conf = c["confirmed_at"]
            ts_comp = c["completed_at"]
            cdc_events.append((
                ts_conf,
                cid_num * 10 + 1,
                f"SET @sim_biz_time={_q(ts_conf)}; UPDATE mentor_consultation SET consultation_status='CONFIRMED', confirmed_at={_q(ts_conf)} WHERE consultation_id={cid_num};",
            ))
            cdc_events.append((
                ts_comp,
                cid_num * 10 + 2,
                f"SET @sim_biz_time={_q(ts_comp)}; UPDATE mentor_consultation SET consultation_status='COMPLETED', mentor_minutes={_q(c['mentor_minutes'])}, follow_up_action={_q(c['follow_up_action'])}, student_rating={_q(c['student_rating'])}, student_feedback={_q(c['student_feedback'])}, completed_at={_q(ts_comp)} WHERE consultation_id={cid_num};",
            ))
        elif tstat == "CANCELLED":
            ts_canc = c["cancel_at"]
            cdc_events.append((
                ts_canc,
                cid_num * 10 + 1,
                f"SET @sim_biz_time={_q(ts_canc)}; UPDATE mentor_consultation SET consultation_status='CANCELLED' WHERE consultation_id={cid_num};",
            ))
        elif tstat == "NO_SHOW":
            ts_conf = c["confirmed_at"]
            ts_ns = c["noshow_at"]
            cdc_events.append((
                ts_conf,
                cid_num * 10 + 1,
                f"SET @sim_biz_time={_q(ts_conf)}; UPDATE mentor_consultation SET consultation_status='CONFIRMED', confirmed_at={_q(ts_conf)} WHERE consultation_id={cid_num};",
            ))
            cdc_events.append((
                ts_ns,
                cid_num * 10 + 2,
                f"SET @sim_biz_time={_q(ts_ns)}; UPDATE mentor_consultation SET consultation_status='NO_SHOW', mentor_minutes={_q(c['mentor_minutes'])}, follow_up_action={_q(c['follow_up_action'])} WHERE consultation_id={cid_num};",
            ))

    cdc_events.sort(key=lambda x: (x[0], x[1]))
    lines.append("-- Chronological mentor consultation state transitions (triggers trg_cdc_after_consult_update)")
    for _, _, stmt in cdc_events:
        lines.append(stmt)
    lines.append("SET @sim_biz_time = NULL;")
    lines.append("")

    return lines, len(cdc_events)


# ============================================================================
# 4. Strict Mathematical, Anchor & Constraint Self-Validator
# ============================================================================

def validate_mod5_invariants(
    waitlist_rows: Sequence[Dict[str, Any]],
    consult_rows: Sequence[Dict[str, Any]],
    roster: Dict[str, Any],
    activities: Sequence[Dict[str, Any]],
    reg_plan: Dict[int, Dict[str, Any]],
) -> None:
    students_by_id = {s["student_id"]: s for s in roster["students"]}
    act_by_id = {int(a["activity_id"]): a for a in activities}
    teacher_no_to_id = roster["teacher_no_to_id"]

    # --- 1. Validate activity_waitlist ---
    assert 120 <= len(waitlist_rows) <= 180, f"Waitlist row count {len(waitlist_rows)} outside [120, 180]!"
    wl_pairs: Set[Tuple[int, int]] = set()
    wl_status_cnt: Dict[str, int] = {}
    wl_class_cnt: Dict[int, int] = {1: 0, 2: 0, 3: 0}

    for w in waitlist_rows:
        aid = int(w["activity_id"])
        sid = int(w["student_id"])
        st = w["waitlist_status"]
        assert (aid, sid) not in wl_pairs, f"Duplicate waitlist ({aid}, {sid})"
        wl_pairs.add((aid, sid))

        act = act_by_id[aid]
        stu = students_by_id[sid]
        assert stu["class_id"] == act["class_id"], f"Cross-class waitlist: act={aid}, stu={sid}"
        assert stu["account_status"] == "ACTIVE", f"Inactive student in waitlist: stu={sid}"
        assert len(w["queue_note"] or "") <= 200, f"queue_note too long on waitlist #{w['waitlist_id']}"

        plan = reg_plan[aid]
        active_regs = {s for s in plan["students"] if s != plan.get("cancel_student")}
        if st == "WAITING":
            assert not act["is_historical"], f"WAITING on historical activity #{aid}"
            assert len(active_regs) == int(act["max_participants"]), f"WAITING on non-FULL activity #{aid}"
            assert sid not in set(plan["students"]), f"WAITING student {sid} already in activity_registration for #{aid}"
            assert w["promoted_at"] is None and w["cancelled_at"] is None
        elif st == "PROMOTED":
            assert sid in active_regs, f"PROMOTED student {sid} must be REGISTERED in activity #{aid}"
            assert w["promoted_at"] is not None and _dt(w["promoted_at"]) >= _dt(w["joined_at"])
            assert w["cancelled_at"] is None
        elif st == "CANCELLED":
            assert w["cancelled_at"] is not None and _dt(w["cancelled_at"]) >= _dt(w["joined_at"])
            assert w["promoted_at"] is None
        elif st == "EXPIRED":
            assert act["is_historical"], f"EXPIRED on non-historical activity #{aid}"
            assert w["promoted_at"] is None and w["cancelled_at"] is None
        else:
            raise AssertionError(f"Invalid waitlist_status: {st}")

        wl_status_cnt[st] = wl_status_cnt.get(st, 0) + 1
        wl_class_cnt[int(act["class_id"])] += 1

    assert (5, 7) not in wl_pairs, "CRITICAL: student_id=7 (许明川) must NOT be in activity #5 waitlist!"
    assert (16, 67) not in wl_pairs, "Demo student 67 must NOT be in activity #16 waitlist!"
    assert (26, 129) not in wl_pairs, "Demo student 129 must NOT be in activity #26 waitlist!"
    assert set(wl_status_cnt.keys()) == {"WAITING", "PROMOTED", "CANCELLED", "EXPIRED"}
    for cid in (1, 2, 3):
        assert wl_class_cnt[cid] >= 30, f"Class {cid} waitlist coverage too low: {wl_class_cnt[cid]}"

    # --- 2. Validate mentor_consultation ---
    assert 150 <= len(consult_rows) <= 180, f"Consultation row count {len(consult_rows)} outside [150, 180]!"
    seen_cnos: Set[str] = set()
    mentors_covered: Set[int] = set()
    topics_covered: Set[str] = set()
    statuses_covered: Set[str] = set()
    mentor_intervals: Dict[int, List[Tuple[datetime, datetime, int]]] = {}
    stu7_statuses: Dict[str, int] = {}
    cheng_tid = teacher_no_to_id["T2024007"]
    cheng_grades_covered: Set[int] = set()
    cheng_mentees_covered: Set[int] = set()

    for c in consult_rows:
        cid_num = int(c["consultation_id"])
        sid = int(c["student_id"])
        mtid = int(c["mentor_teacher_id"])
        tstat = c["target_status"]
        stu = students_by_id[sid]

        assert stu["mentor_teacher_id"] is not None, f"Consultation #{cid_num} assigned to mentorless student #{sid}!"
        assert int(stu["mentor_teacher_id"]) == mtid, f"Consultation #{cid_num} mentor mismatch: {mtid} != {stu['mentor_teacher_id']}"
        assert c["consultation_no"] not in seen_cnos and len(c["consultation_no"]) <= 30
        seen_cnos.add(c["consultation_no"])
        assert len(c["topic_title"]) <= 120
        assert len(c["meeting_location"]) <= 120
        assert len(c["follow_up_action"] or "") <= 255
        assert len(c["student_feedback"] or "") <= 255

        st_dt = _dt(c["scheduled_start"])
        en_dt = _dt(c["scheduled_end"])
        cr_dt = _dt(c["created_at"])
        assert en_dt > st_dt, f"Consultation #{cid_num} scheduled_end <= scheduled_start"
        assert cr_dt >= ENROLL_FLOOR_BY_CLASS[int(stu["class_id"])], f"Consultation #{cid_num} before enrollment"
        assert st_dt >= ENROLL_FLOOR_BY_CLASS[int(stu["class_id"])]

        if tstat == "COMPLETED":
            assert c["mentor_minutes"] is not None and c["completed_at"] is not None and c["confirmed_at"] is not None
            assert cr_dt <= _dt(c["confirmed_at"]) < st_dt < en_dt <= _dt(c["completed_at"])
            if c["student_rating"] is not None:
                assert 1 <= int(c["student_rating"]) <= 5
        elif tstat == "CONFIRMED":
            assert c["confirmed_at"] is not None and c["completed_at"] is None
            assert cr_dt <= _dt(c["confirmed_at"]) < st_dt
            assert c["student_rating"] is None and c["mentor_minutes"] is None
        elif tstat == "REQUESTED":
            assert c["confirmed_at"] is None and c["completed_at"] is None and c["student_rating"] is None
            assert st_dt > datetime(2027, 1, 1, 0, 0, 0)
        elif tstat == "CANCELLED":
            assert c["confirmed_at"] is None and c["completed_at"] is None and c["student_rating"] is None
        elif tstat == "NO_SHOW":
            assert c["confirmed_at"] is not None and c["completed_at"] is None and c["student_rating"] is None
        else:
            raise AssertionError(f"Invalid consultation_status: {tstat}")

        # Verify ZERO mentor time-slot overlap across ALL rows of the same mentor
        for ex_s, ex_e, ex_id in mentor_intervals.setdefault(mtid, []):
            assert not (st_dt < ex_e and en_dt > ex_s), (
                f"Mentor #{mtid} overlap between consultation #{ex_id} and #{cid_num}!"
            )
        mentor_intervals[mtid].append((st_dt, en_dt, cid_num))

        mentors_covered.add(mtid)
        topics_covered.add(c["topic_category"])
        statuses_covered.add(tstat)
        if sid == 7:
            stu7_statuses[tstat] = stu7_statuses.get(tstat, 0) + 1
        if mtid == cheng_tid:
            cheng_grades_covered.add(int(stu["class_id"]))
            cheng_mentees_covered.add(sid)

    assert len(mentors_covered) == 57, f"Expected all 57 academic mentors covered, got {len(mentors_covered)}"
    assert topics_covered == set(TOPIC_CATEGORIES), f"Missing topic categories: {set(TOPIC_CATEGORIES) - topics_covered}"
    assert {"REQUESTED", "CONFIRMED", "COMPLETED", "CANCELLED"}.issubset(statuses_covered)
    assert stu7_statuses.get("REQUESTED", 0) >= 1, f"student_id=7 missing REQUESTED consultation: {stu7_statuses}"
    assert stu7_statuses.get("CONFIRMED", 0) >= 1, f"student_id=7 missing CONFIRMED consultation: {stu7_statuses}"
    assert stu7_statuses.get("COMPLETED", 0) >= 2, f"student_id=7 needs >=2 COMPLETED consultations: {stu7_statuses}"
    assert cheng_grades_covered == {1, 2, 3}, f"程砚秋 must cover all 3 grades: {cheng_grades_covered}"
    expected_cheng_mentees = {s["student_id"] for s in roster["students"] if s["mentor_teacher_id"] == cheng_tid}
    assert cheng_mentees_covered == expected_cheng_mentees, (
        f"程砚秋 missing mentees: {expected_cheng_mentees - cheng_mentees_covered}"
    )
