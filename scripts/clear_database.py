"""
清空数据库表数据
保留表结构，清空所有节点和边数据
"""
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.db_connection import db_pool, execute_non_query


def clear_database():
    """清空数据库中的节点和边数据"""
    print("=" * 60)
    print("清空数据库数据")
    print("=" * 60)
    
    try:
        print("\n⚠️  警告：此操作将删除所有节点和边数据！")
        confirm = input("确认清空数据库？(yes/no): ")
        
        if confirm.lower() not in ['yes', 'y']:
            print("\n操作已取消")
            return False
        
        print("\n正在清空数据...")
        
        # 清空表并重置自增ID
        execute_non_query("""
            TRUNCATE TABLE nodes, edges RESTART IDENTITY CASCADE;
        """)
        
        print("✓ 数据已清空")
        
        # 验证
        with db_pool.get_cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM nodes;")
            nodes_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM edges;")
            edges_count = cursor.fetchone()[0]
        
        print(f"\n当前数据统计:")
        print(f"  节点数: {nodes_count}")
        print(f"  边数: {edges_count}")
        
        if nodes_count == 0 and edges_count == 0:
            print("\n✓ 数据库清空成功！")
            return True
        else:
            print("\n✗ 数据库清空失败")
            return False
            
    except Exception as e:
        print(f"\n✗ 清空失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    print("\n最短路径查询系统 - 数据库清空工具\n")
    success = clear_database()
    sys.exit(0 if success else 1)

