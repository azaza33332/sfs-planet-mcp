---
name: sfs-planet-config
description: 从一句话需求做一颗能进 SFS 1.6 的星球、或一个星系包时读这个：先定半径/大气/贴图，按顺序改字段、算地形预算、出包并验收。配合 sfs-planet MCP 使用；贴图裁法见 sfs-planet-texture，高度图 LUT 见 sfs-planet-heightmap。
---

# SFS 星球配置流程（从需求到能进游戏的包）

## 这份流程管什么

管**顺序和判据**：先定什么、按什么顺序改、每步拿什么验收。
字段的类型/单位/默认值/枚举**不抄在这里**——用 `get_schema()`（默认索引）或 `get_schema(page=.. / fields=[..])` 现查，避免两份说法打架。

| 问题 | 去哪 |
|---|---|
| 字段怎么写、默认值多少 | `get_schema()` |
| 为什么是这个规则、原版实测 | `guide_search("关键词")` |
| 贴图怎么裁、cutout 取多少 | `skills/sfs-planet-texture/SKILL.md` |
| 自定义高度图 LUT | `skills/sfs-planet-heightmap/SKILL.md` |

## 第 0 步：先读一屏

第一次上手先 `orientation()`：包目录、必知规则、每条规则去哪查。本流程假定你已经知道这五条：

1. 配置值 = 真实值 ÷ 20（Realistic 难度 ×20）。
2. 轨道远拱点必须落在母天体 SOI 内。
3. 根节点恒星不写 `ORBIT_DATA`。
4. 贴图放包的 `Texture Data/`，配置里写文件名（去扩展名）。
5. 地形单层坡度 >1，进游戏就是锯齿。

## 第 1 步：先定三件事

动手前把这三件定下来，后面所有字段都围着它们转：

| 要定的 | 影响什么 | 怎么定 |
|---|---|---|
| **真实半径**（米） | 配置半径、难度缩放、地形预算、SOI | 有实测用实测；没有就用同类天体的量级，并告诉用户这是估计 |
| **有没有大气** | 要不要 `ATMOSPHERE_PHYSICS_DATA` / `VISUALS.GRADIENT` / `FRONT_CLOUDS_DATA` | 有大气才写；没有就整段不写（不是填 0） |
| **贴图从哪来** | 配置里的贴图名、包里要不要带文件 | 原版名 / 自己裁 / `render_texture` 程序化，三选一 |

半径与难度缩放的对应（配置口径）：

| 真实半径 | `radiusDifficultyScale` | 配置半径 |
|---|---|---|
| < 15 km | `{1,1,1}`（锁定，小天体故意不缩） | 真实值 |
| 15–200 km | `{1,2,11}` | 真实 ÷ 20 |
| ≥ 200 km | 留空 `{}`（引擎默认 ×1/×2/×20） | 真实 ÷ 20 |

留空不等于 1/1/1；写错这一项，Normal 难度下整颗星的大小就是错的。

## 第 2 步：拿底子，只交差异

```
apply_preset(name="月球")            # 或 "自定义" 空白模板
build(preset="月球", state={...})     # state 只写要改的键
```

- 不要从零拼 JSON：预设里已经有 100 多个键的正确默认值。
- `build` 返回 `errors` / `warnings` / `issues`；`errors` 非空时 `save` 会拒写，先按提示改。
- 想知道自己改了什么：`build` 的 `state_diff`，或 `compare(a="月球", b="我的月球")`。

## 第 3 步：按这个顺序改字段

后面的校验依赖前面的值，顺序反了会白改：

1. **`BASE_DATA`**：半径、重力、星图颜色。
2. **`ORBIT_DATA`**：父天体、半长轴、偏心率、近心点幅角、`multiplierSOI`。
3. **大气**：物理段 → 视觉段 → 云（有才写）。
4. **地形**：公式、贴图、`flatZones`、岩石。
5. **水 / 星环 / 后处理**：按需。
6. **`LANDMARKS`**：最后填，避免前面改半径后白算。

`LANDMARKS` 用度，`flatZones.angle` 用弧度；这两个单位别混。

## 第 4 步：地形四件事

1. **拿推荐值**：`recommend_terrain(radius)` 或 `suggest_terrain_lines(radius)`；基底层第 2 位 = 行星周长 `2πR`。
2. **总量**：所有层振幅之和 ≤ 该难度半径的 10%。
3. **单层坡度** = 振幅 × LUT 陡度 ÷ 平铺尺寸，**必须 ≤ 1**；原版细节层最陡 2.1，常规卫星多在 0.5 以下。
4. **看特写**：`render_preview(preset=.., state=.., span=5)`，`info.max_slope > 1` 就是锯齿；圆盘图看不出细层问题。

不要自己编 `AddHeightMap` 的内置表名；内置 LUT 清单在 schema 里。自定义 LUT 的写法和扩展名见 `sfs-planet-heightmap`。

