# 深圳大学 · 人工智能学院 × 大数据系统计算技术国家工程实验室 — 班级事务与活动管理平台 UI 与交互设计规范

> **文档版本**：`v11.0.0 Production Release`  
> **设计体系**：**80/15/5 退饱和深大荔枝红 × 牛津藏蓝学术编辑部美学** — 80% 矿物纸白与中性石板灰（`#F6F7F8` / `#FFFFFF`） × 15% 退饱和深大荔枝红（SZU Wine `#7A0C35`）与牛津藏蓝（Oxford Slate Navy `#182F53`） × 5% 沉稳古铜金（`#8A6A2F`）与学术鼠尾草绿（`#1F6A58`）  
> **权威令牌源**：[`frontend/src/styles/tokens.css`](../frontend/src/styles/tokens.css) · [`frontend/src/styles/design-system.css`](../frontend/src/styles/design-system.css) · [`frontend/src/components/dashboard/workbench-shared.css`](../frontend/src/components/dashboard/workbench-shared.css)  
> **质量门禁**：`impeccable detect --json frontend/src` **`[]`（0 警告）** · `vite build` 零错误零警告 · 0 `transition: all` · 0 `bounce-easing` · 6/6 `v-html` XSS 清洗 · Playwright **236 态 + 12 图灯箱 + `prefers-reduced-motion`** 全绿验收  
> **适用对象**：深圳大学 2024 / 2025 / 2026 级人工智能（IEEE 荣誉班）内部日常事务平台前端研发、响应式视觉验收与三角色权限隔离核验

---

## 一、80/15/5 退饱和设计哲学与四项结构铁律

系统立足于高校内部日常治理工作台的严肃性与高频可读性，彻底抛弃高饱和霓虹渐变与重度圆角卡片模板，确立以下 **四项核心视觉与交互铁律**：

1. **80 / 15 / 5 退饱和色阶比例控制**：
   - **80% 静谧画布与中性表面**：大面积采用矿物纸白（`#F6F7F8`）、微灰衬底（`#EFF1F4`）与纯白高台（`#FFFFFF`），配深石板墨色正文（`#141C26`），确保高密度表格与长表单长时间浏览不刺眼；
   - **15% 校院双主色克制锚定**：以退饱和深大荔枝红（SZU Wine `#7A0C35`）统领 82px 顶部建筑报头与核心主操作按钮，以牛津藏蓝（Oxford Slate Navy `#182F53`）承载科研学风、校历与辅助强调；
   - **5% 低饱和语义点睛**：仅以沉稳古铜金（`#8A6A2F`）标识待审/荣誉标尺，以学术鼠尾草绿（`#1F6A58`）标识已合规/已核验/已签收状态，全站零荧光高饱和噪点色。
2. **0px 锐利建筑几何（`--radius-none: 0px`）与发丝网格**：
   - 宏观容器、表格、抽屉、模态框、状态徽章与顶栏控件全面坚持 `0px` 直角边界，以 `1px` 发丝线（`--border-default: rgba(20, 28, 38, 0.13)`）与精细多层微阴影阶梯建立结构纵深。
3. **三轨学术排印与 100% 零敏感隐私底线**：
   - 光学衬线标题（`--font-display`: `Newsreader`, `Noto Serif SC`, `Songti SC`, `Georgia`）负责章节叙事；几何无衬线正文（`--font-sans`: `HarmonyOS Sans SC`, `PingFang SC`, `Microsoft YaHei UI`, `system-ui`）保障清晰可读；等宽数字（`--font-mono`: `JetBrains Mono`, `Consolas` + `tabular-nums`）统领学号、金额、日期、考勤计数与编号。
   - **严禁展示任何敏感学业分数或排名字段**（100% 零敏感隐私保护），界面文案全面使用面向师生的直白日常中文。
4. **物理级微动效与无障碍降级**：
   - 严格显式声明合成友好过渡属性（**全站 0 `transition: all`、0 `bounce-easing`**），统一使用 `MOTION_EASE` 指数减速曲线（`--ease-out-quart: cubic-bezier(0.22, 1, 0.36, 1)` 等），指针微倾与探照灯绑定 `(hover: hover) and (pointer: fine)` 能力探测，并全站完整响应 `@media (prefers-reduced-motion: reduce)`。

---

