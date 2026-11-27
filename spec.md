# 有记忆的虚拟伙伴 · 需求规格说明（spec.md）

> 课程设计 D3｜前端 Next.js（Node）+ 后端 FastAPI（Python）+ SQLite
> 本文档为需求定稿，后续 api.md、角色 JSON 与代码均以本文档为准；接口若变更，先改文档再改代码。

## 1 项目背景与目标用户

一款以“情感陪伴”为核心的虚拟伙伴聊天应用。用户选择角色后即可聊天，角色会记住用户的偏好，并在新会话中主动引用；角色可挂载四类工具（教数学、教语文、教 AI 大模型、情感陪伴），并支持四种情感风格切换。

- 目标用户：喜欢网络萌宠、二游角色与陪伴类应用的年轻用户。
- 使用场景：放松闲聊、情绪倾诉、学习求助（数学/语文/AI 概念）。
- 本期形态：本地运行的单用户应用，无账号体系，数据存本地 SQLite。

## 2 功能范围

### 2.1 本期做

1. 四个角色聊天，角色口吻可区分。
2. 偏好记忆：自动提取、同 key 覆盖、新会话注入、查看/删除/清空。
3. 四类工具引擎：`math_tutor`、`chinese_tutor`、`llm_tutor`、`companion`。
4. 角色可挂载一个或多个工具，会话内可切换当前工具。
5. 四种情感风格（高冷、温柔、幽默、活泼），会话内可切换。
6. 会话管理与多轮上下文。
7. 接入智谱 GLM-4-Flash（OpenAI 兼容接口、官方长期免费）作为云端 Provider，调用失败时回退规则 Provider。
8. 主流程可完整跑通：选角色 → 选工具与风格 → 聊天 → 记住偏好 → 新会话续聊。
9. 尾音功能：每个角色有句尾尾音，可在聊天页右上角弹窗修改内容、关闭或恢复默认；关闭后助手回复不再追加。

### 2.2 本期不做

- 多用户账号与登录体系。
- 语音对话、语音合成。
- 角色头像生成、角色形象绘制。
- 除 GLM-4-Flash 外不接入其他真实大模型；不做图片、语音等多模态输入。

### 2.3 功能清单 F1—F7

| 编号 | 功能 | 输入 | 处理 | 输出 |
|---|---|---|---|---|
| F1 | 角色展示与选择 | 无 | 读取四个角色种子数据 | 角色卡片：人设、口头禅、默认风格、已挂载工具 |
| F2 | 会话管理 | `character_id`、可选 `tool_code`、`emotion_style` | 校验取值 → 建会话 → 生成开场白（含记忆引用） | `session_id`、开场白、当前工具与风格 |
| F3 | 聊天对话 | `session_id`、`message` | 校验 → 记忆提取 → 工具路由 → Provider 生成 → 套风格 → 落库 | `reply`、`tool_code`、`memory_updated` |
| F4 | 记忆提取与注入 | 对话文本 | 按固定 key 表与句式提取，同 key 覆盖 | 新增/更新的记忆；回复上下文注入最近 5 条 |
| F5 | 记忆查看/删除/清空 | 记忆 id 或空 | 列表、单条删除、全部清空 | 记忆列表 / 204 |
| F6 | 四类工具引擎与路由 | 消息、挂载工具、当前工具 | 关键词路由 → 对应引擎生成结果 | 工具结果、`tool_calls` 留痕 |
| F7 | 四种风格与切换 | `tool_code` / `emotion_style` | 校验 → 更新会话 → 后续输出统一套风格 | 更新后的会话信息 |

## 3 四个角色设定

挂载规则：`characters.tools` 声明该角色可用的工具集合；会话当前工具必须属于该集合，风格可在四种中任选。

| 角色 | code | 性格与口吻 | 口头禅 | 默认风格 | 挂载工具 |
|---|---|---|---|---|---|
| 咕嘎 | `guga` | 活泼软萌的小女孩，话多，爱用拟声词和感叹号 | 「咕嘎咕嘎！」 | `lively` 活泼 | `companion`、`chinese_tutor` |
| doro | `doro` | 温柔耐心的小女孩，语速慢，会安慰和追问 | 「doro」 | `gentle` 温柔 | `companion`、`math_tutor` |
| 菲比 | `phoebe` | 高冷简洁的小女孩，惜字如金，不主动寒暄 | 「……说重点。」 | `cold` 高冷 | `companion`、`chinese_tutor`、`math_tutor`、`llm_tutor` |
| 大肥鱼 | `bigfish` | 幽默爱玩梗的小女孩，常拿“鱼”和 AI 自嘲 | 「本鱼掐指一算」 | `humorous` 幽默 | `companion`、`llm_tutor` |

