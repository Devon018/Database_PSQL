#!/usr/bin/env python3
"""
超级激进连通性修复脚本
直接连接所有距离阈值内的节点对，无论是否已连通
"""
import sys
import psycopg2
from pathlib import Path
import logging
import math

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def calculate_haversine_distance(lat1, lon1, lat2, lon2):
    """计算两点间的哈弗辛距离（米）"""
    R = 6371000  # 地球半径（米）

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def super_aggressive_fix(max_distance_meters=300):
    """超级激进的连通性修复"""
    logger.info(f"🔥🔥 超级激进连通性修复 (距离阈值: {max_distance_meters}米)")

    conn = None
    try:
        # 连接数据库
        conn = psycopg2.connect(
            host=config.DB_HOST,
            port=config.DB_PORT,
            dbname=config.DB_NAME,
            user=config.DB_USER,
            password=config.DB_PASSWORD
        )
        conn.autocommit = False
        logger.info(f"✓ 连接数据库成功")

        with conn.cursor() as cursor:
            # 获取初始统计
            cursor.execute("SELECT COUNT(*) FROM nodes")
            initial_nodes = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM edges")
            initial_edges = cursor.fetchone()[0]
            logger.info(f"初始状态: {initial_nodes} 个节点, {initial_edges} 条边")

            # 获取所有节点坐标
            cursor.execute("SELECT id, ST_X(geom) as lon, ST_Y(geom) as lat FROM nodes ORDER BY id")
            nodes = cursor.fetchall()
            logger.info(f"加载了 {len(nodes)} 个节点")

            # 创建节点ID到坐标的映射
            node_coords = {}
            for node_id, lon, lat in nodes:
                node_coords[node_id] = (lat, lon)

            # 批量查找需要连接的节点对
            connections_to_make = []
            processed_count = 0

            logger.info("🔍 扫描所有节点对...")

            for i, (id1, lon1, lat1) in enumerate(nodes):
                if i % 100 == 0:
                    logger.info(f"  进度: {i}/{len(nodes)} ({i/len(nodes)*100:.1f}%)")

                for j in range(i + 1, len(nodes)):
                    id2, lon2, lat2 = nodes[j]

                    # 计算距离
                    distance = calculate_haversine_distance(lat1, lon1, lat2, lon2)

                    if distance <= max_distance_meters:
                        # 检查是否已存在连接
                        cursor.execute("""
                            SELECT COUNT(*) FROM edges
                            WHERE (start_node_id = %s AND end_node_id = %s)
                               OR (start_node_id = %s AND end_node_id = %s)
                        """, (id1, id2, id2, id1))

                        if cursor.fetchone()[0] == 0:
                            connections_to_make.append((id1, id2, distance))

                processed_count += 1

                # 限制连接数量，避免创建过多
                if len(connections_to_make) >= 5000:
                    logger.warning(f"  达到连接数量上限 (5000)，停止扫描")
                    break

            logger.info(f"🔗 找到 {len(connections_to_make)} 对需要连接的节点")

            if connections_to_make:
                # 批量创建连接
                added_count = 0
                for start_id, end_id, distance in connections_to_make[:2000]:  # 最多创建2000个连接
                    try:
                        # 创建连接边的几何
                        cursor.execute("""
                            SELECT ST_MakeLine(
                                (SELECT geom FROM nodes WHERE id = %s),
                                (SELECT geom FROM nodes WHERE id = %s)
                            ) as line_geom
                        """, (start_id, end_id))

                        line_geom = cursor.fetchone()[0]

                        # 添加双向连接边
                        cursor.execute("""
                            INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                            VALUES (%s, %s, %s, %s, %s)
                        """, (start_id, end_id, distance, distance, line_geom))

                        cursor.execute("""
                            INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                            VALUES (%s, %s, %s, %s, ST_Reverse(%s))
                        """, (end_id, start_id, distance, distance, line_geom))

                        added_count += 2

                        if added_count % 100 == 0:
                            logger.info(f"  已创建 {added_count} 条连接边")

                    except Exception as e:
                        logger.warning(f"  创建连接失败 {start_id}-{end_id}: {e}")
                        continue

                conn.commit()
                logger.info(f"✓ 成功创建 {added_count} 条连接边")
            else:
                logger.info("  所有节点对都已连接")

            # 最终统计
            cursor.execute("SELECT COUNT(*) FROM nodes")
            final_nodes = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM edges")
            final_edges = cursor.fetchone()[0]

            logger.info(f"\n📊 最终状态:")
            logger.info(f"  节点数: {final_nodes}")
            logger.info(f"  边数: {final_edges} (+{final_edges - initial_edges})")
            logger.info(f"  连接密度: {final_edges / final_nodes:.2f}")

        logger.info("✅ 超级激进连通性修复完成！")

    except Exception as e:
        logger.error(f"❌ 修复过程中出错: {e}")
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()


def main():
    """主函数"""
    print("超级激进路网连通性修复工具")
    print("策略: 连接所有距离阈值内的节点对")
    print("警告: 此脚本将大量修改数据库，建议先备份数据")

    # 确认操作
    try:
        confirm = input("是否继续？(y/N): ").lower().strip()
        if confirm != 'y':
            print("操作已取消")
            return
    except EOFError:
        # 非交互模式下自动确认
        confirm = 'y'
        print("自动确认: 继续执行")

    super_aggressive_fix(max_distance_meters=300)
    print("\n✅ 超级激进连通性修复完成！")


if __name__ == '__main__':
    main()