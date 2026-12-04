# relax 开发文档

版本：v1.0 · 依据：`docs/design.md`

## 1. 开发环境

| 项 | 要求 | 本机实测 |
|---|---|---|
| Python | 3.10+（只用标准库） | 3.14.9 |
| SQLite | 3.35+ | 3.53.1 |
| Node | 获取 three.js、运行前端无头检查 | 26.12.1 |
| 浏览器 | 支持 WebGL 最佳，否则自动降级 2D | — |

**零第三方 Python 依赖**：不需要 `pip install`，不需要虚拟环境。

前端无头检查（`tests/test_frontend_dom.py`）需要 jsdom：`npm install`。
若镜像源拒绝远程包（`EALLOWREMOTE`），改用官方源：
`npm install --registry=https://registry.npmjs.org/`。未安装 jsdom 时该用例会跳过。

## 2. 目录结构

```
relax/
├── README.md
├── docs/
│   ├── design.md          项目设计
│   ├── development.md     本文件
│   └── testing.md         测试计划、用例与实测结果
├── backend/
│   ├── __init__.py
│   ├── db.py              连接、schema、ensure_seeded
│   ├── seed.py            别墅/陈设/植物/季节种子数据
│   ├── comfort.py         温度、保暖、通风、舒适度模型
│   ├── api.py             路由与参数校验（纯函数）
│   └── server.py          ThreadingHTTPServer + 静态文件
├── frontend/
│   ├── index.html
│   ├── css/app.css
│   ├── js/{api.js, app.js, scene3d.js, plan2d.js, palette.js}
│   └── vendor/three.module.min.js
├── data/relax.db          运行时生成（.gitignore）
├── tests/
│   ├── test_seed.py / test_comfort.py / test_api.py / test_server.py
│   ├── test_frontend.py           驱动 check_villa3d.mjs（3D 场景图）
│   ├── test_frontend_dom.py       驱动 check_frontend_dom.mjs（jsdom 页面交互）
│   ├── check_villa3d.mjs          Node：场景图构建/拆解/着色/季节/隔离
│   └── check_frontend_dom.mjs     Node + jsdom：启动 app.js 并驱动 UI
├── scripts/run.sh         一键启动
├── package.json           仅用于前端无头检查（devDependency: jsdom）
└── .gitignore
```

## 3. 分阶段实施（每阶段一次提交并推送）

| 阶段 | 内容 | 提交信息 |
|---|---|---|
| 1 | 项目设计文档 | `docs: 项目设计文档` |
| 2 | 开发文档 | `docs: 开发文档` |
| 3 | 测试文档（计划与用例） | `docs: 测试文档` |
| 4 | SQLite 数据层 + 种子数据 + 测试 | `feat: SQLite 数据层与种子数据` |
| 5 | 舒适度模型 + 单元测试 | `feat: 温度/保暖/通风舒适度模型` |
| 6 | HTTP API + 静态服务 + 集成测试 | `feat: HTTP API 与静态服务` |
| 7 | 前端 3D 拆解图 + 2D 降级 + 面板 | `feat: 前端拆解图与季节舒适度面板` |
| 8 | 全量测试、结果回填、README | `docs: 测试结果与 README` |

## 4. 后端实现要点

### 4.1 `db.py`

- `connect(path)`：返回 `sqlite3.Connection`，`row_factory = sqlite3.Row`，开启 `PRAGMA foreign_keys = ON`。
- `SCHEMA`：内嵌 SQL 字符串（不依赖外部 .sql 文件，避免打包遗漏）。
- `init_schema(conn)` / `ensure_seeded(conn)`：建表；`floors` 为空时调用 `seed.seed_all(conn)`。
- 默认库路径 `<repo>/data/relax.db`；测试用临时文件或 `:memory:`。

### 4.2 `seed.py`

- `seed_all(conn)` 在一个事务内按依赖顺序插入：
  `glazing_types → floors → rooms → ventilation → balconies → yards → plants → furnishings → seasons`。
- 家具用辅助函数生成行，每房间 5–9 件、每阳台 1–3 件；坐标为房间局部坐标。
- 幂等：插入前清空相关表（`DELETE` 顺序与外键相反）。

### 4.3 `comfort.py`

