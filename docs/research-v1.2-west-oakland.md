# 研究路线 V1.2：West Oakland 地图导入

开发样例选取 Oakland 的 7th Street 与 Wood Street 一带。输入取自 OSMnx 保留的 OpenStreetMap 历史提取文件，归档中最新要素时间为 2016-07-12 UTC。它提供真实地图历史几何。实验中的基站、车辆、时间、材料、缺失高度与无线结果均为仿真假设或计算。 [地图来源](https://github.com/gboeing/osmnx/blob/main/tests/input_data/West-Oakland.osm.bz2) · [OpenStreetMap 许可与归属](https://www.openstreetmap.org/copyright)

## 冻结配置与验收

- 坐标原点取 7th Street OSM way `202455449` 的第一个节点。原始经纬度以 WGS84 度记录，转到同一局部东、北坐标，地面视为 Z = 0。独立参考采用 WGS84 曲率半径的局部微分近似，验收要求原点、站点参考和两处轨迹点不共线，且每个投影差值 ≤ 0.1 m。这是软件转换对照，地图位置误差需要从独立实地参考另行估计。 [局部坐标转换说明](https://proj.org/en/stable/operations/conversions/topocentric.html)
- 车辆以 10 m/s 沿 `202455449` 的前四个中心线节点行驶，RX 高度 2 m。TX 位于 8th Street way `250665456` 的首节点、高度 6 m。所有点运行相同的 3 GHz、30 dBm、各向同性 V 极化配置。道路点 0 预期有直射，点 3 预期受遮挡。用建筑多边形与几何射线相交核对直射状态，并在真实 CUDA 求解中按路径长度复算绝对时延，容差为 0.02 ns。
- 首版保留场景中心约 200 m 内带闭合外环的建筑 ways。仅当原始面积达到凸包面积的 90% 时使用其凸包投影并挤出。带内洞或关系的建筑及超出约束的轮廓暂不纳入。高度 tag 可解读为正米值时直接采用，只有有效层数时使用每层 3 m，其余使用 9 m 假设。场景保留每栋建筑的几何和高度来源，报告缺失原始高度标签比例。地图预览与 RT 采用同一份建筑及轨迹坐标。

## 复算结果

纳入 12 栋建筑，四个控制点的最大软件转换差值为 0.000785 m。12 栋均无直接高度标签，其中 1 栋采用地图楼层数换算，11 栋采用假设高度。四个车辆样本的 CUDA 直射状态为 `[true, true, true, false]`，与多边形几何判断一致。沿现有中心线构造车辆位置与采样时刻。地图原始定位、建筑高度和地面平坦假设仍需独立数据检验。

```powershell
.\.venv-rt\Scripts\python.exe -m backend.verify_oakland_map --output docs/research-v1.2-west-oakland.json --svg frontend/public/research/west-oakland-v1.2.svg
```

[带来源的经纬度输入](../examples/west-oakland/source.json) · [原始求解记录](research-v1.2-west-oakland.json) · [地图与路径预览](../frontend/public/research/west-oakland-v1.2.svg)