## 二、色彩令牌与表面阶梯（`frontend/src/styles/tokens.css`）

所有颜色、表面玻璃、聚光径向渐变、多层阴影与缓动曲线均由 [`frontend/src/styles/tokens.css`](../frontend/src/styles/tokens.css) 集中导出，组件内禁止散落硬编码遗留高饱和色值。

### 2.1 80% 矿物纸白表面与石板墨色阶梯（WCAG AA 合规）

| 层级定位 | CSS 变量 | 色值 | 适用场景 |
| :--- | :--- | :--- | :--- |
| **全局画布底色** | `--bg-canvas` | `#F6F7F8` | 全站主背景（温和去眩光矿物纸白） |
| **次级表面 / 表头** | `--bg-subtle`（别名 `--bg-surface`） | `#EFF1F4` | 折叠面板底衬、用户菜单头部、数据表格表头 |
| **三级对比底色** | `--bg-muted` | `#E6E9EE` | 次级分组条、辅助统计槽底衬 |
| **卡片与高台表面** | `--surface-card` / `--surface-elevated` | `#FFFFFF` | 核心业务卡片、模态框、侧滑抽屉内容区 |
| **磨砂玻璃浮层** | `--surface-glass` / `--surface-glass-dark` | `rgba(255,255,255,0.86)` / `rgba(18,33,56,0.84)` | 首屏浮层、ECharts 悬浮提示舱、灯箱控制栏 |
| **交互悬停 / 选中** | `--surface-hover` / `--surface-selected` | `#F2F4F7` / `#F5EFF1` | 表格行悬停与列表选中反馈 |
| **石板墨色正文阶梯** | `--ink-primary` / `--ink-secondary` / `--ink-muted` / `--ink-subtle` | `#141C26` / `#425063` / `#526072` / `#5E6D80` | 主标题正文、次级描述、WCAG AA 辅助说明与微弱元信息 |
| **结构发丝线** | `--border-subtle` / `--border-default` / `--border-strong` | `rgba(20,28,38,0.08)` / `0.13` / `0.24` | `1px` 建筑网格分割线与表单控件描边 |

### 2.2 15% 退饱和深大荔枝红 × 牛津藏蓝与 5% 语义强调色

| 比例与语义通道 | 主色令牌 | 衍生状态 / 柔底色令牌 | 对应界面与业务语义 |
| :--- | :--- | :--- | :--- |
| **15% · 退饱和深大荔枝红（SZU Wine）** | `--accent: #7A0C35` | `hover: #610829` · `active: #4D0620` · `ink: #6B0A2E` · `soft: #F6EFF2` · `bright: #C85A7C` | 82px 报头主底色、主 CTA 按钮、选中激活状态、焦环 `--focus-ring-accent` |
| **15% · 牛津藏蓝（Oxford Slate Navy）** | `--tech-blue: #182F53` | `hover: #112340` · `mid: #284B7E` · `soft: #EEF2F7` · `bright: #5B82B8` | 顶部细眉线副段、校历与学风主题区块、竞赛/教务标签、焦环 `--focus-ring-navy` |
| **5% · 沉稳古铜金（Antique Brass）** | `--brass: #8A6A2F` | `bright: #CFAF70` · `soft: #F8F4EC` · `border: rgba(138,106,47,0.24)` | 待审批/待确认提示、荣誉入围标尺、报头激活底线（`#E8CFA0`） |
| **5% · 学术鼠尾草绿（Academic Sage）** | `--jade: #1F6A58` | `bright: #6BB3A0` · `soft: #EDF5F2` · `border: rgba(31,106,88,0.22)` | 合规核验、缴费到账、签到成功、公假销假归档 |
| **风控警示通道** | `--danger: #8E1B3A` | `soft: #F8EFF1` · `border: rgba(142,27,58,0.24)` | 触发器 `45000` 拦截警示、超预算提示、退出登录操作 |
| **深海学术舞台（克制使用）** | `--stage-dark: #122138` | `--stage-dark-2: #1A2E4C` · `--stage-ink: #F4F6FA` · `--stage-muted: #9FB0C7` | ECharts Tooltip 悬浮舱、特定深色高光卡片与通行证背面 |

### 2.3 多层克制阴影与聚光令牌（`v11.0.0`）

