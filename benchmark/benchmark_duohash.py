#!/usr/bin/env python3.10
import aiohttp
import asyncio
import time
import json
import statistics
import sys
import argparse
from typing import List, Tuple, Dict
from datetime import datetime
import base64
import os


class DuoHashBenchmark:
    def __init__(self, cdn_url: str = "https://localhost:8000", 
                 origin_url: str = "https://localhost:8080",
                 verify_ssl: bool = False):
        self.cdn_url = cdn_url
        self.origin_url = origin_url
        self.verify_ssl = verify_ssl
        self.results = {
            'registration': [],
            'login_correct': [],
            'login_wrong': [],
            'cdn_rejects': 0,
            'origin_rejects': 0,
            'timestamp': datetime.now().isoformat()
        }
    
    async def generate_mock_minhash(self, password: str) -> str:
        import hashlib
        hash_obj = hashlib.sha256(password.encode())
        return base64.b64encode(hash_obj.digest()).decode()
    
    async def test_registration(self, session: aiohttp.ClientSession, 
                                username: str, password: str) -> Tuple[bool, float, Dict]:
        start = time.time()
        try:
            h = await self.generate_mock_minhash(password)
            M = base64.b64encode(os.urandom(256)).decode()
            data = {"u": username, "h": h, "M": M}
            async with session.post(f'{self.cdn_url}/register', json=data, ssl=self.verify_ssl) as resp:
                total_time = time.time() - start
                success = resp.status == 200
                if not success:
                    error_text = await resp.text()
                    return False, total_time, {
                        'status': resp.status,
                        'error': f'Registration failed: {resp.status}',
                        'error_body': error_text[:200]
                    }
                return success, total_time, {'status': resp.status, 'total_time': total_time}
        except Exception as e:
            return False, time.time() - start, {'error': str(e)}
    
    async def test_login(self, session: aiohttp.ClientSession,
                        username: str, password: str,
                        correct: bool = True) -> Tuple[bool, float, str, Dict]:
        start = time.time()
        test_password = password if correct else f"WRONG_{password}"
        h = await self.generate_mock_minhash(test_password)
        M = base64.b64encode(os.urandom(256)).decode()
        
        try:
            data = {"u": username, "h": h, "M": M}
            async with session.post(f'{self.cdn_url}/login', json=data, ssl=self.verify_ssl) as resp:
                total_time = time.time() - start
                body = await resp.text()
                if resp.status == 200:
                    return True, total_time, "SUCCESS", {
                        'total_time': total_time, 'reject_location': 'NONE'
                    }
                elif resp.status == 403:
                    if "User does not exist" in body or "Incorrect password" in body:
                        location = "CDN_REJECT"
                    else:
                        location = "ORIGIN_REJECT"
                    return False, total_time, location, {
                        'total_time': total_time, 'reject_location': location, 'status': resp.status
                    }
                else:
                    return False, total_time, "ERROR", {'status': resp.status, 'error': body}
        except Exception as e:
            return False, time.time() - start, "EXCEPTION", {'error': str(e)}
    
    async def run_registration_benchmark(self, num_users: int = 100):
        print(f"\n{'='*70}")
        print(f"[1] REGISTRATION BENCHMARK ({num_users} users)")
        print(f"{'='*70}")
        
        connector = aiohttp.TCPConnector(ssl=False, limit=100)
        timeout = aiohttp.ClientTimeout(total=60)
        
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            registration_latencies = []
            for i in range(num_users):
                username = f"user{i}"
                password = f"Password{i}!@#"
                success, latency, details = await self.test_registration(session, username, password)
                if success:
                    registration_latencies.append(latency)
                if (i + 1) % 20 == 0:
                    print(f"  ✓ Registered {i+1}/{num_users} users...")
            
            self.results['registration'] = registration_latencies
            if registration_latencies:
                print(f"\n[✓] Registration Results:")
                print(f"  Success Rate: {len(registration_latencies)}/{num_users}")
                print(f"  Mean: {statistics.mean(registration_latencies)*1000:.2f} ms")
    
    async def run_login_benchmark(self, num_tests: int = 100):
        print(f"\n{'='*70}")
        print(f"[2] LOGIN BENCHMARK - Correct Passwords ({num_tests} tests)")
        print(f"{'='*70}")
        
        connector = aiohttp.TCPConnector(ssl=False, limit=100)
        timeout = aiohttp.ClientTimeout(total=60)
        
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            login_latencies = []
            for i in range(num_tests):
                username = f"user{i % 100}"
                password = f"Password{i % 100}!@#"
                success, latency, location, details = await self.test_login(session, username, password, correct=True)
                if success:
                    login_latencies.append(latency)
                if (i + 1) % 20 == 0:
                    print(f"  ✓ Tested {i+1}/{num_tests} logins...")
            
            self.results['login_correct'] = login_latencies
            if login_latencies:
                print(f"\n[✓] Correct Login Results:")
                print(f"  Success Rate: {len(login_latencies)}/{num_tests}")
                print(f"  Mean: {statistics.mean(login_latencies)*1000:.2f} ms")
    
    async def run_cdn_offload_benchmark(self, num_tests: int = 100):
        print(f"\n{'='*70}")
        print(f"[3] CDN OFFLOAD BENCHMARK - Wrong Passwords ({num_tests} tests)")
        print(f"{'='*70}")
        
        connector = aiohttp.TCPConnector(ssl=False, limit=100)
        timeout = aiohttp.ClientTimeout(total=60)
        
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            cdn_rejects = 0
            origin_rejects = 0
            cdn_latencies = []
            
            for i in range(num_tests):
                username = f"user{i % 100}"
                password = f"WRONG_Password{i}!@#"
                success, latency, location, details = await self.test_login(session, username, password, correct=False)
                if "CDN" in location:
                    cdn_rejects += 1
                    cdn_latencies.append(latency)
                elif location == "ORIGIN_REJECT":
                    origin_rejects += 1
                if (i + 1) % 20 == 0:
                    print(f"  ✓ Tested {i+1}/{num_tests} wrong passwords...")
            
            self.results['login_wrong'] = cdn_latencies
            self.results['cdn_rejects'] = cdn_rejects
            self.results['origin_rejects'] = origin_rejects
            
            total_rejects = cdn_rejects + origin_rejects
            cdn_offload_ratio = cdn_rejects / total_rejects if total_rejects > 0 else 0
            
            print(f"\n[✓] CDN Pre-Authentication Results:")
            print(f"  CDN Rejects: {cdn_rejects} ({cdn_rejects/num_tests*100:.1f}%)")
            print(f"  Origin Rejects: {origin_rejects}")
            print(f"  CDN Offload Ratio: {cdn_offload_ratio*100:.1f}%")
    
    async def run_full_benchmark(self, num_users: int = 100, num_login_tests: int = 100):
        print("\n" + "="*70)
        print(" "*15 + "DuoHash Benchmark Suite")
        print("="*70)
        
        await self.run_registration_benchmark(num_users)
        await self.run_login_benchmark(num_login_tests)
        await self.run_cdn_offload_benchmark(num_login_tests)
        
        print(f"\n{'='*70}")
        print(f"[✓] BENCHMARK COMPLETE")
        print(f"{'='*70}\n")
        self.save_results()
    
    def save_results(self, filename: str = "duohash_benchmark_results.json"):
        output = {
            'metadata': {
                'protocol': 'DuoHash',
                'cdn_url': self.cdn_url,
                'origin_url': self.origin_url,
                'timestamp': self.results['timestamp']
            },
            'registration': {
                'count': len(self.results['registration']),
                'mean_ms': statistics.mean(self.results['registration']) * 1000 if self.results['registration'] else 0,
                'latencies': [l * 1000 for l in self.results['registration']]
            },
            'login_correct': {
                'count': len(self.results['login_correct']),
                'mean_ms': statistics.mean(self.results['login_correct']) * 1000 if self.results['login_correct'] else 0,
                'latencies': [l * 1000 for l in self.results['login_correct']]
            },
            'login_wrong': {
                'count': len(self.results['login_wrong']),
                'mean_ms': statistics.mean(self.results['login_wrong']) * 1000 if self.results['login_wrong'] else 0,
                'latencies': [l * 1000 for l in self.results['login_wrong']]
            },
            'cdn_offload': {
                'cdn_rejects': self.results['cdn_rejects'],
                'origin_rejects': self.results['origin_rejects'],
                'offload_ratio': self.results['cdn_rejects'] / (self.results['cdn_rejects'] + self.results['origin_rejects']) if (self.results['cdn_rejects'] + self.results['origin_rejects']) > 0 else 0
            }
        }
        with open(filename, 'w') as f:
            json.dump(output, f, indent=2)


async def main():
    parser = argparse.ArgumentParser(description='DuoHash Benchmark Suite')
    parser.add_argument('--cdn-url', default='https://localhost:8000')
    parser.add_argument('--origin-url', default='https://localhost:8080')
    parser.add_argument('--users', type=int, default=100)
    parser.add_argument('--tests', type=int, default=100)
    parser.add_argument('--verify-ssl', action='store_true')
    args = parser.parse_args()
    
    benchmark = DuoHashBenchmark(args.cdn_url, args.origin_url, args.verify_ssl)
    try:
        await benchmark.run_full_benchmark(args.users, args.tests)
    except KeyboardInterrupt:
        print("\n[!] Benchmark interrupted")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
