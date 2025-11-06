# Flask API 使用文档

## 快速开始

### 1. 安装依赖

```bash
# 确保已安装 Flask 相关依赖
pip install Flask Flask-CORS
```

### 2. 配置环境变量

确保 `.env` 文件已正确配置（参考 `.env.example`）。

### 3. 启动 API 服务器

```bash
# 方法 1: 使用启动脚本（推荐）
python run_api.py

# 方法 2: 直接运行
python -m src.api.app
```

服务器将在 `http://localhost:5000` 启动。

### 4. 验证服务

```bash
# 健康检查
curl http://localhost:5000/api/health

# 应该返回：
{
  "success": true,
  "status": "healthy",
  "graph_loaded": true,
  "nodes_count": 1234,
  "edges_count": 5678,
  ...
}
```

---

## API 接口文档

### 1. 健康检查

**接口**: `GET /api/health`

**描述**: 检查 API 服务器和图缓存状态

**响应示例**:
```json
{
  "success": true,
  "status": "healthy",
  "timestamp": "2025-11-06 16:00:00",
  "service": "GIS Path Planning Service",
  "version": "1.0.0",
  "graph_loaded": true,
  "nodes_count": 1234,
  "edges_count": 5678,
  "features": {
    "multi_point_routing": true,
    "blocked_points": true,
    "real_time_traffic": false
  }
}
```

---

### 2. 地址搜索

**接口**: `GET /api/search-locations`

**描述**: 搜索路网节点（用于地名自动补全）

**查询参数**:
- `q` (required): 搜索关键词
- `lat` (optional): 当前纬度（用于周边搜索）
- `lon` (optional): 当前经度（用于周边搜索）
- `limit` (optional): 返回结果数量，默认 10

**请求示例**:
```bash
# 基本搜索
curl "http://localhost:5000/api/search-locations?q=节点"

# 周边搜索
curl "http://localhost:5000/api/search-locations?q=路口&lat=31.026&lon=121.436&limit=5"
```

**响应示例**:
```json
{
  "success": true,
  "suggestions": [
    {
      "id": 123,
      "name": "节点 123",
      "coordinates": [121.436, 31.026],
      "type": "location",
      "address": "节点 ID: 123",
      "distance": 50.5
    },
    ...
  ],
  "query": "节点",
  "total": 5
}
```

---

### 3. 多点路径规划（核心接口）

**接口**: `POST /api/multi-point-path`

**描述**: 计算多点最短路径，支持途经点和不可达点

**Content-Type**: `application/json`

**请求体**:
```json
{
  "waypoints": [
    { "lat": 31.026, "lon": 121.436, "name": "起点" },
    { "lat": 31.027, "lon": 121.437, "name": "途经点A" },
    { "lat": 31.028, "lon": 121.438, "name": "终点" }
  ],
  "blocked_points": [
    { "lat": 31.0265, "lon": 121.4365 }
  ]
}
```

**参数说明**:
- `waypoints`: 途经点数组（至少 2 个：起点和终点）
  - `lat`: 纬度（必需）
  - `lon`: 经度（必需）
  - `name`: 名称（可选，用于显示）
- `blocked_points`: 不可达点数组（可选）
  - `lat`: 纬度
  - `lon`: 经度

**请求示例**:
```bash
# 简单的起点到终点
curl -X POST http://localhost:5000/api/multi-point-path \
  -H "Content-Type: application/json" \
  -d '{
    "waypoints": [
      { "lat": 31.026, "lon": 121.436, "name": "起点" },
      { "lat": 31.028, "lon": 121.438, "name": "终点" }
    ]
  }'

# 带途经点和不可达点
curl -X POST http://localhost:5000/api/multi-point-path \
  -H "Content-Type: application/json" \
  -d '{
    "waypoints": [
      { "lat": 31.026, "lon": 121.436, "name": "起点" },
      { "lat": 31.027, "lon": 121.437, "name": "途经点" },
      { "lat": 31.028, "lon": 121.438, "name": "终点" }
    ],
    "blocked_points": [
      { "lat": 31.0265, "lon": 121.4365 }
    ]
  }'
```

**响应示例**:
```json
{
  "success": true,
  "waypointNodes": [
    {
      "id": 1,
      "name": "起点",
      "lat": 31.026,
      "lon": 121.436
    },
    {
      "id": 15,
      "name": "途经点",
      "lat": 31.027,
      "lon": 121.437
    },
    {
      "id": 30,
      "name": "终点",
      "lat": 31.028,
      "lon": 121.438
    }
  ],
  "pathDistance": 2500.5,
  "estimatedTime": 225,
  "geoJson": {
    "type": "FeatureCollection",
    "features": [
      {
        "type": "Feature",
        "properties": {
          "name": "最优路径",
          "length": 2500.5,
          "node_count": 8,
          "color": "#3388ff",
          "weight": 4
        },
        "geometry": {
          "type": "LineString",
          "coordinates": [
            [121.436, 31.026],
            [121.4365, 31.0265],
            ...
            [121.438, 31.028]
          ]
        }
      }
    ]
  },
  "segments": [
    {
      "start": {
        "id": 1,
        "name": "起点",
        "coordinates": [121.436, 31.026]
      },
      "end": {
        "id": 5,
        "name": "节点5",
        "coordinates": [121.4365, 31.0265]
      },
      "distance": 500.2
    },
    ...
  ],
  "segments_info": [
    {
      "segment_index": 1,
      "from": "起点",
      "to": "节点5",
      "distance": 500.2,
      "coordinates": [
        [121.436, 31.026],
        [121.4365, 31.0265]
      ]
    },
    ...
  ],
  "metadata": {
    "node_count": 8,
    "algorithm": "networkx",
    "unit": "meters"
  }
}
```

