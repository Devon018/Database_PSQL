"""
图结构缓存管理模块
从数据库加载图并缓存到内存，避免重复构建，提升性能
"""
import time
import logging
from typing import Optional
import threading

from src.config import config
from src.db_connection import execute_query
from src.core.dijkstra_custom import Graph as CustomGraph
from src.core.dijkstra_networkx import NetworkXGraph

logger = logging.getLogger(__name__)


class GraphCache:
    """
    图缓存管理器（单例模式）
    负责从数据库加载图并缓存到内存
    """

    _instance: Optional['GraphCache'] = None
    _lock = threading.Lock()

    def __new__(cls):
        """单例模式：确保只有一个缓存实例"""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化缓存"""
        if not hasattr(self, '_initialized'):
            self._custom_graph: Optional[CustomGraph] = None
            self._networkx_graph: Optional[NetworkXGraph] = None
            self._last_load_time: Optional[float] = None
            self._is_loading = False
            self._initialized = True
            logger.info("图缓存管理器初始化完成")

    def load_graph_from_database(self, force_reload: bool = False):
        """
        从数据库加载图到内存

        Args:
            force_reload: 是否强制重新加载（默认 False）
        """
        # 如果已加载且未过期，且不强制刷新，则跳过
        if not force_reload and self._is_graph_loaded() and not self._is_cache_expired():
            logger.info("图已缓存且未过期，跳过加载")
            return

        # 防止并发加载
        if self._is_loading:
            logger.warning("图正在加载中，请稍候")
            return

        try:
            self._is_loading = True
            logger.info("开始从数据库加载图...")

            start_time = time.time()

            # 1. 查询所有边（只查询未封禁的边）
            edges = execute_query("""
                SELECT
                    id,
                    start_node_id,
                    end_node_id,
                    weight,
                    name,
                    road_type,
                    oneway
                FROM edges
                WHERE is_blocked = FALSE
                ORDER BY start_node_id;
            """)

            if not edges:
                logger.warning("数据库中没有边数据，无法构建图")
                return

            # 2. 创建自定义图
            self._custom_graph = CustomGraph()

            # 3. 创建 NetworkX 图
            self._networkx_graph = NetworkXGraph(directed=True)

            # 4. 添加边到图中
            for edge in edges:
                start_node = edge['start_node_id']
                end_node = edge['end_node_id']
                weight = edge['weight']
                name = edge['name']
                road_type = edge['road_type']

                # 添加到自定义图
                self._custom_graph.add_edge(start_node, end_node, weight)

                # 添加到 NetworkX 图
                self._networkx_graph.add_edge(
                    start_node, end_node, weight,
                    name=name, road_type=road_type
                )

            # 5. 记录加载时间
            self._last_load_time = time.time()
            elapsed_time = self._last_load_time - start_time

            logger.info(f"✓ 图加载完成！")
            logger.info(f"  节点数: {self._networkx_graph.get_node_count()}")
            logger.info(f"  边数: {self._networkx_graph.get_edge_count()}")
            logger.info(f"  耗时: {elapsed_time:.2f} 秒")

        except Exception as e:
            logger.error(f"✗ 图加载失败: {e}")
            import traceback
            traceback.print_exc()

        finally:
            self._is_loading = False

    def get_custom_graph(self) -> Optional[CustomGraph]:
        """
        获取自定义图（懒加载）

        Returns:
            CustomGraph 实例或 None
        """
        if not self._is_graph_loaded():
            logger.info("图未加载，自动加载中...")
            self.load_graph_from_database()

        return self._custom_graph

    def get_networkx_graph(self) -> Optional[NetworkXGraph]:
        """
        获取 NetworkX 图（懒加载）

        Returns:
            NetworkXGraph 实例或 None
        """
        if not self._is_graph_loaded():
            logger.info("图未加载，自动加载中...")
            self.load_graph_from_database()

        return self._networkx_graph

    def refresh_cache(self):
        """
        刷新缓存（重新从数据库加载图）
        """
        logger.info("手动刷新图缓存")
        self.load_graph_from_database(force_reload=True)

    def clear_cache(self):
        """清空缓存"""
        logger.info("清空图缓存")
        self._custom_graph = None
        self._networkx_graph = None
        self._last_load_time = None

    def _is_graph_loaded(self) -> bool:
        """检查图是否已加载"""
        return self._custom_graph is not None and self._networkx_graph is not None

    def _is_cache_expired(self) -> bool:
        """
        检查缓存是否过期

        Returns:
            True 如果过期，False 如果未过期
        """
        if not config.ENABLE_GRAPH_CACHE:
            return True  # 如果禁用缓存，始终过期

        if self._last_load_time is None:
            return True

        elapsed_time = time.time() - self._last_load_time
        return elapsed_time > config.CACHE_REFRESH_INTERVAL

    def get_cache_info(self) -> dict:
        """
        获取缓存信息

        Returns:
            缓存状态字典
        """
        if not self._is_graph_loaded():
            return {
                'status': 'not_loaded',
                'message': '图未加载'
            }

        elapsed_time = time.time() - self._last_load_time if self._last_load_time else 0

        return {
            'status': 'loaded',
            'nodes_count': self._networkx_graph.get_node_count(),
            'edges_count': self._networkx_graph.get_edge_count(),
            'last_load_time': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self._last_load_time)),
            'elapsed_seconds': int(elapsed_time),
            'is_expired': self._is_cache_expired(),
            'cache_enabled': config.ENABLE_GRAPH_CACHE,
            'refresh_interval': config.CACHE_REFRESH_INTERVAL
        }


# 创建全局图缓存实例
graph_cache = GraphCache()


# ===============================================
# 便捷函数
# ===============================================

def get_graph(algorithm: str = None):
    """
    获取图实例

    Args:
        algorithm: 算法类型 ('custom' 或 'networkx')，默认使用配置中的算法

    Returns:
        图实例
    """
    if algorithm is None:
        algorithm = config.DEFAULT_ALGORITHM

    if algorithm == 'custom':
        return graph_cache.get_custom_graph()
    elif algorithm == 'networkx':
        return graph_cache.get_networkx_graph()
    else:
        raise ValueError(f"未知的算法类型: {algorithm}")


def preload_graph():
    """
    预加载图（在应用启动时调用）
    """
    logger.info("预加载图缓存...")
    graph_cache.load_graph_from_database()


if __name__ == '__main__':
    # 测试缓存
    print("=" * 60)
    print("测试图缓存管理器")
    print("=" * 60)

    # 测试加载
    print("\n1. 加载图...")
    graph_cache.load_graph_from_database()

    # 测试获取
    print("\n2. 获取 NetworkX 图...")
    nx_graph = graph_cache.get_networkx_graph()
    if nx_graph:
        print(f"  节点数: {nx_graph.get_node_count()}")
        print(f"  边数: {nx_graph.get_edge_count()}")

    # 测试缓存信息
    print("\n3. 缓存信息:")
    info = graph_cache.get_cache_info()
    for key, value in info.items():
        print(f"  {key}: {value}")

    # 测试第二次加载（应该跳过）
    print("\n4. 第二次加载（应该跳过）...")
    graph_cache.load_graph_from_database()

    # 测试强制刷新
    print("\n5. 强制刷新缓存...")
    graph_cache.refresh_cache()
