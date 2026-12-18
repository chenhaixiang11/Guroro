# 有记忆的虚拟伙伴 · 接口契约（api.md）

> 依据 `spec.md` 定稿。前端只经 Next.js Route Handlers 转发，浏览器不直连后端。
> 修改接口时先改本文档，再改前后端代码。

## 0 通用约定

- 后端根地址：`http://127.0.0.1:8000`
- 前端转发前缀：浏览器请求同源 `/api/*`，由 Route Handlers 转发到 `BACKEND_BASE_URL`，保留后端状态码与响应体。
- 请求与响应均为 `application/json; charset=utf-8`。
- 错误响应统一为 `{"detail": "可读错误信息"}`；参数校验错误由异常处理器压平为字符串，便于前端直接展示。
- 鉴权：除 `GET /health` 与 `/api/auth/*` 外，所有接口必须带 `Authorization: Bearer <token>`；缺失、无效或过期返回 `401`。`user_id` 由 token 解出，接口不接收用户 id 参数。
- 数据隔离：所有业务接口只读写当前用户的数据；按 id 访问不属于当前用户的会话、记忆或自定义角色，一律返回 `404`。
- 错误码：未登录/令牌无效/登录失败 `401`；资源不存在或不属于当前用户 `404`；用户名已占用 `409`；角色仍有会话/记忆时删除 `409`；输入非法、不支持的工具或风格、工具未挂载、同一用户同一角色记忆 key 重复、会话标题为空或超过 30 字 `422`；头像过大 `413`、格式不支持 `415`。

枚举取值：

| 类别 | 取值 |
|---|---|
| 角色 code | `guga`、`doro`、`phoebe`、`bigfish`；自定义角色为 `custom_` 前缀（服务端生成） |
| 工具 code | `math_tutor`、`chinese_tutor`、`llm_tutor`、`companion` |
| 风格 code | `cold`、`gentle`、`humorous`、`lively` |
| 消息 role | `user`、`assistant` |
| 记忆 source | `explicit`、`implicit` |
| 记忆 kind | `fact`（资料/偏好）、`rule`（长期行为规则） |

---

## 1 GET /health

健康检查。

**响应 200**

```json
{ "status": "ok" }
```

**错误**：无。

---

## 2 认证接口

本节前三个接口无需鉴权；`PATCH /api/auth/me` 需登录；其余业务接口（`GET /health` 除外）均需 `Authorization: Bearer <token>`。

## 2.1 POST /api/auth/register

注册账号，用户名全局唯一。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `username` | string | 是 | 3–20 个字符，全局唯一 |
| `password` | string | 是 | 6–32 个字符 |
| `nickname` | string | 否 | 最多 20 字，缺省等于 `username` |
| `is_admin` | bool | 否 | 是否注册为管理员账号，缺省 `false`；本地课设应用不做邀请码校验 |

```json
{ "username": "alice", "password": "secret123", "nickname": "小艾", "is_admin": false }
```

**响应 201**

```json
{ "id": 1, "username": "alice", "nickname": "小艾", "is_admin": false, "created_at": "2026-11-27T02:30:00+00:00", "last_login_at": null }
```

**错误**

| 状态码 | 情形 |
|---|---|
| 409 | 用户名已存在 |
| 422 | 用户名或密码长度不合法 |

---

## 2.2 POST /api/auth/login

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `username` | string | 是 | 用户名 |
| `password` | string | 是 | 密码 |

**响应 200**

```json
{
  "token": "eyJ1c2VyX2lkIjoxLCJleHAiOjE3OTM0NTYwMDB9.4f9c2a...",
  "user": { "id": 1, "username": "alice", "nickname": "小艾", "is_admin": false }
}
```

- `token`：HMAC-SHA256 自签，payload 含 `user_id`、`ver`（token 版本号）与 `exp`，有效期 7 天；密钥来自环境变量 `SECRET_KEY`。
- 修改密码后 `ver` 加一，旧 token 全部立即失效；当前会话由 `PATCH /api/auth/me` 换发新 token。
- 登录成功更新 `last_login_at`（UTC）。

