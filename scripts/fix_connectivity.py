#!/usr/bin/env python3
"""
路网连通性修复脚本
修复路网数据中的连通性问题，包括：
1. 合并重复/非常近的节点
2. 连接距离很近但未连接的节点
3. 修复拓扑结构
"""
import sys
import psycopg2
from pathlib import Path
import logging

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


class ConnectivityFixer:
    """连通性修复器"""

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

    def get_statistics(self):
        """获取当前统计信息"""
        stats = execute_query("""
            SELECT
                (SELECT COUNT(*) FROM nodes) as node_count,
                (SELECT COUNT(*) FROM edges) as edge_count,
                (SELECT COUNT(DISTINCT start_node_id) FROM edges) as nodes_with_edges
        """, fetch_one=True)

        return stats

    def step1_remove_duplicate_nodes(self):
        """步骤1：移除重复节点（距离为0的节点）"""
        logger.info("🔧 步骤1: 移除重复节点...")

        with self.conn.cursor() as cursor:
            # 找到重复节点组
            cursor.execute("""
                SELECT n1.id as id1, n2.id as id2, n1.geom
                FROM nodes n1, nodes n2
                WHERE n1.id < n2.id
                  AND ST_Distance(n1.geom, n2.geom) < 0.000001  -- 约0.1米
                ORDER BY n1.id, n2.id
            """)

            duplicates = cursor.fetchall()
            logger.info(f"  发现 {len(duplicates)} 对重复节点")

            if duplicates:
                # 为每组重复节点，保留ID较小的，删除较大的
                for id1, id2, geom in duplicates:
                    # 更新所有指向id2的边，改为指向id1
                    cursor.execute("""
                        UPDATE edges SET start_node_id = %s WHERE start_node_id = %s
                    """, (id1, id2))
                    cursor.execute("""
                        UPDATE edges SET end_node_id = %s WHERE end_node_id = %s
                    """, (id1, id2))

                    # 删除重复节点
                    cursor.execute("DELETE FROM nodes WHERE id = %s", (id2,))
                    logger.debug(f"  合并节点 {id2} -> {id1}")

                self.conn.commit()
                logger.info(f"✓ 成功合并 {len(duplicates)} 对重复节点")
            else:
                logger.info("  未发现重复节点")

    def step2_connect_nearby_nodes(self, max_distance=0.0001):
        """步骤2：连接距离很近但未连接的节点"""
        logger.info(f"🔧 步骤2: 连接距离很近的节点 (最大距离: {max_distance}°)")

        with self.conn.cursor() as cursor:
            # 找到需要连接的节点对
            cursor.execute("""
                SELECT
                    n1.id as node1_id,
                    n2.id as node2_id,
                    ST_Distance(n1.geom::geography, n2.geom::geography) as distance,
                    ST_MakeLine(n1.geom, n2.geom) as line_geom
                FROM nodes n1, nodes n2
                WHERE n1.id < n2.id
                  AND ST_DWithin(n1.geom, n2.geom, %s)
                  AND NOT EXISTS (
                    SELECT 1 FROM edges e
                    WHERE (e.start_node_id = n1.id AND e.end_node_id = n2.id)
                       OR (e.start_node_id = n2.id AND e.end_node_id = n1.id)
                  )
                  AND n1.id != n2.id
                ORDER BY distance
            """, (max_distance,))

            nearby_pairs = cursor.fetchall()
            logger.info(f"  发现 {len(nearby_pairs)} 对需要连接的近距离节点")

            if nearby_pairs:
                added_edges = 0
                for node1_id, node2_id, distance, line_geom in nearby_pairs:
                    # 计算边的长度（米）
                    length_meters = distance * 111320  # 粗略转换：1度约111.32km

                    # 添加双向边（因为是无向图）
                    cursor.execute("""
                        INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (node1_id, node2_id, length_meters, length_meters, line_geom))

                    added_edges += 1
                    logger.debug(f"  添加边: {node1_id} <-> {node2_id} (距离: {length_meters:.2f}m)")

                self.conn.commit()
                logger.info(f"✓ 成功添加 {added_edges} 条连接边")
            else:
                logger.info("  未发现需要连接的近距离节点")

    def step3_connect_small_components(self, max_component_size=10):
        """步骤3：连接小连通分量到最近的较大分量"""
        logger.info(f"🔧 步骤3: 连接小分量 (大小 ≤ {max_component_size}) 到大分量")

        # 首先识别所有连通分量
        components = self._find_connected_components()

        # 分离小分量和大分量
        small_components = [c for c in components if len(c) <= max_component_size]
        large_components = [c for c in components if len(c) > max_component_size]

        logger.info(f"  小分量数量: {len(small_components)}")
        logger.info(f"  大分量数量: {len(large_components)}")

        if not small_components:
            logger.info("  没有小分量需要连接")
            return

        if not large_components:
            logger.warning("  ⚠️  没有大分量，无法连接小分量")
            return

        with self.conn.cursor() as cursor:
            connections_made = 0

            for small_comp in small_components:
                # 为小分量中的每个节点找到最近的大分量节点
                best_connection = None
                min_distance = float('inf')

                for small_node_id in small_comp:
                    # 获取小节点的坐标
                    cursor.execute("SELECT geom FROM nodes WHERE id = %s", (small_node_id,))
                    small_geom = cursor.fetchone()[0]

                    # 找到最近的大分量节点
                    for large_comp in large_components:
                        for large_node_id in list(large_comp)[:50]:  # 只检查大分量中的前50个节点
                            cursor.execute("""
                                SELECT ST_Distance(
                                    (SELECT geom FROM nodes WHERE id = %s)::geography,
                                    (SELECT geom FROM nodes WHERE id = %s)::geography
                                ) as distance
                            """, (small_node_id, large_node_id))

                            distance = cursor.fetchone()[0]

                            if distance < min_distance:
                                min_distance = distance
                                best_connection = (small_node_id, large_node_id, distance)

                # 添加最佳连接
                if best_connection and min_distance < 0.001:  # 最大100米
                    small_node, large_node, distance = best_connection

                    # 计算边几何
                    cursor.execute("""
                        SELECT ST_MakeLine(
                            (SELECT geom FROM nodes WHERE id = %s),
                            (SELECT geom FROM nodes WHERE id = %s)
                        ) as line_geom
                    """, (small_node, large_node))
                    line_geom = cursor.fetchone()[0]

                    # 添加连接边
                    cursor.execute("""
                        INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (small_node, large_node, distance, distance, line_geom))

                    connections_made += 1
                    logger.info(f"  连接小分量: 节点{small_node} -> 节点{large_node} (距离: {distance:.2f}m)")

            if connections_made > 0:
                self.conn.commit()
                logger.info(f"✓ 成功连接 {connections_made} 个小分量")
            else:
                logger.info("  未找到合适的连接方案")

    def step4_remove_orphaned_edges(self):
        """步骤4：移除指向不存在节点的边"""
        logger.info("🔧 步骤4: 清理孤立边...")

        with self.conn.cursor() as cursor:
            # 删除指向不存在节点的边
            cursor.execute("""
                DELETE FROM edges
                WHERE start_node_id NOT IN (SELECT id FROM nodes)
                   OR end_node_id NOT IN (SELECT id FROM nodes)
            """)

            removed_count = cursor.rowcount
            if removed_count > 0:
                self.conn.commit()
                logger.info(f"✓ 删除了 {removed_count} 条孤立边")
            else:
                logger.info("  没有发现孤立边")

    def step5_create_missing_reverse_edges(self):
        """步骤5：创建缺失的反向边（确保无向图）"""
        logger.info("🔧 步骤5: 创建缺失的反向边...")

        with self.conn.cursor() as cursor:
            # 找到只有单向的边
            cursor.execute("""
                SELECT e1.start_node_id, e1.end_node_id, e1.length, e1.geom
                FROM edges e1
                WHERE NOT EXISTS (
                    SELECT 1 FROM edges e2
                    WHERE e2.start_node_id = e1.end_node_id
                      AND e2.end_node_id = e1.start_node_id
                )
                AND e1.start_node_id != e1.end_node_id
            """)

            single_direction_edges = cursor.fetchall()
            logger.info(f"  发现 {len(single_direction_edges)} 条单向边")

            if single_direction_edges:
                added_count = 0
                for start_id, end_id, length, geom in single_direction_edges:
                    # 添加反向边
                    cursor.execute("""
                        INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                        VALUES (%s, %s, %s, %s, ST_Reverse(%s))
                    """, (end_id, start_id, length, length, geom))
                    added_count += 1

                self.conn.commit()
                logger.info(f"✓ 添加了 {added_count} 条反向边")
            else:
                logger.info("  所有边都是双向的")

    def _find_connected_components(self):
        """查找所有连通分量"""
        try:
            import networkx as nx

            # 构建图
            G = nx.Graph()

            # 加载节点
            nodes = execute_query("SELECT id FROM nodes")
            for node in nodes:
                G.add_node(node['id'])

            # 加载边
            edges = execute_query("SELECT start_node_id, end_node_id FROM edges WHERE is_blocked = FALSE")
            for edge in edges:
                G.add_edge(edge['start_node_id'], edge['end_node_id'])

            # 获取连通分量
            components = list(nx.connected_components(G))
            logger.info(f"  识别出 {len(components)} 个连通分量")

            return components

        except ImportError:
            logger.warning("  NetworkX 未安装，跳过连通分量分析")
            return []

    def step6_update_statistics(self):
        """步骤6：更新统计信息"""
        logger.info("🔧 步骤6: 更新统计信息...")

        # 更新几何统计信息
        with self.conn.cursor() as cursor:
            cursor.execute("ANALYZE nodes")
            cursor.execute("ANALYZE edges")
            self.conn.commit()

        logger.info("✓ 数据库统计信息已更新")

    def run_full_fix(self):
        """运行完整的修复流程"""
        logger.info("🚀 开始路网连通性修复")
        logger.info("=" * 60)

        # 记录初始状态
        initial_stats = self.get_statistics()
        logger.info(f"初始状态: {initial_stats['node_count']} 个节点, {initial_stats['edge_count']} 条边")

        try:
            # 执行修复步骤
            # self.step1_remove_duplicate_nodes()  # 已完成
            # self.step2_connect_nearby_nodes()     # 已完成
            self.step3_connect_small_components()
            self.step4_remove_orphaned_edges()
            self.step5_create_missing_reverse_edges()
            self.step6_update_statistics()

            # 记录最终状态
            final_stats = self.get_statistics()
            logger.info(f"最终状态: {final_stats['node_count']} 个节点, {final_stats['edge_count']} 条边")

            # 显示变化
            node_change = final_stats['node_count'] - initial_stats['node_count']
            edge_change = final_stats['edge_count'] - initial_stats['edge_count']

            logger.info("📊 修复结果:")
            logger.info(f"  节点变化: {node_change:+d}")
            logger.info(f"  边变化: {edge_change:+d}")

            logger.info("✅ 连通性修复完成！")

        except Exception as e:
            logger.error(f"❌ 修复过程中出错: {e}")
            self.conn.rollback()
            raise

        finally:
            if self.conn:
                self.conn.close()


def main():
    """主函数"""
    print("路网连通性修复工具")
    print("警告: 此脚本将修改数据库，建议先备份数据")

    # 确认操作
    confirm = input("是否继续？(y/N): ").lower().strip()
    if confirm != 'y':
        print("操作已取消")
        return

    fixer = ConnectivityFixer()
    fixer.connect()
    fixer.run_full_fix()


if __name__ == '__main__':
    main()