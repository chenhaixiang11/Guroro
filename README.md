# Guroro · 有记忆的虚拟伙伴

一个会记住你的偏好、能切换教学工具与说话风格的虚拟伙伴聊天应用。注册登录后，前端采用豆包式双栏布局：左侧选角色 / 翻历史会话，右侧直接聊天。

## 功能

- **账号体系**：用户名 + 密码注册登录，PBKDF2 加盐哈希存储，登录签发 7 天有效的 HMAC token；除健康检查与认证接口外均需登录。注册时可选择注册为管理员账号。修改密码后其他设备上的旧 token 立即失效。
- **用户资料**：首页右上角用户入口打开弹窗，可修改昵称、修改密码（需原密码），并显示管理员 / 普通用户身份。
- **四个内置角色**：咕嘎（活泼）、doro（温柔）、菲比（高冷）、大肥鱼（幽默），人设来自 `backend/app/characters/*.json`，默认头像来自 `frontend/public/characters/<code>.jpg`；管理员可编辑内置角色并全局生效，内置角色不可删除。
- **自定义角色**：`/characters` 支持新增、编辑、删除本人创建的角色，可设置人设、设定全文、口头禅、开场白、默认风格、挂载工具、尾音，并上传头像；内置四角色对普通用户只读，自定义角色仅本人可见，有会话或记忆时受删除保护。
- **角色深度设定**：每个角色有一个「设定全文」文本框（≤2000 字），可写一生经历与故事、人格、三观、与用户的关系等，生成回复时按层拼装进系统提示。
- **动态开场白**：新建对话发送第一条消息时，结合人设、设定全文、当前风格、时段与最近记忆实时生成，不再是固定模板。
- **四类工具**：教数学、教语文、教 AI 大模型、情感陪伴；数学与语文命中具体知识点时走确定性工具，保证步骤和结果可靠；未命中时不再返回固定提示，交给豆包按角色口吻正常回答。
- **四种风格**：高冷、温柔、幽默、活泼，只影响措辞与长度，不改变事实与工具结果。
- **偏好记忆**：按用户 + 角色隔离；从聊天中提取显式偏好（如“我最喜欢喝奶茶”），同一用户同一角色同 key 覆盖更新；新会话开场白会自然引用。
- **自由记忆**：可在 `/memories` 手动新增“我是谁”“最近发生的事”“对我的要求”等任意标题的记忆，正文最长 200 字，聊天时会作为背景信息注入。
- **AI 推测记忆**：默认每 5 条用户发言批量推测一次（按角色跨会话累计），单次最多 2 条、单条默认 60 字，标记为“对话推测 · 60%”；可在新增记忆弹窗调整开关、间隔、条数与长度；不会覆盖你明确告知的内容，也不会覆盖行为规则。
- **记忆规则**：记忆分「资料 / 偏好」与「行为规则」两类；规则（如“始终用英语回答”“专注情感陪伴”）始终注入并优先于普通记忆，不参与最近 5 条淘汰。规则要求英语回答时跳过风格加工与尾音。
- **记忆增删改查**：`/memories` 按角色切换，手动新增、编辑、删除或清空自己的记忆，不同用户互不可见。
- **多会话**：同一角色可有多条会话；「＋ 新对话」先显示本地开场白，发送第一条消息才写库；历史用首条消息前 20 字作标题；点角色打开其最近一条会话。
- **防复读**：风格层不再自动追加固定句，助手历史进入上下文前会剥掉旧版固定句和尾音，并限制生成参数、折叠连续重复句，避免“说得我都兴奋起来啦！”这类复读。
- **最近聊天**：左侧历史会话可恢复、可重命名、可删除；删除当前会话会自动切到下一条或新草稿。
- **尾音配置**：每个角色有句尾尾音（如 doro 的「doro」），可在聊天页右上角弹窗修改、关闭或恢复默认，持久化到数据库。
- **响应式**：桌面为左右分栏，移动端左侧栏收为顶部横向角色条。

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Next.js 16（App Router）、React 19、TypeScript、Tailwind CSS 4 |
| 后端 | Python FastAPI、SQLite、httpx、python-dotenv |
| 鉴权 | hashlib PBKDF2 密码哈希 + HMAC-SHA256 自签 token（无额外依赖） |
| 模型 | 豆包 Seed 2.2 Turbo（火山方舟，OpenAI 兼容接口，可通过环境变量替换） |

前端浏览器只请求同源 `/api/*`，由 Next.js Route Handlers 转发到后端，后端地址不会暴露给浏览器；登录后的请求携带 `Authorization: Bearer <token>`，由转发层原样透传。

