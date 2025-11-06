-- ===============================================
-- 最短路径查询系统 - 数据库初始化脚本
-- PostgreSQL 17 + PostGIS 3.5
-- ===============================================

-- 1. 创建数据库（如果不存在）
-- 注意：此命令需要在 postgres 数据库中执行，或者手动创建数据库
CREATE DATABASE shortest_path_db
    WITH
    OWNER = postgres
    ENCODING = 'UTF8'
    LC_COLLATE = 'Chinese (Simplified)_China.936'
    LC_CTYPE = 'Chinese (Simplified)_China.936'
    TABLESPACE = pg_default
    CONNECTION LIMIT = -1;

-- 连接到目标数据库后执行以下命令

-- 2. 启用 PostGIS 扩展
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- 验证 PostGIS 版本
SELECT PostGIS_Full_Version();

-- ===============================================
-- 3. 创建节点表 (nodes)
-- ===============================================
DROP TABLE IF EXISTS edges CASCADE;
DROP TABLE IF EXISTS nodes CASCADE;

CREATE TABLE nodes (
    id SERIAL PRIMARY KEY,
    osm_id BIGINT,                              -- OpenStreetMap ID（如果来自 OSM 数据）
    name VARCHAR(255),                          -- 节点名称
    node_type VARCHAR(50),                      -- 节点类型（路口、景点等）
    geom GEOMETRY(Point, 4326) NOT NULL,        -- 节点坐标（WGS84，经纬度）
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 节点表注释
COMMENT ON TABLE nodes IS '路网节点表，存储所有道路交叉点和关键位置';
COMMENT ON COLUMN nodes.id IS '节点唯一标识';
COMMENT ON COLUMN nodes.osm_id IS 'OpenStreetMap 节点 ID';
COMMENT ON COLUMN nodes.name IS '节点名称或描述';
COMMENT ON COLUMN nodes.geom IS '节点地理坐标（WGS84）';

-- ===============================================
-- 4. 创建边表 (edges)
-- ===============================================
CREATE TABLE edges (
    id SERIAL PRIMARY KEY,
    osm_id BIGINT,                              -- OpenStreetMap Way ID
    name VARCHAR(255),                          -- 道路名称
    start_node_id INTEGER NOT NULL,             -- 起始节点 ID
    end_node_id INTEGER NOT NULL,               -- 终止节点 ID
    length DOUBLE PRECISION NOT NULL,           -- 边长度（米）
    weight DOUBLE PRECISION NOT NULL,           -- 边权重（用于最短路径计算）
    road_type VARCHAR(50),                      -- 道路类型（高速、主干道、支路等）
    oneway BOOLEAN DEFAULT FALSE,               -- 是否单行道
    speed_limit INTEGER,                        -- 限速（km/h）
    is_blocked BOOLEAN DEFAULT FALSE,           -- 是否被封禁（用于不可达路段）
    geom GEOMETRY(LineString, 4326) NOT NULL,   -- 边的几何形状（WGS84）
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- 外键约束
    CONSTRAINT fk_start_node FOREIGN KEY (start_node_id)
        REFERENCES nodes(id) ON DELETE CASCADE,
    CONSTRAINT fk_end_node FOREIGN KEY (end_node_id)
        REFERENCES nodes(id) ON DELETE CASCADE,

    -- 检查约束
    CONSTRAINT check_length_positive CHECK (length > 0),
    CONSTRAINT check_weight_positive CHECK (weight > 0),
    CONSTRAINT check_different_nodes CHECK (start_node_id != end_node_id)
);

-- 边表注释
COMMENT ON TABLE edges IS '路网边表，存储节点之间的连接关系';
COMMENT ON COLUMN edges.id IS '边唯一标识';
COMMENT ON COLUMN edges.start_node_id IS '起始节点 ID';
COMMENT ON COLUMN edges.end_node_id IS '终止节点 ID';
COMMENT ON COLUMN edges.length IS '边的实际长度（米）';
COMMENT ON COLUMN edges.weight IS '路径权重，用于最短路径计算（可以是长度、时间等）';
COMMENT ON COLUMN edges.oneway IS '是否单行道';
COMMENT ON COLUMN edges.is_blocked IS '是否封禁（用于临时封路等场景）';
COMMENT ON COLUMN edges.geom IS '边的地理几何形状（WGS84）';

-- ===============================================
-- 5. 创建索引
-- ===============================================

-- 节点表索引
CREATE INDEX idx_nodes_geom ON nodes USING GIST(geom);         -- 空间索引（用于快速坐标查询）
CREATE INDEX idx_nodes_osm_id ON nodes(osm_id);                -- OSM ID 索引
CREATE INDEX idx_nodes_name ON nodes(name);                    -- 名称索引（用于名称搜索）

-- 边表索引
CREATE INDEX idx_edges_geom ON edges USING GIST(geom);         -- 空间索引
CREATE INDEX idx_edges_start_node ON edges(start_node_id);     -- 起始节点索引（查询出边）
CREATE INDEX idx_edges_end_node ON edges(end_node_id);         -- 终止节点索引（查询入边）
CREATE INDEX idx_edges_osm_id ON edges(osm_id);                -- OSM ID 索引
CREATE INDEX idx_edges_is_blocked ON edges(is_blocked);        -- 封禁状态索引
CREATE INDEX idx_edges_road_type ON edges(road_type);          -- 道路类型索引

-- 复合索引（用于双向查询）
CREATE INDEX idx_edges_nodes_pair ON edges(start_node_id, end_node_id);

-- ===============================================
-- 6. 创建辅助函数
-- ===============================================

-- 函数：计算两点间的实际距离（米）
CREATE OR REPLACE FUNCTION calculate_distance(geom1 GEOMETRY, geom2 GEOMETRY)
RETURNS DOUBLE PRECISION AS $$
BEGIN
    RETURN ST_Distance(geom1::geography, geom2::geography);
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- 函数：查找距离指定坐标最近的节点
CREATE OR REPLACE FUNCTION find_nearest_node(lon DOUBLE PRECISION, lat DOUBLE PRECISION)
RETURNS TABLE(node_id INTEGER, distance DOUBLE PRECISION) AS $$
BEGIN
    RETURN QUERY
    SELECT
        nodes.id,
        ST_Distance(nodes.geom::geography, ST_SetSRID(ST_Point(lon, lat), 4326)::geography) AS dist
    FROM nodes
    ORDER BY nodes.geom <-> ST_SetSRID(ST_Point(lon, lat), 4326)
    LIMIT 1;
END;
$$ LANGUAGE plpgsql STABLE;

-- 函数：获取节点的所有出边（未封禁）
CREATE OR REPLACE FUNCTION get_outgoing_edges(node_id INTEGER)
RETURNS TABLE(
    edge_id INTEGER,
    target_node_id INTEGER,
    weight DOUBLE PRECISION,
    road_name VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        edges.id,
        edges.end_node_id,
        edges.weight,
        edges.name
    FROM edges
    WHERE edges.start_node_id = node_id
      AND edges.is_blocked = FALSE
    ORDER BY edges.weight;
END;
$$ LANGUAGE plpgsql STABLE;

-- ===============================================
-- 7. 创建视图（可选）
-- ===============================================

-- 视图：完整的路网信息（包含起终点坐标）
CREATE OR REPLACE VIEW v_edges_with_coords AS
SELECT
    e.id,
    e.name AS road_name,
    e.start_node_id,
    e.end_node_id,
    n1.name AS start_node_name,
    n2.name AS end_node_name,
    ST_X(n1.geom) AS start_lon,
    ST_Y(n1.geom) AS start_lat,
    ST_X(n2.geom) AS end_lon,
    ST_Y(n2.geom) AS end_lat,
    e.length,
    e.weight,
    e.road_type,
    e.oneway,
    e.is_blocked,
    e.geom
FROM edges e
JOIN nodes n1 ON e.start_node_id = n1.id
JOIN nodes n2 ON e.end_node_id = n2.id;

COMMENT ON VIEW v_edges_with_coords IS '边视图，包含起终点的完整坐标信息';

-- ===============================================
-- 8. 插入测试数据（可选）
-- ===============================================

-- 示例：插入几个测试节点
-- INSERT INTO nodes (name, geom) VALUES
-- ('节点A', ST_SetSRID(ST_Point(121.436, 31.026), 4326)),
-- ('节点B', ST_SetSRID(ST_Point(121.437, 31.027), 4326)),
-- ('节点C', ST_SetSRID(ST_Point(121.438, 31.028), 4326));

-- 示例：插入几条测试边
-- INSERT INTO edges (start_node_id, end_node_id, length, weight, geom) VALUES
-- (1, 2, 100, 100, ST_SetSRID(ST_MakeLine(ST_Point(121.436, 31.026), ST_Point(121.437, 31.027)), 4326)),
-- (2, 3, 150, 150, ST_SetSRID(ST_MakeLine(ST_Point(121.437, 31.027), ST_Point(121.438, 31.028)), 4326));

-- ===============================================
-- 初始化完成
-- ===============================================
SELECT 'Database initialization completed successfully!' AS status;
