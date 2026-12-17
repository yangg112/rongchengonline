# 蓉城Online 项目分层与目录约定

## 目标

项目采用 pnpm monorepo 和模块化单体。客户端、服务端、共享协议和部署文件各有边界，服务端按玩家、外卖、经济、载具和世界状态等业务模块组织。目录用来表达职责，不要求第一阶段提前创建尚未使用的子系统。

## 目录结构

```text
apps/
  client/
    src/
      app/                 客户端组合入口与生命周期
      controls/            键鼠输入到游戏动作的映射
      network/             Colyseus 连接、房间状态订阅与命令发送
      renderer/            Three.js 场景、相机、模型与视觉表现
      simulation/          客户端预测与不可持久化的玩家移动状态
      ui/                  DOM HUD、菜单、背包、订单与弹窗
      main.ts              浏览器入口
  server/
    src/
      features/
        delivery/          外卖订单与结算服务
        economy/           蓉币账本、奖励和消费规则
        players/           游客身份、角色资料与玩家状态
        vehicles/          载具状态、租赁、维修与升级
        world/             服务端权威移动与城市边界
      persistence/         PostgreSQL 仓储、迁移与事务边界
      rooms/               Colyseus 城市房间与网络命令适配
      game-server.ts       房间和路由装配
      index.ts             服务端启动入口
      health.ts            健康端点测试辅助
packages/
  shared/
    src/
      city-map.ts           片区地图展示配置
      delivery.ts           外卖与网络协议类型
      index.ts              共享模块导出
  game-core/
    src/                   预留的纯逻辑共享包，当前尚无运行时代码
  config/
    src/                   预留的公开配置包，当前尚无运行时代码
infra/                     Docker Compose、反向代理、备份和部署配置
assets/                    源美术资源、资源清单与导入说明
tools/                     资源检查、测试数据和开发辅助脚本
docs/                      设计、架构与实施计划
```

目录名称遵循现有仓库的 `apps/`、`packages/` 工作区。源码使用 TypeScript。资源源文件由根目录 `assets/` 统一管理，避免维护两份资产目录。

## 依赖方向

- `apps/client` 可以依赖 `packages/shared`、`packages/game-core` 和公开的 `packages/config`。
- `apps/server` 可以依赖共享协议及纯逻辑包。客户端不能依赖服务端实现。
- `apps/server/src/rooms` 负责验证网络边界并转交业务命令，不直接实现奖励、扣款或订单规则。
- 订单、经济、玩家和载具模块拥有各自的业务规则。模块之间通过显式服务接口协作，避免共享可随意写入的全局状态。
- `persistence` 由服务端业务流程调用。蓉币余额变化和账本流水在同一个 PostgreSQL 事务中提交。
- `renderer` 只消费客户端视图状态，不持有权威游戏状态。渲染对象不能作为存档或经济计算的数据源。

```text
DOM UI / Controls ──动作──> Client Network ──命令──> Colyseus Room
      ▲                         │                         │
      └────视图状态──────────────┘                         ▼
                                                Server Feature Modules
                                                │                 │
                                                ▼                 ▼
                                          PostgreSQL          Redis
```

## 权威状态与配置

服务端是玩家位置合法性、订单完成、蓉币奖励和载具资产变更的最终裁决方。客户端允许预测输入和播放动画，但提交的结果必须由服务端重新校验。

`packages/shared` 与 `packages/config` 只放可以下发给浏览器的协议、常量和展示配置。奖励金额、租金、掉落和购买成本属于服务端权威规则，保存在对应的 `apps/server/src/features/*` 模块中。这样不会因为客户端共享包可被下载，就把经济规则的最终判定交给客户端。

`packages/game-core` 仅容纳无副作用且适合客户端和服务端共同使用的通用逻辑，例如坐标变换或插值。订单奖励、余额校验、商店结算等逻辑不放入此包。

## 成都地图与场景分层

`packages/shared/src/city-map.ts` 保存 12 个片区的公共展示配置，包含示意地图坐标、片区中心方向、开放阶段、地标和交通占位信息。浏览器示意图根据这份配置绘制片区按钮，当前位置只会匹配春熙路一期范围。交通入口保持禁用状态，方向牌和未来交通计划不会被显示成可用传送。

`apps/client/src/renderer/city-scene.ts` 负责春熙路内的可玩场景。`apps/client/src/renderer/city-horizon.ts` 根据片区中心方向放置熊猫基地、青城山和 339 的低模意象，每个远景作为独立合并网格参与视锥剔除。全域地图的其他片区暂不加载精细场景，锁定状态由共享配置和手机地图共同呈现。

片区坐标与场景远景之间的方向关系由客户端测试覆盖。地图 UI 的桌面和窄屏布局、锁定状态及当前位置通过浏览器回归检查。

## 第一阶段的实施边界

先建立客户端入口、一个城市房间、游客角色、订单、经济和基础载具模块。`scheduler` 在出现离线结算或周期性业务时再实现。好友、店铺经营、UGC 和其他后续系统不因目录预留而提前开发。

每个业务模块保持可独立阅读和测试。新增目录前先确认存在独立职责和调用边界，避免把小型原型拆成大量空文件或服务。
