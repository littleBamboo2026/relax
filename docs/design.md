# relax 项目设计文档

版本：v1.0 · 状态：已评审，作为开发与测试的依据

## 1. 项目目标

做一栋**度假小别墅的 3D 拆解图**，并且它是一个能真正跑起来的工程：

- 别墅形态：**3 层、6 个房间、3 个阳台，前后院都有草坪和植物**。
- **拆解**：整栋可以拆开，每个房间也可以单独拆开，看到里面的陈设。
- **季节**：前端可以切换春/夏/秋/冬。
- **温度**：每个房间显示温度情况。
- **舒适度**：用**保暖程度**来体现，同时把**通风设计**也计入舒适度。
- **数据库**：SQLite。
- 配套：**开发文档**与**测试文档**，用测试文档检验开发效果。
- 过程：每个阶段单独提交到 GitHub 仓库 `littleBamboo2026/relax`。

### 非目标

- 不做可用于建筑节能认证的精确能耗计算（模型是简化的稳态模型，见 §6）。
- 不做登录、多用户、权限。
- 不做在线拖拽编辑陈设；只提供"改造模拟"参数覆盖（见 §6.6）。

## 2. 用户故事

| 编号 | 故事 | 验收 |
|---|---|---|
| US1 | 我想一眼看到整栋别墅的 3D 样子 | 打开页面即渲染 3 层别墅、3 阳台、前后院草坪与植物 |
| US2 | 我想把它拆开看 | 拆解滑块 0→100%：楼层分离、房间外移、墙体滑出、顶板抬起 |
| US3 | 我想单独拆开某个房间看陈设 | 点击房间 → 选中；"拆开此房间"→ 其余淡出，本房间墙与顶板抬起，家具可见并带标签 |
| US4 | 我想切换季节 | 季节选择器切换后，温度/舒适度数据与植被配色同步变化 |
| US5 | 我想看每个房间的温度和舒适度 | 房间按指标着色；面板显示室内温度、保暖分、通风分、综合舒适度 |
| US6 | 我想知道改造有没有用 | 面板里调保温/开窗/新风参数，实时重算并对比 |
| US7 | 设备不支持 WebGL 也能用 | 自动降级为 2D 平面拆解图，功能不缺失 |

## 3. 系统架构

```
浏览器
  ├─ index.html + app.js（状态、面板、季节/指标切换）
  ├─ scene3d.js（Three.js：建模、拆解、拾取、标签）  ← 有 WebGL 时
  └─ plan2d.js（SVG 平面拆解图）                    ← 无 WebGL 时降级
        │  fetch JSON
        ▼
Python 标准库 HTTP 服务（backend/server.py）
  ├─ api.py     路由与参数校验
  ├─ comfort.py 温度 / 保暖 / 通风 / 舒适度模型
  ├─ seed.py    别墅、陈设、植物、季节的种子数据
  └─ db.py      SQLite 连接与 schema
        ▼
   data/relax.db（SQLite，首次启动自动建库并灌入种子数据）
```

### 技术选型理由

| 选择 | 理由 |
|---|---|
| 后端只用 Python 标准库（`http.server` + `sqlite3` + `json`） | 零依赖，`python3 -m backend.server` 就能跑，不需要 pip/虚拟环境 |
| 前端 Three.js **本地 vendored** | 离线可用，不依赖 CDN；版本固定 |
| 2D 降级用 SVG | 无 WebGL 环境（无头浏览器、远程桌面）仍可完整使用，也便于自动化测试 |
| 测试用 `unittest` | 标准库自带，`python3 -m unittest` 即可运行 |

## 4. 别墅几何与布局

坐标单位为米。**X** 为东西向（宽），**Z** 为南北向（进深，+Z 为南/正面），**Y** 向上。
别墅主体占地 `x ∈ [-5, 5]`、`z ∈ [-4, 4]`，层高 3.0 m。

### 楼层

| level | 名称 | base_y | 层高 |
|---|---|---|---|
| 1 | 一层 | 0.0 | 3.0 |
| 2 | 二层 | 3.0 | 3.0 |
| 3 | 三层 | 6.0 | 3.0 |

### 房间（6 个，每层 2 个，每个 5 × 8 = 40 m²）