**错误**

| 状态码 | 情形 |
|---|---|
| 401 | 用户不存在或密码错误，统一返回「用户名或密码错误」 |

---

## 2.3 GET /api/auth/me

**请求头**

| 头 | 值 |
|---|---|
| `Authorization` | `Bearer <token>` |

**响应 200**

```json
{
  "id": 1,
  "username": "alice",
  "nickname": "小艾",
  "is_admin": false,
  "created_at": "2026-11-27T02:30:00+00:00",
  "last_login_at": "2026-11-27T02:31:00+00:00"
}
```

**错误**

| 状态码 | 情形 |
|---|---|
| 401 | 未带 token、token 无效或已过期 |

---

## 2.4 PATCH /api/auth/me

修改当前登录用户的昵称或密码。所有字段可选，至少传一个。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `nickname` | string | 否 | 1–20 字；传空字符串视为不修改 |
| `current_password` | string | 否 | 修改密码时必须提供原密码 |
| `new_password` | string | 否 | 6–32 字；与 `current_password` 成对出现 |

```json
{ "nickname": "小艾同学", "current_password": "secret123", "new_password": "newsecret456" }
```

**响应 200**：更新后的用户对象（结构同 `GET /api/auth/me`，含 `is_admin`）；若本次修改了密码，额外返回 `token`（新 token），客户端需替换本地 token，旧 token 立即失效。

**错误**

| 状态码 | 情形 |
|---|---|
| 401 | 未带 token、token 无效或已过期；或原密码错误（`detail` 为「原密码错误」） |
| 422 | 昵称超长、新密码长度不合法、只传了原密码或新密码其中一个、未传任何字段 |

---

## 3 GET /api/characters

返回当前用户可见的角色：内置四角色（`user_id` 为空，全局共享；普通用户只读、管理员可编辑、不可删除）+ 本人创建的自定义角色；含人设、设定全文、默认风格、挂载工具、头像地址与当前用户在该角色下的会话/记忆数量。自定义角色 `code` 以 `custom_` 开头，前端据此判断能否编辑。

**响应 200**

```json
[
  {
    "id": 1,
    "code": "guga",
    "name": "咕嘎",
    "persona": "活泼软萌的小女孩，话多，爱用拟声词和感叹号",
    "profile": "咕嘎的原型是网络迷因「咕咕嘎嘎」里那只圆滚滚的小企鹅……",
    "catchphrase": "咕嘎咕嘎！",
    "reply_suffix": "咕咕嘎嘎",
    "default_reply_suffix": "咕咕嘎嘎",
    "suffix_enabled": true,
    "default_style": "lively",
    "tools": ["companion", "chinese_tutor"],
    "greeting": "我是咕嘎，今天想聊点什么呀？",
    "avatar_url": null,
    "is_builtin": true,
    "session_count": 3,
    "memory_count": 2
  }
]
```

- `avatar_url`：头像的同源代理地址（如 `/api/characters/5/avatar?file=5_1730000000.png`）；为空时前端使用内置图（`frontend/public/characters/<code>.jpg`）或首字头像。
- `is_builtin`：是否为内置全局角色（`user_id` 为空）。
- `session_count`、`memory_count`：当前用户在该角色下的会话与记忆数量，用于角色管理页判断能否删除。

**错误**：无（数据缺失视为服务端异常，返回 500）。

---

## 3.1 POST /api/characters

