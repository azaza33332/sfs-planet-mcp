# SFS 星球配置 MCP（离线）

给 agent 用的本地 MCP 服务：生成 / 校验 / 出包 SFS 1.6 星球配置，纯离线。

## 依赖

- **Python 3.10+**（必需）
- **Pillow**（可选，只有出 PNG 预览图才需要）

不需要 Node.js，也不需要联网。

## 安装

解压后进入本文件夹，执行：

    python -m pip install .
    # 需要出图再加：
    python -m pip install ".[render]"
    # 程序化贴图（16 类）再加：
    python -m pip install ".[texturegen]"

Windows 如果 `python` 不是 3.10+，改用 `py -3.11 -m pip install .`。

## 接到 agent

在 agent 的 MCP 配置里加一个 stdio 服务：

    command: sfs-planet-mcp
    args: []

有些客户端用 JSON，格式类似：

    {
      "mcpServers": {
        "sfs-planet": {
          "command": "sfs-planet-mcp",
          "args": []
        }
      }
    }

## 附带的手册（skills/）

包内 `skills/` 有三份给 agent 的任务手册：

- `sfs-planet-config`：从需求到出包的主流程、字段修改顺序、地形预算与验收清单。
- `sfs-planet-texture`：贴图怎么裁、cutout 取多少、怎么验收；以及 MCP 程序化生成 16 类。
- `sfs-planet-heightmap`：自定义高度图 LUT 的格式，以及**公式里必须带扩展名**。

- 客户端支持 `skills/` 目录：把对应文件夹整个拷到客户端的 skills 目录（格式就是 `skills/<名字>/SKILL.md`）。
- 客户端不支持：让 agent 直接读 `SKILL.md`，或在对话里贴它的内容。
- 也可以不装手册，让 agent 调 `guide_search("贴图制作")` / `guide_search("高度图 扩展名")`。

## 不安装也能用

在本文件夹里直接启动：

    python -m sfs_generator.mcp_server

agent 配置写：

    command: python
    args: ["-m", "sfs_generator.mcp_server"]
    cwd: 本文件夹的绝对路径

## 装好后的检查

让 agent 调用 `orientation()`。能返回包结构、必知规则和工具索引就通了。
再做贴图时，让 agent 调 `guide_search("贴图制作")`，能返回「裁图六步」那节就说明指南已装好。
程序化贴图让 agent 调 `texture_types()`，能回 16 个 key 就说明装了 numpy/Pillow。
如果出图工具报缺 Pillow，再执行 `python -m pip install pillow`。

## 公开版限制

公开包不包含作者自用的研究数据集，以下 4 个工具不会出现在工具列表里：

- `stats`（数据覆盖率）
- `build_pack`（整包生成）
- `verify_realism`（上游对账）
- `suggest_landmarks`（IAU 地名生成）

其余 27 个工具（配置、校验、出包、预览、体检、星环、大气、贴图、换算）正常。

## 说明

- 纯本地、零网络；预设、高度图、字段表都在包内。
- 原版预设与地形 LUT 取自游戏安装目录自带的 `Custom Solar Systems/Example`
  参考包，版权归游戏作者，仅用于格式兼容；不在本包许可证范围内。
- 这是给电脑上的 agent 用的；手机收到 zip 只负责转存/转发。
