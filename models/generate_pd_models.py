#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SAP PowerDesigner 16.7 原生三层数据模型生成器（CDM / LDM / PDM · v12.0）
================================================================================
项目：《深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台》（2024 级 IEEE 荣誉特色班 · IEEE202401）
产出文件：
  1. IEEE_Class_Affairs_Platform.cdm  (Conceptual Data Model, E/R + Merise)
     - 24 个业务实体（含 CDC 审计哈希链实体、活动候补实体与导师约谈实体）+ 2 个带自身属性的 Merise 多对多关联 (notice_read, fee_payment)
     - 3 条 1:1 联系（显式指定 DominantRole=A）+ 44 条 1:N 联系 + 4 条 AssociationLink
     - DataItem 禁用 UniqueCode，每个属性独立绑定专属 DataItem
  2. IEEE_Class_Affairs_Platform.ldm  (Logical Data Model, Entity/Relationship)
     - 26 个逻辑实体（24 个主实体 + 2 个多对多转换出的复合主键关联实体）
     - 完整主标识符、候选唯一标识符、外键迁移属性与 51 条逻辑联系（含 RelationshipJoin）
  3. IEEE_Class_Affairs_Platform.pdm  (Physical Data Model, MySQL 5.0 Target)
     - 26 张 MySQL 3NF/BCNF 物理表（290 列，含 4 个虚拟/存储生成列，精确对应 database/01_schema_tables.sql）
     - 51 条外键引用（唯一约束名 fk_*）、27 个高频复合索引 + 5 个 ngram 全文索引（共 32 个 o:TableIndex）
     - 5 个显式列名视图（o:View，共 122 个视图列，严禁 SELECT *）
  4. 五大业务泳道 + 视图区 + 审计安全区网格化画布排布（5 列 × 7 行 Diagram Layout）：
     - 严格计算所有 EntitySymbol / AssociationSymbol / TableSymbol / ViewSymbol 的 a:Rect 矩形，
       保证 100% 零重叠、最小边缘净间距 >= 11000、正交折线路由整洁美观。
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape, quoteattr

BASE_DIR = Path(__file__).resolve().parent
TIMESTAMP = 1733500800
CREATOR = "IEEE202401_Architect"
PD_VERSION = "16.7.0.6372"

NAMESPACE_SEED = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")


def det_guid(scope: str, key: str) -> str:
    """生成确定性大写 UUID 字符串（不含花括号）。"""
    return str(uuid.uuid5(NAMESPACE_SEED, f"IEEE202401::{scope}::{key}")).upper()


class IdAllocator:
    """PowerDesigner 内部递增对象引用号分配器 (o1, o2, ...)。"""

    def __init__(self) -> None:
        self._counter = 0

    def next_id(self) -> str:
        self._counter += 1
        return f"o{self._counter}"

    @property
    def total(self) -> int:
        return self._counter


def bgr_color(r: int, g: int, b: int) -> int:
    """将 RGB 转换为 PowerDesigner Windows COLORREF 24位整数 (R + G*256 + B*65536)。"""
    return (r & 0xFF) + ((g & 0xFF) << 8) + ((b & 0xFF) << 16)


# 五大业务分区与视图专区柔和学术配色（填充色 FillColor, 边框色 LineColor）
ZONE_PALETTE: Dict[int, Tuple[int, int, str]] = {
    1: (bgr_color(239, 246, 255), bgr_color(37, 99, 235), "一区：组织架构与角色权限域"),
    2: (bgr_color(236, 253, 245), bgr_color(5, 150, 105), "二区：第二课堂活动与考勤域"),
    3: (bgr_color(255, 251, 235), bgr_color(217, 119, 6), "三区：阳光班费与财务审计域"),
    4: (bgr_color(245, 243, 255), bgr_color(124, 58, 237), "四区：通知督办、请假与公告域"),
    5: (bgr_color(236, 254, 255), bgr_color(8, 145, 178), "五区：民主评优与投票域"),
    6: (bgr_color(254, 252, 232), bgr_color(202, 138, 4), "视图区：显式列名统计公示视图"),
    7: (bgr_color(254, 242, 242), bgr_color(185, 28, 28), "审计安全区：防篡改JSON CDC哈希链域"),
}


# ============================================================================
# 1. 核心元数据定义（与 database/01_schema_tables.sql 100% 严格对齐）
# ============================================================================
# 字段定义格式:
# (code, cn_name, cdm_type, length, precision, mysql_type, mandatory, is_pk, is_fk, identity, default_val, comment)
ColSpec = Tuple[
    str,            # 0: code
    str,            # 1: cn_name
    str,            # 2: cdm_ldm_type (e.g. I, SI, A64, VA100, DC10,2, D, DT, TXT)
    Optional[int],  # 3: length
    Optional[int],  # 4: precision
    str,            # 5: mysql_type
    bool,           # 6: mandatory
    bool,           # 7: is_pk
    bool,           # 8: is_fk (True 表示在 CDM 中不作为实体固有属性，而在 LDM/PDM 中作为外键迁移属性出现)
    bool,           # 9: identity (AUTO_INCREMENT)
    Optional[str],  # 10: default_val
    str,            # 11: comment
]


