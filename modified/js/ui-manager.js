/**
 * UI管理器
 * 负责用户界面的交互和状态管理
 */
class UIManager {
    constructor(mapManager, dataManager) {
        this.mapManager = mapManager;
        this.dataManager = dataManager;
        this.setupEventListeners();
    }

    /**
     * 设置事件监听器
     */
    setupEventListeners() {
        // 数据加载按钮
        document.getElementById('loadData').addEventListener('click', () => {
            this.handleLoadData();
        });

        // 刷新按钮
        document.getElementById('refreshData').addEventListener('click', () => {
            this.handleRefreshData();
        });

        // 清除选择按钮
        document.getElementById('clearSelection').addEventListener('click', () => {
            this.handleClearSelection();
        });

        // 删除选中按钮
        document.getElementById('deleteSelected').addEventListener('click', () => {
            this.handleDeleteSelected();
        });

        // 模式切换
        document.querySelectorAll('input[name="mode"]').forEach(radio => {
            radio.addEventListener('change', (e) => {
                this.handleModeChange(e.target.value);
            });
        });

        // 取消添加节点
        document.getElementById('cancelAddNode').addEventListener('click', () => {
            this.handleCancelAddNode();
        });

        // 取消添加路径
        document.getElementById('cancelAddEdge').addEventListener('click', () => {
            this.handleCancelAddEdge();
        });

        // 保存节点名称
        document.getElementById('saveNodeName').addEventListener('click', () => {
            this.handleSaveNodeName();
        });

        // 取消编辑节点
        document.getElementById('cancelEditNode').addEventListener('click', () => {
            this.handleCancelEditNode();
        });

        // 显示选项
        document.getElementById('showNodes').addEventListener('change', (e) => {
            this.handleDisplayOptionChange('showNodes', e.target.checked);
        });

        document.getElementById('showEdges').addEventListener('change', (e) => {
            this.handleDisplayOptionChange('showEdges', e.target.checked);
        });

        document.getElementById('highlightSelected').addEventListener('change', (e) => {
            this.handleDisplayOptionChange('highlightSelected', e.target.checked);
        });

        // 确认对话框
        document.getElementById('confirmDelete').addEventListener('click', () => {
            this.confirmDelete();
        });

        document.getElementById('cancelDelete').addEventListener('click', () => {
            this.cancelDelete();
        });

        // 键盘快捷键
        document.addEventListener('keydown', (e) => {
            this.handleKeyboardShortcuts(e);
        });

        // 窗口大小变化
        window.addEventListener('resize', () => {
            this.handleResize();
        });
    }

    /**
     * 处理加载数据
     */
    async handleLoadData() {
        try {
            this.showLoading(true);
            this.log('开始加载数据...', 'info');

            const result = await this.dataManager.loadAllData();

            if (result.success) {
                // 加载数据到地图
                this.mapManager.loadNodes(result.nodes);
                this.mapManager.loadEdges(result.edges);

                // 更新统计信息
                this.dataManager.updateStatisticsDisplay();

                // 适配地图边界
                this.mapManager.fitBounds();

                // 验证数据完整性
                const validation = this.dataManager.validateData();
                if (!validation.valid) {
                    validation.issues.forEach(issue => {
                        this.log(issue, 'warning');
                    });
                }

                this.log(`数据加载成功: ${result.nodes.length} 个节点, ${result.edges.length} 条边`, 'success');
            } else {
                this.log(`数据加载失败: ${result.message}`, 'error');
            }
        } catch (error) {
            this.log(`加载数据时发生错误: ${error.message}`, 'error');
        } finally {
            this.showLoading(false);
        }
    }

    /**
     * 处理刷新数据
     */
    async handleRefreshData() {
        try {
            this.showLoading(true);
            this.log('刷新数据中...', 'info');

            const result = await this.dataManager.refreshData();

            if (result.success) {
                // 重新加载数据到地图
                this.mapManager.clearSelection();
                this.mapManager.loadNodes(result.nodes);
                this.mapManager.loadEdges(result.edges);

                // 更新统计信息
                this.dataManager.updateStatisticsDisplay();

                this.log('数据刷新成功', 'success');
            } else {
                this.log(`数据刷新失败: ${result.message}`, 'error');
            }
        } catch (error) {
            this.log(`刷新数据时发生错误: ${error.message}`, 'error');
        } finally {
            this.showLoading(false);
        }
    }

    /**
     * 处理清除选择
     */
    handleClearSelection() {
        this.mapManager.clearSelection();
        this.log('清除所有选择', 'info');
    }

    /**
     * 处理删除选中项
     */
    handleDeleteSelected() {
        const selectedNodeIds = Array.from(this.mapManager.selectedNodes);
        const selectedEdgeIds = Array.from(this.mapManager.selectedEdges);

        if (selectedNodeIds.length === 0 && selectedEdgeIds.length === 0) {
            this.log('没有选中的项目', 'warning');
            return;
        }

        // 显示确认对话框
        this.showDeleteConfirmDialog(selectedNodeIds, selectedEdgeIds);
    }

