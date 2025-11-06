/**
 * 数据管理器
 * 负责与后端API通信，加载和管理数据
 */
class DataManager {
    constructor() {
        this.nodes = [];
        this.edges = [];
        this.statistics = {};
        // API基础URL配置
        this.apiBaseUrl = '/manage-api';
    }

    /**
     * 加载所有数据
     */
    async loadAllData() {
        try {
            this.showLoading(true);

            // 并行加载节点和边数据
            const [nodesResponse, edgesResponse, statsResponse] = await Promise.all([
                this.fetchNodes(),
                this.fetchEdges(),
                this.fetchStatistics()
            ]);

            if (nodesResponse.success && edgesResponse.success && statsResponse.success) {
                this.nodes = nodesResponse.data;
                this.edges = edgesResponse.data;
                this.statistics = statsResponse.data;

                return {
                    success: true,
                    nodes: this.nodes,
                    edges: this.edges,
                    statistics: this.statistics
                };
            } else {
                throw new Error('数据加载失败');
            }
        } catch (error) {
            console.error('加载数据失败:', error);
            return {
                success: false,
                message: error.message
            };
        } finally {
            this.showLoading(false);
        }
    }

    /**
     * 获取节点数据
     */
    async fetchNodes() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/nodes`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('获取节点数据失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 获取边数据
     */
    async fetchEdges() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/edges`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('获取边数据失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 获取统计信息
     */
    async fetchStatistics() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/statistics`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('获取统计信息失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 删除节点和边
     */
    async deleteItems(nodeIds, edgeIds) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/delete`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    nodes: nodeIds,
                    edges: edgeIds
                })
            });

            const data = await response.json();
            return data;
        } catch (error) {
            console.error('删除项目失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 获取连通性分析
     */
    async fetchConnectivityAnalysis() {
        try {
            const response = await fetch('/api/connectivity');
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('获取连通性分析失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 搜索节点
     */
    async searchNodes(query) {
        try {
            const response = await fetch(`/api/nodes/search?q=${encodeURIComponent(query)}`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('搜索节点失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 搜索边
     */
    async searchEdges(query) {
        try {
            const response = await fetch(`/api/edges/search?q=${encodeURIComponent(query)}`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('搜索边失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 获取节点详情
     */
    async getNodeDetails(nodeId) {
        try {
            const response = await fetch(`/api/nodes/${nodeId}`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('获取节点详情失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 获取边详情
     */
    async getEdgeDetails(edgeId) {
        try {
            const response = await fetch(`/api/edges/${edgeId}`);
            const data = await response.json();
            return data;
        } catch (error) {
            console.error('获取边详情失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 批量操作
     */
    async batchOperation(operation, params) {
        try {
            const response = await fetch('/api/batch', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    operation: operation,
                    params: params
                })
            });

            const data = await response.json();
            return data;
        } catch (error) {
            console.error('批量操作失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 导出数据
     */
    async exportData(format = 'json') {
        try {
            const response = await fetch(`/api/export?format=${format}`);

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `network_data.${format}`;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);

                return { success: true };
            } else {
                throw new Error('导出失败');
            }
        } catch (error) {
            console.error('导出数据失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 更新节点名称
     */
    async updateNodeName(nodeId, name) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/nodes/${nodeId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    name: name
                })
            });

            const data = await response.json();
            return data;
        } catch (error) {
            console.error('更新节点名称失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 创建新节点
     */
    async createNode(lat, lon, name = null) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/nodes`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    lat: lat,
                    lon: lon,
                    name: name
                })
            });

            const data = await response.json();
            return data;
        } catch (error) {
            console.error('创建节点失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 创建新路径
     */
    async createEdge(startNodeId, endNodeId) {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/edges`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    start_node_id: startNodeId,
                    end_node_id: endNodeId
                })
            });

            const data = await response.json();
            return data;
        } catch (error) {
            console.error('创建路径失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 导入数据
     */
    async importData(file) {
        try {
            const formData = new FormData();
            formData.append('file', file);

            const response = await fetch('/api/import', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();
            return data;
        } catch (error) {
            console.error('导入数据失败:', error);
            return { success: false, message: error.message };
        }
    }

    /**
     * 显示/隐藏加载状态
     */
    showLoading(show) {
        const loadDataBtn = document.getElementById('loadData');
        if (show) {
            loadDataBtn.innerHTML = '<span class="loading"></span> 加载中...';
            loadDataBtn.disabled = true;
        } else {
            loadDataBtn.innerHTML = '加载数据';
            loadDataBtn.disabled = false;
        }
    }

    /**
     * 更新统计信息显示
     */
    updateStatisticsDisplay() {
        const stats = this.statistics;

        // 更新连通分量
        const componentsEl = document.getElementById('components');
        if (componentsEl && stats.components !== undefined) {
            componentsEl.textContent = stats.components;
        }

        // 更新最大分量
        const largestComponentEl = document.getElementById('largestComponent');
        if (largestComponentEl && stats.largest_component !== undefined) {
            largestComponentEl.textContent = stats.largest_component;
        }

        // 更新网络密度
        const densityEl = document.getElementById('density');
        if (densityEl && stats.density !== undefined) {
            densityEl.textContent = (stats.density * 100).toFixed(2) + '%';
        }

        // 更新平均度数
        const avgDegreeEl = document.getElementById('avgDegree');
        if (avgDegreeEl && stats.avg_degree !== undefined) {
            avgDegreeEl.textContent = stats.avg_degree.toFixed(2);
        }
    }

    /**
     * 刷新数据
     */
    async refreshData() {
        const result = await this.loadAllData();
        return result;
    }

    /**
     * 获取本地节点数据
     */
    getLocalNodes() {
        return this.nodes;
    }

    /**
     * 获取本地边数据
     */
    getLocalEdges() {
        return this.edges;
    }

    /**
     * 根据ID获取节点
     */
    getNodeById(nodeId) {
        return this.nodes.find(node => node.id === nodeId);
    }

    /**
     * 根据ID获取边
     */
    getEdgeById(edgeId) {
        return this.edges.find(edge => edge.id === edgeId);
    }

    /**
     * 获取节点的相邻边
     */
    getAdjacentEdges(nodeId) {
        return this.edges.filter(edge =>
            edge.start_node_id === nodeId || edge.end_node_id === nodeId
        );
    }

    /**
     * 获取边的相邻节点
     */
    getAdjacentNodes(edgeId) {
        const edge = this.getEdgeById(edgeId);
        if (!edge) return [];

        return [
            this.getNodeById(edge.start_node_id),
            this.getNodeById(edge.end_node_id)
        ].filter(node => node !== undefined);
    }

    /**
     * 计算两点间距离
     */
    calculateDistance(node1, node2) {
        const R = 6371000; // 地球半径（米）
        const lat1Rad = node1.lat * Math.PI / 180;
        const lat2Rad = node2.lat * Math.PI / 180;
        const deltaLat = (node2.lat - node1.lat) * Math.PI / 180;
        const deltaLon = (node2.lon - node1.lon) * Math.PI / 180;

        const a = Math.sin(deltaLat / 2) ** 2 +
                  Math.cos(lat1Rad) * Math.cos(lat2Rad) *
                  Math.sin(deltaLon / 2) ** 2;
        const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));

        return R * c;
    }

    /**
     * 验证数据完整性
     */
    validateData() {
        const issues = [];

        // 检查孤立节点
        const connectedNodes = new Set();
        this.edges.forEach(edge => {
            connectedNodes.add(edge.start_node_id);
            connectedNodes.add(edge.end_node_id);
        });

        const isolatedNodes = this.nodes.filter(node => !connectedNodes.has(node.id));
        if (isolatedNodes.length > 0) {
            issues.push(`发现 ${isolatedNodes.length} 个孤立节点`);
        }

        // 检查无效边
        const invalidEdges = this.edges.filter(edge => {
            const startNode = this.getNodeById(edge.start_node_id);
            const endNode = this.getNodeById(edge.end_node_id);
            return !startNode || !endNode;
        });

        if (invalidEdges.length > 0) {
            issues.push(`发现 ${invalidEdges.length} 条无效边`);
        }

        // 检查自环
        const selfLoops = this.edges.filter(edge =>
            edge.start_node_id === edge.end_node_id
        );

        if (selfLoops.length > 0) {
            issues.push(`发现 ${selfLoops.length} 条自环边`);
        }

        return {
            valid: issues.length === 0,
            issues: issues
        };
    }
}