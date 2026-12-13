# 주간 식단 공개 실행 설정

집 PC가 꺼져 있어도 GitHub 표준 Ubuntu 서버가 비공개 본체를 가져와 주간 식단을 수집·정리·메일로 전달한다. 이 공개 저장소에는 실행 설정만 둔다. 본체·SQL·인증·메일·발송 기록은 공개하지 않는다.

## 현재 운영

- 본체는 비공개 `jeon6192/naver-blog-bot`의 `02be31794365e32ec4e8f9ff24d1f57181725148`를 사용한다.
- 실제 블로그 `cbob0803`의 주간 글만 처리하며 메뉴별 가상 1회분 영양을 Free Gemini로 추정한다.
- 기존 운영 수신자 4명의 주소는 비공개 본체의 `weekly_menu/recipients.txt`에 보관한다. 매번 최신 목록만 읽으며 공개 로그에는 개수만 표시한다.
- 한국 시각 매일 16:17과 월요일 11:17에 확인하고, 같은 주 운영 메일은 1회만 보낸다.
- [마지막 본인 확인](https://github.com/jeon6192/naver-weekly-menu-runner/actions/runs/37177491392)은 2026-10-04 13:37 KST에 성공했다. 수신자 1명·메뉴 34개·영양값 136개이며 사용자가 실제 수신을 확인한다.
- [10월 12~16일 운영 발송](https://github.com/jeon6192/naver-weekly-menu-runner/actions/runs/37920789680)은 2026-10-09 19:58 KST에 기존 운영 수신자 4명·메뉴 62개·영양값 248개로 `smtp_accepted`에 성공했다. 실제 받은메일 도착은 별도 확인한다.

- [운영 4명 준비 실행](https://github.com/jeon6192/naver-weekly-menu-runner/actions/runs/37177794660)은 13:43 KST에 `prepared`로 성공했다. 수신자 4명·메뉴 34개·영양값 136개·발송 OFF를 확인했고 추가 메일은 보내지 않았다.

## 예약 근거

[공개 RSS](https://rss.blog.naver.com/cbob0803.xml)에서 일일 10개를 제외한 주간 4개를 실제 원문 표까지 확인했다. 게시 KST는 2026-09-14 월 10:53, 09-17 목 15:10, 09-22 화 15:09, 10-02 금 14:43이다. 요일은 불규칙하므로 주말도 포함해 매일 16:17에 확인한다. 월요일 10:53 당일 게시 사례에 대응해 월요일 11:17을 추가한다. 주 21회에서 8회로 약 62% 줄였으며 실제 메일은 같은 주 식단당 1회다. 16:17 이후 게시하면 다음 날까지 대기할 수 있다. 관측은 4개뿐이라 고정 패턴으로 확정하지 않는다. UTC 예약은 매일 `17 7 * * *`와 월요일 `17 2 * * 1`이며 GitHub 상황에 따라 지연될 수 있다.

## 수신자 추가·삭제

[비공개 수신자 목록](https://github.com/jeon6192/naver-blog-bot/blob/main/weekly_menu/recipients.txt)을 연다. 연필(Edit this file) → 한 줄에 주소 하나를 추가하거나 해당 줄 삭제 → Commit changes로 `main`에 저장한다. 빈 줄과 `#` 설명 줄은 무시한다. 주소 목록은 공개 저장소에 복사하지 않는다.

프로그램 배포·`SOURCE_SHA` 변경·Secret 재등록 없이 다음 예약에서 최신 목록을 읽는다. 이미 그 주 메일을 보냈으면 추가한 수신자는 다음 새 주간 식단부터 받는다. 같은 주를 새 목록으로 재발송하지 않는다. 목록이 비었거나 형식이 잘못되면 발송을 중단하며 기존 Secret으로 되돌려 보내지 않는다.

## 필요한 설정

| 위치 | 이름 | 용도 |
| --- | --- | --- |
| Secrets | `SOURCE_READ_TOKEN` | 비공개 본체 하나의 Contents 읽기 전용 |
| Secrets | `GEMINI_API_KEY` | 확인된 무료 프로젝트 키 |
| Secrets | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | 비공개 발송 기록 서버 설정 |
| Secrets | `SMTP_PASSWORD` | NAVER WORKS 외부 앱 비밀번호 |
| Secrets | `SMTP_USER`, `SMTP_SENDER` | 필요할 때 로그인·발신 주소 지정 |
| Variables | `SOURCE_REPOSITORY`, `SOURCE_SHA` | 본체 저장소와 검토된 40자리 버전 |
| Variables | `GEMINI_FREE_TIER_CONFIRMED` | 해당 키의 무료 프로젝트 확인 후 `true` |
| Variables | `WEEKLY_MENU_HISTORY_RECONCILED` | 기존 발송 이력 보존·대조 후 `true` |
| Variables | `ENABLE_DELIVERY` | 운영 전달 활성화 `true`, 중단 `false` |

## 수동 실행과 결과

두 저장소의 기본 브랜치는 `main`이다. GitHub Actions → 주간 식단 처리 → Run workflow의 기본 실행은 발송하지 않는다. 운영 발송을 체크하면 지정된 운영 목록에 전달한다. 완료된 디자인 실험 옵션은 제거했고 이전 모든 발송 기록은 보존한다.

`prepared`는 준비만 완료, `smtp_accepted`는 SMTP 수락, `already_attempted`는 같은 주의 시도 기록으로 발송 차단, `waiting_for_menu`는 검증된 현주/차주 식단이 아직 없는 상태다. 실제 받은메일 도착은 수신자가 확인한다. `failed_before_data`, `smtp_rejected`, `uncertain`은 기록을 보존하고 자동 재시도하지 않는다. 일부 수신자 거절도 같은 운영 건을 자동 재발송하지 않는다. `STATE` 실패는 원시 응답 없이 `state_error`(예: `NETWORK`, `HTTP_401`, `READY`)와 `state_stage`(예: `READY`, `OBSERVE`, `GET_DELIVERY`)를 함께 표시한다.

## 중단·복구

`ENABLE_DELIVERY=false`와 workflow 비활성화로 중단한다. 이미 제출한 메일은 취소할 수 없다. 기존 기록을 삭제하거나 라벨·새 DB로 바꿔 재발송하지 않는다. Supabase 상태 표는 비공개로 백업하고 복구 시 전체 시도를 대조하기 전 발송을 켜지 않는다. 무료 프로젝트 휴면과 인증 만료도 기록을 초기화하는 방식으로 복구하지 않는다.

공개 저장소는 60일간 저장소 활동이 없으면 예약 워크플로가 자동 비활성화(`disabled_inactivity`)된다. 이를 막으려고 `예약 유지` 워크플로가 한국 시각 매월 1일 09:23(수동 실행도 가능)에 커밋 없이 GitHub API로 `operate.yml`과 자기 자신을 다시 활성화해 타이머를 갱신한다. 권한은 `actions: write`만 쓴다. 사람이 끈 상태(`disabled_manually`)는 발송 중단 수단이므로 건드리지 않아, 위 방법으로 중단한 예약이 저절로 다시 켜지지 않는다. 이미 자동 비활성화됐으면 Actions에서 해당 워크플로를 Enable하거나 `예약 유지`를 수동 실행한다.

공개에는 이 디렉터리의 실행 설정·운영 안내·공통 AI 지침과 진입 파일만 복사한다. 프리뷰·EML·원문·SQL·기록 DB·비공개 소스·과거 Git 이력을 artifact나 로그에 올리지 않는다. 필요한 변경에만 수동 검증을 실행하며 운영마다 전체 테스트를 반복하지 않는다.

[GitHub 실행 서버](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) · [예약 이벤트](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [Gemini 무료 요금](https://ai.google.dev/gemini-api/docs/pricing)

## AI 작업 지침

이 저장소의 공통 정본은 [AGENTS.md](AGENTS.md)다. Codex·Claude Code·Gemini CLI/agy·Kimi Code·Qwen Code의 진입점을 연결했다. [AI 설정 안내](.agents/README.md)에 새 세션과 실제 적재 확인 절차가 있다. 비공개 본체 지침·개인 주소·인증은 공개 지침에 복제하지 않는다.
