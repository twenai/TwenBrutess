#!/usr/bin/env python3
"""
Non-destructive SQL Injection Detector (read-only)
Usage: python3 sqli_detector.py <target_url> [-o report.txt]

This script is intended for authorized testing only. It sends benign payloads
and looks for differences in responses or SQL error signatures.
"""
import requests
import sys
import time
import argparse
import re
from urllib.parse import urljoin, urlparse, parse_qs, urlencode

SQL_ERRORS = [
    'you have an error in your sql syntax',
    'warning: mysql',
    'unclosed quotation mark',
    'sql syntax;',
    'sqlstate',
    'mysql_fetch',
    'pg_query(',
    'syntax error at or near',
    'odbc',
    'pdoexception',
    'native client',
]

COMMON_ENDPOINTS = [
    '/?id=1',
    '/?page=1',
    '/?search=test',
    '/index.php?id=1',
    '/product.php?id=1'
]

PAYLOADS = [
    ('baseline', '1'),
    ("single_quote", "1'"),
    ("double_quote", '1"'),
    ("or_true", "1 OR 1=1"),
    ("or_true_str", "' OR '1'='1"),
]

HEADERS = {
    'User-Agent': 'TwenBrutes-SQLi-Detector/1.0'
}


def check_sql_errors(text):
    t = text.lower()
    for sig in SQL_ERRORS:
        if sig in t:
            return sig
    return None


def normalize_url(base, endpoint):
    # If endpoint is absolute, return as-is; else join
    if endpoint.startswith('http'):
        return endpoint
    return urljoin(base, endpoint)


def replace_param_value(url):
    # Replace last parameter value with placeholder 1
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if not qs:
        return url
    # take first param and set to 1
    for k in qs:
        qs[k] = ['1']
        break
    new_q = urlencode(qs, doseq=True)
    return parsed._replace(query=new_q).geturl()


def run_test(target, endpoints, pause=1):
    results = []
    session = requests.Session()
    session.headers.update(HEADERS)

    for ep in endpoints:
        url = normalize_url(target, ep)
        url = replace_param_value(url)
        print(f"Testing endpoint: {url}")

        baseline_resp = None
        try:
            baseline_resp = session.get(url, timeout=10)
        except Exception as e:
            results.append({'endpoint': url, 'error': f'baseline request failed: {e}'})
            continue

        baseline_len = len(baseline_resp.text or '')
        baseline_status = baseline_resp.status_code
        baseline_sample = (baseline_resp.text or '')[:200]

        endpoint_result = {
            'endpoint': url,
            'baseline_status': baseline_status,
            'baseline_len': baseline_len,
            'tests': []
        }

        for name, payload in PAYLOADS[1:]:
            # construct test url by replacing value of first param
            parsed = urlparse(url)
            qs = parse_qs(parsed.query)
            if not qs:
                test_url = url
            else:
                first = list(qs.keys())[0]
                qs[first] = [payload]
                new_q = urlencode(qs, doseq=True)
                test_url = parsed._replace(query=new_q).geturl()

            try:
                resp = session.get(test_url, timeout=10)
                status = resp.status_code
                body = resp.text or ''
                length = len(body)
                sample = body[:200]

                sql_err = check_sql_errors(body)

                diff_len = abs(length - baseline_len)

                indication = False
                reasons = []
                if status != baseline_status:
                    indication = True
                    reasons.append(f"status changed {baseline_status}->{status}")
                if diff_len > 100:
                    indication = True
                    reasons.append(f"content length changed by {diff_len} bytes")
                if sql_err:
                    indication = True
                    reasons.append(f"sql error signature: {sql_err}")

                endpoint_result['tests'].append({
                    'name': name,
                    'payload': payload,
                    'status': status,
                    'length': length,
                    'diff_len': diff_len,
                    'sql_error': sql_err,
                    'indication': indication,
                    'reasons': reasons,
                })

            except Exception as e:
                endpoint_result['tests'].append({'name': name, 'error': str(e)})

            time.sleep(pause)

        results.append(endpoint_result)
        time.sleep(pause)

    return results


def save_report(results, outpath):
    now = time.strftime('%Y-%m-%d %H:%M:%S')
    with open(outpath, 'w') as f:
        f.write(f"Non-destructive SQLi Detection Report\nTarget scanned at: {now}\n\n")
        for r in results:
            f.write(f"Endpoint: {r.get('endpoint')}\n")
            if 'error' in r:
                f.write(f"  Error: {r['error']}\n\n")
                continue
            f.write(f"  Baseline status: {r['baseline_status']}  len: {r['baseline_len']}\n")
            for t in r['tests']:
                if 'error' in t:
                    f.write(f"    Test {t['name']}: ERROR {t['error']}\n")
                    continue
                f.write(f"    Test {t['name']}: payload={t['payload']} status={t['status']} len={t['length']} diff={t['diff_len']} indication={t['indication']}\n")
                if t['reasons']:
                    f.write(f"      Reasons: {', '.join(t['reasons'])}\n")
            f.write('\n')

    print(f"Report saved to {outpath}")


def main():
    parser = argparse.ArgumentParser(description='Non-destructive SQLi detector')
    parser.add_argument('target', help='Target base URL (e.g. https://example.com)')
    parser.add_argument('-o', '--out', default='sqli_report.txt', help='Output report file')
    parser.add_argument('--endpoints', help='Comma-separated endpoints to test (optional)')
    args = parser.parse_args()

    target = args.target
    endpoints = COMMON_ENDPOINTS
    if args.endpoints:
        endpoints = [e.strip() for e in args.endpoints.split(',')]

    results = run_test(target, endpoints)
    save_report(results, args.out)

if __name__ == '__main__':
    main()
