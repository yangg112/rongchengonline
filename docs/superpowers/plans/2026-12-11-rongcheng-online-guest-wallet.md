# 游客角色与蓉币账本 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立服务端 PostgreSQL 数据层，为游客角色创建初始存档，并以事务和幂等键安全地记录蓉币变化。

**Architecture:** 使用 `pg` 连接池和可重复执行的 SQL 迁移。玩家创建、游客凭据、钱包余额和账本首条记录在一个短事务内写入。钱包变更先锁定玩家钱包行，再核对幂等键并写余额与账本。客户端只会在后续网络接入任务中收到原始游客令牌，数据库只保存其 SHA-256 摘要。

**Tech Stack:** Node.js 24.24.0、TypeScript、PostgreSQL 17、`pg`、Node.js `node:test`。

---

## 文件结构

- `apps/server/src/persistence/pool.ts` 创建有连接上限和连接超时的 PostgreSQL 连接池。
- `apps/server/src/persistence/migrate.ts` 按文件名排序执行迁移，记录 SHA-256 校验值，并使用 advisory lock 防止并发迁移。
- `apps/server/src/persistence/migrations/001_guest_wallet.sql` 创建玩家、游客凭据、钱包和账本表及约束。
- `apps/server/src/persistence/transaction.ts` 为短数据库事务提供统一提交、回滚和连接释放行为。
- `apps/server/src/persistence/guest-player-repository.ts` 在一个事务内保存玩家、凭据、初始钱包和欢迎账本。
- `apps/server/src/persistence/wallet-repository.ts` 以钱包行锁实现事务化、幂等的钱包变更。
- `apps/server/src/features/players/guest-player-service.ts` 生成不可预测令牌和系统角色名，并把初始存档请求交给仓储层。
- `apps/server/src/features/economy/wallet-service.ts` 验证钱包变更输入并调用钱包仓储。
- `apps/server/test/persistence.test.mjs` 使用本地 PostgreSQL 验证迁移、初始角色、凭据摘要、幂等、冲突、余额不足和并发写入。
- `apps/server/package.json` 增加 PostgreSQL 驱动和数据库测试命令。
- `package.json` 让 `pnpm check` 在根目录无 `.env` 时仍可运行，并在 `.env` 存在时加载本地连接配置。

## Task 1: 数据库连接与迁移

### 写失败测试

测试迁移首次执行能创建 `schema_migrations` 和业务表，第二次执行不重复应用，迁移文件内容改变时按校验值拒绝启动。使用真实 PostgreSQL，不 mock 数据库接口。

运行命令：

```powershell
pnpm.cmd --filter @rongcheng/server test
```

迁移测试在实现前应因迁移模块缺失而失败。

### 最小实现

- 使用 `pg.Pool`，默认 `max: 10`、`connectionTimeoutMillis: 5000` 和 `idleTimeoutMillis: 30000`。
- 连接字符串从 `DATABASE_URL` 读取，缺失时抛出清晰配置错误。
- 每次迁移获得一个专属连接，先取得固定 PostgreSQL advisory lock。
- 每个 SQL 文件独立事务执行，迁移名称与 SHA-256 摘要在同一事务提交。
- 无论成功或失败，都释放 advisory lock 和连接。

## Task 2: 游客角色与欢迎钱包

### 写失败测试

断言新建游客角色会产生 UUID、系统显示名、不可预测令牌和 1000 蓉币。数据库只保存令牌的 64 位小写十六进制 SHA-256 摘要。断言钱包和欢迎账本同时存在。

运行命令：

```powershell
pnpm.cmd --filter @rongcheng/server test
```

实现前对应测试应因 `GuestPlayerService` 不存在而失败。

### 最小实现

- 显示名使用 `蓉城游客-` 加玩家 UUID 前六位，避免随机昵称碰撞和个人信息收集。
- 令牌由 Node.js `randomBytes(32)` 生成，并仅在创建结果中返回一次。
- 使用 SHA-256 摘要作为凭据查找键，原始令牌不写入日志或数据库。
- 在同一事务中插入角色、凭据、钱包和欢迎账本。
- `welcome:<playerId>` 作为欢迎账本幂等键。

## Task 3: 幂等钱包变更

### 写失败测试

断言相同幂等键和相同请求只产生一条流水，相同键配不同金额或原因返回冲突，余额不足时余额和流水都不变化。并发提交两个不同奖励后，余额等于两笔变化之和。

运行命令：

```powershell
pnpm.cmd --filter @rongcheng/server test
```

实现前对应测试应因 `WalletService` 不存在而失败。

### 最小实现

- 钱包变化必须是非零 `bigint`，理由使用 `welcome`、`order_reward`、`vehicle_purchase` 或 `vehicle_repair`。
- 事务先对指定钱包执行 `SELECT ... FOR UPDATE`，再查询已有幂等流水。
- 已有流水的请求字段一致时返回原余额并标记重复请求，字段不一致时抛出明确冲突。
- 余额更新使用带 `balance + delta >= 0` 条件的 `UPDATE ... RETURNING`，余额和账本流水一同提交。
- 账本表使用 identity 主键，玩家及时间查询索引与 `(player_id, idempotency_key)` 唯一约束。

## Task 4: 完整验证

- 在本地 Compose PostgreSQL 上运行迁移两次。
- 运行 `pnpm.cmd check`，确认类型检查、全部单元/集成测试和构建通过。
- 使用 SQL 查询确认没有未索引外键，确认钱包余额等于最新账本 `balance_after`。
- 确认 `.env`、构建输出和工具链仍被 `.gitignore` 排除。

## 明确范围

本计划不实现 HTTP 游客登录入口、Colyseus 房间协议、订单结算、载具表、Redis 会话或云端部署。它只提供这些后续功能需要的持久化原语。