| id | 楼层 | 名称 | x | z | 宽 w | 深 d | 面积 |
|---|---|---|---|---|---|---|---|
| living | 1 | 客厅 | -5 | -4 | 5 | 8 | 40 |
| kitchen | 1 | 厨房 | 0 | -4 | 5 | 8 | 40 |
| master | 2 | 主卧 | -5 | -4 | 5 | 8 | 40 |
| guest | 2 | 次卧 | 0 | -4 | 5 | 8 | 40 |
| study | 3 | 书房 | -5 | -4 | 5 | 8 | 40 |
| sunroom | 3 | 阳光房 | 0 | -4 | 5 | 8 | 40 |

### 阳台（3 个）

| id | 楼层 | 名称 | 朝向 | x | z | 宽 | 深 |
|---|---|---|---|---|---|---|---|
| balcony_master | 2 | 主卧阳台 | 南（正面） | -5 | 4 | 5 | 1.8 |
| balcony_guest | 2 | 次卧阳台 | 北（背面） | 0 | -5.8 | 5 | 1.8 |
| balcony_sunroom | 3 | 阳光房阳台 | 南（正面） | 0 | 4 | 5 | 1.8 |

### 院子（2 个）

| id | 名称 | x | z | 宽 | 深 | 内容 |
|---|---|---|---|---|---|---|
| yard_front | 前院 | -10 | 5.8 | 20 | 8.2 | 草坪、入户小径、乔木 3、灌木 4、花 6 |
| yard_back | 后院 | -10 | -14 | 20 | 8.2 | 草坪、乔木 3、灌木 4、花 4 |

## 5. 数据模型（SQLite）

```
floors(id, level, name, base_y, height)
rooms(id, floor_id, name, name_en, room_type, x, z, w, d, area,
      wall_u, glazing, window_area, roof_exposed, roof_u,
      ground_contact, floor_u, internal_gain_w, occupancy)
ventilation(room_id PK, window_openable_area, door_area, mech_ach,
            cross_vent, heat_recovery, notes)
balconies(id, floor_id, name, orientation, x, z, w, d)
yards(id, name, x, z, w, d)
plants(id, yard_id, name, kind, x, z, height, canopy_radius, color, bloom_season)
furnishings(id, room_id NULL, balcony_id NULL, name, category,
            x, y, z, w, h, d, color, rotation_y)
glazing_types(id, u_value, shgc, label)
seasons(id, name, name_en, outdoor_temp_c, humidity, solar_w_m2, wind_mps,
        comfort_min_c, comfort_max_c, window_open_ratio, solar_shading,
        vent_ach_min, vent_ach_max)
```

约束与约定：

- `rooms.area = w * d`（由种子数据保证，测试会校验）。
- `furnishings` 恰属于一个房间**或**一个阳台（`CHECK` 约束），坐标为**房间局部坐标**（原点在房间最小角，y 为离楼板高度），必须落在所属空间内（测试校验）。
- `plants` 必须落在所属院子范围内（测试校验）。
- `glazing_types`：`double`(U 2.8, SHGC 0.70)、`triple`(1.8, 0.60)、`low-e`(1.5, 0.45)。
- 派生数据（温度、评分）**不落库**，每次请求实时计算，保证与参数一致。

### 房间热工与通风参数（种子数据）

| 房间 | 墙体 U | 玻璃 | 窗面积 | 屋顶外露 | 接地 | 内部发热 | 人数 | 可开窗面积 | 机械新风 ACH | 穿堂风 | 热回收 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| living | 0.35 | double | 12 | 否 | 是 | 600 W | 4 | 5.0 | 0.0 | 是 | 否 |
| kitchen | 0.35 | double | 6 | 否 | 是 | 900 W | 2 | 2.0 | 0.8 | 否 | 否 |
| master | 0.30 | double | 8 | 否 | 否 | 250 W | 2 | 3.0 | 0.5 | 是 | 是 |
| guest | 0.30 | double | 7 | 否 | 否 | 200 W | 2 | 3.0 | 0.5 | 是 | 是 |
| study | 0.28 | triple | 6 | 是 | 否 | 300 W | 1 | 2.5 | 0.4 | 是 | 是 |
| sunroom | 0.45 | triple | 16 | 是 | 否 | 150 W | 2 | 6.0 | 0.0 | 是 | 否 |

### 季节参数（种子数据）

