/**
 * Web GIS 路径规划测试后端服务
 * 模拟GeoServer WFS服务
 */

const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const { findShortestPath, findMultiPointPath, networkNodes } = require('./pathfinding');

const app = express();
const PORT = process.env.PORT || 3001;

// 中间件配置
app.use(helmet({
    contentSecurityPolicy: false // 允许跨域请求
}));
app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// 日志中间件
app.use((req, res, next) => {
    const timestamp = new Date().toISOString();
    console.log(`[${timestamp}] ${req.method} ${req.url}`);
    next();
});

// WFS统一接口处理
app.get('/wfs', (req, res) => {
    try {
        const {
            service,
            request,
            version,
            typeName,
            outputFormat,
            viewparams,
            lon1,
            lat1,
            lon2,
            lat2
        } = req.query;

        // 处理GetCapabilities请求
        if (service === 'WFS' && request === 'GetCapabilities') {
            res.set('Content-Type', 'text/xml');
            return res.send(`<?xml version="1.0" encoding="UTF-8"?>
<WFS_Capabilities version="1.0.0" xmlns="http://www.opengis.net/wfs" xmlns:ogc="http://www.opengis.net/ogc">
    <Service>
        <Name>MapServer WFS</Name>
        <Title>Test WFS Service</Title>
        <OnlineResource>http://localhost:${PORT}/wfs</OnlineResource>
    </Service>
    <Capability>
        <Request>
            <GetCapabilities>
                <DCPType>
                    <HTTP>
                        <Get onlineResource="http://localhost:${PORT}/wfs"/>
                    </HTTP>
                </DCPType>
            </GetCapabilities>
            <GetFeature>
                <DCPType>
                    <HTTP>
                        <Get onlineResource="http://localhost:${PORT}/wfs"/>
                    </HTTP>
                </DCPType>
            </GetFeature>
        </Request>
    </Capability>
    <FeatureTypeList>
        <FeatureType>
            <Name>test:shortest_path</Name>
            <Title>Shortest Path</Title>
            <SRS>EPSG:4326</SRS>
        </FeatureType>
    </FeatureTypeList>
</WFS_Capabilities>`);
        }

        // 处理GetFeature请求
        if (service !== 'WFS' || request !== 'GetFeature') {
            return res.status(400).json({
                error: 'Invalid WFS request parameters',
                message: 'service=WFS and request=GetFeature required'
            });
        }

        // 解析参数
        let startLat, startLon, endLat, endLon;

        if (viewparams) {
            // 从viewparams解析参数 (格式: lon1:116.3;lat1:39.9;lon2:116.4;lat2:39.95)
            const params = viewparams.split(';').reduce((acc, param) => {
                const [key, value] = param.split(':');
                if (key && value) {
                    acc[key.trim()] = parseFloat(value);
                }
                return acc;
            }, {});

            startLat = params.lat1;
            startLon = params.lon1;
            endLat = params.lat2;
            endLon = params.lon2;
        } else {
            // 从单独的参数解析
            startLat = parseFloat(lat1);
            startLon = parseFloat(lon1);
            endLat = parseFloat(lat2);
            endLon = parseFloat(lon2);
        }

        // 验证坐标参数
        if (isNaN(startLat) || isNaN(startLon) || isNaN(endLat) || isNaN(endLon)) {
            return res.status(400).json({
                error: 'Invalid coordinates',
                message: 'Valid lat1, lon1, lat2, lon2 parameters required'
            });
        }

        // 验证坐标范围 (大致北京地区)
        if (startLat < 38 || startLat > 41 || startLon < 115 || startLon > 118 ||
            endLat < 38 || endLat > 41 || endLon < 115 || endLon > 118) {
            return res.status(400).json({
                error: 'Coordinates out of range',
                message: 'Coordinates should be within Beijing area (lat: 38-41, lon: 115-118)'
            });
        }

        console.log(`路径规划请求: 起点(${startLon}, ${startLat}) -> 终点(${endLon}, ${endLat})`);

        // 执行路径规划
        const result = findShortestPath(startLat, startLon, endLat, endLon);

        if (!result.success) {
            return res.status(404).json({
                error: 'Path not found',
                message: result.error
            });
        }

        // 根据输出格式返回响应
        if (outputFormat === 'application/json') {
            res.set('Content-Type', 'application/json');
            return res.json(result.geoJson);
        } else {
            // 默认返回JSON
            res.set('Content-Type', 'application/json');
            return res.json(result.geoJson);
        }

    } catch (error) {
        console.error('路径规划错误:', error);
        res.status(500).json({
            error: 'Internal server error',
            message: error.message
        });
    }
});

