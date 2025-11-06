"""
最短路径查询系统 - 主程序入口
提供交互式命令行界面
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.config import config
from src.services.pathfinding_service import PathfindingService
from src.core.graph_cache import graph_cache
import logging

# 配置日志
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def print_banner():
    """打印欢迎信息"""
    print("\n" + "=" * 60)
    print("最短路径查询系统")
    print("=" * 60)
    print(f"算法: {config.DEFAULT_ALGORITHM}")
    print(f"图缓存: {'启用' if config.ENABLE_GRAPH_CACHE else '禁用'}")
    print("=" * 60 + "\n")


def print_menu():
    """打印菜单"""
    print("\n可用命令:")
    print("  1. 查询最短路径（输入坐标）")
    print("  2. 查询最短路径（输入节点 ID）")
    print("  3. 查询带途径点的路径")
    print("  4. 查看缓存状态")
    print("  5. 刷新缓存")
    print("  6. 切换算法")
    print("  0. 退出")
    print()


def query_path_by_coordinates(service):
    """通过坐标查询路径"""
    print("\n--- 查询最短路径（坐标）---")

    try:
        start_lon = float(input("起点经度: "))
        start_lat = float(input("起点纬度: "))
        end_lon = float(input("终点经度: "))
        end_lat = float(input("终点纬度: "))

        print("\n正在查询...")
        result = service.find_shortest_path(start_lon, start_lat, end_lon, end_lat)

        if result['success']:
            print(f"\n✓ 查询成功！")
            print(f"  路径节点数: {result['node_count']}")
            print(f"  总距离: {result['distance']:.2f} 米")
            print(f"  路径: {' -> '.join(map(str, result['path'][:10]))}{'...' if len(result['path']) > 10 else ''}")
        else:
            print(f"\n✗ 查询失败: {result['error']}")

    except ValueError as e:
        print(f"\n✗ 输入错误: {e}")
    except Exception as e:
        print(f"\n✗ 查询异常: {e}")


def query_path_by_nodes(service):
    """通过节点 ID 查询路径"""
    print("\n--- 查询最短路径（节点 ID）---")

    try:
        start_node_id = int(input("起点节点 ID: "))
        end_node_id = int(input("终点节点 ID: "))

        print("\n正在查询...")
        result = service.find_shortest_path_by_nodes(start_node_id, end_node_id)

        if result['success']:
            print(f"\n✓ 查询成功！")
            print(f"  路径节点数: {result['node_count']}")
            print(f"  总距离: {result['distance']:.2f} 米")
            print(f"  路径: {' -> '.join(map(str, result['path']))}")
        else:
            print(f"\n✗ 查询失败: {result['error']}")

    except ValueError as e:
        print(f"\n✗ 输入错误: {e}")
    except Exception as e:
        print(f"\n✗ 查询异常: {e}")


def query_path_with_waypoints(service):
    """查询带途径点的路径"""
    print("\n--- 查询带途径点的路径 ---")

    try:
        start_lon = float(input("起点经度: "))
        start_lat = float(input("起点纬度: "))
        end_lon = float(input("终点经度: "))
        end_lat = float(input("终点纬度: "))

        waypoints_input = input("途径点（格式: lon1,lat1;lon2,lat2 或直接回车跳过）: ").strip()

        waypoints = []
        if waypoints_input:
            for wp in waypoints_input.split(';'):
                lon, lat = map(float, wp.split(','))
                waypoints.append((lon, lat))

        print(f"\n正在查询（途径点数: {len(waypoints)}）...")
        result = service.find_path_with_waypoints(start_lon, start_lat, end_lon, end_lat, waypoints)

        if result['success']:
            print(f"\n✓ 查询成功！")
            print(f"  路径节点数: {len(result['path'])}")
            print(f"  总距离: {result['distance']:.2f} 米")
            print(f"  路径: {' -> '.join(map(str, result['path'][:10]))}{'...' if len(result['path']) > 10 else ''}")
        else:
            print(f"\n✗ 查询失败: {result['error']}")

    except ValueError as e:
        print(f"\n✗ 输入错误: {e}")
    except Exception as e:
        print(f"\n✗ 查询异常: {e}")


def show_cache_status():
    """显示缓存状态"""
    print("\n--- 缓存状态 ---")
    info = graph_cache.get_cache_info()

    if info['status'] == 'loaded':
        print(f"状态: 已加载")
        print(f"节点数: {info['nodes_count']}")
        print(f"边数: {info['edges_count']}")
        print(f"加载时间: {info['last_load_time']}")
        print(f"已加载: {info['elapsed_seconds']} 秒")
        print(f"是否过期: {'是' if info['is_expired'] else '否'}")
    else:
        print(f"状态: 未加载")


def refresh_cache():
    """刷新缓存"""
    print("\n--- 刷新缓存 ---")
    confirm = input("确认刷新缓存？(y/n): ").lower()

    if confirm == 'y':
        print("正在刷新...")
        graph_cache.refresh_cache()
        print("✓ 缓存刷新完成")
    else:
        print("已取消")


def switch_algorithm(service):
    """切换算法"""
    print("\n--- 切换算法 ---")
    print(f"当前算法: {service.algorithm}")
    print("1. networkx（生产版本，推荐）")
    print("2. custom（自定义学习版本）")

    choice = input("选择算法 (1/2): ").strip()

    if choice == '1':
        service.algorithm = 'networkx'
        print("✓ 已切换到 NetworkX 算法")
    elif choice == '2':
        service.algorithm = 'custom'
        print("✓ 已切换到自定义 Dijkstra 算法")
    else:
        print("✗ 无效选择")


def main():
    """主程序"""
    print_banner()

    # 验证配置
    try:
        config.validate()
    except ValueError as e:
        print(f"✗ 配置错误: {e}")
        print("\n请按照以下步骤配置：")
        print("  1. 复制 .env.example 为 .env")
        print("  2. 修改 .env 文件中的数据库密码")
        sys.exit(1)

    # 创建服务实例
    try:
        service = PathfindingService()
        print("✓ 服务初始化成功")

        # 预加载图
        print("正在加载路网图...")
        graph_cache.load_graph_from_database()

    except Exception as e:
        print(f"✗ 服务初始化失败: {e}")
        sys.exit(1)

    # 主循环
    while True:
        try:
            print_menu()
            choice = input("请选择操作 (0-6): ").strip()

            if choice == '0':
                print("\n再见！")
                break
            elif choice == '1':
                query_path_by_coordinates(service)
            elif choice == '2':
                query_path_by_nodes(service)
            elif choice == '3':
                query_path_with_waypoints(service)
            elif choice == '4':
                show_cache_status()
            elif choice == '5':
                refresh_cache()
            elif choice == '6':
                switch_algorithm(service)
            else:
                print("\n✗ 无效的选择，请输入 0-6")

        except KeyboardInterrupt:
            print("\n\n中断，正在退出...")
            break
        except Exception as e:
            print(f"\n✗ 发生错误: {e}")
            import traceback
            traceback.print_exc()


if __name__ == '__main__':
    main()
