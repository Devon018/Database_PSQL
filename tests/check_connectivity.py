"""
路网连通性分析脚本
检查路网是否连通，分析连通分量
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.db_connection import execute_query
import networkx as nx


def analyze_connectivity():
    """分析路网连通性"""
    print("\n" + "=" * 60)
    print("路网连通性分析")
    print("=" * 60)

    # 1. 加载所有边
    print("\n正在加载路网数据...")
    edges = execute_query("""
        SELECT start_node_id, end_node_id, weight
        FROM edges
        WHERE is_blocked = FALSE
        ORDER BY id;
    """)

    if not edges:
        print("✗ 数据库中没有边数据")
        return

    print(f"✓ 加载了 {len(edges)} 条边")

    # 2. 构建有向图
    print("\n正在构建有向图...")
    G_directed = nx.DiGraph()
    for edge in edges:
        G_directed.add_edge(
            edge['start_node_id'],
            edge['end_node_id'],
            weight=edge['weight']
        )

    print(f"✓ 有向图: {G_directed.number_of_nodes()} 个节点, {G_directed.number_of_edges()} 条边")

    # 3. 分析强连通分量（有向图）
    print("\n" + "=" * 60)
    print("强连通分量分析（有向图）")
    print("=" * 60)

    strongly_connected = list(nx.strongly_connected_components(G_directed))
    strongly_connected.sort(key=len, reverse=True)

    print(f"强连通分量数量: {len(strongly_connected)}")
    print(f"\n前 10 大强连通分量:")
    for i, component in enumerate(strongly_connected[:10], 1):
        nodes_list = sorted(list(component))[:5]
        nodes_str = ', '.join(map(str, nodes_list))
        if len(component) > 5:
            nodes_str += f", ... (共 {len(component)} 个节点)"
        print(f"  {i}. 大小: {len(component):5d} 节点 - 节点示例: [{nodes_str}]")

    # 4. 构建无向图（忽略方向）
    print("\n正在构建无向图...")
    G_undirected = G_directed.to_undirected()

    # 5. 分析弱连通分量（无向图）
    print("\n" + "=" * 60)
    print("弱连通分量分析（无向图，忽略方向）")
    print("=" * 60)

    weakly_connected = list(nx.connected_components(G_undirected))
    weakly_connected.sort(key=len, reverse=True)

    print(f"弱连通分量数量: {len(weakly_connected)}")
    print(f"\n前 10 大弱连通分量:")
    for i, component in enumerate(weakly_connected[:10], 1):
        nodes_list = sorted(list(component))[:5]
        nodes_str = ', '.join(map(str, nodes_list))
        if len(component) > 5:
            nodes_str += f", ... (共 {len(component)} 个节点)"
        print(f"  {i}. 大小: {len(component):5d} 节点 - 节点示例: [{nodes_str}]")

    # 6. 检查测试节点
    print("\n" + "=" * 60)
    print("测试节点连通性检查")
    print("=" * 60)

    all_nodes = list(G_directed.nodes())
    if len(all_nodes) < 2:
        print("✗ 节点数量不足")
        return

    test_start = all_nodes[0]
    test_end = all_nodes[-1]

    print(f"\n测试节点: {test_start} -> {test_end}")

    # 检查它们在哪个连通分量中
    start_component_idx = None
    end_component_idx = None

    for i, component in enumerate(strongly_connected):
        if test_start in component:
            start_component_idx = i
        if test_end in component:
            end_component_idx = i

    print(f"\n节点 {test_start} 在第 {start_component_idx + 1} 个强连通分量（大小: {len(strongly_connected[start_component_idx])}）")
    print(f"节点 {test_end} 在第 {end_component_idx + 1} 个强连通分量（大小: {len(strongly_connected[end_component_idx])}）")

    if start_component_idx == end_component_idx:
        print("✓ 两个节点在同一个强连通分量中，应该可以找到路径")
    else:
        print("✗ 两个节点在不同的强连通分量中，无法找到路径")

    # 7. 推荐测试节点对
    print("\n" + "=" * 60)
    print("推荐的测试节点对")
    print("=" * 60)

    if len(strongly_connected[0]) >= 2:
        largest_component = list(strongly_connected[0])
        recommended_pairs = []

        # 推荐 3 对节点
        import random
        random.seed(42)
        for _ in range(min(3, len(largest_component) // 2)):
            node1, node2 = random.sample(largest_component, 2)
            recommended_pairs.append((node1, node2))

        print(f"\n从最大强连通分量（{len(largest_component)} 个节点）中推荐的节点对：")
        for i, (n1, n2) in enumerate(recommended_pairs, 1):
            print(f"  {i}. 节点 {n1} -> 节点 {n2}")

        print(f"\n💡 建议修改 test_system.py，使用以下节点对进行测试：")
        print(f"   start_node_id = {recommended_pairs[0][0]}")
        print(f"   end_node_id = {recommended_pairs[0][1]}")

    # 8. 孤立节点检查
    print("\n" + "=" * 60)
    print("孤立节点检查")
    print("=" * 60)

    isolated_nodes = list(nx.isolates(G_directed))
    print(f"孤立节点数量: {len(isolated_nodes)}")
    if len(isolated_nodes) > 0:
        print(f"孤立节点示例: {isolated_nodes[:10]}")

    # 9. 度数统计
    print("\n" + "=" * 60)
    print("节点度数统计")
    print("=" * 60)

    out_degrees = dict(G_directed.out_degree())
    in_degrees = dict(G_directed.in_degree())

    # 没有出边的节点
    no_out = [node for node, deg in out_degrees.items() if deg == 0]
    # 没有入边的节点
    no_in = [node for node, deg in in_degrees.items() if deg == 0]

    print(f"没有出边的节点（终点）: {len(no_out)} 个")
    if len(no_out) > 0:
        print(f"  示例: {no_out[:10]}")

    print(f"没有入边的节点（起点）: {len(no_in)} 个")
    if len(no_in) > 0:
        print(f"  示例: {no_in[:10]}")

    # 10. 总结
    print("\n" + "=" * 60)
    print("总结")
    print("=" * 60)

    total_nodes = G_directed.number_of_nodes()
    largest_strong_size = len(strongly_connected[0])
    largest_weak_size = len(weakly_connected[0])

    print(f"总节点数: {total_nodes}")
    print(f"最大强连通分量大小: {largest_strong_size} ({largest_strong_size / total_nodes * 100:.1f}%)")
    print(f"最大弱连通分量大小: {largest_weak_size} ({largest_weak_size / total_nodes * 100:.1f}%)")

    if len(strongly_connected) == 1:
        print("\n✓ 路网强连通：任意两点都可以互相到达")
    elif len(weakly_connected) == 1:
        print("\n⚠ 路网弱连通：忽略方向时所有节点连通，但考虑方向时可能不可达")
        print("   这通常是由于单向道路导致的")
    else:
        print(f"\n✗ 路网不连通：存在 {len(weakly_connected)} 个独立的路网片段")
        print("   建议：在同一个连通分量内选择起终点进行测试")


if __name__ == '__main__':
    try:
        analyze_connectivity()
    except Exception as e:
        print(f"\n✗ 分析失败: {e}")
        import traceback
        traceback.print_exc()
