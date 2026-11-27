# Guroro · 有记忆的虚拟伙伴

一个会记住你的偏好、能切换教学工具与说话风格的虚拟伙伴聊天应用。前端采用豆包式双栏布局：左侧选角色 / 翻历史会话，右侧直接聊天。

## 功能

- **四个角色**：咕嘎（活泼）、doro（温柔）、菲比（高冷）、大肥鱼（幽默），人设来自 `backend/app/characters/*.json`。
- **动态开场白**：进入聊天时结合人设、当前风格、时段与最近记忆实时生成，不再是固定模板。
- **四类工具**：教数学、教语文、教 AI 大模型、情感陪伴；数学与语文走确定性工具，保证步骤和结果可靠。
- **四种风格**：高冷、温柔、幽默、活泼，只影响措辞与长度，不改变事实与工具结果。
- **偏好记忆**：从聊天中提取显式偏好（如“我最喜欢喝奶茶”），同 key 覆盖更新；新会话开场白会自然引用。
- **记忆管理**：`/memories` 查看、单条删除、全部清空。
- **最近聊天**：左侧历史会话可恢复、可删除；删除当前会话会自动新建。
- **尾音配置**：每个角色有句尾尾音（如 doro 的「doro」），可在聊天页右上角弹窗修改、关闭或恢复默认，持久化到数据库。
- **响应式**：桌面为左右分栏，移动端左侧栏收为顶部横向角色条。

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Next.js 16（App Router）、React 19、TypeScript、Tailwind CSS 4 |
| 后端 | Python FastAPI、SQLite、httpx、python-dotenv |
| 模型 | 智谱 GLM-4-Flash（OpenAI 兼容接口，可通过环境变量替换） |

前端浏览器只请求同源 `/api/*`，由 Next.js Route Handlers 转发到后端，后端地址不会暴露给浏览器。

## 目录结构

```
Guroro/
├─ backend/
│  ├─ app/
│  │  ├─ api/routes.py          # 13 个接口
│  │  ├─ characters/*.json      # 角色人设卡
│  │  ├─ core/                  # 配置、风格、Provider
│  │  ├─ models/database.py     # 建表、迁移、种子数据
│  │  └─ services/              # 会话、聊天、记忆、工具、角色
│  ├─ data/companion.db         # SQLite（运行时生成）
│  └─ .env.example
├─ frontend/
│  ├─ app/
│  │  ├─ page.tsx               # 双栏聊天主界面
│  │  ├─ memories/page.tsx      # 记忆管理
│  │  ├─ chat/page.tsx          # 旧入口，自动跳转
│  │  └─ api/                   # Route Handlers 转发层
│  └─ .env                      # BACKEND_BASE_URL
├─ spec.md                      # 需求与设计
├─ api.md                       # 接口契约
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

编辑 `backend/.env`，填入智谱 API Key：

```ini
LLM_API_KEY=你的密钥
LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4
LLM_MODEL=glm-4-flash
DATABASE_PATH=data/companion.db
```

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

双击项目根目录 `start.bat`，会依次启动后端、前端并打开浏览器。

## 使用流程

1. 打开首页，默认进入第一个角色的聊天。
2. 在左侧切换角色或点击“最近聊天”恢复历史会话。
3. 在工具 / 风格标签中切换，立即作用于后续回复。
4. 发送消息；命中数学或语文工具时返回确定性讲解。
5. 告诉伙伴偏好（如“我最喜欢蓝色”），右上角出现“已记住”提示。
6. 打开 `/memories` 查看或删除记忆；新会话开场白会自然引用。
7. 右上角“尾音”可修改句尾口癖、关闭或恢复默认。

## 接口一览

完整请求 / 响应 / 错误码见 [api.md](./api.md)。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| GET | `/api/characters` | 角色列表（含尾音配置） |
| PATCH | `/api/characters/{id}` | 修改尾音内容 / 开关 |
| GET | `/api/tools` | 工具与风格枚举 |
| POST | `/api/sessions` | 新建会话并生成开场白 |
| GET | `/api/sessions` | 历史会话列表 |
| GET | `/api/sessions/{id}/messages` | 会话消息 |
| PATCH | `/api/sessions/{id}` | 切换工具 / 风格 |
| DELETE | `/api/sessions/{id}` | 删除会话 |
| POST | `/api/chat` | 发送消息 |
| GET | `/api/memories` | 记忆列表 |
| DELETE | `/api/memories/{id}` | 删除单条记忆 |
| DELETE | `/api/memories` | 清空记忆 |

## 数据说明

- 数据库：`backend/data/companion.db`，首次启动自动建表并写入四个角色。
- 重置数据：停止后端后删除该文件，重启会自动重建（角色恢复默认配置）。
- 记忆只由记忆引擎读写，同 key 覆盖更新并保留创建时间。

## 常见问题

- **页面提示无法连接后端**：确认 8000 端口已启动，且 `frontend/.env` 的 `BACKEND_BASE_URL` 正确。
- **开场白是默认短句**：通常是 `LLM_API_KEY` 未配置或请求超时，系统会自动回退到人设卡兜底开场白。
- **端口被占用**：用 `Get-NetTCPConnection -LocalPort 3000,8000` 查看并结束占用进程。
- **会话太多**：在左侧“最近聊天”逐条删除，或清空 `companion.db` 重置。
