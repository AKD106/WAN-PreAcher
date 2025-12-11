#!/usr/bin/env python3

import json
import argparse
from pathlib import Path

class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    CYAN = '\033[0;36m'
    NC = '\033[0m'

def log(msg, color=''):
    print(f"{color}{msg}{Colors.NC}")

def main():
    parser = argparse.ArgumentParser(description='Generate user list JSON')
    parser.add_argument('-n', '--num-users', type=int, default=100)
    parser.add_argument('-u', '--usernames', default='/home/WAN/usernames.txt')
    parser.add_argument('-p', '--passwords', default='/home/WAN/passwords.txt')
    parser.add_argument('-o', '--output', required=True)
    args = parser.parse_args()
    
    log(f'Generating {args.num_users} users -> {args.output}', Colors.CYAN)
    
    try:
        with open(args.usernames, 'r', encoding='utf-8', errors='ignore') as f:
            usernames = [line.strip() for line in f if line.strip()]
        with open(args.passwords, 'r', encoding='utf-8', errors='ignore') as f:
            passwords = [line.strip() for line in f if line.strip()]
    except FileNotFoundError as e:
        log(f'✗ Error: {e}', Colors.RED)
        return 1
    
    actual_num = min(args.num_users, len(usernames), len(passwords))
    users = [{'username': usernames[i], 'password': passwords[i]} for i in range(actual_num)]
    
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, 'w') as f:
        json.dump(users, f, indent=2)
    
    log(f'✓ Generated {len(users)} users ({output_path.stat().st_size / 1024:.1f} KB)', Colors.GREEN)
    return 0

if __name__ == '__main__':
    exit(main())