挂载用途：

- 咕嘎：陪聊为主，问语文题走 `chinese_tutor`。
- doro：陪聊为主，数学题走 `math_tutor`。
- 菲比：四类工具全挂，用来验证多工具路由。
- 大肥鱼：陪聊与 AI 大模型概念讲解。

分配理由：咕嘎软萌话多，适合讲语文；doro 温柔耐心，适合数学分步讲解；菲比高冷又多工具，形成反差记忆点；大肥鱼本来就是 AI 梗角色，讲大模型最贴人设。重点仍在情感陪伴，四类工具是它的延伸能力。

每条助手回复末尾会追加角色的「尾音」。尾音存于 `characters.reply_suffix`，由 `suffix_enabled` 控制开关，可在聊天页右上角弹窗修改或恢复默认；人设卡提供初始值：咕嘎「咕咕嘎嘎」、doro「doro」、菲比「非比揪比」、大肥鱼「哦鲸鲸」。

默认开场白（云端不可用时兜底）：

- 咕嘎：「我是咕嘎，今天想聊点什么呀？」
- doro：「我是 doro，今天过得怎么样？」
- 菲比：「我是菲比，有事直说。」
- 大肥鱼：「你今天肯定想找鱼聊天。」

正常进入聊天时，后端结合角色人设、当前风格、当前时段与最近 2 条记忆，由 Provider 动态生成开场白；仅云端不可用时回退上面的默认开场白。

约束：

- 角色口吻只能来自角色 JSON（`backend/app/characters/*.json`），不得在代码里写死台词。
- 同一角色回复不得出现其他角色的口头禅。

## 4 数据与表结构

五张表，均落在 SQLite（`backend/data/companion.db`），数据库路径从配置读取，测试时用临时库覆盖。

| 表 | 字段与约束 |
|---|---|
| `characters` | `id` PK、`code` UNIQUE、`name`、`persona`、`catchphrase`、`reply_suffix`（尾音文字）、`suffix_enabled`（是否启用尾音）、`default_style`、`tools`（JSON 数组，挂载一个或多个工具）、`greeting`；四角色种子数据 |
| `sessions` | `id` PK、`character_id` FK→characters、`active_tool`（当前工具）、`emotion_style`（当前风格）、`title`、`created_at`、`updated_at`；一个会话绑定一个角色 |
| `messages` | `id` PK、`session_id` FK→sessions、`role`（`user`/`assistant`）、`content`、`tool_code`、`created_at`；多轮上下文 |
| `memories` | `id` PK、`key` UNIQUE、`value`、`source`（显式 `explicit` / 隐式 `implicit`）、`confidence`、`created_at`、`updated_at`；同 key 覆盖 |
| `tool_calls` | `id` PK、`session_id` FK→sessions、`tool_code`、`params`、`result`、`created_at`；四类工具的调用留痕 |

约束说明：

- `memories.key` 唯一约束实现“同 key 覆盖”，覆盖时保留 `created_at`、更新 `updated_at`。
- `messages.session_id`、`tool_calls.session_id` 关联会话，删除会话时一并删除。
- `characters.tools` 以 JSON 数组存储，会话当前工具与风格存在 `sessions`，切换不影响角色数据。

## 5 业务规则

### 5.1 记忆口径

- 作用域：全局共享（单用户、无账号），所有会话共用一份记忆。
- 提取方式：本期仅实现**显式提取**，命中固定句式才写入；`source` 保留 `implicit` 取值但本期不产生。
- 固定 key 表：

| key | 含义 | 触发示例 |
|---|---|---|
| `favorite_drink` | 喜欢饮品 | 我最喜欢喝奶茶 |
| `favorite_food` | 喜欢食物 | 我喜欢吃火锅 |
| `favorite_color` | 喜欢颜色 | 我最喜欢蓝色 |
| `favorite_animal` | 喜欢动物 | 我喜欢猫 |
| `favorite_other` | 喜欢的其他事物（词表外兜底） | 我最喜欢草莓 |
| `nickname` | 用户昵称 | 我叫小明 |
| `birthday` | 生日 | 我的生日是 5 月 1 日 |
| `dislike_drink` | 不喜欢饮品 | 我不喜欢喝咖啡 |
| `dislike_food` | 不喜欢食物 | 我不喜欢吃香菜 |
| `dislike_other` | 不喜欢的其他事物（词表外兜底） | 我不喜欢下雨天 |

