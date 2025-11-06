"""
数据库连接管理模块
使用连接池管理数据库连接，提高性能和并发能力
"""
import psycopg2
from psycopg2 import pool, sql
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
import logging
from typing import Optional

from src.config import config

# 配置日志
logging.basicConfig(level=getattr(logging, config.LOG_LEVEL))
logger = logging.getLogger(__name__)


class DatabaseConnectionPool:
    """数据库连接池管理器（单例模式）"""

    _instance: Optional['DatabaseConnectionPool'] = None
    _pool: Optional[pool.SimpleConnectionPool] = None

    def __new__(cls):
        """单例模式：确保只有一个连接池实例"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """初始化连接池"""
        if self._pool is None:
            try:
                logger.info("正在创建数据库连接池...")
                self._pool = psycopg2.pool.SimpleConnectionPool(
                    minconn=1,              # 最小连接数
                    maxconn=10,             # 最大连接数
                    host=config.DB_HOST,
                    port=config.DB_PORT,
                    dbname=config.DB_NAME,
                    user=config.DB_USER,
                    password=config.DB_PASSWORD
                )
                logger.info(f"✓ 数据库连接池创建成功 (host={config.DB_HOST}, db={config.DB_NAME})")
            except psycopg2.OperationalError as e:
                logger.error(f"✗ 数据库连接池创建失败: {e}")
                raise

    def get_connection(self):
        """从连接池获取一个连接"""
        if self._pool is None:
            raise RuntimeError("连接池未初始化")
        try:
            conn = self._pool.getconn()
            logger.debug("从连接池获取连接")
            return conn
        except Exception as e:
            logger.error(f"获取数据库连接失败: {e}")
            raise

    def return_connection(self, conn):
        """将连接归还到连接池"""
        if self._pool is None:
            raise RuntimeError("连接池未初始化")
        try:
            self._pool.putconn(conn)
            logger.debug("连接已归还到连接池")
        except Exception as e:
            logger.error(f"归还数据库连接失败: {e}")
            raise

    def close_all_connections(self):
        """关闭所有连接"""
        if self._pool is not None:
            self._pool.closeall()
            logger.info("所有数据库连接已关闭")

    @contextmanager
    def get_cursor(self, cursor_factory=None):
        """
        上下文管理器：自动管理连接和游标
        使用示例：
            with db_pool.get_cursor() as cursor:
                cursor.execute("SELECT * FROM nodes")
                results = cursor.fetchall()
        """
        conn = self.get_connection()
        try:
            cursor = conn.cursor(cursor_factory=cursor_factory)
            yield cursor
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"数据库操作失败: {e}")
            raise
        finally:
            cursor.close()
            self.return_connection(conn)

    @contextmanager
    def get_dict_cursor(self):
        """
        返回字典游标（结果为字典格式）
        使用示例：
            with db_pool.get_dict_cursor() as cursor:
                cursor.execute("SELECT * FROM nodes LIMIT 1")
                node = cursor.fetchone()
                print(node['id'], node['name'])
        """
        with self.get_cursor(cursor_factory=RealDictCursor) as cursor:
            yield cursor


# 创建全局连接池实例
try:
    db_pool = DatabaseConnectionPool()
except Exception as e:
    logger.error(f"初始化数据库连接池失败: {e}")
    db_pool = None


# ===============================================
# 便捷函数
# ===============================================

def execute_query(query: str, params: tuple = None, fetch_one: bool = False):
    """
    执行查询并返回结果

    Args:
        query: SQL 查询语句
        params: 查询参数
        fetch_one: 是否只返回一条结果

    Returns:
        查询结果（字典列表或单个字典）
    """
    if db_pool is None:
        raise RuntimeError("数据库连接池未初始化")

    with db_pool.get_dict_cursor() as cursor:
        cursor.execute(query, params)
        if fetch_one:
            return cursor.fetchone()
        else:
            return cursor.fetchall()


def execute_non_query(query: str, params: tuple = None) -> int:
    """
    执行非查询语句（INSERT, UPDATE, DELETE）

    Args:
        query: SQL 语句
        params: 参数

    Returns:
        受影响的行数
    """
    if db_pool is None:
        raise RuntimeError("数据库连接池未初始化")

    with db_pool.get_cursor() as cursor:
        cursor.execute(query, params)
        return cursor.rowcount


def test_connection():
    """测试数据库连接"""
    try:
        result = execute_query("SELECT version();", fetch_one=True)
        logger.info(f"✓ 数据库连接测试成功")
        logger.info(f"PostgreSQL 版本: {result['version']}")

        # 测试 PostGIS
        result = execute_query("SELECT PostGIS_Version();", fetch_one=True)
        logger.info(f"PostGIS 版本: {result['postgis_version']}")

        return True
    except Exception as e:
        logger.error(f"✗ 数据库连接测试失败: {e}")
        return False


if __name__ == '__main__':
    # 测试数据库连接
    print("=" * 60)
    print("测试数据库连接")
    print("=" * 60)

    if test_connection():
        print("\n✓ 数据库连接正常")

        # 测试查询
        try:
            # 查询表
            tables = execute_query("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                AND table_type = 'BASE TABLE';
            """)
            print(f"\n数据库中的表: {[t['table_name'] for t in tables]}")
        except Exception as e:
            print(f"\n查询失败: {e}")

        # 关闭连接池
        db_pool.close_all_connections()
    else:
        print("\n✗ 数据库连接失败")
