#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
深圳大学 · 人工智能（IEEE荣誉班）班级事务与活动管理平台
Round 03 · Module 2/4: 三届阳光班费专户、专项预算、班费收缴批次与报销核销种子构建模块

文件归属：scripts/seed_builder/mod2_finance_ledger.py
导出接口：generate_sql() -> str

核心架构与内核联动契约：
1. 覆盖 2024级(class_id=1)、2025级(class_id=2)、2026级(class_id=3) 三个班级阳光班费共管专户
   (account_id = 1, 2, 3) 及 3 笔 OPENING 期初结转流水 (trans_id = 1, 2, 3)：
   - account_id=1 (生活委员沈嘉言 committee_id=3 + 辅导员陆承安共管): 期初 1200.00
   - account_id=2 (生活委员董瑞阳 committee_id=11 + 辅导员陆承安共管): 期初 800.00
   - account_id=3 (生活委员丁浩恒 committee_id=16 + 辅导员陆承安共管): 期初 500.00
2. 100% 原生存储过程与触发器驱动：
   - 班费收缴全部经由 `CALL sp_confirm_fee_payment(batch_id, student_id, channel)` 原子入账并派生 INCOME 流水：
     * batch_id=1 (2024级, 100.00×32人): 确认 30 人 (1..6, 9..32)，保留 student_id=7, 8 UNPAID (+3000.00 -> 总收入 4200.00)
     * batch_id=2 (2025级, 100.00×62人): 确认 58 人 (61..122 除 67, 85, 104, 122)，保留 4 人 UNPAID (+5800.00 -> 总收入 6600.00)
     * batch_id=3 (2026级, 100.00×49人): 确认 46 人 (123..171 除 129, 150, 171)，保留 3 人 UNPAID (+4600.00 -> 总收入 5100.00)
   - 专项预算 (budget_id = 1..15, 每级 5 项) 全部以 PENDING 插入，随后通过 `SET @sim_biz_time = ...; UPDATE fund_budget ...`
     批准 1..4、6..9、11..14 共 12 项，保留 5、10、15 共 3 项 PENDING，原生触发 `trg_cdc_after_budget_update` 写入 SHA-256 哈希链。
   - 报销申请单 (claim_id = 1..27, 每级 9 笔，全部采用深圳本地真实商业场景与 20 位深圳市税务局全电发票号)
     全部以 PENDING 插入，随后按严格时间序列通过 `SET @sim_biz_time = ...; UPDATE expense_claim ...` 完成审批：
     * account_id=1: 核销 1..6 共 1970.00 元 -> 实时余额 2230.00 元；驳回 #7；保留 #8(260.00<=余350.00) 与 #9(180.00>余120.00) PENDING
     * account_id=2: 核销 10..14 共 1860.00 元 -> 实时余额 4740.00 元；驳回 #15；保留 #16,#17 合规 PENDING 与 #18 超额 PENDING
     * account_id=3: 核销 19..22 共 1240.00 元 -> 实时余额 3860.00 元；驳回 #23,#24；保留 #25,#26 合规 PENDING 与 #27 超额 PENDING
     原生触发 `trg_before/after_expense_claim_approve` 生成 EXPENSE 流水，并由 `trg_cdc_after_claim_update` 追加 SHA-256 审计链。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
import re
import sys
from typing import Dict, List, Optional, Sequence, Tuple


TERM_NAME = "2026-2027学年第一学期"

# ============================================================================
# 1. 三届班级阳光班费共管专户与期初结转流水定义 (account_id = 1..3, trans_id = 1..3)
# ============================================================================

ACCOUNTS: List[Dict[str, object]] = [
    {
        "account_id": 1,
        "class_id": 1,
        "manager_id": 3,  # 生活委员沈嘉言
        "account_name": "2024级人工智能（IEEE荣誉班）班费共管专户",
        "bank_or_channel": "支付宝班级小荷包双签专户（生活委员沈嘉言 + 辅导员陆承安共管）",
        "opening_amount": Decimal("1200.00"),
        "warning_threshold": Decimal("300.00"),
        "opening_time": "2026-09-01 09:30:00",
        "trans_id": 1,
        "trans_no": "TRX-OPEN-20260901-0001",
        "counterparty": "2025-2026学年2024级IEEE荣誉班班费专户结转",
        "summary": "【期初结转】2024级人工智能（IEEE荣誉班）上学年期末审计结余资金结转入账",
    },
    {
        "account_id": 2,
        "class_id": 2,
        "manager_id": 11,  # 生活委员董瑞阳
        "account_name": "2025级人工智能（IEEE荣誉班）班费共管专户",
        "bank_or_channel": "支付宝班级小荷包双签专户（生活委员董瑞阳 + 辅导员陆承安共管）",
        "opening_amount": Decimal("800.00"),
        "warning_threshold": Decimal("500.00"),
        "opening_time": "2026-09-01 10:00:00",
        "trans_id": 2,
        "trans_no": "TRX-OPEN-20260901-0002",
        "counterparty": "2025-2026学年2025级IEEE荣誉班班费专户结转",
        "summary": "【期初结转】2025级人工智能（IEEE荣誉班）大一学年期末审计结余资金结转入账",
    },
    {
        "account_id": 3,
        "class_id": 3,
        "manager_id": 16,  # 生活委员丁浩恒
        "account_name": "2026级人工智能（IEEE荣誉班）班费共管专户",
        "bank_or_channel": "支付宝班级小荷包双签专户（生活委员丁浩恒 + 辅导员陆承安共管）",
        "opening_amount": Decimal("500.00"),
        "warning_threshold": Decimal("400.00"),
        "opening_time": "2026-09-02 09:30:00",
        "trans_id": 3,
        "trans_no": "TRX-OPEN-20260902-0003",
        "counterparty": "深圳大学人工智能学院2026级新生建班启动期初结转",
        "summary": "【期初结转】2026级人工智能（IEEE荣誉班）新生建班与迎新破冰期初启动结转资金入账",
    },
]


# ============================================================================
# 2. 三届班费统一收缴批次与应缴名单定义 (batch_id = 1..3)
# ============================================================================

FEE_BATCHES: List[Dict[str, object]] = [
    {
        "batch_id": 1,
        "account_id": 1,
        "creator_id": 3,  # 生活委员沈嘉言
        "batch_title": "2026-2027学年第一学期线下活动小组首期班费统一收缴",
        "term_name": TERM_NAME,
        "amount_per_student": Decimal("100.00"),
        "student_ids": list(range(1, 33)),  # 32 人: 1..32
        "unpaid_remarks": {
            7: "待本人通过支付宝班级小荷包在线核验缴纳",
            8: "已发送企业微信温馨提醒，预计本周内完成在线补缴",
        },
        "due_date": "2027-01-18",
        "created_at": "2026-09-03 09:00:00",
        "pay_start_time": "2026-09-03 12:15:00",
        "pay_step_minutes": 195,
    },
    {
        "batch_id": 2,
        "account_id": 2,
        "creator_id": 11,  # 生活委员董瑞阳
        "batch_title": "2026-2027学年第一学期2025级IEEE荣誉班班费统一收缴",
        "term_name": TERM_NAME,
        "amount_per_student": Decimal("100.00"),
        "student_ids": list(range(61, 123)),  # 62 人: 61..122
        "unpaid_remarks": {
            67: "待本人通过支付宝班级小荷包在线核验缴纳",
            85: "课业实验繁忙，生活委员已通过企业微信发送提醒",
            104: "校园卡绑卡更新中，预计本周内转入班级小荷包",
            122: "已收到班费收缴通知，待近期在线确认缴纳",
        },
        "due_date": "2027-01-18",
        "created_at": "2026-09-08 09:30:00",
        "pay_start_time": "2026-09-08 12:10:00",
        "pay_step_minutes": 135,
    },
    {
        "batch_id": 3,
        "account_id": 3,
        "creator_id": 16,  # 生活委员丁浩恒
        "batch_title": "2026-2027学年第一学期2026级IEEE荣誉班新生首期班费统一收缴",
        "term_name": TERM_NAME,
        "amount_per_student": Decimal("100.00"),
        "student_ids": list(range(123, 172)),  # 49 人: 123..171
        "unpaid_remarks": {
            129: "待本人通过支付宝班级小荷包在线核验缴纳",
            150: "新生支付宝小荷包实名认证处理中，预计本周补缴",
            171: "生活委员已当面提醒，待晚自习后扫码补缴",
        },
        "due_date": "2027-01-18",
        "created_at": "2026-09-14 09:00:00",
        "pay_start_time": "2026-09-14 12:20:00",
        "pay_step_minutes": 145,
    },
]

