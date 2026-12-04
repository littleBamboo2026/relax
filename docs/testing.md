# relax 测试文档

版本：v1.0 · 依据：`docs/design.md` §12 验收标准
结果回填：第 7 节在阶段 8 填写实测结果。

## 1. 测试目的与范围

用可重复的自动化检查验证开发效果，逐条对应设计文档的验收标准 A1–A9。
范围：数据层、舒适度模型、HTTP API、静态服务、前端冒烟与交互、提交历史。
不在范围：真实浏览器 GPU 渲染画面的人工美观评审（仅验证功能与无报错）。

## 2. 测试环境

| 项 | 值 |
|---|---|
| Python | 3.14.9（标准库 `unittest`） |
| SQLite | 3.53.1 |
| 浏览器 | 无头浏览器（Browser Use / Lightpanda），无 WebGL → 走 2D 降级路径 |
| 运行方式 | `python3 -m unittest discover -s tests -v` |

## 3. 测试策略

| 层级 | 手段 | 覆盖 |
|---|---|---|
| 单元 | `unittest`，内存 SQLite | 种子数据完整性、舒适度公式与单调性 |
| 集成 | `unittest` + 真实 HTTP 端口 | API 契约、错误码、静态文件、目录穿越防护 |
| 前端冒烟 | 无头浏览器加载页面 | 无 JS 报错、2D 降级渲染、交互生效 |
| 过程 | `git log` 检查 | 每阶段独立提交并推送（A9） |

## 4. 测试用例

### 4.1 数据层（`tests/test_seed.py`）

| ID | 验收 | 步骤 | 预期 |
|---|---|---|---|
| T01 | A1 | 建库并灌种子，统计各表 | 3 层、6 房间、3 阳台、2 院子；每房间 ≥1 件陈设；每院子 ≥1 株植物 |
| T02 | A1 | 校验 `rooms.area == w*d` | 全部一致 |
| T03 | A2 | 遍历陈设，检查局部坐标与尺寸落在所属房间/阳台内 | 无越界 |
| T04 | A2 | 遍历植物，检查落在所属院子范围内 | 无越界 |
| T05 | A3 | 校验 4 个季节字段齐全且区间合法（`comfort_min < comfort_max`、`vent_ach_min < vent_ach_max`） | 全部通过 |
| T06 | A1 | 校验 6 房间的通风参数齐全 | 每房间一行 `ventilation` |
| T07 | A1 | 校验 3 个阳台的朝向与位置在别墅外轮廓之外 | 通过 |

### 4.2 舒适度模型（`tests/test_comfort.py`）

| ID | 验收 | 步骤 | 预期 |
|---|---|---|---|
| T08 | A3 | 4 季节 × 6 房间全部计算 | 无异常，均返回完整字段 |
| T09 | A3 | 检查室内温度范围 | −20 °C ≤ T_in ≤ 50 °C |
| T10 | A3 | 温度恰在舒适区间内 | `temp_score == 100` |
| T11 | A4 | 构造两个仅墙体 U 不同的房间 | U 更小者 `insulation_score` 更高 |
| T12 | A4 | 构造两个仅可开窗面积不同的房间 | 面积更大者 `ach_total` 更大 |
| T13 | A4 | 检查三项评分范围 | 均在 0–100 |
| T14 | A5 | 模拟 `wall_u_scale = 0.6` | 保暖分上升，室内温度上升（冬季） |
| T15 | A5 | 模拟 `mech_ach` 增大（冬季、无热回收） | 通风分变化方向可解释，室内温度下降 |
| T16 | A3 | 检查冷/热负荷 | 温度在区间内时两者均为 0 |

### 4.3 API 与服务（`tests/test_api.py`、`tests/test_server.py`）

| ID | 验收 | 步骤 | 预期 |
|---|---|---|---|
| T17 | A6 | `GET /api/health` | 200，含 `status`/`rooms`/`seasons` |
| T18 | A6 | `GET /api/villa` | 200，含 floors/rooms/balconies/yards/plants，房间含陈设与通风参数 |
| T19 | A6 | `GET /api/seasons` | 200，4 个季节 |
| T20 | A6 | `GET /api/comfort?season=winter` | 200，6 个房间结果 + 汇总 |
| T21 | A6 | `GET /api/comfort?season=nope` | 404 + `error` |
| T22 | A6 | `GET /api/rooms/living`、`/api/rooms/nope` | 200 / 404 |
| T23 | A6 | `POST /api/comfort/simulate`（带覆盖参数） | 200，结构与 `/api/comfort` 一致 |
| T24 | A6 | `POST /api/comfort/simulate` 非法 JSON | 400 + `error` |
| T25 | A7 | `GET /` | 200，HTML |
| T26 | A7 | `GET /vendor/three.module.min.js` | 200，JS |
| T27 | A7 | `GET /../backend/db.py` 等穿越尝试 | 403 或 404，绝不返回仓库外文件 |
| T28 | A7 | `GET /api/does-not-exist` | 404 JSON |

### 4.4 前端（无头浏览器）

| ID | 验收 | 步骤 | 预期 |
|---|---|---|---|
| T29 | A7 | 打开页面，收集控制台错误 | 无 JS 报错 |
| T30 | A7 | 无 WebGL 环境下检查 DOM | 自动降级 2D，渲染出 6 个房间 |
| T31 | A8 | 拖动拆解滑块到 100% | 房间元素位置发生可测变化 |
| T32 | A8 | 点击某个房间 | 该房间进入选中态，面板显示其数据 |
| T33 | A8 | 切换季节（冬→夏） | 面板温度/评分数值变化 |
| T34 | A8 | 切换指标（综合→保暖） | 房间着色数值来源变化 |

### 4.5 过程

| ID | 验收 | 步骤 | 预期 |
|---|---|---|---|
| T35 | A9 | `git log --oneline` | 8 个阶段提交各自独立，且已推送（本地 `main` 与 `origin/main` 一致） |

## 5. 执行方式

```bash
cd relax
python3 -m unittest discover -s tests -v        # 后端全部测试
python3 -m backend.server --port 8765 &          # 前端冒烟用
```

## 6. 缺陷记录

（阶段 8 回填：发现的问题、修复提交、状态）

## 7. 测试结果

（阶段 8 回填：逐条 ID / 结果 / 证据）

## 8. 结论与遗留问题

（阶段 8 回填）
