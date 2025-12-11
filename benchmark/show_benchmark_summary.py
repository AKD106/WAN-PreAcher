#!/usr/bin/env python3.12
import json
from pathlib import Path

def display_summary():
    if not Path("../../results/json/prepopulated_benchmark_results.json").exists():
        print("❌ No results found. Run ./run_prepopulated_benchmark.sh first.")
        return
    
    with open("../../results/json/prepopulated_benchmark_results.json", 'r') as f:
        results = json.load(f)
    
    print("╔" + "═" * 68 + "╗")
    print("║" + " " * 20 + "PreAcher Benchmark Summary" + " " * 22 + "║")
    print("╠" + "═" * 68 + "╣")
    print(f"║ Timestamp: {results['timestamp']:<52} ║")
    print(f"║ Total Users: {results['total_users']:<50} ║")
    print("╠" + "═" * 68 + "╣")
    
    config = results['test_configuration']
    print("║ Test Configuration:" + " " * 48 + "║")
    print(f"║   • Correct logins:      {config['correct_logins']:<38} ║")
    print(f"║   • Wrong passwords:     {config['wrong_passwords']:<38} ║")
    print(f"║   • Malicious requests:  {config['malicious_requests']:<38} ║")
    print("╠" + "═" * 68 + "╣")
    
    tests = [
        ("Correct Passwords (Legitimate Users)", results['correct_logins']),
        ("Wrong Passwords (Attackers)", results['wrong_passwords']),
        ("Malicious Requests", results['malicious_requests'])
    ]
    
    for test_name, data in tests:
        print(f"║ {test_name:<66} ║")
        print("║" + "─" * 68 + "║")
        print(f"║   Requests:        {data['total_requests']:<48} ║")
        print(f"║   Successful:      {data['successful']:<48} ║")
        print(f"║   CDN Rejected:    {data['cdn_rejected']:<48} ║")
        print(f"║   Origin Reached:  {data['origin_reached']:<48} ║")
        print(f"║   Mean Latency:    {data['mean_latency_ms']:.2f}ms{' ' * 42} ║")
        print(f"║   Median Latency:  {data['median_latency_ms']:.2f}ms{' ' * 42} ║")
        print(f"║   P95 Latency:     {data['p95_latency_ms']:.2f}ms{' ' * 42} ║")
        print(f"║   P99 Latency:     {data['p99_latency_ms']:.2f}ms{' ' * 42} ║")
        print(f"║   CDN Offload:     {data['cdn_offload_percentage']:.1f}%{' ' * 43} ║")
        print("╠" + "═" * 68 + "╣")
    
    overall = results['overall']
    print("║ Overall Performance" + " " * 49 + "║")
    print("║" + "─" * 68 + "║")
    print(f"║   Total Requests:      {overall['total_requests']:<42} ║")
    print(f"║   CDN Rejected:        {overall['cdn_rejected']:<42} ║")
    print(f"║   Origin Reached:      {overall['origin_reached']:<42} ║")
    print(f"║   CDN Offload Rate:    {overall['cdn_offload_percentage']:.1f}%{' ' * 37} ║")
    print("╚" + "═" * 68 + "╝")
    
    print("\n📊 Key Insights:")
    print(f"   • CDN successfully offloaded {overall['cdn_offload_percentage']:.0f}% of attack traffic")
    print(f"   • Origin only handled {overall['origin_reached']} legitimate requests")
    print(f"   • Mean latency for wrong passwords: {results['wrong_passwords']['mean_latency_ms']:.1f}ms")
    print(f"   • Mean latency for correct logins: {results['correct_logins']['mean_latency_ms']:.1f}ms")

if __name__ == "__main__":
    display_summary()
