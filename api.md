# 有记忆的虚拟伙伴 · 接口契约（api.md）

> 依据 `spec.md` 定稿。前端只经 Next.js Route Handlers 转发，浏览器不直连后端。
> 修改接口时先改本文档，再改前后端代码。

## 0 通用约定

- 后端根地址：`http://127.0.0.1:8000`
- 前端转发前缀：浏览器请求同源 `/api/*`，由 Route Handlers 转发到 `BACKEND_BASE_URL`，保留后端状态码与响应体。
- 请求与响应均为 `application/json; charset=utf-8`。
- 错误响应统一为 `{"detail": "可读错误信息"}`；参数校验错误由异常处理器压平为字符串，便于前端直接展示。
- 错误码：资源不存在 `404`；输入非法、不支持的工具或风格、工具未挂载 `422`。

枚举取值：

| 类别 | 取值 |
|---|---|
| 角色 code | `guga`、`doro`、`phoebe`、`bigfish` |
| 工具 code | `math_tutor`、`chinese_tutor`、`llm_tutor`、`companion` |
| 风格 code | `cold`、`gentle`、`humorous`、`lively` |
| 消息 role | `user`、`assistant` |
| 记忆 source | `explicit`、`implicit` |

---

## 1 GET /health

健康检查。

**响应 200**

```json
{ "status": "ok" }
```

**错误**：无。

---

## 2 GET /api/characters

返回四个角色，含人设、默认风格与已挂载工具列表。

**响应 200**

```json
[
  {
    "id": 1,
    "code": "guga",
    "name": "咕嘎",
    "persona": "活泼软萌、话多，爱用拟声词和感叹号",
    "catchphrase": "咕嘎咕嘎！",
    "reply_suffix": "咕咕嘎嘎",
    "default_reply_suffix": "咕咕嘎嘎",
    "suffix_enabled": true,
    "default_style": "lively",
    "tools": ["companion", "chinese_tutor"],
    "greeting": "咕嘎咕嘎！我是咕嘎，今天想聊点什么呀？"
  }
]
```

**错误**：无（数据缺失视为服务端异常，返回 500）。

---

## 3 GET /api/tools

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

## 4 POST /api/sessions

新建会话，绑定角色，可选指定当前工具与风格；返回会话 id 与开场白。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `character_id` | int | 是 | 角色 id |
| `tool_code` | string | 否 | 缺省取该角色挂载的第一个工具 |
| `emotion_style` | string | 否 | 缺省取该角色的 `default_style` |

```json
{ "character_id": 2, "tool_code": "math_tutor", "emotion_style": "gentle" }
```

**处理**：校验角色存在、工具已挂载、风格合法 → 创建会话 → 取最近 5 条记忆，开场白最多引用 2 条 → 写入开场白消息。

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
| 404 | `character_id` 对应角色不存在 |
| 422 | `tool_code` 未注册或未挂载到该角色，`detail` 列出可用工具 |
| 422 | `emotion_style` 不在四种风格内，`detail` 列出可用取值 |

---

## 5 GET /api/sessions

返回历史会话，含当前工具与风格，按 `updated_at` 倒序。

**响应 200**

```json
[
  {
    "id": 12,
    "character_id": 2,
    "character_name": "doro",
    "title": "和 doro 的聊天",
    "active_tool": "math_tutor",
    "emotion_style": "gentle",
    "created_at": "2026-11-27T10:30:00",
    "updated_at": "2026-11-27T10:35:00"
  }
]
```

**错误**：无。

---

## 6 GET /api/sessions/{id}/messages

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
| 404 | 会话不存在 |

---

## 7 PATCH /api/sessions/{id}

切换当前工具或风格。两个字段至少传一个。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `tool_code` | string | 否 | 必须在该角色挂载列表内 |
| `emotion_style` | string | 否 | 四种风格之一 |

```json
{ "emotion_style": "humorous" }
```

**响应 200**：返回更新后的会话对象（结构同 `GET /api/sessions` 的单条）。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 会话不存在 |
| 422 | 两个字段都未传 |
| 422 | `tool_code` 未注册或未挂载，`detail` 提示可用工具 |
| 422 | `emotion_style` 非法，`detail` 提示可用取值 |

---

## 8 POST /api/chat

发送一条消息，返回角色回复、本次实际调用的工具与本次提取到的偏好。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `session_id` | int | 是 | 会话 id |
| `message` | string | 是 | 用户消息，`trim` 后不能为空 |

```json
{ "session_id": 12, "message": "解 x²-5x+6=0" }
```

**处理顺序**：校验会话与消息 → 写入用户消息 → 记忆提取（同 key 覆盖）→ 工具路由 → Provider 生成 → 套用风格 → 写入助手消息与 `tool_calls` → 更新会话 `updated_at`。

**响应 200**

| 字段 | 类型 | 说明 |
|---|---|---|
| `reply` | string | 角色回复文本 |
| `tool_code` | string | 本次实际调用的工具；未命中任何工具时为 `companion` |
| `memory_updated` | array | 本次提取到的偏好列表，可为空数组 |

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

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 会话不存在 |
| 422 | `message` 为空白；不写入 `messages`，不产生 `tool_calls` |

---

## 9 GET /api/memories

返回全部偏好记忆，按 `updated_at` 倒序。

**响应 200**

```json
[
  {
    "id": 3,
    "key": "favorite_drink",
    "value": "奶茶",
    "source": "explicit",
    "confidence": 0.9,
    "created_at": "2026-11-27T10:20:00",
    "updated_at": "2026-11-27T10:40:00"
  }
]
```

**错误**：无。

---

## 10 DELETE /api/memories/{id}

删除单条记忆。

**响应 204**：无响应体。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 记忆不存在 |

---

## 11 DELETE /api/memories

清空全部记忆。

**响应 204**：无响应体。

**错误**：无。

---

## 12 PATCH /api/characters/{id}

修改角色的尾音内容或开关，两个字段至少传一个。

**请求体**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `reply_suffix` | string | 否 | 尾音内容，`trim` 后最长 20 字符，可为空 |
| `suffix_enabled` | bool | 否 | 是否在助手回复末尾追加尾音 |

```json
{ "reply_suffix": "喵", "suffix_enabled": false }
```

**响应 200**：更新后的角色对象（结构同 `GET /api/characters` 单条）。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 角色不存在 |
| 422 | 两个字段都未传 |
| 422 | `reply_suffix` 超过 20 字符 |

---

## 13 DELETE /api/sessions/{id}

删除会话，同时级联删除该会话的消息与工具调用记录。

**响应 204**：无响应体。

**错误**

| 状态码 | 情形 |
|---|---|
| 404 | 会话不存在 |

---

## 附：接口与功能对应

| 功能 | 接口 |
|---|---|
| F1 角色展示与选择 | `GET /api/characters` |
| F2 会话管理 | `POST /api/sessions`、`GET /api/sessions`、`GET /api/sessions/{id}/messages`、`DELETE /api/sessions/{id}` |
| F3 聊天对话 | `POST /api/chat` |
| F4 记忆提取与注入 | `POST /api/chat`（内部流程）、`POST /api/sessions`（开场白注入） |
| F5 记忆查看/删除/清空 | `GET /api/memories`、`DELETE /api/memories/{id}`、`DELETE /api/memories` |
| F6 工具引擎与路由 | `GET /api/tools`、`POST /api/chat` |
| F7 风格与切换 | `GET /api/tools`、`PATCH /api/sessions/{id}` |
| 尾音设置 | `GET /api/characters`、`PATCH /api/characters/{id}` |
