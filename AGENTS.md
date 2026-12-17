# Chatbot 项目规范

本文记录当前仓库中可确认的约定、接口契约和工程限制。项目按业务功能组织前后端代码（feature-based）。对于现有行为，以应用入口、配置和实际调用链为准，见 [README.md](README.md)、[前端依赖](frontend/package.json)和[后端入口](backend/app/main.py)。

## 技术栈

| 范围 | 当前约定 |
| --- | --- |
| 前端 | React 19、TypeScript、Vite、React Router、TanStack React Query、Ant Design、Less Modules。使用 npm，仓库提交 `package-lock.json`。 |
| 后端 | Python、FastAPI、Pydantic v2、Uvicorn、SQLAlchemy 2 异步 ORM、MySQL、Redis。应用使用 aiomysql，Alembic 使用同步 PyMySQL 连接执行迁移。 |
| 模型 | `DeepSeekProvider` 使用 OpenAI Python SDK 的异步 Responses API，使用仓库内的 DeepSeek V4 tokenizer 计算上下文预算。 |
| 邮件 | 阿里云邮件推送（DirectMail），由后端发送验证码。 |

依赖声明分别见 [frontend/package.json](frontend/package.json) 和 [backend/requirements.txt](backend/requirements.txt)。README 列出了 Zustand，当前页面使用 React Query 管理服务端数据，使用 React Hooks 管理局部状态，使用 Context 提供全局消息提示。HTTP 请求使用浏览器 `fetch`，Axios 目前只出现在依赖声明中。模型由 `DEEPSEEK_MODEL` 决定，代码默认值为 `deepseek-chat`，README 所列的 DeepSeek V4 Pro 是项目选型记录。仓库尚未声明统一的 Node.js 或 Python 版本。

## 目录结构

```text
frontend/
├── public/                         Vite 静态资源
└── src/
    ├── main.tsx                    React 入口及全局样式加载
    ├── app/                        全局 Provider、路由与 RequireAuth
    ├── features/
    │   ├── auth/                   登录、注册、找回及重置密码页面
    │   ├── chat/                   对话页面、聊天组件、请求与缓存
    │   └── shared/                 跨业务复用的前端代码
    └── styles/                     全局 Less 样式

backend/
├── app/
│   ├── main.py                     FastAPI 入口、路由注册、CORS 与异常处理
│   ├── core/                       配置、通用异常及安全工具
│   ├── db/                         ORM 基类、数据库 Session、Redis 客户端
│   ├── cache/                      Redis 键名构造
│   ├── features/
│   │   ├── auth/                   用户、验证码、会话令牌与鉴权
│   │   ├── chat/                   对话、消息流、取消、摘要与记忆
│   │   ├── file/                   文件相关功能
│   │   │   ├── attachment/         对话附件模型与状态
│   │   │   └── knowledge_base/     知识库文档、分块、上传与处理
│   │   └── shared/                 预留的跨业务模块
│   └── integrations/
│       ├── email/                  邮件客户端及模板
│       └── llm/                    LLM 接口、DeepSeek 适配与 tokenizer
├── migrations/                     Alembic 配置脚本和版本迁移
└── tests/                          后端单元测试
```

## 前端约定

- 按业务复用现有的 `pages/`、`components/`、`api/`、`hooks/`、`types.ts` 和 `utils/`。页面专用组件可以就近放在 `pages/components/`。应用路由集中在 [routers.tsx](frontend/src/app/routers.tsx)，`/chat` 和 `/chat/:conversation_id` 使用 `RequireAuth`。
- TypeScript 开启严格检查。Vite 与 TypeScript 共同配置 `@`、`@auth`、`@chat`、`@shared`，分别指向 `src` 和对应业务目录。局部样式使用 `*.module.less`，模块导出的类名采用 camelCase。全局样式位于 `src/styles/global.less`。见 [vite.config.ts](frontend/vite.config.ts) 和 [tsconfig.app.json](frontend/tsconfig.app.json)。
- 普通 JSON 接口复用 [request.ts](frontend/src/features/shared/utils/request.ts)，失败统一解析为 `ApiError`。流式聊天通过 [chatApi.ts](frontend/src/features/chat/api/chatApi.ts) 单独读取响应流，复用 API 基地址和 HTTP 错误解析。API 字段沿用后端的 snake_case，表单内部可用 camelCase，由 API 模块完成转换。
- 对话列表的 React Query 键为 `["chatHistory"]`，对话详情为 `["chatHistory", conversationId]`。流式消息和发送时的乐观更新都更新对应的详情缓存，历史数据来自后端。见 [useChat.ts](frontend/src/features/chat/hooks/useChat.ts)。

## 后端与数据约定

