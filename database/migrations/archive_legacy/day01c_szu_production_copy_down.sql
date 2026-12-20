-- =============================================================================
-- day01c_szu_production_copy_down.sql
-- 回滚至 day01b 文本状态（亦可直接通过 snapshot_and_rollback.py rollback --tag pre-conch-rbac-backup 回退）
-- =============================================================================

UPDATE class_fund_account
SET account_name = 'IEEE202401班阳光班费共管专户'
WHERE account_id = 1;

UPDATE fee_collection_batch
SET batch_title = '2026-2027学年第一学期阳光班费统一收缴'
WHERE batch_id = 1;