PAY_CHANNELS: Tuple[str, ...] = (
    "支付宝班级小荷包",
    "支付宝班级小荷包",
    "企业微信班级群收款",
    "支付宝班级小荷包",
    "深大校园一卡通转账",
)


# ============================================================================
# 3. 15 项专项班费预算定义 (budget_id = 1..15，初始 PENDING，12 项通过 UPDATE 批准)
# ============================================================================

BUDGETS: List[Dict[str, object]] = [
    # --- 2024级 (class_id = 1, account_id = 1, budget_id = 1..5) ---
    {
        "budget_id": 1,
        "account_id": 1,
        "applicant_id": 1,
        "budget_title": "2024级名企移动课堂（腾讯滨海大厦/华为坂田基地）参访与致真楼1015导师论坛预算",
        "budget_category": "学术科创",
        "planned_amount": Decimal("800.00"),
        "budget_desc": "用于组织2024级IEEE荣誉班前往腾讯全球总部（滨海大厦）与华为深圳坂田基地参访协议大巴包车、学术交流致谢铭牌、参访手册精印及致真楼1015导师论坛饮水保障。",
        "created_at": "2026-09-14 19:30:00",
        "target_status": "APPROVED",
        "approver_id": 3,  # 宋景明（2024级班主任）
        "approval_comment": "名企工程实践与致真楼1015导师论坛高度契合深大i班培养定位，预算测算详实，同意立项。",
        "approved_at": "2026-09-15 16:00:00",
    },
    {
        "budget_id": 2,
        "account_id": 1,
        "applicant_id": 4,
        "budget_title": "2024级致腾楼“伶荔”大模型智算实训讲义与粤海汇智楼AI图书角共建预算",
        "budget_category": "学风建设",
        "planned_amount": Decimal("600.00"),
        "budget_desc": "用于沧海校区致腾楼223机房“伶荔Linly”大模型昇腾910微调实训彩色讲义印制、白板耗材采购，以及粤海校区汇智楼AI专业英文原版影印教材购置。",
        "created_at": "2026-09-15 21:00:00",
        "target_status": "APPROVED",
        "approver_id": 3,  # 宋景明
        "approval_comment": "支持朋辈科研实训助学与AI专业图书角建设，请严格凭深圳市正规全电发票与图书入库清单核销。",
        "approved_at": "2026-09-16 10:20:00",
    },
    {
        "budget_id": 3,
        "account_id": 1,
        "applicant_id": 2,
        "budget_title": "2024级“自立自律自强”示范主题团日暨腾讯云人工智能现代产业学院研学预算",
        "budget_category": "团建实践",
        "planned_amount": Decimal("700.00"),
        "budget_desc": "用于申报深圳大学校级“优秀示范主题团日”之腾讯云人工智能现代产业学院集体研学交通、定制IEEE荣誉班团支部旗帜徽章及专题展板制作。",
        "created_at": "2026-09-26 20:15:00",
        "target_status": "APPROVED",
        "approver_id": 1,  # 陆承安（专职辅导员）
        "approval_comment": "主题鲜明，注意集体乘车出行安全，严禁将班费用于私人餐饮娱乐开支。",
        "approved_at": "2026-09-27 15:10:00",
    },
    {
        "budget_id": 4,
        "account_id": 1,
        "applicant_id": 5,
        "budget_title": "2024级元平体育馆“荔园杯”冬日师生羽毛球赛与AIC国赛备赛后勤保障预算",
        "budget_category": "文体联谊",
        "planned_amount": Decimal("800.00"),
        "budget_desc": "用于致真楼图灵会议室全球校园人工智能算法精英大赛（AIC）备赛沙龙物资保障，以及粤海校区元平体育馆冬日师生羽毛球交流赛场地预约与比赛用球采购。",
        "created_at": "2026-10-08 18:40:00",
        "target_status": "APPROVED",
        "approver_id": 1,  # 陆承安
        "approval_comment": "科创备赛与体育锻炼劳逸结合，鼓励师生走下实验室走向运动场，批准执行。",
        "approved_at": "2026-10-09 11:00:00",
    },
    {
        "budget_id": 5,
        "account_id": 1,
        "applicant_id": 3,
        "budget_title": "2024级期末复习资料印制与寒假前总结班会茶歇预算",
        "budget_category": "学风建设",
        "planned_amount": Decimal("900.00"),
        "budget_desc": "拟于期末考试周前为2024级全班印制核心专业课复习资料汇编，并筹备寒假前“五个一”年度总结班会荣誉证书相框与简式茶歇物料，待老师审批。",
        "created_at": "2026-12-04 20:30:00",
        "target_status": "PENDING",
        "approver_id": None,
        "approval_comment": None,
        "approved_at": None,
    },
    # --- 2025级 (class_id = 2, account_id = 2, budget_id = 6..10) ---
    {
        "budget_id": 6,
        "account_id": 2,
        "applicant_id": 11,  # 生活委员董瑞阳
        "budget_title": "2025级致真楼1015导师论坛学术物料与深圳华大基因总部研学专项预算",
        "budget_category": "学术科创",
        "planned_amount": Decimal("1800.00"),
        "budget_desc": "保障2025级IEEE荣誉班每周三午间沧海校区致真楼1015室导师论坛海报讲义印制、嘉宾饮水及赴深圳盐田华大基因总部“AI+生命科学”研学往返大巴包车费用。",
        "created_at": "2026-09-16 19:00:00",
        "target_status": "APPROVED",
        "approver_id": 4,  # 韩修远（智能科学系主任）
        "approval_comment": "契合2025级IEEE荣誉班导师双选与AI+生命科学交叉培养需求，予以批准。",
        "approved_at": "2026-09-18 10:30:00",
    },
    {
        "budget_id": 7,
        "account_id": 2,
        "applicant_id": 10,
        "budget_title": "2025级“深大—腾讯云AI通识课作品竞赛”路演展板与算法备赛图书预算",
        "budget_category": "学风建设",
        "planned_amount": Decimal("1400.00"),
        "budget_desc": "支持2025级同学组队参加深大—腾讯云人工智能通识课AI作品竞赛路演KT展板印制、答辩作品集胶装及班级公共算法参考书添置。",
        "created_at": "2026-09-22 20:00:00",
        "target_status": "APPROVED",
        "approver_id": 4,  # 韩修远
        "approval_comment": "预算编制详实，鼓励2025级同学积极冲击院级与校级AI作品竞赛奖项，同意立项。",
        "approved_at": "2026-09-23 11:15:00",
    },
    {
        "budget_id": 8,
        "account_id": 2,
        "applicant_id": 8,
        "budget_title": "2025级特区科创使命主题团日与跨课题组学习小组共建实践预算",
        "budget_category": "团建实践",
        "planned_amount": Decimal("1200.00"),
        "budget_desc": "用于2025级团支部开展特区人工智能产业创新主题团日旗帜胸牌定制、跨导师课题组本科生研讨白板耗材及集体实践交通补贴。",
        "created_at": "2026-09-29 19:20:00",
        "target_status": "APPROVED",
        "approver_id": 1,  # 陆承安
        "approval_comment": "方案紧扣特区青年科创担当，请严格按照阳光班费票据规范实报实销。",
        "approved_at": "2026-09-30 14:40:00",
    },
    {
        "budget_id": 9,
        "account_id": 2,
        "applicant_id": 12,  # 文体委员蒋柏枫
        "budget_title": "2025级文山湖夜跑打卡激励与粤海元平体育馆师生球类联谊预算",
        "budget_category": "文体联谊",
        "planned_amount": Decimal("1000.00"),
        "budget_desc": "用于2025级秋冬季文山湖环湖夜跑安全反光臂带、打卡纪念贴纸及粤海校区元平体育馆师生篮球与排球联谊赛器材饮水采购。",
        "created_at": "2026-10-10 20:10:00",
        "target_status": "APPROVED",
        "approver_id": 1,  # 陆承安
        "approval_comment": "有助于增强62人大班凝聚力与体魄素质，准予立项。",
        "approved_at": "2026-10-11 10:05:00",
    },
    {
        "budget_id": 10,
        "account_id": 2,
        "applicant_id": 11,  # 生活委员董瑞阳
        "budget_title": "2025级期末《数据结构与概率统计》核心题集精印专项预算",
        "budget_category": "学风建设",
        "planned_amount": Decimal("900.00"),
        "budget_desc": "拟为2025级全班62名同学统一胶装印制《数据结构与概率统计》期末复习精选题集65册及模拟测验答题卡，待辅导员审批。",
        "created_at": "2026-12-05 14:20:00",
        "target_status": "PENDING",
        "approver_id": None,
        "approval_comment": None,
        "approved_at": None,
    },
    # --- 2026级 (class_id = 3, account_id = 3, budget_id = 11..15) ---
    {
        "budget_id": 11,
        "account_id": 3,
        "applicant_id": 16,  # 生活委员丁浩恒
        "budget_title": "2026级新生致真楼1007适应性茶话会与方启明院士人生启蒙讲座物资预算",
        "budget_category": "学术科创",
        "planned_amount": Decimal("1500.00"),
        "budget_desc": "用于2026级IEEE荣誉班新生适应性见面茶话会、致理楼L2-109方启明院士“院士人生”分享会横幅手册印制及全员IEEE学生会员注册指导物料。",
        "created_at": "2026-09-18 18:30:00",
        "target_status": "APPROVED",
        "approver_id": 1,  # 陆承安
        "approval_comment": "有助于2026级大一新生快速融入大数据系统计算技术国家工程实验室学术文化，准予立项。",
        "approved_at": "2026-09-20 09:40:00",
    },
    {
        "budget_id": 12,
        "account_id": 3,
        "applicant_id": 18,  # 文体委员施锦岚
        "budget_title": "2026级“从新出发，定向未来”IEEE荣誉班×文华班校园定向越野对抗赛预算",
        "budget_category": "文体联谊",
        "planned_amount": Decimal("1200.00"),
        "budget_desc": "用于2026级IEEE荣誉班与文华班联合举办跨校区校园定向越野对抗赛号码布、打卡印章、能量补给饮用水与优胜团队奖品采购。",
        "created_at": "2026-10-04 21:00:00",
        "target_status": "APPROVED",
        "approver_id": 1,  # 陆承安
        "approval_comment": "两院荣誉班新生联谊团建方案安全规范，同意预算立项。",
        "approved_at": "2026-10-05 15:00:00",
    },
    {
        "budget_id": 13,
        "account_id": 3,
        "applicant_id": 15,  # 学习委员罗婉雪
        "budget_title": "2026级新生《高等数学与程序设计基础》同伴晚自习导学讲义专项预算",
        "budget_category": "学风建设",
        "planned_amount": Decimal("1000.00"),
        "budget_desc": "用于2026级大一新生《高等数学A(1)》与《C++程序设计基础》每周同伴晚自习导学讲义印制、致真楼10楼五大研究所新生导览手册制作。",
        "created_at": "2026-10-11 19:00:00",
        "target_status": "APPROVED",
        "approver_id": 4,  # 韩修远
        "approval_comment": "夯实大一数理与编程基础至关重要，批准执行。",
        "approved_at": "2026-10-12 11:30:00",
    },
    {
        "budget_id": 14,
        "account_id": 3,
        "applicant_id": 14,
        "budget_title": "2026级新生团支部建团破冰与特区科技发展史主题团日实践预算",
        "budget_category": "团建实践",
        "planned_amount": Decimal("800.00"),
        "budget_desc": "用于2026级新生团支部成立仪式团旗团徽购置、主题团日学习资料汇编及校内红色科技史展馆集体研学组织保障。",
        "created_at": "2026-10-13 20:00:00",
        "target_status": "APPROVED",
        "approver_id": 1,  # 陆承安
        "approval_comment": "夯实新生团支部组织建设，预算额度合理，予以批准。",
        "approved_at": "2026-10-14 09:50:00",
    },
    {
        "budget_id": 15,
        "account_id": 3,
        "applicant_id": 16,  # 生活委员丁浩恒
        "budget_title": "2026级寒假回高中母校宣讲“深大i班”寒招实践队宣传折页与纪念书签预算",
        "budget_category": "团建实践",
        "planned_amount": Decimal("800.00"),
        "budget_desc": "拟定制深圳大学人工智能（IEEE荣誉班）培养特色宣传折页与院徽金属书签套装，供2026级寒招志愿者寒假返校宣讲使用，待审批。",
        "created_at": "2026-12-06 11:10:00",
        "target_status": "PENDING",
        "approver_id": None,
        "approval_comment": None,
        "approved_at": None,
    },
]


