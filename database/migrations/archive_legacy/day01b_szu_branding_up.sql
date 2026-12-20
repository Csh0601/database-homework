-- ============================================================================
-- Day 1B Incremental Migration (UP): SZU × School of AI × Big Data National Lab
-- Idempotent update of class_info & on-campus SZU Canghai/Yuehai locations
-- (preserves IEEE202401 code, accounting identities ¥2,230.00, all 4 trigger traps & CDC chain!)
-- ============================================================================
SET NAMES utf8mb4;

UPDATE class_info
SET class_name      = '2024级人工智能IEEE荣誉特色班',
    major_name      = '人工智能与大数据系统（IEEE国际荣誉实验班）',
    department_name = '深圳大学人工智能学院 · 大数据系统计算技术国家工程实验室'
WHERE class_code = 'IEEE202401';

UPDATE activity SET location = '沧海校区致信楼 N202 学术报告厅' WHERE activity_id = 1;
UPDATE activity SET location = '粤海校区汇星楼 B204 智慧研讨室' WHERE activity_id = 2;
UPDATE activity SET location = '沧海校区致腾楼 410 人工智能创新机房' WHERE activity_id = 4;
UPDATE activity SET location = '沧海校区致信楼 N306 荣誉班研讨室' WHERE activity_id = 6;
UPDATE activity SET location = '粤海校区元平体育馆二楼羽毛球场（5~8号场地）' WHERE activity_id = 7;
UPDATE activity SET location = '沧海校区致腾楼 308 大数据国家工程实验室会议室' WHERE activity_id = 8;
