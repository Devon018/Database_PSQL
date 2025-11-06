"""
Shapefile 导入脚本
将路网 Shapefile 数据导入到 PostgreSQL 数据库
"""
import sys
import geopandas as gpd
from pathlib import Path
from shapely.geometry import Point, LineString
import logging

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config
from src.db_connection import db_pool, execute_non_query

logging.basicConfig(level=getattr(logging, config.LOG_LEVEL))
logger = logging.getLogger(__name__)


def parse_oneway(value):
    """
    解析 OSM oneway 字段值，将字符串映射为布尔值

    OSM oneway 字段可能的值：
    - 'yes', '1', 'true' -> 单向道路 (True, False)
    - '-1', 'reverse' -> 反向单行道 (True, True)
    - 'no', '0', 'false', 'B', 'both', '' -> 双向道路 (False, False)

    Args:
        value: OSM oneway 字段的原始值

    Returns:
        (is_oneway: bool, is_reverse: bool)
        - is_oneway: 是否为单行道
        - is_reverse: 是否需要反转方向（仅对反向单行道为 True）
    """
    if value is None or value == '':
        return False, False

    value_str = str(value).strip().lower()

    # 单向道路（正向）
    if value_str in ['yes', '1', 'true']:
        return True, False

    # 反向单行道（需要反转边的方向）
    elif value_str in ['-1', 'reverse']:
        return True, True

    # 双向道路（明确标记或特殊值）
    elif value_str in ['no', '0', 'false', 'b', 'both', 'alternating']:
        return False, False

    # 默认：双向道路
    else:
        logger.debug(f"未知的 oneway 值: '{value}'，默认为双向道路")
        return False, False


def load_shapefile(shapefile_path: str):
    """
    加载 Shapefile

    Args:
        shapefile_path: Shapefile 文件路径

    Returns:
        GeoDataFrame
    """
    logger.info(f"正在加载 Shapefile: {shapefile_path}")
    try:
        gdf = gpd.read_file(shapefile_path)
        logger.info(f"✓ Shapefile 加载成功，共 {len(gdf)} 条记录")
        logger.info(f"坐标系统: {gdf.crs}")
        logger.info(f"字段列表: {list(gdf.columns)}")
        return gdf
    except Exception as e:
        logger.error(f"✗ Shapefile 加载失败: {e}")
        raise


def extract_nodes_from_linestrings(gdf):
    """
    从 LineString 中提取节点

    Args:
        gdf: GeoDataFrame (包含 LineString)

    Returns:
        nodes_dict: {(lon, lat): node_id}
    """
    logger.info("正在提取节点...")
    nodes_set = set()

    # 遍历所有 LineString，提取起点和终点
    for idx, row in gdf.iterrows():
        geom = row.geometry
        if geom.geom_type == 'LineString':
            coords = list(geom.coords)
            # 起点和终点
            nodes_set.add(coords[0])
            nodes_set.add(coords[-1])
        elif geom.geom_type == 'MultiLineString':
            for line in geom.geoms:
                coords = list(line.coords)
                nodes_set.add(coords[0])
                nodes_set.add(coords[-1])

    logger.info(f"✓ 共提取 {len(nodes_set)} 个唯一节点")
    return nodes_set


def insert_nodes(nodes_set):
    """
    插入节点到数据库

    Args:
        nodes_set: 节点坐标集合

    Returns:
        nodes_dict: {(lon, lat): node_id}
    """
    logger.info("正在插入节点到数据库...")

    # 清空现有节点（注意：会级联删除边）
    execute_non_query("TRUNCATE TABLE nodes CASCADE;")
    logger.info("已清空现有节点和边")

    nodes_dict = {}
    batch_size = 1000
    nodes_list = list(nodes_set)

    with db_pool.get_cursor() as cursor:
        for i in range(0, len(nodes_list), batch_size):
            batch = nodes_list[i:i + batch_size]

            # 批量插入
            for lon, lat in batch:
                cursor.execute("""
                    INSERT INTO nodes (geom)
                    VALUES (ST_SetSRID(ST_Point(%s, %s), 4326))
                    RETURNING id;
                """, (lon, lat))
                node_id = cursor.fetchone()[0]
                nodes_dict[(lon, lat)] = node_id

            if (i + batch_size) % 5000 == 0:
                logger.info(f"已插入 {min(i + batch_size, len(nodes_list))} / {len(nodes_list)} 个节点")

    logger.info(f"✓ 所有节点插入完成，共 {len(nodes_dict)} 个节点")
    return nodes_dict


def insert_edges(gdf, nodes_dict):
    """
    插入边到数据库

    Args:
        gdf: GeoDataFrame (包含 LineString)
        nodes_dict: 节点字典 {(lon, lat): node_id}
    """
    logger.info("正在插入边到数据库...")

    edges_count = 0
    batch_size = 1000

    with db_pool.get_cursor() as cursor:
        for idx, row in gdf.iterrows():
            geom = row.geometry

            # 处理 LineString
            if geom.geom_type == 'LineString':
                edges_count += _insert_linestring(cursor, geom, row, nodes_dict)

            # 处理 MultiLineString
            elif geom.geom_type == 'MultiLineString':
                for line in geom.geoms:
                    edges_count += _insert_linestring(cursor, line, row, nodes_dict)

            # 每 1000 条提交一次
            if edges_count % batch_size == 0:
                logger.info(f"已插入 {edges_count} 条边")

    logger.info(f"✓ 所有边插入完成，共 {edges_count} 条边")


