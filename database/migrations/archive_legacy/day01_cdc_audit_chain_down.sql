-- ============================================================================
-- 《IEEE 荣誉班班级事务与活动管理平台》Day 1 数据库内核演进回退脚本（DOWN）
-- 文件名称：database/migrations/day01_cdc_audit_chain_down.sql
-- 目标引擎：MySQL 8.0.40
-- 数据库名：class_affairs_db
-- 回退效果：一键无损卸载 4 个 CDC 捕获触发器与第 24 张表 sys_audit_change_log，
--           完整保留原有 23 张业务表、10 个核心触发器及 ¥2,230.00 阳光班费数据
-- ============================================================================

SET NAMES utf8mb4;
USE class_affairs_db;

DROP TRIGGER IF EXISTS trg_cdc_after_candidate_update;
DROP TRIGGER IF EXISTS trg_cdc_after_leave_update;
DROP TRIGGER IF EXISTS trg_cdc_after_claim_update;
DROP TRIGGER IF EXISTS trg_cdc_after_budget_update;

DROP TABLE IF EXISTS sys_audit_change_log;
