-- ============================================================================
-- Day 1D Authentic Shenzhen University School of AI Data Migration (DOWN)
-- 文件位置：database/migrations/day01d_authentic_szu_ai_data_down.sql
-- 功能：将 day01d 升级的纯文本校情字段安全幂等回退至 day01c 状态（零 CDC 触发、零财务变动）
-- ============================================================================

SET NAMES utf8mb4;
USE class_affairs_db;

UPDATE class_info
SET class_name      = '2024级人工智能IEEE荣誉特色班',
    major_name      = '人工智能与大数据系统（IEEE国际荣誉实验班）',
    department_name = '深圳大学人工智能学院 · 大数据系统计算技术国家工程实验室',
    advisor_summary = '班主任：周怀瑾教授（博导 / IEEE Senior Member）；辅导员：许清如老师；学业导师：方致远副教授'
WHERE class_id = 1;

UPDATE teacher SET email = 'hjzhou@ieee-honors.edu.cn', office_room = '南一楼西308分布式系统实验室' WHERE teacher_id = 1;
UPDATE teacher SET email = 'qrxu@ieee-honors.edu.cn',   office_room = '南一楼东105学生工作办公室' WHERE teacher_id = 2;
UPDATE teacher SET email = 'zyfang@ieee-honors.edu.cn', office_room = '南一楼西412智能计算中心'   WHERE teacher_id = 3;

UPDATE committee_member
SET duty_desc = '主管阳光班费专户、学期班费统一收缴入账、专项预算编制与票据初核'
WHERE committee_id = 3;

UPDATE student
SET dorm_room = CASE
        WHEN student_id IN (1, 4, 8)     THEN '西区沁苑3栋401'
        WHEN student_id IN (5, 7, 10)    THEN '西区沁苑3栋402'
        WHEN student_id IN (12, 14, 16)  THEN '西区沁苑3栋403'
        WHEN student_id IN (18, 20, 22)  THEN '西区沁苑3栋404'
        WHEN student_id IN (24, 26, 28)  THEN '西区沁苑3栋405'
        WHEN student_id IN (30, 32)      THEN '西区沁苑3栋406'
        WHEN student_id IN (2, 3, 9, 11) THEN '西区韵苑8栋204'
        WHEN student_id IN (6, 13, 15)   THEN '西区韵苑8栋205'
        WHEN student_id IN (17, 19, 21)  THEN '西区韵苑8栋206'
        WHEN student_id IN (23, 25, 27)  THEN '西区韵苑8栋207'
        ELSE '西区韵苑8栋208'
    END,
    email = CONCAT(student_no, '@stu.edu.cn')
WHERE student_id BETWEEN 1 AND 32;

UPDATE activity
SET title     = '2024级人工智能荣誉班大三学年科研导师双选暨升学深造导航会',
    subtitle  = '周怀瑾教授与方致远副教授现场解读直博/推免政策与实验室科研课题方向',
    location  = '沧海校区致信楼 N202 学术报告厅',
    cover_tag = '大三必修导航'
WHERE activity_id = 1;

UPDATE activity
SET title     = '《数据库系统原理》B+树索引优化与MVCC事务隔离期中串讲工作坊',
    subtitle  = '学习委员顾言澈主讲 · 结合InnoDB源码拆解锁机制与幻读防范',
    location  = '粤海校区汇星楼 B204 智慧研讨室',
    cover_tag = '期中朋辈串讲'
WHERE activity_id = 2;

UPDATE activity
SET title     = '“智创中国芯，青春担使命”十一月示范主题团日暨深圳湾科创展研学',
    subtitle  = '参访深圳湾科技生态园南山科创展馆自主芯片与基础软件创新成果展',
    location  = '深圳湾科技生态园南山科创展馆',
    cover_tag = '十佳示范团日'
WHERE activity_id = 3;

UPDATE activity
SET title     = 'ICPC/CCPC算法竞赛赛前组队夜与5小时全真封榜模拟赛',
    subtitle  = '方致远副教授现场讲评动态规划优化与图论网络流压轴题',
    location  = '沧海校区致腾楼 410 人工智能创新机房',
    cover_tag = 'ACM备赛专场'
WHERE activity_id = 4;

UPDATE activity
SET title     = '华为深圳总部昇腾AI计算中心深度参访',
    subtitle  = '零距离观摩昇腾910B算力集群与MindSpore/CANN核心研发团队闭门交流',
    location  = '深圳坂田华为基地·昇腾AI计算创新中心',
    cover_tag = '名企深度参访'
WHERE activity_id = 5;

UPDATE activity
SET title     = '班级图书角共建与期末核心题集编校志愿行动',
    subtitle  = '完成南一楼图书角编码上架 + 《数据库/计网》期末核心真题LaTeX校对',
    location  = '沧海校区致信楼 N306 荣誉班研讨室',
    cover_tag = '仅剩最后1席'
WHERE activity_id = 6;

UPDATE activity
SET title     = '2024级人工智能荣誉班冬日师生羽毛球联谊赛',
    subtitle  = '周怀瑾教授与方致远老师披挂上阵 · 男双/混双趣味积分团体赛',
    location  = '粤海校区元平体育馆二楼羽毛球场（5~8号场地）',
    cover_tag = '口令签到中'
WHERE activity_id = 7;

UPDATE activity
SET title     = '大模型推理加速与向量数据库检索前沿师生午餐沙龙',
    subtitle  = '围绕HNSW近似最近邻索引、KV-Cache量化与RAG混合检索展开圆桌研讨',
    location  = '沧海校区致腾楼 308 大数据国家工程实验室会议室',
    cover_tag = '前沿午餐沙龙'
WHERE activity_id = 8;

UPDATE fund_budget
SET budget_title = '大三秋名企深度参访与学术交流专项预算'
WHERE budget_id = 1;

UPDATE fund_budget
SET budget_title = '学风建设、期中串讲与班级图书角共建预算'
WHERE budget_id = 2;

UPDATE fund_budget
SET budget_title = '十一月示范主题团日与光谷科创研学预算'
WHERE budget_id = 3;