# ============================================================================
# 4. 27 笔班费报销申请单定义 (claim_id = 1..27，全部初始 PENDING，按审批时间有序核销/驳回)
# ============================================================================

CLAIMS: List[Dict[str, object]] = [
    # --- 2024级 (claim_id = 1..9, 核销 1..6 = 1970.00, 驳回 7, 待审 8 正常 260.00 / 9 超预算 180.00) ---
    {
        "claim_id": 1,
        "budget_id": 1,
        "applicant_id": 1,
        "claim_no": "CLM2026101501",
        "claim_title": "赴腾讯全球总部（滨海大厦）移动课堂往返协议大巴定金及参访铭牌制作",
        "claim_amount": Decimal("450.00"),
        "invoice_no": "26442000000261015001",
        "vendor_name": "深圳市深巴文旅运输有限公司",
        "expense_date": "2026-10-15",
        "claim_reason": "支付沧海校区致真楼至南山腾讯全球总部基地往返协议大巴包车定金350.00元及学术交流致谢水晶铭牌制作费100.00元，附深圳市20位全电发票。",
        "created_at": "2026-10-15 19:20:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 3,
        "audit_opinion": "全电发票正规，腾讯总部移动课堂包车协议与铭牌清单属实，准予核销。",
        "audited_at": "2026-10-16 14:30:00",
    },
    {
        "claim_id": 2,
        "budget_id": 2,
        "applicant_id": 4,
        "claim_no": "CLM2026102401",
        "claim_title": "致腾楼223“伶荔Linly”大模型昇腾910微调实训彩色讲义印制50册与白板笔耗材",
        "claim_amount": Decimal("260.00"),
        "invoice_no": "26442000000261024002",
        "vendor_name": "深圳市南山区荔园图文快印中心（沧海致真店）",
        "expense_date": "2026-10-24",
        "claim_reason": "印制大数据国家工程实验室“伶荔”大模型LoRA微调与MVCC并发机制实训讲义50册（4.6元/册共230.00元）及得力白板笔墨水套装30.00元。",
        "created_at": "2026-10-24 21:10:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 3,
        "audit_opinion": "智算实训坊同学反馈良好，文印清单与全电发票金额核对无误，同意报销。",
        "audited_at": "2026-10-25 11:10:00",
    },
    {
        "claim_id": 3,
        "budget_id": 2,
        "applicant_id": 4,
        "claim_no": "CLM2026110501",
        "claim_title": "粤海校区汇智楼AI专业图书角首批计算机与人工智能英文原版影印教材采购",
        "claim_amount": Decimal("220.00"),
        "invoice_no": "26442000000261105003",
        "vendor_name": "深圳书城南山城实业有限公司",
        "expense_date": "2026-11-05",
        "claim_reason": "购置《Database System Concepts》《Designing Data-Intensive Applications》等5册专业参考书补充班级图书角，已登记资产编号供全班借阅。",
        "created_at": "2026-11-05 18:30:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 3,
        "audit_opinion": "图书已编目入驻汇智楼班级图书角台账，深圳书城全电发票合规，准予核销。",
        "audited_at": "2026-11-06 10:15:00",
    },
    {
        "claim_id": 4,
        "budget_id": 3,
        "applicant_id": 2,
        "claim_no": "CLM2026111001",
        "claim_title": "腾讯云人工智能现代产业学院示范主题团日集体交通与支部旗帜团徽物资",
        "claim_amount": Decimal("520.00"),
        "invoice_no": "26442000000261110004",
        "vendor_name": "深圳市深巴文旅运输有限公司",
        "expense_date": "2026-11-10",
        "claim_reason": "组织支部团员赴南山科技园联合创新实验室开展主题团日往返大巴420.00元，定制IEEE荣誉班团支部旗帜与团徽套装100.00元。",
        "created_at": "2026-11-10 20:15:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "示范主题团日集体研学交通与团务物资相符，票据完备，同意核销。",
        "audited_at": "2026-11-11 15:20:00",
    },
    {
        "claim_id": 5,
        "budget_id": 4,
        "applicant_id": 7,  # 2024级演示学生许明川经办
        "claim_no": "CLM2026112101",
        "claim_title": "致真楼图灵会议室AIC全国算法精英大赛备赛复盘沙龙饮用水与演算纸耗材",
        "claim_amount": Decimal("300.00"),
        "invoice_no": "26442000000261121005",
        "vendor_name": "天虹数科商业股份有限公司深圳南山沧海社区店",
        "expense_date": "2026-11-21",
        "claim_reason": "采购AIC国赛一等奖《NaviFit》架构复盘与算法组队夜矿泉水3箱、A4演算草稿纸6包及签字笔套装，附全员领用签字单。",
        "created_at": "2026-11-21 21:40:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "科创备赛沙龙物资领用记录清晰，全电发票与实物清单一致，准予报销。",
        "audited_at": "2026-11-22 14:50:00",
    },
    {
        "claim_id": 6,
        "budget_id": 4,
        "applicant_id": 5,
        "claim_no": "CLM2026120101",
        "claim_title": "粤海校区元平体育馆“荔园杯”冬日师生羽毛球交流赛比赛用球与场地预定费",
        "claim_amount": Decimal("220.00"),
        "invoice_no": "26442000000261201006",
        "vendor_name": "迪卡侬体育用品（深圳）有限公司南山欧洲城店",
        "expense_date": "2026-12-01",
        "claim_reason": "采购耐打比赛级羽毛球2桶（140.00元）及粤海校区元平体育馆二楼塑胶羽毛球场团体场地预约凭证（80.00元）。",
        "created_at": "2026-12-01 19:45:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "师生羽毛球交流赛场地回执与运动器材发票齐全，准予核销。",
        "audited_at": "2026-12-02 10:30:00",
    },
    {
        "claim_id": 7,
        "budget_id": 3,
        "applicant_id": 5,
        "claim_no": "CLM2026111301",
        "claim_title": "主题团日活动结束后部分同学茶饮烘焙综合开支报销",
        "claim_amount": Decimal("150.00"),
        "invoice_no": "26442000000261113007",
        "vendor_name": "深圳市南山区桂庙新村茶饮烘焙坊",
        "expense_date": "2026-11-13",
        "claim_reason": "提交主题团日活动复盘期间购买果茶与烘焙点心汇总发票申请核销，未附税局分项销货明细单。",
        "created_at": "2026-11-13 21:00:00",
        "target_status": "REJECTED",
        "auditor_teacher_id": 1,
        "audit_opinion": "驳回：缺少税局防伪分项销货明细清单（missing itemized receipt），且阳光班费严禁核销私人茶饮餐饮开支。",
        "audited_at": "2026-11-14 10:20:00",
    },
    {
        "claim_id": 8,
        "budget_id": 1,  # 预算 #1 核定 800.00 - 已用 450.00 = 剩余 350.00 >= 260.00 (Sandbox Test #4 合规通过!)
        "applicant_id": 7,  # 2024级演示学生许明川
        "claim_no": "CLM2026120501",
        "claim_title": "华为深圳坂田基地昇腾AI算力底座参访学习手册精印16册与随行饮用水采购",
        "claim_amount": Decimal("260.00"),
        "invoice_no": "26442000000261205008",
        "vendor_name": "深圳市南山区荔园图文快印中心（沧海致真店）",
        "expense_date": "2026-12-05",
        "claim_reason": "印制华为昇腾CANN算子架构导读手册与企业导师交流问题集16册（200.00元）及随行饮用水2箱（60.00元），票据齐全待审。",
        "created_at": "2026-12-05 16:40:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
    {
        "claim_id": 9,
        "budget_id": 2,  # 预算 #2 核定 600.00 - 已用 480.00 = 剩余 120.00 < 180.00 (超支 60.00, Sandbox Test #3 触发 45000!)
        "applicant_id": 4,
        "claim_no": "CLM2026120601",
        "claim_title": "《数据库系统原理》与《深度学习导论》期末核心真题解析彩色胶装加印36册",
        "claim_amount": Decimal("180.00"),
        "invoice_no": "26442000000261206009",
        "vendor_name": "深圳市南山区粤海汇智图文设计工作室",
        "expense_date": "2026-12-06",
        "claim_reason": "加印本班编校《数据库系统原理》《深度学习导论》期末复习核心题集彩色胶装本36册（5.00元/册），申请核销180.00元。",
        "created_at": "2026-12-06 11:20:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
    # --- 2025级 (claim_id = 10..18, 核销 10..14 = 1860.00, 驳回 15, 待审 16..17 合规 / 18 超预算) ---
    {
        "claim_id": 10,
        "budget_id": 6,
        "applicant_id": 61,
        "claim_no": "CLM2026101802",
        "claim_title": "2025级赴深圳华大基因盐田总部“AI+生命科学”研学往返大巴包车费",
        "claim_amount": Decimal("520.00"),
        "invoice_no": "26442000000261018010",
        "vendor_name": "深圳市深巴文旅运输有限公司",
        "expense_date": "2026-10-18",
        "claim_reason": "支付2025级IEEE荣誉班沧海校区致真楼往返盐田区华大基因总部研学53座协议大巴租赁费用，附正规运输服务全电发票。",
        "created_at": "2026-10-18 19:00:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 4,
        "audit_opinion": "华大基因移动课堂研学出行审批手续与运输全电发票完备，准予核销。",
        "audited_at": "2026-10-19 11:00:00",
    },
    {
        "claim_id": 11,
        "budget_id": 7,
        "applicant_id": 64,
        "claim_no": "CLM2026102802",
        "claim_title": "深大—腾讯云AI通识课作品竞赛本班8支参赛队路演KT展板与答辩手册印制",
        "claim_amount": Decimal("380.00"),
        "invoice_no": "26442000000261028011",
        "vendor_name": "深圳市南山区荔园图文快印中心（沧海致真店）",
        "expense_date": "2026-10-28",
        "claim_reason": "统一制作2025级参赛团队项目架构高清KT展板8块（35.00元/块）及评审项目摘要折页50份（100.00元）。",
        "created_at": "2026-10-28 20:10:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 4,
        "audit_opinion": "竞赛路演物料有力支撑本班团队斩获佳绩，票据明细核对无误，同意核销。",
        "audited_at": "2026-10-29 14:20:00",
    },
    {
        "claim_id": 12,
        "budget_id": 8,
        "applicant_id": 62,
        "claim_no": "CLM2026111102",
        "claim_title": "2025级特区科创使命主题团日定制支部旗帜、研学胸牌及分组研讨白板贴耗材",
        "claim_amount": Decimal("340.00"),
        "invoice_no": "26442000000261111012",
        "vendor_name": "深圳市得力办公文具有限公司南山科技园直营店",
        "expense_date": "2026-11-11",
        "claim_reason": "采购2025级团支部主题团日定制绸缎团旗、62套参会挂绳名牌及致真楼研讨室磁性白板贴、马克笔套装。",
        "created_at": "2026-11-11 19:30:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "支部团日物料全部纳入班级公共固定耗材台账，发票合规，准予核销。",
        "audited_at": "2026-11-12 10:40:00",
    },
    {
        "claim_id": 13,
        "budget_id": 9,
        "applicant_id": 65,
        "claim_no": "CLM2026112302",
        "claim_title": "2025级文山湖夜跑打卡反光臂带、计分印章及元平体育馆师生篮球赛用球",
        "claim_amount": Decimal("320.00"),
        "invoice_no": "26442000000261123013",
        "vendor_name": "迪卡侬体育用品（深圳）有限公司南山欧洲城店",
        "expense_date": "2026-11-23",
        "claim_reason": "采购夜间跑步安全荧光反光臂带65条（130.00元）及班级公共7号室外耐磨比赛篮球1颗、便携打气筒套装（190.00元）。",
        "created_at": "2026-11-23 20:00:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "文体器材已由文体与生活委员共同验收登记，票据真实有效，准予报销。",
        "audited_at": "2026-11-24 15:10:00",
    },
    {
        "claim_id": 14,
        "budget_id": 9,
        "applicant_id": 67,  # 2025级演示学生纪轩恺经办
        "claim_no": "CLM2026120202",
        "claim_title": "2025级元平体育馆师生排球与羽毛球联谊赛饮用水及运动医疗急救包采购",
        "claim_amount": Decimal("300.00"),
        "invoice_no": "26442000000261202014",
        "vendor_name": "深圳华润万家超级市场有限公司南山粤海门市部",
        "expense_date": "2026-12-02",
        "claim_reason": "采购师生球类联谊赛饮用矿泉水4箱（140.00元）及班级常备运动冷敷冰袋、弹性绷带急救箱1套（160.00元）。",
        "created_at": "2026-12-02 18:50:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "赛事后勤补给与公共医疗急救箱用途明确，全电发票合规，同意核销。",
        "audited_at": "2026-12-03 11:20:00",
    },
    {
        "claim_id": 15,
        "budget_id": 8,
        "applicant_id": 66,
        "claim_no": "CLM2026111602",
        "claim_title": "团日策划小组晚间讨论自购鲜果茶与蛋挞点心报销",
        "claim_amount": Decimal("190.00"),
        "invoice_no": "26442000000261116015",
        "vendor_name": "深圳市南山区桂庙新村茶饮烘焙坊",
        "expense_date": "2026-11-16",
        "claim_reason": "提交小组筹备会议期间外购茶饮点心餐饮发票申请报销，缺少商品明细清单与预算事前审批。",
        "created_at": "2026-11-16 21:20:00",
        "target_status": "REJECTED",
        "auditor_teacher_id": 1,
        "audit_opinion": "驳回：缺少分项采购明细单，且私人工作餐叙茶饮不属于团日专项预算可核销范围。",
        "audited_at": "2026-11-17 09:50:00",
    },
    {
        "claim_id": 16,
        "budget_id": 6,  # 预算 #6 核定 1800.00 - 已用 520.00 = 剩余 1280.00 >= 460.00 (合规 PENDING)
        "applicant_id": 67,  # 2025级演示学生纪轩恺
        "claim_no": "CLM2026120502",
        "claim_title": "致真楼1015《IEEE荣誉班导师论坛》第3至第5期学术海报、签到台卡与讲义印制",
        "claim_amount": Decimal("460.00"),
        "invoice_no": "26442000000261205016",
        "vendor_name": "深圳市南山区荔园图文快印中心（沧海致真店）",
        "expense_date": "2026-12-05",
        "claim_reason": "印制致真楼1015周三午间导师论坛三期宣传易拉宝海报、主讲导师席卡及前沿论文导读合集65份，附全电发票待审。",
        "created_at": "2026-12-05 17:10:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
    {
        "claim_id": 17,
        "budget_id": 7,  # 预算 #7 核定 1400.00 - 已用 380.00 = 剩余 1020.00 >= 350.00 (合规 PENDING)
        "applicant_id": 64,
        "claim_no": "CLM2026120503",
        "claim_title": "2025级AI算法竞赛公共参考书《统计学习方法》《动手学深度学习》等6册采购",
        "claim_amount": Decimal("350.00"),
        "invoice_no": "26442000000261205017",
        "vendor_name": "深圳书城南山城实业有限公司",
        "expense_date": "2026-12-05",
        "claim_reason": "为2025级致真楼本科生竞赛研习角采购机器学习与多智能体实战经典教材6册，附深圳书城全电发票与书目清单。",
        "created_at": "2026-12-05 19:30:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
    {
        "claim_id": 18,
        "budget_id": 9,  # 预算 #9 核定 1000.00 - 已用 620.00 = 剩余 380.00 < 460.00 (超支 80.00, over-budget PENDING!)
        "applicant_id": 65,
        "claim_no": "CLM2026120602",
        "claim_title": "2025级冬季趣味运动会拔河麻绳、竞技飞盘套装及全班定制吸汗毛巾增购",
        "claim_amount": Decimal("460.00"),
        "invoice_no": "26442000000261206018",
        "vendor_name": "迪卡侬体育用品（深圳）有限公司南山欧洲城店",
        "expense_date": "2026-12-06",
        "claim_reason": "增购班级团体拔河比赛专用麻绳、极限飞盘4只及62条运动纪念毛巾，合计申请报销460.00元（超出文体专项剩余额度80.00元）。",
        "created_at": "2026-12-06 14:15:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
    # --- 2026级 (claim_id = 19..27, 核销 19..22 = 1240.00, 驳回 23..24, 待审 25..26 合规 / 27 超预算) ---
    {
        "claim_id": 19,
        "budget_id": 11,
        "applicant_id": 123,
        "claim_no": "CLM2026102003",
        "claim_title": "2026级新生致真楼1007适应性见面会暨方启明院士讲座导读手册与横幅印制",
        "claim_amount": Decimal("360.00"),
        "invoice_no": "26442000000261020019",
        "vendor_name": "深圳市南山区荔园图文快印中心（沧海致真店）",
        "expense_date": "2026-10-20",
        "claim_reason": "印制2026级深大i班新生培养指南手册50册（260.00元）及致理楼L2-109方启明院士人生分享会班级合影横幅（100.00元）。",
        "created_at": "2026-10-20 18:40:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "新生见面会与院士启蒙讲座宣传印制物料属实，全电发票合规，准予核销。",
        "audited_at": "2026-10-21 10:15:00",
    },
    {
        "claim_id": 20,
        "budget_id": 12,
        "applicant_id": 127,
        "claim_no": "CLM2026110903",
        "claim_title": "2026级IEEE荣誉班×文华班校园定向越野对抗赛号码布、打卡印章与能量饮水",
        "claim_amount": Decimal("320.00"),
        "invoice_no": "26442000000261109020",
        "vendor_name": "迪卡侬体育用品（深圳）有限公司南山欧洲城店",
        "expense_date": "2026-11-09",
        "claim_reason": "采购粤海—沧海双校区校园定向越野分队号码背心、10处地标通关印章及参赛同学饮用水补给。",
        "created_at": "2026-11-09 20:30:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "跨院荣誉班定向越野对抗赛组织有序并勇夺团体总冠军，票据齐全，同意报销。",
        "audited_at": "2026-11-10 14:00:00",
    },
    {
        "claim_id": 21,
        "budget_id": 13,
        "applicant_id": 126,
        "claim_no": "CLM2026112503",
        "claim_title": "2026级大一《高等数学A(1)》与《C++程序设计》同伴晚自习导学练习册印制50套",
        "claim_amount": Decimal("290.00"),
        "invoice_no": "26442000000261125021",
        "vendor_name": "深圳市南山区粤海汇智图文设计工作室",
        "expense_date": "2026-11-25",
        "claim_reason": "统一印制2026级新生高数微积分典型例题精解与C++指针内存管理上机导学讲义50套（5.80元/套）。",
        "created_at": "2026-11-25 19:20:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 4,
        "audit_opinion": "大一核心基础课同伴晚自习导学成效显著，文印全电发票核对无误，准予核销。",
        "audited_at": "2026-11-26 11:30:00",
    },
    {
        "claim_id": 22,
        "budget_id": 14,
        "applicant_id": 129,  # 2026级演示学生阮明硕经办
        "claim_no": "CLM2026120303",
        "claim_title": "2026级新生团支部建团破冰团旗、团徽礼盒及致真楼实验室导览签到册采购",
        "claim_amount": Decimal("270.00"),
        "invoice_no": "26442000000261203022",
        "vendor_name": "深圳市得力办公文具有限公司南山科技园直营店",
        "expense_date": "2026-12-03",
        "claim_reason": "采购2026级新生团支部标准团旗、50枚团徽纪念章、团支书工作台账本及致真楼10楼五大研究所导览签到文件夹。",
        "created_at": "2026-12-03 19:10:00",
        "target_status": "APPROVED",
        "auditor_teacher_id": 1,
        "audit_opinion": "新生团支部基础团务物资与发票明细一致，准予核销入账。",
        "audited_at": "2026-12-04 10:45:00",
    },
    {
        "claim_id": 23,
        "budget_id": 12,
        "applicant_id": 128,
        "claim_no": "CLM2026111203",
        "claim_title": "校园定向越野赛后部分工作人员奶茶冷饮消费报销",
        "claim_amount": Decimal("160.00"),
        "invoice_no": "26442000000261112023",
        "vendor_name": "深圳市南山区桂庙新村茶饮烘焙坊",
        "expense_date": "2026-11-12",
        "claim_reason": "定向越野赛后场务整理小组购买冷饮奶茶申请报销，无预算列支明细及税局销货清单。",
        "created_at": "2026-11-12 21:15:00",
        "target_status": "REJECTED",
        "auditor_teacher_id": 1,
        "audit_opinion": "驳回：个人茶饮冷饮不属于文体赛事公共物资范畴，且缺少分项销货明细单，不予核销。",
        "audited_at": "2026-11-13 11:00:00",
    },
    {
        "claim_id": 24,
        "budget_id": 13,
        "applicant_id": 125,
        "claim_no": "CLM2026112803",
        "claim_title": "晚自习导学小组自购速溶咖啡礼盒与个人桌面收纳盒综合报销",
        "claim_amount": Decimal("210.00"),
        "invoice_no": "26442000000261128024",
        "vendor_name": "天虹数科商业股份有限公司深圳南山沧海社区店",
        "expense_date": "2026-11-28",
        "claim_reason": "提交笼统开具日用百货的电子发票申请核销，未附逐项商品防伪清单且包含个人宿舍收纳用品。",
        "created_at": "2026-11-28 20:40:00",
        "target_status": "REJECTED",
        "auditor_teacher_id": 1,
        "audit_opinion": "驳回：发票未附逐项商品销货清单，且含个人宿舍非公共教学用品，违反阳光班费管理细则。",
        "audited_at": "2026-11-29 15:30:00",
    },
    {
        "claim_id": 25,
        "budget_id": 11,  # 预算 #11 核定 1500.00 - 已用 360.00 = 剩余 1140.00 >= 320.00 (合规 PENDING)
        "applicant_id": 129,  # 2026级演示学生阮明硕
        "claim_no": "CLM2026120504",
        "claim_title": "2026级新生全员注册IEEE国际学生会员线下指导会饮用水与档案夹物料",
        "claim_amount": Decimal("320.00"),
        "invoice_no": "26442000000261205025",
        "vendor_name": "天虹数科商业股份有限公司深圳南山沧海社区店",
        "expense_date": "2026-12-05",
        "claim_reason": "采购2026级49名新生IEEE国际学生会员注册凭证归档透明资料册50套（220.00元）及现场饮用水3箱（100.00元），待审。",
        "created_at": "2026-12-05 18:10:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
    {
        "claim_id": 26,
        "budget_id": 12,  # 预算 #12 核定 1200.00 - 已用 320.00 = 剩余 880.00 >= 280.00 (合规 PENDING)
        "applicant_id": 127,
        "claim_no": "CLM2026120603",
        "claim_title": "IEEE荣誉班×文华班校园定向越野团体总冠军纪念相框与荣誉奖状制作",
        "claim_amount": Decimal("280.00"),
        "invoice_no": "26442000000261206026",
        "vendor_name": "深圳市南山区荔园图文快印中心（沧海致真店）",
        "expense_date": "2026-12-06",
        "claim_reason": "冲印2026级定向越野夺冠全班大合照摆台相框及分队优胜荣誉证书印制，附全电发票待审。",
        "created_at": "2026-12-06 10:45:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
    {
        "claim_id": 27,
        "budget_id": 14,  # 预算 #14 核定 800.00 - 已用 270.00 = 剩余 530.00 < 620.00 (超支 90.00, over-budget PENDING!)
        "applicant_id": 124,
        "claim_no": "CLM2026120604",
        "claim_title": "2026级新生团支部赴前海深港青年梦工场研学大型豪华旅游巴士包车费",
        "claim_amount": Decimal("620.00"),
        "invoice_no": "26442000000261206027",
        "vendor_name": "深圳市深巴文旅运输有限公司",
        "expense_date": "2026-12-06",
        "claim_reason": "预约55座豪华旅游大巴前往前海展馆往返包车费620.00元（超出新生团支部实践预算剩余额度90.00元），待终审。",
        "created_at": "2026-12-06 15:20:00",
        "target_status": "PENDING",
        "auditor_teacher_id": None,
        "audit_opinion": None,
        "audited_at": None,
    },
]


# ============================================================================
# 5. SQL 安全转义与确定性生成工具
# ============================================================================

def _sql_str(val: Optional[object]) -> str:
    """将 Python 值安全格式化为 MySQL 字面量。"""
    if val is None:
        return "NULL"
    if isinstance(val, Decimal):
        return f"{val:.2f}"
    if isinstance(val, int):
        return str(val)
    text = str(val).replace("\\", "\\\\").replace("'", "''")
    return f"'{text}'"


def _build_sorted_fee_payment_calls() -> List[Tuple[str, int, int, str]]:
    """
    生成全部 134 笔 (30 + 58 + 46) 班费确认调用序列，并按模拟业务时间全局升序排列，
    确保 fund_transaction 的 trans_id 自增顺序与 trans_time 时间戳严格单调一致。
    """
    calls: List[Tuple[str, int, int, str]] = []
    for batch in FEE_BATCHES:
        batch_id = int(batch["batch_id"])
        unpaid_map: Dict[int, str] = dict(batch["unpaid_remarks"])  # type: ignore[arg-type]
        base_dt = datetime.strptime(str(batch["pay_start_time"]), "%Y-%m-%d %H:%M:%S")
        step_min = int(batch["pay_step_minutes"])
        paid_idx = 0
        for sid in batch["student_ids"]:  # type: ignore[union-attr]
            sid_int = int(sid)
            if sid_int in unpaid_map:
                continue
            # 生成符合真实作息的时间戳（避开凌晨 00:00-07:59）
            pay_dt = base_dt + timedelta(minutes=paid_idx * step_min + (sid_int % 7) * 3)
            if pay_dt.hour < 8:
                pay_dt = pay_dt.replace(hour=8, minute=15 + (sid_int % 40))
            channel = PAY_CHANNELS[(batch_id + paid_idx) % len(PAY_CHANNELS)]
            calls.append((pay_dt.strftime("%Y-%m-%d %H:%M:%S"), batch_id, sid_int, channel))
            paid_idx += 1

    calls.sort(key=lambda item: (item[0], item[1], item[2]))
    return calls


def generate_sql() -> str:
    """
    生成三届阳光班费专户、收缴批次、存储过程确认入账、专项预算审批及报销核销完整 SQL 脚本。
    """
    lines: List[str] = []
    lines.append("-- ============================================================================")
    lines.append("-- 模块二：三届阳光班费共管专户、统一收缴批次、专项预算与报销核销（内核原生驱动）")
    lines.append("-- 生成器：scripts/seed_builder/mod2_finance_ledger.py")
    lines.append("-- ============================================================================")
    lines.append("")

    # 1. class_fund_account (account_id = 1, 2, 3) 期初状态插入
    lines.append("-- 2.1 初始化三届班级阳光班费共管专户（期初结转余额：1200.00 / 800.00 / 500.00 元）")
    lines.append(
        "INSERT INTO class_fund_account ("
        "account_id, class_id, manager_id, account_name, bank_or_channel, "
        "current_balance, total_income, total_expense, warning_threshold, updated_at"
        ") VALUES"
    )
    acc_rows: List[str] = []
    for acc in ACCOUNTS:
        amt = acc["opening_amount"]
        acc_rows.append(
            f"({acc['account_id']}, {acc['class_id']}, {acc['manager_id']}, "
            f"{_sql_str(acc['account_name'])}, {_sql_str(acc['bank_or_channel'])}, "
            f"{_sql_str(amt)}, {_sql_str(amt)}, 0.00, "
            f"{_sql_str(acc['warning_threshold'])}, {_sql_str(acc['opening_time'])})"
        )
    lines.append(",\n".join(acc_rows) + ";")
    lines.append("")

    # 2. OPENING fund_transaction (trans_id = 1, 2, 3)
    lines.append("-- 2.2 写入 3 笔期初结转 OPENING 不可篡改基准资金流水（trans_id = 1, 2, 3）")
    lines.append(
        "INSERT INTO fund_transaction ("
        "trans_id, account_id, trans_no, trans_type, amount, balance_after, "
        "ref_type, ref_id, counterparty, summary, trans_time"
        ") VALUES"
    )
    open_rows: List[str] = []
    for acc in ACCOUNTS:
        amt = acc["opening_amount"]
        open_rows.append(
            f"({acc['trans_id']}, {acc['account_id']}, {_sql_str(acc['trans_no'])}, 'INCOME', "
            f"{_sql_str(amt)}, {_sql_str(amt)}, 'OPENING', 0, "
            f"{_sql_str(acc['counterparty'])}, {_sql_str(acc['summary'])}, {_sql_str(acc['opening_time'])})"
        )
    lines.append(",\n".join(open_rows) + ";")
    lines.append("")

    # 3. fee_collection_batch (batch_id = 1, 2, 3) 初始 paid_count = 0
    lines.append("-- 2.3 发起三届学期班费统一收缴批次（batch_id = 1..3，初始 paid_count = 0）")
    lines.append(
        "INSERT INTO fee_collection_batch ("
        "batch_id, account_id, creator_id, batch_title, term_name, "
        "amount_per_student, total_target_count, paid_count, due_date, batch_status, created_at"
        ") VALUES"
    )
    batch_rows: List[str] = []
    for b in FEE_BATCHES:
        target_cnt = len(b["student_ids"])  # type: ignore[arg-type]
        batch_rows.append(
            f"({b['batch_id']}, {b['account_id']}, {b['creator_id']}, "
            f"{_sql_str(b['batch_title'])}, {_sql_str(b['term_name'])}, "
            f"{_sql_str(b['amount_per_student'])}, {target_cnt}, 0, "
            f"{_sql_str(b['due_date'])}, 'COLLECTING', {_sql_str(b['created_at'])})"
        )
    lines.append(",\n".join(batch_rows) + ";")
    lines.append("")

    # 4. fee_payment 全部以 UNPAID 初始化 (32 + 62 + 49 = 143 行)
    lines.append("-- 2.4 批量初始化三届应缴班费账单明细（共 143 条初始 UNPAID 记录）")
    lines.append(
        "INSERT INTO fee_payment ("
        "batch_id, student_id, paid_amount, pay_status, pay_channel, paid_at, remark"
        ") VALUES"
    )
    fp_rows: List[str] = []
    for b in FEE_BATCHES:
        bid = int(b["batch_id"])
        unpaid_map = dict(b["unpaid_remarks"])  # type: ignore[arg-type]
        for sid in b["student_ids"]:  # type: ignore[union-attr]
            sid_int = int(sid)
            # 已缴学生初始 remark 置 NULL，由 sp_confirm_fee_payment 自动回填生活委员核验备注
            init_remark = unpaid_map.get(sid_int, None)
            fp_rows.append(
                f"({bid}, {sid_int}, 0.00, 'UNPAID', NULL, NULL, {_sql_str(init_remark)})"
            )
    lines.append(",\n".join(fp_rows) + ";")
    lines.append("")

    # 5. 调用存储过程 sp_confirm_fee_payment 确认 134 笔缴费 (30 + 58 + 46)
    lines.append("-- 2.5 经由排他锁存储过程 sp_confirm_fee_payment 依次核验 134 笔班费入账并原生生成 INCOME 流水")
    for biz_time, bid, sid, channel in _build_sorted_fee_payment_calls():
        lines.append(
            f"SET @sim_biz_time = {_sql_str(biz_time)}; "
            f"CALL sp_confirm_fee_payment({bid}, {sid}, {_sql_str(channel)});"
        )
    lines.append("")

    # 6. fund_budget (budget_id = 1..15) 全部以 PENDING 插入
    lines.append("-- 2.6 班委编制申报三届 15 项专项预算（遵循职责分离 SoD，全部以 PENDING 状态立项提交）")
    lines.append(
        "INSERT INTO fund_budget ("
        "budget_id, account_id, applicant_id, approver_id, term_name, "
        "budget_title, budget_category, planned_amount, used_amount, "
        "budget_desc, approval_status, approval_comment, approved_at, created_at"
        ") VALUES"
    )
    bgt_rows: List[str] = []
    for bgt in BUDGETS:
        bgt_rows.append(
            f"({bgt['budget_id']}, {bgt['account_id']}, {bgt['applicant_id']}, NULL, "
            f"{_sql_str(TERM_NAME)}, {_sql_str(bgt['budget_title'])}, {_sql_str(bgt['budget_category'])}, "
            f"{_sql_str(bgt['planned_amount'])}, 0.00, {_sql_str(bgt['budget_desc'])}, "
            f"'PENDING', NULL, NULL, {_sql_str(bgt['created_at'])})"
        )
    lines.append(",\n".join(bgt_rows) + ";")
    lines.append("")

    # 7. 按审批时间升序 UPDATE 批准 12 项预算 (1..4, 6..9, 11..14)，原生触发 trg_cdc_after_budget_update
    lines.append("-- 2.7 指导教师与辅导员审批通过 12 项专项预算（保留 #5, #10, #15 为 PENDING，原生写入 CDC 哈希链）")
    approved_budgets = [b for b in BUDGETS if b["target_status"] == "APPROVED"]
    approved_budgets.sort(key=lambda item: (str(item["approved_at"]), int(item["budget_id"])))  # type: ignore[arg-type]
    for bgt in approved_budgets:
        lines.append(f"SET @sim_biz_time = {_sql_str(bgt['approved_at'])};")
        lines.append(
            f"UPDATE fund_budget "
            f"SET approver_id = {bgt['approver_id']}, "
            f"approval_status = 'APPROVED', "
            f"approval_comment = {_sql_str(bgt['approval_comment'])}, "
            f"approved_at = {_sql_str(bgt['approved_at'])} "
            f"WHERE budget_id = {bgt['budget_id']};"
        )
    lines.append("")

    # 8. expense_claim (claim_id = 1..27) 全部以 PENDING 插入
    lines.append("-- 2.8 提交三届 27 笔深圳全电发票报销申请单（初始全部为 PENDING 待审状态）")
    lines.append(
        "INSERT INTO expense_claim ("
        "claim_id, budget_id, applicant_id, auditor_teacher_id, claim_no, claim_title, "
        "claim_amount, invoice_no, vendor_name, expense_date, claim_reason, "
        "audit_status, audit_opinion, audited_at, created_at"
        ") VALUES"
    )
    clm_rows: List[str] = []
    for clm in CLAIMS:
        clm_rows.append(
            f"({clm['claim_id']}, {clm['budget_id']}, {clm['applicant_id']}, NULL, "
            f"{_sql_str(clm['claim_no'])}, {_sql_str(clm['claim_title'])}, "
            f"{_sql_str(clm['claim_amount'])}, {_sql_str(clm['invoice_no'])}, "
            f"{_sql_str(clm['vendor_name'])}, {_sql_str(clm['expense_date'])}, "
            f"{_sql_str(clm['claim_reason'])}, 'PENDING', NULL, NULL, {_sql_str(clm['created_at'])})"
        )
    lines.append(",\n".join(clm_rows) + ";")
    lines.append("")

    # 9. 按审批时间严格升序 UPDATE 15 笔 APPROVED + 4 笔 REJECTED 报销单
    # 原生触发 trg_before/after_expense_claim_approve 生成 EXPENSE 流水，并触发 trg_cdc_after_claim_update 追加 CDC 哈希链
    lines.append("-- 2.9 按时间序列依次终审 19 笔报销单（15 笔 APPROVED 核销生流水 + 4 笔 REJECTED 驳回，8 笔保留 PENDING）")
    audited_claims = [c for c in CLAIMS if c["target_status"] in ("APPROVED", "REJECTED")]
    audited_claims.sort(key=lambda item: (str(item["audited_at"]), int(item["claim_id"])))  # type: ignore[arg-type]
    for clm in audited_claims:
        lines.append(f"SET @sim_biz_time = {_sql_str(clm['audited_at'])};")
        lines.append(
            f"UPDATE expense_claim "
            f"SET auditor_teacher_id = {clm['auditor_teacher_id']}, "
            f"audit_status = {_sql_str(clm['target_status'])}, "
            f"audit_opinion = {_sql_str(clm['audit_opinion'])}, "
            f"audited_at = {_sql_str(clm['audited_at'])} "
            f"WHERE claim_id = {clm['claim_id']};"
        )
    lines.append("")
    lines.append("SET @sim_biz_time = NULL;")
    lines.append("")

    return "\n".join(lines)


# ============================================================================
# 6. 内置契约、恒等式与违禁词零误差自检
# ============================================================================

BANNED_SUBSTRINGS: Tuple[str, ...] = (
    "\x47\x50\x41",
    "\u7ee9\u70b9",
    "\u6b66\u6c49",
    "\u5149\u8c37",
    "\u55bb\u56ed",
    "\u4e2d\u767e",
    "\u5357\u4e00\u697c",
    "\u4e1c\u4e5d",
    "\u6c81\u82d1",
    "\u97f5\u82d1",
    "\u5468\u6000\u747e",
    "\u8bb8\u6e05\u5982",
    "\u65b9\u81f4\u8fdc",
    "\u6797\u77e5\u8fdc",
    "\u6c88\u4e66\u7476",
    "\u82cf\u6c90\u6674",
    "\u987e\u8a00\u6f88",
    "\u9646\u666f\u884c",
    "\u5510\u8bed\u5ae3",
    "\u9648\u661f\u6cb3",
    "\u5468\u5b50\u58a8",
    "\u4e25\u5b50\u6602",
)


def _self_verify(sql_text: str) -> None:
    """校验生成 SQL 的违禁词清零、20位全电发票规范、字段长度边界与三班账本数学恒等式。"""
    upper_sql = sql_text.upper()
    assert "\x47\x50\x41" not in upper_sql, "检测到敏感学业指标违禁词！"
    for banned in BANNED_SUBSTRINGS:
        assert banned not in sql_text, f"检测到遗留违禁字符串: {banned}"

    # 1. 主键区间核验
    assert [int(a["account_id"]) for a in ACCOUNTS] == [1, 2, 3]
    assert [int(b["budget_id"]) for b in BUDGETS] == list(range(1, 16))
    assert [int(b["batch_id"]) for b in FEE_BATCHES] == [1, 2, 3]
    assert [int(c["claim_id"]) for c in CLAIMS] == list(range(1, 28))

    # 2. 发票号 20 位数字与单号唯一性校验
    claim_nos = set()
    invoice_nos = set()
    for c in CLAIMS:
        cno = str(c["claim_no"])
        ino = str(c["invoice_no"])
        assert len(cno) <= 30 and cno not in claim_nos, f"报销单号异常或重复: {cno}"
        assert re.fullmatch(r"2644200000\d{10}", ino), f"非20位深圳全电发票号: {ino}"
        assert ino not in invoice_nos, f"发票号重复: {ino}"
        assert len(str(c["claim_title"])) <= 120
        assert len(str(c["vendor_name"])) <= 120
        if c["audit_opinion"] is not None:
            assert len(str(c["audit_opinion"])) <= 255
        claim_nos.add(cno)
        invoice_nos.add(ino)

    for bgt in BUDGETS:
        assert len(str(bgt["budget_title"])) <= 120
        assert len(str(bgt["budget_category"])) <= 50
        if bgt["approval_comment"] is not None:
            assert len(str(bgt["approval_comment"])) <= 255

    # 3. 预算已用额度与沙盒测试锚点核验
    budget_map: Dict[int, Dict[str, object]] = {int(b["budget_id"]): dict(b) for b in BUDGETS}
    used_by_budget: Dict[int, Decimal] = {bid: Decimal("0.00") for bid in budget_map}
    exp_by_account: Dict[int, Decimal] = {1: Decimal("0.00"), 2: Decimal("0.00"), 3: Decimal("0.00")}

    for c in CLAIMS:
        bid = int(c["budget_id"])
        amt = Decimal(str(c["claim_amount"]))
        bgt = budget_map[bid]
        if c["target_status"] == "APPROVED":
            assert bgt["target_status"] == "APPROVED", f"报销单 #{c['claim_id']} 挂靠了未批准预算 #{bid}"
            used_by_budget[bid] += amt
            exp_by_account[int(bgt["account_id"])] += amt

    for bid, used in used_by_budget.items():
        planned = Decimal(str(budget_map[bid]["planned_amount"]))
        assert used <= planned, f"预算 #{bid} 已用 {used} 超出核定 {planned}"

    # 验证 Class 1 精确预算余量与 Sandbox Test #3 / #4 / #10 契约
    assert Decimal(str(budget_map[1]["planned_amount"])) - used_by_budget[1] == Decimal("350.00")
    assert Decimal(str(budget_map[2]["planned_amount"])) - used_by_budget[2] == Decimal("120.00")
    assert Decimal(str(budget_map[3]["planned_amount"])) - used_by_budget[3] == Decimal("180.00")
    assert Decimal(str(budget_map[4]["planned_amount"])) - used_by_budget[4] == Decimal("280.00")
    assert budget_map[5]["target_status"] == "PENDING"
    assert budget_map[10]["target_status"] == "PENDING"
    assert budget_map[15]["target_status"] == "PENDING"

    # 验证三班收支总账恒等式
    inc_by_account: Dict[int, Decimal] = {}
    for acc in ACCOUNTS:
        aid = int(acc["account_id"])
        inc_by_account[aid] = Decimal(str(acc["opening_amount"]))

    for b in FEE_BATCHES:
        aid = int(b["account_id"])
        paid_cnt = len(b["student_ids"]) - len(b["unpaid_remarks"])  # type: ignore[arg-type]
        inc_by_account[aid] += Decimal(paid_cnt) * Decimal(str(b["amount_per_student"]))

    assert (inc_by_account[1], exp_by_account[1], inc_by_account[1] - exp_by_account[1]) == (
        Decimal("4200.00"),
        Decimal("1970.00"),
        Decimal("2230.00"),
    )
    assert (inc_by_account[2], exp_by_account[2], inc_by_account[2] - exp_by_account[2]) == (
        Decimal("6600.00"),
        Decimal("1860.00"),
        Decimal("4740.00"),
    )
    assert (inc_by_account[3], exp_by_account[3], inc_by_account[3] - exp_by_account[3]) == (
        Decimal("5100.00"),
        Decimal("1240.00"),
        Decimal("3860.00"),
    )

    # 验证 CALL sp_confirm_fee_payment 调用总次数 === 30 + 58 + 46 === 134
    call_cnt = sql_text.count("CALL sp_confirm_fee_payment(")
    assert call_cnt == 134, f"预期 134 次 sp_confirm_fee_payment 调用，实际 {call_cnt}"


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    generated = generate_sql()
    _self_verify(generated)
    print(
        "[MOD2 PASS] mod2_finance_ledger.generate_sql() 自检通过："
        f"SQL长度={len(generated)} 字符 | 3个专户(2230.00/4740.00/3860.00) | "
        "15项预算(12批/3待) | 3个收缴批次(134笔PAID/9笔UNPAID) | 27张报销单(15核销/4驳回/8待审) | 0违禁词"
    )