采用极低透明度冷石板多层阴影建立建筑纵深，配合边缘高光与制图探照灯微光：
- **静息与抬升阶梯**：`--shadow-xs`、`--shadow-sm`、`--shadow-md`、`--shadow-lg`、`--shadow-card-rest`、`--shadow-card-lift`、`--shadow-floating-glass`、`--shadow-drawer` 与 `--backdrop-scrim: rgba(18, 28, 45, 0.32)`；
- **品牌克制投影**：`--shadow-brand-glow`（深大荔枝红柔影）、`--shadow-navy-glow`（牛津藏蓝柔影）及 `--shadow-inset-top` / `--shadow-inset-dark` / `--shadow-inset-brand`；
- **制图探照灯色槽**：`--spotlight-warm`、`--spotlight-wine`、`--spotlight-navy`、`--spotlight-on-dark` 与 `--spotlight-on-dark-wine`。

---

## 三、三方原色官方联合徽标规范（`SzuJointBrand.vue`）

左上角品牌标识组件 [`frontend/src/components/ui/SzuJointBrand.vue`](../frontend/src/components/ui/SzuJointBrand.vue) 统一承担 **深圳大学 × 人工智能学院 × 大数据系统计算技术国家工程实验室** 三方协同联合呈现，严格遵守 **“原色无白框”** 准则：

1. **三枚核心徽标资源映射**（位于 `frontend/public/branding/`，配置于 [`frontend/src/utils/brandMeta.js`](../frontend/src/utils/brandMeta.js)）：
   - **深圳大学**：深色报头启用 `fullUniversityLogo` 时加载 `/branding/szu-logo-white.svg`（完整横版校徽 + 书法校名），浅色/打印场景支持 `/branding/szu-logo.svg` 与 `/branding/szu-emblem.svg`；
   - **人工智能学院**：固定加载透明外圈原色官方院徽 `/branding/szu-ai-logo.png`（保留原始科创蓝圆环与字样，`.crest-slot.is-ai` 设为 `border-radius: 50%; overflow: hidden` 紧贴裁剪，绝无白色矩形底衬）；
   - **大数据系统计算技术国家工程实验室**：固定加载透明外圈原色徽标 `/branding/szu-bdsc-logo-cutout.png`（保留原始蓝色外环 + 亮蓝 `B` + 翠绿 `D` 本色）。
2. **深大荔枝红报头轮廓增强**：
   - 在 `variant="on-dark"` 下不更改院徽与实验室徽标原色，仅在 `.crest-slot.is-ai, .crest-slot.is-bdsc` 施加 `box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.34)` 及 `.is-bdsc` 柔光 `drop-shadow(0 0 3px rgba(255, 255, 255, 0.28))`，确保在 `#7A0C35 -> #65092B` 报头上清晰锐利。
3. **四档高度规格**：
   - `sm`（紧凑弹窗页眉）：圆形徽标 `28px` / 横版校名 `30px`
   - `md`（常规横幅与认证页）：圆形徽标 `36px` / 横版校名 `38px`
   - `lg`（大型区块横幅）：圆形徽标 `40px` / 横版校名 `42px`
   - `xl`（主工作台 82px 官方报头）：**圆形徽标 `44px × 44px`、横版校名 `45px` 高**（`<= 1380px` 紧凑桌面平滑缩至 `38px / 39px`），以高辨识度统领全站左上角视觉重心。

---

## 四、零裁切全宽报头与多断点响应式矩阵（`App.vue`）

顶部全宽建筑报头 `.masthead` 彻底替代传统左侧边栏，释放 `100%` 水平内容展宽，并经 Playwright 四视口实机审计（`1024×768`、`1280×720`、`1440×900`、`1920×1080`）确认 100% 零裁切、零横向滚动条：

```mermaid
flowchart LR
    subgraph Masthead["82px 全宽深大荔枝红报头 (#7A0C35 -> #65092B) + 2px 建筑冠线 (#CFAF70 22% | #182F53 78%)"]
        Left["左区 · .brand-anchor<br/>3 枚原色官方徽标 (44px–45px)<br/>点击返回工作台"]
        Center["中区 · .masthead-nav<br/>8 项角色专属平铺导航 + 3px 暖香槟滑动底线 (#E8CFA0)<br/>仅展示当前角色已授权页面"]
        Right["右区 · .masthead-right<br/>[教师专属] 2024级|2025级|2026级 切换胶囊<br/>Ctrl+K 全局检索 · 规范个人菜单下拉"]
    end
```