新增自定义角色，归属当前登录用户（服务端写 `user_id`），`code` 由服务端自动生成（`custom_` 前缀）。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 1–12 字 |
| `persona` | string | 是 | 1–120 字 |
| `profile` | string | 否 | 设定全文（经历、人格、三观、与用户关系等），最多 2000 字 |
| `catchphrase` | string | 否 | 最多 20 字 |
| `greeting` | string | 否 | 最多 100 字，云端失败时兜底开场白 |
| `default_style` | string | 否 | 四种风格之一，缺省 `gentle` |
| `tools` | string[] | 是 | 非空，且均为已注册工具 |
| `reply_suffix` | string | 否 | 尾音，最多 20 字 |
| `suffix_enabled` | bool | 否 | 缺省 `true` |
| `avatar` | string | 否 | Data URL（`data:image/png;base64,...`），支持 png/jpeg/webp，解码后不超过 2MB |

**响应 201**：新角色对象，结构同 `GET /api/characters` 单条。

**错误**

| 状态码 | 情形 |
|---|---|
| 422 | 字段为空、超长、工具未注册或风格非法 |
| 413 | 头像超过 2MB |
| 415 | 头像不是 png/jpeg/webp |

---

## 3.2 PATCH /api/characters/{id}

编辑角色。所有字段可选，至少传一个；仅传 `reply_suffix` / `suffix_enabled` 时行为与原尾音设置一致。

- 自定义角色：仅创建者可编辑；其他用户的角色返回 404。
- 内置角色：管理员可编辑，修改全局生效；普通用户返回 404。
- 内置角色不可删除（见 3.3）。

**请求体**：`name`、`persona`、`profile`、`catchphrase`、`greeting`、`default_style`、`tools`、`reply_suffix`、`suffix_enabled`、`avatar`（字段含义同新增，`profile` 最多 2000 字）。

**响应 200**：更新后的角色对象。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 角色不存在、内置角色且当前用户不是管理员、或不属于当前用户 |
| 422 | 字段非法或未传任何字段 |
| 413 / 415 | 头像过大或格式不支持 |

---

## 3.3 DELETE /api/characters/{id}

删除本人创建的自定义角色。仅当该角色没有会话、也没有记忆时允许；内置角色不可删除。

**响应 204**：无响应体；同时删除自定义头像文件。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 角色不存在、内置角色或不属于当前用户 |
| 409 | 该角色仍有会话或记忆，`detail` 给出数量，需先清理 |

---

## 3.4 GET /api/characters/{id}/avatar

返回角色头像二进制（`Content-Type` 为 png/jpeg/webp）。自定义角色仅创建者可读；内置角色若管理员已上传头像则所有登录用户可读；未上传头像或无权访问时返回 404。

内置四角色的默认头像不走本接口，由前端直接读取 `frontend/public/characters/<code>.jpg`；只有管理员为内置角色上传过头像后，`avatar_url` 才指向本接口。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 角色不存在、自定义角色不属于当前用户，或该角色未上传头像 |

---

## 4 GET /api/tools

返回四类工具与四种风格，供前端渲染选择控件。

**响应 200**

```json
{
  "tools": [
    { "code": "math_tutor", "name": "教数学", "description": "一元二次方程与基础四则运算" },
    { "code": "chinese_tutor", "name": "教语文", "description": "修辞、古诗、文言与病句" },
    { "code": "llm_tutor", "name": "教 AI 大模型", "description": "RAG、Transformer、微调等概念讲解" },
    { "code": "companion", "name": "情感陪伴", "description": "情绪倾听与陪伴聊天" }
  ],
  "styles": [
    { "code": "cold", "name": "高冷" },
    { "code": "gentle", "name": "温柔" },
    { "code": "humorous", "name": "幽默" },
    { "code": "lively", "name": "活泼" }
  ]
}
```

**错误**：无。

---

## 5 POST /api/sessions

新建会话，绑定角色，可选指定当前工具与风格；返回会话 id 与开场白。前端在用户发送第一条消息时才调用本接口，因此只有开场白的会话不会出现在历史列表。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `character_id` | int | 是 | 角色 id |
| `tool_code` | string | 否 | 缺省取该角色挂载的第一个工具 |
| `emotion_style` | string | 否 | 缺省取该角色的 `default_style` |