- 词表外兜底：喜欢句式未命中颜色/动物/饮品/食物时写 `favorite_other`，不喜欢句式同理写 `dislike_other`；值至少两个字，代词不记。同 key 后写覆盖前写。

- 触发句式：`我最喜欢(喝|吃)?X`、`我喜欢(喝|吃)?X`、`我不喜欢(喝|吃)?X`、`我叫X`、`我的生日是X`。
- 置信度：显式命中固定句式取 `0.9`；`implicit` 预留 `0.6`，本期不写入。
- 注入：按 `updated_at` 倒序取最近 5 条；新会话开场白最多引用 2 条；每轮生成时提供给 Provider 的上下文为最近 5 条。
- 删除：单条删除、全部清空后，新会话不得再主动提及已删内容。
- 记忆只允许记忆引擎读写，其他模块不得直接操作 `memories` 表。

### 5.2 工具路由与挂载规则

- 统一注册表：`app/services/tool_registry.py` 注册四类工具，路由只按注册表与角色挂载判断，不得在接口里写死 if/else。
- 路由函数：`route_tool(message, mounted_tools, active_tool) -> tool_code`，纯函数，接口层只做编排。
- 路由顺序：
  1. 按 `math_tutor` → `chinese_tutor` → `llm_tutor` 顺序匹配关键词，命中且已挂载即采用；
  2. 命中多个时取顺序最前者；
  3. 均未命中回退 `active_tool`；
  4. `active_tool` 不在该角色挂载列表时回退 `companion`。
- 关键词表（本期）：

| 工具 | 关键词 / 触发 |
|---|---|
| `math_tutor` | 解、方程、计算、x²、x^2、因式分解、求根 |
| `chinese_tutor` | 比喻、修辞、古诗、文言、病句、近义词 |
| `llm_tutor` | RAG、大模型、Transformer、微调、Prompt、Embedding |
| `companion` | 累、难过、开心、压力、焦虑、无聊、情绪类表达（兜底） |

- 工具异常：未注册的 `tool_code` 在路由函数中抛 `ValueError`；接口层返回 422 并提示可用取值。
- 调用留痕：每次工具调用写一条 `tool_calls`，记录 `tool_code`、`params`、`result`。
- 数学工具能力边界：支持一元二次方程（因式分解与求根公式）与基础四则运算；不做任意题型。

### 5.3 风格生效规则

- 风格配置集中在 `app/core/styles.py`（`STYLE_CONFIG`），函数 `apply_style(text, style)` 为纯函数。
- 风格统一作用于**所有助手输出**：开场白、闲聊回复、工具讲解结果。
- 风格只调整称呼、语气词、句长与是否追问；**数值、步骤、结论等事实内容不得改变**。
- 四种风格：

| code | 风格 | 表现 |
|---|---|---|
| `cold` | 高冷 | 短句、少语气词、不追问、称呼“你” |
| `gentle` | 温柔 | 较长、语气词“呀/呢”、会追问、称呼“你” |
| `humorous` | 幽默 | 玩笑式表达、比喻、自嘲，不改变事实 |
| `lively` | 活泼 | 感叹号多、拟声词、称呼“你呀” |

- 高冷风格额外裁剪到 60 字以内并去掉问句；确定性工具结果不做长度裁剪，保证步骤完整。

### 5.4 角色口吻约束

- 角色口吻来自人设卡 JSON 的 `persona`、`catchphrase`、`reply_suffix`、`greeting`。
- 聊天生成必须走 `app/core/providers` 统一接口：默认 `CloudAPIProvider`（GLM-4-Flash），失败回退 `LocalRuleProvider`。
- `LocalRuleProvider` 的意图兜底句式来自人设卡 `fallback_replies`，代码里不写死角色台词；人设卡缺失该字段时使用通用句式。
- 业务层不得绕过 Provider 直接拼回复。

## 6 接口清单

详细请求/响应/错误码见 `api.md`，本期共 13 个接口：

