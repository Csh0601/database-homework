-- ============================================================================
-- Day 1B Incremental Migration (DOWN): Revert class_info & activity locations
-- ============================================================================
SET NAMES utf8mb4;

UPDATE class_info
SET class_name      = '2024级计算机与电子信息IEEE荣誉特色班',
    major_name      = '计算机科学与技术（IEEE国际荣誉实验班）',
    department_name = '计算机与电子信息学院'
WHERE class_code = 'IEEE202401';

UPDATE activity SET location = '南一楼西202学术报告厅' WHERE activity_id = 1;
UPDATE activity SET location = '东九教学楼B204智慧研讨室' WHERE activity_id = 2;
UPDATE activity SET location = '南一楼西410程序设计创新机房' WHERE activity_id = 4;
UPDATE activity SET location = '南一楼西306荣誉班研讨室' WHERE activity_id = 6;
UPDATE activity SET location = '西区体育馆二楼羽毛球塑胶场（5~8号场地）' WHERE activity_id = 7;
UPDATE activity SET location = '南一楼西308分布式系统实验室会议室' WHERE activity_id = 8;
