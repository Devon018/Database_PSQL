/**
 * 主应用程序
 * 协调各个模块的初始化和运行
 */
class App {
    constructor() {
        this.mapManager = null;
        this.dataManager = null;
        this.uiManager = null;
        this.initialized = false;
        // API基础URL配置
        this.apiBaseUrl = '/manage-api';
    }

    /**
     * 初始化应用程序
     */
    async init() {
        try {
            this.showInitProgress('正在初始化应用...');

            // 创建管理器实例
            this.mapManager = new MapManager();
            this.dataManager = new DataManager();
            this.uiManager = new UIManager(this.mapManager, this.dataManager);

            // 初始化地图
            this.showInitProgress('正在初始化地图...');
            this.mapManager.init();

            // 初始化UI
            this.showInitProgress('正在初始化界面...');
            this.uiManager.initialize();

            // 设置错误处理
            this.setupErrorHandling();

            // 检查API连接
            this.showInitProgress('正在检查API连接...');
            await this.checkAPIConnection();

            // 隐藏初始化进度
            this.hideInitProgress();

            // 标记为已初始化
            this.initialized = true;

            console.log('应用程序初始化完成');
            this.mapManager.log('🚀 应用程序启动完成', 'success');

            // 自动加载数据
            setTimeout(() => {
                this.uiManager.handleLoadData();
            }, 500);

        } catch (error) {
            console.error('应用程序初始化失败:', error);
            this.showInitError(error);
        }
    }

    /**
     * 设置错误处理
     */
    setupErrorHandling() {
        // 全局错误处理
        window.addEventListener('error', (event) => {
            console.error('全局错误:', event.error);
            this.mapManager.log(`系统错误: ${event.error.message}`, 'error');
        });

        // Promise错误处理
        window.addEventListener('unhandledrejection', (event) => {
            console.error('未处理的Promise拒绝:', event.reason);
            this.mapManager.log(`系统错误: ${event.reason}`, 'error');
        });

        // API请求拦截
        this.interceptFetchErrors();
    }

    /**
     * 拦截Fetch请求错误
     */
    interceptFetchErrors() {
        const originalFetch = window.fetch;
        window.fetch = async (...args) => {
            try {
                const response = await originalFetch(...args);

                // 检查HTTP错误状态
                if (!response.ok) {
                    const errorText = await response.text();
                    throw new Error(`HTTP ${response.status}: ${errorText}`);
                }

                return response;
            } catch (error) {
                console.error('API请求失败:', error);

                // 如果是网络错误，显示特定消息
                if (error.message.includes('Failed to fetch')) {
                    this.mapManager.log('API连接失败，请检查后端服务是否运行', 'error');
                } else {
                    this.mapManager.log(`API请求失败: ${error.message}`, 'error');
                }

                throw error;
            }
        };
    }

    /**
     * 检查API连接
     */
    async checkAPIConnection() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/health`, {
                method: 'GET',
                timeout: 5000
            });

            if (response.ok) {
                const data = await response.json();
                this.mapManager.log('API连接正常', 'success');
                console.log('API健康检查:', data);
            } else {
                throw new Error(`API健康检查失败: ${response.status}`);
            }
        } catch (error) {
            this.mapManager.log('API连接失败，部分功能可能不可用', 'warning');
            console.warn('API健康检查失败:', error);
        }
    }

    /**
     * 显示初始化进度
     */
    showInitProgress(message) {
        let progressEl = document.getElementById('initProgress');

        if (!progressEl) {
            progressEl = document.createElement('div');
            progressEl.id = 'initProgress';
            Object.assign(progressEl.style, {
                position: 'fixed',
                top: '0',
                left: '0',
                width: '100%',
                height: '100%',
                backgroundColor: 'rgba(255, 255, 255, 0.9)',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'center',
                alignItems: 'center',
                zIndex: '9999',
                fontFamily: 'Arial, sans-serif'
            });

            // 添加加载动画
            const loader = document.createElement('div');
            loader.style.cssText = `
                width: 50px;
                height: 50px;
                border: 4px solid #f3f3f3;
                border-top: 4px solid #667eea;
                border-radius: 50%;
                animation: spin 1s linear infinite;
                margin-bottom: 20px;
            `;

            // 添加消息文本
            const messageEl = document.createElement('div');
            messageEl.id = 'initMessage';
            Object.assign(messageEl.style, {
                fontSize: '16px',
                color: '#333',
                textAlign: 'center',
                maxWidth: '300px'
            });

            progressEl.appendChild(loader);
            progressEl.appendChild(messageEl);
            document.body.appendChild(progressEl);

            // 添加CSS动画
            const style = document.createElement('style');
            style.textContent = `
                @keyframes spin {
                    0% { transform: rotate(0deg); }
                    100% { transform: rotate(360deg); }
                }
            `;
            document.head.appendChild(style);
        }

        document.getElementById('initMessage').textContent = message;
    }

    /**
     * 隐藏初始化进度
     */
    hideInitProgress() {
        const progressEl = document.getElementById('initProgress');
        if (progressEl) {
            progressEl.style.opacity = '0';
            progressEl.style.transition = 'opacity 0.3s ease';

            setTimeout(() => {
                if (progressEl.parentNode) {
                    progressEl.parentNode.removeChild(progressEl);
                }
            }, 300);
        }
    }

    /**
     * 显示初始化错误
     */
    showInitError(error) {
        this.hideInitProgress();

        const errorEl = document.createElement('div');
        errorEl.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            text-align: center;
            max-width: 400px;
            z-index: 10000;
        `;