**错误响应**:
```json
{
  "success": false,
  "error": "Path not found",
  "message": "无法找到从节点 1 到节点 30 的路径"
}
```

---

## 前端对接指南

### 修改前端配置

编辑 `map/js/app-fixed.js` 第 34-40 行：

```javascript
// 修改前（测试后端）
const BACKEND_CONFIG = {
    host: "http://localhost:3001",
    endpoints: {
        search: "/search-locations",
        multiPointPath: "/multi-point-path"
    }
};

// 修改后（Python Flask 后端）
const BACKEND_CONFIG = {
    host: "http://localhost:5000",  // 修改端口
    endpoints: {
        search: "/api/search-locations",      // 添加 /api 前缀
        multiPointPath: "/api/multi-point-path"  // 添加 /api 前缀
    }
};
```

### 完整对接流程

```bash
# 1. 启动 PostgreSQL 数据库
# （确保已导入路网数据）

# 2. 启动 Python Flask API
python run_api.py

# 3. 修改前端配置
# 编辑 map/js/app-fixed.js 的 BACKEND_CONFIG

# 4. 打开前端页面
# 在浏览器中打开 map/index.html

# 5. 测试功能
# - 点击地图设置起点终点
# - 点击 "规划路径" 按钮
# - 查看路径结果
```

---

## 接口对比

| 功能 | test_backend (Node.js) | Flask API (Python) |
|------|------------------------|---------------------|
| **端口** | 3001 | 5000 |
| **搜索** | `/search-locations` | `/api/search-locations` |
| **路径** | `/multi-point-path` | `/api/multi-point-path` |
| **健康检查** | `/health` | `/api/health` |
| **数据来源** | 内存（20个节点） | PostgreSQL + PostGIS |
| **算法** | 简化 Dijkstra | NetworkX / 自定义 Dijkstra |

---

## 常见问题

### 1. 启动 API 时提示 "图未加载"

**原因**: 数据库中没有路网数据

**解决方案**:
```bash
# 初始化数据库
python scripts/init_db.py

# 导入 Shapefile
python scripts/import_shapefile.py data/raw/your_roads.shp
```

### 2. 前端无法连接到 API

**检查清单**:
- ✅ Flask API 是否正在运行（`http://localhost:5000/api/health`）
- ✅ 前端配置是否正确（`BACKEND_CONFIG.host`）
- ✅ 浏览器控制台是否有 CORS 错误
- ✅ 防火墙是否阻止了 5000 端口

### 3. CORS 跨域错误

**已解决**: API 已配置 `Flask-CORS`，允许所有域名访问。

生产环境建议限制具体域名：
```python
CORS(app, resources={
    r"/api/*": {
        "origins": ["https://your-frontend-domain.com"],
        ...
    }
})
```

### 4. 搜索结果为空

**原因**: 当前搜索实现返回所有节点，未实现智能搜索

**改进方向**:
- 集成第三方地理编码服务（高德、百度）
- 实现基于名称的模糊匹配
- 添加 POI（兴趣点）数据库

---

## 性能优化建议

### 1. 生产环境部署

使用 Gunicorn + Nginx：

```bash
# 安装 Gunicorn
pip install gunicorn

# 启动（4 个 worker）
gunicorn -w 4 -b 0.0.0.0:5000 src.api.app:app
```

### 2. 缓存优化

- ✅ 图缓存已实现（启动时加载一次）
- 建议：添加查询结果缓存（Redis）

### 3. 日志管理

生产环境建议：
```bash
# 重定向日志到文件
gunicorn -w 4 -b 0.0.0.0:5000 \
  --access-logfile logs/access.log \
  --error-logfile logs/error.log \
  src.api.app:app
```

---

## 开发提示

### 启用调试模式

在 `run_api.py` 中已启用：
```python
app.run(
    host='0.0.0.0',
    port=5000,
    debug=True  # 自动重载代码
)
```

### 查看日志

```bash
# 实时查看日志
tail -f logs/app.log
```

### 测试 API

使用 Python requests 库：
```python
import requests

# 测试路径规划
response = requests.post('http://localhost:5000/api/multi-point-path', json={
    'waypoints': [
        {'lat': 31.026, 'lon': 121.436, 'name': '起点'},
        {'lat': 31.028, 'lon': 121.438, 'name': '终点'}
    ]
})

print(response.json())
```

---

**最后更新**: 2025-11-06
**版本**: 1.0.0
**维护**: shortest_path 项目团队
