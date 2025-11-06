#!/bin/bash

echo "🚀 启动Web GIS路径规划演示系统"
echo "=================================="

# 检查后端服务状态
echo "📡 检查后端服务..."
if curl -s http://localhost:3001/health > /dev/null 2>&1; then
    echo "✅ 后端服务已运行在 http://localhost:3001"
else
    echo "❌ 后端服务未运行，请先启动："
    echo "   cd test_backend && node server.js"
    exit 1
fi

# 检查前端文件
echo "🌐 检查前端文件..."
if [ -f "index.html" ]; then
    echo "✅ 前端文件已准备就绪"
else
    echo "❌ 找不到index.html文件"
    exit 1
fi

echo ""
echo "🎯 演示说明："
echo "1. 后端服务：http://localhost:3001"
echo "2. 前端应用：打开 index.html 文件"
echo "3. 测试路径：天安门 → 国贸 (点击地图选择起点和终点)"
echo ""
echo "💡 使用提示："
echo "   - 第一次点击地图选择起点（绿色标记）"
echo "   - 第二次点击地图选择终点（红色标记）"
echo "   - 系统会自动计算并显示最短路径"
echo "   - 可以拖拽标记调整位置，路径会实时更新"
echo ""
echo "🔗 有用的链接："
echo "   - 后端健康检查: http://localhost:3001/health"
echo "   - 路网信息: http://localhost:3001/network-info"
echo "   - 测试路径: http://localhost:3001/test-path?from=1&to=16"
echo ""
echo "📍 推荐测试路径（北京地区）："
echo "   - 天安门 → 国贸"
echo "   - 王府井 → 中关村"
echo "   - 西单 → 望京"
echo ""
echo "🌍 现在可以在浏览器中打开 index.html 开始使用！"