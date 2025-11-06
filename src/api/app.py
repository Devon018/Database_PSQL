"""
Flask API 应用主文件
提供 Web GIS 前端所需的 RESTful API 接口
"""
from flask import Flask, jsonify, request
from flask_cors import CORS
import logging
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.config import config
from src.services.pathfinding_service import PathfindingService
from src.repositories.node_repository import NodeRepository
from src.core.graph_cache import graph_cache

# 配置日志
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建 Flask 应用
app = Flask(__name__)

# 配置 CORS（允许前端跨域访问）
CORS(app, resources={
    r"/api/*": {
        "origins": "*",  # 生产环境应该限制具体域名
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type"]
    }
})

# 创建服务实例
pathfinding_service = PathfindingService()
node_repository = NodeRepository()


# ===============================================
# 错误处理
# ===============================================

@app.errorhandler(404)
def not_found(error):
    """404 错误处理"""
    return jsonify({
        'success': False,
        'error': 'Not Found',
        'message': '请求的资源不存在'
    }), 404


@app.errorhandler(500)
def internal_error(error):
    """500 错误处理"""
    logger.error(f"Internal Server Error: {error}")
    return jsonify({
        'success': False,
        'error': 'Internal Server Error',
        'message': '服务器内部错误'
    }), 500


@app.errorhandler(400)
def bad_request(error):
    """400 错误处理"""
    return jsonify({
        'success': False,
        'error': 'Bad Request',
        'message': str(error)
    }), 400


# ===============================================
# API 路由
# ===============================================

@app.route('/')
def index():
    """API 根路径"""
    return jsonify({
        'service': 'Web GIS 路径规划 API',
        'version': '1.0.0',
        'status': 'running',
        'endpoints': {
            'health': '/api/health',
            'search': '/api/search-locations',
            'routing': '/api/multi-point-path'
        }
    })


@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    try:
        # 检查图缓存状态
        cache_info = graph_cache.get_cache_info()

        return jsonify({
            'success': True,
            'status': 'healthy',
            'timestamp': cache_info.get('last_load_time', 'N/A'),
            'service': 'GIS Path Planning Service',
            'version': '1.0.0',
            'graph_loaded': cache_info['status'] == 'loaded',
            'nodes_count': cache_info.get('nodes_count', 0),
            'edges_count': cache_info.get('edges_count', 0),
            'features': {
                'multi_point_routing': True,
                'blocked_points': True,
                'real_time_traffic': False
            }
        })
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return jsonify({
            'success': False,
            'status': 'unhealthy',
            'error': str(e)
        }), 500


@app.route('/api/search-locations', methods=['GET'])
def search_locations():
    """
    地址搜索接口
    前端用于地名自动补全

    Query Parameters:
        q: 搜索关键词
        lat: 当前纬度（可选，用于周边搜索）
        lon: 当前经度（可选，用于周边搜索）
        limit: 返回结果数量限制（默认10）
    """
    try:
        from src.api.response_adapter import adapt_search_response

        query = request.args.get('q', '').strip()
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        limit = request.args.get('limit', 10, type=int)

        if not query:
            return jsonify({
                'success': True,
                'suggestions': [],
                'query': '',
                'total': 0
            })

        # 如果提供了坐标，使用周边搜索
        if lat and lon:
            nodes = node_repository.find_nodes_within_radius(
                lon, lat, config.COORDINATE_SEARCH_RADIUS * 10  # 扩大搜索范围
            )
        else:
            # 否则返回所有节点（实际应该有更智能的搜索）
            nodes = node_repository.get_all_nodes()

        # 限制返回数量
        nodes = nodes[:limit]

        # 转换为前端格式
        response = adapt_search_response(nodes, query)
        return jsonify(response)

    except Exception as e:
        logger.error(f"Search failed: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': 'Search failed',
            'message': str(e)
        }), 500


