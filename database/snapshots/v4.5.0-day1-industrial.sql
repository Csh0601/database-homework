-- ============================================================================
-- IEEE202401 Governance Platform - Industrial Database Snapshot
-- Snapshot Tag : v4.5.0-day1-industrial
-- Database     : class_affairs_db (MySQL 8.0 InnoDB)
-- Created At   : 2026-12-07 19:22:14
-- Note         : Day 1 Waves 1-4 built cleanly: CDC hash chain, Concurrency Arena, PEV2 EXPLAIN A/B, Minimap, Transcript QR, Voting Quorum & Receipt, Activity Pass & ICS, Finance Voucher & Sankey, 2.5D Isometric Skyline, Editorial Share Card, Global Motion & Plain-Chinese UX Copy
-- ============================================================================

-- MySQL dump 10.13  Distrib 8.0.40, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: class_affairs_db
-- ------------------------------------------------------
-- Server version	8.0.40

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Current Database: `class_affairs_db`
--

/*!40000 DROP DATABASE IF EXISTS `class_affairs_db`*/;

CREATE DATABASE /*!32312 IF NOT EXISTS*/ `class_affairs_db` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;

USE `class_affairs_db`;

--
-- Table structure for table `activity`
--

DROP TABLE IF EXISTS `activity`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `activity` (
  `activity_id` int NOT NULL AUTO_INCREMENT COMMENT '活动主键ID',
  `class_id` int NOT NULL COMMENT '所属班级ID',
  `category_id` int NOT NULL COMMENT '活动分类ID',
  `publisher_id` int NOT NULL COMMENT '发布组织班委ID',
  `budget_id` int DEFAULT NULL COMMENT '关联专项班费预算ID（零经费活动可为空）',
  `title` varchar(120) NOT NULL COMMENT '活动正式主标题',
  `subtitle` varchar(200) DEFAULT NULL COMMENT '活动副标题或亮点提要',
  `location` varchar(150) NOT NULL COMMENT '活动举办具体地点',
  `start_time` datetime NOT NULL COMMENT '活动开始时间',
  `end_time` datetime NOT NULL COMMENT '活动结束时间',
  `reg_deadline` datetime NOT NULL COMMENT '报名截止时间',
  `max_participants` int NOT NULL COMMENT '最大允许报名名额上限',
  `current_participants` int NOT NULL DEFAULT '0' COMMENT '当前有效已报名人数',
  `reward_points` int NOT NULL DEFAULT '2' COMMENT '全程参与可获第二课堂积分',
  `is_mandatory` tinyint(1) NOT NULL DEFAULT '0' COMMENT '是否全员必修活动：1全员必修/0自主选修',
  `activity_status` enum('OPEN','FULL','ENDED','CANCELLED') NOT NULL DEFAULT 'OPEN' COMMENT '活动状态：OPEN开放报名/FULL名额已满/ENDED已结算结束/CANCELLED已取消',
  `cover_tag` varchar(40) DEFAULT NULL COMMENT '前端卡片角标（如名企参访、期中串讲、师生联谊）',
  `description` text NOT NULL COMMENT '活动详细策划方案与议程安排',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '活动发布时间',
  PRIMARY KEY (`activity_id`),
  KEY `fk_activity_category` (`category_id`),
  KEY `fk_activity_publisher` (`publisher_id`),
  KEY `fk_activity_budget` (`budget_id`),
  KEY `idx_activity_class_status_time` (`class_id`,`activity_status`,`start_time` DESC),
  CONSTRAINT `fk_activity_budget` FOREIGN KEY (`budget_id`) REFERENCES `fund_budget` (`budget_id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_activity_category` FOREIGN KEY (`category_id`) REFERENCES `activity_category` (`category_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_activity_class` FOREIGN KEY (`class_id`) REFERENCES `class_info` (`class_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_activity_publisher` FOREIGN KEY (`publisher_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_act_curr_participants` CHECK (((`current_participants` >= 0) and (`current_participants` <= `max_participants`))),
  CONSTRAINT `chk_act_mandatory_flag` CHECK ((`is_mandatory` in (0,1))),
  CONSTRAINT `chk_act_max_participants` CHECK ((`max_participants` > 0)),
  CONSTRAINT `chk_act_reward_points` CHECK ((`reward_points` >= 0)),
  CONSTRAINT `chk_act_time_order` CHECK ((`end_time` > `start_time`))
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动主信息表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `activity`
--

LOCK TABLES `activity` WRITE;
/*!40000 ALTER TABLE `activity` DISABLE KEYS */;
INSERT INTO `activity` VALUES (1,1,1,1,NULL,'IEEE荣誉班大三学年科研导师双选暨保研深造导航会','周怀瑾教授与方致远副教授现场解读直博/推免政策与实验室科研课题方向','南一楼西202学术报告厅','2026-09-20 14:30:00','2026-09-20 17:00:00','2026-09-19 22:00:00',35,32,2,1,'ENDED','大三必修导航','面向IEEE202401班全体大三同学，邀请班主任周怀瑾教授与学业导师方致远副教授系统梳理本院推免综合测评细则、CCF-A类科研训练进组双选流程及海外名校暑研申请时间轴。','2026-09-12 10:00:00'),(2,1,1,4,2,'《数据库系统原理》B+树索引优化与MVCC事务隔离期中串讲工作坊','学习委员顾言澈主讲 · 结合InnoDB源码拆解锁机制与幻读防范','东九教学楼B204智慧研讨室','2026-10-24 18:30:00','2026-10-24 21:15:00','2026-10-23 23:59:59',32,28,4,0,'ENDED','期中朋辈串讲','针对大三核心专业课《数据库系统原理》期中重难点，手推B+树分裂合并阶数计算、Redo/Undo日志两阶段提交、ReadView可见性判断算法与死锁检测实战例题，现场发放精印彩色讲义。','2026-10-18 12:30:00'),(3,1,3,2,3,'“智创中国芯，青春担使命”十一月示范主题团日暨光谷科创展研学','参访中国光谷科技会展中心自主芯片与基础软件创新成果展','中国光谷科技会展中心A馆','2026-11-08 08:30:00','2026-11-08 12:30:00','2026-11-06 22:00:00',35,32,4,1,'ENDED','十佳示范团日','围绕国产数据库、RISC-V指令集生态与光电子信息产业前沿开展沉浸式主题团日研学，重温入团誓词并围绕“青年计算机学子的卡脖子技术攻关担当”展开分组研讨。','2026-10-30 09:00:00'),(4,1,1,4,4,'ICPC/CCPC算法竞赛赛前组队夜与5小时全真封榜模拟赛','方致远副教授现场讲评动态规划优化与图论网络流压轴题','南一楼西410程序设计创新机房','2026-11-21 18:00:00','2026-11-21 23:00:00','2026-11-20 20:00:00',20,16,4,0,'ENDED','ACM备赛专场','按ACM区域赛三人一机标准赛制进行5小时全真模拟对抗（最后1小时封榜），赛后由方致远老师现场复盘斜率优化DP与最小割建模技巧，提供牛奶坚果补给包。','2026-11-15 14:00:00'),(5,1,2,1,1,'华为武汉研究所昇腾AI计算中心深度参访','零距离观摩昇腾910B算力集群与MindSpore/CANN核心研发团队闭门交流','武汉未来科技城·华为武汉研究所Z2座昇腾创新中心','2027-01-16 14:00:00','2027-01-16 18:00:00','2027-01-14 23:59:59',15,15,4,0,'FULL','名企深度参访','受华为武研所高校技术合作部邀请，深入参访昇腾AI计算中心机房样板点与鸿蒙原生研发实验室，与2018届本院杰出院友面对面探讨大模型推理算子优化与校招天才少年成长路径。因园区访客安防受限，严格限额15人！','2026-12-01 10:00:00'),(6,1,5,4,2,'班级图书角共建与期末核心题集编校志愿行动','完成南一楼图书角编码上架 + 《数据库/计网》期末核心真题LaTeX校对','南一楼西306荣誉班研讨室','2027-01-12 19:00:00','2027-01-12 21:30:00','2027-01-11 23:59:59',8,7,3,0,'OPEN','仅剩最后1席','招募8名细心负责的志愿者共同为班级图书角新增原版教材贴标编目，并对本班自编《大三秋核心课程历年真题精解》PDF进行最后轮LaTeX公式与SQL代码勘误校对，服务全班期末复习。','2026-12-03 15:00:00'),(7,1,4,5,4,'IEEE荣誉班冬日师生羽毛球联谊赛','周怀瑾教授与方致远老师披挂上阵 · 男双/混双趣味积分团体赛','西区体育馆二楼羽毛球塑胶场（5~8号场地）','2026-12-06 19:00:00','2027-01-20 21:30:00','2027-01-19 18:00:00',24,18,2,0,'OPEN','口令签到中','缓解期末课程设计与备考压力，特邀班主任周怀瑾教授、学业导师方致远老师与同学们同场切磋！现场已开启口令自助签到（签到码：882026），赛后由班长一键结算考勤与第二课堂积分。','2026-12-01 18:00:00'),(8,1,1,1,1,'大模型推理加速与向量数据库检索前沿师生午餐沙龙','围绕HNSW近似最近邻索引、KV-Cache量化与RAG混合检索展开圆桌研讨','南一楼西308分布式系统实验室会议室','2027-01-15 12:15:00','2027-01-15 13:50:00','2027-01-14 18:00:00',20,10,2,0,'OPEN','前沿午餐沙龙','周怀瑾教授课题组博士生师兄领读SIGMOD/VLDB最新向量数据库论文，欢迎对AI Infra与数据库内核交叉方向感兴趣的同学报名交流。','2026-12-04 11:00:00');
/*!40000 ALTER TABLE `activity` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `activity_category`
--

DROP TABLE IF EXISTS `activity_category`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `activity_category` (
  `category_id` int NOT NULL AUTO_INCREMENT COMMENT '活动分类主键ID',
  `category_name` varchar(50) NOT NULL COMMENT '分类中文名称',
  `category_code` varchar(30) NOT NULL COMMENT '分类英文唯一编码',
  `default_points` int NOT NULL DEFAULT '2' COMMENT '该类活动默认奖励积分',
  `badge_color` varchar(20) NOT NULL DEFAULT '#2563EB' COMMENT '前端分类标签配色HEX值',
  `sort_order` int NOT NULL DEFAULT '1' COMMENT '展示排序优先级',
  PRIMARY KEY (`category_id`),
  UNIQUE KEY `uk_act_category_name` (`category_name`),
  UNIQUE KEY `uk_act_category_code` (`category_code`),
  CONSTRAINT `chk_act_cat_points` CHECK ((`default_points` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动分类字典表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `activity_category`
--

LOCK TABLES `activity_category` WRITE;
/*!40000 ALTER TABLE `activity_category` DISABLE KEYS */;
INSERT INTO `activity_category` VALUES (1,'学术科创与竞赛','ACADEMIC_TECH',4,'#1D4ED8',1),(2,'名企参访与实践','ENTERPRISE_VISIT',4,'#0F766E',2),(3,'党团思政与主题团日','YOUTH_LEAGUE',4,'#B91C1C',3),(4,'文体联谊与身心健康','SPORTS_CULTURE',2,'#D97706',4),(5,'志愿公益与学风共建','VOLUNTEER_SERVICE',3,'#7C3AED',5);
/*!40000 ALTER TABLE `activity_category` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `activity_registration`
--

DROP TABLE IF EXISTS `activity_registration`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `activity_registration` (
  `reg_id` int NOT NULL AUTO_INCREMENT COMMENT '报名记录主键ID',
  `activity_id` int NOT NULL COMMENT '所报活动ID',
  `student_id` int NOT NULL COMMENT '报名学生ID',
  `reg_status` enum('REGISTERED','CANCELLED') NOT NULL DEFAULT 'REGISTERED' COMMENT '报名状态：REGISTERED有效报名/CANCELLED已退报取消',
  `apply_remark` varchar(200) DEFAULT NULL COMMENT '学生报名附言（如参访证件确认、分组意向等）',
  `registered_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '报名提交时间',
  `cancelled_at` datetime DEFAULT NULL COMMENT '取消退报时间',
  PRIMARY KEY (`reg_id`),
  UNIQUE KEY `uk_act_stu` (`activity_id`,`student_id`),
  KEY `fk_reg_student` (`student_id`),
  CONSTRAINT `fk_reg_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`activity_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_reg_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=272 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动学生报名记录表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `activity_registration`
--

LOCK TABLES `activity_registration` WRITE;
/*!40000 ALTER TABLE `activity_registration` DISABLE KEYS */;
INSERT INTO `activity_registration` VALUES (1,1,1,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 09:12:00',NULL),(2,1,2,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 09:24:00',NULL),(3,1,3,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 09:36:00',NULL),(4,1,4,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 09:48:00',NULL),(5,1,5,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 10:00:00',NULL),(6,1,6,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 10:12:00',NULL),(7,1,7,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 10:24:00',NULL),(8,1,8,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 10:36:00',NULL),(9,1,9,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 10:48:00',NULL),(10,1,10,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 11:00:00',NULL),(11,1,11,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 11:12:00',NULL),(12,1,12,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 11:24:00',NULL),(13,1,13,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 11:36:00',NULL),(14,1,14,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 11:48:00',NULL),(15,1,15,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 12:00:00',NULL),(16,1,16,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 12:12:00',NULL),(17,1,17,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 12:24:00',NULL),(18,1,18,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 12:36:00',NULL),(19,1,19,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 12:48:00',NULL),(20,1,20,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 13:00:00',NULL),(21,1,21,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 13:12:00',NULL),(22,1,22,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 13:24:00',NULL),(23,1,23,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 13:36:00',NULL),(24,1,24,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 13:48:00',NULL),(25,1,25,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 14:00:00',NULL),(26,1,26,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 14:12:00',NULL),(27,1,27,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 14:24:00',NULL),(28,1,28,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 14:36:00',NULL),(29,1,29,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 14:48:00',NULL),(30,1,30,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 15:00:00',NULL),(31,1,31,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 15:12:00',NULL),(32,1,32,'REGISTERED','准时参加大三科研与保研导航会','2026-09-14 15:24:00',NULL),(64,2,1,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 10:15:00',NULL),(65,2,2,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 10:30:00',NULL),(66,2,3,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 10:45:00',NULL),(67,2,4,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 11:00:00',NULL),(68,2,5,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 11:15:00',NULL),(69,2,6,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 11:30:00',NULL),(70,2,7,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 11:45:00',NULL),(71,2,8,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 12:00:00',NULL),(72,2,9,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 12:15:00',NULL),(73,2,10,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 12:30:00',NULL),(74,2,11,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 12:45:00',NULL),(75,2,12,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 13:00:00',NULL),(76,2,13,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 13:15:00',NULL),(77,2,14,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 13:30:00',NULL),(78,2,15,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 13:45:00',NULL),(79,2,16,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 14:00:00',NULL),(80,2,17,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 14:15:00',NULL),(81,2,18,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 14:30:00',NULL),(82,2,19,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 14:45:00',NULL),(83,2,20,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 15:00:00',NULL),(84,2,21,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 15:15:00',NULL),(85,2,22,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 15:30:00',NULL),(86,2,23,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 15:45:00',NULL),(87,2,24,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 16:00:00',NULL),(88,2,25,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 16:15:00',NULL),(89,2,26,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 16:30:00',NULL),(90,2,27,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 16:45:00',NULL),(91,2,28,'REGISTERED','预留彩色串讲讲义1份','2026-10-19 17:00:00',NULL),(95,3,1,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 14:10:00',NULL),(96,3,2,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 14:20:00',NULL),(97,3,3,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 14:30:00',NULL),(98,3,4,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 14:40:00',NULL),(99,3,5,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 14:50:00',NULL),(100,3,6,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 15:00:00',NULL),(101,3,7,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 15:10:00',NULL),(102,3,8,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 15:20:00',NULL),(103,3,9,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 15:30:00',NULL),(104,3,10,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 15:40:00',NULL),(105,3,11,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 15:50:00',NULL),(106,3,12,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 16:00:00',NULL),(107,3,13,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 16:10:00',NULL),(108,3,14,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 16:20:00',NULL),(109,3,15,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 16:30:00',NULL),(110,3,16,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 16:40:00',NULL),(111,3,17,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 16:50:00',NULL),(112,3,18,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 17:00:00',NULL),(113,3,19,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 17:10:00',NULL),(114,3,20,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 17:20:00',NULL),(115,3,21,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 17:30:00',NULL),(116,3,22,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 17:40:00',NULL),(117,3,23,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 17:50:00',NULL),(118,3,24,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 18:00:00',NULL),(119,3,25,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 18:10:00',NULL),(120,3,26,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 18:20:00',NULL),(121,3,27,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 18:30:00',NULL),(122,3,28,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 18:40:00',NULL),(123,3,29,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 18:50:00',NULL),(124,3,30,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 19:00:00',NULL),(125,3,31,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 19:10:00',NULL),(126,3,32,'REGISTERED','集体乘车前往光谷科技会展中心','2026-11-01 19:20:00',NULL),(158,4,1,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 19:08:00',NULL),(159,4,2,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 19:16:00',NULL),(160,4,4,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 19:32:00',NULL),(161,4,5,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 19:40:00',NULL),(162,4,7,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 19:56:00',NULL),(163,4,8,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 20:04:00',NULL),(164,4,9,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 20:12:00',NULL),(165,4,10,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 20:20:00',NULL),(166,4,12,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 20:36:00',NULL),(167,4,14,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 20:52:00',NULL),(168,4,16,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 21:08:00',NULL),(169,4,18,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 21:24:00',NULL),(170,4,20,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 21:40:00',NULL),(171,4,22,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 21:56:00',NULL),(172,4,24,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 22:12:00',NULL),(173,4,26,'REGISTERED','三人一机标准组队参加模拟赛','2026-11-16 22:28:00',NULL),(189,5,1,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:06:00',NULL),(190,5,2,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:12:00',NULL),(191,5,3,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:18:00',NULL),(192,5,4,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:24:00',NULL),(193,5,5,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:30:00',NULL),(194,5,6,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:36:00',NULL),(195,5,8,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:48:00',NULL),(196,5,9,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 12:54:00',NULL),(197,5,10,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 13:00:00',NULL),(198,5,11,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 13:06:00',NULL),(199,5,12,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 13:12:00',NULL),(200,5,13,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 13:18:00',NULL),(201,5,14,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 13:24:00',NULL),(202,5,15,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 13:30:00',NULL),(203,5,16,'REGISTERED','已填写园区访客身份证号与保密承诺书','2026-12-01 13:36:00',NULL),(204,6,1,'REGISTERED','熟悉LaTeX排版与SQL语法勘误','2026-12-03 18:10:00',NULL),(205,6,2,'REGISTERED','熟悉LaTeX排版与SQL语法勘误','2026-12-03 18:20:00',NULL),(206,6,3,'REGISTERED','熟悉LaTeX排版与SQL语法勘误','2026-12-03 18:30:00',NULL),(207,6,4,'REGISTERED','熟悉LaTeX排版与SQL语法勘误','2026-12-03 18:40:00',NULL),(208,6,5,'REGISTERED','熟悉LaTeX排版与SQL语法勘误','2026-12-03 18:50:00',NULL),(209,6,6,'REGISTERED','熟悉LaTeX排版与SQL语法勘误','2026-12-03 19:00:00',NULL),(210,6,9,'REGISTERED','熟悉LaTeX排版与SQL语法勘误','2026-12-03 19:30:00',NULL),(211,6,10,'CANCELLED','周二晚临时有大创项目中期答辩，忍痛退报释放名额给其他同学','2026-12-03 19:40:00','2026-12-04 20:15:00'),(219,7,1,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 10:09:00',NULL),(220,7,2,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 10:18:00',NULL),(221,7,3,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 10:27:00',NULL),(222,7,4,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 10:36:00',NULL),(223,7,5,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 10:45:00',NULL),(224,7,6,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 10:54:00',NULL),(225,7,7,'REGISTERED','自带球拍报名混双与男双友谊赛','2026-12-02 11:03:00',NULL),(226,7,8,'REGISTERED','原报名男双，后入围ICPC总决赛已提交竞赛公假单','2026-12-02 11:12:00',NULL),(227,7,9,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 11:21:00',NULL),(228,7,10,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 11:30:00',NULL),(229,7,11,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 11:39:00',NULL),(230,7,12,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 11:48:00',NULL),(231,7,13,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 11:57:00',NULL),(232,7,14,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 12:06:00',NULL),(233,7,15,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 12:15:00',NULL),(234,7,16,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 12:24:00',NULL),(235,7,17,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 12:33:00',NULL),(236,7,18,'REGISTERED','报名师生羽毛球团体积分赛','2026-12-02 12:42:00',NULL),(250,8,1,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 14:11:00',NULL),(251,8,2,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 14:22:00',NULL),(252,8,3,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 14:33:00',NULL),(253,8,4,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 14:44:00',NULL),(254,8,6,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 15:06:00',NULL),(255,8,9,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 15:39:00',NULL),(256,8,12,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 16:12:00',NULL),(257,8,15,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 16:45:00',NULL),(258,8,19,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 17:29:00',NULL),(259,8,24,'REGISTERED','关注HNSW向量索引与RAG混合查询优化','2026-12-04 18:24:00',NULL);
/*!40000 ALTER TABLE `activity_registration` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_before_activity_reg_insert` BEFORE INSERT ON `activity_registration` FOR EACH ROW BEGIN
    DECLARE v_title VARCHAR(120);
    DECLARE v_status VARCHAR(20);
    DECLARE v_deadline DATETIME;
    DECLARE v_max_part INT;
    DECLARE v_curr_part INT;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NEW.reg_status IS NULL THEN
        SET NEW.reg_status = 'REGISTERED';
    END IF;
    IF NEW.registered_at IS NULL THEN
        SET NEW.registered_at = NOW();
    END IF;

    IF NEW.reg_status = 'REGISTERED' THEN
        SELECT title, activity_status, reg_deadline, max_participants, current_participants
          INTO v_title, v_status, v_deadline, v_max_part, v_curr_part
          FROM activity
         WHERE activity_id = NEW.activity_id;

        IF v_not_found = 1 THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = '【报名拦截】所报名的班级活动不存在！';
        END IF;

        IF v_status IN ('ENDED', 'CANCELLED') THEN
            SET v_err_msg = CONCAT('【活动状态拦截】活动《', v_title, '》当前状态为 ', v_status, '，已停止接受报名！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF v_curr_part >= v_max_part OR v_status = 'FULL' THEN
            SET v_err_msg = CONCAT('【名额上限拦截】活动《', v_title, '》名额已满（', v_curr_part, '/', v_max_part, '），数据库触发器拒绝超额报名！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF NEW.registered_at > v_deadline THEN
            SET v_err_msg = CONCAT('【超时报名拦截】活动《', v_title, '》已于 ', DATE_FORMAT(v_deadline, '%Y-%m-%d %H:%i'), ' 截止报名！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_after_activity_reg_insert` AFTER INSERT ON `activity_registration` FOR EACH ROW BEGIN
    DECLARE v_new_cnt INT;
    DECLARE v_max_cnt INT;

    IF NEW.reg_status = 'REGISTERED' THEN
        SELECT current_participants + 1, max_participants
          INTO v_new_cnt, v_max_cnt
          FROM activity
         WHERE activity_id = NEW.activity_id;

        UPDATE activity
           SET current_participants = v_new_cnt,
               activity_status = IF(v_new_cnt >= v_max_cnt AND activity_status = 'OPEN', 'FULL', activity_status)
         WHERE activity_id = NEW.activity_id;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_before_activity_reg_update` BEFORE UPDATE ON `activity_registration` FOR EACH ROW BEGIN
    DECLARE v_title VARCHAR(120);
    DECLARE v_status VARCHAR(20);
    DECLARE v_deadline DATETIME;
    DECLARE v_max_part INT;
    DECLARE v_curr_part INT;
    DECLARE v_err_msg VARCHAR(255);

    
    IF OLD.reg_status = 'CANCELLED' AND NEW.reg_status = 'REGISTERED' THEN
        SELECT title, activity_status, reg_deadline, max_participants, current_participants
          INTO v_title, v_status, v_deadline, v_max_part, v_curr_part
          FROM activity
         WHERE activity_id = NEW.activity_id;

        IF v_status IN ('ENDED', 'CANCELLED') THEN
            SET v_err_msg = CONCAT('【重报拦截】活动《', v_title, '》已结束或取消，无法重新激活报名！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF v_curr_part >= v_max_part OR v_status = 'FULL' THEN
            SET v_err_msg = CONCAT('【名额上限拦截】活动《', v_title, '》当前名额已满（', v_curr_part, '/', v_max_part, '），无法重新报名！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF COALESCE(NEW.registered_at, NOW()) > v_deadline THEN
            SET v_err_msg = CONCAT('【超时拦截】活动《', v_title, '》已过报名截止时间，无法重新报名！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        SET NEW.registered_at = COALESCE(NEW.registered_at, NOW());
        SET NEW.cancelled_at = NULL;
    END IF;

    
    IF OLD.reg_status = 'REGISTERED' AND NEW.reg_status = 'CANCELLED' THEN
        SELECT title, activity_status
          INTO v_title, v_status
          FROM activity
         WHERE activity_id = NEW.activity_id;

        IF v_status = 'ENDED' THEN
            SET v_err_msg = CONCAT('【退报拦截】活动《', v_title, '》已结束归档，不允许事后取消报名！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF NEW.cancelled_at IS NULL THEN
            SET NEW.cancelled_at = NOW();
        END IF;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_after_activity_reg_update` AFTER UPDATE ON `activity_registration` FOR EACH ROW BEGIN
    DECLARE v_new_cnt INT;
    DECLARE v_max_cnt INT;

    
    IF OLD.reg_status = 'CANCELLED' AND NEW.reg_status = 'REGISTERED' THEN
        SELECT current_participants + 1, max_participants
          INTO v_new_cnt, v_max_cnt
          FROM activity
         WHERE activity_id = NEW.activity_id;

        UPDATE activity
           SET current_participants = v_new_cnt,
               activity_status = IF(v_new_cnt >= v_max_cnt AND activity_status = 'OPEN', 'FULL', activity_status)
         WHERE activity_id = NEW.activity_id;
    END IF;

    
    IF OLD.reg_status = 'REGISTERED' AND NEW.reg_status = 'CANCELLED' THEN
        SELECT GREATEST(current_participants - 1, 0), max_participants
          INTO v_new_cnt, v_max_cnt
          FROM activity
         WHERE activity_id = NEW.activity_id;

        UPDATE activity
           SET current_participants = v_new_cnt,
               activity_status = IF(v_new_cnt < v_max_cnt AND activity_status = 'FULL', 'OPEN', activity_status)
         WHERE activity_id = NEW.activity_id;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `activity_summary`
--

DROP TABLE IF EXISTS `activity_summary`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `activity_summary` (
  `summary_id` int NOT NULL AUTO_INCREMENT COMMENT '活动总结主键ID',
  `activity_id` int NOT NULL COMMENT '关联活动ID（1:1唯一总结归档）',
  `author_id` int NOT NULL COMMENT '执笔撰写总结班委ID',
  `actual_participants` int NOT NULL COMMENT '实际到场出席总人数',
  `attendance_rate` decimal(5,2) NOT NULL COMMENT '活动实际出勤率百分比（0.00~100.00）',
  `actual_expense` decimal(10,2) NOT NULL DEFAULT '0.00' COMMENT '本活动实际决算支出金额（元）',
  `satisfaction_score` decimal(3,1) NOT NULL COMMENT '参与同学匿名满意度均分（5.0分制）',
  `highlights` varchar(255) NOT NULL COMMENT '活动成果与核心亮点摘要',
  `summary_content` text NOT NULL COMMENT '活动完整复盘纪要正文',
  `attachment_name` varchar(150) DEFAULT NULL COMMENT '归档图文材料包文件名称',
  `published_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '总结归档发布时间',
  PRIMARY KEY (`summary_id`),
  UNIQUE KEY `uk_summary_activity` (`activity_id`),
  KEY `fk_summary_author` (`author_id`),
  CONSTRAINT `fk_summary_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`activity_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_summary_author` FOREIGN KEY (`author_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_sum_actual_exp` CHECK ((`actual_expense` >= 0.00)),
  CONSTRAINT `chk_sum_actual_part` CHECK ((`actual_participants` >= 0)),
  CONSTRAINT `chk_sum_attend_rate` CHECK (((`attendance_rate` >= 0.00) and (`attendance_rate` <= 100.00))),
  CONSTRAINT `chk_sum_satisfaction` CHECK (((`satisfaction_score` >= 0.0) and (`satisfaction_score` <= 5.0)))
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级活动复盘总结归档表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `activity_summary`
--

LOCK TABLES `activity_summary` WRITE;
/*!40000 ALTER TABLE `activity_summary` DISABLE KEYS */;
INSERT INTO `activity_summary` VALUES (1,1,1,31,96.88,0.00,4.9,'全班31人现场参会（1人获批事假），100%明确大三科研训练导师意向与推免准备路径','本次导航会历时两个半小时，周怀瑾教授结合近三届IEEE荣誉班毕业生深造去向数据（直博清华/北大/浙大/本校比例达84%），系统剖析了大三学年专业核心课稳绩点与科研论文产出的节奏平衡；方致远副教授详细介绍了学院6个省部级重点实验室的本科生开放课题。会后全班32名同学均在一周内完成了科研导师双向互选签约。','IEEE202401_大三科研双选与保研政策导航会纪要及PPT合集.zip','2026-09-21 20:00:00'),(2,2,4,27,96.43,180.00,5.0,'手推B+树阶数与MVCC可见性链，助力全班《数据库系统原理》期中测验均分达89.6分','学习委员顾言澈精心编撰28页彩色核心讲义，带领到场27名同学从磁盘页16KB结构推算三层B+树千万级承载量，并现场在MySQL 8.0命令行双窗口演示REPEATABLE READ与SERIALIZABLE隔离级别下的Next-Key Lock加锁边界。期中随堂测验我班平均分高出年级均值7.4分，零不及格。','数据库系统原理_期中同伴串讲彩色讲义与SQL实验脚本.pdf','2026-10-26 19:30:00'),(3,3,2,30,93.75,520.00,4.8,'沉浸式走读光谷自主芯片与基础软件展厅，获评学院十一月“优秀示范主题团日”一等奖','团支部30名同学（1名ICPC南京站参赛公假）走进中国光谷科技会展中心，系统观摩了国产三维NAND闪存、光通信芯片及分布式企业级数据库展台。在圆桌微团课环节，6个学习小组围绕“从课堂ER图设计到金融级高可用内核研发的距离”展开热烈思辨，活动新闻稿被学院官方公众号头条录用。','IEEE202401团支部_十一月光谷科创展示范主题团日图文归档.pdf','2026-11-10 18:00:00'),(4,4,4,16,100.00,240.00,4.9,'5支三人队伍全真封榜鏖战5小时，最高解出9题，成功磨合年底EC-Final与省赛梯队','16名报名同学100%准时参战，采用DOMjudge标准评测环境投放11道ICPC区域赛真题。前4小时各队交替领先，最后1小时封榜阶段周子墨、顾言澈、陈星河所在队伍压哨绝杀树链剖分难题。赛后方致远老师逐题拆解状态压缩技巧，极大提振了班级算法竞赛梯队士气。','2026秋_IEEE班算法组队夜榜单与题解代码包.tar.gz','2026-11-22 21:00:00');
/*!40000 ALTER TABLE `activity_summary` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `award_candidate`
--

DROP TABLE IF EXISTS `award_candidate`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `award_candidate` (
  `candidate_id` int NOT NULL AUTO_INCREMENT COMMENT '候选人记录主键ID',
  `poll_id` int NOT NULL COMMENT '所属评优项目ID',
  `student_id` int NOT NULL COMMENT '参评候选学生ID',
  `gpa_score` decimal(3,2) NOT NULL COMMENT '参评学年加权平均学分绩点GPA（5.0/4.0制）',
  `honor_tags` varchar(200) NOT NULL COMMENT '代表性竞赛科研与社会工作荣誉标签',
  `achievement_statement` text NOT NULL COMMENT '个人竞选陈述与主要先进事迹',
  `qualify_status` enum('PENDING','QUALIFIED','REJECTED') NOT NULL DEFAULT 'PENDING' COMMENT '参评资格审查状态：PENDING待审/QUALIFIED资格有效/REJECTED不符条件',
  `review_remark` varchar(200) DEFAULT NULL COMMENT '导师或评议小组资格审查意见',
  `vote_count` int NOT NULL DEFAULT '0' COMMENT '当前累计有效得票数',
  `applied_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '提交参评申请时间',
  PRIMARY KEY (`candidate_id`),
  UNIQUE KEY `uk_poll_stu` (`poll_id`,`student_id`),
  KEY `fk_candidate_student` (`student_id`),
  CONSTRAINT `fk_candidate_poll` FOREIGN KEY (`poll_id`) REFERENCES `award_poll` (`poll_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_candidate_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_candidate_gpa` CHECK (((`gpa_score` >= 0.00) and (`gpa_score` <= 5.00))),
  CONSTRAINT `chk_candidate_votes` CHECK ((`vote_count` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=12 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='评优候选人风采申报与实时得票表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `award_candidate`
--

LOCK TABLES `award_candidate` WRITE;
/*!40000 ALTER TABLE `award_candidate` DISABLE KEYS */;
INSERT INTO `award_candidate` VALUES (1,1,4,3.96,'专业排名第1,ICPC亚洲区域赛金牌,全国计算机系统能力大赛一等奖','大二学年加权平均分94.8（GPA 3.96/4.00，专业1/128），以共同一作在CCF-B类会议发表存储索引论文1篇，担任学习委员期间组织6场核心课串讲，带动班级零挂科。','QUALIFIED','周怀瑾教授审定：学业与科研竞赛双优，符合国奖参评条件。',26,'2026-10-06 15:00:00'),(2,1,1,3.93,'专业排名第2,校三好学生标兵,中国软件杯全国一等奖','大二学年GPA 3.93，主持国家级大创项目《云原生HTAP数据库自适应分区调度》获评优秀，连任两届IEEE荣誉班班长，带领班级获评校级“优良学风标兵班”。','QUALIFIED','周怀瑾教授审定：综合素质全面，科创与班务实绩突出，资格有效。',22,'2026-10-06 16:10:00'),(3,1,2,3.91,'专业排名第4,校优秀共青团干部,全国大学生英语竞赛特等奖','学年GPA 3.91，雅思8.0分，作为团支书策划组织8次主题团日活动，支部获评校“十佳活力团支部”，积极参与开源社区文档国际化贡献。','QUALIFIED','周怀瑾教授审定：品学兼优，团建引领成效显著，资格有效。',10,'2026-10-06 17:20:00'),(4,1,9,3.88,'专业排名第6,全国大学生数学建模竞赛国家二等奖,院自强之星','学年GPA 3.88，深耕机器学习与医疗影像分割课题，累计志愿服务时长超120小时，热心为班级同学解答高等代数与概率统计疑难。','QUALIFIED','周怀瑾教授审定：成绩优异，数模竞赛成绩扎实，资格有效。',6,'2026-10-06 19:00:00'),(5,2,1,3.93,'班长,优良学风标兵班负责人,名企参访统筹人','本学期统筹大三科研双选导航会、华为武研所昇腾参访等重点活动，建立必读通知未读精准督办机制，全心全意做好师生沟通桥梁。','QUALIFIED','许清如老师审定：政治素质过硬，统筹协调能力强，资格通过。',18,'2026-11-29 14:00:00'),(6,2,2,3.91,'团支书,十佳示范团日主策划,支部青年大学习100%参学','策划十一月光谷科创展示范主题团日获院一等奖，规范组织国奖与评优民主评议，持续提升团支部凝聚力与思想引领力。','QUALIFIED','许清如老师审定：团务工作细致规范，群众基础扎实，资格通过。',14,'2026-11-29 14:30:00'),(7,2,3,3.87,'生活委员,阳光班费零差错管家,支付宝小荷包双签倡议人','本学期完成3000元班费收缴对账、5项专项预算编制及6笔支出票据初审，做到每一分钱发票可查、流水透明，守护全班同学共同资金。','QUALIFIED','许清如老师审定：财务账目一清二楚，服务细致周到，资格通过。',15,'2026-11-29 15:10:00'),(8,2,4,3.96,'学习委员,数据库期中串讲主讲人,班级图书角主理人','主讲《数据库系统原理》期中串讲助力班级均分89.6分，筹建南一楼班级原版专业图书角并组织期末真题题集LaTeX勘误志愿行动。','QUALIFIED','许清如老师审定：学风引领作用极其显著，深受同学好评，资格通过。',20,'2026-11-29 16:00:00'),(9,2,5,3.82,'文体委员,冬日师生羽毛球赛组织者,院运会男子4×100米亚军','组织冬日师生羽毛球联谊赛与秋季夜跑打卡群，带动全班同学走出实验室强健体魄，妥善保管班级文体训练器材。','QUALIFIED','许清如老师审定：文体活动组织活跃，师生互动氛围浓厚，资格通过。',10,'2026-11-29 16:40:00'),(10,2,6,3.85,'宣传委员,院公众号头条撰稿人,班级荣誉档案主编','累计采写班级ICPC夺金喜报、主题团日纪实等高质量推文9篇，精心排版学期工作简报与活动摄影集，讲好IEEE荣誉班故事。','QUALIFIED','许清如老师审定：文笔功底扎实，班级文化建设贡献突出，资格通过。',11,'2026-11-29 17:15:00'),(11,2,24,3.79,'宿舍长,开源硬件兴趣小组召集人,志愿服务积极分子','担任沁苑3栋405寝室长（获评院文明寝室），自发组织嵌入式RISC-V开发板学习小组，特补充申报参与校级优秀学生干部评选。','PENDING','待辅导员许清如老师核验寝室长任职满一学年证明材料。',0,'2026-12-05 20:00:00');
/*!40000 ALTER TABLE `award_candidate` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_cdc_after_candidate_update` AFTER UPDATE ON `award_candidate` FOR EACH ROW BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT '评优评议监督组';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.qualify_status <=> NEW.qualify_status) THEN
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        SET v_not_found = 0;
        SELECT CONCAT(t.real_name, '（评优监督教师）')
          INTO v_actor
          FROM award_poll ap
          JOIN teacher t ON t.teacher_id = ap.supervisor_teacher_id
         WHERE ap.poll_id = NEW.poll_id;
        IF v_not_found = 1 THEN
            SET v_actor = '评优评议监督组';
        END IF;

        SET v_changed = JSON_ARRAY('qualify_status');
        IF NOT (OLD.review_remark <=> NEW.review_remark) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'review_remark');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'candidate_id', OLD.candidate_id,
            'poll_id', OLD.poll_id,
            'student_id', OLD.student_id,
            'gpa_score', OLD.gpa_score,
            'qualify_status', OLD.qualify_status,
            'review_remark', OLD.review_remark
        );
        SET v_new_json = JSON_OBJECT(
            'candidate_id', NEW.candidate_id,
            'poll_id', NEW.poll_id,
            'student_id', NEW.student_id,
            'gpa_score', NEW.gpa_score,
            'qualify_status', NEW.qualify_status,
            'review_remark', NEW.review_remark
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'award_candidate', '|',
                CAST(NEW.candidate_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'award_candidate',
            CAST(NEW.candidate_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            NOW()
        );
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `award_poll`
--

DROP TABLE IF EXISTS `award_poll`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `award_poll` (
  `poll_id` int NOT NULL AUTO_INCREMENT COMMENT '评优投票项目主键ID',
  `class_id` int NOT NULL COMMENT '所属班级ID',
  `creator_id` int NOT NULL COMMENT '组织发起班委ID',
  `supervisor_teacher_id` int DEFAULT NULL COMMENT '全程监督指导教师ID',
  `poll_title` varchar(120) NOT NULL COMMENT '评优评先项目名称',
  `term_name` varchar(40) NOT NULL COMMENT '评选所属学年学期',
  `poll_category` varchar(50) NOT NULL COMMENT '奖项类别（国家级奖学金/校级优秀学生干部/单项标兵）',
  `award_quota` int NOT NULL COMMENT '本班拟推荐差额当选名额数',
  `max_votes_per_student` int NOT NULL COMMENT '每名本班学生最多可投选票上限',
  `is_anonymous` tinyint(1) NOT NULL DEFAULT '1' COMMENT '是否无记名投票：1匿名民主评议/0实名投票',
  `description` text NOT NULL COMMENT '评选标准、差额规则与民主评议说明',
  `start_time` datetime NOT NULL COMMENT '民主投票通道开启时间',
  `end_time` datetime NOT NULL COMMENT '民主投票通道截止时间',
  `poll_status` enum('UPCOMING','VOTING','ENDED') NOT NULL DEFAULT 'VOTING' COMMENT '项目状态：UPCOMING即将启动/VOTING投票进行中/ENDED已公示归档',
  PRIMARY KEY (`poll_id`),
  KEY `fk_poll_class` (`class_id`),
  KEY `fk_poll_creator` (`creator_id`),
  KEY `fk_poll_supervisor` (`supervisor_teacher_id`),
  CONSTRAINT `fk_poll_class` FOREIGN KEY (`class_id`) REFERENCES `class_info` (`class_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_poll_creator` FOREIGN KEY (`creator_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_poll_supervisor` FOREIGN KEY (`supervisor_teacher_id`) REFERENCES `teacher` (`teacher_id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `chk_poll_anonymous` CHECK ((`is_anonymous` in (0,1))),
  CONSTRAINT `chk_poll_award_quota` CHECK ((`award_quota` > 0)),
  CONSTRAINT `chk_poll_max_votes` CHECK ((`max_votes_per_student` > 0)),
  CONSTRAINT `chk_poll_time_order` CHECK ((`end_time` > `start_time`))
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级评优评先民主投票项目表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `award_poll`
--

LOCK TABLES `award_poll` WRITE;
/*!40000 ALTER TABLE `award_poll` DISABLE KEYS */;
INSERT INTO `award_poll` VALUES (1,1,2,1,'2025-2026学年国家奖学金暨IEEE院长特别奖班级民主推荐评议','2025-2026学年','国家级与院级最高荣誉',2,2,1,'依据《计算机与电子信息学院本科生国家奖学金评审实施细则》，参评人学年GPA须位列专业前10%且无挂科记录。经个人答辩与导师资格审核，全班同学进行无记名民主推荐（每人限投2票，前2名推荐上报学院评审委员会）。','2026-10-08 08:00:00','2026-10-15 22:00:00','ENDED'),(2,1,2,2,'2026-2027学年第一学期“校级优秀学生干部”民主评议投票','2026-2027学年第一学期','校级社会工作标兵',3,3,1,'面向本学期在班级日常治理、党团建设、阳光财务、学风帮扶与文体宣传工作中表现突出的学生骨干开展差额民主评议。全班32名同学无记名投票，每人最多可投3票，数据库触发器实时校验防刷票并利用RANK()窗口函数计算实时排名。','2026-12-01 08:00:00','2027-01-20 23:59:59','VOTING');
/*!40000 ALTER TABLE `award_poll` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `award_vote`
--

DROP TABLE IF EXISTS `award_vote`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `award_vote` (
  `vote_id` int NOT NULL AUTO_INCREMENT COMMENT '选票明细主键ID',
  `candidate_id` int NOT NULL COMMENT '所支持候选人记录ID',
  `voter_student_id` int NOT NULL COMMENT '投票学生ID（防刷票唯一核验，前端匿名展示）',
  `voter_comment` varchar(200) DEFAULT NULL COMMENT '匿名民主评议推荐语',
  `voted_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '投票提交时间',
  PRIMARY KEY (`vote_id`),
  UNIQUE KEY `uk_cand_voter` (`candidate_id`,`voter_student_id`),
  KEY `fk_vote_voter_stu` (`voter_student_id`),
  CONSTRAINT `fk_vote_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `award_candidate` (`candidate_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_vote_voter_stu` FOREIGN KEY (`voter_student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=214 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='评优民主投票选票记录表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `award_vote`
--

LOCK TABLES `award_vote` WRITE;
/*!40000 ALTER TABLE `award_vote` DISABLE KEYS */;
INSERT INTO `award_vote` VALUES (1,1,1,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 10:20:00'),(2,1,2,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 10:40:00'),(3,1,3,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 11:00:00'),(4,1,4,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 11:20:00'),(5,1,5,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 11:40:00'),(6,1,6,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 12:00:00'),(7,1,7,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 12:20:00'),(8,1,8,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 12:40:00'),(9,1,9,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 13:00:00'),(10,1,10,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 13:20:00'),(11,1,11,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 13:40:00'),(12,1,12,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 14:00:00'),(13,1,13,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 14:20:00'),(14,1,14,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 14:40:00'),(15,1,15,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 15:00:00'),(16,1,16,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 15:20:00'),(17,1,17,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 15:40:00'),(18,1,18,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 16:00:00'),(19,1,19,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 16:20:00'),(20,1,20,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 16:40:00'),(21,1,21,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 17:00:00'),(22,1,22,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 17:20:00'),(23,1,23,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 17:40:00'),(24,1,24,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 18:00:00'),(25,1,25,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 18:20:00'),(26,1,26,'学委期中串讲干货满满，科研与GPA双第一实至名归！','2026-10-09 18:40:00'),(32,2,1,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 14:22:00'),(33,2,2,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 14:44:00'),(34,2,4,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 15:28:00'),(35,2,5,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 15:50:00'),(36,2,7,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 16:34:00'),(37,2,9,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 17:18:00'),(38,2,12,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 18:24:00'),(39,2,14,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 19:08:00'),(40,2,16,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 19:52:00'),(41,2,10,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 17:40:00'),(42,2,3,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 15:06:00'),(43,2,6,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 16:12:00'),(44,2,8,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 16:56:00'),(45,2,13,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 18:46:00'),(46,2,15,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 19:30:00'),(47,2,27,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 23:54:00'),(48,2,28,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-11 00:16:00'),(49,2,11,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-10 18:02:00'),(50,2,29,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-11 00:38:00'),(51,2,30,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-11 01:00:00'),(52,2,31,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-11 01:22:00'),(53,2,32,'林班长两年如一日为班级付出，大创与竞赛成绩非常硬核！','2026-10-11 01:44:00'),(63,3,17,'团支书认真负责，英语与综合素养极佳！','2026-10-11 21:06:00'),(64,3,18,'团支书认真负责，英语与综合素养极佳！','2026-10-11 21:24:00'),(65,3,19,'团支书认真负责，英语与综合素养极佳！','2026-10-11 21:42:00'),(66,3,20,'团支书认真负责，英语与综合素养极佳！','2026-10-11 22:00:00'),(67,3,21,'团支书认真负责，英语与综合素养极佳！','2026-10-11 22:18:00'),(68,3,22,'团支书认真负责，英语与综合素养极佳！','2026-10-11 22:36:00'),(69,3,23,'团支书认真负责，英语与综合素养极佳！','2026-10-11 22:54:00'),(70,3,24,'团支书认真负责，英语与综合素养极佳！','2026-10-11 23:12:00'),(71,3,25,'团支书认真负责，英语与综合素养极佳！','2026-10-11 23:30:00'),(72,3,26,'团支书认真负责，英语与综合素养极佳！','2026-10-11 23:48:00'),(78,4,27,'数模国奖与志愿服务榜样，加油！','2026-10-13 06:15:00'),(79,4,28,'数模国奖与志愿服务榜样，加油！','2026-10-13 06:40:00'),(80,4,29,'数模国奖与志愿服务榜样，加油！','2026-10-13 07:05:00'),(81,4,30,'数模国奖与志愿服务榜样，加油！','2026-10-13 07:30:00'),(82,4,31,'数模国奖与志愿服务榜样，加油！','2026-10-13 07:55:00'),(83,4,32,'数模国奖与志愿服务榜样，加油！','2026-10-13 08:20:00'),(85,8,1,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 12:15:00'),(86,8,2,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 12:30:00'),(87,8,5,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 13:15:00'),(88,8,7,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 13:45:00'),(89,8,9,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 14:15:00'),(90,8,12,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 15:00:00'),(91,8,14,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 15:30:00'),(92,8,16,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 16:00:00'),(93,8,18,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 16:30:00'),(94,8,20,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 17:00:00'),(95,8,10,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 14:30:00'),(96,8,3,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 12:45:00'),(97,8,6,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 13:30:00'),(98,8,8,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 14:00:00'),(99,8,13,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 15:15:00'),(100,8,15,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 15:45:00'),(101,8,17,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 16:15:00'),(102,8,19,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 16:45:00'),(103,8,11,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 14:45:00'),(104,8,29,'数据库串讲和图书角真正帮到了每一位同学，力挺学委！','2026-12-02 19:15:00'),(116,5,2,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 15:28:00'),(117,5,3,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 15:42:00'),(118,5,4,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 15:56:00'),(119,5,6,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 16:24:00'),(120,5,7,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 16:38:00'),(121,5,8,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 16:52:00'),(122,5,9,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 17:06:00'),(123,5,10,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 17:20:00'),(124,5,11,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 17:34:00'),(125,5,12,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 17:48:00'),(126,5,21,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 19:54:00'),(127,5,22,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 20:08:00'),(128,5,23,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 20:22:00'),(129,5,24,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 20:36:00'),(130,5,25,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 20:50:00'),(131,5,26,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 21:04:00'),(132,5,27,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 21:18:00'),(133,5,28,'华为参访和日常班务井井有条，有担当的好班长！','2026-12-02 21:32:00'),(147,7,1,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 10:16:00'),(148,7,2,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 10:32:00'),(149,7,4,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 11:04:00'),(150,7,5,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 11:20:00'),(151,7,6,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 11:36:00'),(152,7,13,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 13:28:00'),(153,7,14,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 13:44:00'),(154,7,15,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 14:00:00'),(155,7,16,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 14:16:00'),(156,7,17,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 14:32:00'),(157,7,21,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 15:36:00'),(158,7,22,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 15:52:00'),(159,7,23,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 16:08:00'),(160,7,29,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 17:44:00'),(161,7,30,'阳光班费账本做得太细致透明了，生活委员辛苦啦！','2026-12-03 18:00:00'),(162,6,1,'光谷示范主题团日组织得特别棒！','2026-12-03 16:18:00'),(163,6,3,'光谷示范主题团日组织得特别棒！','2026-12-03 16:54:00'),(164,6,4,'光谷示范主题团日组织得特别棒！','2026-12-03 17:12:00'),(165,6,8,'光谷示范主题团日组织得特别棒！','2026-12-03 18:24:00'),(166,6,9,'光谷示范主题团日组织得特别棒！','2026-12-03 18:42:00'),(167,6,10,'光谷示范主题团日组织得特别棒！','2026-12-03 19:00:00'),(168,6,18,'光谷示范主题团日组织得特别棒！','2026-12-03 21:24:00'),(169,6,19,'光谷示范主题团日组织得特别棒！','2026-12-03 21:42:00'),(170,6,20,'光谷示范主题团日组织得特别棒！','2026-12-03 22:00:00'),(171,6,24,'光谷示范主题团日组织得特别棒！','2026-12-03 23:12:00'),(172,6,25,'光谷示范主题团日组织得特别棒！','2026-12-03 23:30:00'),(173,6,26,'光谷示范主题团日组织得特别棒！','2026-12-03 23:48:00'),(174,6,31,'光谷示范主题团日组织得特别棒！','2026-12-04 01:18:00'),(175,6,32,'光谷示范主题团日组织得特别棒！','2026-12-04 01:36:00'),(177,9,5,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 12:40:00'),(178,9,11,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 14:40:00'),(179,9,12,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 15:00:00'),(180,9,13,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 15:20:00'),(181,9,14,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 15:40:00'),(182,9,27,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 20:00:00'),(183,9,28,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 20:20:00'),(184,9,30,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 21:00:00'),(185,9,31,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 21:20:00'),(186,9,32,'师生羽毛球赛氛围拉满，点赞文体委员！','2026-12-04 21:40:00'),(192,10,15,'每次班级喜报和摄影海报都审美在线！','2026-12-04 23:30:00'),(193,10,16,'每次班级喜报和摄影海报都审美在线！','2026-12-04 23:52:00'),(194,10,17,'每次班级喜报和摄影海报都审美在线！','2026-12-05 00:14:00'),(195,10,18,'每次班级喜报和摄影海报都审美在线！','2026-12-05 00:36:00'),(196,10,19,'每次班级喜报和摄影海报都审美在线！','2026-12-05 00:58:00'),(197,10,20,'每次班级喜报和摄影海报都审美在线！','2026-12-05 01:20:00'),(198,10,21,'每次班级喜报和摄影海报都审美在线！','2026-12-05 01:42:00'),(199,10,27,'每次班级喜报和摄影海报都审美在线！','2026-12-05 03:54:00'),(200,10,28,'每次班级喜报和摄影海报都审美在线！','2026-12-05 04:16:00'),(201,10,30,'每次班级喜报和摄影海报都审美在线！','2026-12-05 05:00:00'),(202,10,31,'每次班级喜报和摄影海报都审美在线！','2026-12-05 05:22:00');
/*!40000 ALTER TABLE `award_vote` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_before_award_vote_insert` BEFORE INSERT ON `award_vote` FOR EACH ROW BEGIN
    DECLARE v_poll_id INT;
    DECLARE v_qualify_status VARCHAR(20);
    DECLARE v_poll_title VARCHAR(120);
    DECLARE v_max_votes INT;
    DECLARE v_start_time DATETIME;
    DECLARE v_end_time DATETIME;
    DECLARE v_poll_status VARCHAR(20);
    DECLARE v_voted_cnt INT DEFAULT 0;
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE v_vote_time DATETIME;
    DECLARE v_err_msg VARCHAR(255);
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NEW.voted_at IS NULL THEN
        SET NEW.voted_at = NOW();
    END IF;
    SET v_vote_time = NEW.voted_at;

    SELECT ac.poll_id, ac.qualify_status,
           ap.poll_title, ap.max_votes_per_student, ap.start_time, ap.end_time, ap.poll_status
      INTO v_poll_id, v_qualify_status,
           v_poll_title, v_max_votes, v_start_time, v_end_time, v_poll_status
      FROM award_candidate ac
      JOIN award_poll ap ON ap.poll_id = ac.poll_id
     WHERE ac.candidate_id = NEW.candidate_id;

    IF v_not_found = 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【投票拦截】目标评优候选人不存在！';
    END IF;

    
    IF v_poll_status <> 'VOTING' OR v_vote_time < v_start_time OR v_vote_time > v_end_time THEN
        SET v_err_msg = CONCAT('【非投票期拦截】评优项目《', v_poll_title, '》当前状态为 ', v_poll_status, ' 或不在有效投票时段内！');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;

    
    IF v_qualify_status <> 'QUALIFIED' THEN
        SET v_err_msg = CONCAT('【资格未审拦截】该候选人当前资格审查状态为 ', v_qualify_status, '，仅可对 QUALIFIED 候选人投票！');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;

    
    SELECT COUNT(*)
      INTO v_voted_cnt
      FROM award_vote av
      JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
     WHERE ac.poll_id = v_poll_id
       AND av.voter_student_id = NEW.voter_student_id;

    IF v_voted_cnt >= v_max_votes THEN
        SET v_err_msg = CONCAT(
            '【防刷票拦截】您在《', v_poll_title,
            '》中已投满个人选票上限（', v_voted_cnt, '/', v_max_votes,
            ' 票），数据库内核拒绝超额投票！'
        );
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_after_award_vote_insert` AFTER INSERT ON `award_vote` FOR EACH ROW BEGIN
    UPDATE award_candidate
       SET vote_count = vote_count + 1
     WHERE candidate_id = NEW.candidate_id;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `checkin_record`
--

DROP TABLE IF EXISTS `checkin_record`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `checkin_record` (
  `checkin_id` int NOT NULL AUTO_INCREMENT COMMENT '考勤明细主键ID',
  `session_id` int NOT NULL COMMENT '所属签到场次ID',
  `student_id` int NOT NULL COMMENT '考勤学生ID',
  `attendance_status` enum('PRESENT','LATE','LEAVE','ABSENT') NOT NULL COMMENT '考勤状态：PRESENT正常出席/LATE迟到/LEAVE获批请假免签/ABSENT无故缺勤',
  `checkin_time` datetime DEFAULT NULL COMMENT '实际签到打卡时间（请假/缺勤为空）',
  `points_awarded` int NOT NULL DEFAULT '0' COMMENT '考勤结算实际发放积分',
  `operator_note` varchar(200) DEFAULT NULL COMMENT '考勤核验备注（如口令核验通过、联动公假单免签等）',
  PRIMARY KEY (`checkin_id`),
  UNIQUE KEY `uk_sess_stu` (`session_id`,`student_id`),
  KEY `fk_chkrec_student` (`student_id`),
  CONSTRAINT `fk_chkrec_session` FOREIGN KEY (`session_id`) REFERENCES `checkin_session` (`session_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_chkrec_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_chkrec_points` CHECK ((`points_awarded` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=179 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动签到与考勤结果明细表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `checkin_record`
--

LOCK TABLES `checkin_record` WRITE;
/*!40000 ALTER TABLE `checkin_record` DISABLE KEYS */;
INSERT INTO `checkin_record` VALUES (1,1,1,'PRESENT','2026-09-20 14:12:25',2,'现场输入口令240920核验通过'),(2,1,2,'PRESENT','2026-09-20 14:12:50',2,'现场输入口令240920核验通过'),(3,1,3,'PRESENT','2026-09-20 14:13:15',2,'现场输入口令240920核验通过'),(4,1,4,'PRESENT','2026-09-20 14:13:40',2,'现场输入口令240920核验通过'),(5,1,5,'PRESENT','2026-09-20 14:14:05',2,'现场输入口令240920核验通过'),(6,1,6,'PRESENT','2026-09-20 14:14:30',2,'现场输入口令240920核验通过'),(7,1,7,'PRESENT','2026-09-20 14:14:55',2,'现场输入口令240920核验通过'),(8,1,8,'PRESENT','2026-09-20 14:15:20',2,'现场输入口令240920核验通过'),(9,1,9,'PRESENT','2026-09-20 14:15:45',2,'现场输入口令240920核验通过'),(10,1,11,'PRESENT','2026-09-20 14:16:35',2,'现场输入口令240920核验通过'),(11,1,12,'PRESENT','2026-09-20 14:17:00',2,'现场输入口令240920核验通过'),(12,1,13,'PRESENT','2026-09-20 14:17:25',2,'现场输入口令240920核验通过'),(13,1,14,'PRESENT','2026-09-20 14:17:50',2,'现场输入口令240920核验通过'),(14,1,15,'PRESENT','2026-09-20 14:18:15',2,'现场输入口令240920核验通过'),(15,1,16,'PRESENT','2026-09-20 14:18:40',2,'现场输入口令240920核验通过'),(16,1,17,'PRESENT','2026-09-20 14:19:05',2,'现场输入口令240920核验通过'),(17,1,18,'PRESENT','2026-09-20 14:19:30',2,'现场输入口令240920核验通过'),(18,1,19,'PRESENT','2026-09-20 14:19:55',2,'现场输入口令240920核验通过'),(19,1,20,'PRESENT','2026-09-20 14:20:20',2,'现场输入口令240920核验通过'),(20,1,21,'PRESENT','2026-09-20 14:20:45',2,'现场输入口令240920核验通过'),(21,1,22,'PRESENT','2026-09-20 14:21:10',2,'现场输入口令240920核验通过'),(22,1,23,'PRESENT','2026-09-20 14:21:35',2,'现场输入口令240920核验通过'),(23,1,24,'PRESENT','2026-09-20 14:22:00',2,'现场输入口令240920核验通过'),(24,1,25,'PRESENT','2026-09-20 14:22:25',2,'现场输入口令240920核验通过'),(25,1,26,'PRESENT','2026-09-20 14:22:50',2,'现场输入口令240920核验通过'),(26,1,27,'PRESENT','2026-09-20 14:23:15',2,'现场输入口令240920核验通过'),(27,1,28,'PRESENT','2026-09-20 14:23:40',2,'现场输入口令240920核验通过'),(28,1,29,'PRESENT','2026-09-20 14:24:05',2,'现场输入口令240920核验通过'),(29,1,30,'PRESENT','2026-09-20 14:24:30',2,'现场输入口令240920核验通过'),(30,1,31,'PRESENT','2026-09-20 14:24:55',2,'现场输入口令240920核验通过'),(31,1,32,'PRESENT','2026-09-20 14:25:20',2,'现场输入口令240920核验通过'),(32,2,1,'PRESENT','2026-10-24 18:14:20',4,'现场输入口令102488核验通过'),(33,2,2,'PRESENT','2026-10-24 18:14:40',4,'现场输入口令102488核验通过'),(34,2,3,'PRESENT','2026-10-24 18:15:00',4,'现场输入口令102488核验通过'),(35,2,4,'PRESENT','2026-10-24 18:15:20',4,'现场输入口令102488核验通过'),(36,2,5,'PRESENT','2026-10-24 18:15:40',4,'现场输入口令102488核验通过'),(37,2,6,'PRESENT','2026-10-24 18:16:00',4,'现场输入口令102488核验通过'),(38,2,7,'PRESENT','2026-10-24 18:16:20',4,'现场输入口令102488核验通过'),(39,2,8,'PRESENT','2026-10-24 18:16:40',4,'现场输入口令102488核验通过'),(40,2,9,'PRESENT','2026-10-24 18:17:00',4,'现场输入口令102488核验通过'),(41,2,10,'PRESENT','2026-10-24 18:17:20',4,'现场输入口令102488核验通过'),(42,2,12,'PRESENT','2026-10-24 18:18:00',4,'现场输入口令102488核验通过'),(43,2,13,'PRESENT','2026-10-24 18:18:20',4,'现场输入口令102488核验通过'),(44,2,14,'PRESENT','2026-10-24 18:18:40',4,'现场输入口令102488核验通过'),(45,2,15,'PRESENT','2026-10-24 18:19:00',4,'现场输入口令102488核验通过'),(46,2,16,'PRESENT','2026-10-24 18:19:20',4,'现场输入口令102488核验通过'),(47,2,17,'PRESENT','2026-10-24 18:19:40',4,'现场输入口令102488核验通过'),(48,2,18,'PRESENT','2026-10-24 18:20:00',4,'现场输入口令102488核验通过'),(49,2,19,'PRESENT','2026-10-24 18:20:20',4,'现场输入口令102488核验通过'),(50,2,20,'PRESENT','2026-10-24 18:20:40',4,'现场输入口令102488核验通过'),(51,2,21,'PRESENT','2026-10-24 18:21:00',4,'现场输入口令102488核验通过'),(52,2,22,'PRESENT','2026-10-24 18:21:20',4,'现场输入口令102488核验通过'),(53,2,23,'PRESENT','2026-10-24 18:21:40',4,'现场输入口令102488核验通过'),(54,2,24,'PRESENT','2026-10-24 18:22:00',4,'现场输入口令102488核验通过'),(55,2,25,'PRESENT','2026-10-24 18:22:20',4,'现场输入口令102488核验通过'),(56,2,26,'PRESENT','2026-10-24 18:22:40',4,'现场输入口令102488核验通过'),(57,2,27,'PRESENT','2026-10-24 18:23:00',4,'现场输入口令102488核验通过'),(58,2,28,'LATE','2026-10-24 18:46:00',2,'迟到16分钟由学委补录半额积分考勤'),(63,3,1,'PRESENT','2026-11-08 08:18:18',4,'光谷会展中心入口扫码签到成功'),(64,3,2,'PRESENT','2026-11-08 08:18:36',4,'光谷会展中心入口扫码签到成功'),(65,3,3,'PRESENT','2026-11-08 08:18:54',4,'光谷会展中心入口扫码签到成功'),(66,3,4,'PRESENT','2026-11-08 08:19:12',4,'光谷会展中心入口扫码签到成功'),(67,3,5,'PRESENT','2026-11-08 08:19:30',4,'光谷会展中心入口扫码签到成功'),(68,3,6,'PRESENT','2026-11-08 08:19:48',4,'光谷会展中心入口扫码签到成功'),(69,3,7,'PRESENT','2026-11-08 08:20:06',4,'光谷会展中心入口扫码签到成功'),(70,3,9,'PRESENT','2026-11-08 08:20:42',4,'光谷会展中心入口扫码签到成功'),(71,3,10,'PRESENT','2026-11-08 08:21:00',4,'光谷会展中心入口扫码签到成功'),(72,3,11,'PRESENT','2026-11-08 08:21:18',4,'光谷会展中心入口扫码签到成功'),(73,3,12,'PRESENT','2026-11-08 08:21:36',4,'光谷会展中心入口扫码签到成功'),(74,3,13,'PRESENT','2026-11-08 08:21:54',4,'光谷会展中心入口扫码签到成功'),(75,3,14,'PRESENT','2026-11-08 08:22:12',4,'光谷会展中心入口扫码签到成功'),(76,3,15,'PRESENT','2026-11-08 08:22:30',4,'光谷会展中心入口扫码签到成功'),(77,3,16,'PRESENT','2026-11-08 08:22:48',4,'光谷会展中心入口扫码签到成功'),(78,3,17,'PRESENT','2026-11-08 08:23:06',4,'光谷会展中心入口扫码签到成功'),(79,3,18,'PRESENT','2026-11-08 08:23:24',4,'光谷会展中心入口扫码签到成功'),(80,3,19,'PRESENT','2026-11-08 08:23:42',4,'光谷会展中心入口扫码签到成功'),(81,3,20,'PRESENT','2026-11-08 08:24:00',4,'光谷会展中心入口扫码签到成功'),(82,3,21,'PRESENT','2026-11-08 08:24:18',4,'光谷会展中心入口扫码签到成功'),(83,3,22,'PRESENT','2026-11-08 08:24:36',4,'光谷会展中心入口扫码签到成功'),(84,3,23,'PRESENT','2026-11-08 08:24:54',4,'光谷会展中心入口扫码签到成功'),(85,3,24,'PRESENT','2026-11-08 08:25:12',4,'光谷会展中心入口扫码签到成功'),(86,3,25,'PRESENT','2026-11-08 08:25:30',4,'光谷会展中心入口扫码签到成功'),(87,3,26,'PRESENT','2026-11-08 08:25:48',4,'光谷会展中心入口扫码签到成功'),(88,3,27,'PRESENT','2026-11-08 08:26:06',4,'光谷会展中心入口扫码签到成功'),(89,3,28,'PRESENT','2026-11-08 08:26:24',4,'光谷会展中心入口扫码签到成功'),(90,3,29,'PRESENT','2026-11-08 08:26:42',4,'光谷会展中心入口扫码签到成功'),(91,3,30,'PRESENT','2026-11-08 08:27:00',4,'光谷会展中心入口扫码签到成功'),(92,3,31,'PRESENT','2026-11-08 08:27:18',4,'光谷会展中心入口扫码签到成功'),(94,4,1,'PRESENT','2026-11-21 17:48:22',4,'机房座位口令签到成功'),(95,4,2,'PRESENT','2026-11-21 17:48:44',4,'机房座位口令签到成功'),(96,4,4,'PRESENT','2026-11-21 17:49:28',4,'机房座位口令签到成功'),(97,4,5,'PRESENT','2026-11-21 17:49:50',4,'机房座位口令签到成功'),(98,4,7,'PRESENT','2026-11-21 17:50:34',4,'机房座位口令签到成功'),(99,4,8,'PRESENT','2026-11-21 17:50:56',4,'机房座位口令签到成功'),(100,4,9,'PRESENT','2026-11-21 17:51:18',4,'机房座位口令签到成功'),(101,4,10,'PRESENT','2026-11-21 17:51:40',4,'机房座位口令签到成功'),(102,4,12,'PRESENT','2026-11-21 17:52:24',4,'机房座位口令签到成功'),(103,4,14,'PRESENT','2026-11-21 17:53:08',4,'机房座位口令签到成功'),(104,4,16,'PRESENT','2026-11-21 17:53:52',4,'机房座位口令签到成功'),(105,4,18,'PRESENT','2026-11-21 17:54:36',4,'机房座位口令签到成功'),(106,4,20,'PRESENT','2026-11-21 17:55:20',4,'机房座位口令签到成功'),(107,4,22,'PRESENT','2026-11-21 17:56:04',4,'机房座位口令签到成功'),(108,4,24,'PRESENT','2026-11-21 17:56:48',4,'机房座位口令签到成功'),(109,4,26,'LATE','2026-11-21 18:18:00',2,'专业实验下课晚到18分钟记为迟到'),(125,5,1,'PRESENT','2026-12-06 18:50:35',0,'现场输入口令882026自助核验通过'),(126,5,2,'PRESENT','2026-12-06 18:51:10',0,'现场输入口令882026自助核验通过'),(127,5,3,'PRESENT','2026-12-06 18:51:45',0,'现场输入口令882026自助核验通过'),(128,5,4,'PRESENT','2026-12-06 18:52:20',0,'现场输入口令882026自助核验通过'),(129,5,5,'PRESENT','2026-12-06 18:52:55',0,'现场输入口令882026自助核验通过'),(130,5,6,'PRESENT','2026-12-06 18:53:30',0,'现场输入口令882026自助核验通过'),(131,5,9,'PRESENT','2026-12-06 18:55:15',0,'现场输入口令882026自助核验通过'),(132,5,10,'PRESENT','2026-12-06 18:55:50',0,'现场输入口令882026自助核验通过'),(133,5,11,'PRESENT','2026-12-06 18:56:25',0,'现场输入口令882026自助核验通过'),(134,5,12,'PRESENT','2026-12-06 18:57:00',0,'现场输入口令882026自助核验通过'),(135,5,13,'PRESENT','2026-12-06 18:57:35',0,'现场输入口令882026自助核验通过'),(136,5,14,'PRESENT','2026-12-06 18:58:10',0,'现场输入口令882026自助核验通过'),(137,5,15,'LATE','2026-12-06 18:58:45',0,'现场输入口令882026自助核验通过'),(140,1,10,'LEAVE',NULL,0,'系统联动获批请假单自动免签（单号：LV2026091901）'),(141,2,11,'LEAVE',NULL,0,'系统联动获批请假单自动免签（单号：LV2026102401）'),(142,3,8,'LEAVE',NULL,0,'系统联动获批请假单自动免签（单号：LV2026110601）'),(143,3,32,'ABSENT',NULL,0,'场次结算时未签到且无获批请假记录，系统自动记为缺勤');
/*!40000 ALTER TABLE `checkin_record` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `checkin_session`
--

DROP TABLE IF EXISTS `checkin_session`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `checkin_session` (
  `session_id` int NOT NULL AUTO_INCREMENT COMMENT '签到场次主键ID',
  `activity_id` int NOT NULL COMMENT '关联活动ID',
  `creator_id` int NOT NULL COMMENT '开启签到场次的班委ID',
  `session_title` varchar(100) NOT NULL COMMENT '签到场次名称',
  `checkin_code` char(6) NOT NULL COMMENT '6位现场核验口令码（如882026）',
  `valid_from` datetime NOT NULL COMMENT '签到通道开启时间',
  `valid_until` datetime NOT NULL COMMENT '签到通道截止时间',
  `checkin_method` enum('CODE','QR','MANUAL') NOT NULL DEFAULT 'CODE' COMMENT '签到核验方式：CODE数字口令/QR动态二维码/MANUAL人工点名',
  `session_status` enum('ACTIVE','SETTLED') NOT NULL DEFAULT 'ACTIVE' COMMENT '场次状态：ACTIVE签到进行中/SETTLED已结算考勤与积分',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '场次创建时间',
  PRIMARY KEY (`session_id`),
  KEY `fk_session_activity` (`activity_id`),
  KEY `fk_session_creator` (`creator_id`),
  CONSTRAINT `fk_session_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`activity_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_session_creator` FOREIGN KEY (`creator_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_session_valid_window` CHECK ((`valid_until` > `valid_from`))
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='活动考勤签到场次表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `checkin_session`
--

LOCK TABLES `checkin_session` WRITE;
/*!40000 ALTER TABLE `checkin_session` DISABLE KEYS */;
INSERT INTO `checkin_session` VALUES (1,1,1,'大三科研双选暨保研导航会现场口令签到','240920','2026-09-20 14:10:00','2026-09-20 15:00:00','CODE','SETTLED','2026-09-20 14:05:00'),(2,2,4,'《数据库系统原理》期中串讲工作坊签到','102488','2026-10-24 18:10:00','2026-10-24 19:00:00','CODE','SETTLED','2026-10-24 18:05:00'),(3,3,2,'十一月示范主题团日光谷展馆集合点名签到','110866','2026-11-08 08:15:00','2026-11-08 09:00:00','QR','SETTLED','2026-11-08 08:10:00'),(4,4,4,'ICPC/CCPC算法模拟赛机房上机签到','112199','2026-11-21 17:45:00','2026-11-21 18:30:00','CODE','SETTLED','2026-11-21 17:40:00'),(5,7,5,'西区体育馆羽毛球联谊赛现场口令签到','882026','2026-12-06 08:00:00','2027-01-20 22:00:00','CODE','ACTIVE','2026-12-06 08:00:00');
/*!40000 ALTER TABLE `checkin_session` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `class_announcement`
--

DROP TABLE IF EXISTS `class_announcement`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `class_announcement` (
  `announcement_id` int NOT NULL AUTO_INCREMENT COMMENT '班级公告主键ID',
  `class_id` int NOT NULL COMMENT '所属班级ID',
  `author_committee_id` int NOT NULL COMMENT '撰稿发布班委ID',
  `announcement_type` enum('RULE','HONOR','PUBLICITY','SUMMARY_BULLETIN') NOT NULL COMMENT '公告栏目：RULE班级章程制度/HONOR竞赛科研喜报/PUBLICITY评优财务公示/SUMMARY_BULLETIN学期工作简报',
  `title` varchar(150) NOT NULL COMMENT '公告文章正式标题',
  `summary_excerpt` varchar(300) NOT NULL COMMENT '公告卡片导读摘要',
  `content` text NOT NULL COMMENT '公告完整正文内容（Markdown格式）',
  `is_featured` tinyint(1) NOT NULL DEFAULT '0' COMMENT '是否精选头条展示：1头条精选/0常规文章',
  `view_count` int NOT NULL DEFAULT '0' COMMENT '累计阅读浏览次数',
  `published_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '文章发布时间',
  PRIMARY KEY (`announcement_id`),
  KEY `fk_announce_class` (`class_id`),
  KEY `fk_announce_author` (`author_committee_id`),
  CONSTRAINT `fk_announce_author` FOREIGN KEY (`author_committee_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_announce_class` FOREIGN KEY (`class_id`) REFERENCES `class_info` (`class_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_announce_featured` CHECK ((`is_featured` in (0,1))),
  CONSTRAINT `chk_announce_views` CHECK ((`view_count` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级章程制度、荣誉喜报与工作公示专栏表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `class_announcement`
--

LOCK TABLES `class_announcement` WRITE;
/*!40000 ALTER TABLE `class_announcement` DISABLE KEYS */;
INSERT INTO `class_announcement` VALUES (1,1,1,'RULE','IEEE202401 荣誉特色班班级自治章程与第二课堂量化考评细则（2026修订版）','确立“学术立班、阳光治班、民主议事”三大准则，明确第二课堂活动积分核算、必读通知回执、请假免签联动与评优差额推选制度。','### 第一章 总则\n为健全 **2024级计算机与电子信息IEEE荣誉特色班（IEEE202401）** 民主自治机制，营造严谨笃学、开放协同的拔尖创新人才成长生态，经全班同学大会表决通过并报班主任周怀瑾教授、辅导员许清如老师备案，特修订本章程。\n\n### 第二章 班委会职责分离（SoD）机制\n1. **班长与团支书**：统筹全局事务、主题团日及重要事项督办；\n2. **生活委员**：专职管理阳光班费共管专户，执行收缴核验与预算编制，但**不兼任终审权**（所有预算立项与支出报销均须经指导教师线上审批触发入账）；\n3. **学习委员、文体委员、宣传委员**：分管同伴学业帮扶、师生文体联谊与班级文化纪实。\n\n### 第三章 第二课堂活动积分与考勤联动规则\n1. 报名名额受数据库内核强约束保护，额满自动锁定，退报实时释放名额；\n2. 现场口令/扫码正常出席（`PRESENT`）获全额积分，迟到（`LATE`）折半计分；\n3. 凡在活动前提交病假、事假或学科竞赛公假并获导师批准（`APPROVED`）者，考勤结算时系统自动识别标记为免签（`LEAVE`），不计缺勤。',1,186,'2026-09-05 18:00:00'),(2,1,3,'RULE','IEEE202401 班“阳光班费”双签共管、专项预算控制与票据报销实施细则','实行“先立项预算、后凭票报销、超额内核硬拦截、流水只追加不可篡改”四道红线管理，确保每一分班费在阳光下运行。','### 一、专户共管与期初审计\n本班设立支付宝“班级小荷包”阳光专户，由生活委员苏沐晴与班主任周怀瑾教授双签监管，低水位预警线设定为 **300.00 元**。\n\n### 二、预算刚性约束（内核触发器实时守护）\n1. 任何大于 100 元的集体活动开支，须提前编制《班费专项预算申报单》，经导师审批为 `APPROVED` 后生效；\n2. 经办同学提交报销单时，必须填报 **20 位国家税务总局全电发票号码** 与开票单位全称，严禁使用白条或无税号收银小票，严禁报销私人餐饮娱乐开支；\n3. 导师点击审批通过时，MySQL 8.0 触发器将实时校验：`累计已用额度 + 本次报销金额 <= 专项预算核定总额` 且 `专户余额 >= 本次报销金额`，任何超支请求将被数据库引擎直接驳回。\n\n### 三、只追加（Append-Only）不可篡改流水\n每一笔班费缴纳与报销核销均自动生成唯一单号资金流水并实时计算 `balance_after`，数据库层已部署防修改/防删除审计触发器，确保历史账目永久可追溯。',0,142,'2026-09-10 20:00:00'),(3,1,6,'HONOR','喜报｜热烈祝贺我班学子在2026第49届ICPC亚洲区域赛与系统能力大赛斩获3金2银！','周子墨、顾言澈、陈星河等同学组成的代表队在ICPC南京站、杭州站及全国大学生计算机系统能力大赛数据库赛道勇夺桂冠，展现IEEE荣誉班硬核实力！','### 捷报频传，荣耀加冕！\n在刚刚落幕的 2026 年秋季高水平计算机学科竞赛赛季中，**IEEE202401 班** 学子在班主任周怀瑾教授与学业导师方致远副教授的悉心指导下捷报频传：\n\n- **第 49 届 ICPC 国际大学生程序设计竞赛亚洲区域赛（南京站）金牌**：周子墨（202430211008）所在校一队五小时解出 10 题，位列全国高校第 9 名，成功晋级上海 EC-Final 东亚总决赛！\n- **全国大学生计算机系统能力大赛（数据库管理系统设计赛道）全国总决赛入围暨华中赛区一等奖**：顾言澈（202430211004）、林知远（202430211001）、陈星河（202430211007）联合研发的高并发向量增强存储引擎顺利闯入深圳全国总决赛！\n- **全国大学生物联网设计竞赛全国一等奖**：沈书瑶、苏沐晴、唐语嫣团队作品《基于边缘昇腾算力的智慧实验室能耗感知系统》斩获佳绩！\n\n特向获奖同学致以最热烈的祝贺，号召全班同学见贤思齐、勇攀计算机科学高峰！',1,270,'2026-11-25 12:30:00'),(4,1,2,'PUBLICITY','2025-2026学年国家奖学金及IEEE院长特别奖班级民主推荐结果公示','经全班32名同学无记名投票与导师组资格复核，现将顾言澈（26票）、林知远（22票）两位候选人拟推荐上报结果予以公示。','### 民主评议结果公示\n根据学院奖学金评审工作安排，我班于 2026 年 10 月 8 日至 10 月 15 日通过班级事务管理平台开展了 **2025-2026 学年国家奖学金暨 IEEE 院长特别奖** 无记名民主评议。现将系统实时核验结果公示如下：\n\n| 排名 | 候选人 | 学号 | 参评GPA | 资格状态 | 有效得票 | 拟推荐结果 |\n| :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n| 第 1 名 | **顾言澈** | 202430211004 | 3.96 | QUALIFIED | 26 票 | 拟推荐国家奖学金 |\n| 第 2 名 | **林知远** | 202430211001 | 3.93 | QUALIFIED | 22 票 | 拟推荐IEEE院长特别奖 |\n| 第 3 名 | 沈书瑶 | 202430211002 | 3.91 | QUALIFIED | 10 票 | 院级一等奖学金候选 |\n| 第 4 名 | 叶知秋 | 202430211009 | 3.88 | QUALIFIED | 6 票 | 院级一等奖学金候选 |\n\n公示期为 3 个工作日，如有异议请联系班主任周怀瑾教授或辅导员许清如老师反映。',0,195,'2026-10-16 09:00:00'),(5,1,6,'SUMMARY_BULLETIN','2026秋季学期期中学风建设、示范团日与阳光财务运行综合简报','全景复盘大三上学期前十二周工作：《数据库系统原理》期中均分89.6分零挂科、4场高质量班团活动平均出勤率96.7%、阳光班费结余2230.00元账实相符。','### 一、学风与科研训练成效\n本学期全班 32 名同学 100% 完成大三科研导师双选进组；学习委员组织的《数据库系统原理》期中同伴串讲工作坊参与率高、反响热烈，期中随堂测验全班均分达 **89.6 分**，位列全院各行政班第一。\n\n### 二、第二课堂与团支部活力\n前十二周已高质量举办保研科研导航会、数据库期中串讲、光谷科创展示范主题团日、ICPC 赛前全真模拟赛共 **4 场归档活动**，累计发放第二课堂积分超 360 分次，近期还将迎来华为武研所昇腾参访、图书角志愿编校与冬日师生羽毛球联谊赛。\n\n### 三、阳光财务中期对账通报\n- 期初结转：**1,200.00 元**\n- 本期已确认班费收入（30/32人）：**3,000.00 元**\n- 累计已核销合规报销（6笔）：**1,970.00 元**\n- 专户当前可用余额：**2,230.00 元**（100% 满足收支恒等式，全部电子发票归档备查）。',0,164,'2026-12-04 20:00:00');
/*!40000 ALTER TABLE `class_announcement` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `class_fund_account`
--

DROP TABLE IF EXISTS `class_fund_account`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `class_fund_account` (
  `account_id` int NOT NULL AUTO_INCREMENT COMMENT '班费总账主键ID',
  `class_id` int NOT NULL COMMENT '所属班级ID（1:1唯一专户）',
  `manager_id` int NOT NULL COMMENT '专户主管班委ID（生活委员）',
  `account_name` varchar(100) NOT NULL COMMENT '阳光班费专户名称',
  `bank_or_channel` varchar(100) NOT NULL COMMENT '资金托管渠道说明（如支付宝班级小荷包双签专户）',
  `current_balance` decimal(10,2) NOT NULL DEFAULT '0.00' COMMENT '当前实时可用余额（元）',
  `total_income` decimal(10,2) NOT NULL DEFAULT '0.00' COMMENT '累计总收入（含期初结转与班费收缴，元）',
  `total_expense` decimal(10,2) NOT NULL DEFAULT '0.00' COMMENT '累计总支出（已核销报销单总额，元）',
  `warning_threshold` decimal(10,2) NOT NULL DEFAULT '300.00' COMMENT '账户余额低水位预警阈值（元）',
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '账户余额最后变动时间',
  PRIMARY KEY (`account_id`),
  UNIQUE KEY `uk_fund_account_class` (`class_id`),
  KEY `fk_fund_acc_manager` (`manager_id`),
  CONSTRAINT `fk_fund_acc_class` FOREIGN KEY (`class_id`) REFERENCES `class_info` (`class_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_fund_acc_manager` FOREIGN KEY (`manager_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_fund_curr_balance` CHECK ((`current_balance` >= 0.00)),
  CONSTRAINT `chk_fund_total_expense` CHECK ((`total_expense` >= 0.00)),
  CONSTRAINT `chk_fund_total_income` CHECK ((`total_income` >= 0.00)),
  CONSTRAINT `chk_fund_warn_threshold` CHECK ((`warning_threshold` >= 0.00))
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级阳光账本总账户表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `class_fund_account`
--

LOCK TABLES `class_fund_account` WRITE;
/*!40000 ALTER TABLE `class_fund_account` DISABLE KEYS */;
INSERT INTO `class_fund_account` VALUES (1,1,3,'IEEE202401班阳光班费共管专户','支付宝班级小荷包（生活委员苏沐晴 + 班主任周怀瑾教授双签监管）',2230.00,4200.00,1970.00,300.00,'2026-12-03 10:30:00');
/*!40000 ALTER TABLE `class_fund_account` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `class_info`
--

DROP TABLE IF EXISTS `class_info`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `class_info` (
  `class_id` int NOT NULL AUTO_INCREMENT COMMENT '班级主键ID',
  `class_code` varchar(20) NOT NULL COMMENT '班级唯一编码（如IEEE202401）',
  `class_name` varchar(100) NOT NULL COMMENT '班级官方全称',
  `grade_year` int NOT NULL COMMENT '入学年级（如2024）',
  `major_name` varchar(100) NOT NULL COMMENT '所属专业名称',
  `department_name` varchar(100) NOT NULL COMMENT '所属学院名称',
  `student_count` int NOT NULL DEFAULT '0' COMMENT '班级在籍学生人数',
  `advisor_summary` varchar(255) DEFAULT NULL COMMENT '班主任及导师团队概览',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '班级建档时间',
  PRIMARY KEY (`class_id`),
  UNIQUE KEY `uk_class_code` (`class_code`),
  CONSTRAINT `chk_class_grade_year` CHECK (((`grade_year` >= 2000) and (`grade_year` <= 2100))),
  CONSTRAINT `chk_class_stu_count` CHECK ((`student_count` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级基础信息表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `class_info`
--

LOCK TABLES `class_info` WRITE;
/*!40000 ALTER TABLE `class_info` DISABLE KEYS */;
INSERT INTO `class_info` VALUES (1,'IEEE202401','2024级计算机与电子信息IEEE荣誉特色班',2024,'计算机科学与技术（IEEE国际荣誉实验班）','计算机与电子信息学院',32,'班主任：周怀瑾教授（博导 / IEEE Senior Member）；辅导员：许清如老师；学业导师：方致远副教授','2024-09-01 08:30:00');
/*!40000 ALTER TABLE `class_info` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `committee_member`
--

DROP TABLE IF EXISTS `committee_member`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `committee_member` (
  `committee_id` int NOT NULL AUTO_INCREMENT COMMENT '班委任职主键ID',
  `student_id` int NOT NULL COMMENT '关联学生ID（1:1唯一任职）',
  `position_name` varchar(50) NOT NULL COMMENT '班委职务名称（如班长、团支书、生活委员等）',
  `perm_scope` enum('ALL','FINANCE','ACTIVITY','ACADEMIC','PUBLICITY') NOT NULL COMMENT '管理权限范围：ALL统筹全权/FINANCE财务管理/ACTIVITY文体活动/ACADEMIC学风科创/PUBLICITY宣传公示',
  `term_name` varchar(40) NOT NULL COMMENT '任职届次/学年学期',
  `appointed_date` date NOT NULL COMMENT '正式民主选举任命日期',
  `duty_desc` varchar(255) NOT NULL COMMENT '岗位核心职责说明',
  `is_active` tinyint(1) NOT NULL DEFAULT '1' COMMENT '是否在任状态：1在任/0已卸任',
  PRIMARY KEY (`committee_id`),
  UNIQUE KEY `uk_committee_student` (`student_id`),
  CONSTRAINT `fk_committee_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_committee_active` CHECK ((`is_active` in (0,1)))
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班委任职与权限分工表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `committee_member`
--

LOCK TABLES `committee_member` WRITE;
/*!40000 ALTER TABLE `committee_member` DISABLE KEYS */;
INSERT INTO `committee_member` VALUES (1,1,'班长','ALL','2026-2027学年','2026-09-01','统筹班级全面日常事务、名企参访联络、重要通知督办与考勤终审结算',1),(2,2,'团支书','ALL','2026-2027学年','2026-09-01','主持团支部三会两制一课、示范主题团日策划及评优评先民主评议组织',1),(3,3,'生活委员','FINANCE','2026-2027学年','2026-09-01','主管阳光班费专户、学期班费统一收缴入账、专项预算编制与票据初核',1),(4,4,'学习委员','ACADEMIC','2026-2027学年','2026-09-01','负责核心专业课期中串讲、班级图书角共建、ACM科创组队与题集编校',1),(5,5,'文体委员','ACTIVITY','2026-2027学年','2026-09-01','统筹师生羽毛球联谊赛、秋冬季体育锻炼打卡与文体器材采购管理',1),(6,6,'宣传委员','PUBLICITY','2026-2027学年','2026-09-01','主笔班级荣誉喜报、班务公开简报、活动影像采集与新媒体专栏运营',1);
/*!40000 ALTER TABLE `committee_member` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `expense_claim`
--

DROP TABLE IF EXISTS `expense_claim`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `expense_claim` (
  `claim_id` int NOT NULL AUTO_INCREMENT COMMENT '报销申请单主键ID',
  `budget_id` int NOT NULL COMMENT '所挂靠专项预算ID',
  `applicant_id` int NOT NULL COMMENT '经办报销申请学生ID',
  `auditor_teacher_id` int DEFAULT NULL COMMENT '财务终审指导教师ID',
  `claim_no` varchar(30) NOT NULL COMMENT '报销单唯一业务编号（如CLM2026102501）',
  `claim_title` varchar(120) NOT NULL COMMENT '报销事项标题',
  `claim_amount` decimal(10,2) NOT NULL COMMENT '申请报销金额（元）',
  `invoice_no` varchar(60) NOT NULL COMMENT '正规税务电子发票号码或凭证号',
  `vendor_name` varchar(120) NOT NULL COMMENT '开票商户/收款单位全称',
  `expense_date` date NOT NULL COMMENT '实际采购或消费发生日期',
  `claim_reason` text NOT NULL COMMENT '采购物资清单与用途详细说明',
  `audit_status` enum('PENDING','APPROVED','REJECTED') NOT NULL DEFAULT 'PENDING' COMMENT '审核状态：PENDING待导师审批/APPROVED已批准核销/REJECTED已驳回',
  `audit_opinion` varchar(255) DEFAULT NULL COMMENT '审批教师审核签署意见',
  `audited_at` datetime DEFAULT NULL COMMENT '教师完成审批时间',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '报销单发起提交时间',
  PRIMARY KEY (`claim_id`),
  UNIQUE KEY `uk_expense_claim_no` (`claim_no`),
  KEY `fk_claim_applicant` (`applicant_id`),
  KEY `fk_claim_auditor` (`auditor_teacher_id`),
  KEY `idx_expense_claim_bgt_status` (`budget_id`,`audit_status`,`created_at` DESC),
  CONSTRAINT `fk_claim_applicant` FOREIGN KEY (`applicant_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_claim_auditor` FOREIGN KEY (`auditor_teacher_id`) REFERENCES `teacher` (`teacher_id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_claim_budget` FOREIGN KEY (`budget_id`) REFERENCES `fund_budget` (`budget_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_claim_positive_amt` CHECK ((`claim_amount` > 0.00))
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班费支出报销申请与审批单表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `expense_claim`
--

LOCK TABLES `expense_claim` WRITE;
/*!40000 ALTER TABLE `expense_claim` DISABLE KEYS */;
INSERT INTO `expense_claim` VALUES (1,1,1,1,'CLM2026101501','名企参访校企协议大巴预约定金及学术交流纪念铭牌制作',450.00,'26422000000081920105','武汉扬子江客运旅游有限公司','2026-10-15','支付华为武汉研究所参访33座协议大巴定金350元及亚克力水晶致谢铭牌制作费100元，附全电发票。','APPROVED','票据正规，校企参访交通与铭牌开支属实，准予核销。','2026-10-16 14:30:00','2026-10-15 19:20:00'),(2,2,4,1,'CLM2026102401','《数据库系统原理》期中串讲彩色讲义印制35套与白板笔耗材',180.00,'26422000000083411209','武汉市洪山区喻园图文快印中心','2026-10-24','印制B+树与MVCC核心考点串讲讲义35册（4.5元/册共157.5元）及得力白板笔墨水套装22.5元。','APPROVED','期中串讲反响良好，讲义文印清单核对无误，同意报销。','2026-10-25 11:10:00','2026-10-24 21:40:00'),(3,3,2,1,'CLM2026110801','十一月示范主题团日光谷科创展往返大巴与团徽旗帜物资',520.00,'26422000000086754318','武汉光谷现代会展服务有限公司','2026-11-08','全班32人赴光谷科技会展中心主题研学包车420元、定制IEEE荣誉团支部横幅与团徽套装100元。','APPROVED','示范主题团日集体研学交通与团务物资相符，同意核销。','2026-11-09 16:20:00','2026-11-08 20:15:00'),(4,2,4,1,'CLM2026111701','班级图书角首批计算机经典原版影印教材采购（6册）',300.00,'26422000000088120944','北京京东世纪信息技术有限公司','2026-11-17','采购《Database System Concepts (7th)》《Operating Systems: Three Easy Pieces》《DDIA》等6册图书供全班借阅。','APPROVED','图书已登记入班级图书角资产台账，京东全电发票有效，同意核销。','2026-11-18 09:45:00','2026-11-17 18:30:00'),(5,4,4,1,'CLM2026112101','ICPC/CCPC赛前5小时全真模拟赛算法组队夜能量补给包',240.00,'26422000000089903127','中百仓储超市有限公司校内生活广场店','2026-11-21','采购参赛组队同学纯牛奶2箱、混合每日坚果与A4演算草稿纸5包，全员签字领用清单已附。','APPROVED','备赛模拟夜后勤保障物资领用完备，准予报销。','2026-11-22 15:00:00','2026-11-21 22:30:00'),(6,4,5,1,'CLM2026120201','冬日师生羽毛球联谊赛亚狮龙4号用球两桶及场地预定费',280.00,'26422000000091204588','迪卡侬体育用品（武汉光谷店）及校体育场馆中心','2026-12-02','采购RSL亚狮龙4号耐打羽毛球2桶（180元）及西区体育馆4片塑胶羽毛球场2小时包场费（100元）。','APPROVED','师生羽毛球联谊赛场地凭证与用球发票齐全，准予核销。','2026-12-03 10:30:00','2026-12-02 19:45:00'),(7,3,5,1,'CLM2026111002','主题团日结束后部分班委校外奶茶餐饮小票报销',150.00,'NO-TAX-RECEIPT-1110','校外街边饮品店（仅收银条无税号发票）','2026-11-09','团日活动复盘讨论期间购买饮品点心费用申请报销。','REJECTED','驳回：根据阳光班费管理规定，班费严禁报销私人餐饮娱乐开支，且缺少正规税务电子发票。','2026-11-11 10:15:00','2026-11-10 21:00:00'),(8,1,3,NULL,'CLM2026120501','华为武研所昇腾AI参访学习手册精印16册与随行矿泉水采购',260.00,'26422000000092660132','武汉喻园图文设计工作室','2026-12-05','印制华为昇腾CANN架构预习导读手册与企业导师提问集16册（200元）及农夫山泉2箱（60元），票据齐全待审。','PENDING',NULL,NULL,'2026-12-05 16:40:00'),(9,2,4,NULL,'CLM2026120601','期末核心专业课历年真题精编题集彩色胶装加印36册',180.00,'26422000000092887741','武汉市洪山区喻园图文快印中心','2026-12-06','加印《数据库系统原理》《计算机网络》期末核心真题解析胶装合订本36册（5元/册），申请核销180元。','PENDING',NULL,NULL,'2026-12-06 11:20:00');
/*!40000 ALTER TABLE `expense_claim` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_before_expense_claim_approve` BEFORE UPDATE ON `expense_claim` FOR EACH ROW BEGIN
    DECLARE v_account_id INT;
    DECLARE v_budget_title VARCHAR(120);
    DECLARE v_planned DECIMAL(10,2);
    DECLARE v_used DECIMAL(10,2);
    DECLARE v_rem_budget DECIMAL(10,2);
    DECLARE v_bgt_status VARCHAR(20);
    DECLARE v_curr_balance DECIMAL(10,2);
    DECLARE v_err_msg VARCHAR(255);

    
    IF OLD.audit_status = 'APPROVED' AND NEW.audit_status <> 'APPROVED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【财务风控拦截】该报销单已核销入账并生成不可篡改流水，严禁回退审核状态！';
    END IF;

    
    IF OLD.audit_status = 'PENDING' AND NEW.audit_status = 'APPROVED' THEN
        SELECT fb.account_id, fb.budget_title, fb.planned_amount, fb.used_amount,
               fb.approval_status, cfa.current_balance
          INTO v_account_id, v_budget_title, v_planned, v_used,
               v_bgt_status, v_curr_balance
          FROM fund_budget fb
          JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
         WHERE fb.budget_id = NEW.budget_id
           FOR UPDATE;

        
        IF v_bgt_status <> 'APPROVED' THEN
            SET v_err_msg = CONCAT('【预算状态拦截】关联预算《', v_budget_title, '》尚未通过导师审批（当前状态：', v_bgt_status, '），严禁核销报销！');
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        
        SET v_rem_budget = v_planned - v_used;
        IF v_used + NEW.claim_amount > v_planned THEN
            SET v_err_msg = CONCAT(
                '【预算超支拦截】专项预算《', v_budget_title,
                '》剩余额度仅 ', v_rem_budget, ' 元，本次申请报销 ', NEW.claim_amount,
                ' 元（超支 ', (NEW.claim_amount - v_rem_budget), ' 元），数据库内核拒绝审批！'
            );
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        
        IF v_curr_balance < NEW.claim_amount THEN
            SET v_err_msg = CONCAT(
                '【账户余额拦截】阳光班费总账户当前可用余额仅 ', v_curr_balance,
                ' 元，不足以核销本次报销金额 ', NEW.claim_amount, ' 元！'
            );
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_err_msg;
        END IF;

        IF NEW.audited_at IS NULL THEN
            SET NEW.audited_at = NOW();
        END IF;
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_after_expense_claim_approve` AFTER UPDATE ON `expense_claim` FOR EACH ROW BEGIN
    DECLARE v_account_id INT;
    DECLARE v_curr_balance DECIMAL(10,2);
    DECLARE v_new_balance DECIMAL(10,2);
    DECLARE v_applicant_name VARCHAR(50);
    DECLARE v_trans_no VARCHAR(40);
    DECLARE v_effective_time DATETIME;

    IF OLD.audit_status = 'PENDING' AND NEW.audit_status = 'APPROVED' THEN
        SET v_effective_time = COALESCE(NEW.audited_at, NOW());

        SELECT fb.account_id, cfa.current_balance
          INTO v_account_id, v_curr_balance
          FROM fund_budget fb
          JOIN class_fund_account cfa ON cfa.account_id = fb.account_id
         WHERE fb.budget_id = NEW.budget_id;

        SELECT real_name INTO v_applicant_name
          FROM student
         WHERE student_id = NEW.applicant_id;

        
        UPDATE fund_budget
           SET used_amount = used_amount + NEW.claim_amount
         WHERE budget_id = NEW.budget_id;

        
        SET v_new_balance = v_curr_balance - NEW.claim_amount;
        UPDATE class_fund_account
           SET current_balance = v_new_balance,
               total_expense = total_expense + NEW.claim_amount,
               updated_at = v_effective_time
         WHERE account_id = v_account_id;

        
        SET v_trans_no = CONCAT(
            'TRX-EXP-',
            DATE_FORMAT(v_effective_time, '%Y%m%d'),
            '-',
            LPAD(NEW.claim_id, 4, '0')
        );

        INSERT INTO fund_transaction (
            account_id, trans_no, trans_type, amount, balance_after,
            ref_type, ref_id, counterparty, summary, trans_time
        ) VALUES (
            v_account_id,
            v_trans_no,
            'EXPENSE',
            NEW.claim_amount,
            v_new_balance,
            'EXPENSE_CLAIM',
            NEW.claim_id,
            NEW.vendor_name,
            CONCAT('【报销核销】', NEW.claim_title, '（单号：', NEW.claim_no, '，经办：', v_applicant_name, '）'),
            v_effective_time
        );
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_cdc_after_claim_update` AFTER UPDATE ON `expense_claim` FOR EACH ROW BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.audit_status <=> NEW.audit_status) THEN
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF NEW.auditor_teacher_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（财务终审教师）')
              INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.auditor_teacher_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.auditor_teacher_id);
            END IF;
        END IF;

        SET v_changed = JSON_ARRAY('audit_status');
        IF NOT (OLD.auditor_teacher_id <=> NEW.auditor_teacher_id) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'auditor_teacher_id');
        END IF;
        IF NOT (OLD.audit_opinion <=> NEW.audit_opinion) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'audit_opinion');
        END IF;
        IF NOT (OLD.audited_at <=> NEW.audited_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'audited_at');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'claim_id', OLD.claim_id,
            'claim_no', OLD.claim_no,
            'budget_id', OLD.budget_id,
            'claim_amount', OLD.claim_amount,
            'audit_status', OLD.audit_status,
            'auditor_teacher_id', OLD.auditor_teacher_id,
            'audit_opinion', OLD.audit_opinion
        );
        SET v_new_json = JSON_OBJECT(
            'claim_id', NEW.claim_id,
            'claim_no', NEW.claim_no,
            'budget_id', NEW.budget_id,
            'claim_amount', NEW.claim_amount,
            'audit_status', NEW.audit_status,
            'auditor_teacher_id', NEW.auditor_teacher_id,
            'audit_opinion', NEW.audit_opinion
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'expense_claim', '|',
                CAST(NEW.claim_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'expense_claim',
            CAST(NEW.claim_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            COALESCE(NEW.audited_at, NOW())
        );
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `fee_collection_batch`
--

DROP TABLE IF EXISTS `fee_collection_batch`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fee_collection_batch` (
  `batch_id` int NOT NULL AUTO_INCREMENT COMMENT '收缴批次主键ID',
  `account_id` int NOT NULL COMMENT '入账班费总账户ID',
  `creator_id` int NOT NULL COMMENT '发起收缴班委ID（生活委员）',
  `batch_title` varchar(120) NOT NULL COMMENT '班费收缴批次标题',
  `term_name` varchar(40) NOT NULL COMMENT '收缴所属学年学期',
  `amount_per_student` decimal(10,2) NOT NULL COMMENT '本批次人均应缴标准（元）',
  `total_target_count` int NOT NULL COMMENT '全班应缴总人数',
  `paid_count` int NOT NULL DEFAULT '0' COMMENT '当前已确认缴清人数',
  `due_date` date NOT NULL COMMENT '班费缴纳截止日期',
  `batch_status` enum('COLLECTING','CLOSED') NOT NULL DEFAULT 'COLLECTING' COMMENT '批次状态：COLLECTING收缴进行中/CLOSED已全员结清关闭',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '批次发起时间',
  PRIMARY KEY (`batch_id`),
  KEY `fk_feebatch_account` (`account_id`),
  KEY `fk_feebatch_creator` (`creator_id`),
  CONSTRAINT `fk_feebatch_account` FOREIGN KEY (`account_id`) REFERENCES `class_fund_account` (`account_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_feebatch_creator` FOREIGN KEY (`creator_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_feebatch_amt` CHECK ((`amount_per_student` > 0.00)),
  CONSTRAINT `chk_feebatch_paid` CHECK (((`paid_count` >= 0) and (`paid_count` <= `total_target_count`))),
  CONSTRAINT `chk_feebatch_target` CHECK ((`total_target_count` > 0))
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班费统一收缴批次表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fee_collection_batch`
--

LOCK TABLES `fee_collection_batch` WRITE;
/*!40000 ALTER TABLE `fee_collection_batch` DISABLE KEYS */;
INSERT INTO `fee_collection_batch` VALUES (1,1,3,'2026-2027学年第一学期阳光班费统一收缴','2026-2027学年第一学期',100.00,32,30,'2027-01-18','COLLECTING','2026-09-03 09:00:00');
/*!40000 ALTER TABLE `fee_collection_batch` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `fee_payment`
--

DROP TABLE IF EXISTS `fee_payment`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fee_payment` (
  `batch_id` int NOT NULL COMMENT '所属收缴批次ID',
  `student_id` int NOT NULL COMMENT '应缴学生ID',
  `paid_amount` decimal(10,2) NOT NULL DEFAULT '0.00' COMMENT '实际到账金额（元）',
  `pay_status` enum('UNPAID','PAID') NOT NULL DEFAULT 'UNPAID' COMMENT '缴费状态：UNPAID待缴纳/PAID已缴清入账',
  `pay_channel` varchar(30) DEFAULT NULL COMMENT '缴费渠道（支付宝小荷包/微信群收款/校园卡转账）',
  `paid_at` datetime DEFAULT NULL COMMENT '生活委员核验入账时间',
  `remark` varchar(200) DEFAULT NULL COMMENT '缴费凭证或备注说明',
  PRIMARY KEY (`batch_id`,`student_id`),
  KEY `fk_feepay_student` (`student_id`),
  CONSTRAINT `fk_feepay_batch` FOREIGN KEY (`batch_id`) REFERENCES `fee_collection_batch` (`batch_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_feepay_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_feepay_amount` CHECK ((`paid_amount` >= 0.00))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生班费缴纳状态与回执明细表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fee_payment`
--

LOCK TABLES `fee_payment` WRITE;
/*!40000 ALTER TABLE `fee_payment` DISABLE KEYS */;
INSERT INTO `fee_payment` VALUES (1,1,100.00,'PAID','支付宝班级小荷包','2026-09-03 12:15:00','经生活委员核验通过（支付宝班级小荷包）'),(1,2,100.00,'PAID','支付宝班级小荷包','2026-09-03 12:18:00','经生活委员核验通过（支付宝班级小荷包）'),(1,3,100.00,'PAID','支付宝班级小荷包','2026-09-03 12:20:00','经生活委员核验通过（支付宝班级小荷包）'),(1,4,100.00,'PAID','微信班级群收款','2026-09-03 12:35:00','经生活委员核验通过（微信班级群收款）'),(1,5,100.00,'PAID','支付宝班级小荷包','2026-09-03 13:05:00','经生活委员核验通过（支付宝班级小荷包）'),(1,6,100.00,'PAID','支付宝班级小荷包','2026-09-03 13:12:00','经生活委员核验通过（支付宝班级小荷包）'),(1,7,0.00,'UNPAID',NULL,NULL,'待本人在线核验缴纳（演示账号陈星河）'),(1,8,100.00,'PAID','微信班级群收款','2026-09-03 18:40:00','经生活委员核验通过（微信班级群收款）'),(1,9,100.00,'PAID','支付宝班级小荷包','2026-09-03 19:02:00','经生活委员核验通过（支付宝班级小荷包）'),(1,10,100.00,'PAID','微信班级群收款','2026-09-04 09:25:00','经生活委员核验通过（微信班级群收款）'),(1,11,100.00,'PAID','支付宝班级小荷包','2026-09-04 10:14:00','经生活委员核验通过（支付宝班级小荷包）'),(1,12,100.00,'PAID','支付宝班级小荷包','2026-09-04 11:30:00','经生活委员核验通过（支付宝班级小荷包）'),(1,13,100.00,'PAID','微信班级群收款','2026-09-04 14:22:00','经生活委员核验通过（微信班级群收款）'),(1,14,100.00,'PAID','支付宝班级小荷包','2026-09-04 16:48:00','经生活委员核验通过（支付宝班级小荷包）'),(1,15,100.00,'PAID','支付宝班级小荷包','2026-09-05 08:50:00','经生活委员核验通过（支付宝班级小荷包）'),(1,16,100.00,'PAID','校园一卡通转账','2026-09-05 12:40:00','经生活委员核验通过（校园一卡通转账）'),(1,17,100.00,'PAID','微信班级群收款','2026-09-05 15:10:00','经生活委员核验通过（微信班级群收款）'),(1,18,100.00,'PAID','支付宝班级小荷包','2026-09-05 20:05:00','经生活委员核验通过（支付宝班级小荷包）'),(1,19,100.00,'PAID','支付宝班级小荷包','2026-09-06 09:18:00','经生活委员核验通过（支付宝班级小荷包）'),(1,20,100.00,'PAID','微信班级群收款','2026-09-06 11:45:00','经生活委员核验通过（微信班级群收款）'),(1,21,100.00,'PAID','支付宝班级小荷包','2026-09-06 17:30:00','经生活委员核验通过（支付宝班级小荷包）'),(1,22,100.00,'PAID','微信班级群收款','2026-09-07 10:05:00','经生活委员核验通过（微信班级群收款）'),(1,23,100.00,'PAID','支付宝班级小荷包','2026-09-07 14:15:00','经生活委员核验通过（支付宝班级小荷包）'),(1,24,100.00,'PAID','支付宝班级小荷包','2026-09-07 19:50:00','经生活委员核验通过（支付宝班级小荷包）'),(1,25,100.00,'PAID','微信班级群收款','2026-09-08 08:35:00','经生活委员核验通过（微信班级群收款）'),(1,26,100.00,'PAID','支付宝班级小荷包','2026-09-08 12:55:00','经生活委员核验通过（支付宝班级小荷包）'),(1,27,100.00,'PAID','支付宝班级小荷包','2026-09-08 21:10:00','经生活委员核验通过（支付宝班级小荷包）'),(1,28,100.00,'PAID','校园一卡通转账','2026-09-09 13:20:00','经生活委员核验通过（校园一卡通转账）'),(1,29,100.00,'PAID','微信班级群收款','2026-09-09 18:05:00','经生活委员核验通过（微信班级群收款）'),(1,30,100.00,'PAID','支付宝班级小荷包','2026-09-10 10:42:00','经生活委员核验通过（支付宝班级小荷包）'),(1,31,100.00,'PAID','支付宝班级小荷包','2026-09-10 20:18:00','经生活委员核验通过（支付宝班级小荷包）'),(1,32,0.00,'UNPAID',NULL,NULL,'已发送二次温馨提醒，预计本周内补缴');
/*!40000 ALTER TABLE `fee_payment` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `fund_budget`
--

DROP TABLE IF EXISTS `fund_budget`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fund_budget` (
  `budget_id` int NOT NULL AUTO_INCREMENT COMMENT '专项预算主键ID',
  `account_id` int NOT NULL COMMENT '关联班费账户ID',
  `applicant_id` int NOT NULL COMMENT '预算编制申报班委ID',
  `approver_id` int DEFAULT NULL COMMENT '审批指导教师ID（待审批时为空）',
  `term_name` varchar(40) NOT NULL COMMENT '预算所属学年学期',
  `budget_title` varchar(120) NOT NULL COMMENT '专项预算项目标题',
  `budget_category` varchar(50) NOT NULL COMMENT '预算科目类别（学术科创/学风建设/团建实践/文体联谊等）',
  `planned_amount` decimal(10,2) NOT NULL COMMENT '核定专项预算总额度（元）',
  `used_amount` decimal(10,2) NOT NULL DEFAULT '0.00' COMMENT '累计已报销核销额度（元）',
  `budget_desc` text NOT NULL COMMENT '预算编制依据与测算明细说明',
  `approval_status` enum('PENDING','APPROVED','REJECTED') NOT NULL DEFAULT 'PENDING' COMMENT '预算审批状态：PENDING待审批/APPROVED已批准/REJECTED已驳回',
  `approval_comment` varchar(255) DEFAULT NULL COMMENT '指导教师审批意见',
  `approved_at` datetime DEFAULT NULL COMMENT '预算审批时间',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '预算申报创建时间',
  PRIMARY KEY (`budget_id`),
  KEY `fk_budget_account` (`account_id`),
  KEY `fk_budget_applicant` (`applicant_id`),
  KEY `fk_budget_approver` (`approver_id`),
  CONSTRAINT `fk_budget_account` FOREIGN KEY (`account_id`) REFERENCES `class_fund_account` (`account_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_budget_applicant` FOREIGN KEY (`applicant_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_budget_approver` FOREIGN KEY (`approver_id`) REFERENCES `teacher` (`teacher_id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `chk_budget_planned_amt` CHECK ((`planned_amount` > 0.00)),
  CONSTRAINT `chk_budget_used_amt` CHECK (((`used_amount` >= 0.00) and (`used_amount` <= `planned_amount`)))
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班费专项预算申报与执行表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fund_budget`
--

LOCK TABLES `fund_budget` WRITE;
/*!40000 ALTER TABLE `fund_budget` DISABLE KEYS */;
INSERT INTO `fund_budget` VALUES (1,1,1,1,'2026-2027学年第一学期','大三秋名企深度参访与学术交流专项预算','学术科创',800.00,450.00,'用于组织前往华为武汉研究所昇腾AI计算中心等头部科技企业参访往返协议大巴包车、学术嘉宾交流纪念铭牌、参访手册印制与随行饮用水保障。','APPROVED','名企工程实践契合IEEE荣誉班培养定位，预算测算合理，同意立项。','2026-09-15 16:00:00','2026-09-14 19:30:00'),(2,1,4,1,'2026-2027学年第一学期','学风建设、期中串讲与班级图书角共建预算','学风建设',600.00,480.00,'用于《数据库系统原理》《操作系统》期中同伴串讲彩色讲义印制、白板耗材采购，以及南一楼荣誉班专属图书角经典英文影印教材与题集编校印制。','APPROVED','支持朋辈学业帮扶与班级专业图书角长期建设，请严格凭正规出版物与文印发票核销。','2026-09-16 10:20:00','2026-09-15 21:00:00'),(3,1,2,1,'2026-2027学年第一学期','十一月示范主题团日与光谷科创研学预算','团建实践',700.00,520.00,'用于申报校级“十佳示范主题团日”之光谷科技会展中心中国芯主题研学集体交通、定制支部旗帜徽章及展板制作。','APPROVED','主题鲜明，注意集体出行乘车安全，严禁用于个人餐饮娱乐开支。','2026-10-12 15:10:00','2026-10-11 20:15:00'),(4,1,5,1,'2026-2027学年第一学期','冬日师生体育联谊与ACM备赛后勤保障预算','文体联谊',800.00,520.00,'用于ICPC/CCPC区域赛前集中模拟赛晚间能量补给物资、冬日师生羽毛球联谊赛场地预约及比赛用球采购。','APPROVED','劳逸结合，鼓励师生走下网络走向球场，批准执行。','2026-10-28 11:00:00','2026-10-27 18:40:00'),(5,1,3,NULL,'2026-2027学年第一学期','2027元旦跨年师生茶话会暨年度表彰晚会预算','文体联谊',900.00,0.00,'拟于期末前举办班级年度总结茶话会，预算涵盖教室布置气球彩带、荣誉班年度学风标兵荣誉证书框、水果茶歇拼盘等。','PENDING',NULL,NULL,'2026-12-04 20:30:00');
/*!40000 ALTER TABLE `fund_budget` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_cdc_after_budget_update` AFTER UPDATE ON `fund_budget` FOR EACH ROW BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.approval_status <=> NEW.approval_status) THEN
        
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        
        IF NEW.approver_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（指导教师）')
              INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.approver_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.approver_id);
            END IF;
        END IF;

        
        SET v_changed = JSON_ARRAY('approval_status');
        IF NOT (OLD.approver_id <=> NEW.approver_id) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'approver_id');
        END IF;
        IF NOT (OLD.approval_comment <=> NEW.approval_comment) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'approval_comment');
        END IF;
        IF NOT (OLD.approved_at <=> NEW.approved_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'approved_at');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'budget_id', OLD.budget_id,
            'budget_title', OLD.budget_title,
            'planned_amount', OLD.planned_amount,
            'used_amount', OLD.used_amount,
            'approval_status', OLD.approval_status,
            'approver_id', OLD.approver_id,
            'approval_comment', OLD.approval_comment
        );
        SET v_new_json = JSON_OBJECT(
            'budget_id', NEW.budget_id,
            'budget_title', NEW.budget_title,
            'planned_amount', NEW.planned_amount,
            'used_amount', NEW.used_amount,
            'approval_status', NEW.approval_status,
            'approver_id', NEW.approver_id,
            'approval_comment', NEW.approval_comment
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'fund_budget', '|',
                CAST(NEW.budget_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'fund_budget',
            CAST(NEW.budget_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            COALESCE(NEW.approved_at, NOW())
        );
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `fund_transaction`
--

DROP TABLE IF EXISTS `fund_transaction`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fund_transaction` (
  `trans_id` int NOT NULL AUTO_INCREMENT COMMENT '资金流水主键ID',
  `account_id` int NOT NULL COMMENT '所属班费总账ID',
  `trans_no` varchar(40) NOT NULL COMMENT '交易流水唯一审计单号',
  `trans_type` enum('INCOME','EXPENSE') NOT NULL COMMENT '收支方向：INCOME收入入账/EXPENSE支出核销',
  `amount` decimal(10,2) NOT NULL COMMENT '本次发生额（元，恒为正数）',
  `balance_after` decimal(10,2) NOT NULL COMMENT '本次入账后专户实时结余（元）',
  `ref_type` enum('OPENING','FEE_PAYMENT','EXPENSE_CLAIM') NOT NULL COMMENT '业务源凭证类型：OPENING期初结转/FEE_PAYMENT班费收缴/EXPENSE_CLAIM报销核销',
  `ref_id` int NOT NULL COMMENT '关联源业务ID（期初为0，班费为缴费student_id，报销为claim_id）',
  `counterparty` varchar(100) NOT NULL COMMENT '交易对手方（缴费学子姓名学号或开票商户名）',
  `summary` varchar(255) NOT NULL COMMENT '资金流水审计摘要',
  `trans_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '资金流水记账时间',
  PRIMARY KEY (`trans_id`),
  UNIQUE KEY `uk_fund_trans_no` (`trans_no`),
  KEY `idx_fund_trans_acc_time_type` (`account_id`,`trans_time` DESC,`trans_type`),
  CONSTRAINT `fk_trans_account` FOREIGN KEY (`account_id`) REFERENCES `class_fund_account` (`account_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_trans_nonneg_balance` CHECK ((`balance_after` >= 0.00)),
  CONSTRAINT `chk_trans_positive_amt` CHECK ((`amount` > 0.00))
) ENGINE=InnoDB AUTO_INCREMENT=52 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='阳光班费收支不可篡改审计流水表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fund_transaction`
--

LOCK TABLES `fund_transaction` WRITE;
/*!40000 ALTER TABLE `fund_transaction` DISABLE KEYS */;
INSERT INTO `fund_transaction` VALUES (1,1,'TRX-OPEN-20260901-0001','INCOME',1200.00,1200.00,'OPENING',0,'2025-2026学年班费专户结转','【期初结转】2025-2026学年第二学期期末审计结余资金结转入账','2026-09-01 09:30:00'),(2,1,'TRX-INC-20260903-B1S001','INCOME',100.00,1300.00,'FEE_PAYMENT',1,'林知远（202430211001）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 林知远（支付宝班级小荷包）','2026-09-03 12:15:00'),(3,1,'TRX-INC-20260903-B1S002','INCOME',100.00,1400.00,'FEE_PAYMENT',2,'沈书瑶（202430211002）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 沈书瑶（支付宝班级小荷包）','2026-09-03 12:18:00'),(4,1,'TRX-INC-20260903-B1S003','INCOME',100.00,1500.00,'FEE_PAYMENT',3,'苏沐晴（202430211003）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 苏沐晴（支付宝班级小荷包）','2026-09-03 12:20:00'),(5,1,'TRX-INC-20260903-B1S004','INCOME',100.00,1600.00,'FEE_PAYMENT',4,'顾言澈（202430211004）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 顾言澈（微信班级群收款）','2026-09-03 12:35:00'),(6,1,'TRX-INC-20260903-B1S005','INCOME',100.00,1700.00,'FEE_PAYMENT',5,'陆景行（202430211005）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 陆景行（支付宝班级小荷包）','2026-09-03 13:05:00'),(7,1,'TRX-INC-20260903-B1S006','INCOME',100.00,1800.00,'FEE_PAYMENT',6,'唐语嫣（202430211006）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 唐语嫣（支付宝班级小荷包）','2026-09-03 13:12:00'),(8,1,'TRX-INC-20260903-B1S008','INCOME',100.00,1900.00,'FEE_PAYMENT',8,'周子墨（202430211008）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 周子墨（微信班级群收款）','2026-09-03 18:40:00'),(9,1,'TRX-INC-20260903-B1S009','INCOME',100.00,2000.00,'FEE_PAYMENT',9,'叶知秋（202430211009）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 叶知秋（支付宝班级小荷包）','2026-09-03 19:02:00'),(10,1,'TRX-INC-20260904-B1S010','INCOME',100.00,2100.00,'FEE_PAYMENT',10,'许嘉树（202430211010）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 许嘉树（微信班级群收款）','2026-09-04 09:25:00'),(11,1,'TRX-INC-20260904-B1S011','INCOME',100.00,2200.00,'FEE_PAYMENT',11,'温以宁（202430211011）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 温以宁（支付宝班级小荷包）','2026-09-04 10:14:00'),(12,1,'TRX-INC-20260904-B1S012','INCOME',100.00,2300.00,'FEE_PAYMENT',12,'程诺言（202430211012）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 程诺言（支付宝班级小荷包）','2026-09-04 11:30:00'),(13,1,'TRX-INC-20260904-B1S013','INCOME',100.00,2400.00,'FEE_PAYMENT',13,'宋清欢（202430211013）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 宋清欢（微信班级群收款）','2026-09-04 14:22:00'),(14,1,'TRX-INC-20260904-B1S014','INCOME',100.00,2500.00,'FEE_PAYMENT',14,'谢怀安（202430211014）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 谢怀安（支付宝班级小荷包）','2026-09-04 16:48:00'),(15,1,'TRX-INC-20260905-B1S015','INCOME',100.00,2600.00,'FEE_PAYMENT',15,'江晚吟（202430211015）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 江晚吟（支付宝班级小荷包）','2026-09-05 08:50:00'),(16,1,'TRX-INC-20260905-B1S016','INCOME',100.00,2700.00,'FEE_PAYMENT',16,'韩牧之（202430211016）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 韩牧之（校园一卡通转账）','2026-09-05 12:40:00'),(17,1,'TRX-INC-20260905-B1S017','INCOME',100.00,2800.00,'FEE_PAYMENT',17,'孟听澜（202430211017）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 孟听澜（微信班级群收款）','2026-09-05 15:10:00'),(18,1,'TRX-INC-20260905-B1S018','INCOME',100.00,2900.00,'FEE_PAYMENT',18,'季云深（202430211018）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 季云深（支付宝班级小荷包）','2026-09-05 20:05:00'),(19,1,'TRX-INC-20260906-B1S019','INCOME',100.00,3000.00,'FEE_PAYMENT',19,'秦若初（202430211019）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 秦若初（支付宝班级小荷包）','2026-09-06 09:18:00'),(20,1,'TRX-INC-20260906-B1S020','INCOME',100.00,3100.00,'FEE_PAYMENT',20,'贺明轩（202430211020）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 贺明轩（微信班级群收款）','2026-09-06 11:45:00'),(21,1,'TRX-INC-20260906-B1S021','INCOME',100.00,3200.00,'FEE_PAYMENT',21,'纪微澜（202430211021）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 纪微澜（支付宝班级小荷包）','2026-09-06 17:30:00'),(22,1,'TRX-INC-20260907-B1S022','INCOME',100.00,3300.00,'FEE_PAYMENT',22,'萧景琰（202430211022）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 萧景琰（微信班级群收款）','2026-09-07 10:05:00'),(23,1,'TRX-INC-20260907-B1S023','INCOME',100.00,3400.00,'FEE_PAYMENT',23,'白芷柔（202430211023）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 白芷柔（支付宝班级小荷包）','2026-09-07 14:15:00'),(24,1,'TRX-INC-20260907-B1S024','INCOME',100.00,3500.00,'FEE_PAYMENT',24,'裴瑾瑜（202430211024）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 裴瑾瑜（支付宝班级小荷包）','2026-09-07 19:50:00'),(25,1,'TRX-INC-20260908-B1S025','INCOME',100.00,3600.00,'FEE_PAYMENT',25,'乔语桐（202430211025）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 乔语桐（微信班级群收款）','2026-09-08 08:35:00'),(26,1,'TRX-INC-20260908-B1S026','INCOME',100.00,3700.00,'FEE_PAYMENT',26,'傅斯年（202430211026）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 傅斯年（支付宝班级小荷包）','2026-09-08 12:55:00'),(27,1,'TRX-INC-20260908-B1S027','INCOME',100.00,3800.00,'FEE_PAYMENT',27,'夏星眠（202430211027）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 夏星眠（支付宝班级小荷包）','2026-09-08 21:10:00'),(28,1,'TRX-INC-20260909-B1S028','INCOME',100.00,3900.00,'FEE_PAYMENT',28,'邵明远（202430211028）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 邵明远（校园一卡通转账）','2026-09-09 13:20:00'),(29,1,'TRX-INC-20260909-B1S029','INCOME',100.00,4000.00,'FEE_PAYMENT',29,'钟意涵（202430211029）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 钟意涵（微信班级群收款）','2026-09-09 18:05:00'),(30,1,'TRX-INC-20260910-B1S030','INCOME',100.00,4100.00,'FEE_PAYMENT',30,'魏长风（202430211030）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 魏长风（支付宝班级小荷包）','2026-09-10 10:42:00'),(31,1,'TRX-INC-20260910-B1S031','INCOME',100.00,4200.00,'FEE_PAYMENT',31,'黎初夏（202430211031）','【班费缴纳】2026-2027学年第一学期阳光班费统一收缴 - 黎初夏（支付宝班级小荷包）','2026-09-10 20:18:00'),(32,1,'TRX-EXP-20261016-0001','EXPENSE',450.00,3750.00,'EXPENSE_CLAIM',1,'武汉扬子江客运旅游有限公司','【报销核销】名企参访校企协议大巴预约定金及学术交流纪念铭牌制作（单号：CLM2026101501，经办：林知远）','2026-10-16 14:30:00'),(33,1,'TRX-EXP-20261025-0002','EXPENSE',180.00,3570.00,'EXPENSE_CLAIM',2,'武汉市洪山区喻园图文快印中心','【报销核销】《数据库系统原理》期中串讲彩色讲义印制35套与白板笔耗材（单号：CLM2026102401，经办：顾言澈）','2026-10-25 11:10:00'),(34,1,'TRX-EXP-20261109-0003','EXPENSE',520.00,3050.00,'EXPENSE_CLAIM',3,'武汉光谷现代会展服务有限公司','【报销核销】十一月示范主题团日光谷科创展往返大巴与团徽旗帜物资（单号：CLM2026110801，经办：沈书瑶）','2026-11-09 16:20:00'),(35,1,'TRX-EXP-20261118-0004','EXPENSE',300.00,2750.00,'EXPENSE_CLAIM',4,'北京京东世纪信息技术有限公司','【报销核销】班级图书角首批计算机经典原版影印教材采购（6册）（单号：CLM2026111701，经办：顾言澈）','2026-11-18 09:45:00'),(36,1,'TRX-EXP-20261122-0005','EXPENSE',240.00,2510.00,'EXPENSE_CLAIM',5,'中百仓储超市有限公司校内生活广场店','【报销核销】ICPC/CCPC赛前5小时全真模拟赛算法组队夜能量补给包（单号：CLM2026112101，经办：顾言澈）','2026-11-22 15:00:00'),(37,1,'TRX-EXP-20261203-0006','EXPENSE',280.00,2230.00,'EXPENSE_CLAIM',6,'迪卡侬体育用品（武汉光谷店）及校体育场馆中心','【报销核销】冬日师生羽毛球联谊赛亚狮龙4号用球两桶及场地预定费（单号：CLM2026120201，经办：陆景行）','2026-12-03 10:30:00');
/*!40000 ALTER TABLE `fund_transaction` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_before_fund_trans_update` BEFORE UPDATE ON `fund_transaction` FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = '【审计风控拦截】阳光班费资金流水账为只追加（Append-Only）不可篡改审计记录，严禁修改任何历史流水！';
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_before_fund_trans_delete` BEFORE DELETE ON `fund_transaction` FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = '【审计风控拦截】阳光班费资金流水账为只追加（Append-Only）不可篡改审计记录，严禁删除任何历史流水！';
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `leave_request`
--

DROP TABLE IF EXISTS `leave_request`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `leave_request` (
  `leave_id` int NOT NULL AUTO_INCREMENT COMMENT '请假单主键ID',
  `student_id` int NOT NULL COMMENT '请假申请人学生ID',
  `activity_id` int DEFAULT NULL COMMENT '关联免签班级活动ID（日常课程或离校请假可为空）',
  `reviewer_teacher_id` int DEFAULT NULL COMMENT '审批导师/辅导员ID',
  `leave_no` varchar(30) NOT NULL COMMENT '请假单唯一编号（如LV2026120501）',
  `leave_type` enum('SICK','PERSONAL','COMPETITION') NOT NULL COMMENT '请假类别：SICK病假/PERSONAL事假/COMPETITION学科竞赛与科研公假',
  `start_time` datetime NOT NULL COMMENT '请假开始时间',
  `end_time` datetime NOT NULL COMMENT '请假结束时间',
  `destination` varchar(100) NOT NULL COMMENT '请假期间去向地点',
  `emergency_contact` varchar(60) NOT NULL COMMENT '紧急联系人及有效电话',
  `reason` text NOT NULL COMMENT '详细请假事由说明',
  `proof_file_name` varchar(150) DEFAULT NULL COMMENT '佐证材料附件名称（医院诊断单、竞赛邀请函等）',
  `approval_status` enum('PENDING','APPROVED','REJECTED','REPORTED_BACK') NOT NULL DEFAULT 'PENDING' COMMENT '审批销假状态：PENDING待审批/APPROVED已批准/REJECTED已驳回/REPORTED_BACK已返校销假',
  `review_comment` varchar(255) DEFAULT NULL COMMENT '审批教师批注意见',
  `reviewed_at` datetime DEFAULT NULL COMMENT '教师审批时间',
  `report_back_time` datetime DEFAULT NULL COMMENT '学生返校销假打卡时间',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '请假申请提交时间',
  PRIMARY KEY (`leave_id`),
  UNIQUE KEY `uk_leave_req_no` (`leave_no`),
  KEY `fk_leave_activity` (`activity_id`),
  KEY `fk_leave_reviewer` (`reviewer_teacher_id`),
  KEY `idx_leave_stu_status_act` (`student_id`,`approval_status`,`activity_id`),
  CONSTRAINT `fk_leave_activity` FOREIGN KEY (`activity_id`) REFERENCES `activity` (`activity_id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_leave_reviewer` FOREIGN KEY (`reviewer_teacher_id`) REFERENCES `teacher` (`teacher_id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_leave_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_leave_time_order` CHECK ((`end_time` > `start_time`))
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生请假审批与返校销假工作流表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `leave_request`
--

LOCK TABLES `leave_request` WRITE;
/*!40000 ALTER TABLE `leave_request` DISABLE KEYS */;
INSERT INTO `leave_request` VALUES (1,10,1,2,'LV2026091901','PERSONAL','2026-09-20 08:00:00','2026-09-21 18:00:00','湖南省长沙市岳麓区家中','许父 13873109921','因家中长辈突发住院手术需返家探视陪护两天，特申请免除9月20日科研导航会现场考勤，返校后补看全程录屏。','高铁车票凭证_G1125_许嘉树.jpg','REPORTED_BACK','情况属实，准假。路上注意安全，返校后及时向班长拷取导航会PPT并按时销假。','2026-09-19 16:30:00','2026-09-21 17:15:00','2026-09-19 14:10:00'),(2,11,2,2,'LV2026102401','SICK','2026-10-24 14:00:00','2026-10-25 12:00:00','校医院急诊观察室及韵苑8栋204宿舍','温母 13971028834','突发急性肠胃炎伴低烧，经校医院输液治疗医嘱静养一天，无法参加今晚《数据库系统原理》期中串讲工作坊。','校医院门诊病历及休假证明_温以宁.pdf','REPORTED_BACK','批准病假，安心休息，串讲彩色讲义已请同寝室苏沐晴同学代领转交。','2026-10-24 16:05:00','2026-10-25 11:20:00','2026-10-24 15:10:00'),(3,8,3,1,'LV2026110601','COMPETITION','2026-11-07 07:00:00','2026-11-09 22:00:00','江苏省南京市南京航空航天大学体育馆','方致远老师 13702718019','代表学校ACM集训队赴南京参加2026第49届ICPC国际大学生程序设计竞赛亚洲区域赛（南京站），申请主题团日公假。','计算机学院ICPC南京站参赛公假函_盖章版.pdf','REPORTED_BACK','为校争光，预祝斩获金牌！主题团日考勤按公假免签处理。','2026-11-06 15:20:00','2026-11-09 21:30:00','2026-11-06 11:00:00'),(4,8,7,1,'LV2026120501','COMPETITION','2026-12-06 08:00:00','2027-01-21 20:00:00','上海市华东师范大学ICPC东亚大陆总决赛赛区','方致远老师 13702718019','代表学校赴上海参加ICPC东亚大陆总决赛（EC-Final）赛前封闭联训与正赛，与班级冬日师生羽毛球联谊赛时段冲突，特申请竞赛公假免签。','2026_ICPC_ECFinal参赛公假批件_周子墨.pdf','APPROVED','批准公假！羽毛球联谊赛考勤系统将自动联动本公假单予以免签，全力冲刺总决赛！','2026-12-05 17:40:00',NULL,'2026-12-05 14:20:00'),(5,17,NULL,2,'LV2026120401','SICK','2026-12-05 08:00:00','2026-12-07 20:00:00','武汉大学口腔医院光谷院区及宿舍休养','孟父 13607154429','预约口腔外科复杂阻生智齿拔除微创手术，术后颌面部肿胀需遵医嘱冰敷休养两天，申请日常晚自习请假（待返校销假）。','武大口腔医院门诊手术预约单及医嘱_孟听澜.jpg','APPROVED','准假，注意术后饮食清淡，恢复后在系统点击销假即可。','2026-12-04 18:10:00',NULL,'2026-12-04 16:00:00'),(6,4,NULL,NULL,'LV2026120601','COMPETITION','2027-01-08 07:30:00','2027-01-11 22:00:00','广东省深圳市南方科技大学会议中心','周怀瑾教授 13802716008','本团队晋级全国大学生计算机系统能力大赛（数据库管理系统赛道）全国总决赛现场答辩，特申请离汉参赛公假，待导师审批。','系统能力大赛数据库赛道全国总决赛入围通知书_顾言澈.pdf','PENDING',NULL,NULL,NULL,'2026-12-06 09:30:00'),(7,7,NULL,NULL,'LV2026120602','PERSONAL','2027-01-09 14:00:00','2027-01-09 18:00:00','武汉东湖新技术开发区政务服务中心户政窗口','陈父 13507183307','个人居民身份证芯片消磁无法刷卡进出图书馆通道，需在工作日前往光谷政务中心现场采集指纹换领新证，申请半天事假。','光谷政务中心户政业务预约回执单_陈星河.png','PENDING',NULL,NULL,NULL,'2026-12-06 10:45:00'),(8,28,NULL,2,'LV2026112901','PERSONAL','2026-11-29 18:30:00','2026-11-29 22:30:00','楚河汉街商业区餐厅','邵母 13797045512','高中同学来汉旅游聚餐，申请周日晚点名事假。',NULL,'REJECTED','驳回：周日晚间年级周点名涉及冬季安全教育传达，私人聚餐不构成请假正当事由，请调整至周日午间进行。','2026-11-29 15:00:00',NULL,'2026-11-29 12:30:00');
/*!40000 ALTER TABLE `leave_request` ENABLE KEYS */;
UNLOCK TABLES;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg_cdc_after_leave_update` AFTER UPDATE ON `leave_request` FOR EACH ROW BEGIN
    DECLARE v_prev_hash CHAR(64) DEFAULT REPEAT('0', 64);
    DECLARE v_actor VARCHAR(100) DEFAULT 'SYSTEM';
    DECLARE v_changed JSON;
    DECLARE v_old_json JSON;
    DECLARE v_new_json JSON;
    DECLARE v_entry_hash CHAR(64);
    DECLARE v_not_found INT DEFAULT 0;
    DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_not_found = 1;

    IF NOT (OLD.approval_status <=> NEW.approval_status) THEN
        SET v_not_found = 0;
        SELECT entry_hash
          INTO v_prev_hash
          FROM sys_audit_change_log
         ORDER BY audit_id DESC
         LIMIT 1
           FOR UPDATE;
        IF v_not_found = 1 THEN
            SET v_prev_hash = REPEAT('0', 64);
        END IF;

        IF NEW.approval_status = 'REPORTED_BACK' THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（学生返校销假）')
              INTO v_actor
              FROM student
             WHERE student_id = NEW.student_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('学生#', NEW.student_id);
            END IF;
        ELSEIF NEW.reviewer_teacher_id IS NOT NULL THEN
            SET v_not_found = 0;
            SELECT CONCAT(real_name, '（请假审批教师）')
              INTO v_actor
              FROM teacher
             WHERE teacher_id = NEW.reviewer_teacher_id;
            IF v_not_found = 1 THEN
                SET v_actor = CONCAT('教师#', NEW.reviewer_teacher_id);
            END IF;
        END IF;

        SET v_changed = JSON_ARRAY('approval_status');
        IF NOT (OLD.reviewer_teacher_id <=> NEW.reviewer_teacher_id) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'reviewer_teacher_id');
        END IF;
        IF NOT (OLD.review_comment <=> NEW.review_comment) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'review_comment');
        END IF;
        IF NOT (OLD.reviewed_at <=> NEW.reviewed_at) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'reviewed_at');
        END IF;
        IF NOT (OLD.report_back_time <=> NEW.report_back_time) THEN
            SET v_changed = JSON_ARRAY_APPEND(v_changed, '$', 'report_back_time');
        END IF;

        SET v_old_json = JSON_OBJECT(
            'leave_id', OLD.leave_id,
            'leave_no', OLD.leave_no,
            'student_id', OLD.student_id,
            'leave_type', OLD.leave_type,
            'approval_status', OLD.approval_status,
            'reviewer_teacher_id', OLD.reviewer_teacher_id,
            'review_comment', OLD.review_comment
        );
        SET v_new_json = JSON_OBJECT(
            'leave_id', NEW.leave_id,
            'leave_no', NEW.leave_no,
            'student_id', NEW.student_id,
            'leave_type', NEW.leave_type,
            'approval_status', NEW.approval_status,
            'reviewer_teacher_id', NEW.reviewer_teacher_id,
            'review_comment', NEW.review_comment
        );

        SET v_entry_hash = SHA2(
            CONCAT(
                v_prev_hash, '|',
                'leave_request', '|',
                CAST(NEW.leave_id AS CHAR), '|',
                'UPDATE', '|',
                CAST(v_new_json AS CHAR)
            ),
            256
        );

        INSERT INTO sys_audit_change_log (
            table_name, record_pk, operation_type, actor_desc,
            changed_fields, old_row_json, new_row_json,
            prev_hash, entry_hash, created_at
        ) VALUES (
            'leave_request',
            CAST(NEW.leave_id AS CHAR),
            'UPDATE',
            v_actor,
            v_changed,
            v_old_json,
            v_new_json,
            v_prev_hash,
            v_entry_hash,
            COALESCE(NEW.report_back_time, NEW.reviewed_at, NOW())
        );
    END IF;
END */;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Table structure for table `notice`
--

DROP TABLE IF EXISTS `notice`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `notice` (
  `notice_id` int NOT NULL AUTO_INCREMENT COMMENT '班级通知主键ID',
  `class_id` int NOT NULL COMMENT '所属班级ID',
  `publisher_committee_id` int DEFAULT NULL COMMENT '发布班委ID（教师直接发布时为空）',
  `publisher_teacher_id` int DEFAULT NULL COMMENT '发布教师ID（班委发布时为空）',
  `notice_level` enum('NORMAL','IMPORTANT','URGENT') NOT NULL DEFAULT 'NORMAL' COMMENT '重要紧急等级：NORMAL常规通知/IMPORTANT重要事项/URGENT紧急必办督办',
  `category_tag` varchar(40) NOT NULL COMMENT '通知业务标签（教务学业/奖助评优/财务公示/安全提醒/团务通知）',
  `title` varchar(150) NOT NULL COMMENT '通知标题',
  `content` text NOT NULL COMMENT '通知详细正文内容',
  `require_confirm` tinyint(1) NOT NULL DEFAULT '1' COMMENT '是否开启必读回执确认：1必须确认已读/0普通阅览',
  `confirm_deadline` datetime DEFAULT NULL COMMENT '必读确认截止时间',
  `is_pinned` tinyint(1) NOT NULL DEFAULT '0' COMMENT '是否置顶展示：1置顶/0常规流',
  `published_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '通知正式发布时间',
  PRIMARY KEY (`notice_id`),
  KEY `fk_notice_pub_committee` (`publisher_committee_id`),
  KEY `fk_notice_pub_teacher` (`publisher_teacher_id`),
  KEY `idx_notice_class_pin_level_pub` (`class_id`,`is_pinned` DESC,`notice_level`,`published_at` DESC),
  CONSTRAINT `fk_notice_class` FOREIGN KEY (`class_id`) REFERENCES `class_info` (`class_id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_notice_pub_committee` FOREIGN KEY (`publisher_committee_id`) REFERENCES `committee_member` (`committee_id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_notice_pub_teacher` FOREIGN KEY (`publisher_teacher_id`) REFERENCES `teacher` (`teacher_id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `chk_notice_has_publisher` CHECK (((`publisher_committee_id` is not null) or (`publisher_teacher_id` is not null))),
  CONSTRAINT `chk_notice_is_pinned` CHECK ((`is_pinned` in (0,1))),
  CONSTRAINT `chk_notice_req_confirm` CHECK ((`require_confirm` in (0,1)))
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='班级分级通知与必读督办主表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `notice`
--

LOCK TABLES `notice` WRITE;
/*!40000 ALTER TABLE `notice` DISABLE KEYS */;
INSERT INTO `notice` VALUES (1,1,NULL,1,'URGENT','教务学业','【紧急督办】关于核对2026-2027学年第一学期《数据库系统原理》课程设计选题与验收标准的通知','各位IEEE202401班同学：\n本学期《数据库系统原理》综合课程设计已进入核心开发与模型打磨阶段。请全体同学务必对照IEEE荣誉班专属评分要求核查：\n1. 概念/逻辑/物理三层模型须包含不少于21个核心业务实体（PowerDesigner 16.7原生建模，满足3NF/BCNF）；\n2. 物理库须落地显式列名视图、复合索引、触发器业务强约束、行锁事务存储过程与RBAC角色列级授权；\n3. 严禁使用玩具测试数据，所有账目与业务闭环须经得起现场极端边界测试。\n请收到通知后点击“确认已读回执”并注明当前进度！',1,'2027-01-15 22:00:00',1,'2026-12-04 09:00:00'),(2,1,NULL,2,'IMPORTANT','奖助评优','关于开展2026-2027学年第一学期“校级优秀学生干部”班级民主评议投票的通知','全体同学：\n根据学校党委学工部评优工作部署，我班现启动本学期“校级优秀学生干部”差额民主评议（拟推荐名额3人，全班同学无记名投票，每人限投不超过3票）。请各位同学秉持客观公正原则，认真阅读候选人履职述职陈述后于系统评优大厅完成投票并确认本通知。',1,'2027-01-18 23:59:59',1,'2026-12-02 10:30:00'),(3,1,3,NULL,'IMPORTANT','财务公示','2026秋季学期阳光班费中期收支明细公示暨未缴费同学温馨提醒','各位同学：\n截至12月初，我班阳光班费共管专户期初结转1200.00元，本学期班费收缴已到账30人共3000.00元，经周怀瑾教授双签核销6笔活动与学风建设支出共计1970.00元，当前专户实时余额2230.00元，全部发票编号与流水单号已在平台“阳光班费”模块全量公开。请尚未完成本学期班费缴纳的2位同学尽快核对办理。',1,'2027-01-16 20:00:00',0,'2026-12-03 14:00:00'),(4,1,NULL,2,'URGENT','安全提醒','冬季学生宿舍消防安全隐患自查与严禁违规大功率电器专项检查通知','近期气温骤降，学院学工组将于本周四晚间深入西区沁苑3栋、韵苑8栋开展冬季用电消防安全走访。严禁在宿舍内使用热得快、电热毯、大功率违规电煮锅及私拉乱接插线板，人走务必断电。请各寝室长组织自查并在本通知下方确认回执！',1,'2027-01-12 22:00:00',0,'2026-12-05 11:15:00'),(5,1,4,NULL,'NORMAL','教务学业','大三秋季核心课程（数据库/操作系统/计算机网络）期末复习资料库更新说明','学习委员已将近三年本院期末真题回忆版、B+树与并发控制专题推导笔记、TCP拥塞控制状态机图解整理上传至班级共享云盘与南一楼306图书角，无需回执，祝大家期末备考顺利！',0,NULL,0,'2026-12-01 19:20:00'),(6,1,2,NULL,'NORMAL','团务通知','十一月全国高校“活力团支部”风采展示申报材料全员核对确认通报','感谢全班32位团员与青年同学配合提交青年大学习与科创获奖证书扫描件，我班申报材料已通过学院团委初审推荐至校团委，请全员点击确认归档。',1,'2026-11-28 22:00:00',0,'2026-11-20 09:30:00');
/*!40000 ALTER TABLE `notice` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `notice_read`
--

DROP TABLE IF EXISTS `notice_read`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `notice_read` (
  `notice_id` int NOT NULL COMMENT '关联通知ID',
  `student_id` int NOT NULL COMMENT '确认已读学生ID',
  `read_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '阅读回执确认时间',
  `confirm_remark` varchar(150) DEFAULT NULL COMMENT '学生回执附言（如已核对无误、按时参会等）',
  `device_info` varchar(80) DEFAULT NULL COMMENT '回执客户端环境标识',
  PRIMARY KEY (`notice_id`,`student_id`),
  KEY `fk_nread_student` (`student_id`),
  CONSTRAINT `fk_nread_notice` FOREIGN KEY (`notice_id`) REFERENCES `notice` (`notice_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_nread_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`student_id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生必读通知回执确认记录表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `notice_read`
--

LOCK TABLES `notice_read` WRITE;
/*!40000 ALTER TABLE `notice_read` DISABLE KEYS */;
INSERT INTO `notice_read` VALUES (1,1,'2026-12-04 09:34:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,2,'2026-12-04 09:48:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,3,'2026-12-04 10:02:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,4,'2026-12-04 10:16:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,5,'2026-12-04 10:30:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,6,'2026-12-04 10:44:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,8,'2026-12-04 11:12:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,9,'2026-12-04 11:26:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,10,'2026-12-04 11:40:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,11,'2026-12-04 11:54:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,12,'2026-12-04 12:08:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,13,'2026-12-04 12:22:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,14,'2026-12-04 12:36:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,15,'2026-12-04 12:50:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,16,'2026-12-04 13:04:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,17,'2026-12-04 13:18:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,19,'2026-12-04 13:46:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,20,'2026-12-04 14:00:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,21,'2026-12-04 14:14:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,22,'2026-12-04 14:28:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,23,'2026-12-04 14:42:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,24,'2026-12-04 14:56:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,26,'2026-12-04 15:24:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,27,'2026-12-04 15:38:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,29,'2026-12-04 16:06:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,30,'2026-12-04 16:20:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(1,31,'2026-12-04 16:34:00','已仔细核对23表模型与触发器验收标准，正在完善文档','Web端-Chrome 131 (Windows 11)'),(2,1,'2026-12-02 11:11:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,2,'2026-12-02 11:22:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,3,'2026-12-02 11:33:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,4,'2026-12-02 11:44:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,5,'2026-12-02 11:55:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,6,'2026-12-02 12:06:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,7,'2026-12-02 12:17:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,8,'2026-12-02 12:28:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,9,'2026-12-02 12:39:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,10,'2026-12-02 12:50:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,11,'2026-12-02 13:01:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,12,'2026-12-02 13:12:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,13,'2026-12-02 13:23:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,14,'2026-12-02 13:34:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,15,'2026-12-02 13:45:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,16,'2026-12-02 13:56:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,17,'2026-12-02 14:07:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,18,'2026-12-02 14:18:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,19,'2026-12-02 14:29:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,20,'2026-12-02 14:40:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,21,'2026-12-02 14:51:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,23,'2026-12-02 15:13:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,24,'2026-12-02 15:24:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,25,'2026-12-02 15:35:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,26,'2026-12-02 15:46:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,27,'2026-12-02 15:57:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,29,'2026-12-02 16:19:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,30,'2026-12-02 16:30:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(2,31,'2026-12-02 16:41:00','已知悉民主评议差额规则，按时参与无记名投票','移动端-Safari (iOS 18)'),(3,1,'2026-12-03 14:46:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,2,'2026-12-03 15:02:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,3,'2026-12-03 15:18:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,4,'2026-12-03 15:34:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,5,'2026-12-03 15:50:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,6,'2026-12-03 16:06:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,8,'2026-12-03 16:38:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,9,'2026-12-03 16:54:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,10,'2026-12-03 17:10:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,11,'2026-12-03 17:26:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,12,'2026-12-03 17:42:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,13,'2026-12-03 17:58:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,14,'2026-12-03 18:14:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,15,'2026-12-03 18:30:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,16,'2026-12-03 18:46:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,17,'2026-12-03 19:02:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,18,'2026-12-03 19:18:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,19,'2026-12-03 19:34:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,21,'2026-12-03 20:06:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,22,'2026-12-03 20:22:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,23,'2026-12-03 20:38:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,24,'2026-12-03 20:54:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,25,'2026-12-03 21:10:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,26,'2026-12-03 21:26:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,27,'2026-12-03 21:42:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,28,'2026-12-03 21:58:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,29,'2026-12-03 22:14:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(3,31,'2026-12-03 22:46:00','已查阅阳光班费账目流水，清晰透明无异议','Web端-Edge 131'),(4,1,'2026-12-05 12:09:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,2,'2026-12-05 12:18:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,3,'2026-12-05 12:27:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,4,'2026-12-05 12:36:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,5,'2026-12-05 12:45:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,6,'2026-12-05 12:54:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,7,'2026-12-05 13:03:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,8,'2026-12-05 13:12:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,9,'2026-12-05 13:21:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,10,'2026-12-05 13:30:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,11,'2026-12-05 13:39:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,12,'2026-12-05 13:48:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,13,'2026-12-05 13:57:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,14,'2026-12-05 14:06:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,15,'2026-12-05 14:15:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,16,'2026-12-05 14:24:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,17,'2026-12-05 14:33:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,18,'2026-12-05 14:42:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,19,'2026-12-05 14:51:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,20,'2026-12-05 15:00:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,21,'2026-12-05 15:09:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,22,'2026-12-05 15:18:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,23,'2026-12-05 15:27:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,24,'2026-12-05 15:36:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,25,'2026-12-05 15:45:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,26,'2026-12-05 15:54:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,27,'2026-12-05 16:03:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,29,'2026-12-05 16:21:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,30,'2026-12-05 16:30:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(4,31,'2026-12-05 16:39:00','本寝室已完成插线板与电器安全自查，做到人走断电','移动端-WeChat WebView'),(5,1,'2026-12-01 20:12:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,2,'2026-12-01 20:24:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,3,'2026-12-01 20:36:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,4,'2026-12-01 20:48:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,5,'2026-12-01 21:00:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,6,'2026-12-01 21:12:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,7,'2026-12-01 21:24:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,8,'2026-12-01 21:36:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,9,'2026-12-01 21:48:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,10,'2026-12-01 22:00:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,11,'2026-12-01 22:12:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,12,'2026-12-01 22:24:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,13,'2026-12-01 22:36:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,14,'2026-12-01 22:48:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,15,'2026-12-01 23:00:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,16,'2026-12-01 23:12:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,17,'2026-12-01 23:24:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(5,18,'2026-12-01 23:36:00','感谢学委整理的干货资料！','Web端-Chrome 131'),(6,1,'2026-11-20 10:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,2,'2026-11-20 10:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,3,'2026-11-20 10:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,4,'2026-11-20 11:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,5,'2026-11-20 11:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,6,'2026-11-20 11:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,7,'2026-11-20 11:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,8,'2026-11-20 12:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,9,'2026-11-20 12:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,10,'2026-11-20 12:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,11,'2026-11-20 12:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,12,'2026-11-20 13:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,13,'2026-11-20 13:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,14,'2026-11-20 13:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,15,'2026-11-20 13:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,16,'2026-11-20 14:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,17,'2026-11-20 14:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,18,'2026-11-20 14:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,19,'2026-11-20 14:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,20,'2026-11-20 15:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,21,'2026-11-20 15:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,22,'2026-11-20 15:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,23,'2026-11-20 15:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,24,'2026-11-20 16:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,25,'2026-11-20 16:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,26,'2026-11-20 16:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,27,'2026-11-20 16:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,28,'2026-11-20 17:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,29,'2026-11-20 17:15:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,30,'2026-11-20 17:30:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,31,'2026-11-20 17:45:00','个人团籍与获奖材料核对无误','Web端-Chrome 131'),(6,32,'2026-11-20 18:00:00','个人团籍与获奖材料核对无误','Web端-Chrome 131');
/*!40000 ALTER TABLE `notice_read` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `student`
--

DROP TABLE IF EXISTS `student`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `student` (
  `student_id` int NOT NULL AUTO_INCREMENT COMMENT '学生主键ID',
  `class_id` int NOT NULL COMMENT '所属班级ID',
  `student_no` varchar(20) NOT NULL COMMENT '学号（唯一登录账号）',
  `real_name` varchar(50) NOT NULL COMMENT '学生真实姓名',
  `password_hash` char(64) NOT NULL COMMENT 'SHA-256登录密码哈希值',
  `gender` enum('M','F') NOT NULL COMMENT '性别：M男/F女',
  `phone` varchar(20) NOT NULL COMMENT '联系手机号码',
  `email` varchar(100) NOT NULL COMMENT '校园电子邮箱',
  `dorm_room` varchar(50) NOT NULL COMMENT '宿舍楼栋与房间号',
  `political_status` varchar(30) NOT NULL DEFAULT '共青团员' COMMENT '政治面貌（中共党员/中共预备党员/共青团员/群众）',
  `activity_points` int NOT NULL DEFAULT '0' COMMENT '累计第二课堂活动积分',
  `account_status` enum('ACTIVE','SUSPENDED') NOT NULL DEFAULT 'ACTIVE' COMMENT '账户状态：ACTIVE正常/SUSPENDED冻结',
  `avatar_color` varchar(20) NOT NULL DEFAULT '#1E40AF' COMMENT '前端头像主题色HEX值',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '账户创建时间',
  PRIMARY KEY (`student_id`),
  UNIQUE KEY `uk_student_no` (`student_no`),
  KEY `idx_student_class_points_status` (`class_id`,`account_status`,`activity_points` DESC),
  CONSTRAINT `fk_student_class` FOREIGN KEY (`class_id`) REFERENCES `class_info` (`class_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_student_activity_points` CHECK ((`activity_points` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=33 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生学籍与账户表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `student`
--

LOCK TABLES `student` WRITE;
/*!40000 ALTER TABLE `student` DISABLE KEYS */;
INSERT INTO `student` VALUES (1,1,'202430211001','林知远','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011001','zhiyuan.lin@stu.edu.cn','西区沁苑3栋401','中共预备党员',14,'ACTIVE','#1E40AF','2024-09-02 10:00:00'),(2,1,'202430211002','沈书瑶','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011002','shuyao.shen@stu.edu.cn','西区韵苑8栋204','中共预备党员',14,'ACTIVE','#B91C1C','2024-09-02 10:01:00'),(3,1,'202430211003','苏沐晴','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011003','muqing.su@stu.edu.cn','西区韵苑8栋204','共青团员',10,'ACTIVE','#0F766E','2024-09-02 10:02:00'),(4,1,'202430211004','顾言澈','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011004','yanche.gu@stu.edu.cn','西区沁苑3栋401','中共预备党员',14,'ACTIVE','#4338CA','2024-09-02 10:03:00'),(5,1,'202430211005','陆景行','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011005','jingxing.lu@stu.edu.cn','西区沁苑3栋402','共青团员',14,'ACTIVE','#D97706','2024-09-02 10:04:00'),(6,1,'202430211006','唐语嫣','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011006','yuyan.tang@stu.edu.cn','西区韵苑8栋205','共青团员',10,'ACTIVE','#7C3AED','2024-09-02 10:05:00'),(7,1,'202430211007','陈星河','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011007','xinghe.chen@stu.edu.cn','西区沁苑3栋402','共青团员',14,'ACTIVE','#0284C7','2024-09-02 10:06:00'),(8,1,'202430211008','周子墨','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011008','zimo.zhou@stu.edu.cn','西区沁苑3栋401','共青团员',10,'ACTIVE','#1D4ED8','2024-09-02 10:07:00'),(9,1,'202430211009','叶知秋','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011009','zhiqiu.ye@stu.edu.cn','西区韵苑8栋204','中共预备党员',14,'ACTIVE','#0D9488','2024-09-02 10:08:00'),(10,1,'202430211010','许嘉树','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011010','jiashu.xu@stu.edu.cn','西区沁苑3栋402','共青团员',12,'ACTIVE','#2563EB','2024-09-02 10:09:00'),(11,1,'202430211011','温以宁','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011011','yining.wen@stu.edu.cn','西区韵苑8栋204','共青团员',6,'ACTIVE','#DB2777','2024-09-02 10:10:00'),(12,1,'202430211012','程诺言','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011012','nuoyan.cheng@stu.edu.cn','西区沁苑3栋403','共青团员',14,'ACTIVE','#4F46E5','2024-09-02 10:11:00'),(13,1,'202430211013','宋清欢','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011013','qinghuan.song@stu.edu.cn','西区韵苑8栋205','共青团员',10,'ACTIVE','#059669','2024-09-02 10:12:00'),(14,1,'202430211014','谢怀安','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011014','huaian.xie@stu.edu.cn','西区沁苑3栋403','共青团员',14,'ACTIVE','#0369A1','2024-09-02 10:13:00'),(15,1,'202430211015','江晚吟','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011015','wanyin.jiang@stu.edu.cn','西区韵苑8栋205','共青团员',10,'ACTIVE','#9333EA','2024-09-02 10:14:00'),(16,1,'202430211016','韩牧之','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011016','muzhi.han@stu.edu.cn','西区沁苑3栋403','共青团员',14,'ACTIVE','#B45309','2024-09-02 10:15:00'),(17,1,'202430211017','孟听澜','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011017','tinglan.meng@stu.edu.cn','西区韵苑8栋206','共青团员',10,'ACTIVE','#0891B2','2024-09-02 10:16:00'),(18,1,'202430211018','季云深','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011018','yunshen.ji@stu.edu.cn','西区沁苑3栋404','共青团员',14,'ACTIVE','#1E3A8A','2024-09-02 10:17:00'),(19,1,'202430211019','秦若初','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011019','ruochu.qin@stu.edu.cn','西区韵苑8栋206','共青团员',10,'ACTIVE','#BE185D','2024-09-02 10:18:00'),(20,1,'202430211020','贺明轩','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011020','mingxuan.he@stu.edu.cn','西区沁苑3栋404','共青团员',14,'ACTIVE','#3730A3','2024-09-02 10:19:00'),(21,1,'202430211021','纪微澜','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011021','weilan.ji@stu.edu.cn','西区韵苑8栋206','共青团员',10,'ACTIVE','#047857','2024-09-02 10:20:00'),(22,1,'202430211022','萧景琰','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011022','jingyan.xiao@stu.edu.cn','西区沁苑3栋404','共青团员',14,'ACTIVE','#1D4ED8','2024-09-02 10:21:00'),(23,1,'202430211023','白芷柔','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011023','zhirou.bai@stu.edu.cn','西区韵苑8栋207','共青团员',10,'ACTIVE','#6D28D9','2024-09-02 10:22:00'),(24,1,'202430211024','裴瑾瑜','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011024','jinyu.pei@stu.edu.cn','西区沁苑3栋405','共青团员',14,'ACTIVE','#0F766E','2024-09-02 10:23:00'),(25,1,'202430211025','乔语桐','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011025','yutong.qiao@stu.edu.cn','西区韵苑8栋207','共青团员',10,'ACTIVE','#C2410C','2024-09-02 10:24:00'),(26,1,'202430211026','傅斯年','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011026','sinian.fu@stu.edu.cn','西区沁苑3栋405','共青团员',12,'ACTIVE','#1E40AF','2024-09-02 10:25:00'),(27,1,'202430211027','夏星眠','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011027','xingmian.xia@stu.edu.cn','西区韵苑8栋207','共青团员',10,'ACTIVE','#A21CAF','2024-09-02 10:26:00'),(28,1,'202430211028','邵明远','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011028','mingyuan.shao@stu.edu.cn','西区沁苑3栋405','群众',8,'ACTIVE','#475569','2024-09-02 10:27:00'),(29,1,'202430211029','钟意涵','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011029','yihan.zhong@stu.edu.cn','西区韵苑8栋208','共青团员',6,'ACTIVE','#0E7490','2024-09-02 10:28:00'),(30,1,'202430211030','魏长风','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011030','changfeng.wei@stu.edu.cn','西区沁苑3栋406','共青团员',6,'ACTIVE','#334155','2024-09-02 10:29:00'),(31,1,'202430211031','黎初夏','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','F','15927011031','chuxia.li@stu.edu.cn','西区韵苑8栋208','共青团员',6,'ACTIVE','#BE123C','2024-09-02 10:30:00'),(32,1,'202430211032','严子昂','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','M','15927011032','ziang.yan@stu.edu.cn','西区沁苑3栋406','群众',2,'ACTIVE','#64748B','2024-09-02 10:31:00');
/*!40000 ALTER TABLE `student` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `sys_audit_change_log`
--

DROP TABLE IF EXISTS `sys_audit_change_log`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `sys_audit_change_log` (
  `audit_id` bigint unsigned NOT NULL AUTO_INCREMENT COMMENT 'CDC审计日志自增主键ID',
  `table_name` varchar(64) NOT NULL COMMENT '被捕获变更的源业务表名',
  `record_pk` varchar(64) NOT NULL COMMENT '被捕获记录的主键值（字符串化）',
  `operation_type` enum('INSERT','UPDATE','DELETE') NOT NULL COMMENT 'DML操作类型：INSERT/UPDATE/DELETE',
  `actor_desc` varchar(100) NOT NULL DEFAULT 'SYSTEM' COMMENT '操作责任人及角色描述',
  `changed_fields` json NOT NULL COMMENT '本次变更涉及字段名JSON数组',
  `old_row_json` json DEFAULT NULL COMMENT '变更前关键字段快照镜像（JSON）',
  `new_row_json` json NOT NULL COMMENT '变更后关键字段快照镜像（JSON）',
  `prev_hash` char(64) NOT NULL COMMENT '上一条审计日志的SHA-256哈希（创世首条为64个0）',
  `entry_hash` char(64) NOT NULL COMMENT '当前条目防篡改SHA-256链式摘要',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '审计事件捕获时间戳',
  PRIMARY KEY (`audit_id`),
  UNIQUE KEY `uk_cdc_entry_hash` (`entry_hash`),
  KEY `idx_cdc_table_time` (`table_name`,`created_at` DESC)
) ENGINE=InnoDB AUTO_INCREMENT=19 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='防篡改JSON CDC变更数据捕获审计哈希链表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `sys_audit_change_log`
--

LOCK TABLES `sys_audit_change_log` WRITE;
/*!40000 ALTER TABLE `sys_audit_change_log` DISABLE KEYS */;
INSERT INTO `sys_audit_change_log` VALUES (1,'fund_budget','1','UPDATE','周怀瑾（班主任 / 教授）','[\"approval_status\", \"approver_id\", \"approval_comment\", \"approved_at\"]','{\"budget_id\": 1, \"approver_id\": null, \"used_amount\": 0.00, \"budget_title\": \"大三秋名企深度参访与学术交流专项预算\", \"planned_amount\": 800.00, \"approval_status\": \"PENDING\", \"approval_comment\": null}','{\"budget_id\": 1, \"approver_id\": 1, \"used_amount\": 0.00, \"budget_title\": \"大三秋名企深度参访与学术交流专项预算\", \"planned_amount\": 800.00, \"approval_status\": \"APPROVED\", \"approval_comment\": \"名企工程实践契合IEEE荣誉班培养定位，预算测算合理，同意立项。\"}','0000000000000000000000000000000000000000000000000000000000000000','677f77fc3e01fb8cb15150f008c4f73dbdba04b9475e8eedb9de4e3f39810d2d','2026-09-15 16:00:00'),(2,'fund_budget','2','UPDATE','周怀瑾（班主任 / 教授）','[\"approval_status\", \"approver_id\", \"approval_comment\", \"approved_at\"]','{\"budget_id\": 2, \"approver_id\": null, \"used_amount\": 0.00, \"budget_title\": \"学风建设、期中串讲与班级图书角共建预算\", \"planned_amount\": 600.00, \"approval_status\": \"PENDING\", \"approval_comment\": null}','{\"budget_id\": 2, \"approver_id\": 1, \"used_amount\": 0.00, \"budget_title\": \"学风建设、期中串讲与班级图书角共建预算\", \"planned_amount\": 600.00, \"approval_status\": \"APPROVED\", \"approval_comment\": \"支持朋辈学业帮扶与班级专业图书角长期建设，请严格凭正规出版物与文印发票核销。\"}','677f77fc3e01fb8cb15150f008c4f73dbdba04b9475e8eedb9de4e3f39810d2d','1e85808ce84a4a39522e182fed8f10a0f378e542fef0855cdabda57afd395230','2026-09-16 10:20:00'),(3,'fund_budget','3','UPDATE','周怀瑾（班主任 / 教授）','[\"approval_status\", \"approver_id\", \"approval_comment\", \"approved_at\"]','{\"budget_id\": 3, \"approver_id\": null, \"used_amount\": 0.00, \"budget_title\": \"十一月示范主题团日与光谷科创研学预算\", \"planned_amount\": 700.00, \"approval_status\": \"PENDING\", \"approval_comment\": null}','{\"budget_id\": 3, \"approver_id\": 1, \"used_amount\": 0.00, \"budget_title\": \"十一月示范主题团日与光谷科创研学预算\", \"planned_amount\": 700.00, \"approval_status\": \"APPROVED\", \"approval_comment\": \"主题鲜明，注意集体出行乘车安全，严禁用于个人餐饮娱乐开支。\"}','1e85808ce84a4a39522e182fed8f10a0f378e542fef0855cdabda57afd395230','43e600fe7492822b263268be7b9688ddce1675befe52c12f4d5610920ef44853','2026-10-12 15:10:00'),(4,'expense_claim','1','UPDATE','周怀瑾（财务终审教师）','[\"audit_status\", \"auditor_teacher_id\", \"audit_opinion\", \"audited_at\"]','{\"claim_id\": 1, \"claim_no\": \"CLM2026101501\", \"budget_id\": 1, \"audit_status\": \"PENDING\", \"claim_amount\": 450.00, \"audit_opinion\": null, \"auditor_teacher_id\": null}','{\"claim_id\": 1, \"claim_no\": \"CLM2026101501\", \"budget_id\": 1, \"audit_status\": \"APPROVED\", \"claim_amount\": 450.00, \"audit_opinion\": \"票据正规，校企参访交通与铭牌开支属实，准予核销。\", \"auditor_teacher_id\": 1}','43e600fe7492822b263268be7b9688ddce1675befe52c12f4d5610920ef44853','d6ea7cc50ac4850b5467490763f3d9761963994ee20bf24bb5cfa6d1c213cb16','2026-10-16 14:30:00'),(5,'fund_budget','4','UPDATE','周怀瑾（班主任 / 教授）','[\"approval_status\", \"approver_id\", \"approval_comment\", \"approved_at\"]','{\"budget_id\": 4, \"approver_id\": null, \"used_amount\": 0.00, \"budget_title\": \"冬日师生体育联谊与ACM备赛后勤保障预算\", \"planned_amount\": 800.00, \"approval_status\": \"PENDING\", \"approval_comment\": null}','{\"budget_id\": 4, \"approver_id\": 1, \"used_amount\": 0.00, \"budget_title\": \"冬日师生体育联谊与ACM备赛后勤保障预算\", \"planned_amount\": 800.00, \"approval_status\": \"APPROVED\", \"approval_comment\": \"劳逸结合，鼓励师生走下网络走向球场，批准执行。\"}','d6ea7cc50ac4850b5467490763f3d9761963994ee20bf24bb5cfa6d1c213cb16','b3211e9831d0880617007b9b6b67c36c90025ee6bf7a2d5cdd57ba230796125a','2026-10-28 11:00:00'),(6,'expense_claim','3','UPDATE','周怀瑾（财务终审教师）','[\"audit_status\", \"auditor_teacher_id\", \"audit_opinion\", \"audited_at\"]','{\"claim_id\": 3, \"claim_no\": \"CLM2026110801\", \"budget_id\": 3, \"audit_status\": \"PENDING\", \"claim_amount\": 520.00, \"audit_opinion\": null, \"auditor_teacher_id\": null}','{\"claim_id\": 3, \"claim_no\": \"CLM2026110801\", \"budget_id\": 3, \"audit_status\": \"APPROVED\", \"claim_amount\": 520.00, \"audit_opinion\": \"示范主题团日集体研学交通与团务物资相符，同意核销。\", \"auditor_teacher_id\": 1}','b3211e9831d0880617007b9b6b67c36c90025ee6bf7a2d5cdd57ba230796125a','1bef6e881254d5df14d68ccb2d6e7b76b1112967bd7e79154a4d79e277ac4b1a','2026-11-09 16:20:00'),(7,'expense_claim','4','UPDATE','周怀瑾（财务终审教师）','[\"audit_status\", \"auditor_teacher_id\", \"audit_opinion\", \"audited_at\"]','{\"claim_id\": 4, \"claim_no\": \"CLM2026111701\", \"budget_id\": 2, \"audit_status\": \"PENDING\", \"claim_amount\": 300.00, \"audit_opinion\": null, \"auditor_teacher_id\": null}','{\"claim_id\": 4, \"claim_no\": \"CLM2026111701\", \"budget_id\": 2, \"audit_status\": \"APPROVED\", \"claim_amount\": 300.00, \"audit_opinion\": \"图书已登记入班级图书角资产台账，京东全电发票有效，同意核销。\", \"auditor_teacher_id\": 1}','1bef6e881254d5df14d68ccb2d6e7b76b1112967bd7e79154a4d79e277ac4b1a','f089f5a47b80423a1c2a6ea13dc306e63f3a0730d5533f0ae1d768206ea6dcd1','2026-11-18 09:45:00'),(8,'award_candidate','8','UPDATE','许清如（评优监督教师）','[\"qualify_status\", \"review_remark\"]','{\"poll_id\": 2, \"gpa_score\": 3.96, \"student_id\": 4, \"candidate_id\": 8, \"review_remark\": null, \"qualify_status\": \"PENDING\"}','{\"poll_id\": 2, \"gpa_score\": 3.96, \"student_id\": 4, \"candidate_id\": 8, \"review_remark\": \"许清如老师审定：学风引领作用极其显著，深受同学好评，资格通过。\", \"qualify_status\": \"QUALIFIED\"}','f089f5a47b80423a1c2a6ea13dc306e63f3a0730d5533f0ae1d768206ea6dcd1','af5d4292cb9f4a6fd6cc1d857379171df031d64c3aec54e1d3b97f5e153fd8c6','2026-11-29 16:05:00'),(9,'expense_claim','6','UPDATE','周怀瑾（财务终审教师）','[\"audit_status\", \"auditor_teacher_id\", \"audit_opinion\", \"audited_at\"]','{\"claim_id\": 6, \"claim_no\": \"CLM2026120201\", \"budget_id\": 4, \"audit_status\": \"PENDING\", \"claim_amount\": 280.00, \"audit_opinion\": null, \"auditor_teacher_id\": null}','{\"claim_id\": 6, \"claim_no\": \"CLM2026120201\", \"budget_id\": 4, \"audit_status\": \"APPROVED\", \"claim_amount\": 280.00, \"audit_opinion\": \"师生羽毛球联谊赛场地凭证与用球发票齐全，准予核销。\", \"auditor_teacher_id\": 1}','af5d4292cb9f4a6fd6cc1d857379171df031d64c3aec54e1d3b97f5e153fd8c6','668ff8b50557cb5ffbc2611564efb081909420c4709512597c973ea1b946f183','2026-12-03 10:30:00'),(10,'leave_request','4','UPDATE','周怀瑾（请假审批教师）','[\"approval_status\", \"reviewer_teacher_id\", \"review_comment\", \"reviewed_at\"]','{\"leave_id\": 4, \"leave_no\": \"LV2026120501\", \"leave_type\": \"COMPETITION\", \"student_id\": 8, \"review_comment\": null, \"approval_status\": \"PENDING\", \"reviewer_teacher_id\": null}','{\"leave_id\": 4, \"leave_no\": \"LV2026120501\", \"leave_type\": \"COMPETITION\", \"student_id\": 8, \"review_comment\": \"批准公假！羽毛球联谊赛考勤系统将自动联动本公假单予以免签，全力冲刺总决赛！\", \"approval_status\": \"APPROVED\", \"reviewer_teacher_id\": 1}','668ff8b50557cb5ffbc2611564efb081909420c4709512597c973ea1b946f183','2228389be04c3a06718b57e94643cd61c0915b655b8d10499f594d8d1686d8a9','2026-12-05 17:40:00');
/*!40000 ALTER TABLE `sys_audit_change_log` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `teacher`
--

DROP TABLE IF EXISTS `teacher`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `teacher` (
  `teacher_id` int NOT NULL AUTO_INCREMENT COMMENT '教师主键ID',
  `class_id` int NOT NULL COMMENT '所带班级ID',
  `teacher_no` varchar(20) NOT NULL COMMENT '教工号（唯一登录账号）',
  `real_name` varchar(50) NOT NULL COMMENT '教师真实姓名',
  `password_hash` char(64) NOT NULL COMMENT 'SHA-256登录密码哈希值',
  `role_type` enum('HEAD_TEACHER','COUNSELOR','ACADEMIC_ADVISOR') NOT NULL COMMENT '导师职责类型：HEAD_TEACHER班主任/COUNSELOR专职辅导员/ACADEMIC_ADVISOR学业导师',
  `title_name` varchar(60) NOT NULL COMMENT '专业技术职称与学术头衔',
  `phone` varchar(20) NOT NULL COMMENT '办公联系电话',
  `email` varchar(100) NOT NULL COMMENT '教师官方邮箱',
  `office_room` varchar(80) NOT NULL COMMENT '办公楼宇与房间号',
  `research_area` varchar(200) DEFAULT NULL COMMENT '研究方向或育人分工说明',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '档案创建时间',
  PRIMARY KEY (`teacher_id`),
  UNIQUE KEY `uk_teacher_no` (`teacher_no`),
  KEY `fk_teacher_class` (`class_id`),
  CONSTRAINT `fk_teacher_class` FOREIGN KEY (`class_id`) REFERENCES `class_info` (`class_id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='指导教师与辅导员表';
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `teacher`
--

LOCK TABLES `teacher` WRITE;
/*!40000 ALTER TABLE `teacher` DISABLE KEYS */;
INSERT INTO `teacher` VALUES (1,1,'T2016008','周怀瑾','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','HEAD_TEACHER','教授 / 博士生导师（IEEE Senior Member）','13802716008','hjzhou@ieee-honors.edu.cn','南一楼西308分布式系统实验室','云原生分布式数据库内核、事务存储引擎与异构算力调度','2024-09-01 09:00:00'),(2,1,'T2020042','许清如','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','COUNSELOR','讲师 / 本科生专职辅导员','13902720042','qrxu@ieee-honors.edu.cn','南一楼东105学生工作办公室','拔尖创新人才党建团建、日常思政管理与升学就业指导','2024-09-01 09:00:00'),(3,1,'T2018019','方致远','8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92','ACADEMIC_ADVISOR','副教授 / 荣誉学业与竞赛导师','13702718019','zyfang@ieee-honors.edu.cn','南一楼西412智能计算中心','计算机体系结构、昇腾AI算子编译优化与ICPC程序设计竞赛指导','2024-09-01 09:00:00');
/*!40000 ALTER TABLE `teacher` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Temporary view structure for view `v_activity_overview`
--

DROP TABLE IF EXISTS `v_activity_overview`;
/*!50001 DROP VIEW IF EXISTS `v_activity_overview`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `v_activity_overview` AS SELECT 
 1 AS `activity_id`,
 1 AS `class_id`,
 1 AS `class_code`,
 1 AS `class_name`,
 1 AS `title`,
 1 AS `subtitle`,
 1 AS `cover_tag`,
 1 AS `description`,
 1 AS `category_id`,
 1 AS `category_name`,
 1 AS `category_code`,
 1 AS `badge_color`,
 1 AS `publisher_committee_id`,
 1 AS `publisher_student_id`,
 1 AS `publisher_name`,
 1 AS `publisher_position`,
 1 AS `budget_id`,
 1 AS `budget_title`,
 1 AS `location`,
 1 AS `start_time`,
 1 AS `end_time`,
 1 AS `reg_deadline`,
 1 AS `max_participants`,
 1 AS `current_participants`,
 1 AS `remaining_slots`,
 1 AS `fill_rate_pct`,
 1 AS `reward_points`,
 1 AS `is_mandatory`,
 1 AS `activity_status`,
 1 AS `has_summary`,
 1 AS `satisfaction_score`,
 1 AS `created_at`*/;
SET character_set_client = @saved_cs_client;

--
-- Temporary view structure for view `v_award_poll_leaderboard`
--

DROP TABLE IF EXISTS `v_award_poll_leaderboard`;
/*!50001 DROP VIEW IF EXISTS `v_award_poll_leaderboard`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `v_award_poll_leaderboard` AS SELECT 
 1 AS `poll_id`,
 1 AS `poll_title`,
 1 AS `term_name`,
 1 AS `poll_category`,
 1 AS `poll_status`,
 1 AS `award_quota`,
 1 AS `max_votes_per_student`,
 1 AS `start_time`,
 1 AS `end_time`,
 1 AS `candidate_id`,
 1 AS `student_id`,
 1 AS `student_no`,
 1 AS `real_name`,
 1 AS `political_status`,
 1 AS `activity_points`,
 1 AS `gpa_score`,
 1 AS `honor_tags`,
 1 AS `achievement_statement`,
 1 AS `qualify_status`,
 1 AS `review_remark`,
 1 AS `vote_count`,
 1 AS `vote_rank`,
 1 AS `is_within_quota`*/;
SET character_set_client = @saved_cs_client;

--
-- Temporary view structure for view `v_class_fund_transparency`
--

DROP TABLE IF EXISTS `v_class_fund_transparency`;
/*!50001 DROP VIEW IF EXISTS `v_class_fund_transparency`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `v_class_fund_transparency` AS SELECT 
 1 AS `budget_id`,
 1 AS `account_id`,
 1 AS `account_name`,
 1 AS `class_id`,
 1 AS `term_name`,
 1 AS `budget_title`,
 1 AS `budget_category`,
 1 AS `budget_desc`,
 1 AS `planned_amount`,
 1 AS `used_amount`,
 1 AS `remaining_budget`,
 1 AS `execution_rate_pct`,
 1 AS `approval_status`,
 1 AS `approval_comment`,
 1 AS `approved_at`,
 1 AS `applicant_committee_id`,
 1 AS `applicant_name`,
 1 AS `applicant_position`,
 1 AS `approver_teacher_id`,
 1 AS `approver_teacher_name`,
 1 AS `approver_title`,
 1 AS `approved_claim_count`,
 1 AS `pending_claim_count`,
 1 AS `account_current_balance`,
 1 AS `account_total_income`,
 1 AS `account_total_expense`,
 1 AS `warning_threshold`,
 1 AS `created_at`*/;
SET character_set_client = @saved_cs_client;

--
-- Temporary view structure for view `v_notice_unread_tracker`
--

DROP TABLE IF EXISTS `v_notice_unread_tracker`;
/*!50001 DROP VIEW IF EXISTS `v_notice_unread_tracker`*/;
SET @saved_cs_client     = @@character_set_client;
/*!50503 SET character_set_client = utf8mb4 */;
/*!50001 CREATE VIEW `v_notice_unread_tracker` AS SELECT 
 1 AS `notice_id`,
 1 AS `class_id`,
 1 AS `title`,
 1 AS `notice_level`,
 1 AS `category_tag`,
 1 AS `published_at`,
 1 AS `confirm_deadline`,
 1 AS `is_overdue`,
 1 AS `publisher_display_name`,
 1 AS `student_id`,
 1 AS `student_no`,
 1 AS `real_name`,
 1 AS `gender`,
 1 AS `dorm_room`,
 1 AS `phone`,
 1 AS `email`*/;
SET character_set_client = @saved_cs_client;

--
-- Dumping events for database 'class_affairs_db'
--

--
-- Dumping routines for database 'class_affairs_db'
--
/*!50003 DROP PROCEDURE IF EXISTS `sp_confirm_fee_payment` */;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
CREATE DEFINER=`root`@`localhost` PROCEDURE `sp_confirm_fee_payment`(
    IN p_batch_id   INT,
    IN p_student_id INT,
    IN p_channel    VARCHAR(30)
)
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_pay_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_account_id INT;
    DECLARE v_batch_title VARCHAR(120);
    DECLARE v_amount DECIMAL(10,2);
    DECLARE v_target_cnt INT;
    DECLARE v_paid_cnt INT;
    DECLARE v_batch_status VARCHAR(20);
    DECLARE v_stu_name VARCHAR(50);
    DECLARE v_stu_no VARCHAR(20);
    DECLARE v_curr_balance DECIMAL(10,2);
    DECLARE v_new_balance DECIMAL(10,2);
    DECLARE v_channel_used VARCHAR(30);
    DECLARE v_trans_no VARCHAR(40);
    DECLARE v_biz_time DATETIME;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_fee_pay_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_fee_pay_guard;
    END IF;

    SET v_biz_time = COALESCE(@sim_biz_time, NOW());
    SET v_channel_used = COALESCE(NULLIF(TRIM(p_channel), ''), '支付宝班级小荷包');

    
    SELECT fp.pay_status, fcb.account_id, fcb.batch_title, fcb.amount_per_student,
           fcb.total_target_count, fcb.paid_count, fcb.batch_status,
           s.real_name, s.student_no
      INTO v_pay_status, v_account_id, v_batch_title, v_amount,
           v_target_cnt, v_paid_cnt, v_batch_status,
           v_stu_name, v_stu_no
      FROM fee_payment fp
      JOIN fee_collection_batch fcb ON fcb.batch_id = fp.batch_id
      JOIN student s ON s.student_id = fp.student_id
     WHERE fp.batch_id = p_batch_id
       AND fp.student_id = p_student_id
     LIMIT 1
       FOR UPDATE;

    IF v_pay_status IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【缴费确认失败】未找到该学生在本收缴批次下的应缴记录！';
    END IF;

    IF v_pay_status = 'PAID' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【重复入账拦截】该学生已完成本批次班费缴纳，请勿重复确认入账！';
    END IF;

    IF v_batch_status = 'CLOSED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【批次已归档】该班费收缴批次已结清关闭，无法继续记账！';
    END IF;

    
    SELECT current_balance
      INTO v_curr_balance
      FROM class_fund_account
     WHERE account_id = v_account_id
       FOR UPDATE;

    SET v_new_balance = v_curr_balance + v_amount;

    
    UPDATE fee_payment
       SET paid_amount = v_amount,
           pay_status = 'PAID',
           pay_channel = v_channel_used,
           paid_at = v_biz_time,
           remark = COALESCE(remark, CONCAT('经生活委员核验通过（', v_channel_used, '）'))
     WHERE batch_id = p_batch_id
       AND student_id = p_student_id;

    
    UPDATE fee_collection_batch
       SET paid_count = v_paid_cnt + 1,
           batch_status = IF(v_paid_cnt + 1 >= v_target_cnt, 'CLOSED', batch_status)
     WHERE batch_id = p_batch_id;

    
    UPDATE class_fund_account
       SET current_balance = v_new_balance,
           total_income = total_income + v_amount,
           updated_at = v_biz_time
     WHERE account_id = v_account_id;

    
    SET v_trans_no = CONCAT(
        'TRX-INC-',
        DATE_FORMAT(v_biz_time, '%Y%m%d'),
        '-B', p_batch_id,
        'S', LPAD(p_student_id, 3, '0')
    );

    INSERT INTO fund_transaction (
        account_id, trans_no, trans_type, amount, balance_after,
        ref_type, ref_id, counterparty, summary, trans_time
    ) VALUES (
        v_account_id,
        v_trans_no,
        'INCOME',
        v_amount,
        v_new_balance,
        'FEE_PAYMENT',
        p_student_id,
        CONCAT(v_stu_name, '（', v_stu_no, '）'),
        CONCAT('【班费缴纳】', v_batch_title, ' - ', v_stu_name, '（', v_channel_used, '）'),
        v_biz_time
    );

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_fee_pay_guard;
    END IF;
END ;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 DROP PROCEDURE IF EXISTS `sp_register_activity_safe` */;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
CREATE DEFINER=`root`@`localhost` PROCEDURE `sp_register_activity_safe`(
    IN p_activity_id INT,
    IN p_student_id  INT,
    IN p_remark      VARCHAR(200)
)
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_act_exists INT DEFAULT 0;
    DECLARE v_reg_id INT DEFAULT NULL;
    DECLARE v_reg_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_biz_time DATETIME;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_reg_act_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_reg_act_guard;
    END IF;

    SET v_biz_time = COALESCE(@sim_biz_time, NOW());

    
    SELECT COUNT(*)
      INTO v_act_exists
      FROM activity
     WHERE activity_id = p_activity_id
       FOR UPDATE;

    IF v_act_exists = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【报名失败】目标班级活动不存在！';
    END IF;

    
    SELECT reg_id, reg_status
      INTO v_reg_id, v_reg_status
      FROM activity_registration
     WHERE activity_id = p_activity_id
       AND student_id = p_student_id
     LIMIT 1
       FOR UPDATE;

    IF v_reg_id IS NULL THEN
        INSERT INTO activity_registration (
            activity_id, student_id, reg_status, apply_remark, registered_at
        ) VALUES (
            p_activity_id, p_student_id, 'REGISTERED', p_remark, v_biz_time
        );
    ELSEIF v_reg_status = 'CANCELLED' THEN
        UPDATE activity_registration
           SET reg_status = 'REGISTERED',
               apply_remark = COALESCE(p_remark, apply_remark),
               registered_at = v_biz_time,
               cancelled_at = NULL
         WHERE reg_id = v_reg_id;
    ELSE
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【重复报名拦截】您已成功报名该活动，请勿重复提交！';
    END IF;

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_reg_act_guard;
    END IF;
END ;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 DROP PROCEDURE IF EXISTS `sp_settle_activity_attendance` */;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
CREATE DEFINER=`root`@`localhost` PROCEDURE `sp_settle_activity_attendance`(
    IN  p_session_id  INT,
    OUT p_present_cnt INT,
    OUT p_leave_cnt   INT,
    OUT p_absent_cnt  INT
)
BEGIN
    DECLARE v_caller_autocommit INT DEFAULT 1;
    DECLARE v_activity_id INT DEFAULT NULL;
    DECLARE v_session_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_reward_points INT DEFAULT 0;
    DECLARE v_half_points INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_caller_autocommit = 1 THEN
            ROLLBACK;
        ELSE
            ROLLBACK TO SAVEPOINT sp_settle_att_guard;
        END IF;
        RESIGNAL;
    END;

    SET v_caller_autocommit = @@autocommit;
    IF v_caller_autocommit = 1 THEN
        START TRANSACTION;
    ELSE
        SAVEPOINT sp_settle_att_guard;
    END IF;

    
    SELECT cs.activity_id, cs.session_status, a.reward_points
      INTO v_activity_id, v_session_status, v_reward_points
      FROM checkin_session cs
      JOIN activity a ON a.activity_id = cs.activity_id
     WHERE cs.session_id = p_session_id
     LIMIT 1
       FOR UPDATE;

    IF v_activity_id IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【考勤结算失败】指定的签到场次不存在！';
    END IF;

    IF v_session_status = 'SETTLED' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = '【重复结算拦截】该场次已完成考勤与积分结算，请勿重复执行！';
    END IF;

    
    INSERT INTO checkin_record (
        session_id, student_id, attendance_status, checkin_time, points_awarded, operator_note
    )
    SELECT
        p_session_id,
        ar.student_id,
        'LEAVE',
        NULL,
        0,
        CONCAT('系统联动获批请假单自动免签（单号：', MAX(lr.leave_no), '）')
    FROM activity_registration ar
    JOIN leave_request lr
        ON lr.student_id = ar.student_id
       AND lr.activity_id = v_activity_id
       AND lr.approval_status IN ('APPROVED', 'REPORTED_BACK')
    LEFT JOIN checkin_record cr
        ON cr.session_id = p_session_id
       AND cr.student_id = ar.student_id
    WHERE ar.activity_id = v_activity_id
      AND ar.reg_status = 'REGISTERED'
      AND cr.checkin_id IS NULL
    GROUP BY ar.student_id;

    
    INSERT INTO checkin_record (
        session_id, student_id, attendance_status, checkin_time, points_awarded, operator_note
    )
    SELECT
        p_session_id,
        ar.student_id,
        'ABSENT',
        NULL,
        0,
        '场次结算时未签到且无获批请假记录，系统自动记为缺勤'
    FROM activity_registration ar
    LEFT JOIN checkin_record cr
        ON cr.session_id = p_session_id
       AND cr.student_id = ar.student_id
    WHERE ar.activity_id = v_activity_id
      AND ar.reg_status = 'REGISTERED'
      AND cr.checkin_id IS NULL;

    
    IF v_reward_points > 0 THEN
        SET v_half_points = GREATEST(FLOOR(v_reward_points / 2), 1);

        UPDATE student s
          JOIN checkin_record cr ON cr.student_id = s.student_id
           SET s.activity_points = s.activity_points + CASE
                   WHEN cr.attendance_status = 'PRESENT' THEN v_reward_points
                   WHEN cr.attendance_status = 'LATE'    THEN v_half_points
                   ELSE 0
               END
         WHERE cr.session_id = p_session_id
           AND cr.attendance_status IN ('PRESENT', 'LATE')
           AND cr.points_awarded = 0;

        UPDATE checkin_record
           SET points_awarded = CASE
                   WHEN attendance_status = 'PRESENT' THEN v_reward_points
                   WHEN attendance_status = 'LATE'    THEN v_half_points
                   ELSE 0
               END
         WHERE session_id = p_session_id
           AND attendance_status IN ('PRESENT', 'LATE')
           AND points_awarded = 0;
    END IF;

    
    UPDATE checkin_session
       SET session_status = 'SETTLED'
     WHERE session_id = p_session_id;

    UPDATE activity
       SET activity_status = 'ENDED'
     WHERE activity_id = v_activity_id;

    
    SELECT
        COALESCE(SUM(CASE WHEN attendance_status IN ('PRESENT', 'LATE') THEN 1 ELSE 0 END), 0),
        COALESCE(SUM(CASE WHEN attendance_status = 'LEAVE' THEN 1 ELSE 0 END), 0),
        COALESCE(SUM(CASE WHEN attendance_status = 'ABSENT' THEN 1 ELSE 0 END), 0)
      INTO p_present_cnt, p_leave_cnt, p_absent_cnt
      FROM checkin_record
     WHERE session_id = p_session_id;

    IF v_caller_autocommit = 1 THEN
        COMMIT;
    ELSE
        RELEASE SAVEPOINT sp_settle_att_guard;
    END IF;
END ;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;
/*!50003 DROP PROCEDURE IF EXISTS `sp_student_engagement_ranking` */;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;
/*!50003 SET character_set_client  = utf8mb4 */ ;
/*!50003 SET character_set_results = utf8mb4 */ ;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;
DELIMITER ;;
CREATE DEFINER=`root`@`localhost` PROCEDURE `sp_student_engagement_ranking`(
    IN p_class_id INT
)
BEGIN
    WITH reg_stats AS (
        SELECT
            ar.student_id,
            COUNT(*) AS registered_activity_count
        FROM activity_registration ar
        JOIN activity a ON a.activity_id = ar.activity_id
        WHERE a.class_id = p_class_id
          AND ar.reg_status = 'REGISTERED'
        GROUP BY ar.student_id
    ),
    attend_stats AS (
        SELECT
            cr.student_id,
            COUNT(*) AS attended_session_count
        FROM checkin_record cr
        JOIN checkin_session cs ON cs.session_id = cr.session_id
        JOIN activity a ON a.activity_id = cs.activity_id
        WHERE a.class_id = p_class_id
          AND cr.attendance_status IN ('PRESENT', 'LATE')
        GROUP BY cr.student_id
    ),
    mandatory_notice_cnt AS (
        SELECT COUNT(*) AS total_mandatory
        FROM notice
        WHERE class_id = p_class_id
          AND require_confirm = 1
    ),
    notice_read_stats AS (
        SELECT
            nr.student_id,
            COUNT(*) AS confirmed_mandatory_count
        FROM notice_read nr
        JOIN notice n ON n.notice_id = nr.notice_id
        WHERE n.class_id = p_class_id
          AND n.require_confirm = 1
        GROUP BY nr.student_id
    ),
    vote_stats AS (
        SELECT
            av.voter_student_id AS student_id,
            COUNT(*) AS poll_votes_cast
        FROM award_vote av
        JOIN award_candidate ac ON ac.candidate_id = av.candidate_id
        JOIN award_poll ap ON ap.poll_id = ac.poll_id
        WHERE ap.class_id = p_class_id
        GROUP BY av.voter_student_id
    )
    SELECT
        s.student_id,
        s.student_no,
        s.real_name,
        s.gender,
        s.dorm_room,
        s.political_status,
        COALESCE(cm.position_name, '班级成员') AS position_name,
        s.activity_points,
        COALESCE(rs.registered_activity_count, 0) AS registered_activity_count,
        COALESCE(ats.attended_session_count, 0) AS attended_session_count,
        mnc.total_mandatory AS mandatory_notice_total,
        COALESCE(nrs.confirmed_mandatory_count, 0) AS mandatory_notice_read,
        CASE
            WHEN mnc.total_mandatory = 0 THEN 100.00
            ELSE ROUND(COALESCE(nrs.confirmed_mandatory_count, 0) * 100.0 / mnc.total_mandatory, 2)
        END AS notice_confirm_rate_pct,
        COALESCE(vs.poll_votes_cast, 0) AS poll_votes_cast,
        ROUND(
            s.activity_points * 5.0
            + COALESCE(ats.attended_session_count, 0) * 6.0
            + (CASE WHEN mnc.total_mandatory = 0 THEN 100.00
                    ELSE COALESCE(nrs.confirmed_mandatory_count, 0) * 100.0 / mnc.total_mandatory
               END) * 0.25
            + COALESCE(vs.poll_votes_cast, 0) * 3.0,
            2
        ) AS engagement_score,
        DENSE_RANK() OVER (
            ORDER BY
                s.activity_points DESC,
                COALESCE(ats.attended_session_count, 0) DESC,
                COALESCE(nrs.confirmed_mandatory_count, 0) DESC,
                COALESCE(vs.poll_votes_cast, 0) DESC
        ) AS engagement_rank
    FROM student s
    CROSS JOIN mandatory_notice_cnt mnc
    LEFT JOIN committee_member cm
        ON cm.student_id = s.student_id
       AND cm.is_active = 1
    LEFT JOIN reg_stats rs ON rs.student_id = s.student_id
    LEFT JOIN attend_stats ats ON ats.student_id = s.student_id
    LEFT JOIN notice_read_stats nrs ON nrs.student_id = s.student_id
    LEFT JOIN vote_stats vs ON vs.student_id = s.student_id
    WHERE s.class_id = p_class_id
      AND s.account_status = 'ACTIVE'
    ORDER BY engagement_rank ASC, s.student_no ASC;
END ;;
DELIMITER ;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;
/*!50003 SET character_set_client  = @saved_cs_client */ ;
/*!50003 SET character_set_results = @saved_cs_results */ ;
/*!50003 SET collation_connection  = @saved_col_connection */ ;

--
-- Current Database: `class_affairs_db`
--

USE `class_affairs_db`;

--
-- Final view structure for view `v_activity_overview`
--

/*!50001 DROP VIEW IF EXISTS `v_activity_overview`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v_activity_overview` (`activity_id`,`class_id`,`class_code`,`class_name`,`title`,`subtitle`,`cover_tag`,`description`,`category_id`,`category_name`,`category_code`,`badge_color`,`publisher_committee_id`,`publisher_student_id`,`publisher_name`,`publisher_position`,`budget_id`,`budget_title`,`location`,`start_time`,`end_time`,`reg_deadline`,`max_participants`,`current_participants`,`remaining_slots`,`fill_rate_pct`,`reward_points`,`is_mandatory`,`activity_status`,`has_summary`,`satisfaction_score`,`created_at`) AS select `a`.`activity_id` AS `activity_id`,`a`.`class_id` AS `class_id`,`ci`.`class_code` AS `class_code`,`ci`.`class_name` AS `class_name`,`a`.`title` AS `title`,`a`.`subtitle` AS `subtitle`,`a`.`cover_tag` AS `cover_tag`,`a`.`description` AS `description`,`a`.`category_id` AS `category_id`,`ac`.`category_name` AS `category_name`,`ac`.`category_code` AS `category_code`,`ac`.`badge_color` AS `badge_color`,`a`.`publisher_id` AS `publisher_id`,`cm`.`student_id` AS `student_id`,`stu`.`real_name` AS `real_name`,`cm`.`position_name` AS `position_name`,`a`.`budget_id` AS `budget_id`,`fb`.`budget_title` AS `budget_title`,`a`.`location` AS `location`,`a`.`start_time` AS `start_time`,`a`.`end_time` AS `end_time`,`a`.`reg_deadline` AS `reg_deadline`,`a`.`max_participants` AS `max_participants`,`a`.`current_participants` AS `current_participants`,greatest((`a`.`max_participants` - `a`.`current_participants`),0) AS `remaining_slots`,round(((`a`.`current_participants` * 100.0) / `a`.`max_participants`),2) AS `fill_rate_pct`,`a`.`reward_points` AS `reward_points`,`a`.`is_mandatory` AS `is_mandatory`,`a`.`activity_status` AS `activity_status`,(case when (`asum`.`summary_id` is not null) then 1 else 0 end) AS `has_summary`,`asum`.`satisfaction_score` AS `satisfaction_score`,`a`.`created_at` AS `created_at` from ((((((`activity` `a` join `class_info` `ci` on((`ci`.`class_id` = `a`.`class_id`))) join `activity_category` `ac` on((`ac`.`category_id` = `a`.`category_id`))) join `committee_member` `cm` on((`cm`.`committee_id` = `a`.`publisher_id`))) join `student` `stu` on((`stu`.`student_id` = `cm`.`student_id`))) left join `fund_budget` `fb` on((`fb`.`budget_id` = `a`.`budget_id`))) left join `activity_summary` `asum` on((`asum`.`activity_id` = `a`.`activity_id`))) */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;

--
-- Final view structure for view `v_award_poll_leaderboard`
--

/*!50001 DROP VIEW IF EXISTS `v_award_poll_leaderboard`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v_award_poll_leaderboard` (`poll_id`,`poll_title`,`term_name`,`poll_category`,`poll_status`,`award_quota`,`max_votes_per_student`,`start_time`,`end_time`,`candidate_id`,`student_id`,`student_no`,`real_name`,`political_status`,`activity_points`,`gpa_score`,`honor_tags`,`achievement_statement`,`qualify_status`,`review_remark`,`vote_count`,`vote_rank`,`is_within_quota`) AS select `ap`.`poll_id` AS `poll_id`,`ap`.`poll_title` AS `poll_title`,`ap`.`term_name` AS `term_name`,`ap`.`poll_category` AS `poll_category`,`ap`.`poll_status` AS `poll_status`,`ap`.`award_quota` AS `award_quota`,`ap`.`max_votes_per_student` AS `max_votes_per_student`,`ap`.`start_time` AS `start_time`,`ap`.`end_time` AS `end_time`,`ac`.`candidate_id` AS `candidate_id`,`ac`.`student_id` AS `student_id`,`s`.`student_no` AS `student_no`,`s`.`real_name` AS `real_name`,`s`.`political_status` AS `political_status`,`s`.`activity_points` AS `activity_points`,`ac`.`gpa_score` AS `gpa_score`,`ac`.`honor_tags` AS `honor_tags`,`ac`.`achievement_statement` AS `achievement_statement`,`ac`.`qualify_status` AS `qualify_status`,`ac`.`review_remark` AS `review_remark`,`ac`.`vote_count` AS `vote_count`,rank() OVER (PARTITION BY `ac`.`poll_id` ORDER BY `ac`.`vote_count` desc,`ac`.`gpa_score` desc )  AS `vote_rank`,(case when ((`ac`.`qualify_status` = 'QUALIFIED') and (rank() OVER (PARTITION BY `ac`.`poll_id` ORDER BY `ac`.`vote_count` desc,`ac`.`gpa_score` desc )  <= `ap`.`award_quota`)) then 1 else 0 end) AS `is_within_quota` from ((`award_candidate` `ac` join `award_poll` `ap` on((`ap`.`poll_id` = `ac`.`poll_id`))) join `student` `s` on((`s`.`student_id` = `ac`.`student_id`))) */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;

--
-- Final view structure for view `v_class_fund_transparency`
--

/*!50001 DROP VIEW IF EXISTS `v_class_fund_transparency`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v_class_fund_transparency` (`budget_id`,`account_id`,`account_name`,`class_id`,`term_name`,`budget_title`,`budget_category`,`budget_desc`,`planned_amount`,`used_amount`,`remaining_budget`,`execution_rate_pct`,`approval_status`,`approval_comment`,`approved_at`,`applicant_committee_id`,`applicant_name`,`applicant_position`,`approver_teacher_id`,`approver_teacher_name`,`approver_title`,`approved_claim_count`,`pending_claim_count`,`account_current_balance`,`account_total_income`,`account_total_expense`,`warning_threshold`,`created_at`) AS select `fb`.`budget_id` AS `budget_id`,`fb`.`account_id` AS `account_id`,`cfa`.`account_name` AS `account_name`,`cfa`.`class_id` AS `class_id`,`fb`.`term_name` AS `term_name`,`fb`.`budget_title` AS `budget_title`,`fb`.`budget_category` AS `budget_category`,`fb`.`budget_desc` AS `budget_desc`,`fb`.`planned_amount` AS `planned_amount`,`fb`.`used_amount` AS `used_amount`,(`fb`.`planned_amount` - `fb`.`used_amount`) AS `remaining_budget`,round(((`fb`.`used_amount` * 100.0) / `fb`.`planned_amount`),2) AS `execution_rate_pct`,`fb`.`approval_status` AS `approval_status`,`fb`.`approval_comment` AS `approval_comment`,`fb`.`approved_at` AS `approved_at`,`fb`.`applicant_id` AS `applicant_id`,`stu`.`real_name` AS `real_name`,`cm`.`position_name` AS `position_name`,`fb`.`approver_id` AS `approver_id`,`t`.`real_name` AS `real_name`,`t`.`title_name` AS `title_name`,(select count(0) from `expense_claim` `ec` where ((`ec`.`budget_id` = `fb`.`budget_id`) and (`ec`.`audit_status` = 'APPROVED'))) AS `Name_exp_22`,(select count(0) from `expense_claim` `ec` where ((`ec`.`budget_id` = `fb`.`budget_id`) and (`ec`.`audit_status` = 'PENDING'))) AS `Name_exp_23`,`cfa`.`current_balance` AS `current_balance`,`cfa`.`total_income` AS `total_income`,`cfa`.`total_expense` AS `total_expense`,`cfa`.`warning_threshold` AS `warning_threshold`,`fb`.`created_at` AS `created_at` from ((((`fund_budget` `fb` join `class_fund_account` `cfa` on((`cfa`.`account_id` = `fb`.`account_id`))) join `committee_member` `cm` on((`cm`.`committee_id` = `fb`.`applicant_id`))) join `student` `stu` on((`stu`.`student_id` = `cm`.`student_id`))) left join `teacher` `t` on((`t`.`teacher_id` = `fb`.`approver_id`))) */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;

--
-- Final view structure for view `v_notice_unread_tracker`
--

/*!50001 DROP VIEW IF EXISTS `v_notice_unread_tracker`*/;
/*!50001 SET @saved_cs_client          = @@character_set_client */;
/*!50001 SET @saved_cs_results         = @@character_set_results */;
/*!50001 SET @saved_col_connection     = @@collation_connection */;
/*!50001 SET character_set_client      = utf8mb4 */;
/*!50001 SET character_set_results     = utf8mb4 */;
/*!50001 SET collation_connection      = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v_notice_unread_tracker` (`notice_id`,`class_id`,`title`,`notice_level`,`category_tag`,`published_at`,`confirm_deadline`,`is_overdue`,`publisher_display_name`,`student_id`,`student_no`,`real_name`,`gender`,`dorm_room`,`phone`,`email`) AS select `n`.`notice_id` AS `notice_id`,`n`.`class_id` AS `class_id`,`n`.`title` AS `title`,`n`.`notice_level` AS `notice_level`,`n`.`category_tag` AS `category_tag`,`n`.`published_at` AS `published_at`,`n`.`confirm_deadline` AS `confirm_deadline`,(case when ((`n`.`confirm_deadline` is not null) and (now() > `n`.`confirm_deadline`)) then 1 else 0 end) AS `is_overdue`,coalesce(concat(`t`.`real_name`,'（',`t`.`title_name`,'）'),concat(`cstu`.`real_name`,'（',`cm`.`position_name`,'）')) AS `publisher_display_name`,`s`.`student_id` AS `student_id`,`s`.`student_no` AS `student_no`,`s`.`real_name` AS `real_name`,`s`.`gender` AS `gender`,`s`.`dorm_room` AS `dorm_room`,`s`.`phone` AS `phone`,`s`.`email` AS `email` from (((((`notice` `n` join `student` `s` on(((`s`.`class_id` = `n`.`class_id`) and (`s`.`account_status` = 'ACTIVE')))) left join `notice_read` `nr` on(((`nr`.`notice_id` = `n`.`notice_id`) and (`nr`.`student_id` = `s`.`student_id`)))) left join `teacher` `t` on((`t`.`teacher_id` = `n`.`publisher_teacher_id`))) left join `committee_member` `cm` on((`cm`.`committee_id` = `n`.`publisher_committee_id`))) left join `student` `cstu` on((`cstu`.`student_id` = `cm`.`student_id`))) where ((`n`.`require_confirm` = 1) and (`nr`.`student_id` is null)) */;
/*!50001 SET character_set_client      = @saved_cs_client */;
/*!50001 SET character_set_results     = @saved_cs_results */;
/*!50001 SET collation_connection      = @saved_col_connection */;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-07 19:22:14