```json
{ "character_id": 2, "tool_code": "math_tutor", "emotion_style": "gentle" }
```

**处理**：校验角色可见（内置或本人自定义）、工具已挂载、风格合法 → 创建会话并归属当前用户（初始标题为“和 X 的聊天”，首条用户消息发送后改为该消息前 20 字，用户可重命名）→ 取当前用户在该角色下的最近 5 条记忆，开场白最多引用 2 条 → 写入开场白消息。

**响应 201**

```json
{
  "id": 12,
  "character_id": 2,
  "active_tool": "math_tutor",
  "emotion_style": "gentle",
  "greeting": "慢慢来就好~ 我是 doro，上次你说喜欢奶茶，今天想聊点什么？",
  "created_at": "2026-11-27T10:30:00"
}
```

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | `character_id` 对应角色不存在或不可见（他人自定义角色） |
| 422 | `tool_code` 未注册或未挂载到该角色，`detail` 列出可用工具 |
| 422 | `emotion_style` 不在四种风格内，`detail` 列出可用取值 |

---

## 6 GET /api/sessions

返回当前用户真正聊过的历史会话（至少包含一条用户消息），含标题、当前工具与风格，按 `updated_at` 倒序。标题默认取首条用户消息前 20 字，可调用 `PATCH /api/sessions/{id}` 重命名（1–30 字）。

**响应 200**

```json
[
  {
    "id": 12,
    "character_id": 2,
    "character_name": "doro",
    "title": "帮我解一道方程",
    "active_tool": "math_tutor",
    "emotion_style": "gentle",
    "created_at": "2026-11-27T10:30:00",
    "updated_at": "2026-11-27T10:35:00"
  }
]
```

**错误**：无。

---

## 7 GET /api/sessions/{id}/messages

返回该会话全部消息，按 `created_at` 倒序（最新在前）。

**响应 200**

```json
[
  {
    "id": 88,
    "session_id": 12,
    "role": "assistant",
    "content": "慢慢来就好~ 这道题可以这样拆开看……",
    "tool_code": "math_tutor",
    "created_at": "2026-11-27T10:31:00"
  },
  {
    "id": 87,
    "session_id": 12,
    "role": "user",
    "content": "解 x²-5x+6=0",
    "tool_code": null,
    "created_at": "2026-11-27T10:30:50"
  }
]
```

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 会话不存在或不属于当前用户 |

---

## 8 PATCH /api/sessions/{id}

切换当前工具、风格或修改会话标题。三个字段至少传一个，只传其中一个时其余保持不变。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `tool_code` | string | 否 | 必须在该角色挂载列表内 |
| `emotion_style` | string | 否 | 四种风格之一 |
| `title` | string | 否 | 会话名称，1–30 字，首尾空白会被去掉 |

```json
{ "title": "周末吃什么" }
```

**响应 200**：返回更新后的会话对象（结构同 `GET /api/sessions` 的单条），`title` 为新名称。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 会话不存在或不属于当前用户 |
| 422 | 三个字段都未传 |
| 422 | `tool_code` 未注册或未挂载，`detail` 提示可用工具 |
| 422 | `emotion_style` 非法，`detail` 提示可用取值 |
| 422 | `title` 为空、纯空白或超过 30 字 |

---

## 9 DELETE /api/sessions/{id}

删除会话，同时级联删除该会话的消息与工具调用记录。

**响应 204**：无响应体。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 会话不存在或不属于当前用户 |

---

## 10 POST /api/chat

发送一条消息，返回角色回复、本次实际调用的工具与本次提取到的偏好。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `session_id` | int | 是 | 会话 id |
| `message` | string | 是 | 用户消息，`trim` 后 1–2000 字符 |


```json
{ "session_id": 12, "message": "解 x²-5x+6=0" }
```