| id | 名称 | 室外温度 | 湿度 | 太阳辐射 | 风速 | 舒适区间 | 开窗比例 | 遮阳系数 | 通风目标 ACH |
|---|---|---|---|---|---|---|---|---|---|
| spring | 春 | 16 °C | 60% | 300 W/m² | 2.5 m/s | 20–25 °C | 0.6 | 0.70 | 1.0–3.0 |
| summer | 夏 | 32 °C | 70% | 450 W/m² | 2.0 m/s | 23–27 °C | 1.0 | 0.25 | 2.0–6.0 |
| autumn | 秋 | 12 °C | 65% | 250 W/m² | 3.0 m/s | 19–24 °C | 0.4 | 0.80 | 0.8–2.5 |
| winter | 冬 | -2 °C | 50% | 150 W/m² | 3.5 m/s | 18–22 °C | 0.1 | 0.90 | 0.3–1.0 |

## 6. 舒适度模型

简化**稳态**模型：假设围护结构与通风的热损失同室内外温差成正比，室内温度取热平衡解。

### 6.1 常量

| 常量 | 值 | 含义 |
|---|---|---|
| `RHO_C` | 0.335 W/(K·m³·ACH) | 空气 ρ·c/3600（ρ=1.2 kg/m³，c=1005 J/kg·K） |
| `INFILTRATION_ACH` | 0.3 1/h | 不可关闭的缝隙渗风 |
| `K_NATURAL` | 20 | 自然通风换气系数（标定常数） |
| `CROSS_VENT_FACTOR` | 1.6 | 穿堂风加成 |
| `HEAT_RECOVERY_EFF` | 0.8 | 新风热回收效率 |
| 权重 | 温度 0.45 / 保暖 0.30 / 通风 0.25 | 综合舒适度权重 |

### 6.2 围护结构传热

```
A_wall_net = 2(w + d) * 层高 - window_area
UA_wall    = A_wall_net * wall_u
UA_window  = window_area * u_value(glazing)
UA_roof    = roof_exposed ? area * roof_u : 0
UA_floor   = ground_contact ? area * floor_u : 0
UA_env     = UA_wall + UA_window + UA_roof + UA_floor
```

### 6.3 通风

```
ach_natural = K_NATURAL * (window_openable_area * window_open_ratio / area)
              * (0.5 + 0.2 * wind_mps) * (cross_vent ? 1.6 : 1.0)
ach_mech    = mech_ach
ach_total   = ach_natural + ach_mech + INFILTRATION_ACH      # 用于空气质量评分
H_vent      = RHO_C * volume * (ach_natural + INFILTRATION_ACH
                                 + ach_mech * (1 - heat_recovery * HEAT_RECOVERY_EFF))
```

### 6.4 得热与室内温度

```
Q_int   = internal_gain_w
Q_solar = window_area * solar_w_m2 * shgc(glazing) * solar_shading(season)
H_total = UA_env + H_vent
T_in    = T_out + (Q_int + Q_solar) / H_total
```

### 6.5 评分

- **温度分**：与季节舒适区间比较，偏差 `d`（区间内为 0），
  `temp_score = 100 * exp(-(d/6)²)`。
- **保暖分**（"保暖程度"）：用围护结构单位面积传热系数 `UA_env / area`，
  0.5 W/(K·m²) 视为满分，3.0 视为 0 分，线性映射并截断到 0–100。
- **通风分**：用 `ach_total` 与季节通风目标区间比较，区间内满分，
  区间外按 `100 * d / (区间宽度 + 0.5)` 扣分，截断到 0–100。
- **综合舒适度**：`0.45 * 温度分 + 0.30 * 保暖分 + 0.25 * 通风分`。
- **冷/热负荷**：若 `T_in` 超出舒适区间，`负荷 = H_total * 偏差`（供改造对比）。

### 6.6 改造模拟

前端可对选中房间覆盖三类参数并重算：`wall_u_scale`（墙体保温倍率）、
`window_open_ratio`（开窗比例）、`mech_ach`（机械新风量）。结果与基准并排显示。

### 6.7 模型的边界

这是教学/可视化用的简化模型：稳态、不含蓄热、不含湿度潜热、不含逐时气象。
绝对数值不可用于工程设计，但**相对趋势**（加强保温、改变通风策略对舒适度的影响）是自洽的。