| 方法与路径 | 功能 |
|---|---|
| `GET /health` | 健康检查，返回 `{"status":"ok"}` |
| `GET /api/characters` | 四个角色，含人设、默认风格、挂载工具 |
| `GET /api/tools` | 四类工具与四种风格 |
| `PATCH /api/characters/{id}` | 修改角色尾音内容或开关 |
| `POST /api/sessions` | 新建会话，返回会话 id 与开场白 |
| `GET /api/sessions` | 历史会话列表，含当前工具与风格 |
| `GET /api/sessions/{id}/messages` | 会话全部消息 |
| `DELETE /api/sessions/{id}` | 删除会话及其消息 |
| `PATCH /api/sessions/{id}` | 切换当前工具或风格 |
| `POST /api/chat` | 发送消息，返回 `{reply, tool_code, memory_updated}` |
| `GET /api/memories` | 全部偏好记忆 |
| `DELETE /api/memories/{id}` | 删除单条记忆，返回 204 |
| `DELETE /api/memories` | 清空记忆，返回 204 |

## 7 页面清单与交互

| 页面 | 内容 | 状态 |
|---|---|---|
| 聊天主界面 `/` | 左侧角色栏（头像、名字、口头禅）+「最近聊天」历史会话（点击恢复、可删除）、记忆入口，右侧默认打开第一个角色的聊天；工具与风格切换、消息流、输入框、右上角尾音设置弹窗 | 加载 / 空历史空态 / 发送中 / 失败 / 移动端顶部角色条 |
| 旧聊天入口 `/chat` | 自动跳转到 `/?character=code`，保留所选角色 | — |
| 工具与风格选择 | 只展示该角色已挂载工具；四种风格可选；未选角色时禁用 | 可用 / 禁用 |
| 记忆管理 | 记忆列表、单条删除、全部清空 | 加载 / 空 / 失败 |

交互约定：

- 前端不直连后端，统一由 Next.js Route Handlers 转发，后端地址从 `.env` 的 `BACKEND_BASE_URL` 读取，仅服务端使用。
- 空历史显示空态提示；后端不可用时给出明确错误提示，不白屏。
- 聊天消息按时间正序展示（从上到下，最新在底部，自动滚动到底部）；记忆列表按更新时间倒序。

## 8 验收场景 V1—V12

| 编号 | 场景 | 验收判据 |
|---|---|---|
| V1 | 角色一致性 | 用户选择 doro 后，其所有回复都符合 doro 风格，不出现其他角色的口头禅 |
| V2 | 记忆提取 | 用户说“我最喜欢喝奶茶”，记忆库新增一条“喜欢饮品=奶茶” |
| V3 | 记忆注入 | 新建会话后，开场白能引用“你上次说喜欢奶茶” |
| V4 | 记忆删除 | 删除该记忆后，新会话不再主动提及奶茶 |
| V5 | 记忆覆盖 | 再次说“我还是喜欢奶茶”，记录仍为 1 条，值更新且 `updated_at` 变新 |
| V6 | 工具路由 | doro 挂载了教数学，输入“解 x²-5x+6=0”，返回 x=2 与 x=3 并给出因式分解步骤，`tool_calls` 记录 `tool_code=math_tutor` |
| V7 | 多工具挂载 | 菲比同时挂载情感陪伴、教语文与教 AI 大模型，输入“解释比喻”走语文工具，输入“什么是 RAG”走 AI 工具，输入“我今天很累”走情感陪伴 |
| V8 | 情感风格 | 同一句“我今天很累”，温柔风格给出较长安慰并追问，高冷风格只给简短回应，两者措辞明显不同 |
| V9 | 风格切换 | 会话切到幽默后，下一条回复出现玩笑式表达，事实内容不变 |
| V10 | 工具异常 | `PATCH` 传入未注册的 `tool_code` 或 `emotion_style`，返回 422 且提示可用取值 |
| V11 | 空消息 | 发送空白内容返回 422，不写入 `messages` 表 |
| V12 | 上下文连续 | 连续 10 轮对话，角色能正确引用第 1 轮提到的人或事 |

补充映射：V2 中“喜欢饮品=奶茶”对应 `memories` 的 `key=favorite_drink, value=奶茶`；其余 key 的中文含义见 5.1 节。

## 9 可断言的细节

### 9.1 错误码

