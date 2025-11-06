/**
 * 地图管理器
 * 负责地图初始化、图层管理、交互功能
 */
class MapManager {
    constructor() {
        this.map = null;
        this.nodeLayer = null;
        this.edgeLayer = null;
        this.selectedLayer = null;
        this.nodes = new Map(); // 存储节点数据
        this.edges = new Map(); // 存储边数据
        this.selectedNodes = new Set(); // 选中的节点ID
        this.selectedEdges = new Set(); // 选中的边ID
        this.mode = 'node'; // 模式: 'node', 'edge', 'add-node', 'add-edge'
        this.nodeMarkers = new Map(); // 节点标记物
        this.edgePolylines = new Map(); // 边的线段
        this.showNodes = true;
        this.showEdges = true;
        this.showLabels = false;
        this.highlightSelected = true;

        // 添加节点相关状态
        this.addModeFirstNode = null; // 添加路径模式的第一个节点
        this.tempEdgeMarker = null; // 临时路径标记

        // 编辑节点相关状态
        this.editingNodeId = null; // 正在编辑的节点ID
        this.originalNodeName = null; // 原始节点名称

        // API基础URL配置
        this.apiBaseUrl = '/manage-api';
    }

    /**
     * 初始化地图
     */
    init() {
        // 创建地图，中心点设置在上海交通大学
        this.map = L.map('map').setView([31.026, 121.432], 15);

        // 添加底图
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '© OpenStreetMap contributors',
            maxZoom: 19
        }).addTo(this.map);

        // 创建图层
        this.createLayers();

        // 添加地图事件
        this.setupMapEvents();

        this.log('地图初始化完成', 'success');
    }

    /**
     * 创建图层
     */
    createLayers() {
        // 节点图层
        this.nodeLayer = L.layerGroup().addTo(this.map);

        // 边图层
        this.edgeLayer = L.layerGroup().addTo(this.map);

        // 选中项图层
        this.selectedLayer = L.layerGroup().addTo(this.map);
    }

    /**
     * 设置地图事件
     */
    setupMapEvents() {
        // 地图点击事件
        this.map.on('click', (e) => {
            this.handleMapClick(e);
        });

        // 地图缩放事件
        this.map.on('zoomend', () => {
            this.updateLabels();
        });
    }

    /**
     * 处理地图点击
     */
    handleMapClick(e) {
        if (this.mode === 'node') {
            this.selectNearestNode(e.latlng);
        } else if (this.mode === 'edge') {
            this.selectNearestEdge(e.latlng);
        } else if (this.mode === 'add-node') {
            this.handleAddNodeClick(e.latlng);
        } else if (this.mode === 'add-edge') {
            this.handleAddEdgeClick(e.latlng);
        }
    }

    /**
     * 加载节点数据
     */
    loadNodes(nodes) {
        this.nodes.clear();
        this.nodeMarkers.clear();
        this.nodeLayer.clearLayers();

        nodes.forEach(node => {
            this.nodes.set(node.id, node);

            const marker = this.createNodeMarker(node);
            this.nodeMarkers.set(node.id, marker);
            marker.addTo(this.nodeLayer);
        });

        this.updateNodeCount();
        this.log(`加载了 ${nodes.length} 个节点`, 'info');
    }

    /**
     * 创建节点标记
     */
    createNodeMarker(node) {
        const lat = node.lat;
        const lng = node.lon;

        const marker = L.circleMarker([lat, lng], {
            radius: 6,
            fillColor: '#3388ff',
            color: '#fff',
            weight: 2,
            opacity: 1,
            fillOpacity: 0.7
        });

        // 只在悬停时显示节点信息，不永久显示
        marker.bindTooltip(`节点 ${node.id}`, {
            permanent: false,
            direction: 'top',
            className: 'node-label-tooltip'
        });

        // 节点点击事件
        marker.on('click', () => {
            this.toggleNodeSelection(node.id);
        });

        // 节点悬停事件
        marker.on('mouseover', () => {
            this.highlightNode(node.id);
        });

        marker.on('mouseout', () => {
            this.unhighlightNode(node.id);
        });

        return marker;
    }

    /**
     * 加载边数据
     */
    loadEdges(edges) {
        this.edges.clear();
        this.edgePolylines.clear();
        this.edgeLayer.clearLayers();

        edges.forEach(edge => {
            this.edges.set(edge.id, edge);

            const polyline = this.createEdgePolyline(edge);
            this.edgePolylines.set(edge.id, polyline);
            polyline.addTo(this.edgeLayer);
        });

        this.updateEdgeCount();
        this.log(`加载了 ${edges.length} 条边`, 'info');
    }

    /**
     * 创建边线段
     */
    createEdgePolyline(edge) {
        const startNode = this.nodes.get(edge.start_node_id);
        const endNode = this.nodes.get(edge.end_node_id);

        if (!startNode || !endNode) {
            console.warn(`边 ${edge.id} 的节点不存在`, edge);
            return null;
        }

        const polyline = L.polyline([
            [startNode.lat, startNode.lon],
            [endNode.lat, endNode.lon]
        ], {
            color: '#666',
            weight: 3,
            opacity: 0.6
        });

        // 不显示边标签，节约资源
        // 边点击事件
        polyline.on('click', () => {
            this.toggleEdgeSelection(edge.id);
        });

        // 边悬停事件
        polyline.on('mouseover', () => {
            this.highlightEdge(edge.id);
        });

        polyline.on('mouseout', () => {
            this.unhighlightEdge(edge.id);
        });

        return polyline;
    }

    /**
     * 选择最近的节点
     */
    selectNearestNode(latlng) {
        let nearestNode = null;
        let minDistance = Infinity;

        this.nodes.forEach((node, nodeId) => {
            const distance = latlng.distanceTo([node.lat, node.lon]);
            if (distance < minDistance && distance < 50) { // 50米内
                minDistance = distance;
                nearestNode = nodeId;
            }
        });

        if (nearestNode !== null) {
            this.toggleNodeSelection(nearestNode);
        }
    }

    /**
     * 选择最近的边
     */
    selectNearestEdge(latlng) {
        let nearestEdge = null;
        let minDistance = Infinity;

        this.edgePolylines.forEach((polyline, edgeId) => {
            const distance = latlng.distanceTo(polyline.getLatLngs()[0]);
            if (distance < minDistance && distance < 30) { // 30米内
                minDistance = distance;
                nearestEdge = edgeId;
            }
        });

        if (nearestEdge !== null) {
            this.toggleEdgeSelection(nearestEdge);
        }
    }

    /**
     * 切换节点选择状态
     */
    toggleNodeSelection(nodeId) {
        if (this.selectedNodes.has(nodeId)) {
            this.selectedNodes.delete(nodeId);
            this.unselectNode(nodeId);
        } else {
            this.selectedNodes.add(nodeId);
            this.selectNode(nodeId);
        }

        this.updateSelectionInfo();
        this.updateDeleteStats();

        // 更新编辑控件
        this.updateEditNodeControls();
    }

    /**
     * 切换边选择状态
     */
    toggleEdgeSelection(edgeId) {
        if (this.selectedEdges.has(edgeId)) {
            this.selectedEdges.delete(edgeId);
            this.unselectEdge(edgeId);
        } else {
            this.selectedEdges.add(edgeId);
            this.selectEdge(edgeId);
        }

        this.updateSelectionInfo();
        this.updateDeleteStats();
    }

    /**
     * 选中节点
     */
    selectNode(nodeId) {
        const marker = this.nodeMarkers.get(nodeId);
        if (marker) {
            marker.setStyle({
                fillColor: '#ff4444',
                color: '#ff0000',
                weight: 3,
                fillOpacity: 0.9
            });

            // 选中后显示节点名称
            marker.bindTooltip(`节点 ${nodeId}`, {
                permanent: true,
                direction: 'top',
                className: 'node-label-selected'
            });
        }
    }

    /**
     * 取消选中节点
     */
    unselectNode(nodeId) {
        const marker = this.nodeMarkers.get(nodeId);
        if (marker) {
            marker.setStyle({
                fillColor: '#3388ff',
                color: '#fff',
                weight: 2,
                fillOpacity: 0.7
            });

            // 取消选中后隐藏节点名称
            marker.unbindTooltip();
            marker.bindTooltip(`节点 ${nodeId}`, {
                permanent: false,
                direction: 'top',
                className: 'node-label-tooltip'
            });
        }
    }

    /**
     * 选中边
     */
    selectEdge(edgeId) {
        const polyline = this.edgePolylines.get(edgeId);
        if (polyline) {
            polyline.setStyle({
                color: '#ff4444',
                weight: 5,
                opacity: 1
            });
        }
    }

    /**
     * 取消选中边
     */
    unselectEdge(edgeId) {
        const polyline = this.edgePolylines.get(edgeId);
        if (polyline) {
            polyline.setStyle({
                color: '#666',
                weight: 3,
                opacity: 0.6
            });
        }
    }

    /**
     * 高亮节点
     */
    highlightNode(nodeId) {
        if (!this.selectedNodes.has(nodeId)) {
            const marker = this.nodeMarkers.get(nodeId);
            if (marker) {
                marker.setStyle({
                    fillColor: '#ffaa00',
                    radius: 8
                });
            }
        }
    }

    /**
     * 取消高亮节点
     */
    unhighlightNode(nodeId) {
        if (!this.selectedNodes.has(nodeId)) {
            const marker = this.nodeMarkers.get(nodeId);
            if (marker) {
                marker.setStyle({
                    fillColor: '#3388ff',
                    radius: 6
                });
            }
        }
    }

    /**
     * 高亮边
     */
    highlightEdge(edgeId) {
        if (!this.selectedEdges.has(edgeId)) {
            const polyline = this.edgePolylines.get(edgeId);
            if (polyline) {
                polyline.setStyle({
                    color: '#ffaa00',
                    weight: 4,
                    opacity: 0.8
                });
            }
        }
    }

    /**
     * 取消高亮边
     */
    unhighlightEdge(edgeId) {
        if (!this.selectedEdges.has(edgeId)) {
            const polyline = this.edgePolylines.get(edgeId);
            if (polyline) {
                polyline.setStyle({
                    color: '#666',
                    weight: 3,
                    opacity: 0.6
                });
            }
        }
    }

    /**
     * 清除所有选择
     */
    clearSelection() {
        // 清除选中节点
        this.selectedNodes.forEach(nodeId => {
            this.unselectNode(nodeId);
        });
        this.selectedNodes.clear();

        // 清除选中的边
        this.selectedEdges.forEach(edgeId => {
            this.unselectEdge(edgeId);
        });
        this.selectedEdges.clear();

        this.updateSelectionInfo();
        this.updateDeleteStats();
        this.log('清除所有选择', 'info');
    }

    /**
     * 删除选中的项目
     */
    async deleteSelected() {
        const selectedNodeIds = Array.from(this.selectedNodes);
        const selectedEdgeIds = Array.from(this.selectedEdges);

        if (selectedNodeIds.length === 0 && selectedEdgeIds.length === 0) {
            return { success: false, message: '没有选中的项目' };
        }

        try {
            // 调用API删除
            const response = await fetch(`${this.apiBaseUrl}/api/delete`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    nodes: selectedNodeIds,
                    edges: selectedEdgeIds
                })
            });

            const result = await response.json();

            if (result.success) {
                // 从地图上移除删除的项目
                selectedNodeIds.forEach(nodeId => {
                    const marker = this.nodeMarkers.get(nodeId);
                    if (marker) {
                        this.nodeLayer.removeLayer(marker);
                        this.nodeMarkers.delete(nodeId);
                    }
                    this.nodes.delete(nodeId);
                    this.selectedNodes.delete(nodeId);
                });

                selectedEdgeIds.forEach(edgeId => {
                    const polyline = this.edgePolylines.get(edgeId);
                    if (polyline) {
                        this.edgeLayer.removeLayer(polyline);
                        this.edgePolylines.delete(edgeId);
                    }
                    this.edges.delete(edgeId);
                    this.selectedEdges.delete(edgeId);
                });

                this.updateNodeCount();
                this.updateEdgeCount();
                this.updateSelectionInfo();
                this.updateDeleteStats();

                this.log(`删除成功: ${selectedNodeIds.length} 个节点, ${selectedEdgeIds.length} 条边`, 'success');
            }

            return result;
        } catch (error) {
            this.log(`删除失败: ${error.message}`, 'error');
            return { success: false, message: error.message };
        }
    }

    /**
     * 设置显示模式
     */
    setMode(mode) {
        this.mode = mode;
        this.log(`切换到${mode === 'node' ? '节点' : '边'}选择模式`, 'info');
    }

    /**
     * 更新显示选项
     */
    updateDisplayOptions() {
        // 更新节点显示
        this.nodeMarkers.forEach(marker => {
            if (this.showNodes) {
                marker.setStyle({ opacity: 1 });
            } else {
                marker.setStyle({ opacity: 0 });
            }
        });

        // 更新边显示
        this.edgePolylines.forEach(polyline => {
            if (polyline) {
                if (this.showEdges) {
                    polyline.setStyle({ opacity: 0.6 });
                } else {
                    polyline.setStyle({ opacity: 0 });
                }
            }
        });

        // 更新标签显示
        this.updateLabels();

        // 更新高亮显示
        if (!this.highlightSelected) {
            this.clearSelection();
        }
    }

    /**
     * 更新标签 - 现在只管理选中节点的标签显示
     */
    updateLabels() {
        // 标签逻辑已简化，只在选中状态时显示节点名称
        // 此方法保留以备将来扩展
    }

    /**
     * 更新节点计数
     */
    updateNodeCount() {
        document.getElementById('nodeCount').textContent = `节点数: ${this.nodes.size}`;
    }

    /**
     * 更新边计数
     */
    updateEdgeCount() {
        document.getElementById('edgeCount').textContent = `路径数: ${this.edges.size}`;
    }

    /**
     * 更新选择信息
     */
    updateSelectionInfo() {
        const totalSelected = this.selectedNodes.size + this.selectedEdges.size;
        document.getElementById('selectedCount').textContent = `已选择: ${totalSelected}`;

        const selectedInfo = document.getElementById('selectedInfo');
        selectedInfo.innerHTML = '';

        if (this.selectedNodes.size > 0) {
            const nodeInfo = document.createElement('div');
            nodeInfo.innerHTML = `<strong>选中的节点:</strong><br>${Array.from(this.selectedNodes).join(', ')}`;
            selectedInfo.appendChild(nodeInfo);
        }

        if (this.selectedEdges.size > 0) {
            const edgeInfo = document.createElement('div');
            edgeInfo.innerHTML = `<strong>选中的边:</strong><br>${Array.from(this.selectedEdges).join(', ')}`;
            selectedInfo.appendChild(edgeInfo);
        }

        if (totalSelected === 0) {
            selectedInfo.innerHTML = '<p>没有选中的项目</p>';
        }
    }

    /**
     * 处理添加节点点击
     */
    async handleAddNodeClick(latlng) {
        const lat = latlng.lat;
        const lon = latlng.lng;
        const name = document.getElementById('nodeName').value.trim();

        try {
            // 调用API创建节点
            const response = await fetch(`${this.apiBaseUrl}/api/nodes`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    lat: lat,
                    lon: lon,
                    name: name || null
                })
            });

            const result = await response.json();

            if (result.success) {
                // 添加节点到本地数据
                const newNode = {
                    id: result.data.id,
                    lat: lat,
                    lon: lon,
                    name: result.data.name
                };

                this.nodes.set(newNode.id, newNode);

                // 创建并添加节点标记
                const marker = this.createNodeMarker(newNode);
                this.nodeMarkers.set(newNode.id, marker);
                marker.addTo(this.nodeLayer);

                // 更新计数
                this.updateNodeCount();

                this.log(`成功创建节点 ${newNode.id} (${newNode.name})`, 'success');

                // 清空输入框
                document.getElementById('nodeName').value = '';

                // 自动切换回选择模式
                this.setMode('node');
                document.querySelector('input[name="mode"][value="node"]').checked = true;

            } else {
                this.log(`创建节点失败: ${result.message}`, 'error');
            }

        } catch (error) {
            this.log(`创建节点失败: ${error.message}`, 'error');
        }
    }

    /**
     * 处理添加路径点击
     */
    async handleAddEdgeClick(latlng) {
        // 找到最近的节点
        const nearestNode = this.findNearestNodeForEdge(latlng);

        if (!nearestNode) {
            this.log('未找到附近的节点，请点击节点附近', 'warning');
            return;
        }

        if (!this.addModeFirstNode) {
            // 选择第一个节点
            this.addModeFirstNode = nearestNode;
            document.getElementById('firstNode').textContent = `节点 ${nearestNode.id} (${nearestNode.name || '未命名'})`;
            this.log(`选择了第一个节点: ${nearestNode.id}`, 'info');

            // 高亮第一个节点
            const marker = this.nodeMarkers.get(nearestNode.id);
            if (marker) {
                marker.setStyle({
                    fillColor: '#28a745',
                    color: '#155724',
                    weight: 4,
                    fillOpacity: 0.9
                });
            }

        } else {
            // 选择第二个节点并创建路径
            if (nearestNode.id === this.addModeFirstNode.id) {
                this.log('不能选择同一个节点，请选择不同的节点', 'warning');
                return;
            }

            const startNode = this.addModeFirstNode;
            const endNode = nearestNode;

            try {
                // 调用API创建路径
                const response = await fetch(`${this.apiBaseUrl}/api/edges`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        start_node_id: startNode.id,
                        end_node_id: endNode.id
                    })
                });

                const result = await response.json();

                if (result.success) {
                    // 更新节点计数（因为创建了双向路径）
                    this.updateEdgeCount();

                    this.log(`成功创建路径: 节点${startNode.id} <-> 节点${endNode.id} (距离: ${result.data.distance.toFixed(2)}m)`, 'success');

                    // 重置添加路径状态
                    this.resetAddEdgeMode();

                } else {
                    this.log(`创建路径失败: ${result.message}`, 'error');
                }

            } catch (error) {
                this.log(`创建路径失败: ${error.message}`, 'error');
            }
        }
    }

    /**
     * 为添加路径模式查找最近的节点
     */
    findNearestNodeForEdge(latlng) {
        let nearestNode = null;
        let minDistance = Infinity;

        this.nodes.forEach((node, nodeId) => {
            const distance = latlng.distanceTo([node.lat, node.lon]);
            if (distance < minDistance && distance < 50) { // 50米内
                minDistance = distance;
                nearestNode = node;
            }
        });

        return nearestNode;
    }

    /**
     * 重置添加路径模式
     */
    resetAddEdgeMode() {
        // 恢复第一个节点的高亮
        if (this.addModeFirstNode) {
            const marker = this.nodeMarkers.get(this.addModeFirstNode.id);
            if (marker && !this.selectedNodes.has(this.addModeFirstNode.id)) {
                marker.setStyle({
                    fillColor: '#3388ff',
                    color: '#fff',
                    weight: 2,
                    fillOpacity: 0.7
                });
            }
        }

        this.addModeFirstNode = null;
        document.getElementById('firstNode').textContent = '未选择';
        document.getElementById('secondNode').textContent = '未选择';
    }

    /**
     * 更新删除统计
     */
    updateDeleteStats() {
        document.getElementById('deleteNodeCount').textContent = `选中节点: ${this.selectedNodes.size}`;
        document.getElementById('deleteEdgeCount').textContent = `选中路径: ${this.selectedEdges.size}`;

        const deleteBtn = document.getElementById('deleteSelected');
        deleteBtn.disabled = (this.selectedNodes.size === 0 && this.selectedEdges.size === 0);
    }

    /**
     * 适配地图边界到所有数据
     */
    fitBounds() {
        if (this.nodes.size > 0) {
            const bounds = [];
            this.nodes.forEach(node => {
                bounds.push([node.lat, node.lon]);
            });
            this.map.fitBounds(bounds, { padding: [50, 50] });
        }
    }

    /**
     * 更新编辑节点控件
     */
    updateEditNodeControls() {
        const editControls = document.getElementById('editNodeControls');
        const nodeIdEl = document.getElementById('editNodeId');
        const nodeNameEl = document.getElementById('editNodeName');

        if (this.selectedNodes.size === 1) {
            // 只有一个选中节点时，显示编辑控件
            const nodeId = Array.from(this.selectedNodes)[0];
            const node = this.nodes.get(nodeId);

            editControls.style.display = 'block';
            nodeIdEl.textContent = nodeId;
            nodeNameEl.value = node.name || '';
            this.editingNodeId = nodeId;
        } else {
            // 没有选中节点或有多个选中节点时，隐藏编辑控件
            editControls.style.display = 'none';
            nodeIdEl.textContent = '-';
            nodeNameEl.value = '';
            this.editingNodeId = null;
            this.originalNodeName = null;
        }
    }

    /**
     * 保存节点名称
     */
    async saveNodeName() {
        if (!this.editingNodeId) {
            this.log('没有正在编辑的节点', 'warning');
            return;
        }

        const newName = document.getElementById('editNodeName').value.trim();

        if (!newName) {
            this.log('节点名称不能为空', 'warning');
            return;
        }

        try {
            const response = await fetch(`${this.apiBaseUrl}/api/nodes/${this.editingNodeId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    name: newName
                })
            });

            const result = await response.json();

            if (result.success) {
                // 更新本地数据
                const node = this.nodes.get(this.editingNodeId);
                if (node) {
                    const oldName = node.name;
                    node.name = newName;

                    // 更新标签显示
                    const marker = this.nodeMarkers.get(this.editingNodeId);
                    if (marker && this.selectedNodes.has(this.editingNodeId)) {
                        marker.unbindTooltip();
                        marker.bindTooltip(`节点 ${this.editingNodeId}`, {
                            permanent: true,
                            direction: 'top',
                            className: 'node-label-selected'
                        });
                    }

                    this.log(`节点 ${this.editingNodeId} 名称已更新: "${oldName}" -> "${newName}"`, 'success');

                    // 更新选择信息显示
                    this.updateSelectionInfo();
                }
            } else {
                this.log(`更新节点名称失败: ${result.message}`, 'error');
            }

        } catch (error) {
            this.log(`更新节点名称失败: ${error.message}`, 'error');
        }
    }

    /**
     * 取消编辑节点
     */
    cancelEditNode() {
        if (this.editingNodeId) {
            const node = this.nodes.get(this.editingNodeId);
            if (node) {
                document.getElementById('editNodeName').value = node.name || '';
            }
        }

        document.getElementById('editNodeControls').style.display = 'none';
        document.getElementById('editNodeId').textContent = '-';
        this.editingNodeId = null;
        this.originalNodeName = null;

        this.log('取消编辑节点名称', 'info');
    }

    /**
     * 记录日志
     */
    log(message, type = 'info') {
        const logContent = document.getElementById('logContent');
        const logEntry = document.createElement('div');
        logEntry.className = `log-entry ${type}`;

        const timestamp = new Date().toLocaleTimeString();
        logEntry.textContent = `[${timestamp}] ${message}`;

        logContent.appendChild(logEntry);
        logContent.scrollTop = logContent.scrollHeight;
    }
}