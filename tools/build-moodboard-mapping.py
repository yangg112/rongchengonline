import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "references/private/moodboard/成都核心区3D建模参考街拍_全方位扩展版"
CSV_PATH = SOURCE / "参考图清单.csv"
OUT = ROOT / "docs/moodboard-mapping.md"

GROUPS = {
    "01_天府广场本体": ("天府广场公共空间", "广场铺装、双鱼/中轴、下沉空间、圆盘雕塑、玻璃顶棚", "tianfu-square, plaza paving, sun-bird sculpture, water and canopy"),
    "02_四川科技馆": ("四川科技馆", "米黄主体、红褐柱廊、深色窗带、入口台阶", "science museum body, column arcade, stairs and glazing"),
    "03_成都博物馆": ("天府广场周边公共建筑", "铜金折面、绿色玻璃中庭、斜切屋顶和入口体块", "public-building massing module and facade material"),
    "04_四川美术馆": ("天府广场周边公共建筑", "米白石材、三角玻璃楔、入口雨棚、横向分缝", "public-building wedge and material module"),
    "05_四川省图书馆": ("天府广场周边公共建筑", "对称格栅楼、层叠深灰挑檐、中央玻璃连接体", "library massing, roof stack and central glass"),
    "06_成都体育中心": ("成都体育中心", "灰白椭圆屋盖、看台碗状体量、放射肋和入口平台", "stadium oval roof, ribs and bowl volume"),
    "07_太古里水景与大慈寺": ("太古里与大慈寺", "灰瓦坡屋顶、木格栅、玻璃盒子、水池驳岸、退台和屋檐", "taikoo-street modules, water edge and temple-adjacent low-rise"),
    "08_春熙路IFS与熊猫": ("春熙路与 IFS", "连片商业楼、玻璃幕墙、底商、熊猫附着立面、城市天际线", "chunxi commercial modules, panda silhouette and skyline"),
    "09_宽窄巷子院落与俯瞰": ("宽窄巷子", "青砖院墙、灰瓦门头、木门、窄巷和院落格网", "kuanzhai gate, courtyard wall and paving"),
    "10_人民公园湖景与门楼": ("人民公园与茶馆", "湖岸、树荫、门楼、竹椅木桌、低层亭廊", "park edge, tea terrace, trees and gate"),
    "11_街道设施与铺装": ("街道设施与铺装", "人行道砖缝、路缘、路灯、长椅、垃圾桶、无障碍和树池", "street furniture, road section and paving texture"),
    "12_地铁站与出入口": ("交通入口", "地铁出入口体量、导向牌、雨棚和开放人行空间", "transport entrance placeholder and sign module"),
    "13_外卖骑手与电摩": ("骑手与电摩", "头盔、骑手服、外卖箱、车轮、车把、后视镜和骑行姿态", "rider/scooter GLB and animation proportions"),
    "14_街区半俯拍与屋顶": ("街区与屋顶", "沿街屋顶坡向、层高过渡、连续街坊、玻璃高层背景", "chunk skyline, LOD heights and roof orientation"),
    "15_锦江沿线_安顺廊桥望江楼339": ("锦江与远景", "河岸、桥、廊桥、滨水绿带、望江楼意象和 339 远景", "river edge, bridge and far skyline silhouette"),
    "16_古建人文_锦里文殊院青羊宫杜甫草堂": ("成都古建意象", "川西灰瓦、院墙、牌楼、木构和园林门洞", "heritage low-rise kit for locked/remote districts"),
    "17_网上南宁全方位参考": ("通用构图与性能参考", "低模可读性、雾、天空、构图、LOD 和信息层级", "atmosphere and performance study only, no visual copying"),
}

def md(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()

rows = []
with CSV_PATH.open(encoding="utf-8-sig", newline="") as handle:
    rows.extend(csv.DictReader(handle))

lines = [
    "# 全方位扩展街拍参考映射",
    "",
    "本文件由 `tools/build-moodboard-mapping.py` 从私有参考包的 `参考图清单.csv` 生成。扩展包共 17 类、112 张分类照片，根目录另有 2 张 contact sheet。原图、清单和本地并排图均被 `.gitignore` 忽略，不进入 `public/`、构建或首包。",
    "",
    "## 使用边界",
    "",
    "- 参考图只提取比例、轮廓、材质、道具和光影关系。手机广角只校正材质与细节，建筑轮廓以正立面、半俯拍和 v8 平面数据为准。",
    "- 带水印、真实店招或平台箱标的图只读结构，建模使用虚构店招和原创剪影。第 17 类只观察雾、天空、镜头和 LOD，不复刻外观、UI 或内容。",
    "- 各表中的 `GLB/运行时落点` 是实施映射。阶段 L1 先生成城市体块沙盘，L2 再替换同一占地上的精修模块。",
    "",
    "## 分类映射",
    "",
    "| 分类 | 参考数量 | 必须复刻要素 | GLB/材质/道具落点 |",
    "| --- | ---: | --- | --- |",
]

counts = {}
for row in rows:
    counts[row["Folder"]] = counts.get(row["Folder"], 0) + 1
for folder, (category, features, landing) in GROUPS.items():
    lines.append(f"| {category}（{folder}） | {counts.get(folder, 0)} | {features} | `{landing}` |")

lines += ["", "## 逐张要素和实施映射", ""]
for folder, (category, features, landing) in GROUPS.items():
    lines += [f"### {category} · {folder}", "", f"共同目标为 {features}。运行时落点为 `{landing}`。", "", "| 文件 | 清单中的可提取要素 | 处理决定 |", "| --- | --- | --- |"]
    group_rows = [row for row in rows if row["Folder"] == folder]
    for row in group_rows:
        feature = row.get("Feature", "").strip()
        status = row.get("Status", "").strip()
        decision = "按轮廓与比例建模"
        if "水印" in feature or status.lower() not in ("ok", ""):
            decision = "仅读结构，禁止复制图中文字和水印"
        if folder == "17_网上南宁全方位参考":
            decision = "仅作天空、雾、低模可读性和性能参考"
        lines.append(f"| `{md(row['File'])}` | {md(feature)} | {decision} |")
    lines.append("")

lines += [
    "## 当前实施顺序",
    "",
    "1. L1 用 v8 建筑轮廓、道路、水系、公园和地标锚点生成按高度分级的体块沙盘。",
    "2. 太古里样街优先替换为灰瓦坡顶、木格栅、玻璃盒子、连续底商、暖橱窗、水景驳岸和树池。",
    "3. 春熙路接入连续底商、雨棚、窗带、竖向灯箱和固定立面的原创熊猫体块。",
    "4. 天府广场路线接入对称铺装、科技馆柱廊和体育中心椭圆屋盖。",
    "5. 宽窄巷子、人民公园、锦江及 339 只在当前路线需要的远景与入口位置接入。",
]
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"wrote {OUT} with {len(rows)} CSV rows")
