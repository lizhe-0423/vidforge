# vidforge 架构设计规范

## 1. 工程结构

```text
vidforge/
├── docker-compose.yml            # PostgreSQL 17 (pgvector) + Redis 7
├── apps/
│   ├── api/                      # Python 3.12 + FastAPI + LangGraph + SQLAlchemy + ARQ
│   │   └── src/vidforge/
│   │       ├── core/             # 配置、数据库、Redis、存储管理
│   │       ├── domain/           # 强类型领域模型与 Storyboard Schema (Pydantic v2)
│   │       ├── db/               # PostgreSQL ORM 表与异步仓储
│   │       ├── templates/        # 工厂 + 注册表：多幕动态时长母版横向扩展（15s–300s）
│   │       ├── strategies/       # 策略模式 + 注册表：不同镜头创作手法横向扩展
│   │       ├── providers/        # 工厂 + 注册表：关键帧生图引擎（ImageProvider）+ 视频生成引擎（VideoProvider）
│   │       ├── decorators/       # 装饰器模式：成本计量、重试、VLM 质检、后期渲染增强
│   │       ├── workflows/        # 可插拔执行引擎（AsyncConcurrentEngine / 预留 Temporal 接入接口）与编排图
│   │       ├── composer/         # FFmpeg 视频合成、尾帧提取、字幕与交互壳叠加、矩阵去重裂变
│   │       ├── facade/           # 门面模式：VideoForgeFacade 统一业务入口
│   │       ├── workers/          # ARQ 异步任务 Worker
│   │       └── api/              # 前台 /api/v1、后台 /api/admin/v1、开放 /api/open/v1
│   ├── web/                      # 前台创作网站 (React 19 + Vite + TypeScript + Tailwind v4)
│   └── admin/                    # 后台管理网站 (React 19 + Vite + TypeScript + Tailwind v4)
└── data/storage/                 # 本地素材、分镜首帧、镜头片段与成片存储（后续可无缝切换 S3/R2）
```

## 2. 核心生产管线（大厂先图后视频 + 并发扇出）

1. **自由时长多幕规划**：支持 `15s–300s`（最长 5 分钟）动态时长目标，按起承转合分幕拆解为 4–60 个原子分镜，并支持随时新增、删除、改词与重排。
2. **先图后视频（Keyframe-First）**：先通过独立可插拔的 `ImageProvider`（`local_image` / `nano_banana`）低成本生成并人工定稿每一镜首帧画板，再将锁定首帧送入图生视频模型。
3. **尾帧无缝承接（Last-Frame Chaining）**：需要连贯运镜的镜头可勾选承接上一镜尾帧，执行引擎自动用 FFmpeg 提取上一镜真实尾帧作为下一镜首帧输入。
4. **非阻塞并发扇出与可插拔执行层（`ExecutionEngine`）**：
   - 当前默认采用 `AsyncConcurrentEngine`（`asyncio.Semaphore` 并发扇出 + 依赖链顺序解析 + 逐镜 PostgreSQL 断点持久化 + SSE 实时进度推送），零额外中间件运维负担。
   - 当后续进入百条级无人值守批量生产时，仅需新增 `TemporalExecutionEngine` 实现 `ExecutionEngine` 抽象基类，业务层与前台零改动即可无缝升级。

## 3. 横向扩展设计模式

1. **门面模式 (`VideoForgeFacade`)**
   - 对外（Web 工作台、外部矩阵 REST API）统一收敛核心用例：四维爆款拆解、动态分镜规划、首帧画板生成与单镜重绘、并发镜头生成与单镜重抽、合成成片与矩阵导出。
2. **工厂与注册表 (`TemplateRegistry` / `StrategyRegistry` / `ImageProviderRegistry` / `ProviderRegistry`)**
   - 新增母版：在 `templates/` 下新增继承 `VideoTemplate` 的类并加 `@TemplateRegistry.register`。
   - 新增创作手法：在 `strategies/` 下新增继承 `CreationStrategy` 的类并加 `@StrategyRegistry.register`。
   - 新增生图模型：在 `providers/` 下新增继承 `ImageProvider` 的类并加 `@ImageProviderRegistry.register`。
   - 新增视频模型：在 `providers/` 下新增继承 `VideoProvider` 的类并加 `@ProviderRegistry.register`。
3. **装饰器链 (`decorators/`)**
   - 模型调用链：`CostTrackingDecorator` -> `RetryDecorator` -> `VlmQaDecorator` -> 具体 `VideoProvider`。
   - 合成后处理链：`BaseConcatComposer` -> `HudShellDecorator` -> `SubtitleOverlayDecorator` -> `AudioNormalizeDecorator` -> `MatrixVariantDecorator`。

## 4. UI 文案规范

- 界面所有标签、标题、按钮与表头保持克制简洁，不使用括号解释性说明，不使用斜杠拼接词。