def _insert_linestring(cursor, linestring, row, nodes_dict):
    """
    插入单个 LineString

    关键改进：
    - 对于单向道路（oneway=True）：只插入一条边
    - 对于双向道路（oneway=False）：插入两条边（A→B 和 B→A）
    - 对于反向单行道（oneway='-1'）：交换起终点后插入一条边
    """
    coords = list(linestring.coords)
    start_coord = coords[0]
    end_coord = coords[-1]

    # 获取起终点节点 ID
    start_node_id = nodes_dict.get(start_coord)
    end_node_id = nodes_dict.get(end_coord)

    if start_node_id is None or end_node_id is None:
        logger.warning(f"跳过边：起点或终点节点未找到")
        return 0

    # 计算长度（米）- 明确指定 SRID=4326
    cursor.execute("""
        SELECT ST_Length(ST_Transform(ST_SetSRID(ST_GeomFromText(%s), 4326), 3857));
    """, (linestring.wkt,))
    length = cursor.fetchone()[0]

    # 提取属性（根据实际 Shapefile 字段调整）
    name = row.get('name', row.get('NAME', None))
    road_type = row.get('highway', row.get('type', None))

    # 解析 oneway 字段（将 OSM 字符串映射为布尔值）
    oneway_raw = row.get('oneway', None)
    is_oneway, is_reverse = parse_oneway(oneway_raw)

    # 如果是反向单行道，交换起终点
    if is_reverse:
        start_node_id, end_node_id = end_node_id, start_node_id
        logger.debug(f"反向单行道：交换起终点 ({start_node_id} <-> {end_node_id})")

    # 插入正向边 - 明确指定 SRID=4326
    cursor.execute("""
        INSERT INTO edges (
            start_node_id, end_node_id, length, weight,
            name, road_type, oneway, geom
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s,
            ST_SetSRID(ST_GeomFromText(%s), 4326)
        );
    """, (
        start_node_id, end_node_id, length, length,  # weight = length
        name, road_type, is_oneway, linestring.wkt
    ))

    edges_inserted = 1

    # 对于双向道路，插入反向边
    if not is_oneway:
        cursor.execute("""
            INSERT INTO edges (
                start_node_id, end_node_id, length, weight,
                name, road_type, oneway, geom
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s,
                ST_SetSRID(ST_GeomFromText(%s), 4326)
            );
        """, (
            end_node_id, start_node_id, length, length,  # 反向：交换起终点
            name, road_type, False, linestring.wkt       # oneway 保持 False
        ))
        edges_inserted = 2
        logger.debug(f"双向道路：插入反向边 ({end_node_id} -> {start_node_id})")

    return edges_inserted


def import_shapefile(shapefile_path: str):
    """
    导入 Shapefile 到数据库

    Args:
        shapefile_path: Shapefile 文件路径
    """
    try:
        # 1. 加载 Shapefile
        gdf = load_shapefile(shapefile_path)

        # 2. 确保使用 WGS84 坐标系
        if gdf.crs is None:
            # 如果没有坐标系，假设是 WGS84 (EPSG:4326)
            logger.warning("⚠️ Shapefile 缺少坐标系信息，假设为 WGS84 (EPSG:4326)")
            logger.warning("如果坐标系不正确，请使用 gdf.set_crs() 手动设置")
            gdf = gdf.set_crs('EPSG:4326', allow_override=True)
        elif gdf.crs != 'EPSG:4326':
            logger.info(f"正在转换坐标系 {gdf.crs} -> EPSG:4326")
            gdf = gdf.to_crs('EPSG:4326')

        # 3. 提取节点
        nodes_set = extract_nodes_from_linestrings(gdf)

        # 4. 插入节点
        nodes_dict = insert_nodes(nodes_set)

        # 5. 插入边
        insert_edges(gdf, nodes_dict)

        logger.info("\n✓ Shapefile 导入成功！")

        # 6. 统计信息
        with db_pool.get_cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM nodes;")
            nodes_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM edges;")
            edges_count = cursor.fetchone()[0]

        logger.info(f"\n数据统计:")
        logger.info(f"  节点数: {nodes_count}")
        logger.info(f"  边数: {edges_count}")

        return True

    except Exception as e:
        logger.error(f"\n✗ Shapefile 导入失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    print("=" * 60)
    print("Shapefile 导入工具")
    print("=" * 60)

    # 检查参数
    if len(sys.argv) < 2:
        print("\n用法: python import_shapefile.py <shapefile_path>")
        print("示例: python import_shapefile.py data/raw/sjtu_roads.shp")
        sys.exit(1)

    shapefile_path = sys.argv[1]

    # 检查文件是否存在
    if not Path(shapefile_path).exists():
        print(f"\n✗ 文件不存在: {shapefile_path}")
        sys.exit(1)

    # 导入
    success = import_shapefile(shapefile_path)
    sys.exit(0 if success else 1)