### 4.1 关键结构参数

- **冠线（`.masthead-crown`）**：`height: 2px`，左侧 22% `#CFAF70` 荣誉金衔接右侧 78% `#182F53` 牛津藏蓝。
- **单行容器（`.masthead-inner`）**：`max-width: 1440px; height: 82px; flex-wrap: nowrap; min-width: 0`，配合 `body { overflow-x: clip; }` 杜绝横向滚动条与文字折行。
- **8 项角色专属平铺导航（`.masthead-nav-btn`）**：由 `useSlidingThumb` 驱动 `.nav-active-bar`（`height: 3px; background-color: #E8CFA0`）平滑滑动。

### 4.2 零裁切多断点响应式矩阵（对齐 [`frontend/src/App.vue`](../frontend/src/App.vue) 实装代码）

| 视口宽度断点 | 目标设备 / DPI 场景 | 自适应折叠与防裁切策略 |
| :--- | :--- | :--- |
| **`> 1500px`** | `1920×1080` / 2K 宽屏桌面 | 三枚原色徽标（`44px / 45px`）+ 8 项宽松导航 + 教师年级切换胶囊（教师态搜索自动收敛为 `34×34px` 图标按钮）+ 完整姓名职务菜单 |
| **`<= 1500px`（`>= 1024px`）** | **`1440×900` 标准宽屏桌面** | 报头内边距收紧至 `0 18px`，隐藏 `Ctrl+K` 键帽文字；教师态（`.has-grade-switcher`）导航收紧为 `0 6px`（`13.5px`）、隐藏职务角标仅保留真实姓名（`max-width: 112px`），确保 `1440px` 全角色零裁切 |
| **`<= 1380px`（`>= 1024px`）** | **`1280×720`（含 1920×1080 150% DPI）** | 报头内边距 `0 14px`、三枚徽标平滑缩放至 `38px / 39px`（间距 `7px`），教师态进一步收紧年级胶囊与导航角标间距，实测 `1280px` 逻辑宽度下 8 项导航、3 届切换与个人菜单 **100% 单行完整呈现** |
| **`<= 1260px` & `<= 1150px`** | **`1024×768` 紧凑分屏 / 平板横屏** | 分级缩紧徽标尺寸、导航字体与年级切换内边距，直至 `1024px` 仍保持单行不折行、0 水平溢出 |
| **`<= 1023px` / `<= 640px`** | 平板竖屏与移动端 | 报头高度降至 `76px` / `72px`，收起横向导航至双列建筑风抽屉 `.mobile-dropdown`（含三届快捷切换网格与个人账户汇总） |

---

## 五、开源 UX 设计模式借鉴与本土化落地

系统在保持原创 80/15/5 建筑编辑部美学的前提下，系统性吸收了四个成熟开源产品工程团队的交互范式并完成 Vue 3 原生实现：

| 参考开源体系 | 借鉴的核心 UX 设计模式 | 本项目对应组件与本土化落地实现 |
| :--- | :--- | :--- |
| **`makeplane/plane`** | 高密度任务流分层导航、卡片/表格双视图切换、紧凑内联状态徽章、`Ctrl+K` 全局命令面板 | [`CommandPalette.vue`](../frontend/src/components/CommandPalette.vue)（跨表实时检索与角色过滤直达）、[`StatusBadge.vue`](../frontend/src/components/ui/StatusBadge.vue)、`ActivitiesView.vue` / `NoticesView.vue` / `LeaveView.vue` 的 `卡片 \| 汇总表` 双视图切换 |
| **`twentyhq/twenty`** | `1px` 建筑发丝线分隔表格、克制筛选工具栏、右侧滑出详情与单据凭证抽屉 | [`StudentAffairsRecordPanel.vue`](../frontend/src/components/dashboard/StudentAffairsRecordPanel.vue)（多维检索与状态筛选台账）、[`BaseDrawer.vue`](../frontend/src/components/ui/BaseDrawer.vue)、[`StudentDossierDrawer.vue`](../frontend/src/components/chronicle/StudentDossierDrawer.vue)、[`FinanceVoucherDrawer.vue`](../frontend/src/components/finance/FinanceVoucherDrawer.vue)、[`ActivityDetailDrawer.vue`](../frontend/src/components/activities/ActivityDetailDrawer.vue) |
| **`calcom`（Cal.com）** | 清晰的日历月格、里程碑直跳、时段边界校验与标准 `.ics` 日程导出 | [`ClassScheduleCalendarPanel.vue`](../frontend/src/components/dashboard/ClassScheduleCalendarPanel.vue)（深大 2026–2027 秋季校历 + 本班事务网格联动）与 [`icsCalendar.js`](../frontend/src/utils/icsCalendar.js) 一键导入手机/电脑日历 |
| **`shadcn-ui`** | 语义化 CSS 变量分层、WAI-ARIA 对话框焦点陷阱、非侵入式 Toast 堆叠与分段滑轨 Tabs | [`tokens.css`](../frontend/src/styles/tokens.css) → [`design-system.css`](../frontend/src/styles/design-system.css)、[`BaseModal.vue`](../frontend/src/components/ui/BaseModal.vue)、[`EditorialTabs.vue`](../frontend/src/components/ui/EditorialTabs.vue)、[`AppToastStack.vue`](../frontend/src/components/ui/AppToastStack.vue) |