    /**
     * 显示删除确认对话框
     */
    showDeleteConfirmDialog(nodeIds, edgeIds) {
        const modal = document.getElementById('confirmDialog');
        const message = document.getElementById('confirmMessage');

        let messageText = '确认删除以下项目？\n\n';

        if (nodeIds.length > 0) {
            messageText += `节点: ${nodeIds.length} 个 (${nodeIds.slice(0, 5).join(', ')}${nodeIds.length > 5 ? '...' : ''})\n`;
        }

        if (edgeIds.length > 0) {
            messageText += `路径: ${edgeIds.length} 条 (${edgeIds.slice(0, 5).join(', ')}${edgeIds.length > 5 ? '...' : ''})\n`;
        }

        messageText += '\n⚠️ 此操作不可恢复！';

        message.textContent = messageText;
        modal.classList.add('show');
    }

    /**
     * 确认删除
     */
    async confirmDelete() {
        const modal = document.getElementById('confirmDialog');
        modal.classList.remove('show');

        try {
            this.showLoading(true);
            this.log('正在删除选中项...', 'info');

            const result = await this.mapManager.deleteSelected();

            if (result.success) {
                // 刷新统计信息
                await this.dataManager.fetchStatistics();
                this.dataManager.updateStatisticsDisplay();

                this.log('删除成功', 'success');
            } else {
                this.log(`删除失败: ${result.message}`, 'error');
            }
        } catch (error) {
            this.log(`删除时发生错误: ${error.message}`, 'error');
        } finally {
            this.showLoading(false);
        }
    }

    /**
     * 取消删除
     */
    cancelDelete() {
        const modal = document.getElementById('confirmDialog');
        modal.classList.remove('show');
        this.log('取消删除操作', 'info');
    }

    /**
     * 处理模式切换
     */
    handleModeChange(mode) {
        this.mapManager.setMode(mode);

        // 更新UI显示
        const modeRadios = document.querySelectorAll('input[name="mode"]');
        modeRadios.forEach(radio => {
            const label = radio.parentElement;
            if (radio.value === mode) {
                label.style.background = 'rgba(102, 126, 234, 0.1)';
                label.style.fontWeight = '600';
            } else {
                label.style.background = '';
                label.style.fontWeight = '';
            }
        });

        // 显示/隐藏相应的控件
        document.getElementById('addNodeControls').style.display =
            (mode === 'add-node') ? 'block' : 'none';
        document.getElementById('addEdgeControls').style.display =
            (mode === 'add-edge') ? 'block' : 'none';

        // 重置添加路径状态
        if (mode !== 'add-edge') {
            this.mapManager.resetAddEdgeMode();
        }

        const modeNames = {
            'node': '节点选择模式',
            'edge': '路径选择模式',
            'add-node': '添加节点模式',
            'add-edge': '添加路径模式'
        };

        this.log(`切换到${modeNames[mode]}`, 'info');
    }

    /**
     * 处理取消添加节点
     */
    handleCancelAddNode() {
        // 切换回节点选择模式
        document.querySelector('input[name="mode"][value="node"]').checked = true;
        this.handleModeChange('node');
        document.getElementById('nodeName').value = '';
        this.log('取消添加节点', 'info');
    }

    /**
     * 处理取消添加路径
     */
    handleCancelAddEdge() {
        // 切换回节点选择模式
        document.querySelector('input[name="mode"][value="node"]').checked = true;
        this.handleModeChange('node');
        this.mapManager.resetAddEdgeMode();
        this.log('取消添加路径', 'info');
    }

    /**
     * 处理保存节点名称
     */
    async handleSaveNodeName() {
        await this.mapManager.saveNodeName();
    }

    /**
     * 处理取消编辑节点
     */
    handleCancelEditNode() {
        this.mapManager.cancelEditNode();
    }

    /**
     * 处理显示选项变化
     */
    handleDisplayOptionChange(option, value) {
        this.mapManager[option] = value;
        this.mapManager.updateDisplayOptions();

        const optionNames = {
            showNodes: '节点显示',
            showEdges: '路径显示',
            highlightSelected: '选中高亮'
        };

        this.log(`${optionNames[option]}: ${value ? '开启' : '关闭'}`, 'info');
    }

