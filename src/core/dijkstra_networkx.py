"""
基于 NetworkX 的最短路径算法（生产版本）
使用成熟的 NetworkX 库，性能优异，功能完善
"""
import networkx as nx
from typing import List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class NetworkXGraph:
    """
    基于 NetworkX 的图包装类
    """

    def __init__(self, directed: bool = True):
        """
        初始化图

        Args:
            directed: 是否为有向图（默认 True）
        """
        if directed:
            self.graph = nx.DiGraph()
        else:
            self.graph = nx.Graph()

        logger.debug(f"创建 {'有向' if directed else '无向'} 图")

    def add_node(self, node_id: int, **attributes):
        """
        添加节点

        Args:
            node_id: 节点 ID
            **attributes: 节点属性（如坐标、名称等）
        """
        self.graph.add_node(node_id, **attributes)

    def add_edge(self, start_node: int, end_node: int, weight: float, **attributes):
        """
        添加边

        Args:
            start_node: 起始节点
            end_node: 终止节点
            weight: 权重
            **attributes: 边属性（如道路名称、类型等）
        """
        self.graph.add_edge(start_node, end_node, weight=weight, **attributes)

    def get_node_count(self) -> int:
        """获取节点数"""
        return self.graph.number_of_nodes()

    def get_edge_count(self) -> int:
        """获取边数"""
        return self.graph.number_of_edges()

    def shortest_path(
        self,
        start_node: int,
        end_node: int
    ) -> Tuple[Optional[List[int]], Optional[float]]:
        """
        计算最短路径（使用 Dijkstra 算法）

        Args:
            start_node: 起点
            end_node: 终点

        Returns:
            (路径, 总距离) 或 (None, None)
        """
        try:
            # 使用 NetworkX 的 dijkstra_path 算法
            path = nx.dijkstra_path(self.graph, start_node, end_node, weight='weight')

            # 计算路径长度
            distance = nx.dijkstra_path_length(self.graph, start_node, end_node, weight='weight')

            logger.debug(f"找到最短路径: {start_node} -> {end_node}, 距离: {distance}")
            return path, distance

        except nx.NetworkXNoPath:
            logger.warning(f"无法找到从 {start_node} 到 {end_node} 的路径")
            return None, None

        except nx.NodeNotFound as e:
            logger.error(f"节点不存在: {e}")
            return None, None

    def shortest_path_with_waypoints(
        self,
        start_node: int,
        end_node: int,
        waypoints: List[int]
    ) -> Tuple[Optional[List[int]], Optional[float]]:
        """
        计算带途径点的最短路径

        Args:
            start_node: 起点
            end_node: 终点
            waypoints: 途径点列表

        Returns:
            (完整路径, 总距离) 或 (None, None)
        """
        nodes_sequence = [start_node] + waypoints + [end_node]
        full_path = []
        total_distance = 0.0

        for i in range(len(nodes_sequence) - 1):
            segment_start = nodes_sequence[i]
            segment_end = nodes_sequence[i + 1]

            try:
                # 计算这一段的最短路径
                segment_path = nx.dijkstra_path(
                    self.graph, segment_start, segment_end, weight='weight'
                )
                segment_distance = nx.dijkstra_path_length(
                    self.graph, segment_start, segment_end, weight='weight'
                )

                # 拼接路径
                if full_path:
                    full_path.extend(segment_path[1:])
                else:
                    full_path.extend(segment_path)

                total_distance += segment_distance

            except (nx.NetworkXNoPath, nx.NodeNotFound) as e:
                logger.warning(f"途径点路径计算失败: {e}")
                return None, None

        logger.debug(f"带途径点的路径计算完成，总距离: {total_distance}")
        return full_path, total_distance

    def shortest_path_with_blocked_nodes(
        self,
        start_node: int,
        end_node: int,
        blocked_nodes: set
    ) -> Tuple[Optional[List[int]], Optional[float]]:
        """
        计算避开封禁节点的最短路径

        Args:
            start_node: 起点
            end_node: 终点
            blocked_nodes: 封禁节点集合

        Returns:
            (路径, 总距离) 或 (None, None)
        """
        # 检查起点和终点
        if start_node in blocked_nodes or end_node in blocked_nodes:
            logger.warning("起点或终点被封禁")
            return None, None

        try:
            # 创建子图（移除封禁节点）
            nodes_to_keep = set(self.graph.nodes()) - blocked_nodes
            subgraph = self.graph.subgraph(nodes_to_keep)

            # 在子图上计算最短路径
            path = nx.dijkstra_path(subgraph, start_node, end_node, weight='weight')
            distance = nx.dijkstra_path_length(subgraph, start_node, end_node, weight='weight')

            logger.debug(f"避开 {len(blocked_nodes)} 个封禁节点，找到路径，距离: {distance}")
            return path, distance

        except (nx.NetworkXNoPath, nx.NodeNotFound) as e:
            logger.warning(f"避开封禁节点后无法找到路径: {e}")
            return None, None

    def k_shortest_paths(
        self,
        start_node: int,
        end_node: int,
        k: int = 3
    ) -> List[Tuple[List[int], float]]:
        """
        计算 K 条最短路径

        Args:
            start_node: 起点
            end_node: 终点
            k: 路径数量

        Returns:
            [(路径1, 距离1), (路径2, 距离2), ...]
        """
        try:
            paths = []
            # 使用 NetworkX 的 shortest_simple_paths
            for i, path in enumerate(nx.shortest_simple_paths(
                self.graph, start_node, end_node, weight='weight'
            )):
                if i >= k:
                    break

                # 计算路径长度
                distance = sum(
                    self.graph[path[j]][path[j + 1]]['weight']
                    for j in range(len(path) - 1)
                )
                paths.append((path, distance))

            logger.debug(f"找到 {len(paths)} 条最短路径")
            return paths

        except (nx.NetworkXNoPath, nx.NodeNotFound) as e:
            logger.warning(f"K 短路径计算失败: {e}")
            return []

    def get_subgraph(self, nodes: set):
        """
        获取子图

        Args:
            nodes: 节点集合

        Returns:
            子图
        """
        return self.graph.subgraph(nodes)

    def to_dict(self) -> dict:
        """
        导出图为字典格式（用于序列化）

        Returns:
            图的字典表示
        """
        return nx.node_link_data(self.graph)

    @classmethod
    def from_dict(cls, data: dict, directed: bool = True):
        """
        从字典加载图

        Args:
            data: 图的字典表示
            directed: 是否为有向图

        Returns:
            NetworkXGraph 实例
        """
        graph_obj = cls(directed=directed)
        graph_obj.graph = nx.node_link_graph(data, directed=directed)
        return graph_obj


