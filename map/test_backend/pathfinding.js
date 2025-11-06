/**
 * 路径规划算法模块
 * 实现Dijkstra最短路径算法和路网数据处理
 */

// 地理距离计算函数
function calculateDistance(lat1, lon1, lat2, lon2) {
    const R = 6371000; // 地球半径，单位：米
    const dLat = (lat2 - lat1) * Math.PI / 180;
    const dLon = (lon2 - lon1) * Math.PI / 180;
    const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
              Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
              Math.sin(dLon/2) * Math.sin(dLon/2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
    return R * c;
}

// 简化的北京主要路网数据
// 每个节点表示一个关键路口，包含经纬度坐标
const networkNodes = [
    { id: 1, name: "天安门", lat: 39.9055, lon: 116.3976 },
    { id: 2, name: "王府井", lat: 39.9139, lon: 116.4074 },
    { id: 3, name: "东单", lat: 39.9043, lon: 116.4172 },
    { id: 4, name: "建国门", lat: 39.9068, lon: 116.4344 },
    { id: 5, name: "朝阳门", lat: 39.9286, lon: 116.4360 },
    { id: 6, name: "东直门", lat: 39.9420, lon: 116.4335 },
    { id: 7, name: "安定门", lat: 39.9478, lon: 116.4171 },
    { id: 8, name: "鼓楼", lat: 39.9388, lon: 116.3837 },
    { id: 9, name: "德胜门", lat: 39.9499, lon: 116.3635 },
    { id: 10, name: "西直门", lat: 39.9392, lon: 116.3453 },
    { id: 11, name: "复兴门", lat: 39.9073, lon: 116.3518 },
    { id: 12, name: "西单", lat: 39.9075, lon: 116.3730 },
    { id: 13, name: "前门", lat: 39.8979, lon: 116.3954 },
    { id: 14, name: "崇文门", lat: 39.8964, lon: 116.4106 },
    { id: 15, name: "北京站", lat: 39.9045, lon: 116.4269 },
    { id: 16, name: "国贸", lat: 39.9088, lon: 116.4595 },
    { id: 17, name: "三里屯", lat: 39.9374, lon: 116.4477 },
    { id: 18, name: "望京", lat: 39.9948, lon: 116.4706 },
    { id: 19, name: "中关村", lat: 39.9889, lon: 116.3058 },
    { id: 20, name: "五道口", lat: 39.9926, lon: 116.3463 }
];

// 路网连接关系（道路）
// 每条边连接两个节点，权重为道路长度（米）
const networkEdges = [
    // 内环路连接
    { from: 1, to: 12, weight: calculateDistance(39.9055, 116.3976, 39.9075, 116.3730) },
    { from: 12, to: 11, weight: calculateDistance(39.9075, 116.3730, 39.9073, 116.3518) },
    { from: 11, to: 10, weight: calculateDistance(39.9073, 116.3518, 39.9392, 116.3453) },
    { from: 10, to: 9, weight: calculateDistance(39.9392, 116.3453, 39.9499, 116.3635) },
    { from: 9, to: 7, weight: calculateDistance(39.9499, 116.3635, 39.9478, 116.4171) },
    { from: 7, to: 6, weight: calculateDistance(39.9478, 116.4171, 39.9420, 116.4335) },
    { from: 6, to: 5, weight: calculateDistance(39.9420, 116.4335, 39.9286, 116.4360) },
    { from: 5, to: 4, weight: calculateDistance(39.9286, 116.4360, 39.9068, 116.4344) },
    { from: 4, to: 16, weight: calculateDistance(39.9068, 116.4344, 39.9088, 116.4595) },
    { from: 16, to: 3, weight: calculateDistance(39.9088, 116.4595, 39.9043, 116.4172) },
    { from: 3, to: 2, weight: calculateDistance(39.9043, 116.4172, 39.9139, 116.4074) },
    { from: 2, to: 1, weight: calculateDistance(39.9139, 116.4074, 39.9055, 116.3976) },
    { from: 1, to: 13, weight: calculateDistance(39.9055, 116.3976, 39.8979, 116.3954) },
    { from: 13, to: 14, weight: calculateDistance(39.8979, 116.3954, 39.8964, 116.4106) },
    { from: 14, to: 4, weight: calculateDistance(39.8964, 116.4106, 39.9068, 116.4344) },

    // 中轴线连接
    { from: 1, to: 8, weight: calculateDistance(39.9055, 116.3976, 39.9388, 116.3837) },
    { from: 8, to: 7, weight: calculateDistance(39.9388, 116.3837, 39.9478, 116.4171) },
    { from: 1, to: 12, weight: calculateDistance(39.9055, 116.3976, 39.9075, 116.3730) }, // 重复已存在

    // 东西向主干道
    { from: 8, to: 12, weight: calculateDistance(39.9388, 116.3837, 39.9075, 116.3730) },
    { from: 15, to: 2, weight: calculateDistance(39.9045, 116.4269, 39.9139, 116.4074) },
    { from: 15, to: 14, weight: calculateDistance(39.9045, 116.4269, 39.8964, 116.4106) },
    { from: 16, to: 17, weight: calculateDistance(39.9088, 116.4595, 39.9374, 116.4477) },
    { from: 17, to: 6, weight: calculateDistance(39.9374, 116.4477, 39.9420, 116.4335) },
    { from: 17, to: 18, weight: calculateDistance(39.9374, 116.4477, 39.9948, 116.4706) },

    // 北部连接
    { from: 18, to: 19, weight: calculateDistance(39.9948, 116.4706, 39.9889, 116.3058) },
    { from: 19, to: 20, weight: calculateDistance(39.9889, 116.3058, 39.9926, 116.3463) },
    { from: 20, to: 10, weight: calculateDistance(39.9926, 116.3463, 39.9392, 116.3453) },
    { from: 20, to: 6, weight: calculateDistance(39.9926, 116.3463, 39.9420, 116.4335) }
];

// 构建邻接表
function buildGraph(blockedPoints = []) {
    const graph = {};

    // 初始化所有节点
    networkNodes.forEach(node => {
        graph[node.id] = [];
    });

    // 添加边（双向），但要避开不可达点
    networkEdges.forEach(edge => {
        // 检查边是否经过不可达点附近
        const fromNode = networkNodes.find(n => n.id === edge.from);
        const toNode = networkNodes.find(n => n.id === edge.to);

        let isBlocked = false;

        // 检查这条边是否靠近任何不可达点
        if (fromNode && toNode) {
            for (const blockedPoint of blockedPoints) {
                // 计算不可达点到边的距离（点到线段的距离）
                const distance = pointToLineDistance(
                    blockedPoint.lat, blockedPoint.lon,
                    fromNode.lat, fromNode.lon,
                    toNode.lat, toNode.lon
                );

                // 如果不可达点距离这条边太近（比如0.005度约500米），则认为这条边被阻断
                if (distance < 0.005) {
                    console.log(`边 ${edge.from}-${edge.to} 被不可达点阻断，距离: ${distance.toFixed(6)}`);
                    isBlocked = true;
                    break;
                }
            }
        }

        // 只有不被阻断的边才会被添加到图中
        if (!isBlocked) {
            graph[edge.from].push({ node: edge.to, weight: edge.weight });
            graph[edge.to].push({ node: edge.from, weight: edge.weight });
        }
    });

    return graph;
}

// 计算点到线段的距离
function pointToLineDistance(px, py, x1, y1, x2, y2) {
    // 线段长度的平方
    const lineLengthSq = Math.pow(x2 - x1, 2) + Math.pow(y2 - y1, 2);

    // 如果线段长度为0，返回点到点的距离
    if (lineLengthSq === 0) {
        return Math.sqrt(Math.pow(px - x1, 2) + Math.pow(py - y1, 2));
    }

    // 计算投影参数
    let t = ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / lineLengthSq;

    // 限制t在[0,1]范围内，确保点在线段上
    t = Math.max(0, Math.min(1, t));

    // 投影点的坐标
    const projX = x1 + t * (x2 - x1);
    const projY = y1 + t * (y2 - y1);

    // 计算点到投影点的距离
    return Math.sqrt(Math.pow(px - projX, 2) + Math.pow(py - projY, 2));
}

// 找到距离指定坐标最近的网络节点
function findNearestNode(lat, lon) {
    let minDistance = Infinity;
    let nearestNode = null;

    networkNodes.forEach(node => {
        const distance = calculateDistance(lat, lon, node.lat, node.lon);
        if (distance < minDistance) {
            minDistance = distance;
            nearestNode = node;
        }
    });

    return nearestNode;
}

// Dijkstra最短路径算法
function dijkstra(graph, startNode, endNode) {
    const distances = {};
    const previous = {};
    const unvisited = new Set();

    // 初始化
    Object.keys(graph).forEach(nodeId => {
        distances[nodeId] = nodeId === startNode.id.toString() ? 0 : Infinity;
        previous[nodeId] = null;
        unvisited.add(nodeId);
    });

    while (unvisited.size > 0) {
        // 找到未访问节点中距离最小的
        let currentNode = null;
        let minDistance = Infinity;

        unvisited.forEach(nodeId => {
            if (distances[nodeId] < minDistance) {
                minDistance = distances[nodeId];
                currentNode = nodeId;
            }
        });

        if (currentNode === null || currentNode === endNode.id.toString()) {
            break;
        }

        unvisited.delete(currentNode);

        // 更新邻居节点的距离
        graph[currentNode].forEach(neighbor => {
            const alt = distances[currentNode] + neighbor.weight;
            if (alt < distances[neighbor.node.toString()]) {
                distances[neighbor.node.toString()] = alt;
                previous[neighbor.node.toString()] = currentNode;
            }
        });
    }

    // 构建路径
    const path = [];
    let currentNode = endNode.id.toString();

    while (currentNode !== null) {
        path.unshift(parseInt(currentNode));
        currentNode = previous[currentNode];
    }

    // 如果路径为空或起点不匹配，返回null
    if (path.length === 0 || path[0] !== startNode.id) {
        return null;
    }

    return {
        path: path,
        distance: distances[endNode.id.toString()]
    };
}

// 生成路径的GeoJSON数据
function generatePathGeoJSON(pathNodes) {
    const coordinates = pathNodes.map(nodeId => {
        const node = networkNodes.find(n => n.id === nodeId);
        return [node.lon, node.lat];
    });

    // 计算路径总长度
    let totalLength = 0;
    for (let i = 0; i < coordinates.length - 1; i++) {
        totalLength += calculateDistance(
            coordinates[i][1], coordinates[i][0],
            coordinates[i + 1][1], coordinates[i + 1][0]
        );
    }

    return {
        type: "FeatureCollection",
        features: [
            {
                type: "Feature",
                properties: {
                    name: "最短路径",
                    length: Math.round(totalLength),
                    node_count: pathNodes.length,
                    type: "shortest_path"
                },
                geometry: {
                    type: "LineString",
                    coordinates: coordinates
                }
            }
        ]
    };
}

// 多点路径规划函数
function findMultiPointPath(waypoints, blockedPoints = []) {
    if (!waypoints || waypoints.length < 2) {
        return {
            success: false,
            error: "至少需要2个点进行路径规划"
        };
    }

    const graph = buildGraph(blockedPoints); // 传入不可达点来构建图
    const completePath = [];
    const totalDistance = 0;
    const allSegments = [];
    const allWaypointNodes = [];

    // 将每个经纬度点转换为最近的网络节点
    for (const waypoint of waypoints) {
        const nearestNode = findNearestNode(waypoint.lat, waypoint.lon);
        if (!nearestNode) {
            return {
                success: false,
                error: `无法找到点 (${waypoint.lat}, ${waypoint.lon}) 附近的路网节点`
            };
        }
        allWaypointNodes.push(nearestNode);
    }

    // 计算连续点之间的路径
    for (let i = 0; i < allWaypointNodes.length - 1; i++) {
        const startNode = allWaypointNodes[i];
        const endNode = allWaypointNodes[i + 1];

        const segmentResult = dijkstra(graph, startNode, endNode);

        if (!segmentResult) {
            return {
                success: false,
                error: `无法找到从 ${startNode.name} 到 ${endNode.name} 的路径`
            };
        }

        // 如果不是第一个段，移除重复的起点
        if (i > 0) {
            segmentResult.path.shift();
        }

        completePath.push(...segmentResult.path);
        allSegments.push({
            start: startNode,
            end: endNode,
            path: segmentResult.path,
            distance: segmentResult.distance
        });
    }

    const geoJson = generatePathGeoJSON(completePath);

    // 计算总距离
    const totalPathDistance = allSegments.reduce((sum, segment) => sum + segment.distance, 0);

    return {
        success: true,
        waypointNodes: allWaypointNodes,
        pathDistance: totalPathDistance,
        geoJson: geoJson,
        segments: allSegments,
        intermediateNodes: completePath.slice(1, -1).map(nodeId =>
            networkNodes.find(n => n.id === nodeId)
        )
    };
}

// 主要的路径规划函数（兼容旧版本）
function findShortestPath(startLat, startLon, endLat, endLon) {
    const waypoints = [
        { lat: startLat, lon: startLon },
        { lat: endLat, lon: endLon }
    ];

    return findMultiPointPath(waypoints);
}

module.exports = {
    findShortestPath,
    findMultiPointPath,
    findNearestNode,
    calculateDistance,
    networkNodes,
    networkEdges
};