        errorEl.innerHTML = `
            <h2 style="color: #dc3545; margin-bottom: 15px;">初始化失败</h2>
            <p style="color: #666; margin-bottom: 20px;">应用程序初始化过程中发生错误</p>
            <div style="background: #f8f9fa; padding: 10px; border-radius: 5px; margin-bottom: 20px; font-family: monospace; font-size: 12px; text-align: left;">
                ${error.message}
            </div>
            <button onclick="location.reload()" style="
                background: #667eea;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                cursor: pointer;
                font-size: 14px;
            ">重新加载</button>
        `;

        document.body.appendChild(errorEl);
    }

    /**
     * 获取应用程序状态
     */
    getState() {
        return {
            initialized: this.initialized,
            nodesCount: this.mapManager ? this.mapManager.nodes.size : 0,
            edgesCount: this.mapManager ? this.mapManager.edges.size : 0,
            selectedNodesCount: this.mapManager ? this.mapManager.selectedNodes.size : 0,
            selectedEdgesCount: this.mapManager ? this.mapManager.selectedEdges.size : 0,
            mode: this.mapManager ? this.mapManager.mode : 'unknown'
        };
    }

    /**
     * 重置应用程序状态
     */
    reset() {
        if (this.mapManager) {
            this.mapManager.clearSelection();
        }

        if (this.uiManager) {
            this.uiManager.updateUIState();
        }

        this.mapManager?.log('应用程序状态已重置', 'info');
    }

    /**
     * 导出当前状态
     */
    exportState() {
        const state = this.getState();
        const stateJson = JSON.stringify(state, null, 2);

        const blob = new Blob([stateJson], { type: 'application/json' });
        const url = URL.createObjectURL(blob);

        const a = document.createElement('a');
        a.href = url;
        a.download = `app-state-${new Date().toISOString().slice(0, 10)}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        this.mapManager.log('应用程序状态已导出', 'success');
    }

    /**
     * 销毁应用程序
     */
    destroy() {
        // 清理资源
        if (this.mapManager && this.mapManager.map) {
            this.mapManager.map.remove();
        }

        // 移除事件监听器
        window.removeEventListener('error', this.setupErrorHandling);
        window.removeEventListener('unhandledrejection', this.setupErrorHandling);

        // 清理DOM元素
        const progressEl = document.getElementById('initProgress');
        if (progressEl && progressEl.parentNode) {
            progressEl.parentNode.removeChild(progressEl);
        }

        console.log('应用程序已销毁');
    }
}

// 创建全局应用实例
let app;

// DOM加载完成后初始化应用
document.addEventListener('DOMContentLoaded', async () => {
    console.log('DOM加载完成，开始初始化应用...');

    try {
        app = new App();
        await app.init();
    } catch (error) {
        console.error('应用启动失败:', error);

        // 显示友好的错误信息
        document.body.innerHTML = `
            <div style="
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                font-family: Arial, sans-serif;
                background: #f5f5f5;
            ">
                <div style="
                    background: white;
                    padding: 40px;
                    border-radius: 10px;
                    box-shadow: 0 4px 15px rgba(0,0,0,0.1);
                    text-align: center;
                    max-width: 500px;
                ">
                    <h2 style="color: #dc3545; margin-bottom: 20px;">应用启动失败</h2>
                    <p style="color: #666; margin-bottom: 20px;">路网连通性管理工具启动过程中遇到错误</p>
                    <div style="
                        background: #f8f9fa;
                        padding: 15px;
                        border-radius: 5px;
                        margin-bottom: 20px;
                        font-family: monospace;
                        font-size: 12px;
                        text-align: left;
                        color: #dc3545;
                    ">${error.message}</div>
                    <div>
                        <button onclick="location.reload()" style="
                            background: #007bff;
                            color: white;
                            border: none;
                            padding: 10px 20px;
                            border-radius: 5px;
                            cursor: pointer;
                            margin-right: 10px;
                        ">重新加载</button>
                        <button onclick="window.open('${this.apiBaseUrl}/api/health', '_blank')" style="
                            background: #28a745;
                            color: white;
                            border: none;
                            padding: 10px 20px;
                            border-radius: 5px;
                            cursor: pointer;
                        ">检查API</button>
                    </div>
                </div>
            </div>
        `;
    }
});

// 页面卸载时清理资源
window.addEventListener('beforeunload', () => {
    if (app) {
        app.destroy();
    }
});

// 暴露到全局作用域用于调试
window.app = app;