**处理顺序**：校验会话归属与消息 → 写入用户消息（若为首条用户消息，同时把 `title` 改为该消息前 20 字）→ 显式记忆提取 → 工具路由 → 工具命中确定性能力时直接返回其结果，未命中时由 Provider 生成（`temperature=0.7`、`max_tokens=500`）→ 折叠连续重复句 → 套用风格与尾音 → 写入助手消息与 `tool_calls` → 更新会话 `updated_at` → 按配置判断是否触发 AI 推测（默认每 5 条用户发言一次，跨会话累计；触发时同步等待）。

**响应 200**

| 字段 | 类型 | 说明 |
|---|---|---|
| `reply` | string | 角色回复文本 |
| `tool_code` | string | 本次实际调用的工具；按关键词与当前工具路由，无法路由时为 `companion` |
| `memory_updated` | array | 本次显式提取到的记忆，以及本轮触发的 AI 推测结果；未触发推测时只有显式条目 |

```json
{
  "reply": "慢慢来就好~ 先把它分解成 (x-2)(x-3)=0，所以 x=2 或 x=3 呀。",
  "tool_code": "math_tutor",
  "memory_updated": []
}
```

`memory_updated` 元素结构：

```json
{ "key": "favorite_drink", "value": "奶茶", "source": "explicit", "confidence": 0.9 }
```

- `source=explicit`：命中固定句式或用户手动新增，置信度 `0.9`，每轮都会执行。
- `source=implicit`：由模型按配置批量推测，置信度 `0.6`；默认每 5 条用户发言触发一次，单次最多 2 条、单条默认不超过 60 字；不覆盖 `explicit` 记忆与行为规则。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 会话不存在或不属于当前用户 |
| 422 | `message` 为空白；不写入 `messages`，不产生 `tool_calls` |

---

## 11 GET /api/memories

返回当前用户的记忆列表，按 `updated_at` 倒序（同时间规则记忆优先）；可按角色、类型过滤。

**查询参数**

| 参数 | 必填 | 说明 |
|---|---|---|
| `character_id` | 否 | 只看该角色的记忆；缺省返回当前用户全部角色的记忆 |
| `kind` | 否 | `fact` 只看资料/偏好；`rule` 只看行为规则；缺省返回两类 |

**响应 200**

```json
[
  {
    "id": 3,
    "character_id": 2,
    "key": "favorite_drink",
    "value": "奶茶",
    "kind": "fact",
    "source": "explicit",
    "confidence": 0.9,
    "created_at": "2026-11-27T10:20:00",
    "updated_at": "2026-11-27T10:40:00"
  }
]
```

- `kind=rule` 的记忆始终注入、优先于普通记忆，且不受最近 5 条上限影响（见 `spec.md` 5.1）。

**错误**：无。

---

## 11.1 POST /api/memories

新增一条角色记忆，归属当前用户。`key` 既可用固定偏好 key（供自动提取），也可用任意自定义标题（如“我是谁”“最近发生的事”“对我的要求”）。同一用户同一角色内 `key` 已存在时返回 422，请改用 PATCH。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `character_id` | int | 是 | 角色必须存在且对当前用户可见 |
| `key` | string | 是 | 1–40 字符；固定偏好 key 或自定义标题，同一用户同一角色内唯一 |
| `value` | string | 是 | 1–200 字符；自由记忆正文也在此字段 |
| `kind` | string | 否 | `fact` 或 `rule`，缺省 `fact` |
| `source` | string | 否 | `explicit` 或 `implicit`，缺省 `explicit` |
| `confidence` | float | 否 | 0–1，缺省 0.9 |

**响应 201**：新记忆对象，结构同上。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 角色不存在或不可见 |
| 422 | 字段为空/超长、kind 或 source 非法、同一用户同一角色 key 重复 |

---

## 11.2 PATCH /api/memories/{id}

修改当前用户的记忆，所有字段可选，至少传一个。

**请求体**：`key`、`value`、`kind`、`source`、`confidence`。

