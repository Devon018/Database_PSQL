#!/usr/bin/env python3
"""
终极连通性修复脚本
强制连接所有距离阈值内的未连通点到已连通网络
策略：对于每个未连通点，找到最近的已连通点，如果距离小于阈值，则强制连接
"""
import sys
import psycopg2
from pathlib import Path
import logging
import math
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


class UltimateConnectivityFixer:
    """终极连通性修复器"""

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

    def calculate_haversine_distance(self, lat1, lon1, lat2, lon2):
        """计算两点间的哈弗辛距离（米）"""
        R = 6371000  # 地球半径（米）

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)

        a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        return R * c

    def get_current_connectivity(self):
        """获取当前的连通状态"""
        logger.info("🔍 分析当前连通状态...")

        with self.conn.cursor() as cursor:
            # 构建图结构
            cursor.execute("SELECT id, ST_X(geom) as lon, ST_Y(geom) as lat FROM nodes ORDER BY id")
            nodes = cursor.fetchall()

        adjacency = defaultdict(set)
        node_coords = {}

        for node_id, lon, lat in nodes:
            node_coords[node_id] = (lat, lon)

        with self.conn.cursor() as cursor:
            cursor.execute("""
                SELECT start_node_id, end_node_id
                FROM edges
                WHERE is_blocked = FALSE
            """)
            edges = cursor.fetchall()

        for start_id, end_id in edges:
            if start_id in node_coords and end_id in node_coords:
                adjacency[start_id].add(end_id)
                adjacency[end_id].add(start_id)

        # 找到所有连通分量
        visited = set()
        components = []

        for node_id in node_coords:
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

        logger.info(f"  发现 {len(components)} 个连通分量")
        return components, node_coords

    def find_nearest_connected_nodes(self, unconnected_nodes, connected_nodes, max_distance_meters=200):
        """为每个未连通点找到最近的已连通点"""
        logger.info(f"🔗 寻找最近的已连通点 (最大距离: {max_distance_meters}米)")

        with self.conn.cursor() as cursor:
            connections = []

            for unconnected_id in unconnected_nodes:
                unconnected_lat, unconnected_lon = node_coords[unconnected_id]

                best_connection = None
                min_distance = float('inf')

                # 扫查所有已连通的点
                for connected_id in connected_nodes:
                    connected_lat, connected_lon = node_coords[connected_id]

                    # 计算地理距离
                    distance = self.calculate_haversine_distance(
                        unconnected_lat, unconnected_lon,
                        connected_lat, connected_lon
                    )

                    if distance < min_distance and distance <= max_distance_meters:
                        min_distance = distance
                        best_connection = (unconnected_id, connected_id, distance)

                if best_connection:
                    connections.append(best_connection)
                    logger.debug(f"  节点{best_connection[0]} -> 节点{best_connection[1]}: {best_connection[2]:.2f}m")

            return connections

    def create_connections(self, connections):
        """创建连接边"""
        logger.info(f"🔧 创建 {len(connections)} 条连接边...")

        with self.conn.cursor() as cursor:
            created_count = 0

            for unconnected_id, connected_id, distance in connections:
                # 检查是否已存在连接
                cursor.execute("""
                    SELECT COUNT(*) FROM edges
                    WHERE (start_node_id = %s AND end_node_id = %s)
                       OR (start_node_id = %s AND end_node_id = %s)
                """, (unconnected_id, connected_id, connected_id, unconnected_id))

                if cursor.fetchone()[0] == 0:
                    # 创建连接边的几何
                    cursor.execute("""
                        SELECT ST_MakeLine(
                            (SELECT geom FROM nodes WHERE id = %s),
                            (SELECT geom FROM nodes WHERE id = %s)
                        ) as line_geom
                    """, (unconnected_id, connected_id))

                    line_geom = cursor.fetchone()[0]

                    # 添加双向连接边
                    cursor.execute("""
                        INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (unconnected_id, connected_id, distance, distance, line_geom))

                    cursor.execute("""
                        INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                        VALUES (%s, %s, %s, %s, ST_Reverse(%s))
                    """, (connected_id, unconnected_id, distance, distance, line_geom))

                    created_count += 2
                    logger.debug(f"  连接: 节点{unconnected_id} <-> 节点{connected_id} ({distance:.2f}m)")

            if created_count > 0:
                self.conn.commit()
                logger.info(f"✓ 成功创建 {created_count} 条连接边")
                return created_count
            else:
                logger.info("  所有连接已存在，无需创建")
                return 0

    def ultimate_fix_connectivity(self, max_distance_meters=200, max_iterations=10):
        """执行终极连通性修复"""
        logger.info("🚀 开始终极连通性修复")
        logger.info("=" * 60)
        logger.info(f"策略: 距离阈值 {max_distance_meters}米，最多 {max_iterations} 次迭代")

        total_connections_created = 0
        iteration = 0

        try:
            with self.conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM nodes")
                initial_nodes = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM edges")
                initial_edges = cursor.fetchone()[0]

            logger.info(f"初始状态: {initial_nodes} 个节点, {initial_edges} 条边")

            while iteration < max_iterations:
                logger.info(f"\n--- 第 {iteration + 1} 次迭代 ---")

                # 获取当前连通状态
                components, node_coords = self.get_current_connectivity()

                # 识别未连通的节点
                all_connected_nodes = set()
                for component in components:
                    all_connected_nodes.update(component)

                all_nodes = set(node_coords.keys())
                unconnected_nodes = all_nodes - all_connected_nodes

                logger.info(f"  已连通节点: {len(all_connected_nodes)}")
                logger.info(f"  未连通节点: {len(unconnected_nodes)}")

                if not unconnected_nodes:
                    logger.info("✅ 所有节点都已连通！")
                    break

                # 找到最近的连接
                connections = self.find_nearest_connected_nodes(
                    list(unconnected_nodes),
                    list(all_connected_nodes),
                    max_distance_meters
                )

                if not connections:
                    logger.info(f"  没有找到距离在 {max_distance_meters} 米内的连接点")
                    break

                # 创建连接
                connections_created = self.create_connections(connections)
                total_connections_created += connections_created

                iteration += 1

                if connections_created == 0:
                    logger.info("  本轮没有创建新连接，停止迭代")
                    break

            # 记录最终状态
            with self.conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM nodes")
                final_nodes = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM edges")
                final_edges = cursor.fetchone()[0]

            logger.info(f"\n📊 最终状态:")
            logger.info(f"  节点数: {final_nodes}")
            logger.info(f"  边数: {final_edges}")
            logger.info(f"  新增连接: {total_connections_created}")
            logger.info(f"  迭代次数: {iteration + 1}")

  
        except Exception as e:
            logger.error(f"❌ 修复过程中出错: {e}")
            self.conn.rollback()
            raise

        finally:
            if self.conn:
                self.conn.close()

        logger.info("✅ 终极连通性修复完成！")

    def aggressive_connectivity_fix(self, max_distance_meters=500):
        """激进的连通性修复 - 扩大连接阈值"""
        logger.info(f"🚀 激进连通性修复 (距离阈值: {max_distance_meters}米)")

        try:
            # 首先执行标准修复
            self.ultimate_fix_connectivity(max_distance_meters=max_distance_meters)

            # 检查是否还有未连通分量
            components, _ = self.get_current_connectivity()

            if len(components) > 1:
                logger.info(f"\n🔧 激进模式：还有 {len(components)} 个连通分量，扩大搜索范围...")

                # 为剩余的未连通分量之间创建连接
                max_distance = max_distance_meters * 2  # 扩大距离阈值
                logger.info(f"  新距离阈值: {max_distance}米")

                all_components = sorted(components, key=len, reverse=True)
                connections_made = 0

                with self.conn.cursor() as cursor:
                    # 连接前几个最大分量
                    for i in range(len(all_components)):
                        for j in range(i + 1, len(all_components)):
                            comp1 = all_components[i]
                            comp2 = all_components[j]

                            # 找到两个分量间的最短距离
                            best_distance = float('inf')
                            best_pair = None

                            for node1_id in comp1[:100]:  # 检查前100个节点以提高效率
                                for node2_id in comp2[:100]:
                                    cursor.execute("""
                                        SELECT ST_Distance(
                                            (SELECT geom FROM nodes WHERE id = %s)::geography,
                                            (SELECT geom FROM nodes WHERE id = %s)::geography
                                        ) as distance
                                    """, (node1_id, node2_id))

                                    distance = cursor.fetchone()[0]

                                    if distance < best_distance and distance <= max_distance:
                                        best_distance = distance
                                        best_pair = (node1_id, node2_id, distance)

                            if best_pair:
                                node1_id, node2_id, distance = best_pair

                                # 创建超级连接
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

                                connections_made += 2
                                logger.info(f"  超级连接: 节点{node1_id} <-> 节点{node2_id} ({distance:.2f}m)")

                                # 限制连接数量，避免创建过多
                                if connections_made >= 50:
                                    break

                            if connections_made >= 50:
                                break

                        if connections_made >= 50:
                            break

                if connections_made > 0:
                    self.conn.commit()
                    logger.info(f"✓ 添加了 {connections_made} 条超级连接")

                # 最终检查
                final_components, _ = self.get_current_connectivity()
                logger.info(f"🎯 最终连通分量数: {len(final_components)}")

        except Exception as e:
            logger.error(f"❌ 激进修复出错: {e}")
            self.conn.rollback()

        finally:
            if self.conn:
                self.conn.close()

    def run_ultimate_fix(self):
        """运行终极修复流程"""
        print("终极路网连通性修复工具")
        print("策略: 强制连接所有距离阈值内的未连通点到已连通网络")
        print("警告: 此脚本将大量修改数据库，建议先备份数据")

        # 确认操作
        confirm = input("是否继续？(y/N): ").lower().strip()
        if confirm != 'y':
            print("操作已取消")
            return

        self.connect()

        # 先执行标准修复
        self.ultimate_fix_connectivity(max_distance_meters=200)

        # 重新分析最终连通性
        final_components, _ = self.get_current_connectivity()
        logger.info(f"最终连通分量数: {len(final_components)}")

        # 如果还有未连通分量，执行激进修复
        if len(final_components) > 1:
            logger.info("🔥 启动激进模式连接剩余连通分量...")
            # 重新连接数据库进行激进修复
            self.connect()
            self.aggressive_connectivity_fix(max_distance_meters=500)

        print("\n✅ 终极连通性修复完成！")


def main():
    """主函数"""
    fixer = UltimateConnectivityFixer()
    fixer.run_ultimate_fix()


if __name__ == '__main__':
    main()