@app.route('/api/multi-point-path', methods=['POST'])
def multi_point_path():
    """
    多点路径规划接口
    支持起点、终点 + 多个途经点

    Request Body:
        {
            "waypoints": [
                { "lat": 39.9055, "lon": 116.3976, "name": "起点" },
                { "lat": 39.9139, "lon": 116.4074, "name": "途经点" },
                { "lat": 39.9088, "lon": 116.4595, "name": "终点" }
            ],
            "blocked_points": [
                { "lat": 39.91, "lon": 116.42 }
            ]
        }
    """
    try:
        from src.api.response_adapter import adapt_path_response

        data = request.get_json()

        if not data:
            return jsonify({
                'success': False,
                'error': 'Invalid request',
                'message': '请求体不能为空'
            }), 400

        waypoints = data.get('waypoints', [])
        blocked_points = data.get('blocked_points', [])

        # 验证途经点
        if len(waypoints) < 2:
            return jsonify({
                'success': False,
                'error': 'Invalid waypoints',
                'message': '至少需要起点和终点（2个点）'
            }), 400

        logger.info(f"路径规划请求: {len(waypoints)} 个途经点, {len(blocked_points)} 个不可达点")

        # 情况 1: 只有起点和终点（2个点）
        if len(waypoints) == 2:
            start = waypoints[0]
            end = waypoints[1]

            # 如果有不可达点，使用避障算法
            if blocked_points:
                # 转换不可达点坐标为节点 ID
                blocked_node_ids = []
                for bp in blocked_points:
                    nearest = node_repository.find_nearest_node(bp['lon'], bp['lat'])
                    if nearest:
                        blocked_node_ids.append(nearest['id'])

                result = pathfinding_service.find_path_avoiding_nodes(
                    start['lon'], start['lat'],
                    end['lon'], end['lat'],
                    blocked_node_ids
                )
            else:
                # 普通最短路径
                result = pathfinding_service.find_shortest_path(
                    start['lon'], start['lat'],
                    end['lon'], end['lat']
                )

        # 情况 2: 有途经点（3个或更多点）
        else:
            start = waypoints[0]
            end = waypoints[-1]
            middle_waypoints = waypoints[1:-1]

            # 转换途经点坐标为 (lon, lat) 元组
            middle_coords = [(wp['lon'], wp['lat']) for wp in middle_waypoints]

            result = pathfinding_service.find_path_with_waypoints(
                start['lon'], start['lat'],
                end['lon'], end['lat'],
                middle_coords
            )

        # 转换为前端格式
        if result['success']:
            response = adapt_path_response(result, waypoints)
            return jsonify(response)
        else:
            return jsonify({
                'success': False,
                'error': 'Path not found',
                'message': result.get('error', '无法找到路径')
            }), 404

    except Exception as e:
        logger.error(f"Path planning failed: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': 'Path planning failed',
            'message': str(e)
        }), 500


# ===============================================
# 请求日志中间件
# ===============================================

@app.before_request
def log_request():
    """记录每个请求"""
    logger.info(f"{request.method} {request.path} - {request.remote_addr}")


@app.after_request
def log_response(response):
    """记录每个响应"""
    logger.info(f"Response: {response.status_code}")
    return response


# ===============================================
# 应用启动
# ===============================================

def init_app():
    """初始化应用"""
    logger.info("正在初始化 Flask API...")

    # 验证配置
    try:
        config.validate()
        logger.info("✓ 配置验证通过")
    except ValueError as e:
        logger.error(f"✗ 配置错误: {e}")
        sys.exit(1)

    # 预加载图缓存
    try:
        logger.info("正在预加载路网图...")
        graph_cache.load_graph_from_database()
        cache_info = graph_cache.get_cache_info()

        if cache_info['status'] == 'loaded':
            logger.info(f"✓ 图加载成功: {cache_info['nodes_count']} 节点, {cache_info['edges_count']} 边")
        else:
            logger.warning("⚠ 图未加载，请检查数据库")
    except Exception as e:
        logger.error(f"✗ 图加载失败: {e}")

    logger.info("✓ Flask API 初始化完成")


if __name__ == '__main__':
    # 初始化应用
    init_app()

    # 启动 Flask 服务器
    logger.info("=" * 60)
    logger.info("Web GIS 路径规划 API 服务器")
    logger.info("=" * 60)
    logger.info(f"服务地址: http://localhost:5000")
    logger.info(f"健康检查: http://localhost:5000/api/health")
    logger.info(f"API 文档: http://localhost:5000/")
    logger.info("=" * 60)

    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )
