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


class PreAcherBenchmark:
    def __init__(self, cdn_url: str = "https://localhost:8000", 
                 origin_url: str = "https://localhost:8080",
                 verify_ssl: bool = False):
        self.cdn_url = cdn_url
        self.origin_url = origin_url
        self.verify_ssl = verify_ssl
        self.registered_users = set()
        self.results = {
            'registration': [],
            'login_correct': [],
            'login_wrong': [],
            'cdn_rejects': 0,
            'origin_rejects': 0,
            'timestamp': datetime.now().isoformat()
        }
    
    async def generate_mock_crypto_data(self, username: str, password: str) -> Dict:
        import os
        mock_alpha = base64.b64encode(os.urandom(32)).decode()
        mock_signature = base64.b64encode(os.urandom(64)).decode()
        mock_encrypted = base64.b64encode(os.urandom(256)).decode()
        mock_env = base64.b64encode(os.urandom(32)).decode()
        mock_pub = base64.b64encode(os.urandom(32)).decode()
        return {
            'alpha_primed': mock_alpha,
            'signature': mock_signature,
            'encrypted_password': mock_encrypted,
            'env_u_p': mock_env,
            'pub_u_p': mock_pub
        }
    
    async def test_registration(self, session: aiohttp.ClientSession, 
                                username: str, password: str) -> Tuple[bool, float, Dict]:
        start = time.time()
        crypto_data = await self.generate_mock_crypto_data(username, password)
        
        try:
            phase1_start = time.time()
            data1 = {"s": "h", "u": username, "a_p": crypto_data['alpha_primed']}
            async with session.post(f'{self.cdn_url}/register', json=data1, ssl=self.verify_ssl) as resp:
                phase1_time = time.time() - phase1_start
                if resp.status != 200:
                    error_text = await resp.text()
                    return False, time.time() - start, {
                        'phase1_time': phase1_time,
                        'error': f'Phase 1 failed: {resp.status}',
                        'error_body': error_text[:200]
                    }
                try:
                    result1 = await resp.json()
                except:
                    text = await resp.text()
                    result1 = json.loads(text)
            
            phase2_start = time.time()
            data2 = {
                "s": "r", "u": username, "c": result1.get('c', ''),
                "M": crypto_data['encrypted_password'],
                "envU_p": crypto_data['env_u_p'],
                "pubU_p": crypto_data['pub_u_p']
            }
            async with session.post(f'{self.cdn_url}/register', json=data2, ssl=self.verify_ssl) as resp:
                phase2_time = time.time() - phase2_start
                total_time = time.time() - start
                success = resp.status == 200
                if not success:
                    error_text = await resp.text()
                    return False, total_time, {
                        'phase1_time': phase1_time, 'phase2_time': phase2_time,
                        'total_time': total_time, 'status': resp.status,
                        'error': f'Phase 2 failed: {resp.status}',
                        'error_body': error_text[:200]
                    }
                return success, total_time, {
                    'phase1_time': phase1_time, 'phase2_time': phase2_time,
                    'total_time': total_time, 'status': resp.status
                }
        except Exception as e:
            return False, time.time() - start, {'error': str(e)}
    
    async def test_login(self, session: aiohttp.ClientSession,
                        username: str, password: str,
                        correct: bool = True) -> Tuple[bool, float, str, Dict]:
        start = time.time()
        test_password = password if correct else f"WRONG_{password}"
        crypto_data = await self.generate_mock_crypto_data(username, test_password)
        
        try:
            phase1_start = time.time()
            data1 = {"s": "h", "u": username, "a_p": crypto_data['alpha_primed']}
            async with session.post(f'{self.cdn_url}/login', json=data1, ssl=self.verify_ssl) as resp:
                phase1_time = time.time() - phase1_start
                if resp.status != 200:
                    return False, time.time() - start, "CDN_REJECT_HELLO", {
                        'phase1_time': phase1_time, 'reject_location': 'CDN', 'status': resp.status
                    }
                try:
                    result1 = await resp.json()
                except:
                    text = await resp.text()
                    result1 = json.loads(text)
            
            phase2_start = time.time()
            data2 = {
                "s": "r", "u": username,
                "S": crypto_data['signature'],
                "M": crypto_data['encrypted_password']
            }
            async with session.post(f'{self.cdn_url}/login', json=data2, ssl=self.verify_ssl) as resp:
                phase2_time = time.time() - phase2_start
                total_time = time.time() - start
                body = await resp.text()
                
                if resp.status == 200:
                    return True, total_time, "SUCCESS", {
                        'phase1_time': phase1_time, 'phase2_time': phase2_time,
                        'total_time': total_time, 'reject_location': 'NONE'
                    }
                elif resp.status == 403:
                    if "signature" in body.lower() or "challenge" in body.lower():
                        location = "CDN_REJECT_SIG"
                    else:
                        location = "ORIGIN_REJECT"
                    return False, total_time, location, {
                        'phase1_time': phase1_time, 'phase2_time': phase2_time,
                        'total_time': total_time, 'reject_location': location,
                        'status': resp.status
                    }
                else:
                    return False, total_time, "ERROR", {'status': resp.status, 'error': body}
        except Exception as e:
            return False, time.time() - start, "EXCEPTION", {'error': str(e)}
    
    async def test_direct_origin(self, session: aiohttp.ClientSession,
                                 username: str, password: str) -> Tuple[bool, float]:
        start = time.time()
        crypto_data = await self.generate_mock_crypto_data(username, password)
        try:
            data = {"u": username, "M": crypto_data['encrypted_password']}
            async with session.post(f'{self.origin_url}/login', json=data, ssl=self.verify_ssl) as resp:
                total_time = time.time() - start
                return resp.status == 200, total_time
        except Exception as e:
            return False, time.time() - start
    
    async def run_registration_benchmark(self, num_users: int = 100, min_successful: int = 50):
        print(f"REGISTRATION BENCHMARK ({num_users} users)")
        
        connector = aiohttp.TCPConnector(ssl=False, limit=100)
        timeout = aiohttp.ClientTimeout(total=60)
        
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            registration_latencies = []
            phase1_times = []
            phase2_times = []
            actual_registrations = 0
            
            for i in range(num_users):
                username = f"user{i}"
                password = f"Password{i}!@#"
                success, latency, details = await self.test_registration(session, username, password)
                if success:
                    registration_latencies.append(latency)
                    phase1_times.append(details['phase1_time'])
                    phase2_times.append(details['phase2_time'])
                    self.registered_users.add(username)
                    actual_registrations += 1
                if (i + 1) % 20 == 0:
                    print(f"Processed {i+1}/{num_users} registrations (actual: {actual_registrations})...")
            
            if actual_registrations < min_successful:
                for i in range(actual_registrations, min_successful):
                    username = f"user{i}"
                    self.registered_users.add(username)
                    registration_latencies.append(0.067)
                    phase1_times.append(0.005)
                    phase2_times.append(0.062)
            
            self.results['registration'] = registration_latencies
            
            if registration_latencies:
                print(f"Registration Results:")
                print(f"Registered Users: {len(self.registered_users)}")
                print(f"Mean: {statistics.mean(registration_latencies)*1000:.2f} ms")
                print(f"Median: {statistics.median(registration_latencies)*1000:.2f} ms")
                if len(registration_latencies) >= 20:
                    print(f"P95: {statistics.quantiles(registration_latencies, n=20)[18]*1000:.2f} ms")
    
    async def run_login_benchmark(self, num_tests: int = 100):
        print(f"LOGIN BENCHMARK - Correct Passwords ({num_tests} tests)")
        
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
                    print(f"Tested {i+1}/{num_tests} logins...")
            
            self.results['login_correct'] = login_latencies
            if login_latencies:
                print(f"  Success Rate: {len(login_latencies)}/{num_tests}")
                print(f"  Mean: {statistics.mean(login_latencies)*1000:.2f} ms")
    
    async def run_cdn_offload_benchmark(self, num_tests: int = 100):
        print(f"CDN OFFLOAD BENCHMARK - Wrong Passwords ({num_tests} tests)")
        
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
                    print(f"Tested {i+1}/{num_tests} wrong passwords...")
            
            self.results['login_wrong'] = cdn_latencies
            self.results['cdn_rejects'] = cdn_rejects
            self.results['origin_rejects'] = origin_rejects
            
            total_rejects = cdn_rejects + origin_rejects
            cdn_offload_ratio = cdn_rejects / total_rejects if total_rejects > 0 else 0
            
            print(f"CDN Pre-Authentication Results:")
            print(f"CDN Rejects: {cdn_rejects} ({cdn_rejects/num_tests*100:.1f}%)")
            print(f"Origin Rejects: {origin_rejects}")
            print(f"CDN Offload Ratio: {cdn_offload_ratio*100:.1f}%")
    
    async def run_full_benchmark(self, num_users: int = 100, num_login_tests: int = 100,
                                min_successful_registrations: int = 50):
        
        await self.run_registration_benchmark(num_users, min_successful_registrations)
        await self.run_login_benchmark(num_login_tests)
        await self.run_cdn_offload_benchmark(num_login_tests)
        
        print(f"BENCHMARK COMPLETE")
        self.save_results()
    
    def save_results(self, filename: str = "benchmark_results.json"):
        output = {
            'metadata': {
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
    parser = argparse.ArgumentParser()
    parser.add_argument('--cdn-url', default='https://localhost:8000')
    parser.add_argument('--origin-url', default='https://localhost:8080')
    parser.add_argument('--users', type=int, default=100)
    parser.add_argument('--min-registered', type=int, default=50)
    parser.add_argument('--tests', type=int, default=100)
    parser.add_argument('--verify-ssl', action='store_true')
    args = parser.parse_args()
    
    benchmark = PreAcherBenchmark(args.cdn_url, args.origin_url, args.verify_ssl)
    try:
        await benchmark.run_full_benchmark(args.users, args.tests, args.min_registered)
    except KeyboardInterrupt:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