// 健康检查接口
app.get('/health', (req, res) => {
    res.json({
        status: 'OK',
        timestamp: new Date().toISOString(),
        service: 'GIS Path Planning Test Backend',
        version: '1.0.0'
    });
});

// 获取路网信息接口
app.get('/network-info', (req, res) => {
    res.json({
        node_count: networkNodes.length,
        coverage_area: "Beijing Central Area",
        nodes: networkNodes.map(node => ({
            id: node.id,
            name: node.name,
            coordinates: [node.lon, node.lat]
        }))
    });
});

// 地址搜索接口（自动补全）
app.get('/search-locations', (req, res) => {
    const { q = '', lat = null, lon = null, nearest = false } = req.query;
    const query = q.toLowerCase().trim();

    // 如果启用了最近地名查找
    if (nearest === 'true' && lat !== null && lon !== null) {
        const targetLat = parseFloat(lat);
        const targetLon = parseFloat(lon);

        // 计算所有节点到目标点的距离，找到最近的
        let nearestNode = null;
        let minDistance = Infinity;

        networkNodes.forEach(node => {
            // 使用欧几里得距离计算
            const distance = Math.sqrt(
                Math.pow(node.lat - targetLat, 2) +
                Math.pow(node.lon - targetLon, 2)
            );

            if (distance < minDistance) {
                minDistance = distance;
                nearestNode = node;
            }
        });

        if (nearestNode) {
            console.log(`查找最近地名: 目标[${targetLat}, ${targetLon}] -> 最近: ${nearestNode.name} (${nearestNode.lat}, ${nearestNode.lon}) 距离: ${minDistance.toFixed(6)}`);

            return res.json({
                suggestions: [{
                    id: nearestNode.id,
                    name: nearestNode.name,
                    coordinates: [nearestNode.lon, nearestNode.lat],
                    distance: minDistance,
                    type: 'nearest_location'
                }],
                query: 'nearest',
                target: [targetLat, targetLon]
            });
        }
    }

    // 普通地名搜索
    if (query.length < 1) {
        return res.json({
            suggestions: [],
            query: query
        });
    }

    // 搜索匹配的位置
    const suggestions = networkNodes
        .filter(node =>
            node.name.toLowerCase().includes(query)
        )
        .map(node => ({
            id: node.id,
            name: node.name,
            coordinates: [node.lon, node.lat],
            type: 'location'
        }))
        .slice(0, 10); // 限制返回10个结果

    res.json({
        suggestions: suggestions,
        query: query
    });
});

// 多点路径规划接口
app.post('/multi-point-path', express.json(), (req, res) => {
    try {
        const { waypoints, blocked_points = [] } = req.body;

        if (!waypoints || !Array.isArray(waypoints) || waypoints.length < 2) {
            return res.status(400).json({
                error: 'Invalid waypoints',
                message: '至少需要提供2个途经点'
            });
        }

        // 验证每个点的格式
        for (let i = 0; i < waypoints.length; i++) {
            const wp = waypoints[i];
            if (!wp.lat || !wp.lon || isNaN(wp.lat) || isNaN(wp.lon)) {
                return res.status(400).json({
                    error: 'Invalid waypoint format',
                    message: `第${i+1}个点的坐标格式不正确`
                });
            }
        }

        console.log(`多点路径规划请求: ${waypoints.length}个途经点, ${blocked_points.length}个不可达点`);

        // 如果有不可达点，记录它们
        if (blocked_points.length > 0) {
            console.log('不可达点坐标:', blocked_points.map(p => `[${p.lat.toFixed(6)}, ${p.lon.toFixed(6)}]`));
        }

        // 执行多点路径规划（带不可达点）
        const result = findMultiPointPath(waypoints, blocked_points);

        if (!result.success) {
            return res.status(404).json({
                error: 'Multi-point path not found',
                message: result.error
            });
        }

        // 增强返回信息
        const enhancedResult = {
            ...result,
            waypoint_count: waypoints.length,
            segment_count: result.segments.length,
            total_distance: Math.round(result.pathDistance),
            segments_info: result.segments.map((segment, index) => ({
                segment_index: index + 1,
                from: segment.start.name,
                to: segment.end.name,
                distance: Math.round(segment.distance),
                coordinates: [segment.start.coordinates, segment.end.coordinates]
            }))
        };

        res.json(enhancedResult);

    } catch (error) {
        console.error('多点路径规划错误:', error);
        res.status(500).json({
            error: 'Internal server error',
            message: error.message
        });
    }
});

