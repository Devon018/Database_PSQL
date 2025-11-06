"""
节点数据访问层（Repository）
负责节点相关的数据库操作
"""
from typing import Optional, List, Tuple
import logging

from src.db_connection import execute_query
from src.config import config

logger = logging.getLogger(__name__)


class NodeRepository:
    """节点数据访问类"""

    @staticmethod
    def find_nearest_node(lon: float, lat: float) -> Optional[dict]:
        """
        查找距离指定坐标最近的节点

        Args:
            lon: 经度
            lat: 纬度

        Returns:
            节点信息字典，包含 id 和 distance
        """
        try:
            result = execute_query("""
                SELECT
                    id,
                    ST_Distance(
                        geom::geography,
                        ST_SetSRID(ST_Point(%s, %s), 4326)::geography
                    ) AS distance
                FROM nodes
                ORDER BY geom <-> ST_SetSRID(ST_Point(%s, %s), 4326)
                LIMIT 1;
            """, (lon, lat, lon, lat), fetch_one=True)

            if result:
                logger.debug(f"找到最近节点: ID={result['id']}, 距离={result['distance']:.2f}米")
            else:
                logger.warning(f"未找到最近节点: ({lon}, {lat})")

            return result

        except Exception as e:
            logger.error(f"查找最近节点失败: {e}")
            return None

    @staticmethod
    def find_nodes_within_radius(lon: float, lat: float, radius: float) -> List[dict]:
        """
        查找指定半径内的所有节点

        Args:
            lon: 经度
            lat: 纬度
            radius: 半径（度）

        Returns:
            节点列表
        """
        try:
            results = execute_query("""
                SELECT
                    id,
                    name,
                    ST_X(geom) AS lon,
                    ST_Y(geom) AS lat,
                    ST_Distance(
                        geom::geography,
                        ST_SetSRID(ST_Point(%s, %s), 4326)::geography
                    ) AS distance
                FROM nodes
                WHERE ST_DWithin(
                    geom,
                    ST_SetSRID(ST_Point(%s, %s), 4326),
                    %s
                )
                ORDER BY distance
                LIMIT 100;
            """, (lon, lat, lon, lat, radius))

            logger.debug(f"找到 {len(results)} 个节点（半径 {radius}）")
            return results

        except Exception as e:
            logger.error(f"查找半径内节点失败: {e}")
            return []

    @staticmethod
    def get_node_by_id(node_id: int) -> Optional[dict]:
        """
        根据 ID 获取节点信息

        Args:
            node_id: 节点 ID

        Returns:
            节点信息字典
        """
        try:
            result = execute_query("""
                SELECT
                    id,
                    name,
                    node_type,
                    ST_X(geom) AS lon,
                    ST_Y(geom) AS lat
                FROM nodes
                WHERE id = %s;
            """, (node_id,), fetch_one=True)

            return result

        except Exception as e:
            logger.error(f"获取节点失败: {e}")
            return None

    @staticmethod
    def get_all_nodes() -> List[dict]:
        """
        获取所有节点

        Returns:
            节点列表
        """
        try:
            results = execute_query("""
                SELECT
                    id,
                    name,
                    ST_X(geom) AS lon,
                    ST_Y(geom) AS lat
                FROM nodes
                ORDER BY id;
            """)

            logger.debug(f"获取所有节点: {len(results)} 个")
            return results

        except Exception as e:
            logger.error(f"获取所有节点失败: {e}")
            return []
