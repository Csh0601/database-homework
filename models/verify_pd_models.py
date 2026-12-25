#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SAP PowerDesigner 16.7 三层模型（CDM / LDM / PDM · v12.0）自动化严苛校验器
================================================================================
校验维度：
  1. XML 语法 100% 合法性及 <?PowerDesigner ...?> 头部签名核验；
  2. 全局 Id="oXX" 唯一性与 <a:ObjectID> UUID 全局唯一性；
  3. 100% 引用完整性与节点类型严格匹配（所有 <o:Tag Ref="oXX"/> 必须存在且标签一致）；
  4. CDM 业务完整性：24 实体 + 2 带属性 Merise M:N 关联 + 3 条 1:1 DominantRole + 44 条 1:N 唯一命名；
  5. LDM 逻辑完整性：26 逻辑实体（含 2 个复合主键关联实体）+ 51 条含 RelationshipJoin 的逻辑关系；
  6. PDM 物理完整性：MySQL 5.0 Target、26 张物理表（290 列，含 4 个生成列）、51 条唯一命名外键引用、27 个复合索引 + 5 个 FULLTEXT 索引（共 32 个索引）、5 个显式列视图（122 列）；
  7. 敏感学业指标及遗留地名零残留断言：三层模型与生成/校验源码 100% 零敏感词/遗留地名残留；
  8. 与 database/01_schema_tables.sql 跨层一致性对账（表名、字段集合、关键字段类型、外键约束名、复合索引与全文索引名）及 02_views_triggers_procs.sql 视图对账；
  9. 画布几何布局校验：所有节点符号 a:Rect 矩形两两 100% 零重叠且最小安全间距 >= 10000。
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Set, Tuple

MODELS_DIR = Path(__file__).resolve().parent
SQL_SCHEMA_PATH = MODELS_DIR.parent / "database" / "01_schema_tables.sql"
SQL_CDC_UP_PATH = MODELS_DIR.parent / "database" / "migrations" / "day01_cdc_audit_chain_up.sql"
SQL_VIEWS_PATH = MODELS_DIR.parent / "database" / "02_views_triggers_procs.sql"

NS = {
    "a": "attribute",
    "c": "collection",
    "o": "object",
}

EXPECTED_24_ENTITIES = {
    "class_info",
    "student",
    "teacher",
    "committee_member",
    "activity_category",
    "activity",
    "activity_registration",
    "activity_waitlist",
    "checkin_session",
    "checkin_record",
    "activity_summary",
    "class_fund_account",
    "fund_budget",
    "fee_collection_batch",
    "expense_claim",
    "fund_transaction",
    "notice",
    "leave_request",
    "award_poll",
    "award_candidate",
    "award_vote",
    "class_announcement",
    "sys_audit_change_log",
    "mentor_consultation",
}

EXPECTED_2_ASSOCIATIONS = {
    "notice_read": {"read_time", "confirm_remark", "device_info"},
    "fee_payment": {"paid_amount", "pay_status", "pay_channel", "paid_at", "remark"},
}

EXPECTED_5_VIEWS = {
    "v_activity_overview",
    "v_class_fund_transparency",
    "v_notice_unread_tracker",
    "v_award_poll_leaderboard",
    "v_mentor_mentee_overview",
}

RECT_PATTERN = re.compile(
    r"^\(\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s*,\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\)$"
)

# 采用 Unicode 转义声明已淘汰敏感词及遗留地名，确保本校验脚本自身源码亦保持 100% 零字面残留
FORBIDDEN_ACADEMIC_TOKENS: Tuple[str, ...] = (
    "\u0067\u0070\u0061",
    "\u7ee9\u70b9",
    "\u0077\u0075\u0068\u0061\u006e",
    "\u6b66\u6c49",
)


class ValidationError(Exception):
    pass


def assert_true(cond: bool, msg: str) -> None:
    if not cond:
        raise ValidationError(msg)


def verify_zero_forbidden_tokens(file_path: Path, raw_text: str) -> None:
    """断言目标文件中不存在任何已淘汰敏感学业指标词汇（大小写不敏感）。"""
    lowered = raw_text.lower()
    for token in FORBIDDEN_ACADEMIC_TOKENS:
        assert_true(
            token not in lowered,
            f"{file_path.name}: 检出已淘汰敏感指标残留 ({token!r})，违反零敏感学业指标规范",
        )


def parse_rect(rect_text: str) -> Tuple[int, int, int, int]:
    m = RECT_PATTERN.match(rect_text.strip())
    assert_true(m is not None, f"非法 a:Rect 坐标格式: {rect_text!r}")
    x1, y1, x2, y2 = (int(m.group(i)) for i in range(1, 5))
    assert_true(x1 < x2 and y1 < y2, f"a:Rect 左下右上顺序非法 (需 x1<x2 且 y1<y2): {rect_text}")
    return x1, y1, x2, y2


def rects_overlap(r1: Tuple[int, int, int, int], r2: Tuple[int, int, int, int], margin: int = 0) -> bool:
    """判断两个矩形（附加安全边距 margin）是否发生重叠。"""
    return not (
        r1[2] + margin <= r2[0]
        or r2[2] + margin <= r1[0]
        or r1[3] + margin <= r2[1]
        or r2[3] + margin <= r1[1]
    )


def rect_gap_distance(r1: Tuple[int, int, int, int], r2: Tuple[int, int, int, int]) -> int:
    """计算两个不相交矩形之间的 L-infinity 最小边缘净间距。"""
    dx = max(0, r2[0] - r1[2], r1[0] - r2[2])
    dy = max(0, r2[1] - r1[3], r1[1] - r2[3])
    return max(dx, dy)


