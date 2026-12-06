# 率土之滨 敌情情报库 · 设计文档

日期：2026-12-06
状态：设计定稿，待评审

> **核心约束（最高优先级）：代码架构规范见第 11 节。面向对象、接口隔离、单一职责、禁上帝类/面条代码、改前先出计划书+接口设计，全流程强制执行。**

## 1. 目标

为《率土之滨》单个玩家（运营者）构建一套自动化敌情采集与查询系统：

- 脚本自动翻同盟战报、截图、OCR 抽取战报字段；
- 数据入库形成敌情情报库；
- 盟友（凭每日动态口令登录）可按**敌方玩家名字**查询其**最新队伍与兵种**，从而在出征过程中判断兵种并蹲克制。

核心使用场景：出征时按敌方名字查到他近期阵容与兵种 → 按克制关系挑选克制队伍。

非目标：不做内存修改、不改数值、不追求秒级实时，数据以上一天/最近观测为主。

## 2. 总体架构

```
[MuMu 模拟器 1280×720] ←ADB 截图/点击— [采集客户端 (Windows/Python)]
                                                │ 模板裁剪 → PaddleOCR / 兵种图标模板匹配 → 词典模糊纠正 → 置信度分层
                                                │ 低置信度 → 本地集中校对页（超时自动放行并标记）
                                                │ 本地暂存整批 → 批量上传（HTTPS + 上传密钥 + HMAC）
                                                ▼
                                        [VPS: Go 服务 + SQLite]
                                                │ 比对去重 → 更新最新队伍 → 刷新 last_seen
                                                ▼
                                        [Web 前端：动态码登录 / 名字检索 / 敌情详情 / 管理]
```

- 采集端只在你自己的电脑运行，负责看屏、点击、OCR、本地校对与批量上传。
- 服务端只保存结构化数据（不保存截图，除非后续追加）。
- 每个战报面板视为一个"板块"，各有独立导航与字段模板、命名规则，互不干扰。
- 采集为**批量**模式：先整批采集、集中校对，再一次性上传。

参考资料作用：本设计中的具体面板区域、字段命名以实际游戏界面为准，实现时以样例截图校准。

## 3. 采集客户端（Windows / Python）

### 3.1 运行环境
- Windows，Python venv；依赖 ADB、PaddleOCR（离线中文模型）、OpenCV。
- 目标模拟器：MuMu，分辨率 1280×720；坐标全部归一化，与分辨率解耦。
- 配置项：ADB 设备地址、上传地址、上传密钥（HMAC 密钥）、各板块模板 JSON 路径。

### 3.2 运行流程
1. 启动时 `GET /api/knowledge?version=` 增量同步词典（带版本号，命中缓存跳过全量）。
2. ADB 健康检查；打开对应战报板块；按需设置筛选。
3. 循环：截图 → 定位战报卡片 → 逐卡片处理 → 滑动 → 到底检测。
4. 卡片处理：按模板裁字段区域；文字区 PaddleOCR，兵种图标区模板匹配，文本经词典模糊纠正并修正到合理候选。
5. 组装记录并计算整条置信度；低置信度入本地校对队列。
6. 本地按内容哈希去重后暂存整批（本地 SQLite/JSONL）。
7. 集中进入本地校对页（Flask 本地小网页：显示裁图 + 可编辑文本），人工过一遍；超时自动放行并标记"低置信度"。
8. "批量上传"带批次号整体推送；失败保留本地可重传。

### 3.3 反检测与稳健性
- 随机延迟、点击坐标抖动、滑动距离与节奏抖动。
- 断线指数退避重试；单次条数上限；到底检测避免空转。
- 上传失败不丢批，可重传（服务端幂等）。

## 4. 服务端与数据（Go + SQLite）

### 4.1 认证
- 采集端：`X-Upload-Key` 头 + HMAC 请求签名。
- 盟友浏览器：`POST /api/login {动态码}` 成功后下发签名会话 Cookie（HttpOnly、Secure）。
- 管理员：独立管理员密码（环境变量）。

### 4.2 数据表
- `players(id, name, alliance, coord, last_seen, current_team_id, created_at)`
- `teams(id, player_id, generals_json, skills_json, troop_types, result, casualties, observed_at, confidence, batch_id)`
- `knowledge_generals(id, name, alias, troop_type, icon_hash, version, created_at)`、`knowledge_skills(id, name, alias, version, created_at)`
- `daily_codes(date, code)`、`sessions`、`upload_keys`、`batches(id, uploaded_at, count)`

### 4.3 入库与去重（`POST /api/batch`）
- 以 `batch_id` 幂等，重传安全。
- 时区统一为 `Asia/Shanghai`，"当日"按服务器该时区日期界定。
- 玩家身份键为"名字 + 同盟"（同名不同盟视为不同玩家）。
- 逐条按身份键归并玩家；对队伍签名（阵容 + 兵种 + 战法）与当日已有比对：
  - 同签名：仅刷新 `observed_at` 与 `players.last_seen`，不新增行。
  - 新阵容：插入新 `teams` 行，并更新 `players.current_team_id` 指向最新。
- 字段校验，坏数据拒收并在响应中记录原因。

### 4.4 查询接口
- `GET /api/players?q=`：按名字（模糊）搜索。
- `GET /api/players/{id}`：最新队伍、兵种、`last_seen`、历史时间线、胜负统计。
- `GET /api/knowledge?version=`：增量词典。

