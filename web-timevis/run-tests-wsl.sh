#!/bin/bash
# WSL 环境中运行测试的脚本

echo "=========================================="
echo "DeepDebugger 集成测试 - WSL 环境"
echo "=========================================="

# 设置颜色
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 检查当前目录
echo -e "\n${YELLOW}当前目录:${NC}"
pwd

# 检查 conda 环境
echo -e "\n${YELLOW}检查 conda 环境:${NC}"
if command -v conda &> /dev/null; then
    echo -e "${GREEN}✓ conda 已安装${NC}"
    conda --version
else
    echo -e "${RED}✗ conda 未安装${NC}"
    exit 1
fi

# 激活 web-visualizer 环境
echo -e "\n${YELLOW}激活 web-visualizer 环境:${NC}"
source ~/miniconda3/etc/profile.d/conda.sh
conda activate web-visualizer

if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ 环境激活成功${NC}"
    echo "Python: $(which python)"
    echo "版本: $(python --version)"
else
    echo -e "${RED}✗ 环境激活失败${NC}"
    exit 1
fi

# 检查后端服务
echo -e "\n${YELLOW}检查后端服务:${NC}"
if curl -s http://localhost:8001/health > /dev/null 2>&1; then
    echo -e "${GREEN}✓ 后端服务正在运行${NC}"
else
    echo -e "${RED}✗ 后端服务未运行${NC}"
    echo -e "${YELLOW}请在另一个终端启动后端服务:${NC}"
    echo "  cd /mnt/d/training-visualizer-main/web-timevis/backend"
    echo "  conda activate web-visualizer"
    echo "  uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload"
    exit 1
fi

# 运行快速检查
echo -e "\n${YELLOW}运行系统检查:${NC}"
python quick-check.py

# 运行演示
echo -e "\n${YELLOW}是否运行功能演示? (y/n)${NC}"
read -p "输入选择: " run_demo

if [ "$run_demo" = "y" ] || [ "$run_demo" = "Y" ]; then
    echo -e "\n${YELLOW}运行功能演示:${NC}"
    python demo-deepdebugger.py
fi

# 运行集成测试
echo -e "\n${YELLOW}是否运行集成测试? (y/n)${NC}"
read -p "输入选择: " run_tests

if [ "$run_tests" = "y" ] || [ "$run_tests" = "Y" ]; then
    echo -e "\n${YELLOW}运行集成测试:${NC}"
    python run-integration-tests.py
fi

echo -e "\n${GREEN}完成！${NC}"