- 业务模块已有 `router.py`、`service.py`、`repository.py`、`model.py` 和 Pydantic schema 的分工。路由处理 HTTP 与依赖注入，服务组织业务，Repository 负责持久化。修改现有模块沿用各自的命名，认证使用 `schemas.py`，聊天使用 `schema.py`。
- ORM 模型继承 `app.db.base.Base`，请求通过 `Depends(get_db)` 获取 `AsyncSession`，后台摘要使用独立 Session。新增 ORM 模型时，确保 Alembic 可通过 `migrations/env.py` 导入模型并发现其元数据。表结构变更通过 Alembic 版本迁移。见 [session.py](backend/app/db/session.py)、[migrations/env.py](backend/migrations/env.py) 和 [后台摘要入口](backend/app/features/chat/service.py#L388)。
- 通过 `AppException(message: str, code: int)` 表达业务异常。全局异常处理返回包含 `message` 和整数 `code` 的 JSON，`code` 与 HTTP 状态一致。参数校验错误为 422。进入异常处理器的 5xx 错误向客户端返回通用提示。成功响应按各自 schema 定义。见 [main.py](backend/app/main.py#L18)。
- 受保护接口通过 `Authorization: Bearer <token>` 与 `get_current_user` 鉴权。前端把令牌保存到 `localStorage` 的 `token` 键，后端验证数据库中的 SHA-256 摘要与有效期。登录令牌有效期为 7 天，新登录会撤销该用户的旧令牌。密码使用 bcrypt 哈希。具体对话操作还会检查归属。见 [dependence.py](backend/app/features/auth/dependence.py)、[认证 Repository](backend/app/features/auth/repository.py)、[security.py](backend/app/core/security.py) 和 [对话访问校验](backend/app/features/chat/utils.py)。
- Redis 用于验证码和频率限制，键由 `app/cache/key.py` 统一生成，格式为 `business:purpose:resource:identifier`。邮箱验证码分注册、登录和重置密码三个用途，当前有效期 5 分钟，同一用途和邮箱的发送间隔为 60 秒。聊天发送按用户限频，间隔为 5 秒。见 [key.py](backend/app/cache/key.py)、[认证服务](backend/app/features/auth/service.py#L45) 和 [聊天限频](backend/app/features/chat/redis.py)。

## 已注册的 API 与流式协议

| 路径 | 方法及用途 |
| --- | --- |
| `/` | `GET`，返回 `{"status":"ok"}`。 |
| `/auth/session` | `POST` 用户名密码或邮箱验证码登录，`DELETE` 注销。 |
| `/auth/user`、`/auth/verification-code` | `POST` 注册、发送验证码。 |
| `/auth/password-reset/verify`、`/auth/password-reset/complete` | `POST` 验证重置验证码并签发令牌、提交新密码。提交接口当前返回 501。 |
| `/conversation` | `GET` 获取历史对话列表，`POST` 新建对话。 |
| `/conversation/{conversation_id}` | `GET` 查询对话详情，`DELETE` 删除对话。 |
| `/conversation/{conversation_id}/message` | `POST` 发送消息，返回 `text/event-stream`。 |
| `/conversation/{conversation_id}/message/{message_id}/cancellation` | `POST` 停止生成。 |

- 发送消息使用 JSON 字段 `content`，后端限制输入长度为 1–1000 个字符，并拒绝去掉首尾空白后为空的输入。SSE 每条事件以 `data: <JSON>` 开始，以空行结束。JSON 采用 `{type, data}`，`generating` 事件的 `data.content` 是增量文本。
- 消息活动状态为 `created`、`generating`，终态为 `completed`、`failed`、`cancelled`。成功事件携带消息，可附带 token 用量。失败事件携带消息与错误信息。主动停止走独立接口，服务端尝试保存 `cancelled` 状态后结束任务，原响应流可能直接关闭。修改流协议时同步检查后端 schema、事件生成与前端类型和消费逻辑。见 [聊天路由](backend/app/features/chat/router.py)、[后端 schema](backend/app/features/chat/schema.py)、[消息状态](backend/app/features/chat/constant.py)、[聊天服务](backend/app/features/chat/service.py) 和 [前端类型](frontend/src/features/chat/types.ts)。
- 模型输入预算为上下文窗口减去预留输出 token。历史上下文选取 `completed` 消息，预算允许时加入会话摘要和用户有效的长期记忆。见 [context.py](backend/app/features/chat/context.py) 和 [ChatService](backend/app/features/chat/service.py)。

## 本地配置与验证

- 后端读取 [core/config.py](backend/app/core/config.py) 定义的配置。`backend/local.env` 由 Git 忽略，并覆盖同名进程环境变量。主要变量包括 `DATABASE_URL`、`REDIS_HOST`、`REDIS_PORT`、`FRONTEND_ORIGIN`、`DEEPSEEK_API_KEY`、`DEEPSEEK_API_URL`、`DEEPSEEK_MODEL`、`DEEPSEEK_CONTEXT_WINDOW` 和 `DEEPSEEK_MAX_OUTPUT_LEN`。邮件使用 `ALIBABA_CLOUD_ACCESS_KEY_ID`、`ALIBABA_CLOUD_ACCESS_KEY_SECRET`、`ALIYUN_DM_ACCOUNT` 和 `ALIYUN_DM_ENDPOINT`。凭据由本地环境或部署环境提供。
- 本地 Redis 默认为 `localhost:6379`，前端开发端口默认为 `5173`，后端默认允许的来源为 `http://localhost:5173`。前端通过 `VITE_API_BASE_URL` 指定后端地址，本地联调时显式设置，因代码缺省值指向一个固定远程地址。若浏览器访问的来源与默认值不同，同步调整 `FRONTEND_ORIGIN`。
- 先启动 MySQL 与 Redis，再配置 `DATABASE_URL`。本地 MySQL 连接串使用 `mysql+pymysql://<user>:<password>@<host>:<port>/<database>`，应用会转换成 aiomysql URL。数据库可预先创建，或在有建库权限的环境下执行 `python -m app.db.init_db`。该命令只负责建库，建表由 Alembic 完成。见 [init_db.py](backend/app/db/init_db.py)。
- 在 `backend/` 下从已激活的 Python 虚拟环境执行以下命令。

  ```bash
  python -m pip install -r requirements.txt
  python -m alembic upgrade head
  python -m uvicorn app.main:app --reload
  ```

- 在 `frontend/` 下执行以下命令。

  ```bash
  npm ci
  VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev
  ```

- 修改表结构时，从 `backend/` 执行 `python -m alembic revision --autogenerate -m "描述本次修改"`，核对生成的迁移后用 `python -m alembic upgrade head` 应用。
- 前端已有 `npm run typecheck`、`npm run lint` 和 `npm run build`，构建也会执行 TypeScript 检查。后端在 `backend/` 执行 `python -m unittest discover -s tests -v`，现有测试覆盖记忆及摘要的上下文组装。Ruff 已配置 `E`、`F`、`I` 规则，见 [pyproject.toml](backend/pyproject.toml)，前端 ESLint 配置见 [eslint.config.js](frontend/eslint.config.js)。

## 当前实现边界

- 密码重置已接通验证码校验与重置令牌签发，写入新密码的服务仍是占位，完成接口返回 501。聊天侧栏的退出按钮目前只跳转登录页，注销 API 和 Hook 已存在。删除对话已有后端路由，当前聊天页面没有删除入口。见 [认证路由](backend/app/features/auth/router.py)、[认证服务](backend/app/features/auth/service.py) 和 [聊天侧栏](frontend/src/features/chat/pages/components/side-bar/index.tsx)。
- 对话摘要已接入生成完成后的后台任务，生成时会读取已有长期记忆。自动提取和写入长期记忆的入口尚未接入正常聊天流程。见 [聊天服务](backend/app/features/chat/service.py)。
- 知识库已有文档和分块表及迁移，已接入上传、解析、embedding 和检索。FastAPI 注册了 `/rag` 路由。LangChain、LangGraph、Agent 工具链、地图和天气属于 README 规划。见 [知识库服务](backend/app/features/file/knowledge_base/service.py)、[后端入口](backend/app/main.py) 和 [README.md](README.md)。
- 聊天生成任务保存在进程内注册表，当前停止流程依赖请求命中持有任务的同一进程，按单 worker 验证。断流恢复、重复停止、异常终态与模型客户端超时等已知问题见 [README 缺陷记录](README.md#缺陷)。


# Agent 执行规范

在本仓库中进行修改前：

- 阅读 `.ai/README.md`。
- 优先复用项目现有模式，不轻易引入新架构。
- 未经明确要求，不得回退或覆盖用户已有修改。
- 未经明确要求，不得创建提交。
- 执行与变更风险相匹配的验证，并说明未执行的检查及原因。
- 代码、测试、脚本、构建配置或资源改动必须先提交方案并取得用户明确确认；纯文档整理除外。

## 执行要求

- 进度更新、审查、调查和最终回复均遵循 `.ai/README.md` 的结论先行原则。
- 开始实现或审查前，说明所选工作流、专题规则和任务边界。
- 收到“修复、修改、实现”等请求时，先进行只读分析，说明根因或目标、拟改文件、实现路径、验证和风险；
  未获用户明确确认方案前不得编辑代码。用户明确要求“直接实施”或确认既有方案，视为已确认。
- 编辑前以及最终回复前都要运行 `git status --short`。
- 用户要求准备或创建提交时，先审查前序提交；发现阻塞问题时暂停创建新提交。
- 保留与当前任务无关的工作区修改，并在最终回复中单独说明。
- 用户询问数据流时，按照发生事件的顺序描述接口请求，数据变化，页面渲染时机。
