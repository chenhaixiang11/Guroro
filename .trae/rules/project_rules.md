# 项目规则（project_rules）

## 技术约束

1. 前端 Next.js + TypeScript + Tailwind；后端 Python FastAPI + SQLite；前后端分离。
2. 前端通过 Route Handlers 转发请求到后端，后端地址从 `.env` 的 `BACKEND_BASE_URL` 读取，仅服务端使用。
3. 后端按 `app/api`、`app/services`、`app/models`、`app/core`、`app/characters` 分层。
4. 依赖分别写入 `package.json`（前端）和 `requirements.txt`（后端），新增依赖需说明用途。

## 业务规则

5. 聊天生成必须通过 `core/providers` 的统一接口，业务层不得绕过直接拼回复。
6. 角色口吻必须来自 `app/characters/*.json` 的人设卡，不得在代码里散落写死台词。
7. 四类工具统一注册在 `app/services/tool_registry.py`，路由只按注册表与角色挂载判断，不得在接口里写死 if/else。
8. 四种情感风格配置在 `app/core/styles.py`，风格只调整措辞与长度，不得改变事实内容与工具结果。
9. 偏好记忆同 key 覆盖更新，保留时间戳；记忆只由记忆引擎读写。
10. 使用参数化 SQL 操作 SQLite，写库用事务，失败回滚并给出明确错误。

## 改动与验证

11. 修改前先阅读现有代码，复用已有封装；一次只改一个接口或页面。
12. 只处理当前任务，不顺手重构无关代码；改表结构先更新 `spec.md` / `api.md`。
13. 每阶段完成后说明改动文件、启动方式与验证步骤。
14. 新增功能必须在 `/docs` 或浏览器实际验证并说明结果；需求歧义先提问。