## 7. 拆解图与交互设计

### 拆解维度（滑块 e ∈ [0, 1]）

| 部件 | 位移 |
|---|---|
| 楼层 | 沿 Y 抬升 `level * 4.0 * e` m |
| 房间 | 从别墅中轴沿 X 外移 `3.0 * e` m |
| 墙体 | 从房间中心沿法向外滑 `2.2 * e` m |
| 顶板 | 沿 Y 抬起 `3.0 * e` m |
| 家具 | 留在房间内不动（因此被"露出"） |

### 单房间拆开

选中房间后点"拆开此房间"：其余房间与院子淡出（透明度 0.08），本房间墙体外滑、顶板抬起，
家具显示名称标签；再次点击复原。

### 指标着色

房间地板与半透明墙按所选指标着色（0–100 映射到 红→黄→绿）：
`综合舒适度`（默认）/ `温度分` / `保暖分` / `通风分`。选中房间显示室内温度标签。

### 季节视觉

季节切换同时改变：草坪与植物配色（春花、夏深绿、秋橙、冬霜白）、天空与光照色温。

### 2D 降级

无 WebGL 时渲染 SVG 平面拆解图：楼层纵向排开、房间按同一拆解比例外移，
家具与植物以矩形/圆表示，点击选中、指标着色、季节切换、改造模拟全部可用。

## 8. API 契约

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | `{status, db, rooms, seasons}` |
| GET | `/api/villa` | 楼层、房间（含通风参数与陈设）、阳台、院子、植物 |
| GET | `/api/seasons` | 季节列表 |
| GET | `/api/comfort?season=winter` | 各房间温度、三项评分、综合舒适度、冷热负荷与计算明细 |
| GET | `/api/rooms/{id}` | 单个房间详情（含陈设与通风参数） |
| POST | `/api/comfort/simulate` | `{season, overrides:{room_id:{wall_u_scale, window_open_ratio, mech_ach}}}` → 与 `/api/comfort` 同结构 |

错误：未知季节/房间/路径返回 404，非法参数返回 400，已知路径但方法不匹配返回 405，
响应体均为 `{"error": "..."}`。

## 9. 前端结构

```
frontend/
  index.html        布局：左侧控制栏 / 中间画布 / 右侧房间面板
  css/app.css
  js/api.js         fetch 封装
  js/app.js         状态管理、面板渲染、事件绑定
  js/scene3d.js     Three.js 场景、拆解、拾取、标签、指标着色
  js/plan2d.js      SVG 平面拆解图（降级）
  js/palette.js     季节与指标配色
  vendor/three.module.min.js
```

状态：`season`、`metric`、`explode`、`selectedRoom`、`isolated`、`view(3d|2d)`、`overrides`。

## 10. 运行方式

```bash
cd relax
python3 -m backend.server --port 8000      # 首次启动自动建库并灌种子数据
# 浏览器打开 http://localhost:8000
python3 -m unittest discover -s tests -v   # 跑全部测试
```

## 11. 风险与限制

| 风险 | 应对 |
|---|---|
| 无 WebGL 环境看不到 3D | 2D SVG 降级，功能等价 |
| 模型数值过于简化 | 文档明示边界；用相对趋势表达结论 |
| 前端依赖体积 | Three.js 本地 vendored，约 0.7 MB，可接受 |
| 数据与视图不一致 | 派生数据实时计算，不落库 |

## 12. 验收标准（测试文档逐条对应）

| 编号 | 标准 |
|---|---|
| A1 | 数据库含 3 层、6 房间、3 阳台、2 院子；每房间有陈设；院子有草坪与植物 |
| A2 | 陈设全部落在所属房间/阳台范围内；植物全部落在所属院子范围内 |
| A3 | 四个季节都能算出 6 个房间的温度与评分，数值在物理合理范围内 |
| A4 | 保暖更好的房间保暖分更高；通风更充足的房间通风分更高（单调性） |
| A5 | 改造模拟（加强保温/加大新风）会改变结果且方向正确 |
| A6 | API 契约与错误码符合 §8 |
| A7 | 页面可加载，无 JS 报错；无 WebGL 时自动降级 2D |
| A8 | 拆解滑块、房间选中、季节切换、指标切换在页面上生效 |
| A9 | 每个阶段都有独立提交并推送到 GitHub |
