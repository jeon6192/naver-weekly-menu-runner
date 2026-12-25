# 주간 식단 공개 실행 설정

GitHub Actions가 매일 네이버 블로그 `cbob0803`의 주간 식단 글을 확인하고, 새 주 식단이 올라오면 메뉴별 영양 추정을 붙여 메일로 한 번 보낸다. 집 PC가 꺼져 있어도 돌아간다.

이 공개 저장소에는 예약과 실행 순서만 둔다. 프로그램은 비공개 저장소 `jeon6192/naver-blog-bot`(아래에서 본체)에 있고, 여기에는 수신자 주소·인증값·메일·발송 기록을 올리지 않는다.

## 실행 흐름

1. 한국 시각 매일 16:17과 월요일 11:17에 `주간 식단 처리`가 시작된다. GitHub 상황에 따라 늦게 시작할 수 있다.
2. 변수 `SOURCE_SHA`가 가리키는 본체 커밋과, 본체 `main`의 최신 수신자 목록을 받는다.
3. 본체가 식단을 수집하고 무료 Gemini로 메뉴별 가상 1회분 영양을 추정한 뒤 메일을 보낸다. 같은 주 식단은 한 번만 보낸다.
4. 공개 로그에는 상태·개수·참/거짓·오류 코드만 한 줄로 남긴다. 본체의 원래 출력은 숨긴다.

지금 쓰는 본체 버전은 `SOURCE_SHA` 변수나 최근 실행의 `본체와 실행 환경 준비` 로그에서 확인한다. 배포 절차는 본체의 `docs/operations.md`, 지난 발송과 변경 이력은 `docs/history.md`에 있다.

## 파일

| 위치 | 역할 |
| --- | --- |
| `.github/workflows/operate.yml` | `주간 식단 처리`: 예약·수동 운영 실행 |
| `.github/workflows/validate.yml` | `주간 식단 검증`: 메일·AI·DB 없이 본체 시험과 예시 메일 만들기를 확인(수동). 배포 전 커밋도 `source_sha`에 넣어 확인할 수 있다 |
| `.github/workflows/keepalive.yml` | `예약 유지`: 예약이 자동으로 꺼지지 않게 매월 갱신 |
| `.github/actions/prepare-source/` | 운영과 검증이 함께 쓰는 본체·Python·Chromium 준비 단계 |
| `AGENTS.md` | AI 작업 규칙의 정본. 도구별 연결 방법은 [.agents/README.md](.agents/README.md)에 있다 |

실행 코드는 여기에 두지 않는다. 워크플로는 본체의 `weekly_menu.public_run`(운영)과 `tools.public_check`(검증)를 부르고, 공개해도 되는 결과만 거르는 일도 본체가 한다.

## 설정

저장소 Settings → Secrets and variables → Actions에 둔다.

| 종류 | 이름 | 용도 |
| --- | --- | --- |
| Secret | `SOURCE_READ_TOKEN` | 본체 저장소 하나의 Contents 읽기 전용 토큰 |
| Secret | `GEMINI_API_KEY` | 무료 프로젝트로 확인한 키 |
| Secret | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | 비공개 발송 기록 서버 |
| Secret | `SMTP_PASSWORD` | NAVER WORKS 외부 앱 비밀번호 |
| Secret | `SMTP_USER`, `SMTP_SENDER` | 로그인·발신 주소를 따로 지정할 때만 |
| Variable | `SOURCE_REPOSITORY` | 본체 저장소. `jeon6192/naver-blog-bot`만 허용한다 |
| Variable | `SOURCE_SHA` | 검토를 마친 본체 커밋 40자리 |
| Variable | `GEMINI_FREE_TIER_CONFIRMED` | 무료 프로젝트 키임을 확인했으면 `true` |
| Variable | `WEEKLY_MENU_HISTORY_RECONCILED` | 기존 발송 기록과 대조를 마쳤으면 `true` |
| Variable | `ENABLE_DELIVERY` | 발송을 켜면 `true`, 멈추면 `false` |

## 수신자 추가·삭제

