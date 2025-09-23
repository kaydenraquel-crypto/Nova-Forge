#!/bin/bash

# Nova Forge E2E Test Suite Runner
# This script runs the comprehensive end-to-end test suite for Nova Forge

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
TEST_ENV="${TEST_ENV:-e2e}"
PARALLEL_WORKERS="${PARALLEL_WORKERS:-2}"
TIMEOUT="${TIMEOUT:-300000}"
RETRIES="${RETRIES:-1}"
BROWSER="${BROWSER:-chromium}"

echo -e "${BLUE}🚀 Starting Nova Forge E2E Test Suite${NC}"
echo "Environment: $TEST_ENV"
echo "Browser: $BROWSER"
echo "Parallel Workers: $PARALLEL_WORKERS"
echo "Timeout: ${TIMEOUT}ms"
echo ""

# Check prerequisites
echo -e "${YELLOW}📋 Checking prerequisites...${NC}"

# Check if Node.js is installed
if ! command -v node &> /dev/null; then
    echo -e "${RED}❌ Node.js is not installed${NC}"
    exit 1
fi

# Check if npm is installed
if ! command -v npm &> /dev/null; then
    echo -e "${RED}❌ npm is not installed${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Prerequisites check passed${NC}"

# Install dependencies if needed
if [ ! -d "node_modules" ]; then
    echo -e "${YELLOW}📦 Installing dependencies...${NC}"
    npm install
fi

# Install Playwright browsers if needed
echo -e "${YELLOW}🌐 Installing Playwright browsers...${NC}"
npx playwright install

# Set up test environment
echo -e "${YELLOW}🔧 Setting up test environment...${NC}"

# Create reports directory
mkdir -p reports/html
mkdir -p reports/json
mkdir -p test-results

# Export environment variables
export NODE_ENV=$TEST_ENV
export PWTEST_HTML_REPORT=reports/html
export PWTEST_OUTPUT_DIR=test-results

# Functions for running test categories
run_workflow_tests() {
    echo -e "${BLUE}🔄 Running User Workflow Tests...${NC}"
    npx playwright test tests/workflows/ \
        --workers=$PARALLEL_WORKERS \
        --timeout=$TIMEOUT \
        --retries=$RETRIES \
        --project=$BROWSER \
        --reporter=html,json,list \
        || return 1
}

run_api_tests() {
    echo -e "${BLUE}🌐 Running API Integration Tests...${NC}"
    npx playwright test tests/api/ \
        --workers=$PARALLEL_WORKERS \
        --timeout=$TIMEOUT \
        --retries=$RETRIES \
        --project=api \
        --reporter=html,json,list \
        || return 1
}

run_database_tests() {
    echo -e "${BLUE}🗄️ Running Database Integration Tests...${NC}"
    npx playwright test tests/database/ \
        --workers=$PARALLEL_WORKERS \
        --timeout=$TIMEOUT \
        --retries=$RETRIES \
        --reporter=html,json,list \
        || return 1
}

run_service_tests() {
    echo -e "${BLUE}🔧 Running Service Integration Tests...${NC}"
    npx playwright test tests/services/ \
        --workers=$PARALLEL_WORKERS \
        --timeout=$TIMEOUT \
        --retries=$RETRIES \
        --reporter=html,json,list \
        || return 1
}

run_performance_tests() {
    echo -e "${BLUE}⚡ Running Performance Tests...${NC}"
    npx playwright test tests/ \
        --grep="@performance" \
        --workers=1 \
        --timeout=600000 \
        --retries=0 \
        --project=performance \
        --reporter=html,json,list \
        || return 1
}

run_security_tests() {
    echo -e "${BLUE}🔒 Running Security Tests...${NC}"
    npx playwright test tests/ \
        --grep="@security" \
        --workers=$PARALLEL_WORKERS \
        --timeout=$TIMEOUT \
        --retries=$RETRIES \
        --project=security \
        --reporter=html,json,list \
        || return 1
}

# Test execution tracking
declare -A test_results
start_time=$(date +%s)

# Run test categories based on arguments
if [ $# -eq 0 ]; then
    # Run all tests if no arguments provided
    echo -e "${YELLOW}Running full test suite...${NC}"

    run_workflow_tests && test_results["workflows"]="PASS" || test_results["workflows"]="FAIL"
    run_api_tests && test_results["api"]="PASS" || test_results["api"]="FAIL"
    run_database_tests && test_results["database"]="PASS" || test_results["database"]="FAIL"
    run_service_tests && test_results["services"]="PASS" || test_results["services"]="FAIL"
    run_performance_tests && test_results["performance"]="PASS" || test_results["performance"]="FAIL"
    run_security_tests && test_results["security"]="PASS" || test_results["security"]="FAIL"
else
    # Run specific test categories
    for category in "$@"; do
        case $category in
            workflows)
                run_workflow_tests && test_results["workflows"]="PASS" || test_results["workflows"]="FAIL"
                ;;
            api)
                run_api_tests && test_results["api"]="PASS" || test_results["api"]="FAIL"
                ;;
            database)
                run_database_tests && test_results["database"]="PASS" || test_results["database"]="FAIL"
                ;;
            services)
                run_service_tests && test_results["services"]="PASS" || test_results["services"]="FAIL"
                ;;
            performance)
                run_performance_tests && test_results["performance"]="PASS" || test_results["performance"]="FAIL"
                ;;
            security)
                run_security_tests && test_results["security"]="PASS" || test_results["security"]="FAIL"
                ;;
            *)
                echo -e "${RED}❌ Unknown test category: $category${NC}"
                echo "Available categories: workflows, api, database, services, performance, security"
                exit 1
                ;;
        esac
    done
fi

end_time=$(date +%s)
duration=$((end_time - start_time))

# Generate summary report
echo ""
echo -e "${BLUE}📊 Test Execution Summary${NC}"
echo "======================================="
echo "Total Duration: ${duration}s"
echo ""

overall_status="PASS"
for category in "${!test_results[@]}"; do
    status="${test_results[$category]}"
    if [ "$status" = "PASS" ]; then
        echo -e "${GREEN}✅ $category: $status${NC}"
    else
        echo -e "${RED}❌ $category: $status${NC}"
        overall_status="FAIL"
    fi
done

echo ""
echo "======================================="

if [ "$overall_status" = "PASS" ]; then
    echo -e "${GREEN}🎉 All test categories passed!${NC}"
    echo -e "${GREEN}View detailed results: reports/html/index.html${NC}"
    exit 0
else
    echo -e "${RED}💥 Some test categories failed!${NC}"
    echo -e "${YELLOW}View detailed results: reports/html/index.html${NC}"
    exit 1
fi