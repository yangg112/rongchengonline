# L1 城市体块沙盘

## 范围和来源

脚本 `scripts/blender/build-city-massing.py` 读取锁定的 `data/processed/chengdu-core-v8/` 分层 JSON，使用天府广场原点的游戏坐标，生成核心范围 `[-190,-210,245,245]`。道路只纳入地面或桥上的 arterial、secondary、tertiary 线，建筑体块从道路缓冲中退让，避免沙盘视图把道路吞掉。

## 本次统计

| 层 | 数量 | 规则 |
| --- | ---: | --- |
| 建筑体块 | 6,934 | 轮廓保留，按位置、面积和已锁定地标分配高度 |
| 低层 | 6,205 | 普通街坊，最高约 12 m |
| 中层 | 727 | 中心和商业街区，约 13–27 m |
| 高层 | 0 | 当前核心窗口没有单独的 28 m 以上普通高层 |
| 地标 | 2 | 四川科技馆约 29 m，成都体育中心约 23 m |
| 道路 | 549 | 主、次、三级道路中心线及游戏路宽 |
| 公园 | 92 | v8 公园面，独立绿色材质 |
| GLB | 1,506,208 B | Meshopt 压缩，7 个共享材质槽 |

俯瞰图显示整体道路骨架、府河/南河方向、公园和街坊密度。斜视图用正交斜视检查道路净空、建筑高度层级和天际线。图像与 GLB 保留在本地输出或公开资产目录，私有街拍不会进入其中。

## Blender 复现

```powershell
& E:/blender.exe -b --factory-startup --python-exit-code 1 --python scripts/blender/build-city-massing.py -- --deps work/map-geometry --review outputs/chengdu-v8-slice-v3
```

L1 体块只承担总规沙盘用途。沿路线的太古里、春熙路和天府广场仍由 L2 模块替换，保留灰瓦、玻璃盒子、底商、柱廊、椭圆屋顶和街道道具等精修外形。
