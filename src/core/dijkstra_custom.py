"""
自定义 Dijkstra 最短路径算法实现（学习版本）
详细注释，帮助理解算法原理
"""
import heapq
from typing import Dict, List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class Graph:
    """
    图的数据结构
    使用邻接表表示图
    """

    def __init__(self):
        """初始化图"""
        self.adjacency_list: Dict[int, List[Tuple[int, float]]] = {}
        # adjacency_list 结构: {node_id: [(neighbor_id, weight), ...]}

    def add_node(self, node_id: int):
        """添加节点"""
        if node_id not in self.adjacency_list:
            self.adjacency_list[node_id] = []

    def add_edge(self, start_node: int, end_node: int, weight: float):
        """
        添加边

        Args:
            start_node: 起始节点 ID
            end_node: 终止节点 ID
            weight: 边的权重
        """
        # 确保节点存在
        self.add_node(start_node)
        self.add_node(end_node)

        # 添加边
        self.adjacency_list[start_node].append((end_node, weight))

    def get_neighbors(self, node_id: int) -> List[Tuple[int, float]]:
        """
        获取节点的所有邻居

        Args:
            node_id: 节点 ID

        Returns:
            邻居列表 [(neighbor_id, weight), ...]
        """
        return self.adjacency_list.get(node_id, [])

    def get_node_count(self) -> int:
        """获取节点数量"""
        return len(self.adjacency_list)

    def get_edge_count(self) -> int:
        """获取边数量"""
        return sum(len(neighbors) for neighbors in self.adjacency_list.values())


def dijkstra_custom(
    graph: Graph,
    start_node: int,
    end_node: int
) -> Tuple[Optional[List[int]], Optional[float]]:
    """
    Dijkstra 最短路径算法（自定义实现）

    算法原理：
    1. 初始化：起点距离为 0，其他所有点距离为无穷大
    2. 使用优先队列（最小堆）维护待处理节点
    3. 每次从队列中取出距离最小的节点
    4. 更新该节点所有邻居的最短距离（松弛操作）
    5. 重复直到找到终点或队列为空

    时间复杂度: O((V + E) log V)
    - V: 节点数
    - E: 边数

    Args:
        graph: 图对象
        start_node: 起点节点 ID
        end_node: 终点节点 ID

    Returns:
        (路径, 总距离) 或 (None, None) 如果无路径
    """

    # 1. 初始化数据结构
    # distances: 记录从起点到各节点的最短距离
    distances: Dict[int, float] = {start_node: 0}

    # previous: 记录每个节点的前驱节点，用于重构路径
    previous: Dict[int, Optional[int]] = {start_node: None}

    # visited: 记录已访问的节点（已确定最短路径的节点）
    visited = set()

    # priority_queue: 优先队列，存储 (距离, 节点ID)
    # Python 的 heapq 是最小堆
    priority_queue = [(0, start_node)]  # (distance, node_id)

    logger.debug(f"开始 Dijkstra 算法: {start_node} -> {end_node}")

    # 2. 主循环
    while priority_queue:
        # 从优先队列中取出距离最小的节点
        current_distance, current_node = heapq.heappop(priority_queue)

        # 如果该节点已访问过，跳过（因为优先队列可能有重复）
        if current_node in visited:
            continue

        # 标记为已访问
        visited.add(current_node)

        # 如果到达终点，提前结束
        if current_node == end_node:
            logger.debug(f"找到最短路径，距离: {current_distance}")
            break

        # 3. 松弛操作：遍历当前节点的所有邻居
        for neighbor, weight in graph.get_neighbors(current_node):
            # 如果邻居已访问，跳过
            if neighbor in visited:
                continue

            # 计算经由当前节点到达邻居的距离
            new_distance = current_distance + weight

            # 如果找到更短的路径，更新
            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                previous[neighbor] = current_node

                # 将邻居加入优先队列
                heapq.heappush(priority_queue, (new_distance, neighbor))

    # 4. 检查是否找到路径
    if end_node not in distances:
        logger.warning(f"无法找到从 {start_node} 到 {end_node} 的路径")
        return None, None

    # 5. 重构路径（从终点回溯到起点）
    path = []
    current = end_node
    while current is not None:
        path.append(current)
        current = previous.get(current)

    # 反转路径（变为起点 -> 终点）
    path.reverse()

    total_distance = distances[end_node]

    logger.debug(f"路径: {' -> '.join(map(str, path))}")
    logger.debug(f"总距离: {total_distance}")

    return path, total_distance


