"""기존 테스트와 공개 샘플을 검증하고 공개 로그에는 집계만 남긴다."""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys

from run import child_environment, run_hidden, verify_source

# 검증은 AI·메일·DB를 호출하지 않으므로 인증을 자식 프로세스에 전달하지 않는다.
SECRETS = ('GEMINI_API_KEY', 'EMAIL_PASSWORD', 'SMTP_PASSWORD', 'SMTP_USER', 'SMTP_SENDER',
           'SUPABASE_URL', 'SUPABASE_SERVICE_ROLE_KEY')
NUTRIENTS = ('kcal', 'carbs_g', 'protein_g', 'fat_g')
SAMPLE_MENU_COUNT = 34


def run_stage(label, command, source, environment, timeout):
    result = run_hidden(command, source, environment, timeout)
    if result.returncode:
        raise ValueError(f'{label}: 실패했다. 비공개 본체의 원시 출력은 공개하지 않는다.')
    print(f'{label}: 통과했다.')
    return result.stdout


def check_tests(source, environment):
    output = run_stage('기존 테스트', [sys.executable, '-m', 'pytest', '-q', '--tb=no', 'tests'],
                       source, environment, 600)
    passed = re.search(r'\b(\d+) passed\b', output)
    skipped = re.search(r'\b(\d+) skipped\b', output)
    if not passed:
        raise ValueError('테스트 통과 개수를 확인하지 못했다.')
    print(f'테스트 집계: {passed.group(1)}개 통과, {skipped.group(1) if skipped else 0}개 생략.')


def is_nutrient(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def check_sample(source, environment):
    run_stage('공개 샘플 재생성', [sys.executable, 'tools/replay_public_example.py',
                                  '--output', 'artifacts/cloud-fixture'], source, environment, 180)
    fixture = source / 'artifacts' / 'cloud-fixture'
    menu = json.loads((fixture / 'menu.json').read_text(encoding='utf-8'))
    nutrition = json.loads((fixture / 'nutrition.json').read_text(encoding='utf-8'))
    foods = []
    for day, estimate in zip(menu['days'], nutrition['days'], strict=True):
        if (day['date'] != estimate['date'] or day['weekday'] != estimate['weekday']
                or day['menus'] != [food['menu_name'] for food in estimate['items']]):
            raise ValueError('샘플의 날짜·메뉴·순서가 원문과 다르다.')
        foods.extend(estimate['items'])
    if menu['always_available'] != [food['menu_name'] for food in nutrition['always_available']]:
        raise ValueError('상시 제공 메뉴가 원문과 다르다.')
    foods.extend(nutrition['always_available'])
    if len(foods) != SAMPLE_MENU_COUNT or not all(is_nutrient(food[key])
                                                  for food in foods for key in NUTRIENTS):
        raise ValueError('공개 샘플의 메뉴 개수 또는 영양값이 다르다.')
    if not (fixture / 'source-menu.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('재생성한 원문 캡처 PNG를 확인하지 못했다.')
    print(f'샘플 집계: 메뉴 {len(foods)}개, 영양값 {len(foods) * len(NUTRIENTS)}개, '
          '원문 캡처 PNG 생성 확인.')


def main():
    parser = argparse.ArgumentParser(description='AI·SMTP 호출 없는 클라우드 검증')
    parser.add_argument('--source', type=Path, required=True)
    source = parser.parse_args().source.resolve()
    environment = child_environment(*SECRETS)
    environment['PYTEST_ADDOPTS'] = ''
    environment['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    verify_source(source, environment)
    print('본체 버전 확인: 통과했다.')
    check_tests(source, environment)
    check_sample(source, environment)
    print('검증을 완료했다. AI 요청·SMTP 인증·메일 발송은 실행하지 않았다.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired):
        print('검증에 실패했다. 비공개 데이터와 원시 오류는 공개 로그에 출력하지 않는다.')
        raise SystemExit(1) from None