// 测试路径规划接口
app.get('/test-path', (req, res) => {
    const { from = '1', to = '16' } = req.query; // 默认：天安门 -> 国贸

    const { networkNodes } = require('./pathfinding');
    const startNode = networkNodes.find(n => n.id === parseInt(from));
    const endNode = networkNodes.find(n => n.id === parseInt(to));

    if (!startNode || !endNode) {
        return res.status(400).json({
            error: 'Invalid node IDs',
            available_nodes: networkNodes.map(n => ({ id: n.id, name: n.name }))
        });
    }

    const result = findShortestPath(startNode.lat, startNode.lon, endNode.lat, endNode.lon);

    if (result.success) {
        res.json({
            start_point: { name: startNode.name, coordinates: [startNode.lon, startNode.lat] },
            end_point: { name: endNode.name, coordinates: [endNode.lon, endNode.lat] },
            path_distance: result.pathDistance,
            geojson: result.geoJson,
            intermediate_nodes: result.intermediateNodes
        });
    } else {
        res.status(404).json({
            error: 'Path not found',
            message: result.error
        });
    }
});

// 根路径 - 服务信息
app.get('/', (req, res) => {
    res.json({
        service: 'GIS Path Planning Test Backend',
        description: '模拟GeoServer WFS服务，用于路径规划应用测试',
        version: '1.0.0',
        endpoints: {
            'WFS GetCapabilities': '/wfs?service=WFS&request=GetCapabilities',
            'WFS GetFeature': '/wfs?service=WFS&request=GetFeature&typeName=test:shortest_path&outputFormat=application/json&viewparams=lon1:116.3;lat1:39.9;lon2:116.4;lat2:39.95',
            'Health Check': '/health',
            'Network Info': '/network-info',
            'Location Search': '/search-locations?q=天安门',
            'Multi-Point Path': 'POST /multi-point-path',
            'Test Path': '/test-path?from=1&to=16'
        },
        examples: {
            test_path: 'http://localhost:' + PORT + '/test-path?from=1&to=16',
            wfs_request: 'http://localhost:' + PORT + '/wfs?service=WFS&request=GetFeature&typeName=test:shortest_path&outputFormat=application/json&viewparams=lon1:116.3976;lat1:39.9055;lon2:116.4595;lat2:39.9088',
            search_location: 'http://localhost:' + PORT + '/search-locations?q=天',
            multi_point_example: {
                method: 'POST',
                url: 'http://localhost:' + PORT + '/multi-point-path',
                body: {
                    waypoints: [
                        { lat: 39.9055, lon: 116.3976 }, // 天安门
                        { lat: 39.9139, lon: 116.4074 }, // 王府井
                        { lat: 39.9043, lon: 116.4172 }, // 东单
                        { lat: 39.9088, lon: 116.4595 }  // 国贸
                    ]
                }
            }
        }
    });
});

// 404处理
app.use((req, res) => {
    res.status(404).json({
        error: 'Not Found',
        message: 'The requested resource was not found on this server',
        available_endpoints: [
            '/wfs',
            '/health',
            '/network-info',
            '/test-path',
            '/'
        ]
    });
});

// 错误处理中间件
app.use((err, req, res, next) => {
    console.error('服务器错误:', err);
    res.status(500).json({
        error: 'Internal Server Error',
        message: 'An unexpected error occurred'
    });
});

// 启动服务器
app.listen(PORT, () => {
    console.log(`🚀 GIS路径规划测试后端服务已启动`);
    console.log(`📍 服务地址: http://localhost:${PORT}`);
    console.log(`🔍 WFS服务: http://localhost:${PORT}/wfs`);
    console.log(`💡 健康检查: http://localhost:${PORT}/health`);
    console.log(`🗺️ 测试路径: http://localhost:${PORT}/test-path?from=1&to=16`);
    console.log('');
    console.log('📋 可用端点:');
    console.log('   GET /                    - 服务信息');
    console.log('   GET /health              - 健康检查');
    console.log('   GET /wfs                 - WFS服务');
    console.log('   GET /network-info        - 路网信息');
    console.log('   GET /test-path           - 测试路径规划');
    console.log('');
    console.log('🎯 示例WFS请求:');
    console.log(`   http://localhost:${PORT}/wfs?service=WFS&request=GetFeature&typeName=test:shortest_path&outputFormat=application/json&viewparams=lon1:116.3976;lat1:39.9055;lon2:116.4595;lat2:39.9088`);
    console.log('');
});