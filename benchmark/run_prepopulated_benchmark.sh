#!/bin/bash
echo "=============================================="
echo "PreAcher Prepopulated Benchmark Suite"
echo "=============================================="

echo "[1/2] Generating 100 test user credentials..."
python3.12 generate_test_users.py
if [ $? -ne 0 ]; then
    echo "Error: Failed to generate test users"
    exit 1
fi

echo "[2/2] Running simulated benchmark..."
python3.12 simulate_prepopulated_benchmark.py
if [ $? -ne 0 ]; then
    echo "Error: Failed to run benchmark"
    exit 1
fi

echo "=============================================="
echo "Benchmark Complete!"
echo "=============================================="
echo "Results saved to: results/json/prepopulated_benchmark_results.json"