---

## 六、`v11.0.0` 物理级动效引擎、Fancy UI 精雕与真机几何防御规范

### 6.1 统一动效原语与合成友好铁律

1. **统一缓动曲线与时长（[`tokens.css`](../frontend/src/styles/tokens.css) + [`useMotion.js`](../frontend/src/composables/useMotion.js)）**：
   - `MOTION_EASE.enter` / `--ease-out-quart` / `--ease-editorial`: `cubic-bezier(0.22, 1, 0.36, 1)`（卡片浮起、模态/抽屉、状态徽章、列表进度条与海螺画廊主力曲线）；
   - `MOTION_EASE.glide` / `--ease-out-expo`: `cubic-bezier(0.16, 1, 0.3, 1)`（报头导航滑轨、页面微上浮切入）；
   - `MOTION_EASE.leave` / `--ease-in-fast`: `cubic-bezier(0.4, 0, 1, 1)`（轻量退场）；`--ease-snap`: `cubic-bezier(0.2, 0, 0, 1)`（瞬时微交互）；`--ease-spring-soft`: `cubic-bezier(0.25, 1, 0.5, 1)`（无回弹柔性减速）。
2. **显式属性声明（0 `transition: all` · 0 `bounce-easing`）**：
   - 所有组件仅驱动 `transform` / `opacity` / `box-shadow` / `border-color` / `stroke-dashoffset` 等合成友好属性；
   - `useCountUp`（数字动态遥测）、`useStaggerReveal`（序列交错揭示）、[`usePrecisionTilt.js`](../frontend/src/composables/usePrecisionTilt.js)（指针阻尼 3D 微倾与高光角计算）与 [`useDraftingSpotlight.js`](../frontend/src/composables/useDraftingSpotlight.js)（制图聚焦探照灯）均绑定 `(hover: hover) and (pointer: fine)` 能力探测；
   - 在 `design-system.css`、`App.vue`、`useMotion.js`、[`EChartCanvas.vue`](../frontend/src/components/ui/EChartCanvas.vue) 与 [`ArchitecturalGridCanvas.vue`](../frontend/src/components/ui/ArchitecturalGridCanvas.vue) 中全局响应 `@media (prefers-reduced-motion: reduce)`，降级为零时长静态呈现且静止 CPU = 0%。

### 6.2 `v11.0.0` 5 轮 Fancy UI 标志性交互组件

