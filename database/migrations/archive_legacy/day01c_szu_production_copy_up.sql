-- =============================================================================
-- day01c_szu_production_copy_up.sql
-- 清理历史种子文本中的课程答辩黑话（触发器/RANK窗口函数）、“阳光班费”、“IEEE”与非深大地点
-- 不触碰任何金额、状态枚举、主外键与只追加流水表 fund_transaction
-- =============================================================================

UPDATE award_poll
SET poll_title = '2025-2026学年国家奖学金暨人工智能学院院长特别奖班级民主推荐评议',
    description = '依据《深圳大学人工智能学院本科生国家奖学金评审实施细则》，参评人学年GPA须位列专业前10%且无不及格课程记录。经个人申请与指导教师资格审核，全班同学进行无记名民主推荐（每人限投2票，前2名推荐上报学院评审委员会）。'
WHERE poll_id = 1;

UPDATE award_poll
SET description = '面向本学期在日常班务服务、党团建设、班费管理、学风互助与文体组织工作中表现突出的学生骨干开展差额民主评议。全班32名同学实行无记名投票，每人最多可投3票，按得票高低差额推荐入选名单。'
WHERE poll_id = 2;

UPDATE activity
SET title = '2024级人工智能荣誉班大三学年科研导师双选暨升学深造导航会'
WHERE activity_id = 1;

UPDATE activity
SET title = '“智创中国芯，青春担使命”十一月示范主题团日暨深圳湾科创展研学',
    subtitle = REPLACE(REPLACE(COALESCE(subtitle, ''), '中国光谷科技会展中心', '深圳湾科技生态园南山科创展馆'), '光谷', '深圳湾'),
    description = REPLACE(REPLACE(COALESCE(description, ''), '中国光谷科技会展中心', '深圳湾科技生态园南山科创展馆'), '光谷', '深圳湾'),
    location = '深圳湾科技生态园南山科创展馆'
WHERE activity_id = 3;

UPDATE activity
SET title = '华为深圳总部昇腾AI计算中心深度参访',
    subtitle = REPLACE(REPLACE(COALESCE(subtitle, ''), '华为武汉研究所', '华为深圳总部'), '武汉', '深圳'),
    description = REPLACE(REPLACE(COALESCE(description, ''), '华为武汉研究所', '华为深圳总部'), '武汉', '深圳'),
    location = '深圳坂田华为基地·昇腾AI计算创新中心'
WHERE activity_id = 5;

UPDATE activity
SET title = '2024级人工智能荣誉班冬日师生羽毛球联谊赛'
WHERE activity_id = 7;

UPDATE fee_collection_batch
SET batch_title = '2026-2027学年第一学期班级班费统一收缴'
WHERE batch_id = 1;

UPDATE class_fund_account
SET account_name = '2024级人工智能荣誉班班费共管专户'
WHERE account_id = 1;

UPDATE award_candidate
SET honor_tags = REPLACE(REPLACE(REPLACE(honor_tags, '阳光班费', '班级班费'), '光谷科创', '深圳湾科创'), 'IEEE', '人工智能'),
    achievement_statement = REPLACE(REPLACE(REPLACE(REPLACE(achievement_statement, '华为武研所', '华为深圳总部'), '光谷科创', '深圳湾科创'), '阳光班费', '班级班费'), 'IEEE', '人工智能')
WHERE candidate_id > 0;

UPDATE notice
SET title = REPLACE(REPLACE(REPLACE(title, '阳光班费', '班费管理'), 'IEEE荣誉班', '人工智能荣誉班'), 'IEEE', ''),
    content = REPLACE(REPLACE(REPLACE(content, '阳光班费', '班费管理'), '华为武汉研究所', '华为深圳总部'), '光谷', '深圳湾')
WHERE notice_id > 0;

UPDATE class_announcement
SET title = REPLACE(REPLACE(REPLACE(title, '阳光班费', '班费管理'), 'IEEE荣誉班', '人工智能荣誉班'), 'IEEE', ''),
    summary_excerpt = REPLACE(REPLACE(summary_excerpt, '阳光班费', '班费管理'), 'IEEE', ''),
    content = REPLACE(REPLACE(REPLACE(content, '阳光班费', '班费管理'), '华为武汉研究所', '华为深圳总部'), '光谷', '深圳湾')
WHERE announcement_id > 0;
