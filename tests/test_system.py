"""
系统功能测试脚本
验证各模块功能是否正常
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))


def test_config():
    """测试配置加载"""
    print("\n" + "=" * 60)
    print("测试 1: 配置加载")
    print("=" * 60)

    try:
        from src.config import config
        config.validate()
        print(f"✓ 配置加载成功")
        print(f"  数据库: {config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}")
        print(f"  用户: {config.DB_USER}")
        print(f"  默认算法: {config.DEFAULT_ALGORITHM}")
        return True
    except Exception as e:
        print(f"✗ 配置加载失败: {e}")
        return False


def test_database_connection():
    """测试数据库连接"""
    print("\n" + "=" * 60)
    print("测试 2: 数据库连接")
    print("=" * 60)

    try:
        from src.db_connection import test_connection
        success = test_connection()
        if success:
            print("✓ 数据库连接正常")
        else:
            print("✗ 数据库连接失败")
        return success
    except Exception as e:
        print(f"✗ 数据库连接测试失败: {e}")
        return False


def test_node_repository():
    """测试节点 Repository"""
    print("\n" + "=" * 60)
    print("测试 3: 节点 Repository")
    print("=" * 60)

    try:
        from src.repositories.node_repository import NodeRepository

        repo = NodeRepository()

        # 获取所有节点
        nodes = repo.get_all_nodes()
        print(f"✓ 节点总数: {len(nodes)}")

        if len(nodes) > 0:
            # 测试获取单个节点
            first_node = repo.get_node_by_id(nodes[0]['id'])
            if first_node:
                print(f"✓ 节点查询成功: ID={first_node['id']}, 坐标=({first_node['lon']}, {first_node['lat']})")
            return True
        else:
            print("⚠ 数据库中没有节点数据，请先导入 Shapefile")
            return False

    except Exception as e:
        print(f"✗ 节点 Repository 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_edge_repository():
    """测试边 Repository"""
    print("\n" + "=" * 60)
    print("测试 4: 边 Repository")
    print("=" * 60)

    try:
        from src.repositories.edge_repository import EdgeRepository

        repo = EdgeRepository()

        # 获取所有边
        edges = repo.get_all_edges()
        print(f"✓ 边总数: {len(edges)}")

        if len(edges) > 0:
            # 测试获取节点的出边
            first_edge = edges[0]
            node_edges = repo.get_edges_by_node(first_edge['start_node_id'], direction='out')
            print(f"✓ 节点 {first_edge['start_node_id']} 的出边数: {len(node_edges)}")
            return True
        else:
            print("⚠ 数据库中没有边数据，请先导入 Shapefile")
            return False

    except Exception as e:
        print(f"✗ 边 Repository 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_graph_cache():
    """测试图缓存"""
    print("\n" + "=" * 60)
    print("测试 5: 图缓存管理")
    print("=" * 60)

    try:
        from src.core.graph_cache import graph_cache

        # 加载图
        graph_cache.load_graph_from_database()

        # 获取缓存信息
        info = graph_cache.get_cache_info()

        if info['status'] == 'loaded':
            print(f"✓ 图加载成功")
            print(f"  节点数: {info['nodes_count']}")
            print(f"  边数: {info['edges_count']}")
            print(f"  加载时间: {info['last_load_time']}")
            return True
        else:
            print(f"✗ 图未加载: {info.get('message', '未知错误')}")
            return False

    except Exception as e:
        print(f"✗ 图缓存测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_custom_dijkstra():
    """测试自定义 Dijkstra 算法"""
    print("\n" + "=" * 60)
    print("测试 6: 自定义 Dijkstra 算法")
    print("=" * 60)

    try:
        from src.core.dijkstra_custom import Graph, dijkstra_custom

        # 创建测试图
        g = Graph()
        g.add_edge(1, 2, 1.0)
        g.add_edge(1, 3, 4.0)
        g.add_edge(2, 3, 2.0)
        g.add_edge(2, 4, 5.0)
        g.add_edge(3, 4, 1.0)

        # 测试路径查询
        path, distance = dijkstra_custom(g, 1, 4)

        if path and distance:
            print(f"✓ 算法测试成功")
            print(f"  路径: {' -> '.join(map(str, path))}")
            print(f"  距离: {distance}")
            return True
        else:
            print("✗ 算法测试失败")
            return False

    except Exception as e:
        print(f"✗ 自定义 Dijkstra 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_networkx_algorithm():
    """测试 NetworkX 算法"""
    print("\n" + "=" * 60)
    print("测试 7: NetworkX 算法")
    print("=" * 60)

    try:
        from src.core.dijkstra_networkx import NetworkXGraph

        # 创建测试图
        g = NetworkXGraph(directed=True)
        g.add_edge(1, 2, 1.0)
        g.add_edge(1, 3, 4.0)
        g.add_edge(2, 3, 2.0)
        g.add_edge(2, 4, 5.0)
        g.add_edge(3, 4, 1.0)

        # 测试路径查询
        path, distance = g.shortest_path(1, 4)

        if path and distance:
            print(f"✓ 算法测试成功")
            print(f"  路径: {' -> '.join(map(str, path))}")
            print(f"  距离: {distance}")
            return True
        else:
            print("✗ 算法测试失败")
            return False

    except Exception as e:
        print(f"✗ NetworkX 算法测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_pathfinding_service():
    """测试路径查询服务（需要实际数据）"""
    print("\n" + "=" * 60)
    print("测试 8: 路径查询服务")
    print("=" * 60)

    try:
        from src.services.pathfinding_service import PathfindingService
        from src.repositories.node_repository import NodeRepository

        # 检查是否有数据
        node_repo = NodeRepository()
        nodes = node_repo.get_all_nodes()

        if len(nodes) < 2:
            print("⚠ 数据不足，跳过路径查询测试（需要至少 2 个节点）")
            return True

        # 选择两个节点（使用连通性分析推荐的节点对）
        # 注意：由于路网可能不完全连通，使用已知可达的节点对
        # 如果这些节点不存在，回退到数据库中的任意两个节点
        try:
            # 尝试使用推荐的连通节点对
            start_node = {'id': 578}
            end_node = {'id': 417}

            # 验证节点是否存在
            if not any(n['id'] == 578 for n in nodes) or not any(n['id'] == 417 for n in nodes):
                # 如果推荐节点不存在，使用前两个节点
                start_node = nodes[0]
                end_node = nodes[1] if len(nodes) > 1 else nodes[0]
        except:
            start_node = nodes[0]
            end_node = nodes[1] if len(nodes) > 1 else nodes[0]

        print(f"测试节点: {start_node['id']} -> {end_node['id']}")

        # 测试服务
        service = PathfindingService()
        result = service.find_shortest_path_by_nodes(start_node['id'], end_node['id'])

        if result['success']:
            print(f"✓ 路径查询成功")
            print(f"  节点数: {result['node_count']}")
            print(f"  距离: {result['distance']:.2f} 米")
            print(f"  路径: {' -> '.join(map(str, result['path'][:5]))}{'...' if len(result['path']) > 5 else ''}")
            return True
        else:
            print(f"✗ 路径查询失败: {result.get('error', '未知错误')}")
            return False

    except Exception as e:
        print(f"✗ 路径查询服务测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("最短路径查询系统 - 功能测试")
    print("=" * 60)

    tests = [
        ("配置加载", test_config),
        ("数据库连接", test_database_connection),
        ("节点 Repository", test_node_repository),
        ("边 Repository", test_edge_repository),
        ("图缓存管理", test_graph_cache),
        ("自定义 Dijkstra", test_custom_dijkstra),
        ("NetworkX 算法", test_networkx_algorithm),
        ("路径查询服务", test_pathfinding_service),
    ]

    results = {}

    for name, test_func in tests:
        try:
            results[name] = test_func()
        except Exception as e:
            print(f"\n✗ 测试 '{name}' 异常: {e}")
            results[name] = False

    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)

    passed = sum(1 for r in results.values() if r)
    total = len(results)

    for name, result in results.items():
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{status} - {name}")

    print(f"\n总计: {passed}/{total} 通过")

    if passed == total:
        print("\n🎉 所有测试通过！系统运行正常。")
    else:
        print(f"\n⚠ {total - passed} 个测试失败，请检查配置和数据。")

    return passed == total


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