**响应 200**：更新后的记忆对象。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 记忆不存在或不属于当前用户 |
| 422 | 字段非法或同一用户同一角色 key 重复 |

---

## 11.3 GET /api/memories/settings

读取当前用户在该角色下的 AI 推测配置与待触发状态。按用户 + 角色隔离，未保存过配置时返回默认值。

**查询参数**

| 参数 | 必填 | 说明 |
|---|---|---|
| `character_id` | 是 | 角色必须存在且对当前用户可见 |

**响应 200**

```json
{
  "character_id": 2,
  "enabled": true,
  "interval": 5,
  "max_items": 2,
  "max_length": 60,
  "pending_count": 3,
  "next_trigger_in": 2
}
```

- `pending_count`：游标之后已累计的用户发言条数（跨会话）。
- `next_trigger_in`：距离下次触发还差的条数；关闭推测或已满足触发条件时为 `0`。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 角色不存在或不可见 |

---

## 11.4 PATCH /api/memories/settings

修改当前用户在该角色下的 AI 推测配置，所有字段可选，至少传一个。

**查询参数**

| 参数 | 必填 | 说明 |
|---|---|---|
| `character_id` | 是 | 角色必须存在且对当前用户可见 |

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `enabled` | bool | 否 | 是否启用 AI 推测 |
| `interval` | int | 否 | 触发间隔，1–20，默认 5 |
| `max_items` | int | 否 | 单次最多抽取条数，1–5，默认 2 |
| `max_length` | int | 否 | 单条内容最大长度，20–200，默认 60 |

```json
{ "interval": 3, "max_items": 1, "max_length": 40 }
```

**响应 200**：更新后的配置对象，结构同 `GET /api/memories/settings`。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 角色不存在或不可见 |
| 422 | 未传任何字段，或取值超出范围 |

---

## 12 DELETE /api/memories/{id}

删除当前用户的单条记忆。

**响应 204**：无响应体。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 记忆不存在或不属于当前用户 |

---

## 13 DELETE /api/memories

清空当前用户的记忆。

**查询参数**

| 参数 | 必填 | 说明 |
|---|---|---|
| `character_id` | 否 | 只清空该角色的记忆；缺省清空当前用户的全部记忆 |

**响应 204**：无响应体。

**错误**：无。

---

## 附：接口与功能对应

| 功能 | 接口 |
|---|---|
| F1 角色展示、选择与管理 | `GET /api/characters`、`POST /api/characters`、`PATCH /api/characters/{id}`、`DELETE /api/characters/{id}`、`GET /api/characters/{id}/avatar` |
| F2 会话管理 | `POST /api/sessions`、`GET /api/sessions`、`GET /api/sessions/{id}/messages`、`PATCH /api/sessions/{id}`（重命名）、`DELETE /api/sessions/{id}` |
| F3 聊天对话 | `POST /api/chat` |
| F4 记忆提取与注入 | `POST /api/chat`（内部流程）、`POST /api/sessions`（开场白注入）、`GET /api/memories/settings`、`PATCH /api/memories/settings` |
| F5 记忆增删改查 | `GET /api/memories`、`POST /api/memories`、`PATCH /api/memories/{id}`、`DELETE /api/memories/{id}`、`DELETE /api/memories` |
| F6 工具引擎与路由 | `GET /api/tools`、`POST /api/chat` |
| F7 风格与切换 | `GET /api/tools`、`PATCH /api/sessions/{id}` |
| F8 账号与鉴权 | `POST /api/auth/register`、`POST /api/auth/login`、`GET /api/auth/me`、`PATCH /api/auth/me` |
| F9 记忆规则 | `GET /api/memories`、`POST /api/memories`、`PATCH /api/memories/{id}`（`kind=rule`） |
| F10 用户资料与管理员 | `PATCH /api/auth/me`、`POST /api/auth/register`、`PATCH /api/characters/{id}`（管理员可改内置） |
| 尾音设置 | `GET /api/characters`、`PATCH /api/characters/{id}` |