1. [비공개 수신자 목록](https://github.com/jeon6192/naver-blog-bot/blob/main/config/recipients.txt)을 열고 연필(Edit this file)을 누른다.
2. 한 줄에 주소 하나씩 추가하거나 지운다. 빈 줄과 `#`으로 시작하는 줄은 무시한다.
3. Commit changes로 `main`에 저장한다.

다음 예약부터 새 목록을 쓴다. 배포나 `SOURCE_SHA`·Secret 변경은 필요 없다. 그 주 메일이 이미 나갔으면 추가한 사람은 다음 주 식단부터 받는다. 목록이 비었거나 형식이 틀리면 발송하지 않고 실패로 끝난다.

## 수동 실행

Actions → 주간 식단 처리 → Run workflow를 누른다. 기본값은 발송하지 않는 준비 실행이다. `운영 수신자에게 발송`을 체크하면 실제 수신자 전원에게 메일이 나가고, 보낸 메일은 취소할 수 없다.

## 결과 읽기

`주간 식단 처리` 단계 로그의 `status`를 본다.

| `status` | 뜻 | 실행 결과 |
| --- | --- | --- |
| `prepared` | 발송 없이 준비만 마쳤다 | 성공 |
| `smtp_accepted` | 메일 서버가 받았다. 받은메일함 도착은 수신자가 확인한다 | 성공 |
| `waiting_for_menu` | 이번 주나 다음 주 식단 글이 아직 없다 | 성공 |
| `already_attempted` | 같은 주를 이미 시도해서 보내지 않았다 | 이전 시도(`previous_status`)가 `smtp_accepted`면 성공, 아니면 실패 |
| `failed_before_data`, `smtp_rejected`, `uncertain` | 발송이 실패했거나 결과를 확신할 수 없다. 자동으로 다시 보내지 않는다 | 실패 |
| `failed` | 처리 도중 멈췄다. `error_code`를 본다 | 실패 |

`error_code`별로 함께 나오는 항목은 이렇다.

| `error_code` | 멈춘 곳 | 자세한 항목 |
| --- | --- | --- |
| `COLLECTION` | 블로그 수집·표 읽기 | `collection_error`, `collection_cause`, `collection_stage` |
| `NUTRITION` | Gemini 영양 추정 | `nutrition_error` |
| `STATE` | 발송 기록 서버 | `state_error`(예: `NETWORK`, `HTTP_401`), `state_stage`(예: `OBSERVE`, `GET_DELIVERY`) |
| `RENDER` | 원문 캡처 | 없음 |
| `CONFIG`, `DEPENDENCIES`, `RUNTIME`, `SUMMARY` | 본체의 설정·설치·실행·결과 저장 | 없음 |
| `LAUNCHER` | 본체의 공개용 진입점. 본체 버전 불일치, 빈 수신자 목록, 제한 시간 초과, 허용하지 않은 결과 값 | 없음 |

`state_stage`가 `COMPLETE`이거나 `error_code`가 `SUMMARY`·`LAUNCHER`면 메일이 이미 나간 뒤에 멈췄을 수도 있다. 이때는 받은메일함과 Supabase의 발송 기록을 먼저 확인한다.

본체가 시작하다 죽으면 결과 줄 없이 실패로 끝난다. 원시 오류는 공개 로그에 남기지 않으므로 `주간 식단 검증`이나 로컬에서 같은 커밋을 돌려 원인을 찾는다. 본체를 실행하기 전에 멈추면 JSON 대신 `CONFIG_NOT_READY`(본체 설정), `OPERATIONS_NOT_READY`(무료 키 확인), `DELIVERY_NOT_ENABLED`(발송 설정)만 남는다.

## 중단과 복구

- **중단:** `ENABLE_DELIVERY`를 `false`로 바꾸고 `주간 식단 처리` 워크플로를 Disable한다.
- **본체 되돌리기:** `SOURCE_SHA`를 이전 커밋으로 바꾼다. 2026년 12월 25일 구조 변경보다 앞선 커밋은 파일 위치와 진입점이 달라서 이것만 바꾸면 실패한다. 이 저장소를 `8cec009`로, 본체 `main`의 수신자 목록을 `weekly_menu/recipients.txt`로 함께 되돌린다.
- **발송 기록:** 지우거나, 새 DB·새 라벨로 바꿔 같은 주를 다시 보내지 않는다. Supabase가 휴면이거나 인증이 만료됐을 때도 기록을 초기화하지 않는다.
- **DB 복구:** 상태 표를 비공개로 백업해 둔다. 복구했으면 마지막 백업 뒤의 시도를 모두 대조하기 전까지 발송을 켜지 않는다.

공개 저장소는 60일 동안 활동이 없으면 GitHub가 예약을 끈다(`disabled_inactivity`). `예약 유지`가 매월 1일 09:23에 커밋 없이 `operate.yml`과 자기 자신을 다시 활성화해서 이를 막는다. 사람이 끈 워크플로(`disabled_manually`)는 건드리지 않으므로 중단한 예약이 저절로 켜지지 않는다. 이미 자동으로 꺼졌으면 Actions에서 해당 워크플로를 Enable하거나 `예약 유지`를 수동 실행한다.

## 예약 시각의 근거

2026년 9~10월 [공개 RSS](https://rss.blog.naver.com/cbob0803.xml)의 주간 글 4개는 월 10:53, 목 15:10, 화 15:09, 금 14:43에 올라왔다. 요일이 일정하지 않아 주말까지 매일 16:17에 확인하고, 월요일 오전 게시에 맞춰 월요일 11:17을 더했다. 16:17 뒤에 올라온 글은 다음 날 처리한다. 관측이 4개뿐이라 고정된 패턴으로 보지 않는다.

예약은 UTC로 적는다: 매일 `17 7 * * *`, 월요일 `17 2 * * 1`.

참고: [GitHub 실행 서버](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) · [예약 이벤트](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [Gemini 요금](https://ai.google.dev/gemini-api/docs/pricing)