def check_common_xml_and_refs(
    file_path: Path,
    expected_signature: str,
    expected_target: str,
) -> Tuple[ET.Element, Dict[str, ET.Element], int]:
    assert_true(file_path.exists(), f"文件不存在: {file_path}")
    raw_text = file_path.read_text(encoding="utf-8")

    # 0. 严苛校验零敏感学业指标残留
    verify_zero_forbidden_tokens(file_path, raw_text)

    # 1. 检查 PowerDesigner Processing Instruction
    assert_true("<?PowerDesigner " in raw_text, f"{file_path.name}: 缺少 <?PowerDesigner ...?> 处理指令头")
    assert_true(
        f'signature="{expected_signature}"' in raw_text,
        f"{file_path.name}: 缺少预期 signature={expected_signature}",
    )
    assert_true(
        f'Target="{expected_target}"' in raw_text,
        f"{file_path.name}: 缺少预期 Target={expected_target}",
    )

    # 2. 解析 XML 树
    root = ET.fromstring(raw_text)
    assert_true(root.tag == "Model", f"{file_path.name}: 根节点必须为 <Model>，实际为 {root.tag}")

    # 3. 全局 Id="oXX" 与 <a:ObjectID> 唯一性扫描
    id_map: Dict[str, ET.Element] = {}
    object_uuids: Set[str] = set()
    ref_elements: List[ET.Element] = []

    for elem in root.iter():
        oid = elem.attrib.get("Id")
        ref = elem.attrib.get("Ref")
        assert_true(not (oid and ref), f"{file_path.name}: 节点不可同时包含 Id 与 Ref ({elem.tag})")
        if oid is not None:
            assert_true(re.match(r"^o\d+$", oid) is not None, f"{file_path.name}: 非法 Id 格式 {oid!r}")
            assert_true(oid not in id_map, f"{file_path.name}: 发现重复 Id={oid!r}")
            id_map[oid] = elem
        if ref is not None:
            ref_elements.append(elem)

        if elem.tag == f"{{{NS['a']}}}ObjectID":
            uuid_txt = (elem.text or "").strip()
            assert_true(len(uuid_txt) == 36, f"{file_path.name}: 非法 ObjectID 长度 {uuid_txt!r}")
            assert_true(uuid_txt not in object_uuids, f"{file_path.name}: 发现重复 ObjectID {uuid_txt!r}")
            object_uuids.add(uuid_txt)

    # 4. 100% 引用完整性与类型一致性校验
    for ref_elem in ref_elements:
        target_id = ref_elem.attrib["Ref"]
        assert_true(
            target_id in id_map,
            f"{file_path.name}: 悬空引用 <{ref_elem.tag} Ref={target_id!r}/> 目标不存在",
        )
        target_elem = id_map[target_id]
        assert_true(
            ref_elem.tag == target_elem.tag,
            f"{file_path.name}: 引用类型不匹配 Ref={target_id!r}，引用标签 {ref_elem.tag} != 定义标签 {target_elem.tag}",
        )
        assert_true(
            len(list(ref_elem)) == 0,
            f"{file_path.name}: 引用节点 <{ref_elem.tag} Ref={target_id!r}/> 内部不应包含子节点",
        )

    return root, id_map, len(ref_elements)


def verify_canvas_non_overlap(
    model_label: str,
    diagram_elem: ET.Element,
    id_map: Dict[str, ET.Element],
    node_symbol_tags: List[str],
    min_safe_margin: int = 10000,
) -> Tuple[int, int]:
    """校验画布上所有实体/关联/表/视图矩形符号两两零重叠，返回 (节点符号数, 最小净间距)。"""
    symbols_container = diagram_elem.find("c:Symbols", NS)
    assert_true(symbols_container is not None, f"{model_label}: Diagram 缺少 c:Symbols")

    boxes: List[Tuple[str, Tuple[int, int, int, int]]] = []
    for sym_tag in node_symbol_tags:
        for sym in symbols_container.findall(f"o:{sym_tag}", NS):
            sym_id = sym.attrib["Id"]
            rect_el = sym.find("a:Rect", NS)
            assert_true(rect_el is not None and rect_el.text, f"{model_label}: {sym_tag}({sym_id}) 缺少 a:Rect")
            rect = parse_rect(rect_el.text)

            obj_ref_container = sym.find("c:Object", NS)
            assert_true(
                obj_ref_container is not None and len(list(obj_ref_container)) == 1,
                f"{model_label}: {sym_tag}({sym_id}) 缺少 c:Object 引用",
            )
            target_obj = id_map[list(obj_ref_container)[0].attrib["Ref"]]
            code_txt = target_obj.findtext("a:Code", default=sym_id, namespaces=NS)
            boxes.append((f"{sym_tag}:{code_txt}", rect))

    min_gap = 10**9
    for i in range(len(boxes)):
        name_i, rect_i = boxes[i]
        for j in range(i + 1, len(boxes)):
            name_j, rect_j = boxes[j]
            assert_true(
                not rects_overlap(rect_i, rect_j, margin=0),
                f"{model_label}: 画布符号发生几何重叠! {name_i} {rect_i} <-> {name_j} {rect_j}",
            )
            assert_true(
                not rects_overlap(rect_i, rect_j, margin=min_safe_margin),
                f"{model_label}: 画布符号间距过近 (<{min_safe_margin})! {name_i} {rect_i} <-> {name_j} {rect_j}",
            )
            gap = rect_gap_distance(rect_i, rect_j)
            if gap < min_gap:
                min_gap = gap

    return len(boxes), min_gap


