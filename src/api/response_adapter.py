"""
API 响应格式适配器
将内部数据格式转换为前端期望的 GeoJSON 格式
"""
import json
from typing import List, Dict, Any


def adapt_path_response(service_result: dict, waypoints_input: List[dict]) -> dict:
    """
    将 PathfindingService 的返回结果转换为前端期望的格式

    Args:
        service_result: PathfindingService 返回的结果
        waypoints_input: 用户输入的途经点列表

    Returns:
        前端期望的响应格式
    """
    if not service_result['success']:
        return {
            'success': False,
            'error': service_result.get('error', 'Unknown error'),
            'message': service_result.get('error', 'Path finding failed')
        }

    # 提取数据
    path = service_result['path']
    distance = service_result['distance']
    path_nodes = service_result['path_nodes']
    path_geometry = service_result.get('path_geometry', [])

    # 构建 waypointNodes（返回实际匹配到的路网节点）
    waypoint_nodes = []
    for i, node in enumerate(path_nodes):
        # 尝试从输入中获取名称
        name = waypoints_input[i].get('name', f'点{i+1}') if i < len(waypoints_input) else f'节点{node["id"]}'

        waypoint_nodes.append({
            'id': node['id'],
            'name': name,
            'lat': node['lat'],
            'lon': node['lon']
        })

    # 构建 GeoJSON（路径的几何形状）
    geojson = build_geojson(path, path_nodes, distance)

    # 构建分段信息
    segments = build_segments(path_nodes)
    segments_info = build_segments_info(path_nodes, path_geometry)

    # 预估时间（假设平均速度 40 km/h）
    estimated_time = int(distance / 1000 * 3600 / 40)  # 秒

    return {
        'success': True,
        'waypointNodes': waypoint_nodes,
        'pathDistance': round(distance, 2),
        'estimatedTime': estimated_time,
        'geoJson': geojson,
        'segments': segments,
        'segments_info': segments_info,
        'metadata': {
            'node_count': len(path),
            'algorithm': service_result.get('algorithm', 'dijkstra'),
            'unit': 'meters'
        }
    }


def build_geojson(path: List[int], path_nodes: List[dict], distance: float) -> dict:
    """
    构建 GeoJSON FeatureCollection

    Args:
        path: 路径节点 ID 列表
        path_nodes: 路径节点详细信息
        distance: 总距离

    Returns:
        GeoJSON FeatureCollection
    """
    # 提取所有节点的坐标（GeoJSON 格式: [经度, 纬度]）
    coordinates = []
    for node in path_nodes:
        coordinates.append([node['lon'], node['lat']])

    # 构建 Feature
    feature = {
        'type': 'Feature',
        'properties': {
            'name': '最优路径',
            'length': round(distance, 2),
            'node_count': len(path),
            'color': '#3388ff',  # 蓝色路径
            'weight': 4
        },
        'geometry': {
            'type': 'LineString',
            'coordinates': coordinates
        }
    }

    # 构建 FeatureCollection
    return {
        'type': 'FeatureCollection',
        'features': [feature]
    }


def build_segments(path_nodes: List[dict]) -> List[dict]:
    """
    构建路径分段信息（简化版）

    Args:
        path_nodes: 路径节点列表

    Returns:
        分段信息列表
    """
    segments = []

    for i in range(len(path_nodes) - 1):
        start_node = path_nodes[i]
        end_node = path_nodes[i + 1]

        # 计算两点间的距离（简化，使用哈弗辛公式）
        distance = calculate_haversine_distance(
            start_node['lat'], start_node['lon'],
            end_node['lat'], end_node['lon']
        )

        segments.append({
            'start': {
                'id': start_node['id'],
                'name': start_node.get('name', f"节点{start_node['id']}"),
                'coordinates': [start_node['lon'], start_node['lat']]
            },
            'end': {
                'id': end_node['id'],
                'name': end_node.get('name', f"节点{end_node['id']}"),
                'coordinates': [end_node['lon'], end_node['lat']]
            },
            'distance': round(distance, 2)
        })

    return segments


