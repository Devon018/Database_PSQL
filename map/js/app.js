// 确保 DOM 加载完成后再执行
document.addEventListener('DOMContentLoaded', () => {

    // --- 1. 全局变量和配置 ---
    let map;
    let appState = 'IDLE'; // 初始状态
    let startPoint = null;
    let endPoint = null;

    // 图层变量
    let startMarker = null;
    let endMarker = null;
    let pathLayer = null;

    // UI 元素
    const statusPanel = document.getElementById('status-panel');
    const controlPanel = document.getElementById('control-panel');
    const clearButton = document.getElementById('clear-button');
    const pathInfo = document.getElementById('path-info');
    const mapElement = document.getElementById('map');

    // 测试后端配置
    const GEO_SERVER_CONFIG = {
        host: "/manage-api", // 使用相对路径，通过Nginx代理
        workspace: "test", // 工作空间名称
        sqlView: "shortest_path" // SQL视图名称
    };

    // 自定义图标 - 增加更明显的区分
    const startIcon = L.divIcon({
        html: '<div style="position: relative; background: #27ae60; border-radius: 50%; width: 24px; height: 24px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.4);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 14px;">A</div></div>',
        iconSize: [24, 24],
        className: 'custom-marker start-marker'
    });

    const endIcon = L.divIcon({
        html: '<div style="position: relative; background: #e74c3c; border-radius: 50%; width: 24px; height: 24px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.4);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 14px;">B</div></div>',
        iconSize: [24, 24],
        className: 'custom-marker end-marker'
    });

    // --- 2. 初始化 ---
    function initMap() {
        // 初始化地图，默认视图设置为中心点
        map = L.map('map').setView([39.9167, 116.3833], 10); // 北京

        // 加载底图
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            maxZoom: 19
        }).addTo(map);

        // 绑定地图点击事件
        map.on('click', handleMapClick);

        // 绑定清除按钮事件
        clearButton.addEventListener('click', clearRoute);

        // 初始化UI
        updateUI('IDLE');

        // 获取用户位置（可选）
        getUserLocation();
    }

    // 获取用户当前位置
    function getUserLocation() {
        if ('geolocation' in navigator) {
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    const { latitude, longitude } = position.coords;
                    map.setView([latitude, longitude], 13);

                    // 添加当前位置标记
                    L.circleMarker([latitude, longitude], {
                        radius: 8,
                        fillColor: '#3498db',
                        color: '#2980b9',
                        weight: 2,
                        opacity: 1,
                        fillOpacity: 0.8
                    }).addTo(map).bindPopup('您的当前位置');
                },
                (error) => {
                    console.log('无法获取位置信息:', error.message);
                }
            );
        }
    }

    // --- 3. 核心交互逻辑 ---

    // 地图点击事件处理器 (状态机)
    function handleMapClick(e) {
        switch (appState) {
            case 'IDLE':
                // 设置起点
                setStartPoint(e.latlng);
                break;

            case 'PICKING_END':
                // 设置终点
                setEndPoint(e.latlng);
                break;

            case 'LOADING':
                // 加载中，不响应点击
                return;

            case 'RESULT':
                // 正在显示结果，点击地图等同于清除，并开始新的查询
                clearRoute();
                setStartPoint(e.latlng);
                break;
        }
    }

    // 设置起点
    function setStartPoint(latlng) {
        clearRoute(); // 先清除旧数据
        startPoint = latlng;
        startMarker = L.marker(startPoint, { icon: startIcon, draggable: true })
            .addTo(map)
            .bindPopup(`<div style="font-size: 14px;">
                <div style="font-weight: bold; color: #27ae60; margin-bottom: 5px;">🟢 起点 A</div>
                <div>经度: ${startPoint.lng.toFixed(6)}</div>
                <div>纬度: ${startPoint.lat.toFixed(6)}</div>
                <div style="margin-top: 5px; font-size: 12px; color: #7f8c8d;">
                    💡 可拖拽调整位置
                </div>
            </div>`);

        // 监听拖拽事件
        startMarker.on('dragend', handleMarkerDrag);

        setState('PICKING_END');
    }

    // 设置终点
    function setEndPoint(latlng) {
        endPoint = latlng;
        endMarker = L.marker(endPoint, { icon: endIcon, draggable: true })
            .addTo(map)
            .bindPopup(`<div style="font-size: 14px;">
                <div style="font-weight: bold; color: #e74c3c; margin-bottom: 5px;">🔴 终点 B</div>
                <div>经度: ${endPoint.lng.toFixed(6)}</div>
                <div>纬度: ${endPoint.lat.toFixed(6)}</div>
                <div style="margin-top: 5px; font-size: 12px; color: #7f8c8d;">
                    💡 可拖拽调整位置
                </div>
            </div>`);

        // 监听拖拽事件
        endMarker.on('dragend', handleMarkerDrag);

        setState('LOADING');
        // 触发路径查询
        fetchPath(startPoint, endPoint);
    }

    // 处理标记拖拽
    function handleMarkerDrag(e) {
        const marker = e.target;
        const position = marker.getLatLng();

        if (marker === startMarker) {
            startPoint = position;
        } else if (marker === endMarker) {
            endPoint = position;
        }

        // 如果两个点都存在，重新计算路径
        if (startPoint && endPoint) {
            setState('LOADING');
            fetchPath(startPoint, endPoint);
        }
    }

    // --- 4. API & 数据处理 ---

    // 异步获取路径
    async function fetchPath(p1, p2) {
        const params = `lon1:${p1.lng.toFixed(6)};lat1:${p1.lat.toFixed(6)};lon2:${p2.lng.toFixed(6)};lat2:${p2.lat.toFixed(6)}`;

        const url = `${GEO_SERVER_CONFIG.host}/wfs` +
            `?service=WFS&version=1.0.0&request=GetFeature` +
            `&typeName=${GEO_SERVER_CONFIG.workspace}:${GEO_SERVER_CONFIG.sqlView}` +
            `&outputFormat=application/json&viewparams=${encodeURIComponent(params)}`;

        console.log('请求URL:', url);

        try {
            const response = await fetch(url);
            if (!response.ok) {
                throw new Error(`GeoServer 请求失败: ${response.status} ${response.statusText}`);
            }

            const data = await response.json();
            console.log('返回数据:', data);

            if (data.features && data.features.length > 0) {
                drawPath(data); // 绘制路径
                updatePathInfo(data); // 更新路径信息
                setState('RESULT');
            } else {
                // 找不到路径
                showWarning("未找到有效路径，请检查起点和终点是否在道路网络上。");
                clearRoute();
                setState('IDLE');
            }
        } catch (error) {
            console.error("路径查询失败:", error);
            showError(`路径查询服务出错: ${error.message}`);
            clearRoute();
            setState('IDLE');
        }
    }

    // 绘制路径
    function drawPath(geojsonData) {
        // 清除旧路径
        if (pathLayer) {
            map.removeLayer(pathLayer);
        }

        pathLayer = L.geoJSON(geojsonData, {
            style: {
                color: '#2980b9',
                weight: 8,
                opacity: 0.9,
                smoothFactor: 1
            },
            onEachFeature: (feature, layer) => {
                // 为路径添加弹出信息
                if (feature.properties) {
                    const length = feature.properties.length || '未知';
                    const nodeCount = feature.properties.node_count || '未知';
                    const popupContent = `
                        <div style="font-size: 14px; min-width: 150px;">
                            <div style="font-weight: bold; color: #2c3e50; margin-bottom: 8px;">🛣️ 路径信息</div>
                            <div><strong>长度:</strong> ${length} 米</div>
                            <div><strong>节点数:</strong> ${nodeCount} 个</div>
                            <div style="margin-top: 8px; font-size: 12px; color: #7f8c8d;">
                                点击路径查看详细信息
                            </div>
                        </div>
                    `;
                    layer.bindPopup(popupContent);
                }
            }
        }).addTo(map);

        // 缩放地图到路径范围
        if (pathLayer.getBounds().isValid()) {
            map.fitBounds(pathLayer.getBounds().pad(0.1));
        }
    }

    // 更新路径信息显示
    function updatePathInfo(geojsonData) {
        if (geojsonData.features && geojsonData.features.length > 0) {
            const feature = geojsonData.features[0];
            let pathLength = '未知';
            let nodeCount = '未知';

            // 从属性中获取路径信息
            if (feature.properties) {
                pathLength = feature.properties.length || feature.properties.total_length || feature.properties.distance || '未知';
                nodeCount = feature.properties.node_count || '未知';
            }

            // 确保路径长度是数字
            if (typeof pathLength === 'number') {
                pathLength = Math.round(pathLength).toLocaleString();
            } else if (pathLength !== '未知') {
                pathLength = Math.round(parseFloat(pathLength)).toLocaleString();
            }

            // 计算直线距离
            const directDistance = Math.round(startPoint.distanceTo(endPoint));

            // 计算路径效率（直线距离 vs 实际距离）
            let efficiency = '';
            if (pathLength !== '未知' && directDistance > 0) {
                const pathNum = parseFloat(pathLength.replace(/,/g, ''));
                const efficiencyRatio = ((directDistance / pathNum) * 100).toFixed(1);
                efficiency = `<div style="margin-top: 4px; font-size: 11px; color: #95a5a6;">
                    路径效率: ${efficiencyRatio}% (直线距离比例)
                </div>`;
            }

            pathInfo.innerHTML = `
                <div class="label">🛣️ 路径长度:</div>
                <div class="value">${pathLength} 米</div>
                <div style="margin-top: 8px; font-size: 12px; color: #7f8c8d;">
                    📏 直线距离: ${directDistance.toLocaleString()} 米
                </div>
                <div style="margin-top: 4px; font-size: 12px; color: #7f8c8d;">
                    📍 途经节点: ${nodeCount} 个
                </div>
                ${efficiency}
            `;
        } else {
            pathInfo.innerHTML = '<div style="color: #e74c3c;">❌ 未获取到路径信息</div>';
        }
    }

    // --- 5. 辅助函数 ---

    // 清除所有图层和状态
    function clearRoute() {
        if (startMarker) map.removeLayer(startMarker);
        if (endMarker) map.removeLayer(endMarker);
        if (pathLayer) map.removeLayer(pathLayer);

        startMarker = null;
        endMarker = null;
        pathLayer = null;
        startPoint = null;
        endPoint = null;

        pathInfo.innerHTML = '';
        setState('IDLE');
    }

    // 统一的状态管理器
    function setState(newState) {
        appState = newState;
        updateUI(newState);
    }

    // 更新UI面板
    function updateUI(state) {
        // 移除所有加载中的类
        statusPanel.classList.remove('loading-indicator');
        mapElement.classList.remove('wait-cursor', 'crosshair-cursor');

        switch (state) {
            case 'IDLE':
                statusPanel.innerHTML = '请在地图上点击选择 <b>起点</b> 📍';
                controlPanel.style.display = 'none';
                mapElement.classList.add('crosshair-cursor');
                break;

            case 'PICKING_END':
                statusPanel.innerHTML = '请在地图上点击选择 <b>终点</b> 🏁';
                controlPanel.style.display = 'none';
                mapElement.classList.add('crosshair-cursor');
                break;

            case 'LOADING':
                statusPanel.innerHTML = '<span class="loading-indicator">路径计算中... ⏳</span>';
                controlPanel.style.display = 'none';
                mapElement.classList.add('wait-cursor');
                break;

            case 'RESULT':
                statusPanel.innerHTML = '路径规划完成! ✅';
                controlPanel.style.display = 'block';
                break;
        }
    }

    // 显示警告信息
    function showWarning(message) {
        statusPanel.innerHTML = `<div style="color: #f39c12;">⚠️ ${message}</div>`;
        setTimeout(() => setState('IDLE'), 3000);
    }

    // 显示错误信息
    function showError(message) {
        statusPanel.innerHTML = `<div style="color: #e74c3c;">❌ ${message}</div>`;
        setTimeout(() => setState('IDLE'), 5000);
    }

    // --- 6. 配置设置函数 ---

    // 提供一个函数来设置GeoServer配置
    window.setGeoServerConfig = function(config) {
        Object.assign(GEO_SERVER_CONFIG, config);
        console.log('GeoServer配置已更新:', GEO_SERVER_CONFIG);
    };

    // 获取当前配置
    window.getGeoServerConfig = function() {
        return { ...GEO_SERVER_CONFIG };
    };

    // --- 7. 启动应用 ---
    initMap();

    // 在控制台显示使用说明
    console.log('%cWeb GIS 路径规划系统已启动', 'color: #3498db; font-size: 16px; font-weight: bold;');
    console.log('使用 setGeoServerConfig() 函数来配置GeoServer连接参数');
    console.log('示例: setGeoServerConfig({host: "http://localhost:8080/geoserver", workspace: "my_workspace", sqlView: "my_path_view"})');
});