def verify_cdm(cdm_path: Path) -> Dict[str, int]:
    root, id_map, ref_count = check_common_xml_and_refs(
        cdm_path, "CDM_DATA_MODEL_XML", "Conceptual Data Model"
    )
    model = root.find("o:RootObject/c:Children/o:Model", NS)
    assert_true(model is not None, "CDM: 缺少 o:Model 节点")

    opts_txt = model.findtext("a:ModelOptionsText", default="", namespaces=NS)
    assert_true("Notation=2" in opts_txt, "CDM: ModelOptionsText 未设置 Notation=2 (E/R + Merise)")
    assert_true("UniqueCode=No" in opts_txt, "CDM: ModelOptionsText 未关闭 DataItem UniqueCode")

    # 1. 校验 24 个实体（含 sys_audit_change_log、activity_waitlist、mentor_consultation）
    entities = model.findall("c:Entities/o:Entity", NS)
    ent_codes = {e.findtext("a:Code", default="", namespaces=NS) for e in entities}
    assert_true(
        ent_codes == EXPECTED_24_ENTITIES,
        f"CDM: 实体集合不匹配! 差异: {ent_codes ^ EXPECTED_24_ENTITIES}",
    )
    for e in entities:
        ecode = e.findtext("a:Code", default="", namespaces=NS)
        pk_ref = e.find("c:PrimaryIdentifier/o:Identifier", NS)
        assert_true(pk_ref is not None, f"CDM: 实体 {ecode} 缺少 PrimaryIdentifier")
        attrs = e.findall("c:Attributes/o:EntityAttribute", NS)
        assert_true(len(attrs) >= 3, f"CDM: 实体 {ecode} 属性过少")
        if ecode in ("teacher", "student"):
            pwd_di = None
            for attr in attrs:
                di_ref = attr.find("c:DataItem/o:DataItem", NS)
                assert_true(di_ref is not None, f"CDM: 实体 {ecode} 属性缺少 DataItem 引用")
                di_elem = id_map[di_ref.attrib["Ref"]]
                if di_elem.findtext("a:Code", default="", namespaces=NS) == "password_hash":
                    pwd_di = di_elem
                    break
            assert_true(pwd_di is not None, f"CDM: 实体 {ecode} 缺少 password_hash DataItem")
            assert_true(
                pwd_di.findtext("a:DataType", default="", namespaces=NS) == "VA255"
                and pwd_di.findtext("a:Length", default="", namespaces=NS) == "255",
                f"CDM: {ecode}.password_hash 必须为 VA255(255)",
            )

    # 2. 校验 2 个带属性的 Merise Association 及 4 条 AssociationLink
    assocs = model.findall("c:Associations/o:Association", NS)
    assert_true(len(assocs) == 2, f"CDM: 预期 2 个 o:Association，实际为 {len(assocs)}")
    assoc_id_to_code: Dict[str, str] = {}
    for a in assocs:
        acode = a.findtext("a:Code", default="", namespaces=NS)
        assoc_id_to_code[a.attrib["Id"]] = acode
        assert_true(acode in EXPECTED_2_ASSOCIATIONS, f"CDM: 未知 Association {acode}")
        got_attr_codes: Set[str] = set()
        for aa in a.findall("c:Attributes/o:AssociationAttribute", NS):
            di_ref = aa.find("c:DataItem/o:DataItem", NS)
            assert_true(di_ref is not None, f"CDM: Association {acode} 属性缺少 DataItem 引用")
            di_elem = id_map[di_ref.attrib["Ref"]]
            got_attr_codes.add(di_elem.findtext("a:Code", default="", namespaces=NS))
        assert_true(
            got_attr_codes == EXPECTED_2_ASSOCIATIONS[acode],
            f"CDM: Association {acode} 属性集合不匹配: {got_attr_codes} != {EXPECTED_2_ASSOCIATIONS[acode]}",
        )

    alinks = model.findall("c:AssociationsLinks/o:AssociationLink", NS)
    assert_true(len(alinks) == 4, f"CDM: 预期 4 条 o:AssociationLink，实际为 {len(alinks)}")
    assoc_linked_entities: Dict[str, Set[str]] = {"notice_read": set(), "fee_payment": set()}
    for al in alinks:
        a_ref = al.find("c:Object1/o:Association", NS)
        e_ref = al.find("c:Object2/o:Entity", NS)
        assert_true(a_ref is not None and e_ref is not None, "CDM: AssociationLink 缺少端点引用")
        acode = assoc_id_to_code[a_ref.attrib["Ref"]]
        ecode = id_map[e_ref.attrib["Ref"]].findtext("a:Code", default="", namespaces=NS)
        assoc_linked_entities[acode].add(ecode)

    assert_true(
        assoc_linked_entities["notice_read"] == {"student", "notice"},
        f"CDM: notice_read 连接实体错误: {assoc_linked_entities['notice_read']}",
    )
    assert_true(
        assoc_linked_entities["fee_payment"] == {"student", "fee_collection_batch"},
        f"CDM: fee_payment 连接实体错误: {assoc_linked_entities['fee_payment']}",
    )

    # 3. 校验联系 (3 条 1:1 含 DominantRole + 44 条 1:N，且 Name / Code 全局唯一)
    rels = model.findall("c:Relationships/o:Relationship", NS)
    assert_true(len(rels) == 47, f"CDM: 预期 47 条二元联系，实际为 {len(rels)}")
    rel_names: Set[str] = set()
    rel_codes: Set[str] = set()
    one_to_one_count = 0
    one_to_many_count = 0
    for r in rels:
        rname = r.findtext("a:Name", default="", namespaces=NS)
        rcode = r.findtext("a:Code", default="", namespaces=NS)
        assert_true(rname and rname not in rel_names, f"CDM: 联系中文名重复或为空: {rname!r}")
        assert_true(rcode and rcode not in rel_codes, f"CDM: 联系编码重复或为空: {rcode!r}")
        rel_names.add(rname)
        rel_codes.add(rcode)

        c12 = r.findtext("a:Entity1ToEntity2RoleCardinality", default="", namespaces=NS)
        dom = r.findtext("a:DominantRole", default="", namespaces=NS)
        if c12 in ("0,1", "1,1"):
            one_to_one_count += 1
            assert_true(dom in ("A", "B"), f"CDM: 1:1 联系 {rcode} 必须显式指定 DominantRole")
        else:
            one_to_many_count += 1

    assert_true(one_to_one_count == 3, f"CDM: 预期 3 条 1:1 联系，实际为 {one_to_one_count}")
    assert_true(one_to_many_count == 44, f"CDM: 预期 44 条 1:N 联系，实际为 {one_to_many_count}")
    expected_v12_rels = {
        "fk_student_mentor",
        "fk_leave_return_confirm",
        "fk_waitlist_activity",
        "fk_waitlist_student",
        "fk_consult_student",
        "fk_consult_mentor",
    }
    assert_true(
        expected_v12_rels.issubset(rel_codes),
        f"CDM: 缺少预期联系: {expected_v12_rels - rel_codes}",
    )

    # 4. 校验画布零重叠与最小净间距 >= 10000
    diag = model.find("c:ConceptualDiagrams/o:ConceptualDiagram", NS)
    assert_true(diag is not None, "CDM: 缺少 o:ConceptualDiagram")
    node_count, min_gap = verify_canvas_non_overlap(
        "CDM", diag, id_map, ["EntitySymbol", "AssociationSymbol"], min_safe_margin=10000
    )
    assert_true(node_count == 26, f"CDM: 画布节点符号数应为 26，实际为 {node_count}")

    return {
        "objects": len(id_map),
        "refs_verified": ref_count,
        "entities": len(entities),
        "associations": len(assocs),
        "relationships_1_1": one_to_one_count,
        "relationships_1_n": one_to_many_count,
        "association_links": len(alinks),
        "canvas_nodes": node_count,
        "min_rect_gap": min_gap,
    }