def build_segments_info(path_nodes: List[dict], path_geometry: List[dict]) -> List[dict]:
    """
    构建详细的分段信息（包含几何形状）

    Args:
        path_nodes: 路径节点列表
        path_geometry: 路径几何信息（来自数据库）

    Returns:
        详细分段信息列表
    """
    segments_info = []

    for i in range(len(path_nodes) - 1):
        start_node = path_nodes[i]
        end_node = path_nodes[i + 1]

        # 查找对应的几何信息
        geometry_coords = []
        if path_geometry and i < len(path_geometry):
            # 从数据库的 path_geometry 中提取
            geom_data = path_geometry[i]
            if 'geometry' in geom_data:
                try:
                    geom_json = json.loads(geom_data['geometry'])
                    if geom_json['type'] == 'LineString':
                        geometry_coords = geom_json['coordinates']
                except:
                    pass

        # 如果没有详细几何信息，使用起终点连线
        if not geometry_coords:
            geometry_coords = [
                [start_node['lon'], start_node['lat']],
                [end_node['lon'], end_node['lat']]
            ]

        distance = calculate_haversine_distance(
            start_node['lat'], start_node['lon'],
            end_node['lat'], end_node['lon']
        )

        segments_info.append({
            'segment_index': i + 1,
            'from': start_node.get('name', f"节点{start_node['id']}"),
            'to': end_node.get('name', f"节点{end_node['id']}"),
            'distance': round(distance, 2),
            'coordinates': geometry_coords
        })

    return segments_info


def calculate_haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    使用哈弗辛公式计算两点间的距离（米）

    Args:
        lat1, lon1: 第一个点的纬度和经度
        lat2, lon2: 第二个点的纬度和经度

    Returns:
        距离（米）
    """
    from math import radians, sin, cos, sqrt, atan2

    R = 6371000  # 地球半径（米）

    lat1_rad = radians(lat1)
    lat2_rad = radians(lat2)
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)

    a = sin(delta_lat / 2) ** 2 + cos(lat1_rad) * cos(lat2_rad) * sin(delta_lon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return R * c


def adapt_search_response(nodes: List[dict], query: str) -> dict:
    """
    将节点搜索结果转换为前端期望的格式

    Args:
        nodes: 节点列表
        query: 搜索关键词

    Returns:
        搜索结果响应
    """
    suggestions = []

    for node in nodes:
        suggestions.append({
            'id': node['id'],
            'name': node.get('name', f"节点 {node['id']}"),
            'coordinates': [node['lon'], node['lat']],
            'type': 'location',
            'address': f"节点 ID: {node['id']}",
            'distance': round(node.get('distance', 0), 2) if 'distance' in node else None
        })

    return {
        'success': True,
        'suggestions': suggestions,
        'query': query,
        'total': len(suggestions)
    }


if __name__ == '__main__':
    # 测试适配器
    print("测试响应格式适配器")

    # 模拟 service 返回结果
    mock_result = {
        'success': True,
        'path': [1, 2, 3, 4],
        'distance': 2500.5,
        'node_count': 4,
        'path_nodes': [
            {'id': 1, 'lon': 116.3976, 'lat': 39.9055, 'name': None},
            {'id': 2, 'lon': 116.4074, 'lat': 39.9139, 'name': None},
            {'id': 3, 'lon': 116.4200, 'lat': 39.9200, 'name': None},
            {'id': 4, 'lon': 116.4595, 'lat': 39.9088, 'name': None}
        ],
        'path_geometry': [],
        'algorithm': 'networkx'
    }

    waypoints = [
        {'lat': 39.9055, 'lon': 116.3976, 'name': '天安门'},
        {'lat': 39.9088, 'lon': 116.4595, 'name': '国贸'}
    ]

    # 转换
    response = adapt_path_response(mock_result, waypoints)
    print(json.dumps(response, indent=2, ensure_ascii=False))