def dijkstra_with_waypoints(
    graph: Graph,
    start_node: int,
    end_node: int,
    waypoints: List[int]
) -> Tuple[Optional[List[int]], Optional[float]]:
    """
    带途径点的 Dijkstra 算法

    先计算 起点 -> 途径点1 -> 途径点2 -> ... -> 终点

    Args:
        graph: 图对象
        start_node: 起点
        end_node: 终点
        waypoints: 途径点列表

    Returns:
        (完整路径, 总距离) 或 (None, None)
    """
    # 构建途径点序列：起点 -> 途径点们 -> 终点
    nodes_sequence = [start_node] + waypoints + [end_node]

    full_path = []
    total_distance = 0.0

    # 逐段计算最短路径
    for i in range(len(nodes_sequence) - 1):
        segment_start = nodes_sequence[i]
        segment_end = nodes_sequence[i + 1]

        # 计算这一段的最短路径
        segment_path, segment_distance = dijkstra_custom(graph, segment_start, segment_end)

        if segment_path is None:
            logger.warning(f"无法找到从 {segment_start} 到 {segment_end} 的路径")
            return None, None

        # 拼接路径（避免重复节点）
        if full_path:
            full_path.extend(segment_path[1:])  # 跳过起点（已在上一段末尾）
        else:
            full_path.extend(segment_path)

        total_distance += segment_distance

    return full_path, total_distance


def dijkstra_with_blocked_nodes(
    graph: Graph,
    start_node: int,
    end_node: int,
    blocked_nodes: set
) -> Tuple[Optional[List[int]], Optional[float]]:
    """
    带不可达点的 Dijkstra 算法

    在算法中跳过被封禁的节点

    Args:
        graph: 图对象
        start_node: 起点
        end_node: 终点
        blocked_nodes: 封禁节点集合

    Returns:
        (路径, 总距离) 或 (None, None)
    """
    # 检查起点和终点是否被封禁
    if start_node in blocked_nodes or end_node in blocked_nodes:
        logger.warning("起点或终点被封禁")
        return None, None

    # 初始化
    distances: Dict[int, float] = {start_node: 0}
    previous: Dict[int, Optional[int]] = {start_node: None}
    visited = set()
    priority_queue = [(0, start_node)]

    while priority_queue:
        current_distance, current_node = heapq.heappop(priority_queue)

        if current_node in visited:
            continue

        visited.add(current_node)

        if current_node == end_node:
            break

        # 遍历邻居，跳过封禁节点
        for neighbor, weight in graph.get_neighbors(current_node):
            # 跳过封禁节点和已访问节点
            if neighbor in blocked_nodes or neighbor in visited:
                continue

            new_distance = current_distance + weight

            if neighbor not in distances or new_distance < distances[neighbor]:
                distances[neighbor] = new_distance
                previous[neighbor] = current_node
                heapq.heappush(priority_queue, (new_distance, neighbor))

    # 检查是否找到路径
    if end_node not in distances:
        logger.warning(f"无法找到避开封禁节点的路径")
        return None, None

    # 重构路径
    path = []
    current = end_node
    while current is not None:
        path.append(current)
        current = previous.get(current)
    path.reverse()

    return path, distances[end_node]


if __name__ == '__main__':
    # 测试代码
    print("=" * 60)
    print("测试自定义 Dijkstra 算法")
    print("=" * 60)

    # 创建测试图
    #     1
    #    / \
    #   2   3
    #    \ /
    #     4
    g = Graph()
    g.add_edge(1, 2, 1.0)
    g.add_edge(1, 3, 4.0)
    g.add_edge(2, 3, 2.0)
    g.add_edge(2, 4, 5.0)
    g.add_edge(3, 4, 1.0)

    print(f"\n图信息:")
    print(f"  节点数: {g.get_node_count()}")
    print(f"  边数: {g.get_edge_count()}")

    # 测试基本 Dijkstra
    print("\n测试 1: 基本 Dijkstra (1 -> 4)")
    path, distance = dijkstra_custom(g, 1, 4)
    print(f"路径: {path}")
    print(f"距离: {distance}")

    # 测试途径点
    print("\n测试 2: 带途径点 (1 -> 2 -> 4)")
    path, distance = dijkstra_with_waypoints(g, 1, 4, [2])
    print(f"路径: {path}")
    print(f"距离: {distance}")

    # 测试封禁节点
    print("\n测试 3: 封禁节点 3 (1 -> 4)")
    path, distance = dijkstra_with_blocked_nodes(g, 1, 4, {3})
    print(f"路径: {path}")
    print(f"距离: {distance}")
