"""
边数据访问层（Repository）
负责边相关的数据库操作
"""
from typing import List, Optional
import logging

from src.db_connection import execute_query, execute_non_query

logger = logging.getLogger(__name__)


class EdgeRepository:
    """边数据访问类"""

    @staticmethod
    def get_all_edges(include_blocked: bool = False) -> List[dict]:
        """
        获取所有边

        Args:
            include_blocked: 是否包含被封禁的边

        Returns:
            边列表
        """
        try:
            where_clause = "" if include_blocked else "WHERE is_blocked = FALSE"

            results = execute_query(f"""
                SELECT
                    id,
                    start_node_id,
                    end_node_id,
                    length,
                    weight,
                    name,
                    road_type,
                    oneway,
                    is_blocked
                FROM edges
                {where_clause}
                ORDER BY id;
            """)

            logger.debug(f"获取所有边: {len(results)} 条")
            return results

        except Exception as e:
            logger.error(f"获取所有边失败: {e}")
            return []

    @staticmethod
    def get_edges_by_node(node_id: int, direction: str = 'out') -> List[dict]:
        """
        获取节点的相关边

        Args:
            node_id: 节点 ID
            direction: 方向 ('out': 出边, 'in': 入边, 'both': 双向)

        Returns:
            边列表
        """
        try:
            if direction == 'out':
                where_clause = "WHERE start_node_id = %s AND is_blocked = FALSE"
            elif direction == 'in':
                where_clause = "WHERE end_node_id = %s AND is_blocked = FALSE"
            else:  # both
                where_clause = "WHERE (start_node_id = %s OR end_node_id = %s) AND is_blocked = FALSE"

            params = (node_id, node_id) if direction == 'both' else (node_id,)

            results = execute_query(f"""
                SELECT
                    id,
                    start_node_id,
                    end_node_id,
                    length,
                    weight,
                    name,
                    road_type,
                    oneway
                FROM edges
                {where_clause}
                ORDER BY weight;
            """, params)

            logger.debug(f"获取节点 {node_id} 的 {direction} 边: {len(results)} 条")
            return results

        except Exception as e:
            logger.error(f"获取节点边失败: {e}")
            return []

    @staticmethod
    def get_edge_by_id(edge_id: int) -> Optional[dict]:
        """
        根据 ID 获取边信息

        Args:
            edge_id: 边 ID

        Returns:
            边信息字典
        """
        try:
            result = execute_query("""
                SELECT
                    id,
                    start_node_id,
                    end_node_id,
                    length,
                    weight,
                    name,
                    road_type,
                    oneway,
                    is_blocked,
                    ST_AsGeoJSON(geom) AS geometry
                FROM edges
                WHERE id = %s;
            """, (edge_id,), fetch_one=True)

            return result

        except Exception as e:
            logger.error(f"获取边失败: {e}")
            return None

    @staticmethod
    def block_edge(edge_id: int) -> bool:
        """
        封禁一条边

        Args:
            edge_id: 边 ID

        Returns:
            是否成功
        """
        try:
            rows = execute_non_query("""
                UPDATE edges
                SET is_blocked = TRUE, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
            """, (edge_id,))

            success = rows > 0
            if success:
                logger.info(f"边 {edge_id} 已封禁")
            else:
                logger.warning(f"边 {edge_id} 不存在")

            return success

        except Exception as e:
            logger.error(f"封禁边失败: {e}")
            return False

    @staticmethod
    def unblock_edge(edge_id: int) -> bool:
        """
        解封一条边

        Args:
            edge_id: 边 ID

        Returns:
            是否成功
        """
        try:
            rows = execute_non_query("""
                UPDATE edges
                SET is_blocked = FALSE, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
            """, (edge_id,))

            success = rows > 0
            if success:
                logger.info(f"边 {edge_id} 已解封")
            else:
                logger.warning(f"边 {edge_id} 不存在")

            return success

        except Exception as e:
            logger.error(f"解封边失败: {e}")
            return False

    @staticmethod
    def get_path_geometry(node_ids: List[int]) -> List[dict]:
        """
        获取路径的几何信息（用于可视化）

        Args:
            node_ids: 节点 ID 列表（路径）

        Returns:
            边的几何信息列表
        """
        try:
            edges_geom = []

            # 遍历路径中的每条边
            for i in range(len(node_ids) - 1):
                start_node = node_ids[i]
                end_node = node_ids[i + 1]

                # 查询该边的几何信息
                result = execute_query("""
                    SELECT
                        id,
                        name,
                        ST_AsGeoJSON(geom) AS geometry
                    FROM edges
                    WHERE start_node_id = %s AND end_node_id = %s
                    LIMIT 1;
                """, (start_node, end_node), fetch_one=True)

                if result:
                    edges_geom.append(result)

            logger.debug(f"获取路径几何信息: {len(edges_geom)} 条边")
            return edges_geom

        except Exception as e:
            logger.error(f"获取路径几何信息失败: {e}")
            return []
