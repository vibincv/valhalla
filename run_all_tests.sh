#!/bin/bash
# Master Test Runner - Linux/Mac/WSL
# Runs all Valhalla test suites

set -e

echo "============================================================================"
echo "          VALHALLA TRAFFIC SYSTEM - TEST RUNNER (Bash)                     "
echo "============================================================================"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Check if services are running
echo -e "${BLUE}Checking services...${NC}"
if ! docker-compose ps | grep -q "Up"; then
    echo -e "${RED}Error: Services are not running!${NC}"
    echo -e "${YELLOW}Start services first: docker-compose --profile traffic up -d${NC}"
    exit 1
fi

echo -e "${GREEN}Services are running${NC}\n"

# Run tests based on argument
case "${1}" in
    --quick)
        echo -e "${BLUE}Running quick test only...${NC}\n"
        python quick_test.py
        ;;
    --full)
        echo -e "${BLUE}Running comprehensive test suite only...${NC}\n"
        python test_all_services.py
        ;;
    *)
        echo -e "${BLUE}Running all test suites...${NC}\n"
        python run_all_tests.py
        ;;
esac

exit_code=$?

if [ $exit_code -eq 0 ]; then
    echo -e "\n${GREEN}All tests passed!${NC}"
else
    echo -e "\n${RED}Some tests failed (exit code: $exit_code)${NC}"
fi

exit $exit_code
