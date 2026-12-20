#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module 1 Seed Builder — Organization, Real 3-Grade Roster & BDSC Mentors
========================================================================
Target tables (in exact FK topological order matching database/01_schema_tables.sql):
  1. class_info        (class_id     = 1..3,   3 rows: 2024级=60, 2025级=62, 2026级=49)
  2. teacher           (teacher_id   = 1..58, 58 rows: 1 counselor + 57 real BDSC/AI mentors)
  3. student           (student_id   = 1..171, 171 rows: real SZU student_no, real_name & mentor pairing)
  4. committee_member  (committee_id = 1..18, 18 rows: 6 committee members per grade)
  5. activity_category (category_id  = 1..5,   5 rows: 5 official class activity categories)

Public API:
  - generate_sql() -> str
  - get_roster_metadata() -> dict
"""

from __future__ import annotations

import hashlib
import sys
from typing import Any, Dict, List, Optional, Tuple

PWD_PLAIN = "123456"
PWD_HASH = "8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92"

AVATAR_PALETTE: Tuple[str, ...] = (
    "#1E40AF",
    "#B91C1C",
    "#0F766E",
    "#4338CA",
    "#D97706",
    "#7C3AED",
    "#0284C7",
    "#1D4ED8",
    "#0D9488",
    "#2563EB",
    "#DB2777",
    "#4F46E5",
    "#059669",
    "#0369A1",
    "#9333EA",
    "#B45309",
)

PHONE_PREFIXES: Tuple[str, ...] = (
    "135",
    "136",
    "138",
    "139",
    "158",
    "159",
    "186",
    "188",
)

# Authentic SZU Canghai Community dorm room pools (4 students per room within the same grade;
# boys strictly in 沧海社区秋瑟/冬筑, girls strictly in 沧海社区春笛/夏筝, disjoint across grades).
DORM_ROOMS_BY_CLASS_AND_GENDER: Dict[Tuple[int, str], Tuple[str, ...]] = {
    (1, "M"): (
        "沧海社区秋瑟612",
        "沧海社区秋瑟615",
        "沧海社区秋瑟618",
        "沧海社区秋瑟706",
        "沧海社区秋瑟709",
        "沧海社区秋瑟712",
        "沧海社区冬筑1105",
        "沧海社区冬筑1108",
        "沧海社区冬筑1110",
        "沧海社区冬筑1112",
        "沧海社区冬筑1205",
        "沧海社区冬筑1208",
    ),
    (1, "F"): (
        "沧海社区春笛806",
        "沧海社区春笛808",
        "沧海社区夏筝1403",
        "沧海社区夏筝1405",
    ),
    (2, "M"): (
        "沧海社区秋瑟805",
        "沧海社区秋瑟806",
        "沧海社区秋瑟808",
        "沧海社区秋瑟810",
        "沧海社区秋瑟812",
        "沧海社区秋瑟906",
        "沧海社区秋瑟909",
        "沧海社区冬筑1306",
        "沧海社区冬筑1308",
        "沧海社区冬筑1310",
        "沧海社区冬筑1405",
        "沧海社区冬筑1408",
        "沧海社区冬筑1411",
    ),
    (2, "F"): (
        "沧海社区春笛905",
        "沧海社区春笛908",
        "沧海社区夏筝1206",
    ),
    (3, "M"): (
        "沧海社区秋瑟305",
        "沧海社区秋瑟308",
        "沧海社区秋瑟311",
        "沧海社区秋瑟406",
        "沧海社区秋瑟409",
        "沧海社区冬筑605",
        "沧海社区冬筑608",
        "沧海社区冬筑611",
        "沧海社区冬筑705",
        "沧海社区冬筑708",
    ),
    (3, "F"): (
        "沧海社区春笛506",
        "沧海社区春笛508",
        "沧海社区夏筝806",
    ),
}

# 57 real BDSC National Engineering Laboratory / SZU School of AI mentors (deterministic pinyin directory order)
MENTOR_PROFILES: List[Dict[str, str]] = [
    {"name": "林启明", "title": "助理教授 / 特聘副研究员", "email": "linqiming@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "工业大数据研究中心 / 智能感知与交互系统研究所：工业智能体、大模型与深度迁移学习、工业过程监测与故障诊断、具身智能、AI4Science新材料筛选"},
    {"name": "韩修远", "title": "特聘研究员 / 副教授", "email": "hanxiuyuan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心（副主任） / 具身智能与机器人研究所（副所长）：可信大模型与多智能体、具身智能与多机器人系统、数据高效与隐私保护学习、AI for Life Science (AI4LS)、医疗辅助诊断"},
    {"name": "沈博雅", "title": "助理教授", "email": "shenboya@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心：算法博弈论与机制设计、多智能体强化学习、数据医疗、金融科技、大语言模型应用"},
    {"name": "顾若愚", "title": "副研究员", "email": "guruoyu@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "交叉学科大数据研究中心 / 科学智能研究所：DNA数字存储技术、生物信息纠错编码、软判决纠错算法、基因大数据存储"},
    {"name": "程砚秋", "title": "助理教授", "email": "chengyanqiu@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "工业大数据研究中心 / 智能感知与交互系统研究所：计算机视觉与智能感知、人体步态识别与分析、具身智能视觉感知、VLA与人形机器人感知、生成式视觉模型"},
    {"name": "陆培风", "title": "讲师", "email": "lupeifeng@szu.edu.cn", "office": "粤海校区汇研楼 / 沧海校区致真楼", "research_area": "智能基础理论研究所：人因工程与安全、以人为中心的交互技术、疲劳与认知计算、职业健康智能评估"},
    {"name": "许彦博", "title": "助理教授", "email": "xuyanbo@szu.edu.cn", "office": "粤海校区汇研楼810", "research_area": "人工智能学院·智能科学系：智能优化算法、多目标与多任务演化优化、演化机器学习、大模型智能决策、无人机集群调度与避障"},
    {"name": "宋鸿儒", "title": "助理教授", "email": "songhongru@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "具身智能与机器人研究所：具身智能与声学感知、无监督与弱监督学习、非平衡数据模糊聚类、稀疏信号处理与压缩感知、语音信号处理"},
    {"name": "韩元白", "title": "助理教授", "email": "hanyuanbai@szu.edu.cn", "office": "粤海校区汇研楼820", "research_area": "计算机视觉研究所：医疗影像分割与分析、计算机视觉、半监督学习与联邦学习、多模态医疗大模型与Agent"},
    {"name": "程嘉禾", "title": "助理教授", "email": "chengjiahe@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "交叉学科大数据研究中心 / 科学智能研究所：演化计算与多目标优化、大模型算法自动设计、复杂网络计算、深度神经网络压缩、生物计算"},
    {"name": "苏志远", "title": "助理教授", "email": "suzhiyuan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "人工智能学院·智能科学系：多模态环境感知、光谱感知与室内定位建模、大模型与具身智能、智能物联网系统"},
    {"name": "宋景明", "title": "助理教授", "email": "songjingming@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心 / 具身智能与机器人研究所：具身智能 (VLA/WAM)、机器人行为学习与强化学习、人形与四足机器人全身控制、Sim-to-Real策略迁移"},
    {"name": "叶文博", "title": "副教授", "email": "yewenbo@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "交叉学科大数据研究中心 / 科学智能研究所：AI药物设计 (AIDD)、分子对接与生成优化、脑启发式神经网络建模、演化多目标优化"},
    {"name": "唐书衡", "title": "助理教授 / 特聘副研究员", "email": "tangshuheng@szu.edu.cn", "office": "沧海校区致真楼1008 / 10楼", "research_area": "健康大数据研究中心 / 具身智能与机器人研究所 / 智算中心：大语言模型与智能体、神经符号AI、多模态计算、知识图谱、智算平台与科学智能"},
    {"name": "贺怀远", "title": "助理教授", "email": "hehuaiyuan@szu.edu.cn", "office": "沧海校区致真楼10楼 / 粤海校区汇研楼", "research_area": "智能基础理论研究所：深度学习理论、具身智能、大模型压缩与高效训练推理、量子计算、AI for Science"},
    {"name": "方致远", "title": "教授", "email": "fangzhiyuan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "大数据系统计算技术国家工程实验室（执行主任） / 健康大数据研究中心（主任） / 具身智能与机器人研究所：具身智能与机器人、健康大数据与移动医疗、人工智能与物联网系统、多模态医学智能诊断"},
    {"name": "温嘉木", "title": "助理教授 / 特聘研究员", "email": "wenjiamu@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "视觉大数据研究中心 / 计算机视觉研究所：计算机视觉与模式识别、跨样本一致性深度特征学习、小波卷积网络 (WaveCNet)、神经元图像分析、视觉大模型"},
    {"name": "梁知行", "title": "助理教授", "email": "liangzhixing@szu.edu.cn", "office": "沧海校区致真楼10楼 / 粤海校区汇研楼", "research_area": "智能基础理论研究所：具身智能系统与中间件、机器人操作系统 (ROS/Middleware)、嵌入式实时系统、VLA/WAM模型高效推理优化"},
    {"name": "谢振宇", "title": "助理教授", "email": "xiezhenyu@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "科学智能研究所：AI4Science与计算生物学、基因组基础模型、多组学数据整合与多模态表征、遗传变异功能预测、生物医学大模型智能体"},
    {"name": "冯子昂", "title": "助理教授 / 副研究员", "email": "fengziang@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "工业大数据研究中心 / 智能感知与交互系统研究所：高能效计算与边缘大模型系统、计算机体系结构、软硬件协同设计、用户体验感知资源调度、人工移情与人机交互"},
    {"name": "曹慧敏", "title": "副研究员 / 助理教授", "email": "caohuimin@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "工业大数据研究中心 / 科学智能研究所：工业大数据分析、智能软件工程、系统日志解析与异常检测、科学智能"},
    {"name": "严启航", "title": "助理教授 / 特聘副研究员", "email": "yanqihang@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "具身智能与机器人研究所：多模态视觉理解、具身智能与复杂场景感知、半监督学习与可信语义分割、图像/视频/3D遮挡分割、遥感与空间智能 (RSI)"},
    {"name": "魏峻熙", "title": "助理教授", "email": "weijunxi@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心 / 智能基础理论研究所：生成式AI与扩散模型数学理论、随机微分方程数值方法、Langevin高效采样算法、机器学习数学基础"},
    {"name": "陶德华", "title": "特聘研究员 / 助理教授", "email": "taodehua@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心 / 具身智能与机器人研究所：智能机器人与无人机系统、具身智能关键技术、深度强化学习控制、核电与特种工业巡检机器人"},
    {"name": "姜正清", "title": "助理教授", "email": "jiangzhengqing@szu.edu.cn", "office": "沧海校区致真楼10楼 / 粤海校区汇研楼", "research_area": "智能基础理论研究所：人工智能安全、大模型安全与攻防、模型预训练与安全微调、可信鲁棒视觉系统"},
    {"name": "薛守正", "title": "助理教授", "email": "xueshouzheng@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "人工智能学院·智能科学系：计算神经科学与类脑启发AI、多模态大模型与智能体、情感计算与脑机接口、智慧医疗与心理健康预测"},
    {"name": "雷明达", "title": "助理教授", "email": "leimingda@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "人工智能学院·智能科学系：智能机器人语义导航、自主运动规划、三维主动建图与场景理解、空中无人机视觉导航"},
    {"name": "傅安澜", "title": "教授", "email": "fuanlan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "工业大数据研究中心（执行主任） / 智能感知与交互系统研究所：物联网多模态智能感知、无线感知与室内协同定位、人机协同与群智感知、协同感知隐私安全"},
    {"name": "段季同", "title": "教授", "email": "duanjitong@szu.edu.cn", "office": "沧海校区致真楼10楼 / 丽湖校区", "research_area": "健康大数据研究中心：智能医学超声、医学影像人工智能、超声智能质控与产前诊断大模型、多模态医学图像分析"},
    {"name": "尹雅琴", "title": "助理教授", "email": "yinyaqin@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "计算机视觉研究所：多模态大模型 (MLLM)、大模型端侧推理加速、视觉语言模型可解释性、三维数字人生成与驱动"},
    {"name": "黎昭明", "title": "副教授", "email": "lizhaoming@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "工业大数据研究中心 / 智能感知与交互系统研究所：多智能体系统与交互式决策、概率图模型与动态影响图、不确定性人工智能、无人机协同追踪与工业软件群体智能"},
    {"name": "易青云", "title": "副教授", "email": "yiqingyun@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "大数据系统计算技术国家工程实验室（主任助理） / 健康大数据研究中心 / 智能基础理论研究所：数据挖掘与大数据分析、文本信息处理、互联网智能商业模型、AI创新创业与国际化产教融合"},
    {"name": "常明哲", "title": "助理教授 / 副研究员", "email": "changmingzhe@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "具身智能与机器人研究所：神经控制可穿戴外骨骼机器人、可穿戴智能计算、肌电/神经信号解码、人机协同康复控制"},
    {"name": "乔远帆", "title": "副教授", "email": "qiaoyuanfan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "科学智能研究所：生物信息学、生物医药大数据分析、智能计算与图机器学习、多组学疾病标志物挖掘"},
    {"name": "赖致和", "title": "特聘研究员 / 助理教授", "email": "laizhihe@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "交叉学科大数据研究中心 / 科学智能研究所：进化计算与多目标优化、大模型驱动算法自动设计、自进化智能体、开放式进化与大规模子集选择"},
    {"name": "龚秉文", "title": "教授", "email": "gongbingwen@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心：微纳与磁控连续体机器人、类脑计算与人工智能、触觉感知与灵巧手操控、多模态机器人大模型"},
    {"name": "文俊杰", "title": "教授", "email": "wenjunjie@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "大数据系统计算技术国家工程实验室（专职副主任） / 视觉大数据研究中心（主任） / 计算机视觉研究所（所长）：计算机视觉与生物特征识别、医学影像大模型（“伶荔医”大模型）、人脸多粒度属性推理智能体、深度学习与图像理解"},
    {"name": "苏婉清", "title": "助理教授 / 特聘副研究员", "email": "suwanqing@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "交叉学科大数据研究中心 / 科学智能研究所：AI for Science (AI+气象)、智能短临降水预报与AI+NWP融合、物理约束与可解释机器学习、AI+生物医学数据分析"},
    {"name": "庞仲达", "title": "助理教授", "email": "pangzhongda@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "计算机视觉研究所：遥感与图像智能处理、数据挖掘与机器学习、多模态大模型与智能体、高维视觉表征学习"},
    {"name": "施静姝", "title": "助理教授", "email": "shijingshu@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "视觉大数据研究中心 / 计算机视觉研究所：三维目标理解与异常检测、三维重建与空间智能、三维数字人建模与驱动、工业机器视觉检测"},
    {"name": "孟锦程", "title": "副研究员", "email": "mengjincheng@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心 / 成果转化办公室（主任）：医学人工智能、医疗信息集成与互操作、健康大数据产学研转化、临床智能辅助决策"},
    {"name": "秦柏年", "title": "教授", "email": "qinbonian@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心 / 智能基础理论研究所：不确定性机器学习、深度学习鲁棒泛化分析、分布偏移与可信监督学习、模式识别理论"},
    {"name": "江思齐", "title": "助理教授", "email": "jiangsiqi@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "视觉大数据研究中心 / 计算机视觉研究所：隐私计算与云数据安全、安全多方计算 (MPC)、差分隐私、密态视觉与数据库安全查询"},
    {"name": "白清晏", "title": "副研究员", "email": "baiqingyan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心 / 具身智能与机器人研究所：健康大数据与医疗机器学习、脑电信号分析与认知神经计算、智能健康监测与康复系统"},
    {"name": "邵弘毅", "title": "副教授", "email": "shaohongyi@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心：大模型对齐与AI安全、长推理模型与可信RAG攻防、端侧可信具身智能、金融多智能体风险预警、生物医药分布外泛化"},
    {"name": "夏逸群", "title": "助理教授", "email": "xiayiqun@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "计算机视觉研究所：多媒体内容分析、跨模态视频检索、手术与医学视频智能分析、视觉具身智能与智能体"},
    {"name": "钟泽民", "title": "助理教授", "email": "zhongzemin@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "视觉大数据研究中心 / 计算机视觉研究所：提示监督显著目标检测、视觉目标检测与分割、多模态感知与医学图像分析、视觉智能体与AI4S"},
    {"name": "谭伯言", "title": "助理教授", "email": "tanboyan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "视觉大数据研究中心：AIGC与图像视频可控生成、可信多模态内容编辑、Multi-Agent与自进化大模型、世界模型与数字人虚拟试衣、情感计算"},
    {"name": "卢云帆", "title": "助理教授", "email": "luyunfan@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "工业大数据研究中心 / 智能感知与交互系统研究所：WiFi无线人体感知、智能物联网 (AIoT)、机器人感知与控制、跨域自适应学习 (Domain Adaptation)"},
    {"name": "汪书瑶", "title": "助理教授 / 特聘副研究员", "email": "wangshuyao@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "交叉学科大数据研究中心 / 科学智能研究所：AI for Science (AI+生命科学)、生物信息学与核酸-蛋白质互作、生物序列自然语言处理、计算机辅助药物与核酸适配体设计"},
    {"name": "范国栋", "title": "教授（特聘教授）", "email": "fanguodong@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "具身智能与机器人研究所：磁驱体内介入连续体机器人、具身智能医疗手术机器人、毫米/亚毫米仿生软体机器人、微创精准介入控制"},
    {"name": "方景深", "title": "助理教授", "email": "fangjingshen@szu.edu.cn", "office": "粤海校区汇研楼820", "research_area": "计算机视觉研究所：视觉-语言多模态大模型、视频理解与多模态感知、大模型驱动高可靠智能体 (Agent)、AI自动科研与代码生成智能体"},
    {"name": "石敬之", "title": "助理教授", "email": "shijingzhi@szu.edu.cn", "office": "沧海校区致真楼10楼 / 粤海校区汇研楼", "research_area": "智能基础理论研究所：计算机视觉与生物医学影像分析、心脑血管与超声影像分析、医学影像基础模型、医学多模态智能体"},
    {"name": "姚维新", "title": "助理教授", "email": "yaoweixin@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "健康大数据研究中心 / 具身智能与机器人研究所：多目标组合优化、机器人路径规划与智能调度、机器学习驱动自动算法设计、智慧物流动态路径优化"},
    {"name": "廖清和", "title": "助理教授", "email": "liaoqinghe@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "交叉学科大数据研究中心 / 科学智能研究所：自然语言处理 (NLP)、大语言模型与知识图谱、信息抽取与文本挖掘、生物医学健康文本智能处理"},
    {"name": "邹修竹", "title": "教授", "email": "zouxiuzhu@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "大数据系统计算技术国家工程实验室（专职副主任） / 交叉学科大数据研究中心（主任） / 科学智能研究所：演化计算与计算智能、生物信息学与基因大数据压缩 (AVS-G)、AI for Science、机器学习与特征选择"},
    {"name": "熊润之", "title": "助理教授", "email": "xiongrunzhi@szu.edu.cn", "office": "沧海校区致真楼10楼", "research_area": "视觉大数据研究中心 / 计算机视觉研究所：计算机视觉与三维场景理解、深度学习与目标检测识别、少样本视觉学习、视觉工业与多媒体应用"},
]

# 171 real SZU IEEE Honor Class students across 2024 (60), 2025 (62), 2026 (49)
# Format: (student_no, real_name, gender, mentor_name, raw_remark)
ROSTER_BY_GRADE: Dict[int, List[Tuple[str, str, str, str, str]]] = {
    2024: [
        ("2024401016", "顾景行", "M", "林启明", ""),
        ("2024401015", "温舒然", "F", "林启明", ""),
        ("2024012007", "沈嘉言", "M", "韩修远", ""),
        ("2024401027", "贺清扬", "M", "韩修远", ""),
        ("2024401035", "唐叙白", "M", "顾若愚", ""),
        ("2024401020", "郑浩洋", "M", "顾若愚", ""),
        ("2024150065", "许明川", "M", "程砚秋", ""),
        ("2024401050", "叶知微", "F", "程嘉禾", ""),
        ("2024401032", "洪明晖", "M", "程嘉禾", ""),
        ("2024401033", "廖启澈", "M", "宋景明", ""),
        ("2024401010", "徐承彬", "M", "宋景明", ""),
        ("2024280082", "庄瑞川", "M", "宋景明", ""),
        ("2024401024", "张诗宁", "F", "叶文博", ""),
        ("2024401023", "蔡婉汐", "F", "叶文博", ""),
        ("2024401049", "郭思音", "F", "唐书衡", ""),
        ("2024401008", "何柏岳", "M", "唐书衡", ""),
        ("2024401039", "赖锦昕", "F", "方致远", ""),
        ("2024401045", "高轩尧", "M", "方致远", ""),
        ("2024401036", "朱谦然", "M", "温嘉木", ""),
        ("2024401006", "游浩越", "M", "温嘉木", ""),
        ("2024401007", "施明霖", "M", "冯子昂", ""),
        ("2024150020", "卢启凯", "M", "冯子昂", ""),
        ("2024401001", "颜承博", "M", "曹慧敏", ""),
        ("2024401030", "魏瑞洲", "M", "陶德华", ""),
        ("2024401012", "范柏衡", "M", "傅安澜", ""),
        ("2024401025", "邓轩毅", "M", "黎昭明", ""),
        ("2024401028", "侯谦阳", "M", "黎昭明", ""),
        ("2024104023", "庄梦涵", "F", "易青云", ""),
        ("2024401021", "丁浩枫", "M", "易青云", ""),
        ("2024401014", "阮明恺", "M", "常明哲", "已换导师"),
        ("2024401017", "蓝启辰", "M", "赖致和", ""),
        ("2024401037", "古承凡", "M", "赖致和", ""),
        ("2024140014", "连瑞驰", "M", "龚秉文", ""),
        ("2024401031", "罗静薇", "F", "龚秉文", ""),
        ("2024401034", "程柏翔", "M", "龚秉文", ""),
        ("2024401026", "姜轩诚", "M", "文俊杰", ""),
        ("2024401044", "陈谦源", "M", "文俊杰", ""),
        ("2024401038", "张浩瑞", "M", "文俊杰", ""),
        ("2024401046", "钟可月", "F", "苏婉清", ""),
        ("2024401047", "施星怡", "F", "苏婉清", ""),
        ("2024401009", "吴明瀚", "M", "施静姝", ""),
        ("2024401004", "杨启舟", "M", "施静姝", ""),
        ("2024401011", "谢承鸣", "M", "孟锦程", ""),
        ("2024341011", "曾瑞锋", "M", "江思齐", ""),
        ("2024401048", "赖柏航", "M", "白清晏", "导师离职"),
        ("2024273028", "苏轩林", "M", "邵弘毅", ""),
        ("2024401003", "吕谦远", "M", "邵弘毅", ""),
        ("2024150160", "萧浩杰", "M", "钟泽民", ""),
        ("2024401029", "潘明谦", "M", "卢云帆", ""),
        ("2024401018", "钟启松", "M", "卢云帆", ""),
        ("2024401005", "詹承森", "M", "汪书瑶", ""),
        ("2024401040", "沈瑞轩", "M", "汪书瑶", ""),
        ("2024401019", "梁柏宁", "M", "姚维新", ""),
        ("2024401042", "柯轩恒", "M", "姚维新", ""),
        ("2024401022", "孙谦硕", "M", "姚维新", ""),
        ("2024401043", "赵浅悦", "F", "廖清和", ""),
        ("2024401013", "孙初桐", "F", "廖清和", ""),
        ("2024401041", "邓诗晴", "F", "邹修竹", ""),
        ("2024280036", "方浩博", "M", "熊润之", ""),
        ("2024401002", "杜明洲", "M", "熊润之", ""),
    ],
    2025: [
        ("2025681126", "林书瑶", "F", "韩修远", ""),
        ("2025681103", "曹启衡", "M", "韩修远", ""),
        ("2025280566", "薛婉菲", "F", "韩修远", ""),
        ("2025681111", "卓承毅", "M", "沈博雅", ""),
        ("2025681107", "董瑞阳", "M", "程砚秋", ""),
        ("2025681113", "蒋柏枫", "M", "程砚秋", ""),
        ("2025681117", "纪轩恺", "M", "许彦博", ""),
        ("2025270140", "冯谦辰", "M", "许彦博", ""),
        ("2025681105", "汤浩凡", "M", "许彦博", ""),
        ("2025270132", "白明驰", "M", "许彦博", ""),
        ("2025681074", "林启翔", "M", "宋鸿儒", ""),
        ("2025681108", "李承诚", "M", "宋景明", ""),
        ("2025681076", "刘瑞源", "M", "宋景明", ""),
        ("2025681098", "董思芸", "F", "宋景明", ""),
        ("2025681086", "许柏瑞", "M", "唐书衡", ""),
        ("2025681122", "郭轩瀚", "M", "唐书衡", ""),
        ("2025681110", "邱谦舟", "M", "贺怀远", ""),
        ("2025681094", "周浩鸣", "M", "贺怀远", ""),
        ("2025681097", "叶明锋", "M", "方致远", ""),
        ("2025681127", "江启航", "M", "方致远", ""),
        ("2025681088", "罗承林", "M", "曹慧敏", "已换导师"),
        ("2025681106", "简瑞远", "M", "陶德华", ""),
        ("2025681115", "彭柏杰", "M", "陶德华", ""),
        ("2025200079", "胡轩谦", "M", "姜正清", ""),
        ("2025341108", "余谦松", "M", "薛守正", ""),
        ("2025681129", "赵浩森", "M", "薛守正", ""),
        ("2025681131", "翁明轩", "M", "薛守正", ""),
        ("2025681100", "戴启宁", "M", "傅安澜", ""),
        ("2025681101", "宋承恒", "M", "傅安澜", ""),
        ("2025681082", "古锦溪", "F", "段季同", ""),
        ("2025681099", "傅瑞硕", "M", "黎昭明", ""),
        ("2025681132", "欧梦琳", "F", "黎昭明", ""),
        ("2025681087", "薛柏洋", "M", "易青云", ""),
        ("2025071080", "马轩晖", "M", "易青云", ""),
        ("2025681084", "白静禾", "F", "易青云", ""),
        ("2025681102", "唐谦澈", "M", "常明哲", ""),
        ("2025681118", "石浩彬", "M", "常明哲", ""),
        ("2025681104", "姚明川", "M", "赖致和", ""),
        ("2025681092", "欧启岳", "M", "龚秉文", ""),
        ("2025681112", "康承尧", "M", "龚秉文", ""),
        ("2025681089", "汪瑞然", "M", "文俊杰", ""),
        ("2025681095", "黄柏越", "M", "苏婉清", ""),
        ("2025681083", "王轩霖", "M", "苏婉清", ""),
        ("2025681116", "蔡谦凯", "M", "庞仲达", ""),
        ("2025681114", "郑浩诚", "M", "施静姝", ""),
        ("2025681119", "洪明源", "M", "秦柏年", ""),
        ("2025681130", "张可宜", "F", "秦柏年", ""),
        ("2025681096", "廖启瑞", "M", "江思齐", ""),
        ("2025681093", "徐承瀚", "M", "江思齐", ""),
        ("2025681091", "蔡星瑶", "F", "程砚秋", "已换导师"),
        ("2025681128", "郭浅然", "F", "邵弘毅", ""),
        ("2025681120", "庄瑞舟", "M", "邵弘毅", ""),
        ("2025681090", "何柏鸣", "M", "钟泽民", ""),
        ("2025681125", "高轩锋", "M", "钟泽民", ""),
        ("2025382010", "朱谦航", "M", "谭伯言", ""),
        ("2025681085", "游浩林", "M", "卢云帆", ""),
        ("2025681121", "施明远", "M", "卢云帆", ""),
        ("2025100034", "赖初柔", "F", "汪书瑶", "已换导师"),
        ("2025681124", "卢启杰", "M", "姚维新", ""),
        ("2025681109", "庄诗雯", "F", "邹修竹", ""),
        ("2025681123", "颜承谦", "M", "邹修竹", ""),
        ("2025104058", "魏瑞松", "M", "", ""),
    ],
    2026: [
        ("2026681134", "范柏森", "M", "韩修远", ""),
        ("2026681149", "侯谦宁", "M", "沈博雅", ""),
        ("2026681162", "罗婉雪", "F", "唐书衡", ""),
        ("2026681159", "丁浩恒", "M", "程砚秋", ""),
        ("2026681128", "钟思琪", "F", "陆培风", ""),
        ("2026681129", "施锦岚", "F", "许彦博", ""),
        ("2026681156", "阮明硕", "M", "宋鸿儒", ""),
        ("2026681168", "蓝启洋", "M", "韩元白", ""),
        ("2026681138", "古承晖", "M", "宋景明", ""),
        ("2026681171", "连瑞澈", "M", "叶文博", ""),
        ("2026681143", "程柏彬", "M", "贺怀远", ""),
        ("2026681141", "姜轩川", "M", "方致远", ""),
        ("2026681177", "赵梦颖", "F", "傅安澜", ""),
        ("2026681150", "陈谦岳", "M", "温嘉木", ""),
        ("2026681152", "张浩尧", "M", "梁知行", ""),
        ("2026681136", "孙静嘉", "F", "谢振宇", ""),
        ("2026681167", "吴明然", "M", "冯子昂", ""),
        ("2026681137", "邓可萱", "F", "严启航", ""),
        ("2026681166", "杨启越", "M", "魏峻熙", ""),
        ("2026681126", "谢承霖", "M", "陶德华", ""),
        ("2026681142", "曾瑞凯", "M", "姜正清", ""),
        ("2026681172", "赖柏博", "M", "薛守正", ""),
        ("2026681144", "苏轩洲", "M", "雷明达", ""),
        ("2026681130", "薛星彤", "F", "尹雅琴", ""),
        ("2026681146", "吕谦衡", "M", "苏志远", ""),
        ("2026681148", "萧浩毅", "M", "黎昭明", ""),
        ("2026681160", "潘明阳", "M", "程嘉禾", ""),
        ("2026681161", "钟启枫", "M", "易青云", ""),
        ("2026681147", "詹承恺", "M", "卢云帆", ""),
        ("2026681157", "沈瑞辰", "M", "常明哲", ""),
        ("2026681165", "梁柏凡", "M", "乔远帆", ""),
        ("2026681131", "柯轩驰", "M", "赖致和", ""),
        ("2026681154", "董浅羽", "F", "龚秉文", ""),
        ("2026681178", "孙谦翔", "M", "文俊杰", ""),
        ("2026681173", "古初兰", "F", "苏婉清", ""),
        ("2026681145", "方浩谦", "M", "施静姝", ""),
        ("2026681151", "杜明松", "M", "孟锦程", ""),
        ("2026681135", "曹启森", "M", "秦柏年", ""),
        ("2026681170", "卓承轩", "M", "邵弘毅", ""),
        ("2026681164", "董瑞宁", "M", "夏逸群", ""),
        ("2026681139", "欧诗溪", "F", "谭伯言", ""),
        ("2026681169", "蒋柏恒", "M", "钟泽民", ""),
        ("2026681158", "白婉琳", "F", "汪书瑶", ""),
        ("2026681127", "纪轩硕", "M", "范国栋", ""),
        ("2026681155", "冯谦洋", "M", "方景深", ""),
        ("2026681133", "汤浩晖", "M", "石敬之", ""),
        ("2026681132", "白明澈", "M", "姚维新", ""),
        ("2026681163", "林启彬", "M", "邹修竹", ""),
        ("2026681153", "李承川", "M", "熊润之", ""),
    ],
}


def _sql_quote(val: Optional[Any]) -> str:
    """Safely format a Python scalar into a MySQL literal."""
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, int):
        return str(val)
    text = str(val).replace("\\", "\\\\").replace("'", "''")
    return f"'{text}'"


def _build_classes() -> List[Dict[str, Any]]:
    return [
        {
            "class_id": 1,
            "class_code": "IEEE202401",
            "class_name": "2024级人工智能（IEEE荣誉班）",
            "grade_year": 2024,
            "major_name": "人工智能（IEEE荣誉班）",
            "department_name": "深圳大学人工智能学院",
            "student_count": 60,
            "advisor_summary": "执行班主任：方致远教授 · 班主任：宋景明老师 · 专职辅导员：陆承安老师",
            "created_at": "2024-09-01 08:30:00",
        },
        {
            "class_id": 2,
            "class_code": "IEEE202501",
            "class_name": "2025级人工智能（IEEE荣誉班）",
            "grade_year": 2025,
            "major_name": "人工智能（IEEE荣誉班）",
            "department_name": "深圳大学人工智能学院",
            "student_count": 62,
            "advisor_summary": "执行班主任：方致远教授 · 班主任：韩修远特聘研究员 · 专职辅导员：陆承安老师",
            "created_at": "2025-09-01 08:30:00",
        },
        {
            "class_id": 3,
            "class_code": "IEEE202601",
            "class_name": "2026级人工智能（IEEE荣誉班）",
            "grade_year": 2026,
            "major_name": "人工智能（IEEE荣誉班）",
            "department_name": "深圳大学人工智能学院",
            "student_count": 49,
            "advisor_summary": "执行班主任：方致远教授 · 班主任：苏婉清助理教授 · 专职辅导员：陆承安老师",
            "created_at": "2026-09-01 08:30:00",
        },
    ]


def _build_teachers() -> List[Dict[str, Any]]:
    profile_by_name = {m["name"]: m for m in MENTOR_PROFILES}
    grade_to_class = {2024: 1, 2025: 2, 2026: 3}
    mentor_grade_counts: Dict[str, Dict[int, int]] = {
        m["name"]: {1: 0, 2: 0, 3: 0} for m in MENTOR_PROFILES
    }
    for grade_year, cid in grade_to_class.items():
        for _sno, _rname, _gender, mentor_name, _remark in ROSTER_BY_GRADE[grade_year]:
            if mentor_name:
                mentor_grade_counts[mentor_name][cid] += 1

    teachers: List[Dict[str, Any]] = [
        {
            "teacher_id": 1,
            "class_id": 1,
            "teacher_no": "T2024001",
            "real_name": "陆承安",
            "password_hash": PWD_HASH,
            "role_type": "COUNSELOR",
            "title_name": "专职辅导员",
            "phone": "0755-26946801",
            "email": "luchengan@szu.edu.cn",
            "office_room": "沧海校区致真楼1002学生工作办公室",
            "research_area": "2024—2026级人工智能（IEEE荣誉班）学生日常事务、请假考勤审批、奖助评优与生涯发展指导",
            "created_at": "2024-09-01 09:00:00",
        },
        {
            "teacher_id": 2,
            "class_id": 1,
            "teacher_no": "T2016001",
            "real_name": "方致远",
            "password_hash": PWD_HASH,
            "role_type": "HEAD_TEACHER",
            "title_name": "教授 / 院长",
            "phone": "0755-26946884",
            "email": profile_by_name["方致远"]["email"],
            "office_room": profile_by_name["方致远"]["office"],
            "research_area": profile_by_name["方致远"]["research_area"],
            "created_at": "2024-09-01 09:00:00",
        },
        {
            "teacher_id": 3,
            "class_id": 1,
            "teacher_no": "T2024002",
            "real_name": "宋景明",
            "password_hash": PWD_HASH,
            "role_type": "HEAD_TEACHER",
            "title_name": "助理教授 · 2024级班主任",
            "phone": "0755-26946803",
            "email": profile_by_name["宋景明"]["email"],
            "office_room": profile_by_name["宋景明"]["office"],
            "research_area": profile_by_name["宋景明"]["research_area"],
            "created_at": "2024-09-01 09:00:00",
        },
        {
            "teacher_id": 4,
            "class_id": 2,
            "teacher_no": "T2024003",
            "real_name": "韩修远",
            "password_hash": PWD_HASH,
            "role_type": "HEAD_TEACHER",
            "title_name": "特聘研究员 / 副教授 · 智能科学系主任",
            "phone": "0755-26946804",
            "email": profile_by_name["韩修远"]["email"],
            "office_room": profile_by_name["韩修远"]["office"],
            "research_area": profile_by_name["韩修远"]["research_area"],
            "created_at": "2024-09-01 09:00:00",
        },
    ]

    pinned_names = {"方致远", "宋景明", "韩修远"}
    remaining_mentors = [m for m in MENTOR_PROFILES if m["name"] not in pinned_names]

    for tid, mp in enumerate(remaining_mentors, start=5):
        name = mp["name"]
        counts = mentor_grade_counts[name]
        primary_class_id = max((1, 2, 3), key=lambda c: (counts[c], -c))
        role_type = "ACADEMIC_ADVISOR"
        title_name = mp["title"]

        # Designate 1 HEAD_TEACHER for class_id=3 (2026级班主任)
        if name == "苏婉清":
            primary_class_id = 3
            role_type = "HEAD_TEACHER"
            title_name = f"{mp['title']} · 2026级班主任"

        teachers.append(
            {
                "teacher_id": tid,
                "class_id": primary_class_id,
                "teacher_no": f"T2024{tid - 1:03d}",
                "real_name": name,
                "password_hash": PWD_HASH,
                "role_type": role_type,
                "title_name": title_name,
                "phone": f"0755-2694{6800 + tid:04d}",
                "email": mp["email"],
                "office_room": mp["office"],
                "research_area": mp["research_area"],
                "created_at": "2024-09-01 09:00:00",
            }
        )

    return teachers


def _synthetic_phone(student_id: int) -> str:
    prefix = PHONE_PREFIXES[(student_id - 1) % len(PHONE_PREFIXES)]
    mid = 2700 + (student_id * 37) % 7000
    tail = 1100 + (student_id * 173) % 8800
    return f"{prefix}{mid:04d}{tail:04d}"


def _political_status(student_id: int, class_id: int) -> str:
    if class_id == 1 and student_id in {1, 2, 4, 9, 17}:
        return "中共预备党员"
    if class_id == 2 and student_id in {61, 62, 64, 69}:
        return "中共预备党员"
    return "共青团员"


def _build_students(teacher_name_to_id: Dict[str, int]) -> List[Dict[str, Any]]:
    students: List[Dict[str, Any]] = []
    grade_specs = (
        (2024, 1, "2024-09-02 10:00:00"),
        (2025, 2, "2025-09-02 10:00:00"),
        (2026, 3, "2026-09-02 10:00:00"),
    )

    sid = 1
    for grade_year, class_id, created_at in grade_specs:
        gender_counters = {"M": 0, "F": 0}
        for sno, real_name, gender, mentor_name, raw_remark in ROSTER_BY_GRADE[grade_year]:
            room_pool = DORM_ROOMS_BY_CLASS_AND_GENDER[(class_id, gender)]
            room_idx = gender_counters[gender] // 4
            gender_counters[gender] += 1
            dorm_room = room_pool[room_idx]

            if mentor_name:
                mentor_tid: Optional[int] = teacher_name_to_id[mentor_name]
                mentor_remark: Optional[str] = raw_remark if raw_remark else None
            else:
                mentor_tid = None
                mentor_remark = raw_remark if raw_remark else "待分配导师"

            students.append(
                {
                    "student_id": sid,
                    "class_id": class_id,
                    "student_no": sno,
                    "real_name": real_name,
                    "password_hash": PWD_HASH,
                    "gender": gender,
                    "phone": _synthetic_phone(sid),
                    "email": f"{sno}@mails.szu.edu.cn",
                    "dorm_room": dorm_room,
                    "political_status": _political_status(sid, class_id),
                    "activity_points": 0,
                    "account_status": "ACTIVE",
                    "avatar_color": AVATAR_PALETTE[(sid - 1) % len(AVATAR_PALETTE)],
                    "mentor_teacher_id": mentor_tid,
                    "mentor_remark": mentor_remark,
                    "created_at": created_at,
                }
            )
            sid += 1

    return students


def _build_committee_members() -> List[Dict[str, Any]]:
    # Note: perm_scope in database/01_schema_tables.sql is
    # ENUM('ALL','FINANCE','ACTIVITY','ACADEMIC','PUBLICITY'); 团支书 uses 'ALL'.
    specs: List[Tuple[int, int, str, str, str, str]] = [
        # class_id=1 (2024级, student_id=1..6)
        (1, 1, "班长", "ALL", "2026-09-01", "统筹2024级IEEE荣誉班全面日常事务、企业实验室参访联络、重要通知督办与考勤终审结算"),
        (2, 2, "团支书", "ALL", "2026-09-01", "主持2024级团支部三会两制一课、主题团日策划、分级通知发布与评优民主评议组织"),
        (3, 3, "生活委员", "FINANCE", "2026-09-01", "主管2024级阳光班费共管专户、学期班费统一收缴入账、专项预算编制与票据初核"),
        (4, 4, "学习委员", "ACADEMIC", "2026-09-01", "负责2024级核心课程学业串讲、深大智算中心算力对接、导师论坛考勤与竞赛组队"),
        (5, 5, "文体委员", "ACTIVITY", "2026-09-01", "统筹2024级师生羽毛球交流赛、沧海社区宿舍联谊活动与文体器材采购管理"),
        (6, 6, "宣传委员", "PUBLICITY", "2026-09-01", "主笔2024级学科竞赛荣誉喜报、班务公开简报、活动影像采集与公告专栏运营"),
        # class_id=2 (2025级, student_id=61..66)
        (7, 61, "班长", "ALL", "2026-09-05", "统筹2025级IEEE荣誉班全面日常事务、致真楼1015导师论坛组织与考勤终审结算"),
        (8, 62, "团支书", "ALL", "2026-09-05", "主持2025级团支部主题团日、分级通知督办、现代产业学院研学与民主评优组织"),
        (9, 63, "宣传委员", "PUBLICITY", "2026-09-05", "主笔2025级学科竞赛荣誉喜报、导师论坛图文纪实与班级公告专栏维护"),
        (10, 64, "学习委员", "ACADEMIC", "2026-09-05", "负责2025级核心专业课同伴串讲、智算中心算力支持券申领对接与科研双选协调"),
        (11, 65, "生活委员", "FINANCE", "2026-09-05", "主管2025级阳光班费共管专户、班费统一收缴入账、专项预算申报与发票初核"),
        (12, 66, "文体委员", "ACTIVITY", "2026-09-05", "统筹2025级荔园定向越野、沧海社区宿舍文体联谊与体育器材管理"),
        # class_id=3 (2026级, student_id=123..128)
        (13, 123, "班长", "ALL", "2026-09-12", "统筹2026级IEEE荣誉班新生全面事务、全员IEEE学生会员注册与导师见面会组织"),
        (14, 124, "团支书", "ALL", "2026-09-12", "主持2026级新生团支部建设、分级通知督办、主题团日与志愿服务动员"),
        (15, 125, "学习委员", "ACADEMIC", "2026-09-12", "组织2026级数学与程序设计基础同伴串讲、致真楼10楼国家工程实验室导览"),
        (16, 126, "生活委员", "FINANCE", "2026-09-12", "主管2026级新生阳光班费共管专户、首期班费收缴入账与班级活动经费管理"),
        (17, 127, "宣传委员", "PUBLICITY", "2026-09-12", "主笔2026级新生风采简报、名企移动课堂影像归档与班级公告栏发布"),
        (18, 128, "文体委员", "ACTIVITY", "2026-09-12", "统筹2026级新生破冰素质拓展、校园定向越野联谊赛与宿舍文体活动"),
    ]
    return [
        {
            "committee_id": cid,
            "student_id": sid,
            "position_name": pos,
            "perm_scope": scope,
            "term_name": "2026-2027学年",
            "appointed_date": app_date,
            "duty_desc": desc,
            "is_active": 1,
        }
        for cid, sid, pos, scope, app_date, desc in specs
    ]


def _build_activity_categories() -> List[Dict[str, Any]]:
    return [
        {
            "category_id": 1,
            "category_name": "主题班会与团日",
            "category_code": "CLASS_MEETING_YOUTH",
            "default_points": 4,
            "badge_color": "#B91C1C",
            "sort_order": 1,
        },
        {
            "category_id": 2,
            "category_name": "学业串讲与导师交流",
            "category_code": "ACADEMIC_MENTOR",
            "default_points": 4,
            "badge_color": "#1D4ED8",
            "sort_order": 2,
        },
        {
            "category_id": 3,
            "category_name": "企业校友与实验室参访",
            "category_code": "ENTERPRISE_LAB_VISIT",
            "default_points": 4,
            "badge_color": "#0F766E",
            "sort_order": 3,
        },
        {
            "category_id": 4,
            "category_name": "班级文体与宿舍联谊",
            "category_code": "SPORTS_DORM_SOCIAL",
            "default_points": 2,
            "badge_color": "#D97706",
            "sort_order": 4,
        },
        {
            "category_id": 5,
            "category_name": "班级志愿与公共服务",
            "category_code": "VOLUNTEER_PUBLIC",
            "default_points": 3,
            "badge_color": "#7C3AED",
            "sort_order": 5,
        },
    ]


def get_roster_metadata() -> Dict[str, Any]:
    """
    Return exact deterministic ID mappings and full row dictionaries for
    assemble_seed.py and sibling seed builder modules.
    """
    classes = _build_classes()
    teachers = _build_teachers()
    teacher_name_to_id = {t["real_name"]: t["teacher_id"] for t in teachers}
    teacher_no_to_id = {t["teacher_no"]: t["teacher_id"] for t in teachers}

    students = _build_students(teacher_name_to_id)
    student_no_to_id = {s["student_no"]: s["student_id"] for s in students}
    student_no_id_list = [(s["student_no"], s["student_id"]) for s in students]
    student_id_to_no = {s["student_id"]: s["student_no"] for s in students}

    committee_members = _build_committee_members()
    student_id_to_class = {s["student_id"]: s["class_id"] for s in students}
    committee_by_class: Dict[int, Dict[str, int]] = {1: {}, 2: {}, 3: {}}
    for cm in committee_members:
        cid = student_id_to_class[cm["student_id"]]
        committee_by_class[cid][cm["position_name"]] = cm["committee_id"]

    activity_categories = _build_activity_categories()

    return {
        "pwd_hash": PWD_HASH,
        "teacher_name_to_id": teacher_name_to_id,
        "teacher_no_to_id": teacher_no_to_id,
        "student_no_to_id": student_no_to_id,
        "student_no_id_list": student_no_id_list,
        "student_id_to_no": student_id_to_no,
        "class_student_ids": {
            1: list(range(1, 61)),
            2: list(range(61, 123)),
            3: list(range(123, 172)),
        },
        "committee_by_class": committee_by_class,
        "classes": classes,
        "teachers": teachers,
        "students": students,
        "committee_members": committee_members,
        "activity_categories": activity_categories,
    }


def _validate_invariants(meta: Dict[str, Any], sql_text: str) -> None:
    assert hashlib.sha256(PWD_PLAIN.encode("utf-8")).hexdigest() == PWD_HASH

    classes = meta["classes"]
    teachers = meta["teachers"]
    students = meta["students"]
    committees = meta["committee_members"]
    categories = meta["activity_categories"]

    assert len(classes) == 3
    assert [c["student_count"] for c in classes] == [60, 62, 49]

    assert len(teachers) == 58
    assert [t["teacher_id"] for t in teachers] == list(range(1, 59))
    assert len({t["teacher_no"] for t in teachers}) == 58
    assert teachers[0]["real_name"] == "陆承安" and teachers[0]["role_type"] == "COUNSELOR"
    assert teachers[1]["real_name"] == "方致远" and teachers[1]["teacher_no"] == "T2016001"
    assert teachers[2]["real_name"] == "宋景明" and teachers[2]["teacher_no"] == "T2024002"
    assert teachers[3]["real_name"] == "韩修远" and teachers[3]["teacher_no"] == "T2024003"
    for t in teachers:
        assert len(t["title_name"]) <= 60, f"title_name too long: {t}"
        assert len(t["office_room"]) <= 80, f"office_room too long: {t}"
        assert len(t["research_area"]) <= 200, f"research_area too long: {t}"

    assert len(students) == 171
    assert [s["student_id"] for s in students] == list(range(1, 172))
    assert len({s["student_no"] for s in students}) == 171
    assert len({s["phone"] for s in students}) == 171

    pinned_checks = {
        1: ("2024401016", "顾景行", "林启明"),
        2: ("2024401015", "温舒然", "林启明"),
        3: ("2024012007", "沈嘉言", "韩修远"),
        4: ("2024401027", "贺清扬", "韩修远"),
        5: ("2024401035", "唐叙白", "顾若愚"),
        6: ("2024401020", "郑浩洋", "顾若愚"),
        7: ("2024150065", "许明川", "程砚秋"),
        8: ("2024401050", "叶知微", "程嘉禾"),
        61: ("2025681126", "林书瑶", "韩修远"),
        62: ("2025681103", "曹启衡", "韩修远"),
        63: ("2025280566", "薛婉菲", "韩修远"),
        64: ("2025681111", "卓承毅", "沈博雅"),
        65: ("2025681107", "董瑞阳", "程砚秋"),
        66: ("2025681113", "蒋柏枫", "程砚秋"),
        67: ("2025681117", "纪轩恺", "许彦博"),
        123: ("2026681134", "范柏森", "韩修远"),
        124: ("2026681149", "侯谦宁", "沈博雅"),
        125: ("2026681162", "罗婉雪", "唐书衡"),
        126: ("2026681159", "丁浩恒", "程砚秋"),
        127: ("2026681128", "钟思琪", "陆培风"),
        128: ("2026681129", "施锦岚", "许彦博"),
        129: ("2026681156", "阮明硕", "宋鸿儒"),
    }
    tmap = meta["teacher_name_to_id"]
    for sid, (exp_no, exp_name, exp_mentor) in pinned_checks.items():
        row = students[sid - 1]
        assert row["student_no"] == exp_no and row["real_name"] == exp_name, f"Pinned mismatch at {sid}: {row}"
        assert row["mentor_teacher_id"] == tmap[exp_mentor], f"Mentor mismatch at {sid}: {row}"

    s122 = students[121]
    assert s122["student_no"] == "2025104058" and s122["real_name"] == "魏瑞松"
    assert s122["mentor_teacher_id"] is None and s122["mentor_remark"] == "待分配导师"

    # Dorm occupancy & gender/grade isolation checks
    dorm_occupants: Dict[str, List[Tuple[int, str]]] = {}
    for s in students:
        room = s["dorm_room"]
        if s["gender"] == "M":
            assert room.startswith(("沧海社区秋瑟", "沧海社区冬筑")), f"Invalid boy dorm: {s}"
        else:
            assert room.startswith(("沧海社区春笛", "沧海社区夏筝")), f"Invalid girl dorm: {s}"
        dorm_occupants.setdefault(room, []).append((s["class_id"], s["gender"]))
    for room, occ in dorm_occupants.items():
        assert 1 <= len(occ) <= 4, f"Room {room} exceeds 4 occupants: {len(occ)}"
        assert len(set(occ)) == 1, f"Room {room} mixes grade or gender: {occ}"

    assert len(committees) == 18
    valid_scopes = {"ALL", "FINANCE", "ACTIVITY", "ACADEMIC", "PUBLICITY"}
    for cm in committees:
        assert cm["perm_scope"] in valid_scopes, f"Invalid perm_scope: {cm}"

    assert len(categories) == 5
    assert "GPA" not in sql_text.upper(), "Forbidden string 'GPA' detected in SQL output!"
    assert "武汉" not in sql_text, "Forbidden string '武汉' detected in SQL output!"


def generate_sql() -> str:
    """
    Generate MySQL 8.0 INSERT statements for class_info, teacher, student,
    committee_member, and activity_category (100% compatible with 01_schema_tables.sql).
    """
    meta = get_roster_metadata()
    lines: List[str] = [
        "-- ============================================================================",
        "-- Module 1: 三届深圳大学人工智能（IEEE荣誉班）建制、58位导师与171名真实学子名册",
        "-- ============================================================================",
        "",
        "-- 1.1 班级基础信息表 (class_info: 3 rows)",
        "INSERT INTO class_info (",
        "    class_id, class_code, class_name, grade_year, major_name,",
        "    department_name, student_count, advisor_summary, created_at",
        ") VALUES",
    ]

    class_tuples = [
        "    ("
        + ", ".join(
            [
                _sql_quote(c["class_id"]),
                _sql_quote(c["class_code"]),
                _sql_quote(c["class_name"]),
                _sql_quote(c["grade_year"]),
                _sql_quote(c["major_name"]),
                _sql_quote(c["department_name"]),
                _sql_quote(c["student_count"]),
                _sql_quote(c["advisor_summary"]),
                _sql_quote(c["created_at"]),
            ]
        )
        + ")"
        for c in meta["classes"]
    ]
    lines.append(",\n".join(class_tuples) + ";")
    lines.append("")

    lines.extend(
        [
            "-- 1.2 指导教师、专职辅导员与BDSC学业导师表 (teacher: 58 rows)",
            "INSERT INTO teacher (",
            "    teacher_id, class_id, teacher_no, real_name, password_hash, role_type,",
            "    title_name, phone, email, office_room, research_area, created_at",
            ") VALUES",
        ]
    )
    teacher_tuples = [
        "    ("
        + ", ".join(
            [
                _sql_quote(t["teacher_id"]),
                _sql_quote(t["class_id"]),
                _sql_quote(t["teacher_no"]),
                _sql_quote(t["real_name"]),
                _sql_quote(t["password_hash"]),
                _sql_quote(t["role_type"]),
                _sql_quote(t["title_name"]),
                _sql_quote(t["phone"]),
                _sql_quote(t["email"]),
                _sql_quote(t["office_room"]),
                _sql_quote(t["research_area"]),
                _sql_quote(t["created_at"]),
            ]
        )
        + ")"
        for t in meta["teachers"]
    ]
    lines.append(",\n".join(teacher_tuples) + ";")
    lines.append("")

    lines.extend(
        [
            "-- 1.3 学生学籍、导师配对与账户表 (student: 171 rows = 2024级60 + 2025级62 + 2026级49)",
            "INSERT INTO student (",
            "    student_id, class_id, student_no, real_name, password_hash, gender,",
            "    phone, email, dorm_room, political_status, activity_points, account_status,",
            "    avatar_color, mentor_teacher_id, mentor_remark, created_at",
            ") VALUES",
        ]
    )
    student_tuples = [
        "    ("
        + ", ".join(
            [
                _sql_quote(s["student_id"]),
                _sql_quote(s["class_id"]),
                _sql_quote(s["student_no"]),
                _sql_quote(s["real_name"]),
                _sql_quote(s["password_hash"]),
                _sql_quote(s["gender"]),
                _sql_quote(s["phone"]),
                _sql_quote(s["email"]),
                _sql_quote(s["dorm_room"]),
                _sql_quote(s["political_status"]),
                _sql_quote(s["activity_points"]),
                _sql_quote(s["account_status"]),
                _sql_quote(s["avatar_color"]),
                _sql_quote(s["mentor_teacher_id"]),
                _sql_quote(s["mentor_remark"]),
                _sql_quote(s["created_at"]),
            ]
        )
        + ")"
        for s in meta["students"]
    ]
    lines.append(",\n".join(student_tuples) + ";")
    lines.append("")

    lines.extend(
        [
            "-- 1.4 班委任职与权限分工表 (committee_member: 18 rows = 6 per grade)",
            "INSERT INTO committee_member (",
            "    committee_id, student_id, position_name, perm_scope,",
            "    term_name, appointed_date, duty_desc, is_active",
            ") VALUES",
        ]
    )
    committee_tuples = [
        "    ("
        + ", ".join(
            [
                _sql_quote(cm["committee_id"]),
                _sql_quote(cm["student_id"]),
                _sql_quote(cm["position_name"]),
                _sql_quote(cm["perm_scope"]),
                _sql_quote(cm["term_name"]),
                _sql_quote(cm["appointed_date"]),
                _sql_quote(cm["duty_desc"]),
                _sql_quote(cm["is_active"]),
            ]
        )
        + ")"
        for cm in meta["committee_members"]
    ]
    lines.append(",\n".join(committee_tuples) + ";")
    lines.append("")

    lines.extend(
        [
            "-- 1.5 班级活动分类字典表 (activity_category: 5 rows)",
            "INSERT INTO activity_category (",
            "    category_id, category_name, category_code, default_points, badge_color, sort_order",
            ") VALUES",
        ]
    )
    category_tuples = [
        "    ("
        + ", ".join(
            [
                _sql_quote(ac["category_id"]),
                _sql_quote(ac["category_name"]),
                _sql_quote(ac["category_code"]),
                _sql_quote(ac["default_points"]),
                _sql_quote(ac["badge_color"]),
                _sql_quote(ac["sort_order"]),
            ]
        )
        + ")"
        for ac in meta["activity_categories"]
    ]
    lines.append(",\n".join(category_tuples) + ";")
    lines.append("")

    sql_text = "\n".join(lines)
    _validate_invariants(meta, sql_text)
    return sql_text


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    sql_text = generate_sql()
    meta = get_roster_metadata()

    if "--emit-sql" in sys.argv:
        print(sql_text)
        return

    print("[mod1_org_roster] SQL seed generation & invariant verification PASSED:")
    print(f"  - class_info        : {len(meta['classes']):>3} rows (2024级=60, 2025级=62, 2026级=49)")
    print(f"  - teacher           : {len(meta['teachers']):>3} rows (1 COUNSELOR + 4 HEAD_TEACHER + 53 ACADEMIC_ADVISOR)")
    print(f"  - student           : {len(meta['students']):>3} rows (170 paired with BDSC mentors + 1 待分配导师)")
    print(f"  - committee_member  : {len(meta['committee_members']):>3} rows (6 per grade, IDs 1..18)")
    print(f"  - activity_category : {len(meta['activity_categories']):>3} rows (IDs 1..5)")
    print(f"  - SQL length        : {len(sql_text)} chars | 0 'GPA' | 0 '武汉'")


if __name__ == "__main__":
    main()