## 第 5 步：贴图

三选一：

| 来源 | 做法 | 注意 |
|---|---|---|
| 游戏原版 | 配置里写 `resource_lists.PLANET` 里的名字 | 只用于复刻原版；名字必须一字不差 |
| 自己裁图 | 按 `sfs-planet-texture` 的裁图流程 | 方图、球盘顶满、圆外不透明 |
| 程序化 | `texture_types()` → `render_texture(type=.., seed=..)` | 只有 16 类小行星/彗星/矮行星/岩石行星；返回的 `config` 直接塞 `build(state=...)` |

硬约束：`planetTextureCutout` 圆必须整个落在实体内（圆球取 0.99）；贴图放 `Texture Data/`。
名字查不到时游戏渲染成 1×1 黑图，整颗全黑——先跑 `audit_pack`。

**不要拿原版预设只换轨道/名字当新天体。** 用户说"随便做几个"也不是这个意思：原版贴图辨识度很高，
而且与母体强绑定，一眼能看出来源、观感廉价。新天体至少改 `BASE_DATA`（半径/重力/星图颜色）和外观；
确实要复刻原版，就在交付里明确写"复刻"。

## 第 6 步：轨道与出生点

- SOI = 半长轴 × (自身质量 ÷ 母天体质量)^0.4 × `multiplierSOI`；质量 = 重力 × 半径²。
- 用 `orbit_calc(semi_major_axis=.., eccentricity=.., parent=..)` 一次算近远拱点、周期、母 SOI 和远拱点是否越界。
- 根节点恒星严禁 `ORBIT_DATA`；绕主星转的伴星是普通天体，照常带轨道。
- **一个包只能有一个根节点**（没有 `ORBIT_DATA` 的天体）。多恒星系：留一颗当根，其余恒星作为普通天体带 `ORBIT_DATA`、`parent=根`、半长轴放到很远，让它们绕根公转；两个无轨道恒星游戏虽能加载，但会叠在同一位置。`save(pack=...)` 会直接拒绝多根包；确实要做重叠演示才传 `allow_multiple_roots=true`。
- 出生点 `Space_Center_Data.address` 必须是**本包** `Planet Data/` 里的天体名；`includeDefaultPlanets=false` 时包里没有原版 Earth。`save(...)` 不传 `space_center` 会自动挑一颗包内可着陆天体。

## 第 7 步：出包与验收

```
save(folder="我的星系", pack=[{name, preset, state}, ...])
audit_pack(folder="我的星系")          # 逐颗 validate、缺父天体、贴图、SOI、残留文件
render_system_map(system="我的星系")    # 结构：轨道、两级层级、虚拟恒星
contact_sheet(folder="我的星系")        # 外观：一张拼图扫形状
lookup_planet(name="..", pack="我的星系")  # 单颗紧凑摘要
```

验收清单：

- [ ] `build` / `audit_pack` 没有 `errors`。
- [ ] 每颗的贴图名都能在包的 `Texture Data/` 或内置清单里查到。
- [ ] 远拱点都在母 SOI 内；根恒星没有轨道段。
- [ ] 出生点指向包内天体。
- [ ] 地形最陡层坡度 ≤1（`render_preview` 特写确认）。
- [ ] 星图颜色 `mapColor` 合理，没有靠滤镜硬染。

## 常见失败对照

| 现象 | 多半是 | 先查 |
|---|---|---|
| 整颗全黑 | 贴图名错 / 文件不在 `Texture Data/` | `audit_pack` |
| 满屏锯齿 | 细节层坡度 >1 | `render_preview(span=5)` 的 `max_slope` |
| 轨道飞出 SOI | 远拱点 > 母 SOI | `orbit_calc` |
| 能加载但出生点黑屏 | `address` 指向包外天体 | `Space_Center_Data.txt` |
| 颜色发灰/发蓝 | 用 `POST_PROCESSING` 染色 | 改 `mapColor`；滤镜只动 0.85–1.11 |
| 游戏报找不到高度图 | `AddHeightMap` 写短名 | 自定义 LUT 要带 `.txt` |
| 卫星在星系图上消失 | 只画两级 / 父天体不在包 | `render_system_map` 的 `info.errors` |
| 改了半天的键没生效 | 键名不在 schema / 写进了错误层级 | `get_schema(fields=[...])` |

## 边界

- 不编实测值：数据集里没有就说没有，用同类天体的量级时明确标注“估计”。
- 观感（好不好看、手感如何）由用户拍板；你只保证格式、比例和校验通过。
- 滤镜宁可不加；它会把整颗星的颜色改掉，正确做法通常是 `mapColor`。
- 一次只改一处，改完看预览再谈下一处。
- 上下文被压缩后用 `session_status()` 问自己做到哪了，不要凭记忆重做。