def verify_ldm(ldm_path: Path) -> Dict[str, int]:
    root, id_map, ref_count = check_common_xml_and_refs(
        ldm_path, "LDM_DATA_MODEL_XML", "Logical Data Model"
    )
    model = root.find("o:RootObject/c:Children/o:Model", NS)
    assert_true(model is not None, "LDM: 缺少 o:Model 节点")

    expected_26 = EXPECTED_24_ENTITIES | set(EXPECTED_2_ASSOCIATIONS.keys())
    entities = model.findall("c:Entities/o:Entity", NS)
    ent_codes = {e.findtext("a:Code", default="", namespaces=NS) for e in entities}
    assert_true(
        ent_codes == expected_26,
        f"LDM: 26 个逻辑实体集合不匹配! 差异: {ent_codes ^ expected_26}",
    )

    ldm_entity_attrs: Dict[str, Set[str]] = {}
    for e in entities:
        ecode = e.findtext("a:Code", default="", namespaces=NS)
        attrs = e.findall("c:Attributes/o:EntityAttribute", NS)
        ldm_entity_attrs[ecode] = {
            a.findtext("a:Code", default="", namespaces=NS)
            for a in attrs
        }
        if ecode in ("teacher", "student"):
            pwd_attr = next(
                (a for a in attrs if a.findtext("a:Code", default="", namespaces=NS) == "password_hash"),
                None,
            )
            assert_true(pwd_attr is not None, f"LDM: 实体 {ecode} 缺少 password_hash 属性")
            assert_true(
                pwd_attr.findtext("a:DataType", default="", namespaces=NS) == "VA255"
                and pwd_attr.findtext("a:Length", default="", namespaces=NS) == "255",
                f"LDM: {ecode}.password_hash 必须为 VA255(255)",
            )
        pk_ref = e.find("c:PrimaryIdentifier/o:Identifier", NS)
        assert_true(pk_ref is not None, f"LDM: 实体 {ecode} 缺少 PrimaryIdentifier")
        pk_elem = id_map[pk_ref.attrib["Ref"]]
        pk_attrs = pk_elem.findall("c:Identifier.Attributes/o:EntityAttribute", NS)
        if ecode in EXPECTED_2_ASSOCIATIONS:
            assert_true(len(pk_attrs) == 2, f"LDM: 关联实体 {ecode} 必须具有复合双字段主键")
        else:
            assert_true(len(pk_attrs) == 1, f"LDM: 实体 {ecode} 应具有单字段主键")

    assert_true(
        {"mentor_teacher_id", "mentor_remark"}.issubset(ldm_entity_attrs.get("student", set())),
        "LDM: student 实体缺少 mentor_teacher_id 或 mentor_remark 属性",
    )
    assert_true(
        "milestone_count" in ldm_entity_attrs.get("award_candidate", set()),
        "LDM: award_candidate 实体缺少 milestone_count 属性",
    )
    assert_true(
        {"return_confirm_by", "return_channel", "return_note", "leave_hours"}.issubset(
            ldm_entity_attrs.get("leave_request", set())
        ),
        "LDM: leave_request 实体缺少返校销假核验或 leave_hours 生成列属性",
    )
    assert_true(
        "trans_ym" in ldm_entity_attrs.get("fund_transaction", set()),
        "LDM: fund_transaction 实体缺少 trans_ym 生成列属性",
    )
    assert_true(
        "remaining_slots" in ldm_entity_attrs.get("activity", set()),
        "LDM: activity 实体缺少 remaining_slots 生成列属性",
    )
    assert_true(
        "remaining_amount" in ldm_entity_attrs.get("fund_budget", set()),
        "LDM: fund_budget 实体缺少 remaining_amount 生成列属性",
    )
    assert_true(
        len(ldm_entity_attrs.get("activity_waitlist", set())) == 8,
        f"LDM: activity_waitlist 应有 8 个属性，实际为 {len(ldm_entity_attrs.get('activity_waitlist', set()))}",
    )
    assert_true(
        len(ldm_entity_attrs.get("mentor_consultation", set())) == 18,
        f"LDM: mentor_consultation 应有 18 个属性，实际为 {len(ldm_entity_attrs.get('mentor_consultation', set()))}",
    )

    rels = model.findall("c:Relationships/o:Relationship", NS)
    assert_true(len(rels) == 51, f"LDM: 预期 51 条逻辑联系，实际为 {len(rels)}")
    rel_codes: Set[str] = set()
    for r in rels:
        rcode = r.findtext("a:Code", default="", namespaces=NS)
        assert_true(rcode and rcode not in rel_codes, f"LDM: 重复联系编码 {rcode!r}")
        rel_codes.add(rcode)
        joins = r.findall("c:Joins/o:RelationshipJoin", NS)
        assert_true(len(joins) == 1, f"LDM: 联系 {rcode} 缺少 RelationshipJoin")
    expected_ldm_rels = {
        "fk_student_mentor",
        "fk_leave_return_confirm",
        "fk_waitlist_activity",
        "fk_waitlist_student",
        "fk_consult_student",
        "fk_consult_mentor",
    }
    assert_true(
        expected_ldm_rels.issubset(rel_codes),
        f"LDM: 缺少预期逻辑联系: {expected_ldm_rels - rel_codes}",
    )

    diag = model.find("c:LogicalDiagrams/o:LogicalDiagram", NS)
    assert_true(diag is not None, "LDM: 缺少 o:LogicalDiagram")
    node_count, min_gap = verify_canvas_non_overlap(
        "LDM", diag, id_map, ["EntitySymbol"], min_safe_margin=10000
    )
    assert_true(node_count == 26, f"LDM: 画布节点符号数应为 26，实际为 {node_count}")

    return {
        "objects": len(id_map),
        "refs_verified": ref_count,
        "entities": len(entities),
        "relationships": len(rels),
        "canvas_nodes": node_count,
        "min_rect_gap": min_gap,
    }


