"""
数据库初始化脚本
执行 SQL 脚本来创建表、索引和函数
"""
import sys
import psycopg2
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config


def init_database():
    """初始化数据库"""
    try:
        # 读取 SQL 文件
        sql_file = Path(__file__).parent / 'init_tables.sql'
        with open(sql_file, 'r', encoding='utf-8') as f:
            sql_script = f.read()

        # 连接到数据库
        print(f"正在连接到数据库 {config.DB_NAME}...")
        conn = psycopg2.connect(
            host=config.DB_HOST,
            port=config.DB_PORT,
            dbname=config.DB_NAME,
            user=config.DB_USER,
            password=config.DB_PASSWORD
        )
        conn.autocommit = True
        cursor = conn.cursor()

        print("开始执行 SQL 脚本...")
        # 执行 SQL 脚本
        cursor.execute(sql_script)

        # 验证表创建
        cursor.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
            ORDER BY table_name;
        """)
        tables = cursor.fetchall()

        print("\n✓ 数据库初始化成功！")
        print("\n已创建的表：")
        for table in tables:
            print(f"  - {table[0]}")

        # 验证索引创建
        cursor.execute("""
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
            ORDER BY indexname;
        """)
        indexes = cursor.fetchall()

        print("\n已创建的索引：")
        for index in indexes:
            print(f"  - {index[0]}")

        # 关闭连接
        cursor.close()
        conn.close()

        print("\n数据库已准备就绪！")
        return True

    except psycopg2.OperationalError as e:
        print(f"\n✗ 数据库连接失败: {e}")
        print("\n请检查：")
        print("  1. PostgreSQL 服务是否正在运行")
        print(f"  2. 数据库 '{config.DB_NAME}' 是否存在")
        print("  3. .env 文件中的数据库配置是否正确")
        print(f"  4. 用户 '{config.DB_USER}' 是否有足够的权限")
        return False

    except FileNotFoundError:
        print(f"\n✗ 找不到 SQL 文件: {sql_file}")
        return False

    except Exception as e:
        print(f"\n✗ 初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    print("=" * 60)
    print("最短路径查询系统 - 数据库初始化")
    print("=" * 60)

    # 验证配置
    try:
        config.validate()
    except ValueError as e:
        print(f"\n✗ 配置错误: {e}")
        print("\n请按照以下步骤配置：")
        print("  1. 复制 .env.example 为 .env")
        print("  2. 修改 .env 文件中的数据库密码")
        sys.exit(1)

    # 初始化数据库
    success = init_database()
    sys.exit(0 if success else 1)
