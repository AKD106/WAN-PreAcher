#!/bin/bash
set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

CDN_URL="${CDN_URL:-https://localhost:8000}"
ORIGIN_URL="${ORIGIN_URL:-https://localhost:8080}"
NUM_USERS="${NUM_USERS:-100}"
NUM_TESTS="${NUM_TESTS:-100}"

echo -e "${BLUE}============================================================${NC}"
echo -e "${BLUE}          PreAcher Benchmark & Visualization Suite         ${NC}"
echo -e "${BLUE}============================================================${NC}"

echo -e "${YELLOW}[1] Checking if PreAcher servers are running...${NC}"
if curl -k -s --connect-timeout 2 ${CDN_URL} > /dev/null 2>&1; then
    echo -e "${GREEN}✓ CDN server is running${NC}"
else
    echo -e "${RED}✗ CDN server is not running at ${CDN_URL}${NC}"
    exit 1
fi

if curl -k -s --connect-timeout 2 ${ORIGIN_URL} > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Origin server is running${NC}"
else
    echo -e "${RED}✗ Origin server is not running at ${ORIGIN_URL}${NC}"
    exit 1
fi

echo -e "${YELLOW}[2] Checking Python dependencies...${NC}"
PYTHON_CMD="python3.10"
if ! command -v $PYTHON_CMD &> /dev/null; then
    PYTHON_CMD="python3"
fi

if $PYTHON_CMD -c "import aiohttp, matplotlib, numpy; import matplotlib.pyplot" 2>/dev/null; then
    echo -e "${GREEN}✓ All dependencies installed${NC}"
else
    echo -e "${YELLOW}  Installing required packages...${NC}"
    pip3 install --user --upgrade aiohttp matplotlib numpy pillow > /dev/null 2>&1
    echo -e "${GREEN}✓ Dependencies installed successfully${NC}"
fi

echo -e "${YELLOW}[3] Running benchmark...${NC}"
$PYTHON_CMD benchmark_preacher.py --cdn-url "${CDN_URL}" --origin-url "${ORIGIN_URL}" --users ${NUM_USERS} --tests ${NUM_TESTS}

if [ $? -ne 0 ]; then
    echo -e "${RED}✗ Benchmark failed!${NC}"
    exit 1
fi

echo -e "${YELLOW}[4] Generating plots...${NC}"
if [ -f "../plotting/plot_results.py" ]; then
    $PYTHON_CMD ../plotting/plot_results.py --results ../../results/json/benchmark_results.json --plot all
fi

echo -e "${BLUE}============================================================${NC}"
echo -e "${GREEN}[✓] BENCHMARK COMPLETE${NC}"
echo -e "${BLUE}============================================================${NC}"
echo -e "${GREEN}Generated files:${NC}"
echo -e "  ${BLUE}•${NC} results/json/benchmark_results.json"
echo -e "  ${BLUE}•${NC} results/plots/*.png"
echo -e "${BLUE}============================================================${NC}"
