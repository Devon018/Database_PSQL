// 确保 DOM 加载完成后再执行
document.addEventListener('DOMContentLoaded', () => {

    // --- 1. 全局变量和配置 ---
    let map;
    let currentMode = 'simple'; // simple 或 multi
    let waypoints = []; // 存储所有途经点
    let markers = []; // 存储所有标记
    let pathLayer = null; // 路径图层

    // UI 元素
    const routePlannerPanel = document.getElementById('route-planner-panel');
    const statusPanel = document.getElementById('status-panel');
    const mapTips = document.getElementById('map-tips');

    // 模式切换按钮
    const simpleModeBtn = document.getElementById('mode-simple');
    const multiModeBtn = document.getElementById('mode-multi');
    const simpleMode = document.getElementById('simple-mode');
    const multiMode = document.getElementById('multi-mode');

    // 简单模式输入
    const startInput = document.getElementById('start-input');
    const endInput = document.getElementById('end-input');
    const startSuggestions = document.getElementById('start-suggestions');
    const endSuggestions = document.getElementById('end-suggestions');

    // 多点模式容器
    const waypointsContainer = document.getElementById('waypoints-container');
    const addWaypointBtn = document.getElementById('add-waypoint');

    // 操作按钮
    const planRouteBtn = document.getElementById('plan-route');
    const clearRouteBtn = document.getElementById('clear-route');

    // 结果显示
    const routeInfo = document.getElementById('route-info');
    const totalDistanceEl = document.getElementById('total-distance');
    const waypointCountEl = document.getElementById('waypoint-count');
    const estimatedTimeEl = document.getElementById('estimated-time');
    const segmentDetailsEl = document.getElementById('segment-details');

    // 后端配置
    const BACKEND_CONFIG = {
        host: "/manage-api",
        endpoints: {
            search: "/search-locations",
            multiPointPath: "/multi-point-path"
        }
    };

    // 标记图标
    const icons = {
        start: L.divIcon({
            html: '<div style="position: relative; background: #27ae60; border-radius: 50%; width: 24px; height: 24px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.4);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 14px;">A</div></div>',
            iconSize: [24, 24],
            className: 'custom-marker start-marker'
        }),
        end: L.divIcon({
            html: '<div style="position: relative; background: #e74c3c; border-radius: 50%; width: 24px; height: 24px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.4);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 14px;">B</div></div>',
            iconSize: [24, 24],
            className: 'custom-marker end-marker'
        }),
        waypoint: L.divIcon({
            html: '<div style="position: relative; background: #f39c12; border-radius: 50%; width: 20px; height: 20px; border: 2px solid white; box-shadow: 0 2px 6px rgba(0,0,0,0.3);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 12px;">•</div></div>',
            iconSize: [20, 20],
            className: 'custom-marker waypoint-marker'
        })
    };

    // --- 2. 初始化 ---
    function initMap() {
        // 初始化地图
        map = L.map('map').setView([39.9167, 116.3833], 11); // 北京

        // 加载底图
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            maxZoom: 19
        }).addTo(map);

        // 绑定地图点击事件
        map.on('click', handleMapClick);

        // 绑定UI事件
        bindUIEvents();

        // 初始化UI
        updateStatus('请在左侧面板输入起点和终点，或点击地图快速设置 🗺️');

        // 获取用户位置（可选）
        getUserLocation();
    }

    function bindUIEvents() {
        // 模式切换
        simpleModeBtn.addEventListener('click', () => switchMode('simple'));
        multiModeBtn.addEventListener('click', () => switchMode('multi'));

        // 简单模式输入事件
        startInput.addEventListener('input', (e) => handleSearch(e.target.value, startSuggestions, 'start'));
        endInput.addEventListener('input', (e) => handleSearch(e.target.value, endSuggestions, 'end'));

        // 点击其他地方关闭建议列表
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.input-group')) {
                hideAllSuggestions();
            }
        });

        // 多点模式按钮
        addWaypointBtn.addEventListener('click', addWaypointInput);

        // 操作按钮
        planRouteBtn.addEventListener('click', planRoute);
        clearRouteBtn.addEventListener('click', clearRoute);

        // 提示面板切换
        const toggleTipsBtn = document.getElementById('toggle-tips');
        toggleTipsBtn.addEventListener('click', () => {
            const content = mapTips.querySelector('.tips-content');
            if (content.style.display === 'none') {
                content.style.display = 'block';
                toggleTipsBtn.textContent = '隐藏';
            } else {
                content.style.display = 'none';
                toggleTipsBtn.textContent = '显示';
            }
        });
    }

    // --- 3. 模式管理 ---
    function switchMode(mode) {
        currentMode = mode;

        if (mode === 'simple') {
            simpleModeBtn.classList.add('active');
            multiModeBtn.classList.remove('active');
            simpleMode.style.display = 'block';
            multiMode.style.display = 'none';
        } else {
            simpleModeBtn.classList.remove('active');
            multiModeBtn.classList.add('active');
            simpleMode.style.display = 'none';
            multiMode.style.display = 'block';
        }

        clearRoute();
        updateStatus(`已切换到${mode === 'simple' ? '简单' : '多点'}模式 🔄`);
    }

    // --- 4. 地图点击处理 ---
    function handleMapClick(e) {
        if (currentMode === 'simple') {
            handleSimpleModeMapClick(e);
        } else {
            handleMultiModeMapClick(e);
        }
    }

    function handleSimpleModeMapClick(e) {
        const latlng = e.latlng;

        // 如果没有起点，设置起点
        if (!waypoints[0]) {
            waypoints[0] = { lat: latlng.lat, lon: latlng.lng, name: '起点' };
            startInput.value = `${latlng.lat.toFixed(6)}, ${latlng.lng.toFixed(6)}`;
            addMarker(latlng, 'start', '起点');
            updateStatus('已设置起点，请点击地图或输入终点 📍');
        }
        // 如果没有终点，设置终点
        else if (!waypoints[1]) {
            waypoints[1] = { lat: latlng.lat, lon: latlng.lng, name: '终点' };
            endInput.value = `${latlng.lat.toFixed(6)}, ${latlng.lng.toFixed(6)}`;
            addMarker(latlng, 'end', '终点');
            updateStatus('已设置终点，点击"规划路径"开始计算 🚀');
        }
        // 如果已有起点和终点，重新设置
        else {
            clearRoute();
            handleSimpleModeMapClick(e);
        }
    }

    function handleMultiModeMapClick(e) {
        const latlng = e.latlng;
        const waypointInputs = waypointsContainer.querySelectorAll('.waypoint-input');

        // 找到第一个空的输入框
        for (let i = 0; i < waypointInputs.length; i++) {
            if (!waypointInputs[i].value) {
                const label = waypointInputs[i].previousElementSibling.textContent;
                waypoints[i] = { lat: latlng.lat, lon: latlng.lng, name: label };
                waypointInputs[i].value = `${latlng.lat.toFixed(6)}, ${latlng.lng.toFixed(6)}`;

                const iconType = i === 0 ? 'start' : (i === waypointInputs.length - 1 ? 'end' : 'waypoint');
                addMarker(latlng, iconType, label);

                updateStatus(`已设置${label} ${i + 1}/${waypointInputs.length} 📍`);
                return;
            }
        }

        updateStatus('请先添加更多途经点输入框 ➕');
    }

    // --- 5. 地址搜索 ---
    async function handleSearch(query, suggestionsContainer, type) {
        if (query.length < 1) {
            hideSuggestions(suggestionsContainer);
            return;
        }

        try {
            const response = await fetch(`${BACKEND_CONFIG.host}${BACKEND_CONFIG.endpoints.search}?q=${encodeURIComponent(query)}`);
            const data = await response.json();

            showSuggestions(data.suggestions, suggestionsContainer, type);
        } catch (error) {
            console.error('搜索失败:', error);
            hideSuggestions(suggestionsContainer);
        }
    }

    function showSuggestions(suggestions, container, type) {
        if (suggestions.length === 0) {
            hideSuggestions(container);
            return;
        }

        container.innerHTML = suggestions.map(suggestion => `
            <div class="suggestion-item" data-lat="${suggestion.coordinates[1]}" data-lon="${suggestion.coordinates[0]}" data-name="${suggestion.name}">
                ${suggestion.name}
            </div>
        `).join('');

        container.style.display = 'block';

        // 绑定点击事件
        container.querySelectorAll('.suggestion-item').forEach(item => {
            item.addEventListener('click', () => {
                const lat = parseFloat(item.dataset.lat);
                const lon = parseFloat(item.dataset.lon);
                const name = item.dataset.name;

                selectLocation(lat, lon, name, type);
                hideSuggestions(container);
            });
        });
    }

    function hideSuggestions(container) {
        container.style.display = 'none';
        container.innerHTML = '';
    }

    function hideAllSuggestions() {
        document.querySelectorAll('.suggestions').forEach(suggestions => {
            hideSuggestions(suggestions);
        });
    }

    function selectLocation(lat, lon, name, type) {
        if (currentMode === 'simple') {
            if (type === 'start') {
                waypoints[0] = { lat, lon, name };
                startInput.value = name;
                addMarker([lat, lon], 'start', name);
                updateStatus('已设置起点 🟢');
            } else if (type === 'end') {
                waypoints[1] = { lat, lon, name };
                endInput.value = name;
                addMarker([lat, lon], 'end', name);
                updateStatus('已设置终点 🔴');
            }
        } else {
            // 多点模式处理
            const waypointInputs = waypointsContainer.querySelectorAll('.waypoint-input');
            for (let i = 0; i < waypointInputs.length; i++) {
                if (!waypointInputs[i].value) {
                    const label = waypointInputs[i].previousElementSibling.textContent;
                    waypoints[i] = { lat, lon, name };
                    waypointInputs[i].value = name;

                    const iconType = i === 0 ? 'start' : (i === waypointInputs.length - 1 ? 'end' : 'waypoint');
                    addMarker([lat, lon], iconType, name);

                    updateStatus(`已设置${label} 📍`);
                    return;
                }
            }
        }
    }

    // --- 6. 途经点管理 ---
    let waypointCounter = 2; // 从C开始

    function addWaypointInput() {
        const waypointItem = document.createElement('div');
        waypointItem.className = 'waypoint-item';
        waypointItem.innerHTML = `
            <span class="waypoint-label">📍 途经点 ${String.fromCharCode(65 + waypointCounter)}</span>
            <input type="text" class="waypoint-input" placeholder="点击地图或输入地点" autocomplete="off">
            <div class="suggestions"></div>
            <button class="remove-waypoint-btn" style="margin-left: 10px; padding: 5px 10px; background: #e74c3c; color: white; border: none; border-radius: 4px; cursor: pointer;">删除</button>
        `;

        waypointsContainer.appendChild(waypointItem);
        waypointCounter++;

        // 绑定新输入框的事件
        const newInput = waypointItem.querySelector('.waypoint-input');
        const newSuggestions = waypointItem.querySelector('.suggestions');
        const removeBtn = waypointItem.querySelector('.remove-waypoint-btn');

        newInput.addEventListener('input', (e) => {
            handleSearch(e.target.value, newSuggestions, 'waypoint');
        });

        removeBtn.addEventListener('click', () => {
            waypointItem.remove();
            updateWaypointLabels();
        });

        updateStatus('已添加新途经点输入框 ➕');
    }

    function updateWaypointLabels() {
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');
        waypointItems.forEach((item, index) => {
            const label = item.querySelector('.waypoint-label');
            if (index === 0) {
                label.textContent = '🟢 起点';
            } else if (index === waypointItems.length - 1) {
                label.textContent = '🔴 终点';
            } else {
                label.textContent = `📍 途经点 ${String.fromCharCode(66 + index - 1)}`;
            }
        });
    }

    // --- 7. 标记管理 ---
    function addMarker(latlng, type, name) {
        const marker = L.marker(latlng, {
            icon: icons[type],
            draggable: true
        }).addTo(map);

        marker.bindPopup(createPopupContent(type, name, latlng));

        // 拖拽事件
        marker.on('dragend', (e) => {
            const newPos = e.target.getLatLng();
            handleMarkerDrag(newPos, type);
        });

        markers.push(marker);

        // 自动缩放到包含所有标记
        if (markers.length > 0) {
            const group = new L.featureGroup(markers);
            map.fitBounds(group.getBounds().pad(0.1));
        }
    }

    function createPopupContent(type, name, latlng) {
        const typeText = {
            start: '🟢 起点',
            end: '🔴 终点',
            waypoint: '📍 途经点'
        }[type];

        return `
            <div style="font-size: 14px; min-width: 160px;">
                <div style="font-weight: bold; color: #2c3e50; margin-bottom: 5px;">${typeText}</div>
                <div style="font-size: 12px; color: #7f8c8d; margin-bottom: 5px;">${name}</div>
                <div style="font-size: 11px; color: #95a5a6;">
                    经度: ${latlng.lng.toFixed(6)}<br>
                    纬度: ${latlng.lat.toFixed(6)}
                </div>
                <div style="margin-top: 5px; font-size: 12px; color: #3498db;">
                    💡 可拖拽调整位置
                </div>
            </div>
        `;
    }

    function handleMarkerDrag(newPos, type) {
        if (currentMode === 'simple') {
            if (type === 'start' && waypoints[0]) {
                waypoints[0] = { lat: newPos.lat, lon: newPos.lng, name: '起点' };
                startInput.value = `${newPos.lat.toFixed(6)}, ${newPos.lng.toFixed(6)}`;
            } else if (type === 'end' && waypoints[1]) {
                waypoints[1] = { lat: newPos.lat, lon: newPos.lng, name: '终点' };
                endInput.value = `${newPos.lat.toFixed(6)}, ${newPos.lng.toFixed(6)}`;
            }
        }
        // 多点模式的拖拽处理...
    }

    // --- 8. 路径规划 ---
    async function planRoute() {
        // 收集所有途经点
        const allWaypoints = collectWaypoints();

        if (allWaypoints.length < 2) {
            updateStatus('❌ 至少需要设置起点和终点');
            return;
        }

        updateStatus('🚀 正在计算路径，请稍候...');
        planRouteBtn.disabled = true;
        planRouteBtn.textContent = '计算中...';

        try {
            const response = await fetch(`${BACKEND_CONFIG.host}${BACKEND_CONFIG.endpoints.multiPointPath}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    waypoints: allWaypoints.map(wp => ({ lat: wp.lat, lon: wp.lon }))
                })
            });

            const data = await response.json();

            if (data.success) {
                displayRoute(data);
                updateStatus('✅ 路径规划完成！');
            } else {
                updateStatus(`❌ 路径规划失败: ${data.message}`);
            }

        } catch (error) {
            console.error('路径规划错误:', error);
            updateStatus('❌ 路径规划服务出错，请稍后再试');
        } finally {
            planRouteBtn.disabled = false;
            planRouteBtn.textContent = '🚀 规划路径';
        }
    }

    function collectWaypoints() {
        const collectedWaypoints = [];

        if (currentMode === 'simple') {
            // 简单模式：从输入框收集
            if (waypoints[0]) collectedWaypoints.push(waypoints[0]);
            if (waypoints[1]) collectedWaypoints.push(waypoints[1]);
        } else {
            // 多点模式：从所有输入框收集
            const waypointInputs = waypointsContainer.querySelectorAll('.waypoint-input');
            waypointInputs.forEach((input, index) => {
                if (input.value && waypoints[index]) {
                    collectedWaypoints.push(waypoints[index]);
                }
            });
        }

        return collectedWaypoints;
    }

    function displayRoute(routeData) {
        // 清除旧路径
        if (pathLayer) {
            map.removeLayer(pathLayer);
        }

        // 绘制新路径
        pathLayer = L.geoJSON(routeData.geoJson, {
            style: {
                color: '#2980b9',
                weight: 8,
                opacity: 0.9,
                smoothFactor: 1
            },
            onEachFeature: (feature, layer) => {
                if (feature.properties) {
                    const length = feature.properties.length || '未知';
                    const nodeCount = feature.properties.node_count || '未知';
                    const popupContent = `
                        <div style="font-size: 14px; min-width: 200px;">
                            <div style="font-weight: bold; color: #2c3e50; margin-bottom: 8px;">🛣️ 路径信息</div>
                            <div><strong>总长度:</strong> ${Math.round(length).toLocaleString()} 米</div>
                            <div><strong>节点数:</strong> ${nodeCount} 个</div>
                            ${routeData.segments_info ? `
                                <div style="margin-top: 8px; font-size: 12px; color: #7f8c8d;">
                                    <strong>包含 ${routeData.segments_info.length} 个路段</strong>
                                </div>
                            ` : ''}
                            <div style="margin-top: 8px; font-size: 12px; color: #3498db;">
                                点击查看详细分段信息
                            </div>
                        </div>
                    `;
                    layer.bindPopup(popupContent);
                }
            }
        }).addTo(map);

        // 缩放地图到路径范围
        if (pathLayer.getBounds().isValid()) {
            map.fitBounds(pathLayer.getBounds().pad(0.15));
        }

        // 显示路径信息
        showRouteInfo(routeData);
    }

    function showRouteInfo(routeData) {
        const totalDistance = Math.round(routeData.total_distance || routeData.pathDistance);
        const waypointCount = routeData.waypoint_count || waypoints.length;
        const estimatedTime = Math.round(totalDistance / 50); // 假设速度 50km/h

        totalDistanceEl.textContent = `${totalDistance.toLocaleString()} 米`;
        waypointCountEl.textContent = `${waypointCount} 个`;
        estimatedTimeEl.textContent = `${estimatedTime} 分钟`;

        // 显示分段详情
        if (routeData.segments_info && routeData.segments_info.length > 0) {
            segmentDetailsEl.innerHTML = `
                <div style="font-weight: 600; margin-bottom: 10px; color: #2c3e50;">📍 详细路段信息：</div>
                ${routeData.segments_info.map((segment, index) => `
                    <div class="segment-item">
                        <div class="segment-route">
                            第${index + 1}段: ${segment.from} → ${segment.to}
                        </div>
                        <div class="segment-distance">
                            距离: ${segment.distance.toLocaleString()} 米
                        </div>
                    </div>
                `).join('')}
            `;
        }

        routeInfo.style.display = 'block';
    }

    // --- 9. 清除功能 ---
    function clearRoute() {
        // 清除所有标记
        markers.forEach(marker => map.removeLayer(marker));
        markers = [];

        // 清除路径
        if (pathLayer) {
            map.removeLayer(pathLayer);
            pathLayer = null;
        }

        // 重置数据
        waypoints = [];

        // 清空输入框
        startInput.value = '';
        endInput.value = '';
        hideAllSuggestions();

        // 重置多点模式
        if (currentMode === 'multi') {
            waypointsContainer.innerHTML = `
                <div class="waypoint-item">
                    <span class="waypoint-label">🟢 起点</span>
                    <input type="text" class="waypoint-input" placeholder="点击地图或输入地点" autocomplete="off">
                    <div class="suggestions"></div>
                </div>
                <div class="waypoint-item">
                    <span class="waypoint-label">🔴 终点</span>
                    <input type="text" class="waypoint-input" placeholder="点击地图或输入地点" autocomplete="off">
                    <div class="suggestions"></div>
                </div>
            `;
            waypointCounter = 2;
        }

        // 隐藏路径信息
        routeInfo.style.display = 'none';

        updateStatus('已清除所有路径和标记 🔄');
    }

    // --- 10. 辅助功能 ---
    function updateStatus(message) {
        statusPanel.innerHTML = message;
    }

    function getUserLocation() {
        if ('geolocation' in navigator) {
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    const { latitude, longitude } = position.coords;
                    map.setView([latitude, longitude], 13);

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

    // --- 11. 启动应用 ---
    initMap();

    // 在控制台显示使用说明
    console.log('%c🗺️ Web GIS 多点路径规划系统已启动', 'color: #3498db; font-size: 16px; font-weight: bold;');
    console.log('新功能:');
    console.log('✅ 多点路径规划 - 支持添加多个途经点');
    console.log('✅ 地址自动补全 - 输入地名搜索位置');
    console.log('✅ 简单/多点模式切换');
    console.log('✅ 路径分段详情显示');
    console.log('');
    console.log('使用方法:');
    console.log('1. 选择简单模式或多点模式');
    console.log('2. 输入地点或点击地图设置途经点');
    console.log('3. 点击"规划路径"开始计算');
});