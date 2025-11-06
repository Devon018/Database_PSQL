// 确保 DOM 加载完成后再执行
document.addEventListener('DOMContentLoaded', () => {

    // --- 1. 全局变量和配置 ---
    let map;
    let waypoints = []; // 存储所有途经点数据
    let blockedPoints = []; // 存储所有不可达点数据
    let markers = []; // 存储所有标记
    let pathLayer = null; // 路径图层
    let currentActiveInput = null; // 当前激活的输入框
    let waypointCounter = 1; // 途经点计数器 (从A开始)
    let isAddingBlockedPoint = false; // 是否正在添加不可达点模式

    // UI 元素
    const routePlannerPanel = document.getElementById('route-planner-panel');
    const statusPanel = document.getElementById('status-panel');
    const mapTips = document.getElementById('map-tips');
    const waypointsContainer = document.getElementById('waypoints-container');

    // 多点模式按钮和元素
    const addWaypointSmallBtn = document.getElementById('add-waypoint-sm');
    const addBlockedPointBtn = document.getElementById('add-blocked-point');
    const planRouteBtn = document.getElementById('plan-route');
    const clearRouteBtn = document.getElementById('clear-route');

    // 结果显示
    const routeInfo = document.getElementById('route-info');
    const totalDistanceEl = document.getElementById('total-distance');
    const waypointCountEl = document.getElementById('waypoint-count');
    const estimatedTimeEl = document.getElementById('estimated-time');
    const segmentDetailsEl = document.getElementById('segment-details');

    // 后端配置 - Flask Python API
    const BACKEND_CONFIG = {
        host: "/api",  // 使用相对路径，通过Nginx代理
        endpoints: {
            search: "/api/search-locations",      // 添加 /api 前缀
            multiPointPath: "/api/multi-point-path"  // 添加 /api 前缀
        }
    };

    // 标记图标
    const icons = {
        start: L.divIcon({
            html: '<div style="position: relative; background: #27ae60; border-radius: 50%; width: 24px; height: 24px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.4);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 14px;">S</div></div>',
            iconSize: [24, 24],
            className: 'custom-marker start-marker'
        }),
        end: L.divIcon({
            html: '<div style="position: relative; background: #e74c3c; border-radius: 50%; width: 24px; height: 24px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.4);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 14px;">E</div></div>',
            iconSize: [24, 24],
            className: 'custom-marker end-marker'
        }),
        waypoint: (letter) => L.divIcon({
            html: `<div style="position: relative; background: #f39c12; border-radius: 50%; width: 20px; height: 20px; border: 2px solid white; box-shadow: 0 2px 6px rgba(0,0,0,0.3);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-weight: bold; font-size: 12px;">${letter}</div></div>`,
            iconSize: [20, 20],
            className: 'custom-marker waypoint-marker'
        }),
        blocked: L.divIcon({
            html: '<div style="position: relative; background: #e74c3c; border-radius: 50%; width: 24px; height: 24px; border: 3px solid white; box-shadow: 0 2px 8px rgba(0,0,0,0.4);"><div style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); color: white; font-size: 18px; font-weight: bold; line-height: 1;">✕</div></div>',
            iconSize: [24, 24],
            className: 'custom-marker blocked-marker'
        })
    };

    // --- 2. 初始化 ---
    function initMap() {
        // 初始化地图
        map = L.map('map').setView([31.026, 121.432], 15); // 上海交通大学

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

        // 初始化输入框事件
        initWaypointInputs();
    }

    function bindUIEvents() {
        // 多点模式按钮
        addWaypointSmallBtn.addEventListener('click', addWaypointInput);

        // 不可达点按钮
        addBlockedPointBtn.addEventListener('click', toggleBlockedPointMode);

        // 操作按钮
        planRouteBtn.addEventListener('click', planRoute);
        clearRouteBtn.addEventListener('click', clearRoute);

        // 点击其他地方关闭建议列表
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.waypoint-item')) {
                hideAllSuggestions();
            }
        });

        // 提示面板切换
        const toggleTipsBtn = document.getElementById('toggle-tips');
        if (toggleTipsBtn) {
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
    }

    // --- 3. 输入框管理 ---
    function initWaypointInputs() {
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');
        waypointItems.forEach((item, index) => {
            const input = item.querySelector('.waypoint-input');
            const suggestions = item.querySelector('.suggestions');

            // 存储输入框引用
            input.dataset.index = index;

            // 输入框获得焦点时设置为当前激活状态
            input.addEventListener('focus', () => {
                currentActiveInput = input;
                highlightWaypointInput(index);
            });

            // 输入框失去焦点时清除激活状态
            input.addEventListener('blur', () => {
                setTimeout(() => {
                    if (currentActiveInput === input) {
                        currentActiveInput = null;
                        unhighlightWaypointInput(index);
                    }
                }, 200);
            });

            // 绑定搜索事件
            input.addEventListener('input', (e) => {
                handleSearch(e.target.value, suggestions, index);
            });

            // 绑定删除按钮事件
            const removeBtn = item.querySelector('.remove-waypoint-btn');
            if (removeBtn) {
                removeBtn.addEventListener('click', () => {
                    removeWaypoint(index);
                });
            }
        });
    }

    function highlightWaypointInput(index) {
        const allInputs = waypointsContainer.querySelectorAll('.waypoint-item');
        allInputs.forEach((item, i) => {
            if (i === index) {
                item.style.border = '2px solid #3498db';
                item.style.boxShadow = '0 0 10px rgba(52, 152, 219, 0.3)';
            } else {
                item.style.border = '1px solid #e1e8ed';
                item.style.boxShadow = 'none';
            }
        });
    }

    function unhighlightWaypointInput(index) {
        const item = waypointsContainer.querySelectorAll('.waypoint-item')[index];
        if (item) {
            item.style.border = '1px solid #e1e8ed';
            item.style.boxShadow = 'none';
        }
    }

    // --- 4. 地图点击处理 ---
    function handleMapClick(e) {
        const latlng = e.latlng;

        // 如果处于不可达点模式，添加不可达点
        if (isAddingBlockedPoint) {
            addBlockedPoint(latlng);
            return;
        }

        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');

        // 找到第一个没有值的输入框，或者当前激活的输入框
        let targetIndex = -1;

        if (currentActiveInput) {
            // 如果有激活的输入框，使用它
            targetIndex = parseInt(currentActiveInput.dataset.index);
        } else {
            // 否则找到第一个空的输入框
            for (let i = 0; i < waypointItems.length; i++) {
                const input = waypointItems[i].querySelector('.waypoint-input');
                if (!input.value) {
                    targetIndex = i;
                    break;
                }
            }
        }

        if (targetIndex === -1) {
            updateStatus('所有输入框已满，请先清除路径或添加新途经点 🔄');
            return;
        }

        const targetItem = waypointItems[targetIndex];
        const input = targetItem.querySelector('.waypoint-input');
        const label = targetItem.querySelector('.waypoint-label').textContent;

        // 清除该位置的旧标记（如果存在）
        if (waypoints[targetIndex] && waypoints[targetIndex].marker) {
            map.removeLayer(waypoints[targetIndex].marker);
        }

        // 设置数据（名称会在updateLocationDisplay中更新为最近的地名）
        waypoints[targetIndex] = {
            lat: latlng.lat,
            lon: latlng.lng,
            name: null // 将在updateLocationDisplay中更新
        };

        // 设置输入框显示 - 使用地名+坐标格式
        updateLocationDisplay(latlng.lat, latlng.lng, input, targetIndex);

        // 添加标记
        const iconType = targetIndex === 0 ? 'start' :
                         (targetIndex === waypointItems.length - 1 ? 'end' : 'waypoint');
        const iconLetter = targetIndex === 0 ? 'S' :
                         (targetIndex === waypointItems.length - 1 ? 'E' :
                          String.fromCharCode(65 + targetIndex - 1)); // 途经点从A开始

        const marker = addMarker(latlng, iconType, iconLetter, label);

        // 存储标记到waypoints数组中
        waypoints[targetIndex].marker = marker;

        updateStatus(`已设置${label} (位置 ${targetIndex + 1}/${waypointItems.length}) 📍`);
    }

    // --- 5. 不可达点管理 ---
    function toggleBlockedPointMode() {
        isAddingBlockedPoint = !isAddingBlockedPoint;

        if (isAddingBlockedPoint) {
            addBlockedPointBtn.classList.add('active');
            addBlockedPointBtn.title = '退出不可达点模式';
            map.getContainer().style.cursor = 'crosshair';
            updateStatus('🚫 不可达点模式已开启，点击地图添加不可达点');
        } else {
            addBlockedPointBtn.classList.remove('active');
            addBlockedPointBtn.title = '添加不可达点';
            map.getContainer().style.cursor = '';
            updateStatus('✅ 不可达点模式已关闭');
        }
    }

    async function addBlockedPoint(latlng) {
        try {
            console.log('🚫 添加不可达点:', latlng);

            // 查找最近的地名
            const nearestLocationName = await findNearestLocation(latlng.lat, latlng.lng);

            // 创建不可达点数据
            const blockedPoint = {
                lat: latlng.lat,
                lon: latlng.lng,
                name: nearestLocationName,
                id: Date.now() // 使用时间戳作为唯一ID
            };

            // 创建不可达点标记
            const marker = addMarker([latlng.lat, latlng.lng], 'blocked', null, nearestLocationName);

            // 存储标记引用
            blockedPoint.marker = marker;
            blockedPoints.push(blockedPoint);

            console.log(`已添加不可达点: ${nearestLocationName} [${latlng.lat.toFixed(6)}, ${latlng.lng.toFixed(6)}]`);
            updateStatus(`已添加不可达点: ${nearestLocationName} 🚫`);

            // 如果已规划路径，重新规划以避开新点
            if (pathLayer) {
                console.log('重新规划路径以避开不可达点...');
                planRoute();
            }

        } catch (error) {
            console.error('添加不可达点失败:', error);
            updateStatus('❌ 添加不可达点失败');
        }
    }

    function removeBlockedPoint(id) {
        const index = blockedPoints.findIndex(point => point.id === id);
        if (index !== -1) {
            const point = blockedPoints[index];

            // 移除标记
            if (point.marker) {
                map.removeLayer(point.marker);
            }

            // 从数组中移除
            blockedPoints.splice(index, 1);

            console.log(`已移除不可达点: ${point.name}`);
            updateStatus(`已移除不可达点: ${point.name} ✅`);

            // 重新规划路径
            if (pathLayer) {
                planRoute();
            }
        }
    }

    // --- 6. 地址搜索和地名查找 ---
    async function findNearestLocation(lat, lng) {
        try {
            console.log(`🔍 查找最近地名: [${lat}, ${lng}]`);
            // 使用通用关键词搜索，结合坐标进行周边搜索
            const response = await fetch(`${BACKEND_CONFIG.host}${BACKEND_CONFIG.endpoints.search}?q=节点&lat=${lat}&lon=${lng}&limit=1`);
            const data = await response.json();

            if (data.suggestions && data.suggestions.length > 0) {
                const suggestion = data.suggestions[0];
                // 构造更有意义的名称
                const locationName = suggestion.name || `位置 ${suggestion.id}`;
                console.log(`找到最近地名: ${locationName} (ID: ${suggestion.id})`);
                return locationName;
            }
        } catch (error) {
            console.warn('查找最近地名失败:', error);
        }

        // 如果查找失败，返回默认值
        return `位置点`;
    }

    async function updateLocationDisplay(lat, lng, input, markerIndex, preferredName = null) {
        try {
            // 确定显示的地名
            let locationName;
            if (preferredName) {
                // 如果提供了首选地名（来自搜索），使用它
                locationName = preferredName;
                console.log(`使用搜索结果地名: ${locationName}`);
            } else {
                // 否则查找最近的地名（来自地图点击）
                locationName = await findNearestLocation(lat, lng);
                console.log(`使用最近地名: ${locationName}`);
            }

            const displayValue = `${locationName} (${lat.toFixed(6)}, ${lng.toFixed(6)})`;

            // 使用标志位防止触发搜索
            input.isSettingValue = true;
            input.value = displayValue;
            input.isSettingValue = false;

            // 更新waypoints数组中的名称
            if (waypoints[markerIndex]) {
                waypoints[markerIndex].name = locationName;
                // 同时更新标记弹窗内容
                if (waypoints[markerIndex].marker) {
                    const label = markerIndex === 0 ? 'start' :
                                 (markerIndex === waypointsContainer.querySelectorAll('.waypoint-item').length - 1 ? 'end' : 'waypoint');
                    const iconLetter = markerIndex === 0 ? 'S' :
                                     (markerIndex === waypointsContainer.querySelectorAll('.waypoint-item').length - 1 ? 'E' :
                                      String.fromCharCode(65 + markerIndex - 1));
                    waypoints[markerIndex].marker.setPopupContent(createPopupContent(label, locationName, [lat, lng]));
                }
            }

            console.log(`更新显示: ${displayValue}`);
        } catch (error) {
            console.error('更新位置显示失败:', error);
            // 降级处理：只显示坐标
            const fallbackValue = `未知位置 (${lat.toFixed(6)}, ${lng.toFixed(6)})`;
            input.isSettingValue = true;
            input.value = fallbackValue;
            input.isSettingValue = false;
        }
    }

    async function handleSearch(query, suggestionsContainer, index) {
        // 如果正在设置值，跳过搜索
        const input = suggestionsContainer.previousElementSibling;
        if (input && input.isSettingValue) {
            console.log('正在设置值，跳过搜索');
            return;
        }

        if (query.length < 1) {
            hideSuggestions(suggestionsContainer);
            return;
        }

        try {
            console.log('开始搜索:', query);
            const response = await fetch(`${BACKEND_CONFIG.host}${BACKEND_CONFIG.endpoints.search}?q=${encodeURIComponent(query)}`);
            const data = await response.json();

            showSuggestions(data.suggestions, suggestionsContainer, index);
        } catch (error) {
            console.error('搜索失败:', error);
            hideSuggestions(suggestionsContainer);
        }
    }

    function showSuggestions(suggestions, container, index) {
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
            item.addEventListener('click', (e) => {
                e.preventDefault(); // 防止默认行为
                e.stopPropagation(); // 阻止事件冒泡

                const lat = parseFloat(item.dataset.lat);
                const lon = parseFloat(item.dataset.lon);
                const name = item.dataset.name;

                console.log('点击了搜索建议:', name);

                selectLocation(lat, lon, name, index);
                hideSuggestions(container); // 选择后自动收起

                // 确保输入框失去焦点，防止重新触发搜索
                const input = container.closest('.waypoint-item').querySelector('.waypoint-input');
                if (input) {
                    input.blur();
                }
            });
        });
    }

    function hideSuggestions(container) {
        console.log('隐藏搜索建议下拉框');
        container.style.display = 'none';
        container.innerHTML = '';

        // 移除所有相关的事件监听器（防止内存泄漏）
        const suggestionItems = container.querySelectorAll('.suggestion-item');
        suggestionItems.forEach(item => {
            item.replaceWith(item.cloneNode(false));
        });
    }

    function hideAllSuggestions() {
        document.querySelectorAll('.suggestions').forEach(suggestions => {
            hideSuggestions(suggestions);
        });
    }

    function selectLocation(lat, lon, name, index) {
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');
        const targetItem = waypointItems[index];
        const input = targetItem.querySelector('.waypoint-input');
        const label = targetItem.querySelector('.waypoint-label').textContent;

        // 清除该位置的旧标记（如果存在）
        if (waypoints[index] && waypoints[index].marker) {
            map.removeLayer(waypoints[index].marker);
        }

        // 设置数据（名称会在updateLocationDisplay中处理）
        waypoints[index] = { lat, lon, name: name };

        // 设置输入框显示 - 使用搜索的地名+坐标格式
        updateLocationDisplay(lat, lon, input, index, name);

        // 添加标记
        const iconType = index === 0 ? 'start' :
                         (index === waypointItems.length - 1 ? 'end' : 'waypoint');
        const iconLetter = index === 0 ? 'S' :
                         (index === waypointItems.length - 1 ? 'E' :
                          String.fromCharCode(65 + index - 1)); // 途经点从A开始

        const marker = addMarker([lat, lon], iconType, iconLetter, name);

        // 将标记存储到waypoints数组中
        waypoints[index].marker = marker;

        updateStatus(`已设置${label}: ${name} 📍`);
    }

    // --- 6. 途经点管理 ---
    function addWaypointInput() {
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');

        console.log('➕ 添加途经点 - 当前输入框数量:', waypointItems.length, 'waypoints数据:', waypoints.map((w, i) => w?.name || 'null'));

        // 如果当前只有起点和终点（2个输入框），则在终点前插入途经点
        if (waypointItems.length === 2) {
            const newWaypointItem = document.createElement('div');
            newWaypointItem.className = 'waypoint-item';

            newWaypointItem.innerHTML = `
                <span class="waypoint-label">📍 途经点 A</span>
                <input type="text" class="waypoint-input" placeholder="点击地图或输入地点" autocomplete="off" data-index="1">
                <div class="suggestions"></div>
                <button class="remove-waypoint-btn" style="margin-left: 10px; padding: 5px 10px; background: #e74c3c; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 12px;">删除</button>
            `;

            // 在终点前插入新途经点
            const endPointItem = waypointItems[1];
            waypointsContainer.insertBefore(newWaypointItem, endPointItem);

            // 更新终点输入框的data-index
            const endInput = endPointItem.querySelector('.waypoint-input');
            endInput.dataset.index = '2';

            // 调整waypoints数组结构：在终点位置插入null，为新途经点腾出位置
            if (waypoints.length >= 2) {
                // 如果有终点数据，将其移动到新位置（索引2）
                const endData = waypoints[1];
                waypoints[1] = null; // 新途经点位置，等待用户输入
                waypoints[2] = endData; // 终点数据移动到新位置
                console.log('调整waypoints数组结构:', waypoints.map((w, i) => w?.name || 'null'));
            }

        } else {
            // 如果已经有途经点，正常添加新的途经点
            const letter = String.fromCharCode(65 + waypointItems.length - 2); // 从A开始计算
            const newWaypointItem = document.createElement('div');
            newWaypointItem.className = 'waypoint-item';

            newWaypointItem.innerHTML = `
                <span class="waypoint-label">📍 途经点 ${letter}</span>
                <input type="text" class="waypoint-input" placeholder="点击地图或输入地点" autocomplete="off" data-index="${waypointItems.length - 1}">
                <div class="suggestions"></div>
                <button class="remove-waypoint-btn" style="margin-left: 10px; padding: 5px 10px; background: #e74c3c; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 12px;">删除</button>
            `;

            // 在终点前插入新途经点
            const endPointItem = waypointItems[waypointItems.length - 1];
            waypointsContainer.insertBefore(newWaypointItem, endPointItem);

            // 调整waypoints数组：在终点前插入null
            const endData = waypoints[waypointItems.length - 1];
            waypoints[waypointItems.length - 1] = null; // 新途经点位置
            waypoints[waypointItems.length] = endData; // 终点数据移动
        }

        // 重新初始化所有输入框
        initWaypointInputs();

        // 更新所有标签和图标
        updateWaypointLabels();
        updateExistingMarkers();

        updateStatus('已添加新途经点输入框 ➕');
    }

    function removeWaypoint(index) {
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');

        console.log('🗑️ 删除途经点 - 索引:', index, '当前输入框数量:', waypointItems.length);
        console.log('删除前waypoints数据:', waypoints.map((w, i) => w?.name || 'null'));

        // 先删除要删除的途径点的标记
        if (waypoints[index] && waypoints[index].marker) {
            console.log('删除途径点标记:', waypoints[index].name);
            map.removeLayer(waypoints[index].marker);
            waypoints[index].marker = null;
        }

        // 删除DOM元素
        if (index < waypointItems.length) {
            waypointItems[index].remove();
        }

        // 重新设置数据 - 调整waypoints数组
        const removedWaypoint = waypoints[index];
        waypoints = waypoints.filter((_, i) => i !== index);
        console.log('删除后waypoints数据:', waypoints.map((w, i) => w?.name || 'null'));

        // 重新初始化所有输入框
        initWaypointInputs();

        // 更新所有标签
        updateWaypointLabels();

        // 更新所有现有标记的图标和位置
        updateExistingMarkers();

        updateStatus('已删除途经点 🗑️');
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
                const letter = String.fromCharCode(65 + index - 1); // 途经点从A开始
                label.textContent = `📍 途经点 ${letter}`;
            }
        });

        // 更新waypointCounter
        waypointCounter = waypointItems.length;
    }

    // --- 7. 标记管理 ---
    function addMarker(latlng, iconType, iconLetter, name) {
        const icon = iconType === 'waypoint' ? icons.waypoint(iconLetter) : icons[iconType];

        const marker = L.marker(latlng, {
            icon: icon,
            draggable: true
        }).addTo(map);

        marker.bindPopup(createPopupContent(iconType, name, latlng));

        // 拖拽事件
        marker.on('dragend', (e) => {
            const newPos = e.target.getLatLng();
            handleMarkerDrag(newPos, Array.from(markers).indexOf(marker));
        });

        markers.push(marker);

        // 自动缩放到包含所有标记
        if (markers.length > 0) {
            const group = new L.featureGroup(markers);
            map.fitBounds(group.getBounds().pad(0.1));
        }

        // 返回创建的标记
        return marker;
    }

    function createPopupContent(type, name, latlng) {
        const typeText = {
            start: '🟢 起点',
            end: '🔴 终点',
            waypoint: '📍 途经点',
            blocked: '🚫 不可达点'
        }[type];

        // 处理不同格式的坐标输入
        let lat, lng;
        if (Array.isArray(latlng)) {
            // 如果是数组格式 [lat, lng]
            lat = latlng[0];
            lng = latlng[1];
        } else if (latlng.lat !== undefined && latlng.lng !== undefined) {
            // 如果是对象格式 {lat, lng}
            lat = latlng.lat;
            lng = latlng.lng;
        } else {
            // 如果格式无法识别，使用默认值
            lat = 0;
            lng = 0;
        }

        return `
            <div style="font-size: 14px; min-width: 160px;">
                <div style="font-weight: bold; color: #2c3e50; margin-bottom: 5px;">${typeText}</div>
                <div style="font-size: 12px; color: #7f8c8d; margin-bottom: 5px;">${name}</div>
                <div style="font-size: 11px; color: #95a5a6;">
                    经度: ${lng.toFixed(6)}<br>
                    纬度: ${lat.toFixed(6)}
                </div>
                <div style="margin-top: 5px; font-size: 12px; color: #3498db;">
                    💡 可拖拽调整位置
                </div>
            </div>
        `;
    }

    function updateExistingMarkers() {
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');

        console.log('🔄 更新现有标记 - 输入框数量:', waypointItems.length, 'waypoints数量:', waypoints.length);

        // 清除所有现有标记，然后重新创建正确的标记
        waypoints.forEach((waypoint, index) => {
            if (waypoint && waypoint.marker) {
                console.log(`清除旧标记[${index}]: ${waypoint.name}`);
                map.removeLayer(waypoint.marker);
                waypoint.marker = null;
            }
        });

        // 根据当前DOM结构重新创建标记
        waypointItems.forEach((item, index) => {
            const input = item.querySelector('.waypoint-input');
            const label = item.querySelector('.waypoint-label').textContent;

            // 检查是否有对应的waypoints数据且输入框有值
            if (waypoints[index] && input.value) {
                const lat = waypoints[index].lat;
                const lon = waypoints[index].lon;
                const name = waypoints[index].name;

                console.log(`重新创建标记[${index}]: ${name}, 位置: [${lat}, ${lon}]`);

                // 根据当前在界面中的位置确定标记类型
                let iconType, iconLetter;
                if (index === 0) {
                    iconType = 'start';
                    iconLetter = 'S';
                } else if (index === waypointItems.length - 1) {
                    iconType = 'end';
                    iconLetter = 'E';
                } else {
                    iconType = 'waypoint';
                    iconLetter = String.fromCharCode(65 + index - 1); // A, B, C...
                }

                console.log(`创建新标记: ${iconType} - ${iconLetter}`);

                // 创建新标记并存储到waypoints数组中
                const marker = addMarker([lat, lon], iconType, iconLetter, name);
                waypoints[index].marker = marker;
            } else {
                console.log(`跳过标记[${index}]: 无数据或输入框为空`);
            }
        });
    }

    function handleMarkerDrag(newPos, markerIndex) {
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');
        console.log('🎯 拖拽标记 - 索引:', markerIndex, '新位置:', newPos);

        if (markerIndex < waypointItems.length && waypoints[markerIndex]) {
            // 保留标记引用
            const marker = waypoints[markerIndex].marker;
            const name = waypoints[markerIndex].name;

            // 更新数据
            waypoints[markerIndex] = {
                lat: newPos.lat,
                lon: newPos.lng,
                name: name,
                marker: marker // 保留标记引用
            };

            // 更新输入框显示 - 使用最近的地名+坐标格式
            const input = waypointItems[markerIndex].querySelector('.waypoint-input');
            const newLat = newPos.lat.toFixed(6);
            const newLng = newPos.lng.toFixed(6);

            // 异步查找最近的地名并更新显示
            updateLocationDisplay(newPos.lat, newPos.lng, input, markerIndex);

            console.log(`已更新位置: [${newLat}, ${newLng}]`);

            // 如果已经规划了路径，自动重新规划
            if (pathLayer) {
                console.log('🔄 自动重新规划路径...');
                planRoute();
            }

            updateStatus(`已更新位置: [${newLat}, ${newLng}] 📍`);
        }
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
                    waypoints: allWaypoints.map(wp => ({ lat: wp.lat, lon: wp.lon })),
                    blocked_points: blockedPoints.map(bp => ({ lat: bp.lat, lon: bp.lon }))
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
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');
        const collectedWaypoints = [];

        waypointItems.forEach((item, index) => {
            const input = item.querySelector('.waypoint-input');
            if (input.value && waypoints[index]) {
                collectedWaypoints.push(waypoints[index]);
            }
        });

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
        const waypointCount = routeData.waypoint_count || collectWaypoints().length;
        const estimatedTime = Math.round(totalDistance / 50); // 假设速度 50km/h

        totalDistanceEl.textContent = `${totalDistance.toLocaleString()} 米`;
        waypointCountEl.textContent = `${waypointCount} 个`;
        estimatedTimeEl.textContent = `${estimatedTime} 分钟`;

        // 隐藏详细路段信息，保持界面简洁
        segmentDetailsEl.innerHTML = '';

        routeInfo.style.display = 'block';
    }

    // --- 9. 清除功能 ---
    function clearRoute() {
        console.log('🧹 开始清除路径 - 当前标记状态:', {
            waypointsCount: waypoints.length,
            blockedPointsCount: blockedPoints.length,
            markersCount: markers.length,
            waypointsWithMarkers: waypoints.filter(wp => wp && wp.marker).length,
            blockedPointsWithMarkers: blockedPoints.filter(bp => bp && bp.marker).length
        });

        // 方法1: 清除waypoints数组中的所有标记
        waypoints.forEach((waypoint, index) => {
            if (waypoint && waypoint.marker) {
                console.log(`移除waypoint[${index}]的标记:`, waypoint.name);
                try {
                    map.removeLayer(waypoint.marker);
                } catch (e) {
                    console.warn(`移除waypoint[${index}]标记失败:`, e);
                }
                waypoint.marker = null; // 清除引用
            }
        });

        // 清除不可达点标记
        console.log('清除不可达点数组中的', blockedPoints.length, '个标记');
        blockedPoints.forEach((blockedPoint, index) => {
            if (blockedPoint && blockedPoint.marker) {
                console.log(`移除不可达点[${index}]的标记:`, blockedPoint.name);
                try {
                    map.removeLayer(blockedPoint.marker);
                } catch (e) {
                    console.warn(`移除不可达点[${index}]标记失败:`, e);
                }
                blockedPoint.marker = null; // 清除引用
            }
        });

        // 方法2: 清除全局markers数组中的所有标记
        console.log('清除全局markers数组中的', markers.length, '个标记');
        markers.forEach((marker, index) => {
            if (marker) {
                try {
                    map.removeLayer(marker);
                } catch (e) {
                    console.warn(`移除markers[${index}]标记失败:`, e);
                }
            }
        });
        markers = [];

        // 方法3: 最彻底的方式 - 清除地图上所有标记层
        console.log('执行彻底清理 - 清除地图上所有标记');
        map.eachLayer((layer) => {
            if (layer instanceof L.Marker) {
                console.log('发现并移除地图上的标记:', layer);
                map.removeLayer(layer);
            }
        });

        // 清除路径
        if (pathLayer) {
            map.removeLayer(pathLayer);
            pathLayer = null;
        }

        // 重置数据
        waypoints = [];
        blockedPoints = [];

        // 清空输入框
        const waypointItems = waypointsContainer.querySelectorAll('.waypoint-item');
        waypointItems.forEach(item => {
            const input = item.querySelector('.waypoint-input');
            input.value = '';
        });

        // 隐藏所有建议
        hideAllSuggestions();

        // 隐藏路径信息
        routeInfo.style.display = 'none';

        // 重置计数器
        waypointCounter = 2;

        console.log('✅ 清除完成 - 所有标记已被移除');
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
    console.log('%c🗺️ Web GIS 路径规划系统已启动', 'color: #3498db; font-size: 16px; font-weight: bold;');
    console.log('🔧 修复内容:');
    console.log('✅ 删除简单模式，仅保留多点模式');
    console.log('✅ 修复清除路径时标记未完全清除的问题');
    console.log('✅ 自动补全选择后自动收起搜索框');
    console.log('✅ 支持点击任意输入框后在地图上选择对应位置');
    console.log('');
    console.log('🎯 使用方法:');
    console.log('1. 点击任意输入框激活该输入框');
    console.log('2. 点击地图或搜索设置位置');
    console.log('3. 添加更多途经点（可选）');
    console.log('4. 点击"规划路径"开始计算');
});