## 目录结构

```
Guroro/
├─ backend/
│  ├─ app/
│  │  ├─ api/                   # routes.py 业务接口、auth.py 认证接口
│  │  ├─ characters/*.json      # 角色人设卡
│  │  ├─ core/                  # 配置、风格、Provider、security（密码与 token）
│  │  ├─ models/database.py     # 建表、迁移、种子数据
│  │  └─ services/              # 会话、聊天、记忆、AI 推测、工具、角色、头像
│  ├─ scripts/migrate_add_user.py  # 老库补 user_id（一次性）
│  ├─ data/companion.db         # SQLite（运行时生成）
│  ├─ data/avatars/             # 自定义角色头像（运行时生成）
│  └─ .env.example
├─ frontend/
│  ├─ app/
│  │  ├─ login/page.tsx         # 登录
│  │  ├─ register/page.tsx      # 注册
│  │  ├─ page.tsx               # 双栏聊天主界面
│  │  ├─ characters/page.tsx    # 角色管理（自定义角色 + 管理员编辑内置）
│  │  ├─ memories/page.tsx      # 按角色记忆增删改查
│  │  ├─ chat/page.tsx          # 旧入口，自动跳转
│  │  └─ api/                   # Route Handlers 转发层（含 auth）
│  ├─ public/characters/         # 内置四角色默认头像
│  ├─ public/guroro.png          # 页面 logo（与桌面图标同源）
│  ├─ lib/auth.ts               # token 读写与 authFetch
│  └─ .env                      # BACKEND_BASE_URL
├─ spec.md                      # 需求与设计
├─ api.md                       # 接口契约
├─ guroro.ico                   # 桌面快捷方式图标
└─ start.bat                    # Windows 一键启动
```

## 快速开始

环境：Python 3.11+、Node.js 20+。

### 1. 启动后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

编辑 `backend/.env`，填入火山方舟 API Key 与 token 密钥：

```ini
LLM_API_KEY=你的密钥
LLM_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
LLM_MODEL=doubao-seed-2-2-turbo-261215
LLM_THINKING=disabled
DATABASE_PATH=data/companion.db
SECRET_KEY=请替换为随机长字符串
```

`SECRET_KEY` 必填，缺失时后端启动会直接报错。

豆包模型需先在火山方舟控制台「开通管理」中启用，未开通时云端调用会失败（应用自动回退本地规则回复）。本项目使用并已适配 `doubao-seed-2-2-turbo-261215`（Seed 2.2 Turbo，效果与成本均衡）；更省钱可换 `doubao-seed-2-0-lite-260428`。`LLM_THINKING=disabled` 关闭深度思考，降低聊天延迟。

启动：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. 启动前端

```powershell
cd frontend
npm install
npm run dev
```

默认 `frontend/.env` 已配置 `BACKEND_BASE_URL=http://127.0.0.1:8000`。访问 http://localhost:3000。

### 3. 一键启动（Windows）

双击项目根目录 `start.bat`，会依次启动后端、前端并打开浏览器。桌面快捷方式「Guroro 虚拟伙伴」的图标取自项目根目录 `guroro.ico`。

## 使用流程

1. 打开首页会跳转 `/login`，没有账号先去 `/register` 注册（可勾选“注册为管理员账号”）。
2. 登录后进入聊天，自动打开当前角色的最近一条会话；没有历史则显示新对话草稿。
3. 在左侧切换角色或点击“最近聊天”恢复历史会话；鼠标移到会话上点「✎」可修改会话名称（1–30 字，Enter 保存、Esc 取消）。
4. 在工具 / 风格标签中切换，立即作用于后续回复。
5. 发送消息；命中数学或语文工具时返回确定性讲解。
6. 告诉伙伴偏好（如“我最喜欢蓝色”），右上角出现“已记住”提示。
7. 打开 `/characters` 新建或编辑本人自定义角色（可上传头像、填写设定全文；管理员可编辑内置角色）；打开 `/memories` 按角色新增、修改或删除记忆，可切换“资料 / 规则”类型。
8. 右上角“尾音”可修改句尾口癖、关闭或恢复默认；右上角昵称可打开用户弹窗改昵称、改密码，或退出登录。

## 接口一览

