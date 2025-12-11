#!/usr/bin/env node

import fs from 'fs/promises';
import https from 'https';
import crypto from 'crypto';
import { argv } from 'process';

const config = {
  numUsers: 100,
  usernamesFile: '/home/akshat/WAN/usernames.txt',
  passwordsFile: '/home/akshat/WAN/passwords.txt',
  cdnUrl: 'https://localhost:8000',
  outputFile: null,
  concurrent: 10,
  verbose: false
};

const colors = { reset: '\x1b[0m', red: '\x1b[31m', green: '\x1b[32m', yellow: '\x1b[33m', cyan: '\x1b[36m' };
const log = (msg, color = '') => console.log(`${color}${msg}${colors.reset}`);

for (let i = 2; i < argv.length; i++) {
  const arg = argv[i];
  if (arg === '-n' || arg === '--num-users') config.numUsers = parseInt(argv[++i]);
  else if (arg === '-u' || arg === '--usernames') config.usernamesFile = argv[++i];
  else if (arg === '-p' || arg === '--passwords') config.passwordsFile = argv[++i];
  else if (arg === '--cdn-url') config.cdnUrl = argv[++i];
  else if (arg === '-o' || arg === '--output') config.outputFile = argv[++i];
  else if (arg === '-c' || arg === '--concurrent') config.concurrent = parseInt(argv[++i]);
  else if (arg === '-v' || arg === '--verbose') config.verbose = true;
}

function generateMockCryptoData() {
  const rand = (n) => crypto.randomBytes(n).toString('hex');
  return {
    alpha_primed: rand(32),
    encrypted_password: rand(64),
    env_u_p: rand(32),
    pub_u_p: rand(32)
  };
}

function httpsPost(url, data) {
  return new Promise((resolve, reject) => {
    const urlObj = new URL(url);
    const postData = JSON.stringify(data);
    const options = {
      hostname: urlObj.hostname,
      port: urlObj.port || 443,
      path: urlObj.pathname,
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(postData) },
      rejectUnauthorized: false
    };
    const req = https.request(options, (res) => {
      let body = '';
      res.on('data', (chunk) => body += chunk);
      res.on('end', () => {
        try {
          resolve({ status: res.statusCode, json: JSON.parse(body) });
        } catch (e) {
          resolve({ status: res.statusCode, json: null });
        }
      });
    });
    req.on('error', reject);
    req.write(postData);
    req.end();
  });
}

async function registerUser(username, password) {
  const start = Date.now();
  const crypto = generateMockCryptoData();
  try {
    const p1 = await httpsPost(`${config.cdnUrl}/register`, { s: 'h', u: username, a_p: crypto.alpha_primed });
    if (p1.status !== 200) throw new Error(`Phase1: ${p1.status}`);
    
    const p2 = await httpsPost(`${config.cdnUrl}/register`, {
      s: 'r', u: username, c: p1.json?.c || '', M: crypto.encrypted_password,
      envU_p: crypto.env_u_p, pubU_p: crypto.pub_u_p
    });
    if (p2.status !== 200) throw new Error(`Phase2: ${p2.status}`);
    
    return { success: true, username, password, time_ms: Date.now() - start };
  } catch (error) {
    return { success: false, username, password, error: error.message };
  }
}

async function readLines(path) {
  const content = await fs.readFile(path, 'utf-8');
  return content.trim().split('\n').map(l => l.trim()).filter(l => l);
}

async function batchProcess(tasks, concurrency) {
  const results = [], executing = [];
  for (const task of tasks) {
    const p = task().then(r => { executing.splice(executing.indexOf(p), 1); return r; });
    results.push(p);
    executing.push(p);
    if (executing.length >= concurrency) await Promise.race(executing);
  }
  return Promise.all(results);
}

async function main() {
  log(`\nRegistering ${config.numUsers} users to ${config.cdnUrl}`, colors.cyan);
  
  const usernames = await readLines(config.usernamesFile);
  const passwords = await readLines(config.passwordsFile);
  const n = Math.min(config.numUsers, usernames.length, passwords.length);
  const users = Array.from({ length: n }, (_, i) => ({ username: usernames[i], password: passwords[i] }));
  
  const start = Date.now();
  let success = 0, fail = 0;
  
  const tasks = users.map(u => async () => {
    const r = await registerUser(u.username, u.password);
    if (r.success) {
      success++;
      if (config.verbose || success % 10 === 0) log(`  ✓ ${success}/${n}`, colors.green);
    } else {
      fail++;
      log(`  ✗ ${u.username}: ${r.error}`, colors.red);
    }
    return r;
  });
  
  const results = await batchProcess(tasks, config.concurrent);
  const time = Date.now() - start;
  
  log(`\n✓ ${success}/${n} registered (${(time/1000).toFixed(1)}s, ${(time/n).toFixed(0)}ms avg)`, 
    fail > 0 ? colors.yellow : colors.green);
  
  if (config.outputFile) {
    await fs.writeFile(config.outputFile, JSON.stringify({
      timestamp: new Date().toISOString(),
      summary: { total: n, successful: success, failed: fail },
      users: results.filter(r => r.success).map(r => ({ username: r.username, password: r.password }))
    }, null, 2));
    log(`Saved to ${config.outputFile}`, colors.cyan);
  }
  
  process.exit(fail > 0 ? 1 : 0);
}

main().catch(err => { log(`✗ ${err.message}`, colors.red); process.exit(1); });
