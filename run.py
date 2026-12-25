"""비공개 실행 출력은 숨기고 고정된 결과 필드만 공개한다."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

SUCCESS_STATUSES = {'prepared', 'smtp_accepted', 'waiting_for_menu'}
STATUSES = SUCCESS_STATUSES | {'already_attempted', 'smtp_rejected', 'uncertain',
                               'failed_before_data', 'failed'}
ERROR_CODES = {'CONFIG', 'STATE', 'COLLECTION', 'NUTRITION', 'RENDER', 'RUNTIME',
               'DEPENDENCIES', 'SUMMARY'}
PREVIOUS_STATUSES = {'attempted', 'smtp_accepted', 'smtp_rejected', 'uncertain',
                     'failed_before_data'}
NUTRITION_ERRORS = {'NETWORK', 'INCOMPLETE', 'JSON', 'REPEATED_MENU', 'MENU_COVERAGE',
                    'MENU_ORDER', 'ENERGY', 'VALIDATION', 'HTTP_400', 'HTTP_401',
                    'HTTP_403', 'HTTP_404', 'HTTP_429', 'HTTP_500', 'HTTP_503', 'HTTP_OTHER',
                    'RESPONSE_SIZE', 'MENU_NAME', 'DAYS', 'NUMBER', 'NOTE', 'CACHE', 'KEY_MISSING'}
COLLECTION_ERRORS = {'VALIDATION', 'SOURCE_REQUEST', 'SOURCE_HTTP', 'SOURCE_DENIED',
                     'RSS_XML', 'RSS_SOURCE', 'RSS_DATE', 'RSS_EMPTY', 'TABLE_BODY',
                     'TABLE_MISSING', 'TABLE_HEADER', 'TABLE_AMBIGUOUS', 'TABLE_GRID',
                     'TABLE_PERIOD', 'TABLE_ROW', 'TABLE_MEAL', 'TABLE_DAY',
                     'INVALID_CANDIDATES', 'NEWER_CANDIDATE'}
COLLECTION_STAGES = {'RSS', 'POST', 'SELECTION'}
STATE_ERRORS = {'VALIDATION', 'URL', 'NETWORK', 'RESPONSE_SIZE', 'JSON', 'FORMAT',
                'READY', 'DUPLICATE', 'RECORD', 'VERIFY', 'HTTP_400', 'HTTP_401',
                'HTTP_403', 'HTTP_404', 'HTTP_406', 'HTTP_409', 'HTTP_429', 'HTTP_500',
                'HTTP_502', 'HTTP_503', 'HTTP_504', 'HTTP_OTHER'}
STATE_STAGES = {'INIT', 'READY', 'OBSERVE', 'GET_DELIVERY', 'GET_ANALYSIS',
                'PUT_ANALYSIS', 'CLAIM', 'COMPLETE'}

# 공개할 수 있는 필드 전부다. 여기 없는 필드는 버리고, 허용 밖의 값은 실행 실패로 처리한다.
COUNT_FIELDS = ('menu_count', 'nutrient_count', 'recipient_count')
FLAG_FIELDS = ('analysis_reused', 'sending_enabled', 'content_changed')
CODE_FIELDS = {
    'status': STATUSES,
    'error_code': ERROR_CODES,
    'previous_status': PREVIOUS_STATUSES,
    'nutrition_error': NUTRITION_ERRORS,
    'collection_error': COLLECTION_ERRORS,
    'collection_cause': COLLECTION_ERRORS,
    'collection_stage': COLLECTION_STAGES,
    'state_error': STATE_ERRORS,
    'state_stage': STATE_STAGES,
}


def child_environment(*secrets):
    """본체에 넘길 환경이다. 읽기 토큰은 본체 다운로드에만 필요해서 항상 뺀다."""
    environment = os.environ.copy()
    for name in ('SOURCE_READ_TOKEN', 'GH_TOKEN', 'GITHUB_TOKEN', 'WEEKLY_MENU_LIVE_TEST',
                 *secrets):
        environment.pop(name, None)
    environment['PYTHONUTF8'] = '1'
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    return environment


def run_hidden(command, source, environment, timeout):
    """본체 폴더에서 실행하고, 출력은 공개 로그로 흘리지 않고 돌려준다."""
    return subprocess.run(command, cwd=source, env=environment, capture_output=True,
                          text=True, encoding='utf-8', errors='replace', timeout=timeout)


def verify_source(source, environment):
    """받은 본체가 검토한 SOURCE_SHA와 같은 커밋인지 확인한다."""
    expected = os.environ.get('SOURCE_SHA', '')
    if re.fullmatch(r'[a-fA-F0-9]{40}', expected) is None:
        raise ValueError('SOURCE_VERSION')
    head = run_hidden(['git', 'rev-parse', 'HEAD'], source, environment, 30)
    if head.returncode or head.stdout.strip().lower() != expected.lower():
        raise ValueError('SOURCE_VERSION')


def read_recipients(path):
    lines = [line.strip() for line in path.read_text(encoding='utf-8-sig').splitlines()]
    addresses = [line for line in lines if line and not line.startswith('#')]
    if not addresses:
        raise ValueError('RECIPIENTS_NOT_READY')
    return ','.join(addresses)


def read_summary(path):
    if not path.is_file() or path.stat().st_size > 8192:
        raise ValueError('SUMMARY_MISSING')
    summary = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(summary, dict) or 'status' not in summary:
        raise ValueError('SUMMARY_INVALID')
    return summary


def public_summary(summary):
    """허용한 필드와 값만 옮긴다."""
    public = {}
    for name in COUNT_FIELDS:
        if name in summary:
            if type(summary[name]) is not int or not 0 <= summary[name] <= 2000:
                raise ValueError('SUMMARY_INVALID')
            public[name] = summary[name]
    for name in FLAG_FIELDS:
        if name in summary:
            if type(summary[name]) is not bool:
                raise ValueError('SUMMARY_INVALID')
            public[name] = summary[name]
    for name, allowed in CODE_FIELDS.items():
        if name in summary:
            if not isinstance(summary[name], str) or summary[name] not in allowed:
                raise ValueError('SUMMARY_INVALID')
            public[name] = summary[name]
    return public


def succeeded(public):
    # 이미 시도한 주는 그때 SMTP가 수락한 경우만 정상이다.
    if public['status'] == 'already_attempted':
        return public.get('previous_status') == 'smtp_accepted'
    return public['status'] in SUCCESS_STATUSES


def main():
    parser = argparse.ArgumentParser(description='공개 로그에는 상태와 개수만 남긴다.')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--recipients-file', type=Path)
    parser.add_argument('--send', action='store_true')
    args = parser.parse_args()
    source = args.source.resolve()
    environment = child_environment()
    verify_source(source, environment)
    if args.recipients_file:
        environment['WEEKLY_MENU_RECIPIENTS'] = read_recipients(args.recipients_file)

    output = source / 'artifacts' / 'cloud-run'
    summary_path = output / 'public-summary.json'
    output.mkdir(parents=True, exist_ok=True)
    # 같은 작업 내 재실행에서 이전 결과를 현재 성공으로 오인하지 않는다.
    summary_path.unlink(missing_ok=True)
    command = [sys.executable, '-m', 'weekly_menu.cloud', '--output', str(output),
               '--summary', str(summary_path)]
    if args.send:
        command.append('--send')
    result = run_hidden(command, source, environment, 600)
    public = public_summary(read_summary(summary_path))
    print(json.dumps(public, ensure_ascii=False, sort_keys=True))
    return 0 if result.returncode == 0 and succeeded(public) else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, TypeError, KeyError, subprocess.TimeoutExpired):
        # 원시 예외·경로·외부 응답·비공개 프로그램 출력을 공개하지 않는다.
        print('{"status":"failed","error_code":"LAUNCHER"}')
        raise SystemExit(1) from None
