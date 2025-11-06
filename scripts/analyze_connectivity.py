#!/usr/bin/env python3
"""
路网连通性分析脚本
分析数据库中的路网连通性，找出连通分量、孤立节点等问题
"""
import sys
import psycopg2
from collections import defaultdict, deque
import networkx as nx
from pathlib import Path

# 可选依赖
try:
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("⚠️  matplotlib 未安装，将跳过可视化功能")

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config
from src.db_connection import execute_query


class ConnectivityAnalyzer:
    """路网连通性分析器"""

    def __init__(self):
        self.conn = None
        self.graph = None

    def connect(self):
        """连接数据库"""
        try:
            self.conn = psycopg2.connect(
                host=config.DB_HOST,
                port=config.DB_PORT,
                dbname=config.DB_NAME,
                user=config.DB_USER,
                password=config.DB_PASSWORD
            )
            print(f"✓ 连接数据库成功: {config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}")
        except Exception as e:
            print(f"✗ 数据库连接失败: {e}")
            sys.exit(1)

    def build_graph(self):
        """构建路网图"""
        print("\n🔗 构建路网图...")

        # 使用NetworkX构建图
        self.graph = nx.Graph()

        # 加载所有节点
        nodes = execute_query("""
            SELECT id, ST_X(geom) as lon, ST_Y(geom) as lat
            FROM nodes
        """)

        for node in nodes:
            self.graph.add_node(node['id'], pos=(node['lon'], node['lat']))

        print(f"  加载节点: {len(nodes)} 个")

        # 加载所有边
        edges = execute_query("""
            SELECT start_node_id, end_node_id, length
            FROM edges
            WHERE is_blocked = FALSE
        """)

        for edge in edges:
            self.graph.add_edge(edge['start_node_id'], edge['end_node_id'], weight=edge['length'])

        print(f"  加载边: {len(edges)} 条")
        print(f"  ✓ 路网图构建完成")

    def analyze_basic_connectivity(self):
        """基础连通性分析"""
        print("\n📊 基础连通性分析")
        print("=" * 50)

        # 基本统计
        num_nodes = self.graph.number_of_nodes()
        num_edges = self.graph.number_of_edges()

        print(f"节点总数: {num_nodes}")
        print(f"边总数: {num_edges}")

        if num_nodes == 0:
            print("❌ 没有节点数据")
            return

        # 连通性指标
        is_connected = nx.is_connected(self.graph)
        print(f"图是否连通: {'✓ 是' if is_connected else '❌ 否'}")

        if is_connected:
            print("✓ 整个路网是连通的，任意两点间都有路径")
            return

        # 连通分量分析
        components = list(nx.connected_components(self.graph))
        num_components = len(components)

        print(f"连通分量数量: {num_components}")

        # 分析每个连通分量
        print("\n连通分量详情:")
        for i, component in enumerate(components, 1):
            size = len(component)
            percentage = (size / num_nodes) * 100

            # 找到连通分量中的代表性节点
            sample_node = list(component)[0]
            pos = self.graph.nodes[sample_node]['pos']

            print(f"  分量 {i}: {size} 个节点 ({percentage:.1f}%)")
            print(f"    中心位置: ({pos[0]:.6f}, {pos[1]:.6f})")
            print(f"    示例节点: {sample_node}")

    def find_largest_component(self):
        """找到最大连通分量"""
        print("\n🏆 最大连通分量分析")
        print("=" * 50)

        components = list(nx.connected_components(self.graph))
        if not components:
            print("❌ 没有连通分量")
            return None

        # 找到最大分量
        largest_component = max(components, key=len)
        size = len(largest_component)
        percentage = (size / self.graph.number_of_nodes()) * 100

        print(f"最大连通分量: {size} 个节点 ({percentage:.1f}%)")

        # 计算最大分量的统计信息
        subgraph = self.graph.subgraph(largest_component)

        # 直径和平均路径长度
        if subgraph.number_of_nodes() > 1:
            try:
                diameter = nx.diameter(subgraph)
                avg_path_length = nx.average_shortest_path_length(subgraph)
                print(f"直径: {diameter}")
                print(f"平均路径长度: {avg_path_length:.2f}")
            except nx.NetworkXError:
                print("⚠️  无法计算直径（可能存在孤立边）")

        # 密度
        density = nx.density(subgraph)
        print(f"图密度: {density:.4f}")

        return largest_component

    def analyze_node_connectivity(self):
        """节点连通性分析"""
        print("\n🔍 节点连通性分析")
        print("=" * 50)

        # 节点度数分布
        degrees = dict(self.graph.degree())

        if not degrees:
            print("❌ 没有度数数据")
            return

        degree_counts = defaultdict(int)
        for node, degree in degrees.items():
            degree_counts[degree] += 1

        print("度数分布:")
        for degree in sorted(degree_counts.keys()):
            count = degree_counts[degree]
            percentage = (count / len(degrees)) * 100
            print(f"  度数 {degree}: {count} 个节点 ({percentage:.1f}%)")

        # 找出度数异常的节点
        max_degree = max(degrees.values())
        min_degree = min(degrees.values())

        print(f"\n最大度数: {max_degree}")
        print(f"最小度数: {min_degree}")

        # 找出孤立节点（度数为0）
        isolated_nodes = [node for node, degree in degrees.items() if degree == 0]
        if isolated_nodes:
            print(f"⚠️  孤立节点数量: {len(isolated_nodes)}")
            print("孤立节点示例:", isolated_nodes[:5])

        # 找出叶节点（度数为1）
        leaf_nodes = [node for node, degree in degrees.items() if degree == 1]
        if leaf_nodes:
            print(f"🍃 叶节点数量: {len(leaf_nodes)}")

    def test_random_paths(self, num_tests=100):
        """随机路径测试"""
        print(f"\n🎲 随机路径测试 ({num_tests} 次)")
        print("=" * 50)

        components = list(nx.connected_components(self.graph))

        if len(components) < 2:
            print("⚠️  只有一个连通分量，无法测试跨分量路径")
            return

        import random

        success_count = 0
        failure_count = 0
        total_distance = 0
        successful_paths = []

        for i in range(num_tests):
            # 随机选择两个节点
            node1, node2 = random.sample(list(self.graph.nodes()), 2)

            try:
                # 尝试找到最短路径
                path_length = nx.shortest_path_length(self.graph, node1, node2)
                path = nx.shortest_path(self.graph, node1, node2)

                success_count += 1
                total_distance += path_length
                successful_paths.append((node1, node2, path_length, len(path)))

            except nx.NetworkXNoPath:
                failure_count += 1
            except Exception as e:
                print(f"⚠️  路径计算异常: {e}")
                failure_count += 1

        success_rate = (success_count / num_tests) * 100

        print(f"成功路径: {success_count} ({success_rate:.1f}%)")
        print(f"失败路径: {failure_count} ({100-success_rate:.1f}%)")

        if success_count > 0:
            avg_distance = total_distance / success_count
            print(f"平均路径长度: {avg_distance:.2f}")

            # 显示一些成功的路径示例
            print("\n成功路径示例:")
            for i, (n1, n2, length, hops) in enumerate(successful_paths[:3]):
                print(f"  {i+1}. 节点{n1} → 节点{n2}: 长度={length:.2f}, 跳数={hops}")

    def find_connectivity_issues(self):
        """找出连通性问题"""
        print("\n🚨 连通性问题诊断")
        print("=" * 50)

        issues = []

        # 检查连通分量数量
        components = list(nx.connected_components(self.graph))
        if len(components) > 1:
            issues.append(f"路网被分割成 {len(components)} 个不连通的分量")

        # 检查孤立节点
        isolated_nodes = list(nx.isolates(self.graph))
        if isolated_nodes:
            issues.append(f"发现 {len(isolated_nodes)} 个孤立节点")

        # 检查度数异常
        degrees = dict(self.graph.degree())
        zero_degree_nodes = [node for node, degree in degrees.items() if degree == 0]
        if zero_degree_nodes:
            issues.append(f"发现 {len(zero_degree_nodes)} 个零度数节点")

        # 检查悬挂边
        bridge_edges = list(nx.bridges(self.graph))
        if bridge_edges:
            issues.append(f"发现 {len(bridge_edges)} 条桥梁边（删除后会分割连通分量）")

        if issues:
            print("发现以下问题:")
            for i, issue in enumerate(issues, 1):
                print(f"  {i}. {issue}")
        else:
            print("✓ 未发现明显的连通性问题")

        return issues

    def generate_visualization(self, output_file="connectivity_analysis.png"):
        """生成连通性可视化图"""
        if not HAS_MATPLOTLIB:
            print(f"\n📈 跳过可视化（需要安装 matplotlib: pip install matplotlib）")
            return

        print(f"\n📈 生成可视化图表: {output_file}")

        try:
            plt.figure(figsize=(15, 10))

            # 子图1: 度数分布
            plt.subplot(2, 2, 1)
            degrees = [d for n, d in self.graph.degree()]
            plt.hist(degrees, bins=20, alpha=0.7, color='skyblue')
            plt.xlabel('节点度数')
            plt.ylabel('节点数量')
            plt.title('节点度数分布')

            # 子图2: 连通分量大小分布
            plt.subplot(2, 2, 2)
            components = list(nx.connected_components(self.graph))
            component_sizes = [len(c) for c in components]
            plt.bar(range(len(component_sizes)), sorted(component_sizes, reverse=True), color='lightcoral')
            plt.xlabel('连通分量编号')
            plt.ylabel('节点数量')
            plt.title('连通分量大小分布')

            # 子图3: 路径长度分布（采样）
            plt.subplot(2, 2, 3)
            path_lengths = []
            components = [c for c in components if len(c) > 1]  # 只考虑有多个节点的分量

            for component in components[:5]:  # 只分析前5个分量
                subgraph = self.graph.subgraph(component)
                nodes = list(subgraph.nodes())
                if len(nodes) > 10:
                    sample_nodes = nodes[:10]
                    for i in range(len(sample_nodes)):
                        for j in range(i+1, min(i+5, len(sample_nodes))):
                            try:
                                length = nx.shortest_path_length(subgraph, sample_nodes[i], sample_nodes[j])
                                path_lengths.append(length)
                            except:
                                pass

            if path_lengths:
                plt.hist(path_lengths, bins=20, alpha=0.7, color='lightgreen')
                plt.xlabel('路径长度')
                plt.ylabel('频次')
                plt.title('路径长度分布（采样）')

            # 子图4: 统计摘要
            plt.subplot(2, 2, 4)
            plt.axis('off')

            stats_text = f"""路网统计摘要

总节点数: {self.graph.number_of_nodes()}
总边数: {self.graph.number_of_edges()}
连通分量数: {len(components)}
最大分量大小: {max([len(c) for c in components]) if components else 0}
平均度数: {sum(dict(self.graph.degree()).values()) / len(dict(self.graph.degree())):.2f}
图密度: {nx.density(self.graph):.4f}
            """

            plt.text(0.1, 0.5, stats_text, fontsize=12, verticalalignment='center', family='monospace')

            plt.tight_layout()
            plt.savefig(output_file, dpi=300, bbox_inches='tight')
            print(f"✓ 可视化图表已保存: {output_file}")

        except Exception as e:
            print(f"⚠️  生成可视化失败: {e}")

    def run_full_analysis(self):
        """运行完整的连通性分析"""
        print("🚀 开始路网连通性分析")
        print("=" * 60)

        # 连接数据库
        self.connect()

        # 构建图
        self.build_graph()

        if not self.graph or self.graph.number_of_nodes() == 0:
            print("❌ 没有有效的路网数据")
            return

        # 执行各项分析
        self.analyze_basic_connectivity()
        largest_component = self.find_largest_component()
        self.analyze_node_connectivity()
        self.test_random_paths()
        issues = self.find_connectivity_issues()

        # 生成可视化
        try:
            self.generate_visualization()
        except ImportError:
            print("\n⚠️  跳过可视化（需要安装 matplotlib: pip install matplotlib）")

        # 总结建议
        print("\n💡 改进建议")
        print("=" * 50)

        if len(issues) > 0:
            print("基于分析结果，建议采取以下措施:")

            if "不连通的分量" in str(issues):
                print("1. 🔗 连通性修复:")
                print("   - 检查路网数据是否完整")
                print("   - 添加缺失的连接道路")
                print("   - 修复数据导入过程中的错误")

            if "孤立节点" in str(issues):
                print("2. 🏝️  孤立节点处理:")
                print("   - 删除无效的孤立节点")
                print("   - 或为孤立节点添加必要的连接")

            if "桥梁边" in str(issues):
                print("3. 🌉 关键道路维护:")
                print("   - 重点维护桥梁边，避免路网分割")
                print("   - 考虑添加备用路径")

        print("\n4. 📊 数据质量提升:")
        print("   - 验证路网数据的完整性和准确性")
        print("   - 考虑使用更高质量的路网数据源")
        print("   - 定期检查和更新路网连接")

        # 关闭连接
        if self.conn:
            self.conn.close()

        print(f"\n✅ 分析完成！时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


def main():
    """主函数"""
    analyzer = ConnectivityAnalyzer()
    analyzer.run_full_analysis()


if __name__ == '__main__':
    main()