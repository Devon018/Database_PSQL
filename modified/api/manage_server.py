#!/usr/bin/env python3
"""
路网连通性管理API服务器
提供节点和路径的删减管理功能
"""
import sys
import os
from pathlib import Path
import json
import logging
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor

from src.config import config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)  # 启用跨域支持

class NetworkManager:
    """路网管理器"""

    def __init__(self):
        self.conn = None
        self.connect()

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
            logger.info("✓ 数据库连接成功")
        except Exception as e:
            logger.error(f"✗ 数据库连接失败: {e}")
            raise

    def get_connection(self):
        """获取数据库连接"""
        if not self.conn or self.conn.closed:
            self.connect()
        return self.conn

    def get_all_nodes(self):
        """获取所有节点"""
        try:
            with self.get_connection().cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT id,
                           COALESCE(name, '') as name,
                           ST_X(geom) as lon,
                           ST_Y(geom) as lat,
                           node_type
                    FROM nodes
                    ORDER BY id
                """)
                nodes = [dict(row) for row in cursor.fetchall()]
                return {"success": True, "data": nodes}
        except Exception as e:
            logger.error(f"获取节点失败: {e}")
            return {"success": False, "message": str(e)}

    def get_all_edges(self):
        """获取所有边"""
        try:
            with self.get_connection().cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT id,
                           start_node_id,
                           end_node_id,
                           length,
                           weight,
                           is_blocked,
                           created_at
                    FROM edges
                    ORDER BY id
                """)
                edges = [dict(row) for row in cursor.fetchall()]
                return {"success": True, "data": edges}
        except Exception as e:
            logger.error(f"获取边失败: {e}")
            return {"success": False, "message": str(e)}

    def delete_nodes_and_edges(self, node_ids, edge_ids):
        """删除节点和边"""
        try:
            conn = self.get_connection()
            with conn.cursor() as cursor:
                deleted_nodes = 0
                deleted_edges = 0

                # 先删除相关的边（避免外键约束错误）
                if node_ids:
                    # 删除与这些节点相关的所有边
                    cursor.execute("""
                        DELETE FROM edges
                        WHERE start_node_id = ANY(%s)
                           OR end_node_id = ANY(%s)
                    """, (node_ids, node_ids))
                    deleted_edges = cursor.rowcount
                    logger.info(f"删除了 {deleted_edges} 条相关边")

                    # 删除节点
                    cursor.execute("""
                        DELETE FROM nodes
                        WHERE id = ANY(%s)
                    """, (node_ids,))
                    deleted_nodes = cursor.rowcount
                    logger.info(f"删除了 {deleted_nodes} 个节点")

                # 删除指定的边
                if edge_ids:
                    cursor.execute("""
                        DELETE FROM edges
                        WHERE id = ANY(%s)
                    """, (edge_ids,))
                    deleted_edges += cursor.rowcount
                    logger.info(f"删除了 {cursor.rowcount} 条指定边")

                # 更新统计信息
                cursor.execute("ANALYZE nodes")
                cursor.execute("ANALYZE edges")

                conn.commit()

                return {
                    "success": True,
                    "message": f"成功删除 {deleted_nodes} 个节点和 {deleted_edges} 条边",
                    "deleted_nodes": deleted_nodes,
                    "deleted_edges": deleted_edges
                }

        except Exception as e:
            conn.rollback()
            logger.error(f"删除操作失败: {e}")
            return {"success": False, "message": str(e)}

    def get_statistics(self):
        """获取统计信息"""
        try:
            with self.get_connection().cursor() as cursor:
                # 基本统计
                cursor.execute("SELECT COUNT(*) FROM nodes")
                node_count = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM edges")
                edge_count = cursor.fetchone()[0]

                # 连通分量分析（简化版）
                try:
                    cursor.execute("""
                        WITH RECURSIVE components AS (
                            SELECT id, ARRAY[id] as component, 1 as level
                            FROM nodes n1
                            WHERE NOT EXISTS (
                                SELECT 1 FROM edges e
                                WHERE e.end_node_id = n1.id
                            )

                            UNION ALL

                            SELECT e.start_node_id,
                                   c.component || e.start_node_id,
                                   c.level + 1
                            FROM edges e
                            JOIN components c ON e.end_node_id = c.id
                            WHERE e.start_node_id != ALL(c.component)
                        )
                        SELECT COUNT(DISTINCT component) as component_count
                        FROM components
                    """)

                    result = cursor.fetchone()
                    components = result[0] if result else 1
                except:
                    # 如果查询失败，使用默认值
                    components = 1

                # 最大连通分量
                try:
                    cursor.execute("""
                        SELECT component_size
                        FROM (
                            SELECT component, COUNT(*) as component_size
                            FROM (
                                -- 简化的连通分量查询
                                SELECT n1.id as component
                                FROM nodes n1
                                LIMIT 1
                            ) as components
                            GROUP BY component
                            ORDER BY component_size DESC
                            LIMIT 1
                        ) as largest
                    """)

                    result = cursor.fetchone()
                    largest_component = result[0] if result else node_count
                except:
                    largest_component = node_count

                # 网络密度
                if node_count > 1:
                    max_edges = node_count * (node_count - 1) / 2
                    density = edge_count / max_edges if max_edges > 0 else 0
                else:
                    density = 0

                # 平均度数
                avg_degree = (2 * edge_count / node_count) if node_count > 0 else 0

                return {
                    "success": True,
                    "data": {
                        "nodes": node_count,
                        "edges": edge_count,
                        "components": components,
                        "largest_component": largest_component,
                        "density": density,
                        "avg_degree": avg_degree
                    }
                }

        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {"success": False, "message": str(e)}

    def search_nodes(self, query):
        """搜索节点"""
        try:
            with self.get_connection().cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT id,
                           COALESCE(name, '') as name,
                           ST_X(geom) as lon,
                           ST_Y(geom) as lat
                    FROM nodes
                    WHERE name ILIKE %s
                       OR id::text ILIKE %s
                    ORDER BY id
                    LIMIT 50
                """, (f'%{query}%', f'%{query}%'))

                nodes = [dict(row) for row in cursor.fetchall()]
                return {"success": True, "data": nodes}
        except Exception as e:
            logger.error(f"搜索节点失败: {e}")
            return {"success": False, "message": str(e)}

    def search_edges(self, query):
        """搜索边"""
        try:
            with self.get_connection().cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("""
                    SELECT e.id,
                           e.start_node_id,
                           e.end_node_id,
                           e.length,
                           n1.name as start_name,
                           n2.name as end_name
                    FROM edges e
                    LEFT JOIN nodes n1 ON e.start_node_id = n1.id
                    LEFT JOIN nodes n2 ON e.end_node_id = n2.id
                    WHERE e.id::text ILIKE %s
                       OR n1.name ILIKE %s
                       OR n2.name ILIKE %s
                    ORDER BY e.id
                    LIMIT 50
                """, (f'%{query}%', f'%{query}%', f'%{query}%'))

                edges = [dict(row) for row in cursor.fetchall()]
                return {"success": True, "data": edges}
        except Exception as e:
            logger.error(f"搜索边失败: {e}")
            return {"success": False, "message": str(e)}

    def get_connectivity_analysis(self):
        """获取连通性分析"""
        try:
            # 这里可以添加更复杂的连通性分析
            stats = self.get_statistics()
            if stats["success"]:
                return {
                    "success": True,
                    "data": {
                        "timestamp": datetime.now().isoformat(),
                        "analysis": "基础连通性统计",
                        "statistics": stats["data"]
                    }
                }
            else:
                return stats
        except Exception as e:
            logger.error(f"连通性分析失败: {e}")
            return {"success": False, "message": str(e)}

# 创建管理器实例
manager = NetworkManager()

# API路由
@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "network-manager-api",
        "version": "1.0.0"
    })

@app.route('/api/nodes', methods=['GET'])
def get_nodes():
    """获取所有节点"""
    return jsonify(manager.get_all_nodes())

@app.route('/api/edges', methods=['GET'])
def get_edges():
    """获取所有边"""
    return jsonify(manager.get_all_edges())

@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    """获取统计信息"""
    return jsonify(manager.get_statistics())

@app.route('/api/delete', methods=['POST'])
def delete_items():
    """删除节点和边"""
    data = request.get_json()

    if not data:
        return jsonify({"success": False, "message": "请求数据为空"})

    node_ids = data.get('nodes', [])
    edge_ids = data.get('edges', [])

    if not node_ids and not edge_ids:
        return jsonify({"success": False, "message": "没有指定要删除的项目"})

    result = manager.delete_nodes_and_edges(node_ids, edge_ids)
    return jsonify(result)

@app.route('/api/nodes/search', methods=['GET'])
def search_nodes():
    """搜索节点"""
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify({"success": False, "message": "搜索关键词不能为空"})

    return jsonify(manager.search_nodes(query))

@app.route('/api/edges/search', methods=['GET'])
def search_edges():
    """搜索边"""
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify({"success": False, "message": "搜索关键词不能为空"})

    return jsonify(manager.search_edges(query))

@app.route('/api/nodes/<int:node_id>', methods=['GET'])
def get_node_details(node_id):
    """获取节点详情"""
    try:
        with manager.get_connection().cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("""
                SELECT id,
                       COALESCE(name, '') as name,
                       ST_X(geom) as lon,
                       ST_Y(geom) as lat,
                       node_type,
                       created_at,
                       updated_at
                FROM nodes
                WHERE id = %s
            """, (node_id,))

            node = cursor.fetchone()
            if node:
                # 获取相邻边
                cursor.execute("""
                    SELECT id, start_node_id, end_node_id, length
                    FROM edges
                    WHERE start_node_id = %s OR end_node_id = %s
                """, (node_id, node_id))

                edges = [dict(row) for row in cursor.fetchall()]

                return jsonify({
                    "success": True,
                    "data": {
                        **dict(node),
                        "adjacent_edges": edges
                    }
                })
            else:
                return jsonify({"success": False, "message": "节点不存在"})

    except Exception as e:
        logger.error(f"获取节点详情失败: {e}")
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/edges/<int:edge_id>', methods=['GET'])
def get_edge_details(edge_id):
    """获取边详情"""
    try:
        with manager.get_connection().cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("""
                SELECT e.*,
                       ST_X(n1.geom) as start_lon,
                       ST_Y(n1.geom) as start_lat,
                       ST_X(n2.geom) as end_lon,
                       ST_Y(n2.geom) as end_lat,
                       n1.name as start_name,
                       n2.name as end_name
                FROM edges e
                JOIN nodes n1 ON e.start_node_id = n1.id
                JOIN nodes n2 ON e.end_node_id = n2.id
                WHERE e.id = %s
            """, (edge_id,))

            edge = cursor.fetchone()
            if edge:
                return jsonify({"success": True, "data": dict(edge)})
            else:
                return jsonify({"success": False, "message": "边不存在"})

    except Exception as e:
        logger.error(f"获取边详情失败: {e}")
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/connectivity', methods=['GET'])
def get_connectivity():
    """获取连通性分析"""
    return jsonify(manager.get_connectivity_analysis())

@app.route('/api/batch', methods=['POST'])
def batch_operation():
    """批量操作"""
    data = request.get_json()
    operation = data.get('operation')
    params = data.get('params', {})

    if not operation:
        return jsonify({"success": False, "message": "未指定操作类型"})

    try:
        if operation == "delete_isolated_nodes":
            # 删除孤立节点
            with manager.get_connection().cursor() as cursor:
                cursor.execute("""
                    DELETE FROM nodes
                    WHERE id NOT IN (
                        SELECT DISTINCT unnest(ARRAY[start_node_id, end_node_id])
                        FROM edges
                    )
                """)
                deleted_count = cursor.rowcount
                manager.get_connection().commit()

                return jsonify({
                    "success": True,
                    "message": f"删除了 {deleted_count} 个孤立节点",
                    "deleted_count": deleted_count
                })

        elif operation == "delete_self_loops":
            # 删除自环边
            with manager.get_connection().cursor() as cursor:
                cursor.execute("""
                    DELETE FROM edges
                    WHERE start_node_id = end_node_id
                """)
                deleted_count = cursor.rowcount
                manager.get_connection().commit()

                return jsonify({
                    "success": True,
                    "message": f"删除了 {deleted_count} 条自环边",
                    "deleted_count": deleted_count
                })

        else:
            return jsonify({"success": False, "message": "不支持的操作类型"})

    except Exception as e:
        manager.get_connection().rollback()
        logger.error(f"批量操作失败: {e}")
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/nodes/<int:node_id>', methods=['PUT'])
def update_node(node_id):
    """更新节点信息"""
    try:
        data = request.get_json()

        if not data:
            return jsonify({"success": False, "message": "请求数据为空"})

        name = data.get('name')

        if not name:
            return jsonify({"success": False, "message": "缺少节点名称"})

        conn = manager.get_connection()
        with conn.cursor() as cursor:
            # 检查节点是否存在
            cursor.execute("SELECT COUNT(*) FROM nodes WHERE id = %s", (node_id,))
            if cursor.fetchone()[0] == 0:
                return jsonify({"success": False, "message": "节点不存在"})

            # 更新节点名称
            cursor.execute("""
                UPDATE nodes
                SET name = %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
                RETURNING id, name, ST_X(geom) as lon, ST_Y(geom) as lat
            """, (name, node_id))

            result = cursor.fetchone()
            conn.commit()

            return jsonify({
                "success": True,
                "message": "节点更新成功",
                "data": {
                    "id": result[0],
                    "name": result[1],
                    "lon": float(result[2]),
                    "lat": float(result[3])
                }
            })

    except Exception as e:
        conn.rollback()
        logger.error(f"更新节点失败: {e}")
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/nodes', methods=['POST'])
def create_node():
    """创建新节点"""
    try:
        data = request.get_json()

        if not data:
            return jsonify({"success": False, "message": "请求数据为空"})

        lat = data.get('lat')
        lon = data.get('lon')
        name = data.get('name', f"节点_{datetime.now().strftime('%H%M%S')}")

        if lat is None or lon is None:
            return jsonify({"success": False, "message": "缺少经纬度坐标"})

        conn = manager.get_connection()
        with conn.cursor() as cursor:
            # 创建新节点
            cursor.execute("""
                INSERT INTO nodes (name, geom)
                VALUES (%s, ST_SetSRID(ST_Point(%s, %s), 4326))
                RETURNING id, name, ST_X(geom) as lon, ST_Y(geom) as lat
            """, (name, lon, lat))

            result = cursor.fetchone()
            conn.commit()

            return jsonify({
                "success": True,
                "message": "节点创建成功",
                "data": {
                    "id": result[0],
                    "name": result[1],
                    "lon": float(result[2]),
                    "lat": float(result[3])
                }
            })

    except Exception as e:
        conn.rollback()
        logger.error(f"创建节点失败: {e}")
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/edges', methods=['POST'])
def create_edge():
    """创建新路径"""
    try:
        data = request.get_json()

        if not data:
            return jsonify({"success": False, "message": "请求数据为空"})

        start_node_id = data.get('start_node_id')
        end_node_id = data.get('end_node_id')

        if not start_node_id or not end_node_id:
            return jsonify({"success": False, "message": "缺少起始节点或结束节点ID"})

        if start_node_id == end_node_id:
            return jsonify({"success": False, "message": "起始节点和结束节点不能相同"})

        conn = manager.get_connection()
        with conn.cursor() as cursor:
            # 检查节点是否存在
            cursor.execute("""
                SELECT COUNT(*) FROM nodes WHERE id IN (%s, %s)
            """, (start_node_id, end_node_id))

            if cursor.fetchone()[0] != 2:
                return jsonify({"success": False, "message": "指定的节点不存在"})

            # 检查是否已存在相同的边
            cursor.execute("""
                SELECT COUNT(*) FROM edges
                WHERE (start_node_id = %s AND end_node_id = %s)
                   OR (start_node_id = %s AND end_node_id = %s)
            """, (start_node_id, end_node_id, end_node_id, start_node_id))

            if cursor.fetchone()[0] > 0:
                return jsonify({"success": False, "message": "这两个节点之间已存在路径"})

            # 计算距离
            cursor.execute("""
                SELECT ST_Distance(
                    (SELECT geom FROM nodes WHERE id = %s)::geography,
                    (SELECT geom FROM nodes WHERE id = %s)::geography
                ) as distance
            """, (start_node_id, end_node_id))

            distance = cursor.fetchone()[0]

            # 创建路径几何
            cursor.execute("""
                SELECT ST_MakeLine(
                    (SELECT geom FROM nodes WHERE id = %s),
                    (SELECT geom FROM nodes WHERE id = %s)
                ) as line_geom
            """, (start_node_id, end_node_id))

            line_geom = cursor.fetchone()[0]

            # 创建双向路径
            cursor.execute("""
                INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, start_node_id, end_node_id, length
            """, (start_node_id, end_node_id, distance, distance, line_geom))

            edge1_result = cursor.fetchone()

            cursor.execute("""
                INSERT INTO edges (start_node_id, end_node_id, length, weight, geom)
                VALUES (%s, %s, %s, %s, ST_Reverse(%s))
                RETURNING id, start_node_id, end_node_id, length
            """, (end_node_id, start_node_id, distance, distance, line_geom))

            edge2_result = cursor.fetchone()

            conn.commit()

            return jsonify({
                "success": True,
                "message": "路径创建成功",
                "data": {
                    "edge1": {
                        "id": edge1_result[0],
                        "start_node_id": edge1_result[1],
                        "end_node_id": edge1_result[2],
                        "length": float(edge1_result[3])
                    },
                    "edge2": {
                        "id": edge2_result[0],
                        "start_node_id": edge2_result[1],
                        "end_node_id": edge2_result[2],
                        "length": float(edge2_result[3])
                    },
                    "distance": float(distance)
                }
            })

    except Exception as e:
        conn.rollback()
        logger.error(f"创建路径失败: {e}")
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/export', methods=['GET'])
def export_data():
    """导出数据"""
    format_type = request.args.get('format', 'json')

    try:
        nodes_result = manager.get_all_nodes()
        edges_result = manager.get_all_edges()

        if not nodes_result["success"] or not edges_result["success"]:
            return jsonify({"success": False, "message": "数据导出失败"})

        export_data = {
            "timestamp": datetime.now().isoformat(),
            "nodes": nodes_result["data"],
            "edges": edges_result["data"],
            "statistics": manager.get_statistics().get("data", {})
        }

        if format_type == 'json':
            return jsonify(export_data)
        else:
            return jsonify({"success": False, "message": "不支持的导出格式"})

    except Exception as e:
        logger.error(f"数据导出失败: {e}")
        return jsonify({"success": False, "message": str(e)})

@app.errorhandler(404)
def not_found(error):
    return jsonify({"success": False, "message": "API端点不存在"}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"内部服务器错误: {error}")
    return jsonify({"success": False, "message": "内部服务器错误"}), 500

def main():
    """主函数"""
    logger.info("🚀 启动路网连通性管理API服务器")
    logger.info(f"服务地址: http://localhost:5001")
    logger.info(f"数据库: {config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}")

    app.run(
        host='0.0.0.0',
        port=5001,
        debug=True,
        threaded=True
    )

if __name__ == '__main__':
    main()