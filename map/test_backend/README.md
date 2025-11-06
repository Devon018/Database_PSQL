# 测试后端服务

为Web GIS路径规划应用提供的轻量级测试后端，模拟GeoServer WFS服务。

## 🏗️ 架构设计

- **Node.js + Express.js**: 提供Web服务
- **模拟路网数据**: 基于北京主要道路的简化路网
- **Dijkstra算法**: 计算最短路径
- **WFS兼容接口**: 返回GeoJSON格式数据

## 🚀 启动服务

```bash
cd test_backend
npm install
npm start
```

服务将在 `http://localhost:3001` 启动

## 📡 API接口

### WFS GetFeature 接口

```
GET /wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=test:shortest_path&outputFormat=application/json&viewparams=lon1:116.3;lat1:39.9;lon2:116.4;lat2:39.95
```

### 参数说明

- `lon1, lat1`: 起点经纬度
- `lon2, lat2`: 终点经纬度
- `outputFormat`: 固定为 `application/json`

### 返回格式

标准的WFS GeoJSON响应，包含路径几何信息和属性数据。