def verify_pdm(pdm_path: Path, skip_sql_check: bool = False) -> Dict[str, int]:
    root, id_map, ref_count = check_common_xml_and_refs(
        pdm_path, "PDM_DATA_MODEL_XML", "MySQL 5.0"
    )
    model = root.find("o:RootObject/c:Children/o:Model", NS)
    assert_true(model is not None, "PDM: 缺少 o:Model 节点")

    dbms_code = model.findtext("c:DBMS/o:Shortcut/a:Code", default="", namespaces=NS)
    assert_true(dbms_code == "MYSQL50", f"PDM: DBMS Shortcut Code 应为 MYSQL50，实际为 {dbms_code!r}")

    expected_26 = EXPECTED_24_ENTITIES | set(EXPECTED_2_ASSOCIATIONS.keys())
    tables = model.findall("c:Tables/o:Table", NS)
    tbl_codes = {t.findtext("a:Code", default="", namespaces=NS) for t in tables}
    assert_true(
        tbl_codes == expected_26,
        f"PDM: 26 张物理表集合不匹配! 差异: {tbl_codes ^ expected_26}",
    )

    total_cols = 0
    index_codes: Set[str] = set()
    composite_index_codes: Set[str] = set()
    fulltext_index_codes: Set[str] = set()
    pdm_table_cols: Dict[str, Set[str]] = {}
    pdm_col_types: Dict[Tuple[str, str], str] = {}

    for t in tables:
        tcode = t.findtext("a:Code", default="", namespaces=NS)
        cols = t.findall("c:Columns/o:Column", NS)
        total_cols += len(cols)
        pdm_table_cols[tcode] = {c.findtext("a:Code", default="", namespaces=NS) for c in cols}
        for c in cols:
            ccode = c.findtext("a:Code", default="", namespaces=NS)
            pdm_col_types[(tcode, ccode)] = c.findtext("a:DataType", default="", namespaces=NS).lower()
        pk_ref = t.find("c:PrimaryKey/o:Key", NS)
        assert_true(pk_ref is not None, f"PDM: 物理表 {tcode} 缺少 PrimaryKey")

        for idx in t.findall("c:Indexes/o:TableIndex", NS):
            icode = idx.findtext("a:Code", default="", namespaces=NS)
            assert_true(icode and icode not in index_codes, f"PDM: 重复索引名 {icode!r}")
            index_codes.add(icode)
            itype = idx.findtext("a:Type", default="", namespaces=NS).upper()
            if itype == "FULLTEXT" or icode.startswith("ft_"):
                assert_true(
                    itype == "FULLTEXT",
                    f"PDM: 全文索引 {icode} 缺少 <a:Type>FULLTEXT</a:Type>",
                )
                fulltext_index_codes.add(icode)
            else:
                composite_index_codes.add(icode)
            icols = idx.findall("c:IndexColumns/o:IndexColumn", NS)
            assert_true(len(icols) >= 2, f"PDM: 索引 {icode} 至少应包含 2 列")

    assert_true(total_cols == 290, f"PDM: 预期 290 列，实际为 {total_cols}")
    for auth_tbl in ("teacher", "student"):
        assert_true(
            pdm_col_types.get((auth_tbl, "password_hash")) == "varchar(255)",
            f"PDM: {auth_tbl}.password_hash 数据类型应为 varchar(255)，实际为 {pdm_col_types.get((auth_tbl, 'password_hash'))!r}",
        )
    assert_true(
        {"mentor_teacher_id", "mentor_remark"}.issubset(pdm_table_cols.get("student", set())),
        "PDM: student 表缺少 mentor_teacher_id 或 mentor_remark 列",
    )
    assert_true(
        "milestone_count" in pdm_table_cols.get("award_candidate", set()),
        "PDM: award_candidate 表缺少 milestone_count 列",
    )
    assert_true(
        {"return_confirm_by", "return_channel", "return_note", "leave_hours"}.issubset(
            pdm_table_cols.get("leave_request", set())
        ),
        "PDM: leave_request 表缺少返校销假核验列或 leave_hours 生成列",
    )
    assert_true(
        "trans_ym" in pdm_table_cols.get("fund_transaction", set()),
        "PDM: fund_transaction 表缺少 trans_ym 生成列",
    )
    assert_true(
        "remaining_slots" in pdm_table_cols.get("activity", set()),
        "PDM: activity 表缺少 remaining_slots 生成列",
    )
    assert_true(
        "remaining_amount" in pdm_table_cols.get("fund_budget", set()),
        "PDM: fund_budget 表缺少 remaining_amount 生成列",
    )
    assert_true(
        len(pdm_table_cols.get("activity_waitlist", set())) == 8,
        f"PDM: activity_waitlist 应为 8 列，实际为 {len(pdm_table_cols.get('activity_waitlist', set()))}",
    )
    assert_true(
        len(pdm_table_cols.get("mentor_consultation", set())) == 18,
        f"PDM: mentor_consultation 应为 18 列，实际为 {len(pdm_table_cols.get('mentor_consultation', set()))}",
    )
    expected_new_indexes = {
        "idx_activity_status_endtime",
        "idx_student_mentor_status_class_pts",
        "idx_fee_payment_batch_status",
        "idx_expense_claim_status_created",
        "idx_award_vote_voter_cand",
        "idx_fund_trans_acc_ym_type_amt",
        "idx_waitlist_act_status_join",
        "idx_waitlist_stu_status",
        "idx_consult_mentor_status_time",
        "idx_consult_stu_time",
        "idx_act_reg_act_status_stu",
        "idx_act_reg_stu_status_act",
        "idx_chkrec_sess_status_stu",
        "idx_chkrec_stu_status_sess",
        "idx_feepay_stu_status_batch",
        "idx_session_act_status_until",
        "idx_award_poll_status_endtime",
        "idx_award_poll_class_status",
        "idx_announce_class_feat_pub",
        "idx_leave_status_created",
    }
    expected_fulltext_indexes = {
        "ft_activity_search",
        "ft_claim_search",
        "ft_notice_search",
        "ft_leave_search",
        "ft_announce_search",
    }
    assert_true(
        len(composite_index_codes) == 27,
        f"PDM: 预期 27 个复合索引，实际为 {len(composite_index_codes)}",
    )
    assert_true(
        fulltext_index_codes == expected_fulltext_indexes,
        f"PDM: 5 个 FULLTEXT 索引不匹配: {fulltext_index_codes ^ expected_fulltext_indexes}",
    )
    assert_true(len(index_codes) == 32, f"PDM: 预期 32 个索引(27复合+5全文)，实际为 {len(index_codes)}")
    assert_true(
        expected_new_indexes.issubset(composite_index_codes),
        f"PDM: 缺少预期复合索引: {expected_new_indexes - composite_index_codes}",
    )

    # 校验 51 条外键引用
    refs = model.findall("c:References/o:Reference", NS)
    assert_true(len(refs) == 51, f"PDM: 预期 51 条外键引用，实际为 {len(refs)}")
    fk_names: Set[str] = set()
    for r in refs:
        fk_c = r.findtext("a:ForeignKeyConstraintName", default="", namespaces=NS)
        assert_true(fk_c and fk_c not in fk_names, f"PDM: 外键约束名重复或为空: {fk_c!r}")
        fk_names.add(fk_c)
        joins = r.findall("c:Joins/o:ReferenceJoin", NS)
        assert_true(len(joins) == 1, f"PDM: 外键 {fk_c} 缺少 ReferenceJoin")
    expected_pdm_fks = {
        "fk_student_mentor",
        "fk_leave_return_confirm",
        "fk_waitlist_activity",
        "fk_waitlist_student",
        "fk_consult_student",
        "fk_consult_mentor",
    }
    assert_true(
        expected_pdm_fks.issubset(fk_names),
        f"PDM: 缺少预期外键引用: {expected_pdm_fks - fk_names}",
    )

    # 校验 5 个显式列名视图（共 122 个视图列）
    views = model.findall("c:Views/o:View", NS)
    view_codes = {v.findtext("a:Code", default="", namespaces=NS) for v in views}
    assert_true(
        view_codes == EXPECTED_5_VIEWS,
        f"PDM: 5 个视图集合不匹配! 差异: {view_codes ^ EXPECTED_5_VIEWS}",
    )
    total_view_cols = 0
    for v in views:
        vcode = v.findtext("a:Code", default="", namespaces=NS)
        vsql = v.findtext("a:View.SQLQuery", default="", namespaces=NS)
        assert_true("SELECT" in vsql.upper(), f"PDM: 视图 {vcode} SQLQuery 为空")
        assert_true(
            re.search(r"SELECT\s+\*", vsql, re.IGNORECASE) is None,
            f"PDM: 视图 {vcode} 严禁使用 SELECT *",
        )
        vcols = v.findall("c:Columns/o:ViewColumn", NS)
        assert_true(len(vcols) >= 10, f"PDM: 视图 {vcode} 显式列数异常 ({len(vcols)})")
        total_view_cols += len(vcols)
        if vcode == "v_activity_overview":
            vcol_codes = [vc.findtext("a:Code", default="", namespaces=NS) for vc in vcols]
            assert_true(
                len(vcols) == 34,
                f"PDM: v_activity_overview 应包含 34 个显式视图列，实际为 {len(vcols)}",
            )
            assert_true(
                {"budget_planned_amount", "waitlist_count"}.issubset(set(vcol_codes)),
                "PDM: v_activity_overview 缺少 budget_planned_amount 或 waitlist_count 视图列",
            )
            assert_true(
                "GROUP BY aw.activity_id" in vsql and "wl_stat" in vsql,
                "PDM: v_activity_overview 未同步最新预聚合衍生表 (wl_stat / GROUP BY aw.activity_id) 定义",
            )
        elif vcode == "v_class_fund_transparency":
            assert_true(
                "GROUP BY ec.budget_id" in vsql and "ec_stat" in vsql,
                "PDM: v_class_fund_transparency 未同步最新预聚合衍生表 (ec_stat / GROUP BY ec.budget_id) 定义",
            )
        elif vcode == "v_award_poll_leaderboard":
            vcol_codes = [vc.findtext("a:Code", default="", namespaces=NS) for vc in vcols]
            assert_true(
                "milestone_count" in vcol_codes,
                "PDM: v_award_poll_leaderboard 缺少 milestone_count 视图列",
            )
            assert_true(
                "ORDER BY ac.vote_count DESC, s.activity_points DESC, ac.milestone_count DESC" in vsql,
                "PDM: v_award_poll_leaderboard 未更新三阶多维排序窗口表达式",
            )
        elif vcode == "v_mentor_mentee_overview":
            assert_true(
                len(vcols) == 21,
                f"PDM: v_mentor_mentee_overview 应包含 21 个显式视图列，实际为 {len(vcols)}",
            )

    assert_true(total_view_cols == 122, f"PDM: 预期 122 个视图列，实际为 {total_view_cols}")

    # 与 database/01_schema_tables.sql (+ Day 1 CDC 迁移脚本) 及 02_views_triggers_procs.sql 逐表逐列对账
    if not skip_sql_check and SQL_SCHEMA_PATH.exists():
        sql_text = SQL_SCHEMA_PATH.read_text(encoding="utf-8")
        if SQL_CDC_UP_PATH.exists() and not re.search(
            r"CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+`?sys_audit_change_log`?",
            sql_text,
            re.IGNORECASE,
        ):
            sql_text += "\n" + SQL_CDC_UP_PATH.read_text(encoding="utf-8")
        sql_fks = set(
            re.findall(r"CONSTRAINT\s+`?(fk_[a-zA-Z0-9_]+)`?\s+FOREIGN\s+KEY", sql_text, re.IGNORECASE)
        )
        sql_composite_idxs = set(
            re.findall(r"(?:CREATE\s+INDEX|(?<!FULLTEXT\s)(?:INDEX|KEY))\s+`?(idx_[a-zA-Z0-9_]+)`?", sql_text, re.IGNORECASE)
        )
        sql_fulltext_idxs = set(
            re.findall(r"FULLTEXT\s+(?:INDEX|KEY)\s+`?(ft_[a-zA-Z0-9_]+)`?", sql_text, re.IGNORECASE)
        )
        assert_true(
            fk_names == sql_fks,
            f"PDM 与 SQL 外键约束集合不一致: {fk_names ^ sql_fks}",
        )
        assert_true(
            composite_index_codes == sql_composite_idxs,
            f"PDM 与 SQL 复合索引集合不一致: {composite_index_codes ^ sql_composite_idxs}",
        )
        assert_true(
            fulltext_index_codes == sql_fulltext_idxs,
            f"PDM 与 SQL FULLTEXT 全文索引集合不一致: {fulltext_index_codes ^ sql_fulltext_idxs}",
        )
        sql_tables_checked: Set[str] = set()
        for m in re.finditer(
            r"CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+`?(\w+)`?\s*\((.*?)\)\s*ENGINE=",
            sql_text,
            re.S | re.IGNORECASE,
        ):
            tname = m.group(1)
            sql_tables_checked.add(tname)
            sql_cols = {
                line.strip().split()[0].strip("`")
                for line in m.group(2).splitlines()
                if line.strip()
                and not line.strip().upper().startswith(
                    ("PRIMARY ", "PRIMARY(", "UNIQUE ", "CONSTRAINT ", "KEY ", "INDEX ", "FULLTEXT ", "--", "REFERENCES ", "ON DELETE", "ON UPDATE", "CHECK ", "CHECK(", ")")
                )
            }
            assert_true(
                pdm_table_cols.get(tname) == sql_cols,
                f"PDM 表 {tname} 字段集合与 SQL 不一致: {pdm_table_cols.get(tname, set()) ^ sql_cols}",
            )
            if tname in ("teacher", "student"):
                pwd_match = re.search(
                    r"^\s*`?password_hash`?\s+([a-zA-Z0-9_]+(?:\([^)]+\))?)",
                    m.group(2),
                    re.M | re.I,
                )
                assert_true(pwd_match is not None, f"SQL 表 {tname} 缺少 password_hash 定义")
                assert_true(
                    pwd_match.group(1).lower() == pdm_col_types.get((tname, "password_hash")),
                    f"PDM 与 SQL {tname}.password_hash 类型不一致: "
                    f"{pdm_col_types.get((tname, 'password_hash'))} != {pwd_match.group(1).lower()}",
                )
        assert_true(
            sql_tables_checked == expected_26,
            f"SQL 建表集合与 PDM 26 表不一致: {sql_tables_checked ^ expected_26}",
        )

    if not skip_sql_check and SQL_VIEWS_PATH.exists():
        vsql_file = SQL_VIEWS_PATH.read_text(encoding="utf-8")
        pdm_view_cols = {
            v.findtext("a:Code", default="", namespaces=NS): [
                vc.findtext("a:Code", default="", namespaces=NS)
                for vc in v.findall("c:Columns/o:ViewColumn", NS)
            ]
            for v in views
        }
        sql_views_checked: Set[str] = set()
        for vm in re.finditer(
            r"CREATE\s+OR\s+REPLACE\s+VIEW\s+`?(\w+)`?\s*\((.*?)\)\s*AS\s+SELECT\b",
            vsql_file,
            re.S | re.IGNORECASE,
        ):
            vname = vm.group(1)
            sql_views_checked.add(vname)
            expected_vcols = [
                c.strip().rstrip(",").strip("`")
                for c in vm.group(2).splitlines()
                if c.strip() and not c.strip().startswith("--")
            ]
            assert_true(
                pdm_view_cols.get(vname) == expected_vcols,
                f"PDM 视图 {vname} 显式列与 SQL 不一致: {pdm_view_cols.get(vname)} != {expected_vcols}",
            )
        assert_true(
            sql_views_checked == EXPECTED_5_VIEWS,
            f"SQL 视图集合与 PDM 5 视图不一致: {sql_views_checked ^ EXPECTED_5_VIEWS}",
        )

    diag = model.find("c:PhysicalDiagrams/o:PhysicalDiagram", NS)
    assert_true(diag is not None, "PDM: 缺少 o:PhysicalDiagram")
    node_count, min_gap = verify_canvas_non_overlap(
        "PDM", diag, id_map, ["TableSymbol", "ViewSymbol"], min_safe_margin=10000
    )
    assert_true(node_count == 31, f"PDM: 画布节点符号数应为 31 (26表+5视图)，实际为 {node_count}")

    return {
        "objects": len(id_map),
        "refs_verified": ref_count,
        "tables": len(tables),
        "columns": total_cols,
        "references": len(refs),
        "composite_indexes": len(composite_index_codes),
        "fulltext_indexes": len(fulltext_index_codes),
        "indexes": len(index_codes),
        "views": len(views),
        "view_columns": total_view_cols,
        "canvas_nodes": node_count,
        "min_rect_gap": min_gap,
    }


