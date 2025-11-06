"""
环岛边检查脚本
检查 Shapefile 中有多少条边的起点和终点坐标相同（环岛、回路）
"""
import sys
from pathlib import Path
import geopandas as gpd

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))


def check_circular_edges(shapefile_path: str):
    """
    检查 Shapefile 中的环形边

    Args:
        shapefile_path: Shapefile 文件路径
    """
    print("=" * 60)
    print("环岛边检查工具")
    print("=" * 60)

    # 1. 加载 Shapefile
    print(f"\n正在加载 Shapefile: {shapefile_path}")
    try:
        gdf = gpd.read_file(shapefile_path)
        print(f"✓ 加载成功，共 {len(gdf)} 条记录")
    except Exception as e:
        print(f"✗ 加载失败: {e}")
        return

    # 2. 检查环形边
    circular_edges = []
    circular_count = 0
    total_linestrings = 0

    print("\n正在检查环形边...")

    for idx, row in gdf.iterrows():
        geom = row.geometry

        if geom.geom_type == 'LineString':
            total_linestrings += 1
            coords = list(geom.coords)
            start_coord = coords[0]
            end_coord = coords[-1]

            # 检查起点和终点是否相同
            if start_coord == end_coord:
                circular_count += 1
                circular_edges.append({
                    'index': idx,
                    'coord': start_coord,
                    'name': row.get('name', row.get('NAME', '未命名')),
                    'road_type': row.get('highway', row.get('type', '未知')),
                    'length': geom.length,
                    'point_count': len(coords)
                })

        elif geom.geom_type == 'MultiLineString':
            for line_idx, line in enumerate(geom.geoms):
                total_linestrings += 1
                coords = list(line.coords)
                start_coord = coords[0]
                end_coord = coords[-1]

                if start_coord == end_coord:
                    circular_count += 1
                    circular_edges.append({
                        'index': f"{idx}-{line_idx}",
                        'coord': start_coord,
                        'name': row.get('name', row.get('NAME', '未命名')),
                        'road_type': row.get('highway', row.get('type', '未知')),
                        'length': line.length,
                        'point_count': len(coords)
                    })

    # 3. 统计结果
    print("\n" + "=" * 60)
    print("检查结果")
    print("=" * 60)
    print(f"总边数: {total_linestrings}")
    print(f"环形边数: {circular_count}")
    print(f"环形边占比: {circular_count / total_linestrings * 100:.2f}%")

    # 4. 详细信息
    if circular_count > 0:
        print(f"\n环形边详细信息（前 {min(10, circular_count)} 条）：")
        print("-" * 60)

        for i, edge in enumerate(circular_edges[:10], 1):
            print(f"\n{i}. 索引: {edge['index']}")
            print(f"   名称: {edge['name']}")
            print(f"   类型: {edge['road_type']}")
            print(f"   坐标: {edge['coord']}")
            print(f"   长度: {edge['length']:.6f} 度")
            print(f"   点数: {edge['point_count']}")

        if circular_count > 10:
            print(f"\n... 还有 {circular_count - 10} 条环形边")

    # 5. 建议
    print("\n" + "=" * 60)
    print("处理建议")
    print("=" * 60)

    if circular_count == 0:
        print("✓ 未发现环形边，数据正常")
    else:
        print(f"⚠ 发现 {circular_count} 条环形边（环岛、回路）")
        print("\n建议的处理方式：")
        print("  1. 修改数据库约束：移除 check_different_nodes 约束")
        print("  2. 跳过环形边：在导入脚本中过滤掉这些边")
        print("  3. 转换为自环：在算法中特殊处理自环边")
        print("\n推荐方案：")
        print("  - 如果环形边很少（<1%）：建议跳过这些边")
        print("  - 如果环形边较多（>1%）：建议修改数据库约束，允许自环")

        if circular_count / total_linestrings < 0.01:
            print(f"\n当前情况：环形边占比 {circular_count / total_linestrings * 100:.2f}% < 1%")
            print("建议：在导入脚本中跳过这些环形边")
        else:
            print(f"\n当前情况：环形边占比 {circular_count / total_linestrings * 100:.2f}% >= 1%")
            print("建议：修改数据库约束，允许自环")

    # 6. 导出环形边列表（可选）
    if circular_count > 0:
        output_file = Path(shapefile_path).parent / "circular_edges.txt"
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write("环形边列表\n")
                f.write("=" * 60 + "\n\n")
                for edge in circular_edges:
                    f.write(f"索引: {edge['index']}\n")
                    f.write(f"名称: {edge['name']}\n")
                    f.write(f"类型: {edge['road_type']}\n")
                    f.write(f"坐标: {edge['coord']}\n")
                    f.write(f"长度: {edge['length']:.6f}\n")
                    f.write(f"点数: {edge['point_count']}\n")
                    f.write("-" * 60 + "\n")

            print(f"\n✓ 环形边列表已导出到: {output_file}")
        except Exception as e:
            print(f"\n✗ 导出失败: {e}")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("用法: python check_circular_edges.py <shapefile_path>")
        print("示例: python check_circular_edges.py data/raw/sjtu_roads.shp")
        sys.exit(1)

    shapefile_path = sys.argv[1]

    # 检查文件是否存在
    if not Path(shapefile_path).exists():
        print(f"✗ 文件不存在: {shapefile_path}")
        sys.exit(1)

    # 执行检查
    check_circular_edges(shapefile_path)