TABLES_METADATA: List[Dict[str, Any]] = [
    # ------------------------ Zone 1: 组织架构与角色权限域 ------------------------
    {
        "code": "class_info",
        "name": "班级信息",
        "comment": "班级基础信息表（2024级IEEE荣誉特色班等建制档案）",
        "zone": 1,
        "grid": (0, 0),  # (col, row)
        "is_association": False,
        "unique_keys": [("uk_class_code", "班级编码唯一约束", ["class_code"])],
        "columns": [
            ("class_id", "班级主键ID", "I", None, None, "int", True, True, False, True, None, "班级主键ID"),
            ("class_code", "班级唯一编码", "VA20", 20, None, "varchar(20)", True, False, False, False, None, "班级唯一编码（如IEEE202401）"),
            ("class_name", "班级官方全称", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "班级官方全称"),
            ("grade_year", "入学年级", "I", None, None, "int", True, False, False, False, None, "入学年级（如2024）"),
            ("major_name", "所属专业名称", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "所属专业名称"),
            ("department_name", "所属学院名称", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "所属学院名称"),
            ("student_count", "在籍学生人数", "I", None, None, "int", True, False, False, False, "0", "班级在籍学生人数"),
            ("advisor_summary", "导师团队概览", "VA255", 255, None, "varchar(255)", False, False, False, False, None, "班主任及导师团队概览"),
            ("created_at", "班级建档时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "班级建档时间"),
        ],
    },
    {
        "code": "teacher",
        "name": "教师",
        "comment": "指导教师与辅导员表（班主任、专职辅导员、学业导师）",
        "zone": 1,
        "grid": (0, 1),
        "is_association": False,
        "unique_keys": [("uk_teacher_no", "教工号唯一约束", ["teacher_no"])],
        "columns": [
            ("teacher_id", "教师主键ID", "I", None, None, "int", True, True, False, True, None, "教师主键ID"),
            ("class_id", "所带班级ID", "I", None, None, "int", True, False, True, False, None, "所带班级ID"),
            ("teacher_no", "教工号", "VA20", 20, None, "varchar(20)", True, False, False, False, None, "教工号（唯一登录账号）"),
            ("real_name", "教师真实姓名", "VA50", 50, None, "varchar(50)", True, False, False, False, None, "教师真实姓名"),
            ("password_hash", "登录密码哈希", "VA255", 255, None, "varchar(255)", True, False, False, False, None, "登录密码哈希值（兼容64位SHA-256及pbkdf2_sha256$120000$<salt>$<digest>）"),
            ("role_type", "导师职责类型", "VA20", 20, None, "enum('HEAD_TEACHER','COUNSELOR','ACADEMIC_ADVISOR')", True, False, False, False, None, "导师职责类型：HEAD_TEACHER班主任/COUNSELOR辅导员/ACADEMIC_ADVISOR学业导师"),
            ("title_name", "专业技术职称", "VA60", 60, None, "varchar(60)", True, False, False, False, None, "专业技术职称与学术头衔"),
            ("phone", "办公联系电话", "VA20", 20, None, "varchar(20)", True, False, False, False, None, "办公联系电话"),
            ("email", "教师官方邮箱", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "教师官方邮箱"),
            ("office_room", "办公楼宇房间", "VA80", 80, None, "varchar(80)", True, False, False, False, None, "办公楼宇与房间号"),
            ("research_area", "研究与育人方向", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "研究方向或育人分工说明"),
            ("created_at", "档案创建时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "档案创建时间"),
        ],
    },
    {
        "code": "student",
        "name": "学生",
        "comment": "学生学籍与账户表（本班学子实名档案、本科生学业导师分配与二课积分账户）",
        "zone": 1,
        "grid": (0, 2),
        "is_association": False,
        "unique_keys": [("uk_student_no", "学号唯一约束", ["student_no"])],
        "columns": [
            ("student_id", "学生主键ID", "I", None, None, "int", True, True, False, True, None, "学生主键ID"),
            ("class_id", "所属班级ID", "I", None, None, "int", True, False, True, False, None, "所属班级ID"),
            ("student_no", "学号", "VA20", 20, None, "varchar(20)", True, False, False, False, None, "深圳大学学号（唯一登录账号）"),
            ("real_name", "学生真实姓名", "VA50", 50, None, "varchar(50)", True, False, False, False, None, "学生真实姓名"),
            ("password_hash", "登录密码哈希", "VA255", 255, None, "varchar(255)", True, False, False, False, None, "登录密码哈希值（兼容64位SHA-256及pbkdf2_sha256$120000$<salt>$<digest>）"),
            ("gender", "性别", "VA4", 4, None, "enum('M','F')", True, False, False, False, None, "性别：M男/F女"),
            ("phone", "联系手机号码", "VA20", 20, None, "varchar(20)", True, False, False, False, None, "联系手机号码"),
            ("email", "校园电子邮箱", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "深圳大学校园电子邮箱（@mails.szu.edu.cn）"),
            ("dorm_room", "宿舍楼栋房间", "VA50", 50, None, "varchar(50)", True, False, False, False, None, "宿舍楼栋与房间号"),
            ("political_status", "政治面貌", "VA30", 30, None, "varchar(30)", True, False, False, False, "'共青团员'", "政治面貌"),
            ("activity_points", "第二课堂积分", "I", None, None, "int", True, False, False, False, "0", "累计第二课堂活动积分"),
            ("account_status", "账户状态", "VA20", 20, None, "enum('ACTIVE','SUSPENDED')", True, False, False, False, "'ACTIVE'", "账户状态：ACTIVE正常/SUSPENDED冻结"),
            ("avatar_color", "头像主题色", "VA20", 20, None, "varchar(20)", True, False, False, False, "'#1E40AF'", "前端头像主题色HEX值"),
            ("mentor_teacher_id", "本科生学业导师ID", "I", None, None, "int", False, False, True, False, None, "本科生学业导师ID（关联BDSC/人工智能学院导师库）"),
            ("mentor_remark", "导师分配状态备注", "VA100", 100, None, "varchar(100)", False, False, False, False, None, "导师分配状态备注（如已换导师/导师离职/待分配导师）"),
            ("created_at", "账户创建时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "账户创建时间"),
        ],
    },
    {
        "code": "committee_member",
        "name": "班委任职",
        "comment": "班委任职与权限分工表（与 student 1:1 唯一任职关联）",
        "zone": 1,
        "grid": (0, 3),
        "is_association": False,
        "unique_keys": [("uk_committee_student", "班委学生1对1唯一约束", ["student_id"])],
        "columns": [
            ("committee_id", "班委任职主键ID", "I", None, None, "int", True, True, False, True, None, "班委任职主键ID"),
            ("student_id", "关联学生ID", "I", None, None, "int", True, False, True, False, None, "关联学生ID（1:1唯一任职）"),
            ("position_name", "班委职务名称", "VA50", 50, None, "varchar(50)", True, False, False, False, None, "班委职务名称（班长、团支书、生活委员等）"),
            ("perm_scope", "管理权限范围", "VA20", 20, None, "enum('ALL','FINANCE','ACTIVITY','ACADEMIC','PUBLICITY')", True, False, False, False, None, "管理权限范围"),
            ("term_name", "任职届次学期", "VA40", 40, None, "varchar(40)", True, False, False, False, None, "任职届次/学年学期"),
            ("appointed_date", "民主选举任命日", "D", None, None, "date", True, False, False, False, None, "正式民主选举任命日期"),
            ("duty_desc", "岗位核心职责", "VA255", 255, None, "varchar(255)", True, False, False, False, None, "岗位核心职责说明"),
            ("is_active", "是否在任状态", "SI", None, None, "tinyint(1)", True, False, False, False, "1", "是否在任状态：1在任/0已卸任"),
        ],
    },
    {
        "code": "mentor_consultation",
        "name": "导师约谈指导",
        "comment": "本科生导师一对一约谈与指导纪要闭环表（第26张物理表）",
        "zone": 1,
        "grid": (0, 4),
        "is_association": False,
        "unique_keys": [("uk_consult_no", "导师约谈工单唯一约束", ["consultation_no"])],
        "columns": [
            ("consultation_id", "导师约谈主键ID", "I", None, None, "int", True, True, False, True, None, "导师约谈记录ID"),
            ("consultation_no", "约谈工单编号", "VA30", 30, None, "varchar(30)", True, False, False, False, None, "约谈工单唯一编号"),
            ("student_id", "预约学生ID", "I", None, None, "int", True, False, True, False, None, "预约学生ID"),
            ("mentor_teacher_id", "指导导师ID", "I", None, None, "int", True, False, True, False, None, "指导教师/导师ID"),
            ("topic_category", "约谈主题分类", "VA24", 24, None, "enum('ACADEMIC_PLAN','RESEARCH_LAB','COMPETITION','CAREER_GROWTH','CARE_CHECKIN')", True, False, False, False, "'RESEARCH_LAB'", "约谈主题分类"),
            ("topic_title", "约谈议题标题", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "约谈议题标题"),
            ("student_agenda", "学生预约提纲", "TXT", None, None, "text", True, False, False, False, None, "学生预约提纲与待解问题"),
            ("scheduled_start", "预约开始时间", "DT", None, None, "datetime", True, False, False, False, None, "预约开始时间"),
            ("scheduled_end", "预约结束时间", "DT", None, None, "datetime", True, False, False, False, None, "预约结束时间"),
            ("meeting_location", "约谈地点或会议室", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "约谈地点或线上会议室"),
            ("consultation_status", "约谈工单状态", "VA16", 16, None, "enum('REQUESTED','CONFIRMED','COMPLETED','CANCELLED','NO_SHOW')", True, False, False, False, "'REQUESTED'", "约谈状态：REQUESTED待确认/CONFIRMED已确认/COMPLETED已完成/CANCELLED已取消/NO_SHOW爽约"),
            ("mentor_minutes", "导师指导纪要", "TXT", None, None, "text", False, False, False, False, None, "导师指导纪要"),
            ("follow_up_action", "后续行动计划", "VA255", 255, None, "varchar(255)", False, False, False, False, None, "后续行动计划与里程碑"),
            ("student_rating", "学生满意度评分", "SI", None, None, "tinyint unsigned", False, False, False, False, None, "学生满意度评分（1~5）"),
            ("student_feedback", "学生复盘反馈", "VA255", 255, None, "varchar(255)", False, False, False, False, None, "学生复盘反馈"),
            ("confirmed_at", "导师确认时间", "DT", None, None, "datetime", False, False, False, False, None, "导师确认时间"),
            ("completed_at", "完成归档时间", "DT", None, None, "datetime", False, False, False, False, None, "约谈完成归档时间"),
            ("created_at", "预约提交时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "预约提交时间"),
        ],
    },

    # ------------------------ Zone 2: 第二课堂活动与考勤域 ------------------------
    {
        "code": "activity_category",
        "name": "活动分类",
        "comment": "班级活动分类字典表",
        "zone": 2,
        "grid": (1, 0),
        "is_association": False,
        "unique_keys": [
            ("uk_act_category_name", "分类名称唯一约束", ["category_name"]),
            ("uk_act_category_code", "分类编码唯一约束", ["category_code"]),
        ],
        "columns": [
            ("category_id", "活动分类主键ID", "I", None, None, "int", True, True, False, True, None, "活动分类主键ID"),
            ("category_name", "分类中文名称", "VA50", 50, None, "varchar(50)", True, False, False, False, None, "分类中文名称"),
            ("category_code", "分类英文编码", "VA30", 30, None, "varchar(30)", True, False, False, False, None, "分类英文唯一编码"),
            ("default_points", "默认奖励积分", "I", None, None, "int", True, False, False, False, "2", "该类活动默认奖励积分"),
            ("badge_color", "分类标签配色", "VA20", 20, None, "varchar(20)", True, False, False, False, "'#2563EB'", "前端分类标签配色HEX值"),
            ("sort_order", "展示排序优先级", "I", None, None, "int", True, False, False, False, "1", "展示排序优先级"),
        ],
    },
    {
        "code": "activity",
        "name": "班级活动",
        "comment": "班级活动主信息表（含名额控制、第二课堂积分与专项预算挂靠）",
        "zone": 2,
        "grid": (1, 1),
        "is_association": False,
        "unique_keys": [],
        "columns": [
            ("activity_id", "活动主键ID", "I", None, None, "int", True, True, False, True, None, "活动主键ID"),
            ("class_id", "所属班级ID", "I", None, None, "int", True, False, True, False, None, "所属班级ID"),
            ("category_id", "活动分类ID", "I", None, None, "int", True, False, True, False, None, "活动分类ID"),
            ("publisher_id", "发布组织班委ID", "I", None, None, "int", True, False, True, False, None, "发布组织班委ID"),
            ("budget_id", "关联专项预算ID", "I", None, None, "int", False, False, True, False, None, "关联专项班费预算ID（零经费活动可为空）"),
            ("title", "活动正式主标题", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "活动正式主标题"),
            ("subtitle", "活动副标题提要", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "活动副标题或亮点提要"),
            ("location", "活动举办地点", "VA150", 150, None, "varchar(150)", True, False, False, False, None, "活动举办具体地点"),
            ("start_time", "活动开始时间", "DT", None, None, "datetime", True, False, False, False, None, "活动开始时间"),
            ("end_time", "活动结束时间", "DT", None, None, "datetime", True, False, False, False, None, "活动结束时间"),
            ("reg_deadline", "报名截止时间", "DT", None, None, "datetime", True, False, False, False, None, "报名截止时间"),
            ("max_participants", "最大名额上限", "I", None, None, "int", True, False, False, False, None, "最大允许报名名额上限"),
            ("current_participants", "当前已报人数", "I", None, None, "int", True, False, False, False, "0", "当前有效已报名人数"),
            ("reward_points", "可获二课积分", "I", None, None, "int", True, False, False, False, "2", "全程参与可获第二课堂积分"),
            ("is_mandatory", "是否全员必修", "SI", None, None, "tinyint(1)", True, False, False, False, "0", "是否全员必修活动：1全员必修/0自主选修"),
            ("activity_status", "活动状态", "VA20", 20, None, "enum('OPEN','FULL','ENDED','CANCELLED')", True, False, False, False, "'OPEN'", "活动状态"),
            ("cover_tag", "卡片角标", "VA40", 40, None, "varchar(40)", False, False, False, False, None, "前端卡片角标"),
            ("description", "活动策划方案", "TXT", None, None, "text", True, False, False, False, None, "活动详细策划方案与议程安排"),
            ("created_at", "活动发布时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "活动发布时间"),
            ("remaining_slots", "实时剩余名额", "I", None, None, "int", False, False, False, False, None, "实时剩余名额（GENERATED ALWAYS AS (max_participants - current_participants) VIRTUAL）"),
        ],
    },
    {
        "code": "activity_registration",
        "name": "活动报名记录",
        "comment": "班级活动学生报名记录表",
        "zone": 2,
        "grid": (1, 2),
        "is_association": False,
        "unique_keys": [("uk_act_stu", "活动学生唯一报名约束", ["activity_id", "student_id"])],
        "columns": [
            ("reg_id", "报名记录主键ID", "I", None, None, "int", True, True, False, True, None, "报名记录主键ID"),
            ("activity_id", "所报活动ID", "I", None, None, "int", True, False, True, False, None, "所报活动ID"),
            ("student_id", "报名学生ID", "I", None, None, "int", True, False, True, False, None, "报名学生ID"),
            ("reg_status", "报名状态", "VA20", 20, None, "enum('REGISTERED','CANCELLED')", True, False, False, False, "'REGISTERED'", "报名状态"),
            ("apply_remark", "学生报名附言", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "学生报名附言"),
            ("registered_at", "报名提交时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "报名提交时间"),
            ("cancelled_at", "取消退报时间", "DT", None, None, "datetime", False, False, False, False, None, "取消退报时间"),
        ],
    },
    {
        "code": "activity_waitlist",
        "name": "活动满员候补队列",
        "comment": "班级活动满员候补排队与自动递补表（第25张物理表）",
        "zone": 2,
        "grid": (1, 3),
        "is_association": False,
        "unique_keys": [("uk_waitlist_act_stu", "活动学生唯一候补约束", ["activity_id", "student_id"])],
        "columns": [
            ("waitlist_id", "候补排队主键ID", "I", None, None, "int", True, True, False, True, None, "候补排队记录ID"),
            ("activity_id", "关联活动ID", "I", None, None, "int", True, False, True, False, None, "关联活动ID"),
            ("student_id", "候补学生ID", "I", None, None, "int", True, False, True, False, None, "候补学生ID"),
            ("waitlist_status", "候补队列状态", "VA16", 16, None, "enum('WAITING','PROMOTED','CANCELLED','EXPIRED')", True, False, False, False, "'WAITING'", "候补状态：WAITING排队中/PROMOTED已递补转正/CANCELLED主动取消/EXPIRED活动结束失效"),
            ("queue_note", "候补意愿说明", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "候补意愿说明"),
            ("joined_at", "进入候补时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "进入候补队列时间"),
            ("promoted_at", "自动递补转正时间", "DT", None, None, "datetime", False, False, False, False, None, "自动递补转正时间"),
            ("cancelled_at", "主动取消候补时间", "DT", None, None, "datetime", False, False, False, False, None, "主动取消候补时间"),
        ],
    },
    {
        "code": "checkin_session",
        "name": "签到任务批次",
        "comment": "活动考勤签到场次与动态口令表",
        "zone": 2,
        "grid": (1, 4),
        "is_association": False,
        "unique_keys": [],
        "columns": [
            ("session_id", "签到场次主键ID", "I", None, None, "int", True, True, False, True, None, "签到场次主键ID"),
            ("activity_id", "关联活动ID", "I", None, None, "int", True, False, True, False, None, "关联活动ID"),
            ("creator_id", "开启场次班委ID", "I", None, None, "int", True, False, True, False, None, "开启签到场次的班委ID"),
            ("session_title", "签到场次名称", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "签到场次名称"),
            ("checkin_code", "6位核验口令码", "A6", 6, None, "char(6)", True, False, False, False, None, "6位现场核验口令码"),
            ("valid_from", "通道开启时间", "DT", None, None, "datetime", True, False, False, False, None, "签到通道开启时间"),
            ("valid_until", "通道截止时间", "DT", None, None, "datetime", True, False, False, False, None, "签到通道截止时间"),
            ("checkin_method", "签到核验方式", "VA16", 16, None, "enum('CODE','QR','MANUAL')", True, False, False, False, "'CODE'", "签到核验方式"),
            ("session_status", "场次状态", "VA16", 16, None, "enum('ACTIVE','SETTLED')", True, False, False, False, "'ACTIVE'", "场次状态"),
            ("created_at", "场次创建时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "场次创建时间"),
        ],
    },
    {
        "code": "checkin_record",
        "name": "活动签到明细",
        "comment": "活动签到与考勤结果明细表",
        "zone": 2,
        "grid": (1, 5),
        "is_association": False,
        "unique_keys": [("uk_sess_stu", "场次学生唯一考勤约束", ["session_id", "student_id"])],
        "columns": [
            ("checkin_id", "考勤明细主键ID", "I", None, None, "int", True, True, False, True, None, "考勤明细主键ID"),
            ("session_id", "所属签到场次ID", "I", None, None, "int", True, False, True, False, None, "所属签到场次ID"),
            ("student_id", "考勤学生ID", "I", None, None, "int", True, False, True, False, None, "考勤学生ID"),
            ("attendance_status", "考勤状态", "VA16", 16, None, "enum('PRESENT','LATE','LEAVE','ABSENT')", True, False, False, False, None, "考勤状态"),
            ("checkin_time", "实际打卡时间", "DT", None, None, "datetime", False, False, False, False, None, "实际签到打卡时间"),
            ("points_awarded", "实际发放积分", "I", None, None, "int", True, False, False, False, "0", "考勤结算实际发放积分"),
            ("operator_note", "考勤核验备注", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "考勤核验备注"),
        ],
    },
    {
        "code": "activity_summary",
        "name": "活动总结归档",
        "comment": "班级活动复盘总结归档表（与 activity 1:1 唯一归档关联）",
        "zone": 2,
        "grid": (1, 6),
        "is_association": False,
        "unique_keys": [("uk_summary_activity", "活动总结1对1唯一约束", ["activity_id"])],
        "columns": [
            ("summary_id", "活动总结主键ID", "I", None, None, "int", True, True, False, True, None, "活动总结主键ID"),
            ("activity_id", "关联活动ID", "I", None, None, "int", True, False, True, False, None, "关联活动ID（1:1唯一总结归档）"),
            ("author_id", "执笔班委ID", "I", None, None, "int", True, False, True, False, None, "执笔撰写总结班委ID"),
            ("actual_participants", "实际到场总人数", "I", None, None, "int", True, False, False, False, None, "实际到场出席总人数"),
            ("attendance_rate", "实际出勤率", "DC5,2", 5, 2, "decimal(5,2)", True, False, False, False, None, "活动实际出勤率百分比"),
            ("actual_expense", "实际决算支出", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, "0.00", "本活动实际决算支出金额"),
            ("satisfaction_score", "匿名满意度均分", "DC3,1", 3, 1, "decimal(3,1)", True, False, False, False, None, "参与同学匿名满意度均分"),
            ("highlights", "成果亮点摘要", "VA255", 255, None, "varchar(255)", True, False, False, False, None, "活动成果与核心亮点摘要"),
            ("summary_content", "复盘纪要正文", "TXT", None, None, "text", True, False, False, False, None, "活动完整复盘纪要正文"),
            ("attachment_name", "归档材料包名", "VA150", 150, None, "varchar(150)", False, False, False, False, None, "归档图文材料包文件名称"),
            ("published_at", "总结归档时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "总结归档发布时间"),
        ],
    },

    # ------------------------ Zone 3: 阳光班费与财务审计域 ------------------------
    {
        "code": "class_fund_account",
        "name": "班费账户",
        "comment": "班级阳光账本总账户表（与 class_info 1:1 唯一专户关联）",
        "zone": 3,
        "grid": (2, 0),
        "is_association": False,
        "unique_keys": [("uk_fund_account_class", "班级专户1对1唯一约束", ["class_id"])],
        "columns": [
            ("account_id", "班费总账主键ID", "I", None, None, "int", True, True, False, True, None, "班费总账主键ID"),
            ("class_id", "所属班级ID", "I", None, None, "int", True, False, True, False, None, "所属班级ID（1:1唯一专户）"),
            ("manager_id", "主管班委ID", "I", None, None, "int", True, False, True, False, None, "专户主管班委ID（生活委员）"),
            ("account_name", "阳光专户名称", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "阳光班费专户名称"),
            ("bank_or_channel", "资金托管渠道", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "资金托管渠道说明"),
            ("current_balance", "当前实时余额", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, "0.00", "当前实时可用余额（元）"),
            ("total_income", "累计总收入", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, "0.00", "累计总收入（元）"),
            ("total_expense", "累计总支出", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, "0.00", "累计总支出（元）"),
            ("warning_threshold", "低水位预警阈值", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, "300.00", "账户余额低水位预警阈值"),
            ("updated_at", "最后变动时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "账户余额最后变动时间"),
        ],
    },
    {
        "code": "fund_budget",
        "name": "班费收支预算",
        "comment": "班费专项预算申报与执行表",
        "zone": 3,
        "grid": (2, 1),
        "is_association": False,
        "unique_keys": [],
        "columns": [
            ("budget_id", "专项预算主键ID", "I", None, None, "int", True, True, False, True, None, "专项预算主键ID"),
            ("account_id", "关联班费账户ID", "I", None, None, "int", True, False, True, False, None, "关联班费账户ID"),
            ("applicant_id", "申报班委ID", "I", None, None, "int", True, False, True, False, None, "预算编制申报班委ID"),
            ("approver_id", "审批指导教师ID", "I", None, None, "int", False, False, True, False, None, "审批指导教师ID"),
            ("term_name", "预算所属学期", "VA40", 40, None, "varchar(40)", True, False, False, False, None, "预算所属学年学期"),
            ("budget_title", "专项预算标题", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "专项预算项目标题"),
            ("budget_category", "预算科目类别", "VA50", 50, None, "varchar(50)", True, False, False, False, None, "预算科目类别"),
            ("planned_amount", "核定预算总额", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, None, "核定专项预算总额度（元）"),
            ("used_amount", "已报销核销额", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, "0.00", "累计已报销核销额度（元）"),
            ("budget_desc", "预算测算明细", "TXT", None, None, "text", True, False, False, False, None, "预算编制依据与测算明细说明"),
            ("approval_status", "预算审批状态", "VA16", 16, None, "enum('PENDING','APPROVED','REJECTED')", True, False, False, False, "'PENDING'", "预算审批状态"),
            ("approval_comment", "教师审批意见", "VA255", 255, None, "varchar(255)", False, False, False, False, None, "指导教师审批意见"),
            ("approved_at", "预算审批时间", "DT", None, None, "datetime", False, False, False, False, None, "预算审批时间"),
            ("created_at", "申报创建时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "预算申报创建时间"),
            ("remaining_amount", "预算实时余额", "DC10,2", 10, 2, "decimal(10,2)", False, False, False, False, None, "预算实时余额（GENERATED ALWAYS AS (planned_amount - used_amount) VIRTUAL）"),
        ],
    },
    {
        "code": "fee_collection_batch",
        "name": "班费收缴批次",
        "comment": "班费统一收缴批次表",
        "zone": 3,
        "grid": (2, 2),
        "is_association": False,
        "unique_keys": [],
        "columns": [
            ("batch_id", "收缴批次主键ID", "I", None, None, "int", True, True, False, True, None, "收缴批次主键ID"),
            ("account_id", "入账总账户ID", "I", None, None, "int", True, False, True, False, None, "入账班费总账户ID"),
            ("creator_id", "发起收缴班委ID", "I", None, None, "int", True, False, True, False, None, "发起收缴班委ID（生活委员）"),
            ("batch_title", "收缴批次标题", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "班费收缴批次标题"),
            ("term_name", "收缴所属学期", "VA40", 40, None, "varchar(40)", True, False, False, False, None, "收缴所属学年学期"),
            ("amount_per_student", "人均应缴标准", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, None, "本批次人均应缴标准（元）"),
            ("total_target_count", "全班应缴总人数", "I", None, None, "int", True, False, False, False, None, "全班应缴总人数"),
            ("paid_count", "已缴清人数", "I", None, None, "int", True, False, False, False, "0", "当前已确认缴清人数"),
            ("due_date", "缴纳截止日期", "D", None, None, "date", True, False, False, False, None, "班费缴纳截止日期"),
            ("batch_status", "批次状态", "VA16", 16, None, "enum('COLLECTING','CLOSED')", True, False, False, False, "'COLLECTING'", "批次状态"),
            ("created_at", "批次发起时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "批次发起时间"),
        ],
    },
    {
        "code": "fee_payment",
        "name": "班费缴纳明细",
        "comment": "学生班费缴纳状态与回执明细表（CDM Merise M:N 关联转换复合主键表）",
        "zone": 3,
        "grid": (2, 3),
        "is_association": True,  # 在 CDM 中建模为 Merise o:Association！
        "unique_keys": [],
        "columns": [
            ("batch_id", "所属收缴批次ID", "I", None, None, "int", True, True, True, False, None, "所属收缴批次ID"),
            ("student_id", "应缴学生ID", "I", None, None, "int", True, True, True, False, None, "应缴学生ID"),
            ("paid_amount", "实际到账金额", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, "0.00", "实际到账金额（元）"),
            ("pay_status", "缴费状态", "VA16", 16, None, "enum('UNPAID','PAID')", True, False, False, False, "'UNPAID'", "缴费状态：UNPAID待缴纳/PAID已缴清入账"),
            ("pay_channel", "缴费渠道", "VA30", 30, None, "varchar(30)", False, False, False, False, None, "缴费渠道（支付宝小荷包/微信群收款/校园卡转账）"),
            ("paid_at", "核验入账时间", "DT", None, None, "datetime", False, False, False, False, None, "生活委员核验入账时间"),
            ("remark", "缴费凭证备注", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "缴费凭证或备注说明"),
        ],
    },
    {
        "code": "expense_claim",
        "name": "班费报销申请",
        "comment": "班费支出报销申请与审批单表",
        "zone": 3,
        "grid": (2, 4),
        "is_association": False,
        "unique_keys": [("uk_expense_claim_no", "报销单编号唯一约束", ["claim_no"])],
        "columns": [
            ("claim_id", "报销申请单主键ID", "I", None, None, "int", True, True, False, True, None, "报销申请单主键ID"),
            ("budget_id", "挂靠专项预算ID", "I", None, None, "int", True, False, True, False, None, "所挂靠专项预算ID"),
            ("applicant_id", "经办申请学生ID", "I", None, None, "int", True, False, True, False, None, "经办报销申请学生ID"),
            ("auditor_teacher_id", "终审指导教师ID", "I", None, None, "int", False, False, True, False, None, "财务终审指导教师ID"),
            ("claim_no", "报销单业务编号", "VA30", 30, None, "varchar(30)", True, False, False, False, None, "报销单唯一业务编号"),
            ("claim_title", "报销事项标题", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "报销事项标题"),
            ("claim_amount", "申请报销金额", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, None, "申请报销金额（元）"),
            ("invoice_no", "税务发票凭证号", "VA60", 60, None, "varchar(60)", True, False, False, False, None, "正规税务电子发票号码或凭证号"),
            ("vendor_name", "开票收款商户", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "开票商户/收款单位全称"),
            ("expense_date", "消费发生日期", "D", None, None, "date", True, False, False, False, None, "实际采购或消费发生日期"),
            ("claim_reason", "采购用途明细", "TXT", None, None, "text", True, False, False, False, None, "采购物资清单与用途详细说明"),
            ("audit_status", "审核状态", "VA16", 16, None, "enum('PENDING','APPROVED','REJECTED')", True, False, False, False, "'PENDING'", "审核状态"),
            ("audit_opinion", "教师审核意见", "VA255", 255, None, "varchar(255)", False, False, False, False, None, "审批教师审核签署意见"),
            ("audited_at", "完成审批时间", "DT", None, None, "datetime", False, False, False, False, None, "教师完成审批时间"),
            ("created_at", "报销发起时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "报销单发起提交时间"),
        ],
    },
    {
        "code": "fund_transaction",
        "name": "班费收支流水账",
        "comment": "阳光班费收支不可篡改审计流水表",
        "zone": 3,
        "grid": (2, 5),
        "is_association": False,
        "unique_keys": [("uk_fund_trans_no", "交易流水号唯一约束", ["trans_no"])],
        "columns": [
            ("trans_id", "资金流水主键ID", "I", None, None, "int", True, True, False, True, None, "资金流水主键ID"),
            ("account_id", "所属班费总账ID", "I", None, None, "int", True, False, True, False, None, "所属班费总账ID"),
            ("trans_no", "审计流水单号", "VA40", 40, None, "varchar(40)", True, False, False, False, None, "交易流水唯一审计单号"),
            ("trans_type", "收支方向", "VA16", 16, None, "enum('INCOME','EXPENSE')", True, False, False, False, None, "收支方向：INCOME收入入账/EXPENSE支出核销"),
            ("amount", "本次发生额", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, None, "本次发生额（元）"),
            ("balance_after", "入账后实时结余", "DC10,2", 10, 2, "decimal(10,2)", True, False, False, False, None, "本次入账后专户实时结余（元）"),
            ("ref_type", "业务源凭证类型", "VA20", 20, None, "enum('OPENING','FEE_PAYMENT','EXPENSE_CLAIM')", True, False, False, False, None, "业务源凭证类型"),
            ("ref_id", "关联源业务ID", "I", None, None, "int", True, False, False, False, None, "关联源业务ID"),
            ("counterparty", "交易对手方", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "交易对手方"),
            ("summary", "流水审计摘要", "VA255", 255, None, "varchar(255)", True, False, False, False, None, "资金流水审计摘要"),
            ("trans_time", "流水记账时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "资金流水记账时间"),
            ("trans_ym", "交易年月", "A7", 7, None, "char(7)", False, False, False, False, None, "交易年月（GENERATED ALWAYS AS (DATE_FORMAT(trans_time, '%Y-%m')) STORED）"),
        ],
    },

    # ------------------------ Zone 4: 分级通知督办、请假与公告域 ------------------------
    {
        "code": "notice",
        "name": "班级通知",
        "comment": "班级分级通知与必读督办主表",
        "zone": 4,
        "grid": (3, 0),
        "is_association": False,
        "unique_keys": [],
        "columns": [
            ("notice_id", "班级通知主键ID", "I", None, None, "int", True, True, False, True, None, "班级通知主键ID"),
            ("class_id", "所属班级ID", "I", None, None, "int", True, False, True, False, None, "所属班级ID"),
            ("publisher_committee_id", "发布班委ID", "I", None, None, "int", False, False, True, False, None, "发布班委ID"),
            ("publisher_teacher_id", "发布教师ID", "I", None, None, "int", False, False, True, False, None, "发布教师ID"),
            ("notice_level", "重要紧急等级", "VA16", 16, None, "enum('NORMAL','IMPORTANT','URGENT')", True, False, False, False, "'NORMAL'", "重要紧急等级"),
            ("category_tag", "通知业务标签", "VA40", 40, None, "varchar(40)", True, False, False, False, None, "通知业务标签"),
            ("title", "通知标题", "VA150", 150, None, "varchar(150)", True, False, False, False, None, "通知标题"),
            ("content", "通知正文内容", "TXT", None, None, "text", True, False, False, False, None, "通知详细正文内容"),
            ("require_confirm", "是否必读回执", "SI", None, None, "tinyint(1)", True, False, False, False, "1", "是否开启必读回执确认"),
            ("confirm_deadline", "回执截止时间", "DT", None, None, "datetime", False, False, False, False, None, "必读确认截止时间"),
            ("is_pinned", "是否置顶展示", "SI", None, None, "tinyint(1)", True, False, False, False, "0", "是否置顶展示"),
            ("published_at", "正式发布时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "通知正式发布时间"),
        ],
    },
    {
        "code": "notice_read",
        "name": "通知已读确认",
        "comment": "学生必读通知回执确认记录表（CDM Merise M:N 关联转换复合主键表）",
        "zone": 4,
        "grid": (3, 1),
        "is_association": True,  # 在 CDM 中建模为 Merise o:Association！
        "unique_keys": [],
        "columns": [
            ("notice_id", "关联通知ID", "I", None, None, "int", True, True, True, False, None, "关联通知ID"),
            ("student_id", "确认已读学生ID", "I", None, None, "int", True, True, True, False, None, "确认已读学生ID"),
            ("read_time", "阅读确认时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "阅读回执确认时间"),
            ("confirm_remark", "确认回执备注", "VA150", 150, None, "varchar(150)", False, False, False, False, None, "学生回执附言"),
            ("device_info", "客户端环境标识", "VA80", 80, None, "varchar(80)", False, False, False, False, None, "回执客户端环境标识"),
        ],
    },
    {
        "code": "leave_request",
        "name": "请假申请单",
        "comment": "学生请假审批与返校销假工作流表（支持联动活动考勤公假免签）",
        "zone": 4,
        "grid": (3, 2),
        "is_association": False,
        "unique_keys": [("uk_leave_req_no", "请假单编号唯一约束", ["leave_no"])],
        "columns": [
            ("leave_id", "请假单主键ID", "I", None, None, "int", True, True, False, True, None, "请假单主键ID"),
            ("student_id", "申请人学生ID", "I", None, None, "int", True, False, True, False, None, "请假申请人学生ID"),
            ("activity_id", "关联免签活动ID", "I", None, None, "int", False, False, True, False, None, "关联免签班级活动ID"),
            ("reviewer_teacher_id", "审批导师ID", "I", None, None, "int", False, False, True, False, None, "审批导师/辅导员ID"),
            ("leave_no", "请假单唯一编号", "VA30", 30, None, "varchar(30)", True, False, False, False, None, "请假单唯一编号"),
            ("leave_type", "请假类别", "VA20", 20, None, "enum('SICK','PERSONAL','COMPETITION')", True, False, False, False, None, "请假类别"),
            ("start_time", "请假开始时间", "DT", None, None, "datetime", True, False, False, False, None, "请假开始时间"),
            ("end_time", "请假结束时间", "DT", None, None, "datetime", True, False, False, False, None, "请假结束时间"),
            ("destination", "期间去向地点", "VA100", 100, None, "varchar(100)", True, False, False, False, None, "请假期间去向地点"),
            ("emergency_contact", "紧急联系人电话", "VA60", 60, None, "varchar(60)", True, False, False, False, None, "紧急联系人及有效电话"),
            ("reason", "详细请假事由", "TXT", None, None, "text", True, False, False, False, None, "详细请假事由说明"),
            ("proof_file_name", "佐证材料附件名", "VA150", 150, None, "varchar(150)", False, False, False, False, None, "佐证材料附件名称"),
            ("approval_status", "审批销假状态", "VA20", 20, None, "enum('PENDING','APPROVED','REJECTED','REPORTED_BACK')", True, False, False, False, "'PENDING'", "审批销假状态"),
            ("review_comment", "教师批注意见", "VA255", 255, None, "varchar(255)", False, False, False, False, None, "审批教师批注意见"),
            ("reviewed_at", "教师审批时间", "DT", None, None, "datetime", False, False, False, False, None, "教师审批时间"),
            ("report_back_time", "返校销假时间", "DT", None, None, "datetime", False, False, False, False, None, "学生返校销假打卡时间"),
            ("return_confirm_by", "返校销假确认教师ID", "I", None, None, "int", False, False, True, False, None, "返校销假核验确认教师ID"),
            ("return_channel", "销假核销方式", "VA20", 20, None, "enum('STUDENT_SELF','TEACHER_CONFIRM')", False, False, False, False, None, "销假核销方式：STUDENT_SELF学生自助/TEACHER_CONFIRM教师核验"),
            ("return_note", "返校销假核验说明", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "返校销假定位与核验说明"),
            ("created_at", "申请提交时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "请假申请提交时间"),
            ("leave_hours", "请假时长（小时）", "DC6,1", 6, 1, "decimal(6,1)", False, False, False, False, None, "请假时长（小时，GENERATED ALWAYS AS VIRTUAL）"),
        ],
    },
    {
        "code": "class_announcement",
        "name": "班级公告",
        "comment": "班级章程制度、荣誉喜报与工作公示专栏表",
        "zone": 4,
        "grid": (3, 3),
        "is_association": False,
        "unique_keys": [],
        "columns": [
            ("announcement_id", "班级公告主键ID", "I", None, None, "int", True, True, False, True, None, "班级公告主键ID"),
            ("class_id", "所属班级ID", "I", None, None, "int", True, False, True, False, None, "所属班级ID"),
            ("author_committee_id", "撰稿发布班委ID", "I", None, None, "int", True, False, True, False, None, "撰稿发布班委ID"),
            ("announcement_type", "公告栏目类型", "VA24", 24, None, "enum('RULE','HONOR','PUBLICITY','SUMMARY_BULLETIN')", True, False, False, False, None, "公告栏目类型"),
            ("title", "公告正式标题", "VA150", 150, None, "varchar(150)", True, False, False, False, None, "公告文章正式标题"),
            ("summary_excerpt", "卡片导读摘要", "VA300", 300, None, "varchar(300)", True, False, False, False, None, "公告卡片导读摘要"),
            ("content", "公告正文内容", "TXT", None, None, "text", True, False, False, False, None, "公告完整正文内容"),
            ("is_featured", "是否精选头条", "SI", None, None, "tinyint(1)", True, False, False, False, "0", "是否精选头条展示"),
            ("view_count", "累计阅读次数", "I", None, None, "int", True, False, False, False, "0", "累计阅读浏览次数"),
            ("published_at", "文章发布时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "文章发布时间"),
        ],
    },

    # ------------------------ Zone 5: 民主评优与投票域 ------------------------
    {
        "code": "award_poll",
        "name": "评优投票项目",
        "comment": "班级评优评先民主投票项目表",
        "zone": 5,
        "grid": (4, 0),
        "is_association": False,
        "unique_keys": [],
        "columns": [
            ("poll_id", "评优项目主键ID", "I", None, None, "int", True, True, False, True, None, "评优投票项目主键ID"),
            ("class_id", "所属班级ID", "I", None, None, "int", True, False, True, False, None, "所属班级ID"),
            ("creator_id", "组织发起班委ID", "I", None, None, "int", True, False, True, False, None, "组织发起班委ID"),
            ("supervisor_teacher_id", "监督指导教师ID", "I", None, None, "int", False, False, True, False, None, "全程监督指导教师ID"),
            ("poll_title", "评优项目名称", "VA120", 120, None, "varchar(120)", True, False, False, False, None, "评优评先项目名称"),
            ("term_name", "评选所属学期", "VA40", 40, None, "varchar(40)", True, False, False, False, None, "评选所属学年学期"),
            ("poll_category", "奖项类别", "VA50", 50, None, "varchar(50)", True, False, False, False, None, "奖项类别"),
            ("award_quota", "拟推荐当选名额", "I", None, None, "int", True, False, False, False, None, "本班拟推荐差额当选名额数"),
            ("max_votes_per_student", "每人可投上限", "I", None, None, "int", True, False, False, False, None, "每名本班学生最多可投选票上限"),
            ("is_anonymous", "是否匿名评议", "SI", None, None, "tinyint(1)", True, False, False, False, "1", "是否无记名投票"),
            ("description", "评选规则说明", "TXT", None, None, "text", True, False, False, False, None, "评选标准、差额规则与民主评议说明"),
            ("start_time", "投票开启时间", "DT", None, None, "datetime", True, False, False, False, None, "民主投票通道开启时间"),
            ("end_time", "投票截止时间", "DT", None, None, "datetime", True, False, False, False, None, "民主投票通道截止时间"),
            ("poll_status", "项目状态", "VA16", 16, None, "enum('UPCOMING','VOTING','ENDED')", True, False, False, False, "'VOTING'", "项目状态"),
        ],
    },
    {
        "code": "award_candidate",
        "name": "评优候选人",
        "comment": "评优候选人风采申报与实时得票表",
        "zone": 5,
        "grid": (4, 1),
        "is_association": False,
        "unique_keys": [("uk_poll_stu", "评优项目候选学生唯一约束", ["poll_id", "student_id"])],
        "columns": [
            ("candidate_id", "候选人主键ID", "I", None, None, "int", True, True, False, True, None, "候选人记录主键ID"),
            ("poll_id", "所属评优项目ID", "I", None, None, "int", True, False, True, False, None, "所属评优项目ID"),
            ("student_id", "参评候选学生ID", "I", None, None, "int", True, False, True, False, None, "参评候选学生ID"),
            ("milestone_count", "代表性科研竞赛与班务实绩项数", "I", None, None, "int", True, False, False, False, "3", "代表性科研竞赛与班务实绩项数"),
            ("honor_tags", "代表性荣誉标签", "VA200", 200, None, "varchar(200)", True, False, False, False, None, "代表性竞赛科研与社会工作荣誉标签"),
            ("achievement_statement", "竞选先进事迹", "TXT", None, None, "text", True, False, False, False, None, "个人竞选陈述与主要先进事迹"),
            ("qualify_status", "资格审查状态", "VA16", 16, None, "enum('PENDING','QUALIFIED','REJECTED')", True, False, False, False, "'PENDING'", "参评资格审查状态"),
            ("review_remark", "资格审查意见", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "导师或评议小组资格审查意见"),
            ("vote_count", "累计有效得票数", "I", None, None, "int", True, False, False, False, "0", "当前累计有效得票数"),
            ("applied_at", "申报提交时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "提交参评申请时间"),
        ],
    },
    {
        "code": "award_vote",
        "name": "评优投票记录",
        "comment": "评优民主投票选票记录表",
        "zone": 5,
        "grid": (4, 2),
        "is_association": False,
        "unique_keys": [("uk_cand_voter", "候选人投票人防刷票唯一约束", ["candidate_id", "voter_student_id"])],
        "columns": [
            ("vote_id", "选票明细主键ID", "I", None, None, "int", True, True, False, True, None, "选票明细主键ID"),
            ("candidate_id", "支持候选人ID", "I", None, None, "int", True, False, True, False, None, "所支持候选人记录ID"),
            ("voter_student_id", "投票学生ID", "I", None, None, "int", True, False, True, False, None, "投票学生ID"),
            ("voter_comment", "匿名评议推荐语", "VA200", 200, None, "varchar(200)", False, False, False, False, None, "匿名民主评议推荐语"),
            ("voted_at", "投票提交时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "投票提交时间"),
        ],
    },

    # ------------------------ Zone 7: 防篡改 JSON CDC 审计哈希链域 ------------------------
    {
        "code": "sys_audit_change_log",
        "name": "CDC变更审计哈希链",
        "comment": "防篡改JSON CDC变更数据捕获审计哈希链表（基于SHA-256链式摘要保护核心审批变更）",
        "zone": 7,
        "grid": (0, 5),
        "is_association": False,
        "unique_keys": [("uk_cdc_entry_hash", "审计链条目SHA256哈希唯一约束", ["entry_hash"])],
        "columns": [
            ("audit_id", "审计日志主键ID", "LI", None, None, "bigint unsigned", True, True, False, True, None, "CDC审计日志自增主键ID"),
            ("table_name", "源业务表名", "VA64", 64, None, "varchar(64)", True, False, False, False, None, "被捕获变更的源业务表名"),
            ("record_pk", "记录主键值", "VA64", 64, None, "varchar(64)", True, False, False, False, None, "被捕获记录的主键值（字符串化）"),
            ("operation_type", "DML操作类型", "VA16", 16, None, "enum('INSERT','UPDATE','DELETE')", True, False, False, False, None, "DML操作类型：INSERT/UPDATE/DELETE"),
            ("actor_desc", "操作责任人描述", "VA100", 100, None, "varchar(100)", True, False, False, False, "'SYSTEM'", "操作责任人及角色描述"),
            ("changed_fields", "变更字段JSON数组", "TXT", None, None, "json", True, False, False, False, None, "本次变更涉及字段名JSON数组"),
            ("old_row_json", "变更前快照JSON", "TXT", None, None, "json", False, False, False, False, None, "变更前关键字段快照镜像（JSON）"),
            ("new_row_json", "变更后快照JSON", "TXT", None, None, "json", True, False, False, False, None, "变更后关键字段快照镜像（JSON）"),
            ("prev_hash", "前驱节点SHA256", "A64", 64, None, "char(64)", True, False, False, False, None, "上一条审计日志的SHA-256哈希（创世首条为64个0）"),
            ("entry_hash", "当前节点SHA256", "A64", 64, None, "char(64)", True, False, False, False, None, "当前条目防篡改SHA-256链式摘要"),
            ("created_at", "审计捕获时间", "DT", None, None, "datetime", True, False, False, False, "CURRENT_TIMESTAMP", "审计事件捕获时间戳"),
        ],
    },
]


# ============================================================================
# 2. 联系定义（3 条 1:1 联系 + 44 条 1:N 联系 + 4 条 Merise AssociationLink = 51 条外键）
# ============================================================================
# 格式:
# {
#   "code": 全局唯一英文标识 (与 SQL fk_* 一致),
#   "name": 全局唯一中文业务动词短语,
#   "parent": 父表/主导表 code (Object1),
#   "child": 子表/从属表 code (Object2),
#   "parent_col": 父表主键列,
#   "child_col": 子表外键列,
#   "kind": "1:1" | "1:N" | "ASSOC",
#   "parent_to_child_card": Entity1ToEntity2RoleCardinality (如 "0,1" 或 "0,n"),
#   "child_to_parent_card": Entity2ToEntity1RoleCardinality (如 "1,1" 或 "0,1"),
#   "dominant_role": "A" (仅 1:1 设置),
#   "dependent": bool (M:N 拆解出的复合主键识别联系为 True),
#   "on_delete": "RESTRICT" | "CASCADE" | "SET NULL",
# }

RELATIONSHIPS_METADATA: List[Dict[str, Any]] = [
    # --- 3 条 1:1 联系（显式设置 DominantRole = "A"） ---
    {
        "code": "fk_committee_student",
        "name": "担任班委职务",
        "parent": "student",
        "child": "committee_member",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "1:1",
        "parent_to_child_card": "0,1",
        "child_to_parent_card": "1,1",
        "dominant_role": "A",
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_fund_acc_class",
        "name": "开设阳光班费专户",
        "parent": "class_info",
        "child": "class_fund_account",
        "parent_col": "class_id",
        "child_col": "class_id",
        "kind": "1:1",
        "parent_to_child_card": "0,1",
        "child_to_parent_card": "1,1",
        "dominant_role": "A",
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_summary_activity",
        "name": "归档活动复盘总结",
        "parent": "activity",
        "child": "activity_summary",
        "parent_col": "activity_id",
        "child_col": "activity_id",
        "kind": "1:1",
        "parent_to_child_card": "0,1",
        "child_to_parent_card": "1,1",
        "dominant_role": "A",
        "dependent": False,
        "on_delete": "CASCADE",
    },

    # --- 44 条 1:N 业务联系（Name 与 Code 100% 唯一不重名） ---
    {
        "code": "fk_student_class",
        "name": "招收在籍学子",
        "parent": "class_info",
        "child": "student",
        "parent_col": "class_id",
        "child_col": "class_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_student_mentor",
        "name": "担任本科生学业导师",
        "parent": "teacher",
        "child": "student",
        "parent_col": "teacher_id",
        "child_col": "mentor_teacher_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "SET NULL",
    },
    {
        "code": "fk_teacher_class",
        "name": "配备指导导师",
        "parent": "class_info",
        "child": "teacher",
        "parent_col": "class_id",
        "child_col": "class_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_fund_acc_manager",
        "name": "托管班费总账",
        "parent": "committee_member",
        "child": "class_fund_account",
        "parent_col": "committee_id",
        "child_col": "manager_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_budget_account",
        "name": "划分专项经费预算",
        "parent": "class_fund_account",
        "child": "fund_budget",
        "parent_col": "account_id",
        "child_col": "account_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_budget_applicant",
        "name": "编制申报专项预算",
        "parent": "committee_member",
        "child": "fund_budget",
        "parent_col": "committee_id",
        "child_col": "applicant_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_budget_approver",
        "name": "审定专项预算方案",
        "parent": "teacher",
        "child": "fund_budget",
        "parent_col": "teacher_id",
        "child_col": "approver_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "SET NULL",
    },
    {
        "code": "fk_activity_class",
        "name": "主办班级二课活动",
        "parent": "class_info",
        "child": "activity",
        "parent_col": "class_id",
        "child_col": "class_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_activity_category",
        "name": "归口活动业务分类",
        "parent": "activity_category",
        "child": "activity",
        "parent_col": "category_id",
        "child_col": "category_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_activity_publisher",
        "name": "策划发布班级活动",
        "parent": "committee_member",
        "child": "activity",
        "parent_col": "committee_id",
        "child_col": "publisher_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_activity_budget",
        "name": "支撑活动经费预算",
        "parent": "fund_budget",
        "child": "activity",
        "parent_col": "budget_id",
        "child_col": "budget_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "SET NULL",
    },
    {
        "code": "fk_reg_activity",
        "name": "开放活动名额抢报",
        "parent": "activity",
        "child": "activity_registration",
        "parent_col": "activity_id",
        "child_col": "activity_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_reg_student",
        "name": "提交活动报名申请",
        "parent": "student",
        "child": "activity_registration",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_session_activity",
        "name": "开启活动签到场次",
        "parent": "activity",
        "child": "checkin_session",
        "parent_col": "activity_id",
        "child_col": "activity_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_session_creator",
        "name": "签发现场考勤口令",
        "parent": "committee_member",
        "child": "checkin_session",
        "parent_col": "committee_id",
        "child_col": "creator_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_chkrec_session",
        "name": "归集场次考勤明细",
        "parent": "checkin_session",
        "child": "checkin_record",
        "parent_col": "session_id",
        "child_col": "session_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_chkrec_student",
        "name": "参与现场考勤签到",
        "parent": "student",
        "child": "checkin_record",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_summary_author",
        "name": "执笔撰写活动纪要",
        "parent": "committee_member",
        "child": "activity_summary",
        "parent_col": "committee_id",
        "child_col": "author_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_feebatch_account",
        "name": "归口班费收缴专户",
        "parent": "class_fund_account",
        "child": "fee_collection_batch",
        "parent_col": "account_id",
        "child_col": "account_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_feebatch_creator",
        "name": "发起班费统一收缴",
        "parent": "committee_member",
        "child": "fee_collection_batch",
        "parent_col": "committee_id",
        "child_col": "creator_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_claim_budget",
        "name": "核控报销专项预算",
        "parent": "fund_budget",
        "child": "expense_claim",
        "parent_col": "budget_id",
        "child_col": "budget_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_claim_applicant",
        "name": "发起支出报销申请",
        "parent": "student",
        "child": "expense_claim",
        "parent_col": "student_id",
        "child_col": "applicant_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_claim_auditor",
        "name": "终审报销发票单据",
        "parent": "teacher",
        "child": "expense_claim",
        "parent_col": "teacher_id",
        "child_col": "auditor_teacher_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "SET NULL",
    },
    {
        "code": "fk_trans_account",
        "name": "记载账户审计流水",
        "parent": "class_fund_account",
        "child": "fund_transaction",
        "parent_col": "account_id",
        "child_col": "account_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_notice_class",
        "name": "面向全班下发通知",
        "parent": "class_info",
        "child": "notice",
        "parent_col": "class_id",
        "child_col": "class_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
        "on_update": "RESTRICT",
    },
    {
        "code": "fk_notice_pub_committee",
        "name": "发布班委日常通知",
        "parent": "committee_member",
        "child": "notice",
        "parent_col": "committee_id",
        "child_col": "publisher_committee_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
        "on_update": "RESTRICT",
    },
    {
        "code": "fk_notice_pub_teacher",
        "name": "发布导师重要通知",
        "parent": "teacher",
        "child": "notice",
        "parent_col": "teacher_id",
        "child_col": "publisher_teacher_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
        "on_update": "RESTRICT",
    },
    {
        "code": "fk_leave_student",
        "name": "提交请假销假申请",
        "parent": "student",
        "child": "leave_request",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_leave_activity",
        "name": "联动活动公假免签",
        "parent": "activity",
        "child": "leave_request",
        "parent_col": "activity_id",
        "child_col": "activity_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "SET NULL",
    },
    {
        "code": "fk_leave_reviewer",
        "name": "批复学生请假申请",
        "parent": "teacher",
        "child": "leave_request",
        "parent_col": "teacher_id",
        "child_col": "reviewer_teacher_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "SET NULL",
    },
    {
        "code": "fk_leave_return_confirm",
        "name": "核验学生返校销假",
        "parent": "teacher",
        "child": "leave_request",
        "parent_col": "teacher_id",
        "child_col": "return_confirm_by",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
        "on_update": "RESTRICT",
    },
    {
        "code": "fk_poll_class",
        "name": "启动班级民主评优",
        "parent": "class_info",
        "child": "award_poll",
        "parent_col": "class_id",
        "child_col": "class_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_poll_creator",
        "name": "组织发起评议项目",
        "parent": "committee_member",
        "child": "award_poll",
        "parent_col": "committee_id",
        "child_col": "creator_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_poll_supervisor",
        "name": "全程监督民主评优",
        "parent": "teacher",
        "child": "award_poll",
        "parent_col": "teacher_id",
        "child_col": "supervisor_teacher_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "0,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "SET NULL",
    },
    {
        "code": "fk_candidate_poll",
        "name": "征集评优候选学子",
        "parent": "award_poll",
        "child": "award_candidate",
        "parent_col": "poll_id",
        "child_col": "poll_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_candidate_student",
        "name": "申报参评荣誉奖项",
        "parent": "student",
        "child": "award_candidate",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_vote_candidate",
        "name": "汇集候选人支持票",
        "parent": "award_candidate",
        "child": "award_vote",
        "parent_col": "candidate_id",
        "child_col": "candidate_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_vote_voter_stu",
        "name": "行使民主评议投票",
        "parent": "student",
        "child": "award_vote",
        "parent_col": "student_id",
        "child_col": "voter_student_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_announce_class",
        "name": "公示班级章程喜报",
        "parent": "class_info",
        "child": "class_announcement",
        "parent_col": "class_id",
        "child_col": "class_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_announce_author",
        "name": "撰稿编发班级公告",
        "parent": "committee_member",
        "child": "class_announcement",
        "parent_col": "committee_id",
        "child_col": "author_committee_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_waitlist_activity",
        "name": "开启满员候补排队",
        "parent": "activity",
        "child": "activity_waitlist",
        "parent_col": "activity_id",
        "child_col": "activity_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_waitlist_student",
        "name": "登记活动满员候补",
        "parent": "student",
        "child": "activity_waitlist",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_consult_student",
        "name": "预约导师一对一约谈",
        "parent": "student",
        "child": "mentor_consultation",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_consult_mentor",
        "name": "开展本科生约谈指导",
        "parent": "teacher",
        "child": "mentor_consultation",
        "parent_col": "teacher_id",
        "child_col": "mentor_teacher_id",
        "kind": "1:N",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": False,
        "on_delete": "RESTRICT",
    },

    # --- 4 条由 CDM Merise M:N 关联转换出的依赖识别联系（ASSOC -> LDM/PDM 1:N Dependent） ---
    {
        "code": "fk_feepay_batch",
        "name": "包含批次缴费明细",
        "parent": "fee_collection_batch",
        "child": "fee_payment",
        "parent_col": "batch_id",
        "child_col": "batch_id",
        "kind": "ASSOC",
        "assoc_card": "0,n",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": True,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_feepay_student",
        "name": "缴纳批次个人班费",
        "parent": "student",
        "child": "fee_payment",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "ASSOC",
        "assoc_card": "0,n",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": True,
        "on_delete": "RESTRICT",
    },
    {
        "code": "fk_nread_notice",
        "name": "汇集通知已读回执",
        "parent": "notice",
        "child": "notice_read",
        "parent_col": "notice_id",
        "child_col": "notice_id",
        "kind": "ASSOC",
        "assoc_card": "0,n",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": True,
        "on_delete": "CASCADE",
    },
    {
        "code": "fk_nread_student",
        "name": "签署通知已读确认",
        "parent": "student",
        "child": "notice_read",
        "parent_col": "student_id",
        "child_col": "student_id",
        "kind": "ASSOC",
        "assoc_card": "0,n",
        "parent_to_child_card": "0,n",
        "child_to_parent_card": "1,1",
        "dominant_role": None,
        "dependent": True,
        "on_delete": "RESTRICT",
    },
]


# ============================================================================
# 3. PDM 27 个高频复合索引 + 5 个 ngram 全文索引（共 32 个索引，与 01_schema_tables.sql 100% 对齐）
# ============================================================================
COMPOSITE_INDEXES_METADATA: List[Dict[str, Any]] = [
    {
        "table": "student",
        "code": "idx_student_mentor_status_class_pts",
        "name": "学生导师状态班级与二课积分复合索引",
        "columns": [("mentor_teacher_id", True), ("account_status", True), ("class_id", True), ("activity_points", False)],
        "comment": "加速按学业导师+账户状态+班级过滤并按二课积分倒序查询学情",
    },
    {
        "table": "activity_registration",
        "code": "idx_act_reg_act_status_stu",
        "name": "活动报名活动状态与学生覆盖索引",
        "columns": [("activity_id", True), ("reg_status", True), ("student_id", True)],
        "comment": "加速按活动ID与报名状态统计或检索有效报名学生名单零回表覆盖查询",
    },
    {
        "table": "checkin_record",
        "code": "idx_chkrec_sess_status_stu",
        "name": "签到明细场次考勤状态与学生覆盖索引",
        "columns": [("session_id", True), ("attendance_status", True), ("student_id", True)],
        "comment": "加速按签到场次与考勤状态统计出席/迟到/请假/缺勤学生零回表覆盖聚合",
    },
    {
        "table": "fee_payment",
        "code": "idx_fee_payment_batch_status",
        "name": "班费缴纳批次状态与学生覆盖索引",
        "columns": [("batch_id", True), ("pay_status", True), ("student_id", True)],
        "comment": "加速按收缴批次与缴费状态统计已缴/待缴名单与金额",
    },
    {
        "table": "expense_claim",
        "code": "idx_expense_claim_status_created",
        "name": "报销单审核状态时间与预算复合索引",
        "columns": [("audit_status", True), ("created_at", False), ("budget_id", True)],
        "comment": "加速按审核状态+提交时间倒序检索待审/已批报销单并关联预算",
    },
    {
        "table": "fund_transaction",
        "code": "idx_fund_trans_acc_ym_type_amt",
        "name": "班费流水账户年月方向与金额覆盖索引",
        "columns": [("account_id", True), ("trans_ym", True), ("trans_type", True), ("amount", True)],
        "comment": "基于存储生成列 trans_ym 实现月度收支趋势零回表覆盖聚合",
    },
    {
        "table": "award_vote",
        "code": "idx_award_vote_voter_cand",
        "name": "评优投票人及候选人覆盖索引",
        "columns": [("voter_student_id", True), ("candidate_id", True)],
        "comment": "加速按投票学生ID与候选人ID核验投票记录与防重查重",
    },
    {
        "table": "activity_waitlist",
        "code": "idx_waitlist_act_status_join",
        "name": "活动候补状态与入队先后FIFO复合索引",
        "columns": [("activity_id", True), ("waitlist_status", True), ("joined_at", True), ("waitlist_id", True)],
        "comment": "加速满员活动退报时按先进先出顺序定位首位待递补学生",
    },
    {
        "table": "activity_waitlist",
        "code": "idx_waitlist_stu_status",
        "name": "学生候补队列状态覆盖索引",
        "columns": [("student_id", True), ("waitlist_status", True)],
        "comment": "加速学生个人工作台查询当前排队与已转正候补记录",
    },
    {
        "table": "mentor_consultation",
        "code": "idx_consult_mentor_status_time",
        "name": "导师约谈状态与预约时间复合索引",
        "columns": [("mentor_teacher_id", True), ("consultation_status", True), ("scheduled_start", False)],
        "comment": "加速导师工作台按约谈状态与预约时间倒序检索约谈工单",
    },
    {
        "table": "mentor_consultation",
        "code": "idx_consult_stu_time",
        "name": "学生导师约谈时间线复合索引",
        "columns": [("student_id", True), ("scheduled_start", False)],
        "comment": "加速学生按预约时间倒序浏览个人导师约谈历史与纪要",
    },
    {
        "table": "activity",
        "code": "idx_activity_class_status_time",
        "name": "活动班级状态与开始时间复合索引",
        "columns": [("class_id", True), ("activity_status", True), ("start_time", False)],
        "comment": "加速按班级+活动状态过滤并按开始时间倒序展示活动大厅列表",
    },
    {
        "table": "activity",
        "code": "idx_activity_status_endtime",
        "name": "活动状态与结束时间复合索引",
        "columns": [("activity_status", True), ("end_time", True)],
        "comment": "加速活动状态自动流转巡检与按活动状态及结束时间范围检索",
    },
    {
        "table": "fund_transaction",
        "code": "idx_fund_trans_acc_time_type",
        "name": "班费流水账户记账时间与方向复合索引",
        "columns": [("account_id", True), ("trans_time", False), ("trans_type", True)],
        "comment": "加速阳光账本按账户+记账时间倒序+收支方向检索与对账分析",
    },
    {
        "table": "expense_claim",
        "code": "idx_expense_claim_bgt_status",
        "name": "报销申请预算审核状态与时间复合索引",
        "columns": [("budget_id", True), ("audit_status", True), ("created_at", False)],
        "comment": "加速专项预算下待审/已批报销单过滤与时间线展示",
    },
    {
        "table": "notice",
        "code": "idx_notice_class_pin_level_pub",
        "name": "通知置顶等级与发布时间复合索引",
        "columns": [("class_id", True), ("is_pinned", False), ("notice_level", True), ("published_at", False)],
        "comment": "加速通知中心置顶优先、紧急等级、发布时间倒序多维排序",
    },
    {
        "table": "leave_request",
        "code": "idx_leave_stu_status_act",
        "name": "请假单学生审批状态与关联活动复合索引",
        "columns": [("student_id", True), ("approval_status", True), ("activity_id", True)],
        "comment": "覆盖索引加速考勤结算存储过程检索学生获批关联活动请假单",
    },
    {
        "table": "student",
        "code": "idx_student_class_points_status",
        "name": "学生班级状态与二课积分排行复合索引",
        "columns": [("class_id", True), ("account_status", True), ("activity_points", False)],
        "comment": "加速本班活跃学生第二课堂积分排行榜与驾驶舱学情检索",
    },
    {
        "table": "sys_audit_change_log",
        "code": "idx_cdc_table_time",
        "name": "CDC审计日志业务表与捕获时间倒序复合索引",
        "columns": [("table_name", True), ("created_at", False)],
        "comment": "加速按源业务表名与捕获时间倒序分页检索防篡改CDC审计哈希链",
    },
    {
        "table": "activity_registration",
        "code": "idx_act_reg_stu_status_act",
        "name": "活动报名学生状态与活动覆盖索引",
        "columns": [("student_id", True), ("reg_status", True), ("activity_id", True)],
        "comment": "加速导师配对全景视图与学生工作台按学生统计有效报名活动",
    },
    {
        "table": "checkin_record",
        "code": "idx_chkrec_stu_status_sess",
        "name": "签到明细学生考勤状态与场次覆盖索引",
        "columns": [("student_id", True), ("attendance_status", True), ("session_id", True)],
        "comment": "加速按学生统计出席/迟到/请假考勤次数零回表聚合",
    },
    {
        "table": "fee_payment",
        "code": "idx_feepay_stu_status_batch",
        "name": "班费缴纳学生状态与批次覆盖索引",
        "columns": [("student_id", True), ("pay_status", True), ("batch_id", True)],
        "comment": "加速按学生ID检索待缴班费批次及欠费统计",
    },
    {
        "table": "checkin_session",
        "code": "idx_session_act_status_until",
        "name": "签到场次活动状态与截止时间复合索引",
        "columns": [("activity_id", True), ("session_status", True), ("valid_until", True)],
        "comment": "加速活动已结算归档保护与签到场次自动巡检",
    },
    {
        "table": "award_poll",
        "code": "idx_award_poll_status_endtime",
        "name": "评优项目状态与截止时间复合索引",
        "columns": [("poll_status", True), ("end_time", True)],
        "comment": "加速定时事件巡检已到期投票项目并自动归档",
    },
    {
        "table": "award_poll",
        "code": "idx_award_poll_class_status",
        "name": "评优项目班级状态与主键倒序复合索引",
        "columns": [("class_id", True), ("poll_status", True), ("poll_id", False)],
        "comment": "加速按班级和投票状态倒序展示民主评优项目列表",
    },
    {
        "table": "class_announcement",
        "code": "idx_announce_class_feat_pub",
        "name": "班级公告班级精选与发布时间倒序复合索引",
        "columns": [("class_id", True), ("is_featured", False), ("published_at", False)],
        "comment": "加速公告专栏按班级过滤并按精选头条及发布时间倒序展示",
    },
    {
        "table": "leave_request",
        "code": "idx_leave_status_created",
        "name": "请假单审批状态提交时间与学生复合索引",
        "columns": [("approval_status", True), ("created_at", False), ("student_id", True)],
        "comment": "加速教师审批待办队列按状态与提交时间倒序分页检索",
    },
    # --- 5 个 MySQL 8.0 ngram 全文检索索引 (FULLTEXT) ---
    {
        "table": "activity",
        "code": "ft_activity_search",
        "name": "活动标题地点与策划方案ngram全文索引",
        "columns": [("title", True), ("subtitle", True), ("location", True), ("description", True)],
        "index_type": "FULLTEXT",
        "comment": "MySQL 8.0 ngram 全文检索索引：加速活动大厅中文关键词全文检索",
    },
    {
        "table": "expense_claim",
        "code": "ft_claim_search",
        "name": "报销标题商户与用途说明ngram全文索引",
        "columns": [("claim_title", True), ("vendor_name", True), ("claim_reason", True)],
        "index_type": "FULLTEXT",
        "comment": "MySQL 8.0 ngram 全文检索索引：加速阳光班费报销单中文关键词检索",
    },
    {
        "table": "notice",
        "code": "ft_notice_search",
        "name": "通知标题正文与标签ngram全文索引",
        "columns": [("title", True), ("content", True), ("category_tag", True)],
        "index_type": "FULLTEXT",
        "comment": "MySQL 8.0 ngram 全文检索索引：加速班级通知中心全文搜索",
    },
    {
        "table": "leave_request",
        "code": "ft_leave_search",
        "name": "请假去向与事由ngram全文索引",
        "columns": [("destination", True), ("reason", True)],
        "index_type": "FULLTEXT",
        "comment": "MySQL 8.0 ngram 全文检索索引：加速请假记录去向与事由全文检索",
    },
    {
        "table": "class_announcement",
        "code": "ft_announce_search",
        "name": "班级公告标题摘要与正文ngram全文索引",
        "columns": [("title", True), ("summary_excerpt", True), ("content", True)],
        "index_type": "FULLTEXT",
        "comment": "MySQL 8.0 ngram 全文检索索引：加速班级章程喜报与公示全文搜索",
    },
]


# ============================================================================
# 4. PDM 5 个显式列名视图（严禁 SELECT *，所有投影列显式声明）
# ============================================================================
VIEWS_METADATA: List[Dict[str, Any]] = [
    {
        "code": "v_activity_overview",
        "name": "班级活动全景与考勤报名概览视图",
        "comment": "聚合活动全景、分类配色、发布班委、关联专项预算及核定额度、剩余名额、实时候补人数与满员率",
        "grid": (3, 4),
        "tables": ["activity", "class_info", "activity_category", "committee_member", "student", "fund_budget", "activity_summary", "activity_waitlist"],
        "columns": [
            ("activity_id", "活动主键ID", "int"),
            ("class_id", "所属班级ID", "int"),
            ("class_code", "班级唯一编码", "varchar(20)"),
            ("class_name", "班级官方全称", "varchar(100)"),
            ("title", "活动主标题", "varchar(120)"),
            ("subtitle", "活动副标题", "varchar(200)"),
            ("cover_tag", "卡片角标", "varchar(40)"),
            ("description", "活动策划方案", "text"),
            ("category_id", "活动分类ID", "int"),
            ("category_name", "活动分类名称", "varchar(50)"),
            ("category_code", "分类英文编码", "varchar(30)"),
            ("badge_color", "分类标签色", "varchar(20)"),
            ("publisher_committee_id", "发布班委ID", "int"),
            ("publisher_student_id", "发布班委学生ID", "int"),
            ("publisher_name", "发布班委姓名", "varchar(50)"),
            ("publisher_position", "发布班委职务", "varchar(50)"),
            ("budget_id", "关联专项预算ID", "int"),
            ("budget_title", "关联专项预算标题", "varchar(120)"),
            ("budget_planned_amount", "关联专项预算额度", "decimal(10,2)"),
            ("location", "举办地点", "varchar(150)"),
            ("start_time", "开始时间", "datetime"),
            ("end_time", "结束时间", "datetime"),
            ("reg_deadline", "报名截止时间", "datetime"),
            ("max_participants", "名额上限", "int"),
            ("current_participants", "已报名人数", "int"),
            ("remaining_slots", "剩余可报席位", "int"),
            ("waitlist_count", "当前候补排队人数", "bigint"),
            ("fill_rate_pct", "名额满员率百分比", "decimal(6,2)"),
            ("reward_points", "奖励二课积分", "int"),
            ("is_mandatory", "是否全员必修", "tinyint(1)"),
            ("activity_status", "活动状态", "varchar(20)"),
            ("has_summary", "是否已归档总结", "tinyint(1)"),
            ("satisfaction_score", "满意度均分", "decimal(3,1)"),
            ("created_at", "活动发布时间", "datetime"),
        ],
        "sql": (
            "SELECT\n"
            "    a.activity_id,\n"
            "    a.class_id,\n"
            "    ci.class_code,\n"
            "    ci.class_name,\n"
            "    a.title,\n"
            "    a.subtitle,\n"
            "    a.cover_tag,\n"
            "    a.description,\n"
            "    a.category_id,\n"
            "    ac.category_name,\n"
            "    ac.category_code,\n"
            "    ac.badge_color,\n"
            "    a.publisher_id AS publisher_committee_id,\n"
            "    cm.student_id AS publisher_student_id,\n"
            "    stu.real_name AS publisher_name,\n"
            "    cm.position_name AS publisher_position,\n"
            "    a.budget_id,\n"
            "    fb.budget_title,\n"
            "    fb.planned_amount AS budget_planned_amount,\n"
            "    a.location,\n"
            "    a.start_time,\n"
            "    a.end_time,\n"
            "    a.reg_deadline,\n"
            "    a.max_participants,\n"
            "    a.current_participants,\n"
            "    GREATEST(a.remaining_slots, 0) AS remaining_slots,\n"
            "    COALESCE(wl_stat.waitlist_count, 0) AS waitlist_count,\n"
            "    ROUND(a.current_participants * 100.0 / a.max_participants, 2) AS fill_rate_pct,\n"
            "    a.reward_points,\n"
            "    a.is_mandatory,\n"
            "    a.activity_status,\n"
            "    IF(asum.summary_id IS NOT NULL, 1, 0) AS has_summary,\n"
            "    asum.satisfaction_score,\n"
            "    a.created_at\n"
            "FROM activity a\n"
            "JOIN class_info ci ON ci.class_id = a.class_id\n"
            "JOIN activity_category ac ON ac.category_id = a.category_id\n"
            "JOIN committee_member cm ON cm.committee_id = a.publisher_id\n"
            "JOIN student stu ON stu.student_id = cm.student_id\n"
            "LEFT JOIN fund_budget fb ON fb.budget_id = a.budget_id\n"
            "LEFT JOIN activity_summary asum ON asum.activity_id = a.activity_id\n"
            "LEFT JOIN (\n"
            "    SELECT\n"
            "        aw.activity_id,\n"
            "        COUNT(*) AS waitlist_count\n"
            "    FROM activity_waitlist aw\n"
            "    WHERE aw.waitlist_status = 'WAITING'\n"
            "    GROUP BY aw.activity_id\n"
            ") wl_stat ON wl_stat.activity_id = a.activity_id"
        ),
    },
    {
        "code": "v_class_fund_transparency",
        "name": "阳光班费收支预算透明公示视图",
        "comment": "阳光班费专项预算执行率、剩余可用预算、审批导师与当前班费专户总余额",
        "grid": (3, 5),
        "tables": ["fund_budget", "class_fund_account", "committee_member", "student", "teacher", "expense_claim"],
        "columns": [
            ("budget_id", "专项预算ID", "int"),
            ("account_id", "班费总账ID", "int"),
            ("account_name", "班费专户名称", "varchar(100)"),
            ("class_id", "所属班级ID", "int"),
            ("term_name", "所属学期", "varchar(40)"),
            ("budget_title", "专项预算标题", "varchar(120)"),
            ("budget_category", "预算科目类别", "varchar(50)"),
            ("budget_desc", "预算测算明细", "text"),
            ("planned_amount", "核定预算总额", "decimal(10,2)"),
            ("used_amount", "累计已用额度", "decimal(10,2)"),
            ("remaining_budget", "剩余可用预算", "decimal(10,2)"),
            ("execution_rate_pct", "预算执行率百分比", "decimal(6,2)"),
            ("approval_status", "预算审批状态", "varchar(16)"),
            ("approval_comment", "教师审批意见", "varchar(255)"),
            ("approved_at", "审批通过时间", "datetime"),
            ("applicant_committee_id", "申报班委ID", "int"),
            ("applicant_name", "申报班委姓名", "varchar(50)"),
            ("applicant_position", "申报班委职务", "varchar(50)"),
            ("approver_teacher_id", "审批导师ID", "int"),
            ("approver_teacher_name", "审批导师姓名", "varchar(50)"),
            ("approver_title", "审批导师职称", "varchar(60)"),
            ("approved_claim_count", "已批准报销单数", "bigint"),
            ("pending_claim_count", "待审批报销单数", "bigint"),
            ("account_current_balance", "专户实时结余", "decimal(10,2)"),
            ("account_total_income", "专户累计总收入", "decimal(10,2)"),
            ("account_total_expense", "专户累计总支出", "decimal(10,2)"),
            ("warning_threshold", "低水位预警阈值", "decimal(10,2)"),
            ("created_at", "预算创建时间", "datetime"),
        ],
        "sql": (
            "SELECT\n"
            "    fb.budget_id,\n"
            "    fb.account_id,\n"
            "    cfa.account_name,\n"
            "    cfa.class_id,\n"
            "    fb.term_name,\n"
            "    fb.budget_title,\n"
            "    fb.budget_category,\n"
            "    fb.budget_desc,\n"
            "    fb.planned_amount,\n"
            "    fb.used_amount,\n"
            "    (fb.planned_amount - fb.used_amount) AS remaining_budget,\n"
            "    ROUND(fb.used_amount * 100.0 / fb.planned_amount, 2) AS execution_rate_pct,\n"
            "    fb.approval_status,\n"
            "    fb.approval_comment,\n"
            "    fb.approved_at,\n"
            "    fb.applicant_id AS applicant_committee_id,\n"
            "    stu.real_name AS applicant_name,\n"
            "    cm.position_name AS applicant_position,\n"
            "    fb.approver_id AS approver_teacher_id,\n"
            "    t.real_name AS approver_teacher_name,\n"
            "    t.title_name AS approver_title,\n"
            "    COALESCE(ec_stat.approved_claim_count, 0) AS approved_claim_count,\n"
            "    COALESCE(ec_stat.pending_claim_count, 0) AS pending_claim_count,\n"
            "    cfa.current_balance AS account_current_balance,\n"
            "    cfa.total_income AS account_total_income,\n"
            "    cfa.total_expense AS account_total_expense,\n"
            "    cfa.warning_threshold,\n"
            "    fb.created_at\n"
            "FROM fund_budget fb\n"
            "JOIN class_fund_account cfa ON cfa.account_id = fb.account_id\n"
            "JOIN committee_member cm ON cm.committee_id = fb.applicant_id\n"
            "JOIN student stu ON stu.student_id = cm.student_id\n"
            "LEFT JOIN teacher t ON t.teacher_id = fb.approver_id\n"
            "LEFT JOIN (\n"
            "    SELECT\n"
            "        ec.budget_id,\n"
            "        COUNT(CASE WHEN ec.audit_status = 'APPROVED' THEN 1 END) AS approved_claim_count,\n"
            "        COUNT(CASE WHEN ec.audit_status = 'PENDING'  THEN 1 END) AS pending_claim_count\n"
            "    FROM expense_claim ec\n"
            "    GROUP BY ec.budget_id\n"
            ") ec_stat ON ec_stat.budget_id = fb.budget_id"
        ),
    },
    {
        "code": "v_notice_unread_tracker",
        "name": "必读通知阅读进度与未读督办追踪视图",
        "comment": "精准追踪每条必读通知尚未确认回执的学生名单与联系方式",
        "grid": (4, 4),
        "tables": ["notice", "student", "notice_read", "teacher", "committee_member"],
        "columns": [
            ("notice_id", "通知主键ID", "int"),
            ("class_id", "所属班级ID", "int"),
            ("title", "通知标题", "varchar(150)"),
            ("notice_level", "重要紧急等级", "varchar(16)"),
            ("category_tag", "通知业务标签", "varchar(40)"),
            ("published_at", "发布时间", "datetime"),
            ("confirm_deadline", "回执截止时间", "datetime"),
            ("is_overdue", "是否逾期未读", "tinyint(1)"),
            ("publisher_display_name", "发布人身份姓名", "varchar(120)"),
            ("student_id", "未读学生ID", "int"),
            ("student_no", "未读学生学号", "varchar(20)"),
            ("real_name", "未读学生姓名", "varchar(50)"),
            ("gender", "性别", "varchar(4)"),
            ("dorm_room", "宿舍楼栋房间", "varchar(50)"),
            ("phone", "联系手机号", "varchar(20)"),
            ("email", "校园邮箱", "varchar(100)"),
        ],
        "sql": (
            "SELECT\n"
            "    n.notice_id,\n"
            "    n.class_id,\n"
            "    n.title,\n"
            "    n.notice_level,\n"
            "    n.category_tag,\n"
            "    n.published_at,\n"
            "    n.confirm_deadline,\n"
            "    CASE WHEN n.confirm_deadline IS NOT NULL AND NOW() > n.confirm_deadline THEN 1 ELSE 0 END AS is_overdue,\n"
            "    COALESCE(CONCAT(t.real_name, '（', t.title_name, '）'), CONCAT(cstu.real_name, '（', cm.position_name, '）')) AS publisher_display_name,\n"
            "    s.student_id,\n"
            "    s.student_no,\n"
            "    s.real_name,\n"
            "    s.gender,\n"
            "    s.dorm_room,\n"
            "    s.phone,\n"
            "    s.email\n"
            "FROM notice n\n"
            "JOIN student s ON s.class_id = n.class_id AND s.account_status = 'ACTIVE'\n"
            "LEFT JOIN notice_read nr ON nr.notice_id = n.notice_id AND nr.student_id = s.student_id\n"
            "LEFT JOIN teacher t ON t.teacher_id = n.publisher_teacher_id\n"
            "LEFT JOIN committee_member cm ON cm.committee_id = n.publisher_committee_id\n"
            "LEFT JOIN student cstu ON cstu.student_id = cm.student_id\n"
            "WHERE n.require_confirm = 1 AND nr.student_id IS NULL"
        ),
    },
    {
        "code": "v_award_poll_leaderboard",
        "name": "民主评优候选人实时得票排行榜视图",
        "comment": "基于 MySQL 8.0 RANK() OVER 窗口函数实时生成评优候选人得票、二课积分与实绩项数排行榜",
        "grid": (4, 5),
        "tables": ["award_candidate", "award_poll", "student"],
        "columns": [
            ("poll_id", "评优项目ID", "int"),
            ("poll_title", "评优项目名称", "varchar(120)"),
            ("term_name", "评选所属学期", "varchar(40)"),
            ("poll_category", "奖项类别", "varchar(50)"),
            ("poll_status", "项目状态", "varchar(16)"),
            ("award_quota", "拟推荐名额", "int"),
            ("max_votes_per_student", "每人可投上限", "int"),
            ("start_time", "开启时间", "datetime"),
            ("end_time", "截止时间", "datetime"),
            ("candidate_id", "候选人记录ID", "int"),
            ("student_id", "候选学生ID", "int"),
            ("student_no", "候选人学号", "varchar(20)"),
            ("real_name", "候选人姓名", "varchar(50)"),
            ("political_status", "政治面貌", "varchar(30)"),
            ("activity_points", "累计二课积分", "int"),
            ("milestone_count", "代表性科研竞赛与班务实绩项数", "int"),
            ("honor_tags", "代表性荣誉标签", "varchar(200)"),
            ("achievement_statement", "竞选先进事迹", "text"),
            ("qualify_status", "资格审查状态", "varchar(16)"),
            ("review_remark", "资格审查意见", "varchar(200)"),
            ("vote_count", "累计有效得票数", "int"),
            ("vote_rank", "得票排名", "bigint"),
            ("is_within_quota", "是否入围差额名额", "tinyint(1)"),
        ],
        "sql": (
            "SELECT\n"
            "    ap.poll_id,\n"
            "    ap.poll_title,\n"
            "    ap.term_name,\n"
            "    ap.poll_category,\n"
            "    ap.poll_status,\n"
            "    ap.award_quota,\n"
            "    ap.max_votes_per_student,\n"
            "    ap.start_time,\n"
            "    ap.end_time,\n"
            "    ac.candidate_id,\n"
            "    ac.student_id,\n"
            "    s.student_no,\n"
            "    s.real_name,\n"
            "    s.political_status,\n"
            "    s.activity_points,\n"
            "    ac.milestone_count,\n"
            "    ac.honor_tags,\n"
            "    ac.achievement_statement,\n"
            "    ac.qualify_status,\n"
            "    ac.review_remark,\n"
            "    ac.vote_count,\n"
            "    RANK() OVER (PARTITION BY ac.poll_id ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC) AS vote_rank,\n"
            "    CASE WHEN ac.qualify_status = 'QUALIFIED' AND RANK() OVER (PARTITION BY ac.poll_id ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC) <= ap.award_quota THEN 1 ELSE 0 END AS is_within_quota\n"
            "FROM award_candidate ac\n"
            "JOIN award_poll ap ON ap.poll_id = ac.poll_id\n"
            "JOIN student s ON s.student_id = ac.student_id"
        ),
    },
    {
        "code": "v_mentor_mentee_overview",
        "name": "学业导师配对与班务参与全景视图",
        "comment": "串联全校三届学生学籍、BDSC/学院学业导师配对与非敏感班务参与指标全景（零敏感学业数据）",
        "grid": (4, 3),
        "tables": [
            "student",
            "class_info",
            "teacher",
            "activity_registration",
            "checkin_record",
            "leave_request",
            "notice",
            "notice_read",
            "fee_payment",
        ],
        "columns": [
            ("student_id", "学生主键ID", "int"),
            ("student_no", "学号", "varchar(20)"),
            ("student_name", "学生姓名", "varchar(50)"),
            ("gender", "性别", "varchar(4)"),
            ("dorm_room", "宿舍楼栋房间", "varchar(50)"),
            ("class_id", "所属班级ID", "int"),
            ("class_code", "班级唯一编码", "varchar(20)"),
            ("class_name", "班级官方全称", "varchar(100)"),
            ("grade_year", "入学年级", "int"),
            ("mentor_teacher_id", "本科生学业导师ID", "int"),
            ("mentor_teacher_no", "学业导师教工号", "varchar(20)"),
            ("mentor_name", "学业导师姓名", "varchar(50)"),
            ("mentor_office", "导师办公楼宇房间", "varchar(80)"),
            ("mentor_remark", "导师分配状态备注", "varchar(100)"),
            ("activity_points", "累计二课积分", "int"),
            ("account_status", "账户状态", "varchar(20)"),
            ("registered_activity_cnt", "有效报名活动数", "bigint"),
            ("attended_session_cnt", "实际参会签到次数", "bigint"),
            ("pending_leave_cnt", "待审批请假单数", "bigint"),
            ("unread_required_notice_cnt", "未读必读通知数", "bigint"),
            ("unpaid_fee_cnt", "待缴班费批次数", "bigint"),
        ],
        "sql": (
            "SELECT\n"
            "    s.student_id,\n"
            "    s.student_no,\n"
            "    s.real_name AS student_name,\n"
            "    s.gender,\n"
            "    s.dorm_room,\n"
            "    s.class_id,\n"
            "    ci.class_code,\n"
            "    ci.class_name,\n"
            "    ci.grade_year,\n"
            "    s.mentor_teacher_id,\n"
            "    t.teacher_no AS mentor_teacher_no,\n"
            "    t.real_name AS mentor_name,\n"
            "    t.office_room AS mentor_office,\n"
            "    s.mentor_remark,\n"
            "    s.activity_points,\n"
            "    s.account_status,\n"
            "    (SELECT COUNT(*)\n"
            "       FROM activity_registration ar\n"
            "      WHERE ar.student_id = s.student_id\n"
            "        AND ar.reg_status = 'REGISTERED') AS registered_activity_cnt,\n"
            "    (SELECT COUNT(*)\n"
            "       FROM checkin_record cr\n"
            "      WHERE cr.student_id = s.student_id\n"
            "        AND cr.attendance_status IN ('PRESENT', 'LATE', 'LEAVE')) AS attended_session_cnt,\n"
            "    (SELECT COUNT(*)\n"
            "       FROM leave_request lr\n"
            "      WHERE lr.student_id = s.student_id\n"
            "        AND lr.approval_status = 'PENDING') AS pending_leave_cnt,\n"
            "    (SELECT COUNT(*)\n"
            "       FROM notice n\n"
            "      WHERE n.class_id = s.class_id\n"
            "        AND n.require_confirm = 1\n"
            "        AND NOT EXISTS (\n"
            "            SELECT 1\n"
            "              FROM notice_read nr\n"
            "             WHERE nr.notice_id = n.notice_id\n"
            "               AND nr.student_id = s.student_id\n"
            "        )) AS unread_required_notice_cnt,\n"
            "    (SELECT COUNT(*)\n"
            "       FROM fee_payment fp\n"
            "      WHERE fp.student_id = s.student_id\n"
            "        AND fp.pay_status = 'UNPAID') AS unpaid_fee_cnt\n"
            "FROM student s\n"
            "JOIN class_info ci ON ci.class_id = s.class_id\n"
            "LEFT JOIN teacher t ON t.teacher_id = s.mentor_teacher_id"
        ),
    },
]


# ============================================================================
# 5. 画布网格坐标计算引擎（5 列业务泳道 × 7 行，保证 100% 零重叠与 >= 11000 净间距）
# ============================================================================
# PowerDesigner 逻辑坐标单位：1 像素 ≈ 26 单位
# 列中心间距 DX = 40000，行中心间距 DY = 40000
# 矩形宽度最大 23600（水平净间距 >= 16400），高度按字段行数精确计算且最大不超过 29000（垂直净间距 >= 11000）
GRID_COL_X = {
    0: -80000,
    1: -40000,
    2: 0,
    3: 40000,
    4: 80000,
}

GRID_ROW_Y = {
    0: 120000,
    1: 80000,
    2: 40000,
    3: 0,
    4: -40000,
    5: -80000,
    6: -120000,
}


def compute_node_rect(
    grid_col: int,
    grid_row: int,
    attr_count: int,
    is_association_cdm: bool = False,
) -> Tuple[int, int, int, int]:
    """返回 (x1, y1, x2, y2)，满足 x1 < x2 且 y1 < y2，严格限制在网格单元安全包络内。"""
    cx = GRID_COL_X[grid_col]
    cy = GRID_ROW_Y[grid_row]
    if is_association_cdm:
        half_w = 10500
        half_h = max(4800, 2400 + attr_count * 620)
    else:
        half_w = 11800
        half_h = min(14500, max(5500, 2600 + attr_count * 600))
    return (cx - half_w, cy - half_h, cx + half_w, cy + half_h)


def format_rect(rect: Tuple[int, int, int, int]) -> str:
    return f"(({rect[0]},{rect[1]}), ({rect[2]},{rect[3]}))"


def compute_link_geometry(
    src_rect: Tuple[int, int, int, int],
    dst_rect: Tuple[int, int, int, int],
    offset_idx: int = 0,
) -> Tuple[str, str]:
    """
    根据源符号与目标符号矩形计算正交折线端点序列 ListOfPoints 及外包框 Rect。
    offset_idx 用于同一对节点间若存在多条连线或相邻走廊分流时做微小偏移，避免折线完全重合。
    """
    sx = (src_rect[0] + src_rect[2]) // 2
    sy = (src_rect[1] + src_rect[3]) // 2
    dx = (dst_rect[0] + dst_rect[2]) // 2
    dy = (dst_rect[1] + dst_rect[3]) // 2

    shift = ((offset_idx % 5) - 2) * 450

    if sx == dx:
        # 同一泳道垂直连接
        px1, py1 = sx + shift, sy
        px2, py2 = dx + shift, dy
        pts = [(px1, py1), (px2, py2)]
    elif sy == dy:
        # 同一行水平连接
        px1, py1 = sx, sy + shift
        px2, py2 = dx, dy + shift
        pts = [(px1, py1), (px2, py2)]
    else:
        # 跨泳道正交三段折线连接（走两列之间的空白走廊中线）
        mid_x = (sx + dx) // 2 + shift
        pts = [(sx, sy), (mid_x, sy), (mid_x, dy), (dx, dy)]

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    if min_x == max_x:
        max_x += 200
    if min_y == max_y:
        max_y += 200

    pts_str = "(" + ", ".join(f"({x},{y})" for x, y in pts) + ")"
    rect_str = f"(({min_x},{min_y}), ({max_x},{max_y}))"
    return rect_str, pts_str


def xml_common_meta(
    scope: str,
    obj_key: str,
    name: str,
    code: str,
    comment: Optional[str] = None,
) -> List[str]:
    """生成 PowerDesigner 标准对象头属性行。"""
    lines = [
        f"<a:ObjectID>{det_guid(scope, obj_key)}</a:ObjectID>",
        f"<a:Name>{escape(name)}</a:Name>",
        f"<a:Code>{escape(code)}</a:Code>",
        f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
        f"<a:Creator>{CREATOR}</a:Creator>",
        f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
        f"<a:Modifier>{CREATOR}</a:Modifier>",
    ]
    if comment:
        lines.append(f"<a:Comment>{escape(comment)}</a:Comment>")
    return lines


# ============================================================================
# 6. CDM 生成器（Conceptual Data Model — E/R + Merise Notation）
# ============================================================================
CDM_MODEL_OPTIONS = """[ModelOptions]

[ModelOptions\\Conceptual options]
CaseSensitivity=No
DisplayName=Yes
EnableTrans=No
UseTerm=No
EnableRequirements=No
InfoUnique=Yes
AllowReuse=Yes
InfoAllowReuse=Yes
Notation=2
RlshUnique=Yes
DefaultDttp=
DomnCopyDttp=Yes
DomnCopyChck=No
DomnCopyRule=No
DomnCopyExat=No
DomnCopyMand=No
DttpFullName=Yes
RlshMigrateDomain=Yes
RlshMigrateCheck=Yes
RlshMigrateRule=Yes
RlshMigrateExtd=Yes
RlshAllowNN=No
FKNameTemplate=%.3:PARENT%_%ATTRIBUTE%
FKNameTemplateUsage=No

[ModelOptions\\Conceptual options\\NamingOptionsTemplates]

[ModelOptions\\Conceptual options\\ClssNamingOptions]

[ModelOptions\\Conceptual options\\ClssNamingOptions\\FILO]

[ModelOptions\\Conceptual options\\ClssNamingOptions\\FILO\\Name]
Template=
MaxLen=254
Case=M
ValidChar=
InvldChar=
AllValid=Yes
NoAccent=No
DefaultChar=
Script=
ConvTable=

[ModelOptions\\Conceptual options\\ClssNamingOptions\\FILO\\Code]
Template=
MaxLen=254
Case=M
ValidChar=
InvldChar=
AllValid=Yes
NoAccent=No
DefaultChar=
Script=
ConvTable=

[ModelOptions\\Conceptual options\\ClssNamingOptions\\CDMDTITEM]

[ModelOptions\\Conceptual options\\ClssNamingOptions\\CDMDTITEM\\Name]
Template=
MaxLen=254
Case=M
ValidChar=
InvldChar=
AllValid=Yes
NoAccent=No
DefaultChar=
Script=
ConvTable=

[ModelOptions\\Conceptual options\\ClssNamingOptions\\CDMDTITEM\\Code]
Template=
MaxLen=254
Case=M
ValidChar=
InvldChar=
AllValid=Yes
NoAccent=No
DefaultChar=
Script=
ConvTable=
UniqueCode=No
"""


def generate_cdm() -> Dict[str, Any]:
    ids = IdAllocator()
    root_id = ids.next_id()       # o1
    model_id = ids.next_id()      # o2
    diagram_id = ids.next_id()    # o3

    entity_ids: Dict[str, str] = {}
    assoc_ids: Dict[str, str] = {}
    symbol_ids: Dict[str, str] = {}
    node_rects: Dict[str, Tuple[int, int, int, int]] = {}

    data_items_xml: List[str] = []
    entities_xml: List[str] = []
    associations_xml: List[str] = []
    relationships_xml: List[str] = []
    assoc_links_xml: List[str] = []

    node_symbols_xml: List[str] = []
    link_symbols_xml: List[str] = []

    # 1. 构建 24 个业务实体 与 2 个带属性的 Merise 多对多关联
    for tbl in TABLES_METADATA:
        tcode = tbl["code"]
        tname = tbl["name"]
        tcomment = tbl["comment"]
        zone = tbl["zone"]
        gcol, grow = tbl["grid"]
        fill_col, line_col, _ = ZONE_PALETTE[zone]

        # CDM 中仅保留固有业务属性（不含迁移外键列）
        intrinsic_cols: List[ColSpec] = [c for c in tbl["columns"] if not c[8]]

        if not tbl["is_association"]:
            ent_id = ids.next_id()
            entity_ids[tcode] = ent_id
            ident_id = ids.next_id()

            pk_attr_ids: List[str] = []
            attrs_blocks: List[str] = []

            for col in intrinsic_cols:
                ccode, cname, ctype, clen, cprec, _, cmand, is_pk, _, _, cdef, ccomm = col
                di_id = ids.next_id()
                ea_id = ids.next_id()
                if is_pk:
                    pk_attr_ids.append(ea_id)

                # 专属 DataItem（杜绝同名属性全局污染）
                di_lines = [f'<o:DataItem Id="{di_id}">']
                di_lines.extend(xml_common_meta("CDM_DI", f"{tcode}.{ccode}", cname, ccode, ccomm))
                di_lines.append(f"<a:DataType>{escape(ctype)}</a:DataType>")
                if clen is not None:
                    di_lines.append(f"<a:Length>{clen}</a:Length>")
                if cprec is not None:
                    di_lines.append(f"<a:Precision>{cprec}</a:Precision>")
                if cdef is not None:
                    di_lines.append(f"<a:DefaultValue>{escape(cdef)}</a:DefaultValue>")
                di_lines.append("</o:DataItem>")
                data_items_xml.append("\n".join(di_lines))

                # EntityAttribute 引用专属 DataItem
                ea_lines = [
                    f'<o:EntityAttribute Id="{ea_id}">',
                    f"<a:ObjectID>{det_guid('CDM_EA', f'{tcode}.{ccode}')}</a:ObjectID>",
                    f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                    f"<a:Creator>{CREATOR}</a:Creator>",
                    f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                    f"<a:Modifier>{CREATOR}</a:Modifier>",
                ]
                if cmand:
                    ea_lines.append("<a:BaseAttribute.Mandatory>1</a:BaseAttribute.Mandatory>")
                ea_lines.extend([
                    "<c:DataItem>",
                    f'<o:DataItem Ref="{di_id}"/>',
                    "</c:DataItem>",
                    "</o:EntityAttribute>",
                ])
                attrs_blocks.append("\n".join(ea_lines))

            ent_lines = [f'<o:Entity Id="{ent_id}">']
            ent_lines.extend(xml_common_meta("CDM_ENT", tcode, tname, tcode, tcomment))
            ent_lines.extend([
                "<c:Identifiers>",
                f'<o:Identifier Id="{ident_id}">',
            ])
            ent_lines.extend(xml_common_meta("CDM_ID", f"{tcode}.pk", f"pk_{tcode}", f"pk_{tcode}"))
            ent_lines.append("<c:Identifier.Attributes>")
            for pka in pk_attr_ids:
                ent_lines.append(f'<o:EntityAttribute Ref="{pka}"/>')
            ent_lines.extend([
                "</c:Identifier.Attributes>",
                "</o:Identifier>",
                "</c:Identifiers>",
                "<c:PrimaryIdentifier>",
                f'<o:Identifier Ref="{ident_id}"/>',
                "</c:PrimaryIdentifier>",
                "<c:Attributes>",
                "\n".join(attrs_blocks),
                "</c:Attributes>",
                "</o:Entity>",
            ])
            entities_xml.append("\n".join(ent_lines))

            # 画布符号 EntitySymbol
            sym_id = ids.next_id()
            symbol_ids[tcode] = sym_id
            rect = compute_node_rect(gcol, grow, len(intrinsic_cols), is_association_cdm=False)
            node_rects[tcode] = rect
            node_symbols_xml.append("\n".join([
                f'<o:EntitySymbol Id="{sym_id}">',
                f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                "<a:IconMode>-1</a:IconMode>",
                f"<a:Rect>{format_rect(rect)}</a:Rect>",
                "<a:AutoAdjustToText>0</a:AutoAdjustToText>",
                f"<a:LineColor>{line_col}</a:LineColor>",
                f"<a:FillColor>{fill_col}</a:FillColor>",
                "<a:ShadowColor>12632256</a:ShadowColor>",
                "<a:FontList>STRN 0 Microsoft YaHei UI,8,N\nDISPNAME 0 Microsoft YaHei UI,9,B\nAttributes 0 Microsoft YaHei UI,8,N\nEntityPrimaryAttribute 0 Microsoft YaHei UI,8,U\nIdentifiers 0 Microsoft YaHei UI,8,N\nLABL 0 Microsoft YaHei UI,8,N</a:FontList>",
                "<a:BrushStyle>6</a:BrushStyle>",
                "<a:GradientFillMode>65</a:GradientFillMode>",
                "<a:GradientEndColor>16777215</a:GradientEndColor>",
                "<a:ManuallyResized>1</a:ManuallyResized>",
                "<c:Object>",
                f'<o:Entity Ref="{ent_id}"/>',
                "</c:Object>",
                "</o:EntitySymbol>",
            ]))
        else:
            # Merise 多对多关联 o:Association
            assoc_id = ids.next_id()
            assoc_ids[tcode] = assoc_id
            assoc_attrs_blocks: List[str] = []

            for col in intrinsic_cols:
                ccode, cname, ctype, clen, cprec, _, cmand, _, _, _, cdef, ccomm = col
                di_id = ids.next_id()
                aa_id = ids.next_id()

                di_lines = [f'<o:DataItem Id="{di_id}">']
                di_lines.extend(xml_common_meta("CDM_DI", f"{tcode}.{ccode}", cname, ccode, ccomm))
                di_lines.append(f"<a:DataType>{escape(ctype)}</a:DataType>")
                if clen is not None:
                    di_lines.append(f"<a:Length>{clen}</a:Length>")
                if cprec is not None:
                    di_lines.append(f"<a:Precision>{cprec}</a:Precision>")
                if cdef is not None:
                    di_lines.append(f"<a:DefaultValue>{escape(cdef)}</a:DefaultValue>")
                di_lines.append("</o:DataItem>")
                data_items_xml.append("\n".join(di_lines))

                aa_lines = [
                    f'<o:AssociationAttribute Id="{aa_id}">',
                    f"<a:ObjectID>{det_guid('CDM_AA', f'{tcode}.{ccode}')}</a:ObjectID>",
                    f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                    f"<a:Creator>{CREATOR}</a:Creator>",
                    f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                    f"<a:Modifier>{CREATOR}</a:Modifier>",
                ]
                if cmand:
                    aa_lines.append("<a:BaseAttribute.Mandatory>1</a:BaseAttribute.Mandatory>")
                aa_lines.extend([
                    "<c:DataItem>",
                    f'<o:DataItem Ref="{di_id}"/>',
                    "</c:DataItem>",
                    "</o:AssociationAttribute>",
                ])
                assoc_attrs_blocks.append("\n".join(aa_lines))

            assoc_lines = [f'<o:Association Id="{assoc_id}">']
            assoc_lines.extend(xml_common_meta("CDM_ASSOC", tcode, tname, tcode, tcomment))
            assoc_lines.extend([
                "<c:Attributes>",
                "\n".join(assoc_attrs_blocks),
                "</c:Attributes>",
                "</o:Association>",
            ])
            associations_xml.append("\n".join(assoc_lines))

            # 画布符号 AssociationSymbol
            sym_id = ids.next_id()
            symbol_ids[tcode] = sym_id
            rect = compute_node_rect(gcol, grow, len(intrinsic_cols), is_association_cdm=True)
            node_rects[tcode] = rect
            node_symbols_xml.append("\n".join([
                f'<o:AssociationSymbol Id="{sym_id}">',
                f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                "<a:IconMode>-1</a:IconMode>",
                f"<a:Rect>{format_rect(rect)}</a:Rect>",
                "<a:AutoAdjustToText>0</a:AutoAdjustToText>",
                f"<a:LineColor>{line_col}</a:LineColor>",
                f"<a:FillColor>{fill_col}</a:FillColor>",
                "<a:ShadowColor>12632256</a:ShadowColor>",
                "<a:FontList>STRN 0 Microsoft YaHei UI,8,N\nDISPNAME 0 Microsoft YaHei UI,9,B\nAttributes 0 Microsoft YaHei UI,8,N\nLABL 0 Microsoft YaHei UI,8,N</a:FontList>",
                "<a:BrushStyle>6</a:BrushStyle>",
                "<a:GradientFillMode>65</a:GradientFillMode>",
                "<a:GradientEndColor>16777215</a:GradientEndColor>",
                "<a:ManuallyResized>1</a:ManuallyResized>",
                "<c:Object>",
                f'<o:Association Ref="{assoc_id}"/>',
                "</c:Object>",
                "</o:AssociationSymbol>",
            ]))

    # 2. 构建 47 条二元联系 (3 × 1:1 + 44 × 1:N) 与 4 条 Merise AssociationLink
    for idx, rel in enumerate(RELATIONSHIPS_METADATA):
        rcode = rel["code"]
        rname = rel["name"]
        pcode = rel["parent"]
        ccode = rel["child"]
        kind = rel["kind"]

        src_rect = node_rects[pcode]
        dst_rect = node_rects[ccode]
        rect_str, pts_str = compute_link_geometry(src_rect, dst_rect, offset_idx=idx)

        if kind in ("1:1", "1:N"):
            rel_id = ids.next_id()
            rsym_id = ids.next_id()
            rlines = [f'<o:Relationship Id="{rel_id}">']
            rlines.extend(xml_common_meta("CDM_REL", rcode, rname, rcode, f"{pcode} -> {ccode} ({rname})"))
            if rel.get("dominant_role"):
                rlines.append(f"<a:DominantRole>{rel['dominant_role']}</a:DominantRole>")
            rlines.extend([
                f"<a:Entity1ToEntity2RoleCardinality>{rel['parent_to_child_card']}</a:Entity1ToEntity2RoleCardinality>",
                f"<a:Entity2ToEntity1RoleCardinality>{rel['child_to_parent_card']}</a:Entity2ToEntity1RoleCardinality>",
                "<c:Object1>",
                f'<o:Entity Ref="{entity_ids[pcode]}"/>',
                "</c:Object1>",
                "<c:Object2>",
                f'<o:Entity Ref="{entity_ids[ccode]}"/>',
                "</c:Object2>",
                "</o:Relationship>",
            ])
            relationships_xml.append("\n".join(rlines))

            link_symbols_xml.append("\n".join([
                f'<o:RelationshipSymbol Id="{rsym_id}">',
                f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                f"<a:Rect>{rect_str}</a:Rect>",
                f"<a:ListOfPoints>{pts_str}</a:ListOfPoints>",
                "<a:CornerStyle>1</a:CornerStyle>",
                "<a:ArrowStyle>4627</a:ArrowStyle>",
                "<a:LineColor>4737096</a:LineColor>",
                "<a:ShadowColor>12632256</a:ShadowColor>",
                "<a:FontList>DISPNAME 0 Microsoft YaHei UI,8,N\nNAMA 0 Microsoft YaHei UI,8,N</a:FontList>",
                "<c:SourceSymbol>",
                f'<o:EntitySymbol Ref="{symbol_ids[pcode]}"/>',
                "</c:SourceSymbol>",
                "<c:DestinationSymbol>",
                f'<o:EntitySymbol Ref="{symbol_ids[ccode]}"/>',
                "</c:DestinationSymbol>",
                "<c:Object>",
                f'<o:Relationship Ref="{rel_id}"/>',
                "</c:Object>",
                "</o:RelationshipSymbol>",
            ]))
        else:
            # Merise AssociationLink: Object1 = Entity, Object2 = Association
            al_id = ids.next_id()
            alsym_id = ids.next_id()
            al_lines = [
                f'<o:AssociationLink Id="{al_id}">',
                f"<a:ObjectID>{det_guid('CDM_AL', rcode)}</a:ObjectID>",
                f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                f"<a:Creator>{CREATOR}</a:Creator>",
                f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                f"<a:Modifier>{CREATOR}</a:Modifier>",
                f"<a:Role>{escape(rname)}</a:Role>",
                f"<a:RoleCardinality>{rel['assoc_card']}</a:RoleCardinality>",
                "<c:Object1>",
                f'<o:Association Ref="{assoc_ids[ccode]}"/>',
                "</c:Object1>",
                "<c:Object2>",
                f'<o:Entity Ref="{entity_ids[pcode]}"/>',
                "</c:Object2>",
                "</o:AssociationLink>",
            ]
            assoc_links_xml.append("\n".join(al_lines))

            link_symbols_xml.append("\n".join([
                f'<o:AssociationLinkSymbol Id="{alsym_id}">',
                f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                f"<a:Rect>{rect_str}</a:Rect>",
                f"<a:ListOfPoints>{pts_str}</a:ListOfPoints>",
                "<a:CornerStyle>1</a:CornerStyle>",
                "<a:ArrowStyle>0</a:ArrowStyle>",
                "<a:LineColor>11184640</a:LineColor>",
                "<a:ShadowColor>12632256</a:ShadowColor>",
                "<a:FontList>SOURCE 0 Microsoft YaHei UI,8,N</a:FontList>",
                "<c:SourceSymbol>",
                f'<o:EntitySymbol Ref="{symbol_ids[pcode]}"/>',
                "</c:SourceSymbol>",
                "<c:DestinationSymbol>",
                f'<o:AssociationSymbol Ref="{symbol_ids[ccode]}"/>',
                "</c:DestinationSymbol>",
                "<c:Object>",
                f'<o:AssociationLink Ref="{al_id}"/>',
                "</c:Object>",
                "</o:AssociationLinkSymbol>",
            ]))

    all_symbols_count = len(node_symbols_xml) + len(link_symbols_xml)
    model_guid = det_guid("CDM_MODEL", "IEEE_Class_Affairs_Platform")

    xml_doc = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<?PowerDesigner AppLocale="UTF16" ID="{{{model_guid}}}" Label="" LastModificationDate="{TIMESTAMP}" Name="IEEE荣誉班班级事务与活动管理平台_概念数据模型" Objects="{ids.total}" Symbols="{all_symbols_count}" Target="Conceptual Data Model" Type="{{1E597170-9350-11D1-AB3C-0020AF71E433}}" signature="CDM_DATA_MODEL_XML" version="{PD_VERSION}"?>',
        "<!-- do not edit this file -->",
        "",
        '<Model xmlns:a="attribute" xmlns:c="collection" xmlns:o="object">',
        f'<o:RootObject Id="{root_id}">',
        "<c:Children>",
        f'<o:Model Id="{model_id}">',
        f"<a:ObjectID>{model_guid}</a:ObjectID>",
        "<a:Name>IEEE荣誉班班级事务与活动管理平台_概念数据模型</a:Name>",
        "<a:Code>IEEE_Class_Affairs_CDM</a:Code>",
        f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
        f"<a:Creator>{CREATOR}</a:Creator>",
        f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
        f"<a:Modifier>{CREATOR}</a:Modifier>",
        "<a:Comment>深圳大学·人工智能（IEEE荣誉班）班级事务与活动管理平台概念数据模型（v12.0）：包含24个业务实体（含CDC变更审计哈希链、活动候补与导师约谈）、2个带属性Merise多对多关联、3条1:1联系与44条1:N联系。</a:Comment>",
        f"<a:PackageOptionsText></a:PackageOptionsText>",
        f"<a:ModelOptionsText>{escape(CDM_MODEL_OPTIONS)}</a:ModelOptionsText>",
        "<c:ConceptualDiagrams>",
        f'<o:ConceptualDiagram Id="{diagram_id}">',
        *xml_common_meta("CDM_DIAG", "main", "IEEE荣誉班班级事务全景概念模型图", "IEEE_Class_Affairs_CDM_Diagram"),
        "<a:DisplayPreferences></a:DisplayPreferences>",
        "<a:PaperSize>(16535, 11693)</a:PaperSize>",
        "<a:PageMargins>((315,354), (433,354))</a:PageMargins>",
        "<a:PageOrientation>2</a:PageOrientation>",
        "<a:PaperSource>15</a:PaperSource>",
        "<c:Symbols>",
        *node_symbols_xml,
        *link_symbols_xml,
        "</c:Symbols>",
        "</o:ConceptualDiagram>",
        "</c:ConceptualDiagrams>",
        "<c:DefaultDiagram>",
        f'<o:ConceptualDiagram Ref="{diagram_id}"/>',
        "</c:DefaultDiagram>",
        "<c:Entities>",
        *entities_xml,
        "</c:Entities>",
        "<c:DataItems>",
        *data_items_xml,
        "</c:DataItems>",
        "<c:Relationships>",
        *relationships_xml,
        "</c:Relationships>",
        "<c:Associations>",
        *associations_xml,
        "</c:Associations>",
        "<c:AssociationsLinks>",
        *assoc_links_xml,
        "</c:AssociationsLinks>",
        "</o:Model>",
        "</c:Children>",
        "</o:RootObject>",
        "</Model>",
        "",
    ])

    out_path = BASE_DIR / "IEEE_Class_Affairs_Platform.cdm"
    out_path.write_text(xml_doc, encoding="utf-8")
    return {
        "path": str(out_path),
        "entities": len(entities_xml),
        "associations": len(associations_xml),
        "relationships": len(relationships_xml),
        "association_links": len(assoc_links_xml),
        "data_items": len(data_items_xml),
        "symbols": all_symbols_count,
    }


# ============================================================================
# 7. LDM 生成器（Logical Data Model — 26 个逻辑实体 + 51 条外键关系）
# ============================================================================
LDM_MODEL_OPTIONS = """[ModelOptions]

[ModelOptions\\Logical options]
CaseSensitivity=No
DisplayName=Yes
EnableTrans=No
UseTerm=No
EnableRequirements=No
Notation=0
RlshUnique=Yes
DefaultDttp=
DomnCopyDttp=Yes
DomnCopyChck=No
DomnCopyRule=No
DomnCopyExat=No
DomnCopyMand=No
DttpFullName=Yes
RlshMigrateDomain=Yes
RlshMigrateCheck=Yes
RlshMigrateRule=Yes
RlshMigrateExtd=Yes
FKNameTemplate=%.3:PARENT%_%ATTRIBUTE%
FKNameTemplateUsage=No
"""


def generate_ldm() -> Dict[str, Any]:
    ids = IdAllocator()
    root_id = ids.next_id()       # o1
    model_id = ids.next_id()      # o2
    diagram_id = ids.next_id()    # o3

    entity_ids: Dict[str, str] = {}
    pk_ident_ids: Dict[str, str] = {}
    attr_ids: Dict[Tuple[str, str], str] = {}
    symbol_ids: Dict[str, str] = {}
    node_rects: Dict[str, Tuple[int, int, int, int]] = {}

    entities_xml: List[str] = []
    relationships_xml: List[str] = []
    node_symbols_xml: List[str] = []
    link_symbols_xml: List[str] = []

    # 1. 构建全部 26 个逻辑实体（含迁移外键属性与复合主键实体）
    for tbl in TABLES_METADATA:
        tcode = tbl["code"]
        tname = tbl["name"]
        tcomment = tbl["comment"]
        zone = tbl["zone"]
        gcol, grow = tbl["grid"]
        fill_col, line_col, _ = ZONE_PALETTE[zone]

        ent_id = ids.next_id()
        entity_ids[tcode] = ent_id
        pk_id = ids.next_id()
        pk_ident_ids[tcode] = pk_id

        pk_attr_refs: List[str] = []
        attrs_blocks: List[str] = []

        for col in tbl["columns"]:
            ccode, cname, ltype, clen, cprec, _, cmand, is_pk, _, _, cdef, ccomm = col
            ea_id = ids.next_id()
            attr_ids[(tcode, ccode)] = ea_id
            if is_pk:
                pk_attr_refs.append(ea_id)

            ea_lines = [f'<o:EntityAttribute Id="{ea_id}">']
            ea_lines.extend(xml_common_meta("LDM_EA", f"{tcode}.{ccode}", cname, ccode, ccomm))
            ea_lines.append(f"<a:DataType>{escape(ltype)}</a:DataType>")
            if clen is not None:
                ea_lines.append(f"<a:Length>{clen}</a:Length>")
            if cprec is not None:
                ea_lines.append(f"<a:Precision>{cprec}</a:Precision>")
            if cdef is not None:
                ea_lines.append(f"<a:DefaultValue>{escape(cdef)}</a:DefaultValue>")
            if cmand:
                ea_lines.append("<a:LogicalAttribute.Mandatory>1</a:LogicalAttribute.Mandatory>")
            ea_lines.append("</o:EntityAttribute>")
            attrs_blocks.append("\n".join(ea_lines))

        # 主标识符与候选唯一标识符
        ident_blocks: List[str] = []
        pk_lines = [f'<o:Identifier Id="{pk_id}">']
        pk_lines.extend(xml_common_meta("LDM_PK", f"{tcode}.pk", f"pk_{tcode}", f"pk_{tcode}"))
        pk_lines.append("<c:Identifier.Attributes>")
        for ref in pk_attr_refs:
            pk_lines.append(f'<o:EntityAttribute Ref="{ref}"/>')
        pk_lines.extend(["</c:Identifier.Attributes>", "</o:Identifier>"])
        ident_blocks.append("\n".join(pk_lines))

        for uk_code, uk_name, uk_cols in tbl["unique_keys"]:
            uk_id = ids.next_id()
            uk_lines = [f'<o:Identifier Id="{uk_id}">']
            uk_lines.extend(xml_common_meta("LDM_UK", f"{tcode}.{uk_code}", uk_name, uk_code))
            uk_lines.append("<c:Identifier.Attributes>")
            for uk_col in uk_cols:
                uk_lines.append(f'<o:EntityAttribute Ref="{attr_ids[(tcode, uk_col)]}"/>')
            uk_lines.extend(["</c:Identifier.Attributes>", "</o:Identifier>"])
            ident_blocks.append("\n".join(uk_lines))

        ent_lines = [f'<o:Entity Id="{ent_id}">']
        ent_lines.extend(xml_common_meta("LDM_ENT", tcode, tname, tcode, tcomment))
        ent_lines.extend([
            "<c:Identifiers>",
            "\n".join(ident_blocks),
            "</c:Identifiers>",
            "<c:PrimaryIdentifier>",
            f'<o:Identifier Ref="{pk_id}"/>',
            "</c:PrimaryIdentifier>",
            "<c:Attributes>",
            "\n".join(attrs_blocks),
            "</c:Attributes>",
            "</o:Entity>",
        ])
        entities_xml.append("\n".join(ent_lines))

        # 逻辑画布符号 EntitySymbol
        sym_id = ids.next_id()
        symbol_ids[tcode] = sym_id
        rect = compute_node_rect(gcol, grow, len(tbl["columns"]), is_association_cdm=False)
        node_rects[tcode] = rect
        node_symbols_xml.append("\n".join([
            f'<o:EntitySymbol Id="{sym_id}">',
            f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
            f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
            "<a:IconMode>-1</a:IconMode>",
            f"<a:Rect>{format_rect(rect)}</a:Rect>",
            "<a:AutoAdjustToText>0</a:AutoAdjustToText>",
            f"<a:LineColor>{line_col}</a:LineColor>",
            f"<a:FillColor>{fill_col}</a:FillColor>",
            "<a:ShadowColor>12632256</a:ShadowColor>",
            "<a:FontList>STRN 0 Microsoft YaHei UI,8,N\nDISPNAME 0 Microsoft YaHei UI,9,B\nAttributes 0 Microsoft YaHei UI,8,N\nEntityPrimaryAttribute 0 Microsoft YaHei UI,8,U\nEntityForeignAttribute 0 Microsoft YaHei UI,8,N\nIdentifiers 0 Microsoft YaHei UI,8,N\nLABL 0 Microsoft YaHei UI,8,N</a:FontList>",
            "<a:BrushStyle>6</a:BrushStyle>",
            "<a:GradientFillMode>65</a:GradientFillMode>",
            "<a:GradientEndColor>16777215</a:GradientEndColor>",
            "<a:ManuallyResized>1</a:ManuallyResized>",
            "<c:Object>",
            f'<o:Entity Ref="{ent_id}"/>',
            "</c:Object>",
            "</o:EntitySymbol>",
        ]))

    # 2. 构建全部 51 条逻辑联系（含 RelationshipJoin 精确外键属性映射）
    for idx, rel in enumerate(RELATIONSHIPS_METADATA):
        rcode = rel["code"]
        rname = rel["name"]
        pcode = rel["parent"]
        ccode = rel["child"]
        pcol = rel["parent_col"]
        ccol = rel["child_col"]

        rel_id = ids.next_id()
        join_id = ids.next_id()
        rsym_id = ids.next_id()

        rlines = [f'<o:Relationship Id="{rel_id}">']
        rlines.extend(xml_common_meta("LDM_REL", rcode, rname, rcode, f"{pcode}.{pcol} -> {ccode}.{ccol}"))
        if rel.get("dependent"):
            rlines.append("<a:Dependent>1</a:Dependent>")
        rlines.extend([
            f"<a:Entity1ToEntity2RoleCardinality>{rel['parent_to_child_card']}</a:Entity1ToEntity2RoleCardinality>",
            f"<a:Entity2ToEntity1RoleCardinality>{rel['child_to_parent_card']}</a:Entity2ToEntity1RoleCardinality>",
            "<c:Object1>",
            f'<o:Entity Ref="{entity_ids[pcode]}"/>',
            "</c:Object1>",
            "<c:Object2>",
            f'<o:Entity Ref="{entity_ids[ccode]}"/>',
            "</c:Object2>",
            "<c:Joins>",
            f'<o:RelationshipJoin Id="{join_id}">',
            f"<a:ObjectID>{det_guid('LDM_RJOIN', rcode)}</a:ObjectID>",
            f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
            f"<a:Creator>{CREATOR}</a:Creator>",
            f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
            f"<a:Modifier>{CREATOR}</a:Modifier>",
            "<c:Object1>",
            f'<o:EntityAttribute Ref="{attr_ids[(pcode, pcol)]}"/>',
            "</c:Object1>",
            "<c:Object2>",
            f'<o:EntityAttribute Ref="{attr_ids[(ccode, ccol)]}"/>',
            "</c:Object2>",
            "</o:RelationshipJoin>",
            "</c:Joins>",
            "<c:ParentIdentifier>",
            f'<o:Identifier Ref="{pk_ident_ids[pcode]}"/>',
            "</c:ParentIdentifier>",
            "</o:Relationship>",
        ])
        relationships_xml.append("\n".join(rlines))

        src_rect = node_rects[pcode]
        dst_rect = node_rects[ccode]
        rect_str, pts_str = compute_link_geometry(src_rect, dst_rect, offset_idx=idx)
        link_symbols_xml.append("\n".join([
            f'<o:RelationshipSymbol Id="{rsym_id}">',
            f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
            f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
            f"<a:Rect>{rect_str}</a:Rect>",
            f"<a:ListOfPoints>{pts_str}</a:ListOfPoints>",
            "<a:CornerStyle>1</a:CornerStyle>",
            "<a:ArrowStyle>4882</a:ArrowStyle>",
            "<a:LineColor>4737096</a:LineColor>",
            "<a:ShadowColor>12632256</a:ShadowColor>",
            "<a:FontList>DISPNAME 0 Microsoft YaHei UI,8,N\nNAMA 0 Microsoft YaHei UI,8,N</a:FontList>",
            "<c:SourceSymbol>",
            f'<o:EntitySymbol Ref="{symbol_ids[pcode]}"/>',
            "</c:SourceSymbol>",
            "<c:DestinationSymbol>",
            f'<o:EntitySymbol Ref="{symbol_ids[ccode]}"/>',
            "</c:DestinationSymbol>",
            "<c:Object>",
            f'<o:Relationship Ref="{rel_id}"/>',
            "</c:Object>",
            "</o:RelationshipSymbol>",
        ]))

    all_symbols_count = len(node_symbols_xml) + len(link_symbols_xml)
    model_guid = det_guid("LDM_MODEL", "IEEE_Class_Affairs_Platform")

    xml_doc = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<?PowerDesigner AppLocale="UTF16" ID="{{{model_guid}}}" Label="" LastModificationDate="{TIMESTAMP}" Name="IEEE荣誉班班级事务与活动管理平台_逻辑数据模型" Objects="{ids.total}" Symbols="{all_symbols_count}" Target="Logical Data Model" Type="{{5F45F978-C4F3-4E35-A3FC-AF3318663A0F}}" signature="LDM_DATA_MODEL_XML" version="{PD_VERSION}"?>',
        "<!-- do not edit this file -->",
        "",
        '<Model xmlns:a="attribute" xmlns:c="collection" xmlns:o="object">',
        f'<o:RootObject Id="{root_id}">',
        "<c:Children>",
        f'<o:Model Id="{model_id}">',
        f"<a:ObjectID>{model_guid}</a:ObjectID>",
        "<a:Name>IEEE荣誉班班级事务与活动管理平台_逻辑数据模型</a:Name>",
        "<a:Code>IEEE_Class_Affairs_LDM</a:Code>",
        f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
        f"<a:Creator>{CREATOR}</a:Creator>",
        f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
        f"<a:Modifier>{CREATOR}</a:Modifier>",
        "<a:Comment>由概念模型（CDM）转换生成的3NF/BCNF逻辑数据模型（v12.0）：包含26个逻辑实体（含fee_payment、notice_read两个复合主键关联实体及sys_audit_change_log、activity_waitlist、mentor_consultation）与51条逻辑联系。</a:Comment>",
        "<a:PackageOptionsText></a:PackageOptionsText>",
        f"<a:ModelOptionsText>{escape(LDM_MODEL_OPTIONS)}</a:ModelOptionsText>",
        "<c:LogicalDiagrams>",
        f'<o:LogicalDiagram Id="{diagram_id}">',
        *xml_common_meta("LDM_DIAG", "main", "IEEE荣誉班班级事务全景逻辑模型图", "IEEE_Class_Affairs_LDM_Diagram"),
        "<a:DisplayPreferences></a:DisplayPreferences>",
        "<a:PaperSize>(16535, 11693)</a:PaperSize>",
        "<a:PageMargins>((315,354), (433,354))</a:PageMargins>",
        "<a:PageOrientation>2</a:PageOrientation>",
        "<a:PaperSource>15</a:PaperSource>",
        "<c:Symbols>",
        *node_symbols_xml,
        *link_symbols_xml,
        "</c:Symbols>",
        "</o:LogicalDiagram>",
        "</c:LogicalDiagrams>",
        "<c:DefaultDiagram>",
        f'<o:LogicalDiagram Ref="{diagram_id}"/>',
        "</c:DefaultDiagram>",
        "<c:Entities>",
        *entities_xml,
        "</c:Entities>",
        "<c:Relationships>",
        *relationships_xml,
        "</c:Relationships>",
        "</o:Model>",
        "</c:Children>",
        "</o:RootObject>",
        "</Model>",
        "",
    ])

    out_path = BASE_DIR / "IEEE_Class_Affairs_Platform.ldm"
    out_path.write_text(xml_doc, encoding="utf-8")
    return {
        "path": str(out_path),
        "entities": len(entities_xml),
        "relationships": len(relationships_xml),
        "symbols": all_symbols_count,
    }


# ============================================================================
# 8. PDM 生成器（Physical Data Model — MySQL 5.0 Target, 26 表 + 32 索引 + 5 视图）
# ============================================================================
PDM_MODEL_OPTIONS = """[ModelOptions]

[ModelOptions\\Physical Objects]
CaseSensitivity=No
DisplayName=Yes
EnableTrans=No
UseTerm=No
EnableRequirements=No
DefaultDttp=
IgnoreOwner=No
RebuildTrigger=Yes
RefrUnique=Yes
RefrAutoMigrate=Yes
RefrMigrateName=Yes
RefrMigrateDomain=Yes
RefrMigrateCheck=Yes
RefrMigrateRule=Yes
RefrMigrateExtd=No
RefrAllowDefaultLink=No
RefrValidateDefaultLink=Yes
FKNameTemplate=fk_%.12:CHILD%_%.12:PARENT%
FKNameTemplateUsage=No
"""

DELETE_CONSTRAINT_MAP = {
    "RESTRICT": 1,
    "CASCADE": 2,
    "SET NULL": 3,
}


def generate_pdm() -> Dict[str, Any]:
    ids = IdAllocator()
    root_id = ids.next_id()       # o1
    model_id = ids.next_id()      # o2
    dbms_sc_id = ids.next_id()    # o3
    diagram_id = ids.next_id()    # o4
    target_mdl_id = ids.next_id() # o5

    table_ids: Dict[str, str] = {}
    pk_key_ids: Dict[str, str] = {}
    col_ids: Dict[Tuple[str, str], str] = {}
    symbol_ids: Dict[str, str] = {}
    node_rects: Dict[str, Tuple[int, int, int, int]] = {}

    # 预先按表整理 27 个复合索引 + 5 个 FULLTEXT 索引（共 32 个索引）
    indexes_by_table: Dict[str, List[Dict[str, Any]]] = {}
    for idx_spec in COMPOSITE_INDEXES_METADATA:
        indexes_by_table.setdefault(idx_spec["table"], []).append(idx_spec)

    tables_xml: List[str] = []
    references_xml: List[str] = []
    views_xml: List[str] = []
    node_symbols_xml: List[str] = []
    link_symbols_xml: List[str] = []

    total_indexes_created = 0

    # 1. 构建 26 张物理表 o:Table（含 o:Column, o:Key, o:TableIndex）
    for tbl in TABLES_METADATA:
        tcode = tbl["code"]
        tname = tbl["name"]
        tcomment = tbl["comment"]
        zone = tbl["zone"]
        gcol, grow = tbl["grid"]
        fill_col, line_col, _ = ZONE_PALETTE[zone]

        tbl_id = ids.next_id()
        table_ids[tcode] = tbl_id
        pk_id = ids.next_id()
        pk_key_ids[tcode] = pk_id

        pk_col_refs: List[str] = []
        cols_blocks: List[str] = []

        for col in tbl["columns"]:
            ccode, cname, _, clen, cprec, mytype, cmand, is_pk, _, is_ident, cdef, ccomm = col
            cid = ids.next_id()
            col_ids[(tcode, ccode)] = cid
            if is_pk:
                pk_col_refs.append(cid)

            clines = [f'<o:Column Id="{cid}">']
            clines.extend(xml_common_meta("PDM_COL", f"{tcode}.{ccode}", cname, ccode, ccomm))
            clines.append(f"<a:DataType>{escape(mytype)}</a:DataType>")
            if clen is not None and not mytype.startswith("enum("):
                clines.append(f"<a:Length>{clen}</a:Length>")
            if cprec is not None:
                clines.append(f"<a:Precision>{cprec}</a:Precision>")
            if cdef is not None:
                clines.append(f"<a:DefaultValue>{escape(cdef)}</a:DefaultValue>")
            if is_ident:
                clines.append("<a:Identity>1</a:Identity>")
            if cmand:
                clines.append("<a:Column.Mandatory>1</a:Column.Mandatory>")
            clines.append("</o:Column>")
            cols_blocks.append("\n".join(clines))

        # 主键与候选唯一键 o:Key
        keys_blocks: List[str] = []
        pk_lines = [f'<o:Key Id="{pk_id}">']
        pk_lines.extend(xml_common_meta("PDM_PK", f"{tcode}.pk", f"pk_{tcode}", f"pk_{tcode}"))
        pk_lines.append("<c:Key.Columns>")
        for ref in pk_col_refs:
            pk_lines.append(f'<o:Column Ref="{ref}"/>')
        pk_lines.extend(["</c:Key.Columns>", "</o:Key>"])
        keys_blocks.append("\n".join(pk_lines))

        for uk_code, uk_name, uk_cols in tbl["unique_keys"]:
            uk_id = ids.next_id()
            uk_lines = [f'<o:Key Id="{uk_id}">']
            uk_lines.extend(xml_common_meta("PDM_UK", f"{tcode}.{uk_code}", uk_name, uk_code))
            uk_lines.append("<c:Key.Columns>")
            for uk_col in uk_cols:
                uk_lines.append(f'<o:Column Ref="{col_ids[(tcode, uk_col)]}"/>')
            uk_lines.extend(["</c:Key.Columns>", "</o:Key>"])
            keys_blocks.append("\n".join(uk_lines))

        # 非主外键单列自动索引的业务复合索引 o:TableIndex
        idx_blocks: List[str] = []
        for idx_spec in indexes_by_table.get(tcode, []):
            idx_id = ids.next_id()
            total_indexes_created += 1
            idx_col_blocks: List[str] = []
            for ic_name, is_asc in idx_spec["columns"]:
                ic_id = ids.next_id()
                idx_code_val = idx_spec["code"]
                ic_lines = [
                    f'<o:IndexColumn Id="{ic_id}">',
                    f"<a:ObjectID>{det_guid('PDM_IDXCOL', f'{idx_code_val}.{ic_name}')}</a:ObjectID>",
                    f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
                    f"<a:Creator>{CREATOR}</a:Creator>",
                    f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
                    f"<a:Modifier>{CREATOR}</a:Modifier>",
                ]
                if not is_asc:
                    ic_lines.append("<a:Ascending>0</a:Ascending>")
                ic_lines.extend([
                    "<c:Column>",
                    f'<o:Column Ref="{col_ids[(tcode, ic_name)]}"/>',
                    "</c:Column>",
                    "</o:IndexColumn>",
                ])
                idx_col_blocks.append("\n".join(ic_lines))

            ilines = [f'<o:TableIndex Id="{idx_id}">']
            ilines.extend(
                xml_common_meta(
                    "PDM_IDX",
                    idx_spec["code"],
                    idx_spec["name"],
                    idx_spec["code"],
                    idx_spec["comment"],
                )
            )
            if idx_spec.get("index_type"):
                ilines.append(f"<a:Type>{escape(idx_spec['index_type'])}</a:Type>")
                if idx_spec["index_type"] == "FULLTEXT":
                    ilines.append("<a:PhysicalOptions>WITH PARSER ngram</a:PhysicalOptions>")
            ilines.extend([
                "<c:IndexColumns>",
                "\n".join(idx_col_blocks),
                "</c:IndexColumns>",
                "</o:TableIndex>",
            ])
            idx_blocks.append("\n".join(ilines))

        tlines = [f'<o:Table Id="{tbl_id}">']
        tlines.extend(xml_common_meta("PDM_TBL", tcode, tname, tcode, tcomment))
        tlines.append("<a:PhysicalOptions>ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci</a:PhysicalOptions>")
        tlines.extend([
            "<c:Columns>",
            "\n".join(cols_blocks),
            "</c:Columns>",
            "<c:Keys>",
            "\n".join(keys_blocks),
            "</c:Keys>",
        ])
        if idx_blocks:
            tlines.extend([
                "<c:Indexes>",
                "\n".join(idx_blocks),
                "</c:Indexes>",
            ])
        tlines.extend([
            "<c:PrimaryKey>",
            f'<o:Key Ref="{pk_id}"/>',
            "</c:PrimaryKey>",
            "</o:Table>",
        ])
        tables_xml.append("\n".join(tlines))

        # 物理画布符号 TableSymbol
        sym_id = ids.next_id()
        symbol_ids[tcode] = sym_id
        rect = compute_node_rect(gcol, grow, len(tbl["columns"]), is_association_cdm=False)
        node_rects[tcode] = rect
        node_symbols_xml.append("\n".join([
            f'<o:TableSymbol Id="{sym_id}">',
            f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
            f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
            "<a:IconMode>-1</a:IconMode>",
            f"<a:Rect>{format_rect(rect)}</a:Rect>",
            "<a:AutoAdjustToText>0</a:AutoAdjustToText>",
            f"<a:LineColor>{line_col}</a:LineColor>",
            f"<a:FillColor>{fill_col}</a:FillColor>",
            "<a:ShadowColor>12632256</a:ShadowColor>",
            "<a:FontList>STRN 0 Microsoft YaHei UI,8,N\nDISPNAME 0 Microsoft YaHei UI,9,B\nColumns 0 Microsoft YaHei UI,8,N\nTablePkColumns 0 Microsoft YaHei UI,8,U\nTableFkColumns 0 Microsoft YaHei UI,8,N\nKeys 0 Microsoft YaHei UI,8,N\nIndexes 0 Microsoft YaHei UI,8,N\nTriggers 0 Microsoft YaHei UI,8,N\nLABL 0 Microsoft YaHei UI,8,N</a:FontList>",
            "<a:BrushStyle>6</a:BrushStyle>",
            "<a:GradientFillMode>65</a:GradientFillMode>",
            "<a:GradientEndColor>16777215</a:GradientEndColor>",
            "<a:ManuallyResized>1</a:ManuallyResized>",
            "<c:Object>",
            f'<o:Table Ref="{tbl_id}"/>',
            "</c:Object>",
            "</o:TableSymbol>",
        ]))

    # 2. 构建 5 个显式列名的视图 o:View 及画布符号 o:ViewSymbol
    v_fill_col, v_line_col, _ = ZONE_PALETTE[6]
    for vw in VIEWS_METADATA:
        vcode = vw["code"]
        vname = vw["name"]
        vcomment = vw["comment"]
        gcol, grow = vw["grid"]

        vw_id = ids.next_id()
        vcol_blocks: List[str] = []
        for ccode, cname, ctype in vw["columns"]:
            vc_id = ids.next_id()
            vclines = [f'<o:ViewColumn Id="{vc_id}">']
            vclines.extend(xml_common_meta("PDM_VWCOL", f"{vcode}.{ccode}", cname, ccode))
            vclines.append(f"<a:DataType>{escape(ctype)}</a:DataType>")
            vclines.append("</o:ViewColumn>")
            vcol_blocks.append("\n".join(vclines))

        vtbl_refs = [f'<o:Table Ref="{table_ids[tn]}"/>' for tn in vw["tables"]]

        vlines = [f'<o:View Id="{vw_id}">']
        vlines.extend(xml_common_meta("PDM_VIEW", vcode, vname, vcode, vcomment))
        vlines.extend([
            "<a:View.SQLQuery>" + escape(vw["sql"]) + "</a:View.SQLQuery>",
            "<a:TaggedSQLQuery>" + escape(vw["sql"]) + "</a:TaggedSQLQuery>",
            "<c:Columns>",
            "\n".join(vcol_blocks),
            "</c:Columns>",
            "<c:View.Tables>",
            *vtbl_refs,
            "</c:View.Tables>",
            "</o:View>",
        ])
        views_xml.append("\n".join(vlines))

        vsym_id = ids.next_id()
        symbol_ids[vcode] = vsym_id
        vrect = compute_node_rect(gcol, grow, len(vw["columns"]), is_association_cdm=False)
        node_rects[vcode] = vrect
        node_symbols_xml.append("\n".join([
            f'<o:ViewSymbol Id="{vsym_id}">',
            f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
            f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
            "<a:IconMode>-1</a:IconMode>",
            f"<a:Rect>{format_rect(vrect)}</a:Rect>",
            "<a:AutoAdjustToText>0</a:AutoAdjustToText>",
            f"<a:LineColor>{v_line_col}</a:LineColor>",
            f"<a:FillColor>{v_fill_col}</a:FillColor>",
            "<a:ShadowColor>12632256</a:ShadowColor>",
            "<a:FontList>STRN 0 Microsoft YaHei UI,8,N\nDISPNAME 0 Microsoft YaHei UI,9,B\nColumns 0 Microsoft YaHei UI,8,N\nLABL 0 Microsoft YaHei UI,8,N</a:FontList>",
            "<a:BrushStyle>6</a:BrushStyle>",
            "<a:GradientFillMode>65</a:GradientFillMode>",
            "<a:GradientEndColor>16777215</a:GradientEndColor>",
            "<a:ManuallyResized>1</a:ManuallyResized>",
            "<c:Object>",
            f'<o:View Ref="{vw_id}"/>',
            "</c:Object>",
            "</o:ViewSymbol>",
        ]))

    # 3. 构建 51 条外键引用 o:Reference 及画布符号 o:ReferenceSymbol
    for idx, rel in enumerate(RELATIONSHIPS_METADATA):
        rcode = rel["code"]
        rname = rel["name"]
        pcode = rel["parent"]
        ccode = rel["child"]
        pcol = rel["parent_col"]
        ccol = rel["child_col"]
        del_rule = DELETE_CONSTRAINT_MAP.get(rel["on_delete"], 1)
        upd_rule = DELETE_CONSTRAINT_MAP.get(rel.get("on_update", "CASCADE"), 2)

        ref_id = ids.next_id()
        rjoin_id = ids.next_id()
        rsym_id = ids.next_id()

        ref_lines = [f'<o:Reference Id="{ref_id}">']
        ref_lines.extend(xml_common_meta("PDM_REF", rcode, rname, rcode, f"{ccode}.{ccol} -> {pcode}.{pcol}"))
        ref_lines.extend([
            f"<a:Cardinality>{rel['parent_to_child_card']}</a:Cardinality>",
            f"<a:ForeignKeyConstraintName>{escape(rcode)}</a:ForeignKeyConstraintName>",
            f"<a:UpdateConstraint>{upd_rule}</a:UpdateConstraint>",
            f"<a:DeleteConstraint>{del_rule}</a:DeleteConstraint>",
            "<c:ParentTable>",
            f'<o:Table Ref="{table_ids[pcode]}"/>',
            "</c:ParentTable>",
            "<c:ChildTable>",
            f'<o:Table Ref="{table_ids[ccode]}"/>',
            "</c:ChildTable>",
            "<c:ParentKey>",
            f'<o:Key Ref="{pk_key_ids[pcode]}"/>',
            "</c:ParentKey>",
            "<c:Joins>",
            f'<o:ReferenceJoin Id="{rjoin_id}">',
            f"<a:ObjectID>{det_guid('PDM_RJOIN', rcode)}</a:ObjectID>",
            f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
            f"<a:Creator>{CREATOR}</a:Creator>",
            f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
            f"<a:Modifier>{CREATOR}</a:Modifier>",
            "<c:Object1>",
            f'<o:Column Ref="{col_ids[(pcode, pcol)]}"/>',
            "</c:Object1>",
            "<c:Object2>",
            f'<o:Column Ref="{col_ids[(ccode, ccol)]}"/>',
            "</c:Object2>",
            "</o:ReferenceJoin>",
            "</c:Joins>",
            "</o:Reference>",
        ])
        references_xml.append("\n".join(ref_lines))

        # PDM 中 ReferenceSymbol 从子表 (SourceSymbol) 指向父表 (DestinationSymbol)
        src_rect = node_rects[ccode]
        dst_rect = node_rects[pcode]
        rect_str, pts_str = compute_link_geometry(src_rect, dst_rect, offset_idx=idx)
        link_symbols_xml.append("\n".join([
            f'<o:ReferenceSymbol Id="{rsym_id}">',
            f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
            f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
            f"<a:Rect>{rect_str}</a:Rect>",
            f"<a:ListOfPoints>{pts_str}</a:ListOfPoints>",
            "<a:CornerStyle>1</a:CornerStyle>",
            "<a:ArrowStyle>1</a:ArrowStyle>",
            "<a:LineColor>4737096</a:LineColor>",
            "<a:ShadowColor>12632256</a:ShadowColor>",
            "<a:FontList>DISPNAME 0 Microsoft YaHei UI,8,N\nCARD 0 Microsoft YaHei UI,8,N</a:FontList>",
            "<c:SourceSymbol>",
            f'<o:TableSymbol Ref="{symbol_ids[ccode]}"/>',
            "</c:SourceSymbol>",
            "<c:DestinationSymbol>",
            f'<o:TableSymbol Ref="{symbol_ids[pcode]}"/>',
            "</c:DestinationSymbol>",
            "<c:Object>",
            f'<o:Reference Ref="{ref_id}"/>',
            "</c:Object>",
            "</o:ReferenceSymbol>",
        ]))

    all_symbols_count = len(node_symbols_xml) + len(link_symbols_xml)
    model_guid = det_guid("PDM_MODEL", "IEEE_Class_Affairs_Platform")

    xml_doc = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<?PowerDesigner AppLocale="UTF16" ID="{{{model_guid}}}" Label="" LastModificationDate="{TIMESTAMP}" Name="IEEE荣誉班班级事务与活动管理平台_物理数据模型" Objects="{ids.total}" Symbols="{all_symbols_count}" Target="MySQL 5.0" TargetModels="1" Type="{{CDE44E21-9669-11D1-9914-006097355D9B}}" signature="PDM_DATA_MODEL_XML" version="{PD_VERSION}"?>',
        "<!-- do not edit this file -->",
        "",
        '<Model xmlns:a="attribute" xmlns:c="collection" xmlns:o="object">',
        f'<o:RootObject Id="{root_id}">',
        "<c:Children>",
        f'<o:Model Id="{model_id}">',
        f"<a:ObjectID>{model_guid}</a:ObjectID>",
        "<a:Name>IEEE荣誉班班级事务与活动管理平台_物理数据模型</a:Name>",
        "<a:Code>class_affairs_db</a:Code>",
        f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
        f"<a:Creator>{CREATOR}</a:Creator>",
        f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
        f"<a:Modifier>{CREATOR}</a:Modifier>",
        "<a:Comment>目标DBMS：MySQL 5.0 / 8.0 InnoDB（v12.0）。包含26张3NF/BCNF物理表（共290列，含4个生成列）、51条外键约束、27个高频复合索引+5个ngram全文索引（共32个索引）与5个显式列名视图（共122列）。</a:Comment>",
        "<a:PackageOptionsText></a:PackageOptionsText>",
        f"<a:ModelOptionsText>{escape(PDM_MODEL_OPTIONS)}</a:ModelOptionsText>",
        "<c:DBMS>",
        f'<o:Shortcut Id="{dbms_sc_id}">',
        f"<a:ObjectID>{det_guid('PDM_DBMS_SC', 'MYSQL50')}</a:ObjectID>",
        "<a:Name>MySQL 5.0</a:Name>",
        "<a:Code>MYSQL50</a:Code>",
        f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
        f"<a:Creator>{CREATOR}</a:Creator>",
        f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
        f"<a:Modifier>{CREATOR}</a:Modifier>",
        "<a:TargetStereotype/>",
        "<a:TargetID>F4F16ECD-F2F1-4006-AF6F-638D5C65F35E</a:TargetID>",
        "<a:TargetClassID>4BA9F647-DAB1-11D1-9944-006097355D9B</a:TargetClassID>",
        "</o:Shortcut>",
        "</c:DBMS>",
        "<c:PhysicalDiagrams>",
        f'<o:PhysicalDiagram Id="{diagram_id}">',
        *xml_common_meta("PDM_DIAG", "main", "IEEE荣誉班班级事务全景物理模型图", "IEEE_Class_Affairs_PDM_Diagram"),
        "<a:DisplayPreferences></a:DisplayPreferences>",
        "<a:PaperSize>(16535, 11693)</a:PaperSize>",
        "<a:PageMargins>((315,354), (433,354))</a:PageMargins>",
        "<a:PageOrientation>2</a:PageOrientation>",
        "<a:PaperSource>15</a:PaperSource>",
        "<c:Symbols>",
        *node_symbols_xml,
        *link_symbols_xml,
        "</c:Symbols>",
        "</o:PhysicalDiagram>",
        "</c:PhysicalDiagrams>",
        "<c:DefaultDiagram>",
        f'<o:PhysicalDiagram Ref="{diagram_id}"/>',
        "</c:DefaultDiagram>",
        "<c:Tables>",
        *tables_xml,
        "</c:Tables>",
        "<c:Views>",
        *views_xml,
        "</c:Views>",
        "<c:References>",
        *references_xml,
        "</c:References>",
        "<c:TargetModels>",
        f'<o:TargetModel Id="{target_mdl_id}">',
        f"<a:ObjectID>{det_guid('PDM_TGTMDL', 'MYSQL50')}</a:ObjectID>",
        "<a:Name>MySQL 5.0</a:Name>",
        "<a:Code>MYSQL50</a:Code>",
        f"<a:CreationDate>{TIMESTAMP}</a:CreationDate>",
        f"<a:Creator>{CREATOR}</a:Creator>",
        f"<a:ModificationDate>{TIMESTAMP}</a:ModificationDate>",
        f"<a:Modifier>{CREATOR}</a:Modifier>",
        "<a:TargetModelURL>file:///%_DBMS%/mysql50.xdb</a:TargetModelURL>",
        "<a:TargetModelID>F4F16ECD-F2F1-4006-AF6F-638D5C65F35E</a:TargetModelID>",
        "<a:TargetModelClassID>4BA9F647-DAB1-11D1-9944-006097355D9B</a:TargetModelClassID>",
        "<c:SessionShortcuts>",
        f'<o:Shortcut Ref="{dbms_sc_id}"/>',
        "</c:SessionShortcuts>",
        "</o:TargetModel>",
        "</c:TargetModels>",
        "</o:Model>",
        "</c:Children>",
        "</o:RootObject>",
        "</Model>",
        "",
    ])

    out_path = BASE_DIR / "IEEE_Class_Affairs_Platform.pdm"
    out_path.write_text(xml_doc, encoding="utf-8")
    return {
        "path": str(out_path),
        "tables": len(tables_xml),
        "references": len(references_xml),
        "indexes": total_indexes_created,
        "views": len(views_xml),
        "symbols": all_symbols_count,
    }


def main() -> None:
    os.makedirs(BASE_DIR, exist_ok=True)
    cdm_stats = generate_cdm()
    ldm_stats = generate_ldm()
    pdm_stats = generate_pdm()

    print("=== SAP PowerDesigner 16.7 三层模型生成完成 ===")
    print(f"[CDM] {cdm_stats}")
    print(f"[LDM] {ldm_stats}")
    print(f"[PDM] {pdm_stats}")


if __name__ == "__main__":
    main()