if __name__ == '__main__':
    # 测试代码
    print("=" * 60)
    print("测试 NetworkX 算法")
    print("=" * 60)

    # 创建测试图
    g = NetworkXGraph(directed=True)
    g.add_edge(1, 2, 1.0, name="路1")
    g.add_edge(1, 3, 4.0, name="路2")
    g.add_edge(2, 3, 2.0, name="路3")
    g.add_edge(2, 4, 5.0, name="路4")
    g.add_edge(3, 4, 1.0, name="路5")

    print(f"\n图信息:")
    print(f"  节点数: {g.get_node_count()}")
    print(f"  边数: {g.get_edge_count()}")

    # 测试基本最短路径
    print("\n测试 1: 基本最短路径 (1 -> 4)")
    path, distance = g.shortest_path(1, 4)
    print(f"路径: {path}")
    print(f"距离: {distance}")

    # 测试途径点
    print("\n测试 2: 带途径点 (1 -> 2 -> 4)")
    path, distance = g.shortest_path_with_waypoints(1, 4, [2])
    print(f"路径: {path}")
    print(f"距离: {distance}")

    # 测试封禁节点
    print("\n测试 3: 封禁节点 3 (1 -> 4)")
    path, distance = g.shortest_path_with_blocked_nodes(1, 4, {3})
    print(f"路径: {path}")
    print(f"距离: {distance}")

    # 测试 K 短路径
    print("\n测试 4: K 短路径 (1 -> 4, k=2)")
    paths = g.k_shortest_paths(1, 4, k=2)
    for i, (path, dist) in enumerate(paths, 1):
        print(f"路径 {i}: {path}, 距离: {dist}")
