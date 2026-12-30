# 蓉城Online · 网上成都

当前阶段先打磨 PC 浏览器单人原型。本仓库使用 pnpm monorepo，客户端采用 Three.js + TypeScript，保留 Node.js + Colyseus 联机原型供后续开发。

## 开发要求

- Node.js `24.24.0`（Node.js 24 LTS），版本记录在 `.nvmrc` 和 `.node-version` 中
- pnpm `12.28.0`
- Docker Desktop、PostgreSQL 和 Redis 仅用于联机开发

仓库根目录的 `engines` 限定 Node.js 24。进入项目后使用本机 Node 版本管理器安装并切换到固定版本。

## 初始化

```powershell
corepack enable
corepack prepare pnpm@12.28.0 --activate
pnpm install
Copy-Item .env.example .env
```

如果 Corepack 没有启用，可使用已安装的对应 pnpm 版本运行命令。

## 本地单人试玩

```powershell
pnpm dev:client
```

按终端显示的地址打开游戏。使用方向键或 WASD 移动，空格跳跃，按 `M` 打开 RPhone，按 `V` 上下车，靠近订单点后按 `E` 交互。按 `G` 打开车库，按 `1`、`2`、`3` 切换当前载具档位，按 `C` 打开衣橱。跟随导航前往取餐或送达点。

单人模式使用浏览器本地存档。测试前注意旧说明中的“蓉城通”“钱包升级电摩”和订单倒计时行为已过时。现行车库/衣橱和第一章设计提案见 [城市体验与制作计划](docs/plan/README.md)，工作包见 [执行表](docs/plan/work-packages.csv)。

## 可选的本地联机环境

Docker Desktop 与 WSL 2 正常启动后运行：

```powershell
pnpm infra:up
```

PostgreSQL 与 Redis 仅绑定到本机回环地址。停止容器但保留数据：

```powershell
pnpm infra:down
```

创建本地 `.env` 后，运行以下命令应用 PostgreSQL 迁移：

```powershell
pnpm --filter @rongcheng/server db:migrate
```

## 工作区命令

```powershell
pnpm dev:client
pnpm dev:server
pnpm typecheck
pnpm test
pnpm build
pnpm check
```

本地联机时，在 `apps/client/.env.local` 设置 `VITE_CITY_SERVER_URL=ws://127.0.0.1:2567`，分别运行 `pnpm dev:server` 和 `pnpm dev:client`，再用两个浏览器窗口打开春熙路街区。页面左上角显示房间在线人数。联机游客进度由 PostgreSQL 保存。

`apps/client` 是 Three.js 浏览器入口，`apps/server` 是服务端入口，`packages/shared`、`packages/game-core` 和 `packages/config` 为后续共享代码边界。`infra` 保存本地及测试环境部署配置，`assets` 保存运行时资源和资源清单，`tools` 保存开发辅助脚本。

目录职责、依赖方向和服务端权威状态约定见 [项目分层与目录约定](docs/architecture/project-structure.md)。

## 配置与凭据

首次运行前复制 `.env.example` 为 `.env`。`.env` 已加入 Git 忽略列表，不要提交个人密钥、云服务凭据或生产密码。