### 4.5 知识库
- 后台可增删改武将/战法/别名/兵种/兵种图标哈希。
- 提供 wiki 抓取脚本离线批量导入种子数据。
- 客户端校对时的修正自动沉淀为新词条。
- 带版本号，供客户端增量同步。

## 5. 前端与访问控制

- 页面：登录页；首页（名字搜索 → 结果列表：最新队伍、兵种图标、`last_seen`、胜负）；玩家详情（最新阵容置顶 + 兵种图标 + 克制提示、历史时间线、统计）；管理页（仅管理员：当日动态码及重置、知识库增删改、上传密钥、批次查看）。
- 移动端自适应；首页轮询刷新 `last_seen`。
- 动态码：每日 0 点自动生成、可手动重置，展示于管理页，由运营者私发盟友。
- 登录限流防爆破；会话使用签名 Cookie。
- 克制提示固定映射：骑克步、步克弓、弓克骑。
- 反向代理在 Cloudflare（橙色云），后端经 `CF-Connecting-IP` 取真实 IP。

## 6. 异常处理

- 客户端：模拟器掉线/ADB 断→暂停+退避；OCR 低置信度→校对或超时放行标记；上传失败→保留本地重传。
- 服务端：批次幂等；字段校验；坏数据拒收记录。

## 7. 测试

- 每个板块保存脱敏样例截图作为解析夹具。
- 单测覆盖：模板解析、词典模糊匹配、兵种图标匹配、去重/upsert 语义、鉴权、限流。
- 模拟器上的手动 E2E 跑通一整批。

## 8. 部署

- 服务端：单 Go 二进制 + SQLite 文件，systemd 托管；Cloudflare 源站证书（Full Strict）；每日备份 DB。
- 客户端：Windows Python venv，每日手动跑一批。

## 9. 风险与限制

- 面板 UI 改版需更新模板。
- 网易检测：ADB 系统输入 + 随机化，风险较低。
- OCR 误识：置信度闸门 + 人工校对兜底。
- 数据仅来自运营者自己账号可访问的同盟战报。

## 10. 实施分期（建议）

> 每阶段编码前，先输出该阶段的**计划书**与**接口设计**，评审通过后再改代码。

- 第一阶段：服务端（含鉴权、数据表、去重入库、查询接口）+ 前端 + 手动上传跑通。
- 第二阶段：采集客户端（ADB 导航、模板 OCR、图标匹配、本地校对、批量上传）。
- 第三阶段：知识库 wiki 抓取与全流程联调、反检测打磨。

## 11. 核心约束 · 代码架构规范

强制要求（全流程、不可协商）：

- 面向对象、单一职责、接口隔离；依赖通过接口注入，不直接耦合实现。
- 严禁上帝类和面条代码；一个类/结构体只做一件事，过大即拆分。
- 模块通过窄接口通信，可替换、可单测；实现体不泄露内部细节。
- 任何修改前，先给出**计划书 + 接口设计**，评审后再动手。
- 语言惯用法：
  - Python：`typing.Protocol` / `abc` 定义接口，`dataclass` 承载数据，构造注入依赖。
  - Go：每个关注点独立 package，接口在其使用方就近定义且方法精简，`httpapi` 层仅做薄适配。

### 模块边界原则
- 每个模块只承担一个职责，对外只暴露必需方法。
- 采集流程、解析、OCR、图标匹配、存储、上传互相解耦。
- 服务端的鉴权、入库去重、查询、知识库、存储各自独立。

## 12. 模块接口设计（草案）

> 以下为接口契约草案，最终以各阶段计划书为准；实现可替换（如 OCR、图标匹配器、存储后端）。

### 客户端
- `CaptureSource`：`screenshot() -> Frame`、`tap(x, y)`、`swipe(x1, y1, x2, y2, ms)`
- `Navigator`：`open_board(board)`、`next()`、`at_end() -> bool`
- `TemplateParser`：`parse(frame, template) -> RawRecord`（每板块一实现）
- `OcrEngine`：`recognize(image) -> TextResult`
- `IconMatcher`：`match(image, candidates) -> MatchResult`
- `DictionaryRepository`：`sync(version) -> Knowledge`、`correct(text) -> str`
- `ConfidenceScorer`：`score(record) -> float`
- `ReviewQueue`：`enqueue(record)`、`drain(reviewer)`
- `LocalStore`：`save_batch(records)`、`mark_uploaded(batch_id)`
- `Uploader`：`upload(batch, signer)`
- `Collector`：编排以上组件的流水线（只调度，不含具体逻辑）。

### 服务端
- `SessionService`：`login(code) -> Session`、`verify(cookie) -> bool`
- `UploadKeyService`：`verify(key, hmac) -> bool`
- `DailyCodeService`：`current() -> code`、`rotate()`
- `PlayerResolver`：`resolve(name, alliance) -> Player`
- `DedupService`：`signature(team) -> hash`、`is_duplicate(player, hash, date) -> bool`
- `BatchIngester`：`ingest(batch) -> IngestResult`（幂等）
- `PlayerQueryService`：`search(q)`、`detail(id)`
- `KnowledgeService`：`get_since(version)`、`upsert(entry)`
- 各实体 `Repository` 接口（players/teams/knowledge/sessions/keys/batches）。