| 情形 | 返回 |
|---|---|
| 资源不存在（会话、记忆） | 404 |
| 空消息（trim 后为空） | 422，`details` 指明 `message` 不能为空 |
| 未注册的 `tool_code` / `emotion_style` | 422，提示可用取值 |
| 角色不存在 / 工具未挂载到该角色 | 422 |

### 9.2 确定数值与边界

- “解 x²-5x+6=0”必须返回 x=2 与 x=3，并给出 `(x-2)(x-3)=0` 形式的分解步骤。
- 记忆注入上限：最近 5 条；开场白引用上限：2 条。
- 同 key 记忆覆盖后，记录数恒为 1，`updated_at` 严格变新。
- 风格对比可断言：同一句“我今天很累”，温柔回复长度 > 高冷回复长度，且高冷不追问。
- 空消息不得产生 `messages` 记录；非法请求不得产生 `tool_calls` 记录。

### 9.3 可测试性注入点

1. 数据库路径：从 `DATABASE_PATH` 配置读取，测试指向 `tmp_path` 临时库。
2. Provider：统一接口，测试注入 `FakeProvider`，回复固定可断言。
3. 工具注册表：`TOOL_REGISTRY` 可注入假工具，验证路由命中的是哪一个。
4. 风格配置：`STYLE_CONFIG` 数据化，测试断言同一句话在不同风格下的输出差异。

## 附录 A 技术架构与分层

```
浏览器（角色卡、聊天页、工具与风格选择、记忆管理）
   ↓
前端 Next.js，端口 3000（页面 + Route Handlers 转发）
   ↓ 后端地址从 .env 的 BACKEND_BASE_URL 读取
后端 FastAPI，端口 8000（会话、聊天、记忆、工具路由）
   ↓ 工具路由：按角色挂载的工具 + 会话当前选择，决定走哪个引擎
   ↓ 四类工具引擎：math_tutor / chinese_tutor / llm_tutor / companion
   ↓ 风格层：高冷 / 温柔 / 幽默 / 活泼，统一调整所有工具的输出措辞
   ↓ LLM Provider 抽象层（CloudAPIProvider → 智谱 GLM-4-Flash / LocalRuleProvider 规则兜底）
SQLite（data/companion.db）
```

### A.1 分层职责

| 层 | 职责 | 不做什么 |
|---|---|---|
| 前端页面 + Route Handlers | 渲染四类页面，转发请求到后端，保留状态码与响应结构 | 不直连后端、不判断业务规则 |
| 后端 API 层（`app/api`） | 参数校验、编排服务、返回统一错误码 | 不写死角色台词、不在接口里写工具 if/else |
| 服务层（`app/services`） | 会话、聊天、记忆、工具路由与各工具引擎 | 不绕过 Provider 拼回复 |
| 风格层（`app/core/styles.py`） | 统一调整所有助手输出的措辞 | 不改变事实、数值与工具结果 |
| Provider 层（`app/core/providers`） | 生成角色回复的统一接口 | 不读数据库、不直接改会话 |
| 模型层（`app/models`） | 五张表的定义与 SQLite 访问 | 不包含业务判断 |
| 角色数据（`app/characters/*.json`） | 人设、口头禅、默认风格、挂载工具、开场白 | 不改代码即可新增角色 |

### A.2 目录约定

```
Guroro/                         项目根
├─ frontend/                    Next.js 前端（端口 3000）
│  └─ .env                      BACKEND_BASE_URL=http://127.0.0.1:8000
├─ backend/                     FastAPI 后端（端口 8000）
│  ├─ app/  main.py、api/、services/、models/、core/、characters/
│  ├─ data/  companion.db
│  └─ requirements.txt
└─ openspec/                    规范与变更（第 10 阶段使用）
```

### A.3 设计理由

- 前端用 Next.js + Route Handlers 转发：Node 生态成熟、可避开跨域、隐藏后端地址。
- 后端用 FastAPI：自带 `/docs` 在线调试，便于课程验收逐接口核对。
- 数据库用 SQLite：零配置、单文件，课设规模足够。
- 聊天默认走 `CloudAPIProvider`（智谱 GLM-4-Flash，OpenAI 兼容、官方免费）；未配置 Key 或调用失败时回退 `LocalRuleProvider` 规则模拟，保证离线可演示。
- 四类工具做成注册表而非写死分支：角色可自由挂载，新增工具只改注册表一处。
