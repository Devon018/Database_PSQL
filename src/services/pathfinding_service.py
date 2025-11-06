"""
路径查询服务
业务逻辑层，整合数据访问层和算法模块，提供路径查询功能
"""
from typing import Optional, List, Tuple
import logging

from src.config import config
from src.repositories.node_repository import NodeRepository
from src.repositories.edge_repository import EdgeRepository
from src.core.graph_cache import graph_cache
from src.core.dijkstra_custom import (
    dijkstra_custom,
    dijkstra_with_waypoints,
    dijkstra_with_blocked_nodes
)

logger = logging.getLogger(__name__)


class PathfindingService:
    """路径查询服务类"""

    def __init__(self, algorithm: str = None):
        """
        初始化服务

        Args:
            algorithm: 算法类型 ('custom' 或 'networkx')，默认使用配置中的算法
        """
        self.algorithm = algorithm or config.DEFAULT_ALGORITHM
        self.node_repo = NodeRepository()
        self.edge_repo = EdgeRepository()

        logger.info(f"路径查询服务初始化完成（算法: {self.algorithm}）")

    def find_shortest_path(
        self,
        start_lon: float,
        start_lat: float,
        end_lon: float,
        end_lat: float
    ) -> dict:
        """
        查找最短路径（输入坐标）

        Args:
            start_lon: 起点经度
            start_lat: 起点纬度
            end_lon: 终点经度
            end_lat: 终点纬度

        Returns:
            结果字典，包含路径、距离等信息
        """
        try:
            # 1. 找到起点和终点对应的路网节点
            start_node = self.node_repo.find_nearest_node(start_lon, start_lat)
            end_node = self.node_repo.find_nearest_node(end_lon, end_lat)

            if not start_node or not end_node:
                return {
                    'success': False,
                    'error': '无法找到起点或终点附近的路网节点',
                    'details': {
                        'start_node_found': start_node is not None,
                        'end_node_found': end_node is not None
                    }
                }

            start_node_id = start_node['id']
            end_node_id = end_node['id']

            logger.info(f"起点坐标 ({start_lon}, {start_lat}) -> 节点 {start_node_id} (距离 {start_node['distance']:.2f}m)")
            logger.info(f"终点坐标 ({end_lon}, {end_lat}) -> 节点 {end_node_id} (距离 {end_node['distance']:.2f}m)")

            # 2. 调用路径查询
            return self.find_shortest_path_by_nodes(start_node_id, end_node_id)

        except Exception as e:
            logger.error(f"路径查询失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                'success': False,
                'error': str(e)
            }

    def find_shortest_path_by_nodes(
        self,
        start_node_id: int,
        end_node_id: int
    ) -> dict:
        """
        查找最短路径（输入节点 ID）

        Args:
            start_node_id: 起点节点 ID
            end_node_id: 终点节点 ID

        Returns:
            结果字典
        """
        try:
            # 获取图
            if self.algorithm == 'networkx':
                graph = graph_cache.get_networkx_graph()
                if graph is None:
                    return {'success': False, 'error': '图未加载'}

                path, distance = graph.shortest_path(start_node_id, end_node_id)

            elif self.algorithm == 'custom':
                graph = graph_cache.get_custom_graph()
                if graph is None:
                    return {'success': False, 'error': '图未加载'}

                path, distance = dijkstra_custom(graph, start_node_id, end_node_id)

            else:
                return {'success': False, 'error': f'未知算法类型: {self.algorithm}'}

            # 检查结果
            if path is None:
                return {
                    'success': False,
                    'error': f'无法找到从节点 {start_node_id} 到节点 {end_node_id} 的路径'
                }

            # 获取路径节点详细信息
            path_nodes = []
            for node_id in path:
                node_info = self.node_repo.get_node_by_id(node_id)
                if node_info:
                    path_nodes.append(node_info)

            # 获取路径几何信息（用于可视化）
            path_geometry = self.edge_repo.get_path_geometry(path)

            logger.info(f"✓ 找到路径: {len(path)} 个节点, 总距离: {distance:.2f}m")

            return {
                'success': True,
                'path': path,
                'distance': distance,
                'node_count': len(path),
                'path_nodes': path_nodes,
                'path_geometry': path_geometry,
                'algorithm': self.algorithm
            }

        except Exception as e:
            logger.error(f"路径查询失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                'success': False,
                'error': str(e)
            }

    def find_path_with_waypoints(
        self,
        start_lon: float,
        start_lat: float,
        end_lon: float,
        end_lat: float,
        waypoints: List[Tuple[float, float]]
    ) -> dict:
        """
        查找带途径点的路径

        Args:
            start_lon: 起点经度
            start_lat: 起点纬度
            end_lon: 终点经度
            end_lat: 终点纬度
            waypoints: 途径点列表 [(lon1, lat1), (lon2, lat2), ...]

        Returns:
            结果字典
        """
        try:
            # 1. 转换所有坐标到节点 ID
            start_node = self.node_repo.find_nearest_node(start_lon, start_lat)
            end_node = self.node_repo.find_nearest_node(end_lon, end_lat)

            if not start_node or not end_node:
                return {'success': False, 'error': '无法找到起点或终点附近的路网节点'}

            # 转换途径点
            waypoint_node_ids = []
            for lon, lat in waypoints:
                node = self.node_repo.find_nearest_node(lon, lat)
                if node:
                    waypoint_node_ids.append(node['id'])
                else:
                    return {'success': False, 'error': f'无法找到途径点 ({lon}, {lat}) 附近的路网节点'}

            # 2. 调用算法
            if self.algorithm == 'networkx':
                graph = graph_cache.get_networkx_graph()
                if graph is None:
                    return {'success': False, 'error': '图未加载'}

                path, distance = graph.shortest_path_with_waypoints(
                    start_node['id'], end_node['id'], waypoint_node_ids
                )

            elif self.algorithm == 'custom':
                graph = graph_cache.get_custom_graph()
                if graph is None:
                    return {'success': False, 'error': '图未加载'}

                path, distance = dijkstra_with_waypoints(
                    graph, start_node['id'], end_node['id'], waypoint_node_ids
                )

            else:
                return {'success': False, 'error': f'未知算法类型: {self.algorithm}'}

            if path is None:
                return {'success': False, 'error': '无法找到满足途径点的路径'}

            # 获取详细信息
            path_nodes = [self.node_repo.get_node_by_id(nid) for nid in path]
            path_geometry = self.edge_repo.get_path_geometry(path)

            logger.info(f"✓ 找到途径路径: {len(path)} 个节点, 总距离: {distance:.2f}m")

            return {
                'success': True,
                'path': path,
                'distance': distance,
                'waypoints_count': len(waypoints),
                'path_nodes': path_nodes,
                'path_geometry': path_geometry,
                'algorithm': self.algorithm
            }

        except Exception as e:
            logger.error(f"途径路径查询失败: {e}")
            return {'success': False, 'error': str(e)}

    def find_path_avoiding_nodes(
        self,
        start_lon: float,
        start_lat: float,
        end_lon: float,
        end_lat: float,
        blocked_node_ids: List[int]
    ) -> dict:
        """
        查找避开封禁节点的路径

        Args:
            start_lon: 起点经度
            start_lat: 起点纬度
            end_lon: 终点经度
            end_lat: 终点纬度
            blocked_node_ids: 封禁节点 ID 列表

        Returns:
            结果字典
        """
        try:
            # 转换坐标到节点
            start_node = self.node_repo.find_nearest_node(start_lon, start_lat)
            end_node = self.node_repo.find_nearest_node(end_lon, end_lat)

            if not start_node or not end_node:
                return {'success': False, 'error': '无法找到起点或终点附近的路网节点'}

            blocked_set = set(blocked_node_ids)

            # 调用算法
            if self.algorithm == 'networkx':
                graph = graph_cache.get_networkx_graph()
                if graph is None:
                    return {'success': False, 'error': '图未加载'}

                path, distance = graph.shortest_path_with_blocked_nodes(
                    start_node['id'], end_node['id'], blocked_set
                )

            elif self.algorithm == 'custom':
                graph = graph_cache.get_custom_graph()
                if graph is None:
                    return {'success': False, 'error': '图未加载'}

                path, distance = dijkstra_with_blocked_nodes(
                    graph, start_node['id'], end_node['id'], blocked_set
                )

            else:
                return {'success': False, 'error': f'未知算法类型: {self.algorithm}'}

            if path is None:
                return {'success': False, 'error': '无法找到避开封禁节点的路径'}

            path_nodes = [self.node_repo.get_node_by_id(nid) for nid in path]
            path_geometry = self.edge_repo.get_path_geometry(path)

            logger.info(f"✓ 找到避障路径: {len(path)} 个节点, 总距离: {distance:.2f}m, 避开 {len(blocked_set)} 个节点")

            return {
                'success': True,
                'path': path,
                'distance': distance,
                'blocked_nodes_count': len(blocked_set),
                'path_nodes': path_nodes,
                'path_geometry': path_geometry,
                'algorithm': self.algorithm
            }

        except Exception as e:
            logger.error(f"避障路径查询失败: {e}")
            return {'success': False, 'error': str(e)}


# 创建默认服务实例
default_pathfinding_service = PathfindingService()


if __name__ == '__main__':
    # 测试服务
    print("=" * 60)
    print("测试路径查询服务")
    print("=" * 60)

    service = PathfindingService()

    # 注意：这里使用的是示例坐标，实际使用时需要替换为真实坐标
    print("\n测试 1: 基本路径查询")
    result = service.find_shortest_path(
        start_lon=121.436,
        start_lat=31.026,
        end_lon=121.438,
        end_lat=31.028
    )
    print(f"结果: {result}")