    /**
     * 处理键盘快捷键
     */
    handleKeyboardShortcuts(e) {
        // Ctrl/Cmd + A: 全选
        if ((e.ctrlKey || e.metaKey) && e.key === 'a') {
            e.preventDefault();
            this.selectAll();
        }

        // Delete: 删除选中项
        if (e.key === 'Delete') {
            const deleteBtn = document.getElementById('deleteSelected');
            if (!deleteBtn.disabled) {
                this.handleDeleteSelected();
            }
        }

        // Escape: 清除选择
        if (e.key === 'Escape') {
            this.handleClearSelection();
        }

        // 1: 节点模式
        if (e.key === '1') {
            document.querySelector('input[name="mode"][value="node"]').checked = true;
            this.handleModeChange('node');
        }

        // 2: 边模式
        if (e.key === '2') {
            document.querySelector('input[name="mode"][value="edge"]').checked = true;
            this.handleModeChange('edge');
        }

        // 3: 添加节点模式
        if (e.key === '3') {
            document.querySelector('input[name="mode"][value="add-node"]').checked = true;
            this.handleModeChange('add-node');
        }

        // 4: 添加路径模式
        if (e.key === '4') {
            document.querySelector('input[name="mode"][value="add-edge"]').checked = true;
            this.handleModeChange('add-edge');
        }
    }

    /**
     * 处理窗口大小变化
     */
    handleResize() {
        // 重新计算地图大小
        if (this.mapManager.map) {
            this.mapManager.map.invalidateSize();
        }
    }

    /**
     * 显示/隐藏加载状态
     */
    showLoading(show) {
        const loadButtons = document.querySelectorAll('#loadData, #refreshData, #deleteSelected');
        loadButtons.forEach(btn => {
            if (show) {
                btn.disabled = true;
            } else {
                // 检查是否应该启用
                if (btn.id === 'deleteSelected') {
                    const hasSelection = this.mapManager.selectedNodes.size > 0 ||
                                       this.mapManager.selectedEdges.size > 0;
                    btn.disabled = !hasSelection;
                } else {
                    btn.disabled = false;
                }
            }
        });
    }

    /**
     * 全选当前模式的项目
     */
    selectAll() {
        if (this.mapManager.mode === 'node') {
            // 选择所有节点
            this.dataManager.getLocalNodes().forEach(node => {
                this.mapManager.selectedNodes.add(node.id);
                this.mapManager.selectNode(node.id);
            });
        } else {
            // 选择所有边
            this.dataManager.getLocalEdges().forEach(edge => {
                this.mapManager.selectedEdges.add(edge.id);
                this.mapManager.selectEdge(edge.id);
            });
        }

        this.mapManager.updateSelectionInfo();
        this.mapManager.updateDeleteStats();
        this.log(`全选${this.mapManager.mode === 'node' ? '节点' : '边'}`, 'info');
    }

    /**
     * 记录日志
     */
    log(message, type = 'info') {
        this.mapManager.log(message, type);
    }

    /**
     * 显示通知
     */
    showNotification(message, type = 'info', duration = 3000) {
        // 创建通知元素
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;

        // 添加样式
        Object.assign(notification.style, {
            position: 'fixed',
            top: '20px',
            right: '20px',
            padding: '12px 20px',
            borderRadius: '6px',
            backgroundColor: this.getNotificationColor(type),
            color: 'white',
            fontWeight: '500',
            boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
            zIndex: '3000',
            maxWidth: '300px',
            wordWrap: 'break-word',
            opacity: '0',
            transform: 'translateX(100%)',
            transition: 'all 0.3s ease'
        });

        document.body.appendChild(notification);

        // 动画显示
        setTimeout(() => {
            notification.style.opacity = '1';
            notification.style.transform = 'translateX(0)';
        }, 10);

        // 自动隐藏
        setTimeout(() => {
            notification.style.opacity = '0';
            notification.style.transform = 'translateX(100%)';

            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 300);
        }, duration);
    }

    /**
     * 获取通知颜色
     */
    getNotificationColor(type) {
        const colors = {
            success: '#28a745',
            error: '#dc3545',
            warning: '#ffc107',
            info: '#17a2b8'
        };
        return colors[type] || colors.info;
    }

    /**
     * 更新UI状态
     */
    updateUIState() {
        // 更新按钮状态
        this.updateButtonStates();

        // 更新统计信息
        this.dataManager.updateStatisticsDisplay();

        // 更新选择信息
        this.mapManager.updateSelectionInfo();
        this.mapManager.updateDeleteStats();
    }

    /**
     * 更新按钮状态
     */
    updateButtonStates() {
        const deleteBtn = document.getElementById('deleteSelected');
        const clearBtn = document.getElementById('clearSelection');
        const hasSelection = this.mapManager.selectedNodes.size > 0 ||
                           this.mapManager.selectedEdges.size > 0;

        deleteBtn.disabled = !hasSelection;
        clearBtn.disabled = !hasSelection;
    }

    /**
     * 初始化UI
     */
    initialize() {
        // 设置初始模式
        this.handleModeChange('node');

        // 设置初始显示选项
        this.handleDisplayOptionChange('showNodes', true);
        this.handleDisplayOptionChange('showEdges', true);
        this.handleDisplayOptionChange('highlightSelected', true);

        // 更新UI状态
        this.updateUIState();

        this.log('UI管理器初始化完成', 'success');
    }
}