- `compute_room(room, vent, season, glazing, overrides=None) -> dict`：单房间计算。
- `compute_all(conn, season_id, overrides=None) -> dict`：全屋计算 + 汇总。
- 纯函数、**不写库**；模块级常量（`RHO_C`、`K_NATURAL`、权重等）可被测试覆盖。
- 返回：`indoor_temp_c`、`temp_score`、`insulation_score`、`ventilation_score`、`comfort_score`、
  `ach_total`、`h_total`、`ua_env`、`heating_load_w`、`cooling_load_w`、`breakdown`（各分项明细）。

### 4.4 `api.py`

- `handle(method, path, query, body, conn) -> (status, payload)`：不依赖 HTTP 细节，便于单测。
- 路由：`/api/health`、`/api/villa`、`/api/seasons`、`/api/comfort`、`/api/rooms/{id}`、`/api/comfort/simulate`。
- 错误：未知资源 404、非法参数 400，响应体 `{"error": "..."}`。

### 4.5 `server.py`

- `ThreadingHTTPServer` + `BaseHTTPRequestHandler`。
- `/api/*` 交给 `api.handle`；其余路径映射到 `frontend/`，带 MIME 推断与目录穿越防护。
- CLI：`python3 -m backend.server --port 8000 [--db PATH] [--host 127.0.0.1]`。
- 启动时 `ensure_seeded`，因此首次运行即自动建库。

## 5. 前端实现要点

### 5.1 建模

- 房间 = 楼板 + 4 面墙 + 顶板（`BoxGeometry`），窗为贴在墙上的半透明薄板。
- 家具按 `category` 选择构件函数：`bed / sofa / table / chair / cabinet / shelf / tv / desk / lamp / rug / plant / counter / appliance`。
- 院子 = 草坪平面 + 入户小径；植物按 `kind` 生成（`tree` 树干+树冠、`shrub` 球、`flower` 小球）。

### 5.2 拆解

- 每个部件记录 `userData.base`（原始位置）与 `userData.explode`（方向 × 最大位移）。
- 滑块 `e` → `position = base + explode * e`；楼层/房间/墙/顶板位移量见设计文档 §7。
- "拆开此房间"：其余 group 材质透明度降到 0.08，本房间墙与顶板使用更大位移，家具显示标签。

### 5.3 拾取与标签

- `Raycaster` 命中房间 group → `selectedRoom`；标签为 HTML 元素，用 `vector.project(camera)` 定位。

### 5.4 指标着色

- `palette.scoreColor(score)`：0–100 映射红→黄→绿，应用到房间楼板与墙体。
- 指标可切换：综合舒适度 / 温度分 / 保暖分 / 通风分。

### 5.5 降级

- `new THREE.WebGLRenderer()` 抛错或 `webgl` 上下文不可用 → `view = '2d'`，由 `plan2d.js` 渲染 SVG 平面拆解图，
  交互能力（选中、季节、指标、拆解、模拟）保持一致。

## 6. 数据流

```
季节切换 ──► GET /api/comfort?season=… ──► 面板 + 房间着色 + 温度标签
页面加载 ──► GET /api/villa + /api/seasons ──► 建模（3D 或 2D）
选中房间 ──► 使用 /api/villa 缓存 + comfort 结果 ──► 房间面板
改造模拟 ──► POST /api/comfort/simulate ──► 基准 vs 模拟对比
```

## 7. 编码规范

- Python：4 空格缩进、类型注解、模块与函数 docstring；不使用第三方库。
- JS：原生 ES Modules，无构建步骤；Three.js 通过 `importmap` 指向 `vendor/`。
- 提交信息：Conventional Commits（`docs:` / `feat:` / `test:` / `chore:`），每个阶段一次提交并推送。

## 8. 调试与常见问题

| 现象 | 排查 |
|---|---|
| 启动报端口占用 | 换 `--port` |
| 3D 区域空白 | 看控制台是否有 WebGL 报错；页面会自动降级 2D 并在顶部提示 |
| 房间/陈设数据为空 | 删除 `data/relax.db` 后重启，自动重建种子数据 |
| 静态资源 404 | 确认在仓库根目录执行 `python3 -m backend.server` |
| 改造模拟无变化 | 确认覆盖参数确实不同于基准值；面板会并排显示两者 |