完整请求 / 响应 / 错误码见 [api.md](./api.md)。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/api/auth/register` | 注册（用户名 3–20、密码 6–32，可选管理员） |
| POST | `/api/auth/login` | 登录，返回 token 与用户信息 |
| GET | `/api/auth/me` | 当前用户（需 Bearer token） |
| PATCH | `/api/auth/me` | 修改本人昵称 / 密码（改密需原密码） |
| GET | `/api/characters` | 可见角色（内置 + 本人自定义，含设定全文与会话/记忆数） |
| POST | `/api/characters` | 新增本人自定义角色 |
| PATCH | `/api/characters/{id}` | 编辑角色 / 尾音；管理员可编辑内置角色 |
| DELETE | `/api/characters/{id}` | 删除本人自定义角色（有会话或记忆时 409；内置 404） |
| GET | `/api/characters/{id}/avatar` | 角色头像文件 |
| GET | `/api/tools` | 工具与风格枚举 |
| POST | `/api/sessions` | 新建会话并生成开场白（首条消息发送时调用） |
| GET | `/api/sessions` | 本人历史会话列表（只含已发过用户消息的会话，含标题） |
| GET | `/api/sessions/{id}/messages` | 本人会话的消息 |
| PATCH | `/api/sessions/{id}` | 切换工具 / 风格，或修改会话名称 |
| DELETE | `/api/sessions/{id}` | 删除本人会话 |
| POST | `/api/chat` | 发送消息 |
| GET | `/api/memories` | 本人记忆列表，可按 `character_id`、`kind` 过滤 |
| POST | `/api/memories` | 新增本人记忆（资料 / 规则） |
| PATCH | `/api/memories/{id}` | 修改本人记忆（含类型） |
| DELETE | `/api/memories/{id}` | 删除本人单条记忆 |
| GET | `/api/memories/settings` | 读取当前角色的 AI 推测配置与待触发条数 |
| PATCH | `/api/memories/settings` | 修改推测开关、间隔、条数与长度 |
| DELETE | `/api/memories` | 清空本人记忆（可按角色） |

## 数据说明

- 数据库：`backend/data/companion.db`，首次启动自动建表、迁移并写入四个内置角色；自定义角色与内置角色同表，靠 `user_id` 区分。
- 七张表与关系：

| 表 | 关系 |
|---|---|
| `users` | 1—N `sessions`，1—N `memories`，1—N `characters`（自定义角色）；`is_admin` 为 1 表示管理员，`token_version` 用于改密后使旧 token 失效 |
| `characters` | `user_id` 为空是内置全局角色；非空归属创建者；`profile` 为设定全文；1—N `sessions`，1—N `memories`，1—N `memory_settings` |
| `sessions` | 属于一个用户与一个角色；`title` 默认“和 X 的聊天”，首条用户消息写入后改为该消息前 20 字，用户可重命名且不再被自动覆盖；1—N `messages`，1—N `tool_calls`；删除会话级联清理 |
| `messages` | 属于一个会话，`role` 区分用户与助手，`tool_code` 标记助手用了哪个工具 |
| `memories` | 按用户 + 角色隔离，`kind` 区分资料/偏好与行为规则，`UNIQUE(user_id, character_id, key)` |
| `memory_settings` | 按用户 + 角色保存 AI 推测开关、间隔、条数、长度与推测游标 |
| `tool_calls` | 工具调用留痕，属于一个会话，随会话级联删除 |

- 索引：会话按用户/角色/更新时间、记忆按用户、消息与工具调用按会话建立索引，详见 [spec.md](spec.md) 第 4 节。
- 鉴权：`users.password_hash` 只存 `salt$hash`，不存明文；token 密钥读环境变量 `SECRET_KEY`。
- 重置数据：停止后端后删除该文件，重启会自动重建（账号与角色都需要重新创建）。
- 记忆只由记忆引擎读写，按用户 + 角色隔离，同一用户同一角色同 key 覆盖更新并保留创建时间。

## 常见问题

- **后端启动报 `SECRET_KEY 未配置`**：在 `backend/.env` 增加 `SECRET_KEY=<随机长字符串>` 后重启。
- **接口返回 401**：token 缺失或过期，重新登录；未登录访问页面会自动跳转 `/login`。
- **页面提示无法连接后端**：确认 8000 端口已启动，且 `frontend/.env` 的 `BACKEND_BASE_URL` 正确。
- **开场白是默认短句**：通常是 `LLM_API_KEY` 未配置或请求超时，系统会自动回退到人设卡兜底开场白。
- **端口被占用**：用 `Get-NetTCPConnection -LocalPort 3000,8000` 查看并结束占用进程。
- **会话太多**：在左侧“最近聊天”逐条删除，或清空 `companion.db` 重置。
