# 蓉城Online 开发环境与项目骨架实施计划

> **For agentic workers:** 本计划限定第一阶段的开发环境、仓库骨架与本地依赖部署。游戏玩法按已批准设计稿推进，并在数据层、多人同步、经济闭环和地图内容开始前分别补充详细任务计划。

**Goal:** 建立可复现的 pnpm monorepo 开发环境，创建客户端、服务端和共享包的最小骨架，并能在本机启动 PostgreSQL 与 Redis。

**Architecture:** 客户端使用 Three.js、TypeScript 和 Vite。服务端使用 Node.js、TypeScript 和 Colyseus。仓库以 pnpm workspaces 管理应用和共享包，本地 PostgreSQL 与 Redis 由 Docker Compose 提供。

**Tech Stack:** Node.js 24 LTS、pnpm 12、TypeScript、Three.js、Vite、Colyseus、PostgreSQL 17、Redis 8、Docker Desktop。

---

## 验收范围

- 固定项目使用的 Node.js 与 pnpm 版本，开发命令从项目指定的 Node.js 24 运行。
- 建立 `apps/client`、`apps/server`、`packages/shared`、`packages/game-core`、`packages/config`、`infra`、`assets` 和 `tools`。
- 客户端、服务端和共享包可进行类型检查及构建。
- 基础测试覆盖运行时版本、workspace 包、项目目录和环境变量样例。
- Docker Compose 配置可以解析，且 PostgreSQL、Redis 可启动并通过健康检查。
- 仓库不包含真实密钥、机器生成依赖、构建输出或 `work/` 临时文件。

## 文件结构

- `package.json`：固定包管理器、Node.js 范围和根级开发命令。
- `pnpm-workspace.yaml`：声明 `apps/*` 与 `packages/*` workspace。
- `pnpm-lock.yaml`：固定依赖版本。
- `.node-version` 与 `.nvmrc`：记录 Node.js 24.24.0。
- `.npmrc`：要求严格匹配 Node.js engine 并保存 workspace 包版本。
- `tsconfig.base.json`：共享 TypeScript 编译配置。
- `apps/client/`：Vite 页面、Three.js 入口和基础样式。
- `apps/server/`：Colyseus 服务入口及健康检查测试。
- `packages/shared/`：客户端和服务器共享协议的起始包。
- `packages/game-core/`：任务和经济等纯逻辑的起始包。
- `packages/config/`：共享运行配置的起始包。
- `compose.yaml`：本地 PostgreSQL、Redis、持久卷与健康检查。
- `.env.example`：本地依赖连接配置样例。
- `.gitignore`：忽略凭据、依赖、构建结果与临时工具目录。
- `tests/scaffold.test.mjs`：验证版本、项目目录和环境样例。
- `README.md`：新机器安装、启动依赖和运行检查的步骤。
- `infra/README.md`、`assets/README.md`、`tools/README.md`：说明各自目录边界。

## 已完成的实施步骤

- [x] 检查工作目录并确认没有既有项目代码。
- [x] 安装 pnpm 12.28.0 并创建 pnpm workspace。
- [x] 创建已批准的目录边界和客户端、服务端、共享包的最小入口。
- [x] 加入 PostgreSQL 17 与 Redis 8 的本地 Compose 配置。
- [x] 使用测试验证项目边界和运行时版本，先观察版本测试失败，再调整 Node.js 基线到当前的 24 LTS `24.24.0`。
- [x] 使用项目固定的 Node.js 24.24.0 执行测试、类型检查与构建。
- [x] 解析 Docker Compose 配置，确认服务、端口、卷和健康检查有效。

## 尚未完成的机器级步骤

- [x] 安装 Git for Windows 并初始化本地 Git 仓库。使用工作区内的 Git for Windows 2.56.1 第三方 npm 构建，当前 main 分支尚无提交。
- [x] 重启后启动 Docker Engine，执行 Compose 启动并验证 PostgreSQL 与 Redis 健康状态。
- [ ] 在用户的 Gitee 账户创建远程仓库并配置凭据。
- [ ] 不在本计划中购买云资源或域名。云测试服和 `rongchengonline.cn` 需要独立核对价格、账户及备案主体。

## 验证命令

在 PowerShell 使用仓库根目录的 `pnpm.cmd`。当前系统 PowerShell 执行策略禁止 `pnpm.ps1`，直接运行 `pnpm` 会被拦截。

```powershell
node --version
pnpm.cmd test
pnpm.cmd typecheck
pnpm.cmd build
pnpm.cmd check
docker compose config
docker compose up -d
docker compose ps
```

应用测试、类型检查、构建和 `docker compose config` 已在当前环境通过。`docker compose up -d` 与 `docker compose ps` 需在 Docker Engine 启动后执行。

## 后续计划拆分

在开始下列独立子系统前分别编写带精确文件边界和验收命令的任务计划：数据库模型与游客账号、Three.js 单人场景、Colyseus 同步、订单与蓉币事务、载具成长、成都街区资源、压测与测试服发布。实施顺序遵循已批准的第一阶段设计稿。
