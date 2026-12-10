---
name: sfs-planet-heightmap
description: 给 SFS 1.6 做自定义高度图（1D 环形 LUT）时读这个：格式、必须带扩展名、闭环与坡度红线；完整参数与实测查指南。生成或替换地形 LUT 时先看这里。
---

# 高度图触发卡

## 一句话

高度图是**一维环形 LUT**；公式里写**完整文件名 + 扩展名**（`HmTestA.txt`），不是短名。
短名只查游戏内置表（`Perlin` / `Craters`…），自定义文件永远命中不了——游戏报「无法找到高度图」。

## 四条硬约束

| 项 | 要求 |
|---|---|
| 格式 | `.txt`（JSON `{"points":[...]}`）或 `.png/.jpg/.jpeg`（按 **alpha** 通道解码）；`.json` / `.tga` 不认 |
| 位置 | `<包>/Heightmap Data/`（与 `Planet Data/` 同级）；文件名区分大小写 |
| 闭环 | **首点 = 末点**（游戏周期 = 点数−1）；不闭合会在接缝处跳变 |
| 预算 | 振幅合计 ≤ 该难度半径 10%；单层坡度 = 振幅 × LUT 陡度 ÷ 平铺尺寸 ≤ 1 |

点数任意 ≥2（原版 17~2000，常用 501）；数值 0~1 常见，负值 = 凹陷。

## 四步

1. **生成 LUT**：501 点、首尾相等，数值落在 0~1（或 ±1）。
2. **写文件**：`Heightmap Data/HmTestA.txt`，内容 `{"points":[...]}`。
3. **写公式**：`OUTPUT = AddHeightMap(HmTestA.txt, 2πR, 振幅)`；形状层平铺 = 行星周长，细节层 = 周长 ÷ 10~20。
4. **验证**：`validate(data)` 无「无法找到高度图」类警告；`render_preview` 看剖面。

## 常见错法

| 错法 | 结果 | 改法 |
|---|---|---|
| 公式写短名 `HmTestA` | 游戏报「无法找到高度图」 | 写 `HmTestA.txt` |
| 文件放 `Texture Data/` 或包根 | 找不到 / 被当贴图报错 | 移到 `Heightmap Data/` |
| `.json` / `.tga` | `heightmap format invalid` | 改 `.txt` 或 `.png` |
| 首尾不等 | 绕一圈接缝跳变 | 令末点 = 首点 |
| 振幅太大 / 平铺太小 | 一排锯齿 | 降振幅或加大平铺 |
| PNG 没有 alpha | LUT 全 0/255，地形平 | 用 RGBA，alpha 存高度 |

## 详细口径（别在这里抄第二份）

- 格式/扩展名/闭环/DFS 全集：`guide_search("AddHeightMap 扩展名")`
- 字段语义：`get_schema(fields=["TERRAIN_DATA.terrainFormulaDifficulties"])`
- 地形推荐：`suggest_terrain_lines(radius)`；出包：`save(folder=..)` 会把公式引用的自定义 LUT 随包复制
- 程序化贴图顺带出 LUT：`render_texture(..., bake_lut=true)` 写 `<名>.txt` / `_Hard` / `_Realistic`，公式带 `.txt`

## 边界

规则保证「能被找到、不坏」，**不保证好看**；手感/观感让用户看预览拍板。
