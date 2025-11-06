"""
Flask API 启动脚本
启动 Web GIS 路径规划 API 服务器
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.api.app import app, init_app

if __name__ == '__main__':
    # 初始化应用
    init_app()

    # 启动服务器
    print("\n" + "=" * 60)
    print("Web GIS 路径规划 API 服务器")
    print("=" * 60)
    print(f"✓ 服务地址: http://localhost:5000")
    print(f"✓ 健康检查: http://localhost:5000/api/health")
    print(f"✓ API 文档: http://localhost:5000/")
    print("=" * 60)
    print("\n按 Ctrl+C 停止服务器\n")

    app.run(
        host='0.0.0.0',  # 允许外部访问
        port=5000,
        debug=True,      # 开发模式
        use_reloader=False  # 避免重复加载图缓存
    )