| 场景域 | 代表性组件 | 核心交互与视觉工艺 |
| :--- | :--- | :--- |
| **欢迎门户与 12 图磁吸灯箱** | `WelcomePortalView.vue` / [`ConchSpiralGallery.vue`](../frontend/src/components/welcome/ConchSpiralGallery.vue) | 首屏聚光径向渐变 + 12 腔室三校区实景摄影对数螺线交互 + 全屏磁吸灯箱（键盘左右切换、`Escape` 焦点回收、触控滑动） |
| **四身份动态遥测与 24 刻度圆环** | [`StudentWorkbench.vue`](../frontend/src/components/dashboard/StudentWorkbench.vue) / [`CommitteeWorkbench.vue`](../frontend/src/components/dashboard/CommitteeWorkbench.vue) / [`TeacherWorkbench.vue`](../frontend/src/components/dashboard/TeacherWorkbench.vue) | 24 刻度 SVG 出勤圆环（`stroke-dasharray="1.5 7.925"` + `stroke-dashoffset` 指数过渡）、`useCountUp` 遥测计数与 `useDraftingSpotlight` 聚焦探照灯 |
| **数据可视化与 2.5D 天际线** | [`EChartCanvas.vue`](../frontend/src/components/ui/EChartCanvas.vue) / [`MonthlyCashflowChart.vue`](../frontend/src/components/finance/MonthlyCashflowChart.vue) / [`IsometricActivitySkyline.vue`](../frontend/src/components/chronicle/IsometricActivitySkyline.vue) | 磨砂玻璃悬浮提示舱、ResizeObserver 自适应重绘、2.5D 等距拔地柱阵投影与年度刻度标签防碰撞计算 |
| **高阶电子凭证与阅读反馈** | [`ActivityPassModal.vue`](../frontend/src/components/activities/ActivityPassModal.vue) / [`FinanceVoucherDrawer.vue`](../frontend/src/components/finance/FinanceVoucherDrawer.vue) / [`EditorialDossierCardModal.vue`](../frontend/src/components/chronicle/EditorialDossierCardModal.vue) / `NoticesView.vue` | 3D 微箔防伪通行证与 `VERIFIED` 落印动画、`stampOpenSeq` 驱动电子凭证盖印、3D 倾斜荣誉名片与高分 Canvas 导出、`rAF` 节流分栏阅读进度条 |

### 6.3 Playwright 236 态真机几何防御规范（`scripts/audit_ui_geometry.py`）

经 4 视口（`1024×768` / `1280×720` / `1440×900` / `1920×1080`）× 5 身份（访客 / 普通学生 / 班委 / 专职辅导员 / 学术导师）236 态实机审计沉淀为以下三条长期前端开发防御铁律：

1. **金额输入防跳光标铁律**：涉及人民币小数的输入框（[`StudentFeeApplyWorkspace.vue`](../frontend/src/components/finance/StudentFeeApplyWorkspace.vue)、[`FinanceActionModals.vue`](../frontend/src/components/finance/FinanceActionModals.vue)）严禁使用 `<input type="number">`，统一采用 `type="text" inputmode="decimal"` + `sanitizeAmountRaw()` 实时与粘贴清洗，彻底避免小数点输入时光标瞬移或值丢失。
2. **紧凑角标禁 `scale` 撑宽铁律**：数据网格与紧凑徽章（如 [`CommitteeWorkbench.vue`](../frontend/src/components/dashboard/CommitteeWorkbench.vue) 催办提醒）禁止使用 `transform: scale(...)` 脉冲动画，统一改用纯 `box-shadow` 外环扩散呼吸动画，避免引起边缘裁切或布局抖动。
3. **长文本标签强制收缩铁律**：导师研究方向等长达 40+ 字符的标签容器（如 [`FacultyDirectoryDrawer.vue`](../frontend/src/components/chronicle/FacultyDirectoryDrawer.vue)）必须为父 Flex 容器设置 `min-width: 0`，为标签项设置 `overflow-wrap: anywhere`，确保 `1024px` 抽屉内 0 水平溢出。

---

## 七、严格三角色页面与组件隔离矩阵（Strict 3-Role Separation Matrix）

系统在登录门户隔离（未登录仅挂载 `WelcomePortalView.vue`，绝不预加载受保护视图）、顶栏导航命名与页面内部组件挂载三个层面落实 **学生（`STUDENT`）/ 班委（`COMMITTEE`）/ 教师（`TEACHER`）** 严格权限边界：

