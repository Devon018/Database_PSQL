#!/usr/bin/env python3
"""
高级连通性修复脚本
使用更积极策略连接剩余的小连通分量
"""
import sys
import psycopg2
from pathlib import Path
import logging
import heapq
from collections import defaultdict

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config
from src.db_connection import execute_query

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AdvancedConnectivityFixer:
    """高级连通性修复器"""

    def __init__(self):
        self.conn = None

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
            self.conn.autocommit = False
            logger.info(f"✓ 连接数据库成功: {config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}")
        except Exception as e:
            logger.error(f"✗ 数据库连接失败: {e}")
            sys.exit(1)

    def get_all_nodes_with_edges(self):
        """获取所有节点及其连接关系"""
        with self.conn.cursor() as cursor:
            cursor.execute("""
                SELECT n.id, ST_X(n.geom) as lon, ST_Y(n.geom) as lat
                FROM nodes n
                ORDER BY n.id
            """)
            nodes = cursor.fetchall()

            cursor.execute("""
                SELECT start_node_id, end_node_id
                FROM edges
                WHERE is_blocked = FALSE
            """)
            edges = cursor.fetchall()

            return nodes, edges

    def build_adjacency_list(self, nodes, edges):
        """构建邻接表"""
        adjacency = defaultdict(set)
        node_dict = {node[0]: node for node in nodes}

        for start_id, end_id in edges:
            adjacency[start_id].add(end_id)
            adjacency[end_id].add(start_id)

        return adjacency, node_dict

    def find_connected_components(self, adjacency):
        """使用DFS找到所有连通分量"""
        visited = set()
        components = []

        for node_id in adjacency:
            if node_id not in visited:
                component = []
                stack = [node_id]

                while stack:
                    current = stack.pop()
                    if current not in visited:
                        visited.add(current)
                        component.append(current)
                        stack.extend(adjacency[current] - visited)

                components.append(component)

        return components

    def step1_connect_nearby_components(self, max_distance=0.0003):
        """步骤1：连接距离很近的连通分量"""
        logger.info(f"🔧 步骤1: 连接距离很近的连通分量 (最大距离: {max_distance}°)")

        # 获取所有节点和边
        nodes, edges = self.get_all_nodes_with_edges()
        adjacency, node_dict = self.build_adjacency_list(nodes, edges)

        # 找到所有连通分量
        components = self.find_connected_components(adjacency)
        logger.info(f"  发现 {len(components)} 个连通分量")

        # 按大小排序，大分量优先
        components.sort(key=len, reverse=True)

        connections_made = 0

        with self.conn.cursor() as cursor:
            # 为每个小分量找到最近的连接点
            for i, small_comp in enumerate(components):
                if len(small_comp) >= 50:  # 跳过较大的分量
                    continue

                # 计算小分量的中心点
                small_center_lat = sum(node_dict[nid][2] for nid in small_comp) / len(small_comp)
                small_center_lon = sum(node_dict[nid][1] for nid in small_comp) / len(small_comp)

                # 找到最近的大分量
                best_connection = None
                min_distance = float('inf')

                for large_comp in components[:10]:  # 只检查前10个大分量
                    if len(large_comp) <= len(small_comp):  # 确保是大分量
                        continue

                    # 在大分量中找到最近的节点
                    for large_node_id in large_comp[:100]:  # 检查前100个节点
                        large_lat = node_dict[large_node_id][2]
                        large_lon = node_dict[large_node_id][1]

                        # 计算距离
                        lat_diff = abs(small_center_lat - large_lat)
                        lon_diff = abs(small_center_lon - large_lon)
                        distance = (lat_diff ** 2 + lon_diff ** 2) ** 0.5

                        if distance < min_distance:
                            min_distance = distance
                            # 在小分量中找到最接近该大节点的点
                            for small_node_id in small_comp:
                                small_lat = node_dict[small_node_id][2]
                                small_lon = node_dict[small_node_id][1]

                                small_lat_diff = abs(small_lat - large_lat)
                                small_lon_diff = abs(small_lon - large_lon)
                                small_distance = (small_lat_diff ** 2 + small_lon_diff ** 2) ** 0.5

                                if small_distance < min_distance * 1.5:  # 允许一定的误差
                                    best_connection = (small_node_id, large_node_id, small_distance)
                                    min_distance = small_distance

                # 添加连接
                if best_connection and min_distance < max_distance:
                    small_node, large_node, distance = best_connection

                    # 计算实际的地理距离（米）
                    cursor.execute("""
                        SELECT ST_Distance(
                            (SELECT geom FROM nodes WHERE id = %s)::geography,
                            (SELECT geom FROM nodes WHERE id = %s)::geography
                        ) as distance_meters
                    """, (small_node, large_node))

                    actual_distance = cursor.fetchone()[0]

                    # 创建连接边的几何
                    cursor.execute("""
                        SELECT ST_MakeLine(
                            (SELECT geom FROM nodes WHERE id = %s),
                            (SELECT geom FROM nodes WHERE id = %s)
                        ) as line_geom
                    """, (small_node, large_node))

                    line_geom = cursor.fetchone()[0]

                    # 添加双向连接
                    cursor.execute("""
                        INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (small_node, large_node, actual_distance, actual_distance, line_geom))

                    cursor.execute("""
                        INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                        VALUES (%s, %s, %s, %s, ST_Reverse(%s))
                    """, (large_node, small_node, actual_distance, actual_distance, line_geom))

                    connections_made += 2
                    logger.info(f"  连接分量: 节点{small_node} <-> 节点{large_node} (距离: {actual_distance:.2f}m)")

            if connections_made > 0:
                self.conn.commit()
                logger.info(f"✓ 成功添加 {connections_made} 条连接边")
            else:
                logger.info("  未找到合适的连接方案")

    def step2_connect_closest_nodes_aggressive(self, max_connections_per_node=3, max_distance=0.0005):
        """步骤2：激进地连接最近的未连接节点"""
        logger.info(f"🔧 步骤2: 激进连接最近的节点 (每节点最多{max_connections_per_node}个连接)")

        with self.conn.cursor() as cursor:
            # 为每个节点找到最近的未连接节点
            cursor.execute("""
                SELECT n1.id as node1_id, n1.geom as geom1
                FROM nodes n1
                ORDER BY n1.id
            """)

            all_nodes = cursor.fetchall()
            connections_made = 0

            for node1_id, geom1 in all_nodes:
                # 查询当前节点的现有连接数
                cursor.execute("""
                    SELECT COUNT(*) as current_connections
                    FROM edges
                    WHERE start_node_id = %s OR end_node_id = %s
                """, (node1_id, node1_id))

                current_connections = cursor.fetchone()[0]

                if current_connections >= max_connections_per_node * 2:  # 双向连接计数
                    continue

                remaining_slots = max_connections_per_node * 2 - current_connections

                # 找到最近的未连接节点
                cursor.execute("""
                    SELECT n2.id as node2_id,
                           ST_Distance(
                               (SELECT geom FROM nodes WHERE id = %s)::geography,
                               n2.geom::geography
                           ) as distance,
                           ST_MakeLine(
                               (SELECT geom FROM nodes WHERE id = %s),
                               n2.geom
                           ) as line_geom
                    FROM nodes n2
                    WHERE n2.id != %s
                      AND NOT EXISTS (
                          SELECT 1 FROM edges e
                          WHERE (e.start_node_id = %s AND e.end_node_id = n2.id)
                             OR (e.start_node_id = n2.id AND e.end_node_id = %s)
                      )
                      AND ST_DWithin(
                          (SELECT geom FROM nodes WHERE id = %s),
                          n2.geom,
                          %s
                      )
                    ORDER BY distance
                    LIMIT %s
                """, (node1_id, node1_id, node1_id, node1_id, node1_id, node1_id, max_distance, remaining_slots))

                nearest_nodes = cursor.fetchall()

                for node2_id, distance, line_geom in nearest_nodes:
                    # 确保距离大于0
                    if distance > 0:
                        # 添加双向连接
                        cursor.execute("""
                            INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                            VALUES (%s, %s, %s, %s, %s)
                        """, (node1_id, node2_id, distance, distance, line_geom))

                        connections_made += 1

                    # 如果添加了足够的连接，就跳过这个节点的剩余连接
                    if connections_made >= 1000:  # 防止一次添加太多
                        break

            if connections_made > 0:
                self.conn.commit()
                logger.info(f"✓ 成功添加 {connections_made} 条激进连接边")
            else:
                logger.info("  未找到需要连接的节点")

    def step3_create_super_connections(self):
        """步骤3：创建超级连接，连接重要的连通分量"""
        logger.info("🔧 步骤3: 创建超级连接...")

        # 重新分析连通分量
        nodes, edges = self.get_all_nodes_with_edges()
        adjacency, node_dict = self.build_adjacency_list(nodes, edges)
        components = self.find_connected_components(adjacency)

        # 找到最大的几个分量
        large_components = sorted([c for c in components if len(c) > 20], key=len, reverse=True)

        if len(large_components) < 2:
            logger.info("  没有足够的大分量需要超级连接")
            return

        with self.conn.cursor() as cursor:
            # 在大分量之间创建最短距离连接
            super_connections = []

            for i in range(len(large_components)):
                for j in range(i + 1, len(large_components)):
                    comp1 = large_components[i]
                    comp2 = large_components[j]

                    # 找到这两个分量之间的最短距离
                    min_distance = float('inf')
                    best_pair = None

                    for node1_id in comp1[:50]:  # 检查前50个节点
                        for node2_id in comp2[:50]:
                            cursor.execute("""
                                SELECT ST_Distance(
                                    (SELECT geom FROM nodes WHERE id = %s)::geography,
                                    (SELECT geom FROM nodes WHERE id = %s)::geography
                                ) as distance
                            """, (node1_id, node2_id))

                            distance = cursor.fetchone()[0]

                            if distance < min_distance and distance < 100:  # 最大100米
                                min_distance = distance
                                best_pair = (node1_id, node2_id, distance)

                    if best_pair:
                        super_connections.append(best_pair)

            # 添加超级连接
            added_count = 0
            for node1_id, node2_id, distance in super_connections[:10]:  # 最多添加10个超级连接
                cursor.execute("""
                    SELECT ST_MakeLine(
                        (SELECT geom FROM nodes WHERE id = %s),
                        (SELECT geom FROM nodes WHERE id = %s)
                    ) as line_geom
                """, (node1_id, node2_id))

                line_geom = cursor.fetchone()[0]

                cursor.execute("""
                    INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                    VALUES (%s, %s, %s, %s, %s)
                """, (node1_id, node2_id, distance, distance, line_geom))

                cursor.execute("""
                    INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                    VALUES (%s, %s, %s, %s, ST_Reverse(%s))
                """, (node2_id, node1_id, distance, distance, line_geom))

                added_count += 2
                logger.info(f"  超级连接: 节点{node1_id} <-> 节点{node2_id} (距离: {distance:.2f}m)")

            if added_count > 0:
                self.conn.commit()
                logger.info(f"✓ 成功添加 {added_count} 条超级连接边")

    def step4_final_cleanup(self):
        """步骤4：最终清理和优化"""
        logger.info("🔧 步骤4: 最终清理和优化...")

        with self.conn.cursor() as cursor:
            # 确保所有边都是双向的
            cursor.execute("""
                INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                SELECT end_node_id, start_node_id, length, weight, ST_Reverse(geom)
                FROM edges e1
                WHERE NOT EXISTS (
                    SELECT 1 FROM edges e2
                    WHERE e2.start_node_id = e1.end_node_id
                      AND e2.end_node_id = e1.start_node_id
                )
                AND e1.start_node_id != e1.end_node_id
            """)

            added_count = cursor.rowcount

            # 删除可能的孤立边
            cursor.execute("""
                DELETE FROM edges
                WHERE start_node_id NOT IN (SELECT id FROM nodes)
                   OR end_node_id NOT IN (SELECT id FROM nodes)
            """)

            removed_count = cursor.rowcount

            # 更新统计信息
            cursor.execute("ANALYZE nodes")
            cursor.execute("ANALYZE edges")

            self.conn.commit()

            logger.info(f"  添加了 {added_count} 条反向边")
            logger.info(f"  删除了 {removed_count} 条孤立边")
            logger.info("✓ 数据库优化完成")

    def run_advanced_fix(self):
        """运行高级修复流程"""
        logger.info("🚀 开始高级连通性修复")
        logger.info("=" * 60)

        try:
            # 记录初始状态
            with self.conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM nodes")
                initial_nodes = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM edges")
                initial_edges = cursor.fetchone()[0]

            logger.info(f"初始状态: {initial_nodes} 个节点, {initial_edges} 条边")

            # 执行高级修复步骤（跳过已完成的步骤1）
            # self.step1_connect_nearby_components()  # 已完成
            self.step2_connect_closest_nodes_aggressive()
            self.step3_create_super_connections()
            self.step4_final_cleanup()

            # 记录最终状态
            with self.conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM nodes")
                final_nodes = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM edges")
                final_edges = cursor.fetchone()[0]

            logger.info(f"最终状态: {final_nodes} 个节点, {final_edges} 条边")
            logger.info(f"边数变化: +{final_edges - initial_edges}")

            logger.info("✅ 高级连通性修复完成！")

        except Exception as e:
            logger.error(f"❌ 修复过程中出错: {e}")
            self.conn.rollback()
            raise

        finally:
            if self.conn:
                self.conn.close()


def main():
    """主函数"""
    print("高级路网连通性修复工具")
    print("警告: 此脚本将大量修改数据库，建议先备份数据")

    # 确认操作
    confirm = input("是否继续？(y/N): ").lower().strip()
    if confirm != 'y':
        print("操作已取消")
        return

    fixer = AdvancedConnectivityFixer()
    fixer.connect()
    fixer.run_advanced_fix()


if __name__ == '__main__':
    main()