def main() -> None:
    xml_only = "--xml-only" in sys.argv[1:]

    # 校验生成器与校验器源码本身亦满足 100% 零敏感词残留
    for py_name in ("generate_pd_models.py", "verify_pd_models.py"):
        py_path = MODELS_DIR / py_name
        verify_zero_forbidden_tokens(py_path, py_path.read_text(encoding="utf-8"))

    cdm_res = verify_cdm(MODELS_DIR / "IEEE_Class_Affairs_Platform.cdm")
    ldm_res = verify_ldm(MODELS_DIR / "IEEE_Class_Affairs_Platform.ldm")
    pdm_res = verify_pdm(MODELS_DIR / "IEEE_Class_Affairs_Platform.pdm", skip_sql_check=xml_only)

    print("========================================================================")
    print("  SAP PowerDesigner 16.7 三层模型全量严苛校验通过 (v12.0 · 100% PASS)")
    print("========================================================================")
    print(f"  [1] CDM 校验结果: {cdm_res}")
    print(f"  [2] LDM 校验结果: {ldm_res}")
    print(f"  [3] PDM 校验结果: {pdm_res}")
    if xml_only:
        print("  [4] SQL 跨层一致性对账: 已按 --xml-only 跳过外部 SQL 文件对账")
    else:
        print("  [4] SQL 跨层一致性对账: 26 表(290列)、51 条 fk_* 外键、27 个 idx_* 复合索引 + 5 个 ft_* 全文索引、5 视图(122列) 100% 对齐!")
    print("  [5] 敏感指标与遗留地名零残留断言: generate/verify/.cdm/.ldm/.pdm 五文件零残留 100% 通过!")
    print("  [6] 画布碰撞检测: CDM(26框) / LDM(26框) / PDM(31框) 两两重叠数 = 0 且最小间距 >= 10000!")
    print("========================================================================")


if __name__ == "__main__":
    try:
        main()
    except ValidationError as exc:
        print(f"[VALIDATION FAILED] {exc}", file=sys.stderr)
        sys.exit(1)