| 模块键 (`key`) | 普通学生（`STUDENT`） | 班委（`COMMITTEE`） | 教师（`TEACHER`） | 核心界面隔离与风控保障机制 |
| :--- | :--- | :--- | :--- | :--- |
| **`dashboard`** | **个人工作台**<br/>`StudentWorkbench.vue` + `ClassScheduleCalendarPanel.vue` | **班委工作台**<br/>`CommitteeWorkbench.vue` + `ClassScheduleCalendarPanel.vue` + `StudentAffairsRecordPanel.vue` | **督导总览**<br/>`TeacherWorkbench.vue`（辅导员支持三届瞬切；学业导师自动切换跨三届导学视图）+ `ClassScheduleCalendarPanel.vue` + `StudentAffairsRecordPanel.vue` | 学生端彻底隐藏全班事务总表，仅可查看本人工作台指标、导师信息与个人档案抽屉 |
| **`activities`** | **班级活动**<br/>浏览、抢报/退报、6 位口令签到、`ActivityPassModal.vue`（3D 微箔入场券 + `.ics`） | **活动组织**<br/>`ActivityFormModals.vue` 增删改查、开启口令签到场次、考勤积分一键结算 | **活动考勤**<br/>只读督导各场活动报名与考勤明细（隐藏抢报与管理按钮） | `canManageActivity` 仅对 `COMMITTEE` 为真；`canParticipate` 对 `TEACHER` 为假 |
| **`finance`** | **班费申请**<br/>**专属隔离组件 `StudentFeeApplyWorkspace.vue`**：仅个人待缴班费、在线支付渠道与本人报销申请/记录 | **班费管理**<br/>`TreasuryEquilibriumBar.vue` + `BudgetMatrixPanel.vue`（编预算）+ `FeeRosterPanel.vue`（收缴确认）+ `ClaimAuditPanel.vue`（经办）+ `LedgerStreamPanel.vue` + A4 对账单/CSV | **经费审批**<br/>`TreasuryEquilibriumBar.vue` + `BudgetMatrixPanel.vue`（审批预算）+ `ClaimAuditPanel.vue`（终审核销，触发 `45000` 超预算拦截）+ `FeeRosterPanel.vue`（只读）+ `LedgerStreamPanel.vue` | 学生端在前端与 API SQL 下推双重隔离：不渲染总账结余、预算矩阵、全班名册与他人报销；班委与教师严格遵守 SoD 职责分离 |
| **`notices`** | **班级通知**<br/>分级阅读、`rAF` 阅读进度条与必读签收确认回执 | **通知督办**<br/>发布/编辑/删除通知、穿透未读名单与按宿舍楼栋一键复制催办文案（[`reminderCopy.js`](../frontend/src/utils/reminderCopy.js)） | **通知督导**<br/>发布/管理督办通知、查阅全班签收率与未读学生名单 | `canPublishNotice` 与 `canTrackUnread` 仅向 `COMMITTEE` 与 `TEACHER` 开放 |
| **`leaves`** | **请假申请**<br/>提交病假/事假/竞赛公假、返校打卡销假（仅本人记录） | **请假申请**<br/>提交个人请假与返校销假（仅本人记录，无审批他人权限） | **请假审批**<br/>全班/跨年级请假审核台，支持「仅看我指导的学生」一键过滤与批准/驳回 | 请假审批按钮与批注弹窗严格限定 `TEACHER` 可见可调 |
| **`voting`** | **评优投票**<br/>参选申报、无记名限额投票与投票回执凭证（禁止自投） | **评优投票**<br/>发起/结束评优投票项目、个人参投及得票进度监管（`BallotRaceTrack.vue`） | **评优审查**<br/>独占候选人资格审查（`QUALIFIED`/`REJECTED`）与参投率督导 | 零敏感分数/排名指标泄露；限额与禁止自投由数据库触发器强制护航 |
| **`announcements`** | **公告与总结**<br/>只读浏览班规公约、同学喜讯与活动复盘纪要 | **公告与总结**<br/>发布/编辑/删除班级公告与活动 1:1 复盘总结归档 | **公告与总结**<br/>只读督导班级公告与活动总结归档 | `canPublishAnnouncement` 与 `canManageSummaries` 仅对 `COMMITTEE` 开放，教师只读绝不触发 403 |
| **`chronicle`** | **个人档案**<br/>本人时间轴 + `StudentDossierDrawer.vue`（`allowSwitchStudent=false`）+ 9:14 个人荣誉名片（`EditorialDossierCardModal.vue`）+ A4 官方实践履历证明与二维码核验（`TranscriptVerifyModal.vue`） | **班级年鉴**<br/>四源编年时间轴（`ChronicleTimelineFeed.vue`）+ 2.5D 活跃天际线（`IsometricActivitySkyline.vue`）+ 全班同学档案切换查阅 | **班级档案**<br/>跨三届班级年鉴概览与全班同学档案切换查阅（`allowSwitchStudent=true`） | 普通学生严格锁死个人档案视角，不可翻阅同学私人履历与月度全局指标 |
