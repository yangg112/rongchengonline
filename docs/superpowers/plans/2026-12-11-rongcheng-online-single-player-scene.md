# Three.js 单人街区场景 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立一个可在 PC 浏览器中直接游玩的 Three.js 单人街区原型，玩家可用键盘移动、相机跟随，并在风格化成都街区中看到基础道路、建筑和任务地标。

**Architecture:** 客户端保持模拟状态与 Three.js 渲染对象分离。controls 将物理按键映射为动作，simulation 维护玩家位置和朝向，renderer 负责场景、相机和视图对象，ui 只负责 DOM HUD 与提示。第一阶段使用程序化几何体完成风格化街区，不引入外部美术资产和物理引擎。

**Tech Stack:** Three.js 0.187、TypeScript 7、Vite 8、Node.js 24、Node.js node:test

---

## 文件结构

- `apps/client/src/controls/input.ts`：键盘状态和游戏动作映射。
- `apps/client/src/simulation/player.ts`：纯 TypeScript 玩家移动状态与固定步长更新。
- `apps/client/src/renderer/city-scene.ts`：风格化街区、道路、建筑、地标和玩家视图对象。
- `apps/client/src/renderer/camera.ts`：第三人称跟随相机。
- `apps/client/src/ui/hud.ts`：目标提示与控制提示 DOM。
- `apps/client/src/app/game.ts`：组合输入、模拟、渲染和主循环。
- `apps/client/src/main.ts`：只负责查找挂载点并启动游戏。
- `apps/client/test/player.test.mjs`：玩家移动、归一化和边界约束测试。
- `apps/client/package.json`：增加客户端测试命令。
- `package.json`：根级测试纳入客户端测试。

## Task 1: 玩家移动模拟

- [x] 在 `apps/client/test/player.test.mjs` 写测试，覆盖静止、WASD 四方向、对角线速度归一化和场景边界约束。
- [x] 运行 `pnpm.cmd --filter @rongcheng/client test`，确认因 `src/simulation/player.ts` 缺失而失败。
- [x] 创建 `apps/client/src/simulation/player.ts`，提供 `createPlayerState()` 与 `updatePlayer()`，使用 `deltaSeconds` 和二维输入向量更新位置。
- [x] 再次运行客户端测试，确认全部通过。

## Task 2: 输入映射

- [x] 在客户端测试中加入输入动作映射的纯函数测试，覆盖 `KeyW/A/S/D` 和方向键。
- [x] 运行测试并确认失败。
- [x] 创建 `apps/client/src/controls/input.ts`，集中管理键盘状态并暴露 `movementVector()` 与 `dispose()`。
- [x] 运行客户端测试并确认通过。

## Task 3: 风格化成都街区与玩家视图

- [x] 创建 `apps/client/src/renderer/city-scene.ts`，使用道路、街区建筑、行道树和一个“春熙路任务点”地标组成可辨识的程序化街区。
- [x] 使用单个简化角色组表示玩家，并提供 `setPlayerTransform()` 更新位置和朝向。
- [x] 创建 `apps/client/src/renderer/camera.ts`，实现稳定的第三人称跟随相机，不把相机状态写回模拟层。
- [x] 运行 `pnpm.cmd --filter @rongcheng/client typecheck` 与 `build`。

## Task 4: HUD 与游戏主循环

- [x] 创建 `apps/client/src/ui/hud.ts`，只显示一个目标 chip 和一个短控制提示。
- [x] 创建 `apps/client/src/app/game.ts`，使用 `requestAnimationFrame`，限制最大帧间隔并更新模拟、玩家视图和相机。
- [x] 将 `apps/client/src/main.ts` 改为启动 `createGame()`，并更新 `style.css` 保护游戏画面中心区域。
- [x] 运行客户端测试、类型检查和构建。

## Task 5: 完整验证

- [x] 运行 `pnpm.cmd check`。
- [ ] 启动 `pnpm.cmd dev:client`，确认页面可加载且无启动错误。
- [x] 记录 Vite bundle 大小警告作为后续资产与代码分包阶段的优化项。
