"""
配置管理模块
从环境变量加载配置信息
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path)


class Config:
    """配置类，管理所有配置项"""

    # 数据库配置
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', 5432))
    DB_NAME = os.getenv('DB_NAME', 'shortest_path_db')
    DB_USER = os.getenv('DB_USER', 'postgres')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')

    # 数据库连接字符串
    @property
    def DATABASE_URL(self) -> str:
        """返回数据库连接 URL"""
        return f"postgresql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    # 日志配置
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE = os.getenv('LOG_FILE', 'logs/app.log')

    # 图缓存配置
    ENABLE_GRAPH_CACHE = os.getenv('ENABLE_GRAPH_CACHE', 'True').lower() == 'true'
    CACHE_REFRESH_INTERVAL = int(os.getenv('CACHE_REFRESH_INTERVAL', 3600))

    # 算法配置
    DEFAULT_ALGORITHM = os.getenv('DEFAULT_ALGORITHM', 'networkx')
    COORDINATE_SEARCH_RADIUS = float(os.getenv('COORDINATE_SEARCH_RADIUS', 0.001))

    @classmethod
    def validate(cls):
        """验证必需的配置项"""
        if not cls.DB_PASSWORD:
            raise ValueError("DB_PASSWORD 未设置，请在 .env 文件中配置数据库密码")

        if cls.DEFAULT_ALGORITHM not in ['networkx', 'custom']:
            raise ValueError(f"无效的算法类型: {cls.DEFAULT_ALGORITHM}，必须是 'networkx' 或 'custom'")

        return True


# 创建全局配置实例
config = Config()


if __name__ == '__main__':
    # 测试配置加载
    try:
        config.validate()
        print("配置加载成功！")
        print(f"数据库: {config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}")
        print(f"用户: {config.DB_USER}")
        print(f"默认算法: {config.DEFAULT_ALGORITHM}")
        print(f"图缓存: {'启用' if config.ENABLE_GRAPH_CACHE else '禁用'}")
    except ValueError as e:
        print(f"配置错误: {e}")
