# GitHub 머지 후 채널 WAS 자동 배포

## 동작

```text
PR 생성/수정 → GitHub-hosted Ubuntu → 전용 MariaDB 테스트 → PR 검사 결과
                                  ↓ main에 머지 (push 이벤트)
GitHub Actions → 현재 Mac의 배포 Runner → 전용 MariaDB 테스트 → bootJar
              → 커밋 SHA 태그 Docker 이미지 → WAS 교체 → HTTP·DB 조회 확인
                                                      └ 실패: 이전 WAS 이미지로 복구
```

워크플로: `.github/workflows/channel-was.yml`. 현재 원격은 `zx10185252/CHSBackPOCV1`, 배포 브랜치는 `main`이다. `push: main`은 PR 머지와 main 직접 push를 모두 포함한다. main의 수동 Run workflow도 지원한다. PR 검증에는 GitHub-hosted Runner만 사용하며, 배포 Mac에서는 main의 push/수동 실행만 처리한다. 외부 PR 코드를 배포 Runner에서 실행하는 `pull_request_target`은 사용하지 않는다.

현재는 **배포 Mac에서 빌드하고 같은 Mac의 Docker로 실행**한다. Registry, SSH 공개 포트, 웹훅 수신 서버가 필요 없다. Runner가 GitHub에 outbound HTTPS로 접속한다. Runner는 저장소의 Actions 설정에 등록해야 하며 워크플로 파일만으로 설치되지는 않는다. GitHub 인증·등록 전에는 자동 배포가 활성화되지 않는다.

## 배포 호스트 구성 (현재 Mac)

호스트 전용 루트: `/Users/jiw1018/Documents/Codex/deploy/chs-channel`

| 위치 | 용도 |
| --- | --- |
| `.env.was` | WAS의 채널 DB 접속 환경. 원본 프로젝트와 별개로 복사해 보관 |
| `runner.env` | JDK 17, Docker socket/context, Gradle truststore 설정 |
| `trust/cacerts.jks` | 현 Mac의 사내 CA용 Gradle truststore |
| `docker-config/` | 키체인 오류를 피하기 위한 공개 이미지용 설정·CLI plugin 경로 |
| `runner-location.txt` | Runner 실행 폴더 경로 (`/Users/jiw1018/.local/share/chs-actions-runner`) |
| `state/` | 배포 잠금, 활성/이전 Compose, release.json |
| `tools/` | 공식 GitHub CLI 등 최초 구성 도구 |

DB 비밀번호와 runner.env는 GitHub secrets에 업로드하지 않는다. checkout 밖에 있으므로 `actions/checkout`의 clean으로 지워지지 않는다. 프로젝트 `.env.was` 변경이 호스트 복사본에 자동 반영되지는 않는다. DB 비밀번호 변경 시 배포 호스트의 `.env.was`도 함께 변경한다.

저장소 변수 `CHS_DEPLOY_HOME`으로 위 루트를 지정할 수 있다. 미등록 시 `$HOME/Documents/Codex/deploy/chs-channel`을 사용한다. Runner 계정에 Docker 접근 권한, Python 3, JDK 17이 필요하다. 현재 runner.env는 이 Mac 경로를 사용하므로 새 공용 서버에서는 해당 장비의 경로로 수정한다.

## 최초 Runner 등록

현재 Mac에는 CLI 인증과 공식 Runner 파일을 준비했다. Codex 도구 실행 환경은 `getdomainname()` 시스템 조회가 EPERM으로 차단되어 Runner 등록이 실패한다. 최초 등록/서비스 시작은 Mac의 일반 Terminal에서 다음 명령을 실행한다. 새 브라우저 로그인이나 토큰 복사는 필요 없다.

```sh
bash /Users/jiw1018/GitHub/CHSBackPOCV1/scripts/register-runner-macos.sh
```

이 스크립트는 이미 인증한 GitHub CLI로 일회성 Runner 토큰을 발급받아 등록하고 로그인 사용자 서비스를 설치한다. 등록 후 실제 Idle/배포 성공은 별도로 확인한다.

다른 장비에서 수동 구성할 경우:

1. GitHub 저장소 → Settings → Actions → Runners → New self-hosted runner.
2. macOS / ARM64를 선택한다. 이미 검증해 내려받은 `/Users/jiw1018/.local/share/chs-actions-runner`에서 해당 화면의 등록 토큰으로 설정한다. 등록 토큰은 채팅/소스에 저장하지 않는다.
3. 이름은 `chs-channel-poc-mac`, 추가 라벨은 **`chs-channel-deploy`**, work 폴더는 `_work`로 등록한다. `self-hosted`, `macOS`, `ARM64` 기본 라벨을 유지한다.
4. 이 Mac의 TLS 환경은 `NODE_EXTRA_CA_CERTS=/opt/homebrew/etc/ca-certificates/cert.pem`을 Runner 시작 환경에도 적용한다.
5. `./svc.sh install`, `./svc.sh start`, `./svc.sh status`로 로그인 사용자 서비스로 등록한다. 서비스 설치가 막히면 먼저 `./run.sh`로 동작을 확인한다.
6. GitHub에 Runner가 **Idle**로 보이는지 확인한 뒤 워크플로를 main에 반영한다.
7. Actions의 실행 로그와 호스트 `state/release.json`, WAS healthy를 함께 확인한다.

Mac이 잠자기/종료 상태이거나 OrbStack이 꺼져 있으면 배포되지 않고 작업이 대기·실패한다. 공용 서버에서도 Runner와 컨테이너 엔진의 상시 실행이 필요하다. 현재 저장소는 공개 저장소이므로 main 변경 권한과 PR 검토를 관리하고, 배포 Runner에는 다른 프로젝트 업무용 비밀정보를 보관하지 않는다. main 브랜치 보호·필수 PR 검사는 별도 GitHub 설정이다.

## 실행 스크립트

- `scripts/ci-test.py`: 무작위 이름의 임시 MariaDB 컨테이너 + 랜덤 localhost 포트로 테스트한다. 종료 시 해당 컨테이너와 익명 볼륨만 삭제한다. chs-mariadb/업무 DB는 사용하지 않는다.
- `scripts/pipeline.sh build`: 위 테스트, bootJar, `chs-channel-backend:<40자리 commit SHA>` 빌드.
- `scripts/pipeline.sh deploy`: 배포 호스트의 `.env.was`를 이용해 WAS 교체.
- `scripts/deploy-was.py`: 동시 실행 잠금, 이미지 확인, Compose 교체, health + 콘솔/온보딩/약관 조회 확인. 실패 시 이전 컨테이너의 **이미지 ID**와 Compose로 복구한다. 복구 성공 여부와 무관하게 실패 배포는 실패로 반환한다.

동시 배포는 Actions concurrency와 호스트 파일 잠금으로 직렬화한다. 빌드 전후에 main SHA를 재확인하여 뒤처진 실행을 건너뛴다. 마지막 SHA 확인 직후 새 main 변경이 도착하면 진행 중인 배포를 완료한 뒤 후속 실행이 최신 버전을 배포한다.

단일 WAS 컨테이너 교체 방식이라 짧은 중단이 생길 수 있다. 무중단 배포는 향후 프록시/이중 WAS 구성이 필요하다. 롤백은 이미지·Compose를 복구하며 **DB 스키마·데이터는 되돌리지 않는다**. DB 변경은 이전 버전과 호환되는 마이그레이션으로 별도 관리해야 한다. 디스크 공간 확보를 위해 이미지를 정리할 때 활성/이전 이미지 ID를 지우지 않는다.

## 로컬 검증 결과 (2026-12-01)

- 임시 MariaDB로 애플리케이션 테스트 16개 통과. 매 실행 새 DB에 대해 테스트를 재실행하도록 Gradle의 test up-to-date 재사용을 해제했다.
- 배포/복구 단위 테스트 3개 및 actionlint 검증 통과.
- 실제 WAS 이미지 교체 및 HTTP/DB 조회 확인. 상태 검사를 의도적으로 실패시킨 실제 배포에서 이전 이미지로 복구되고 배포 명령은 실패로 종료되는 것까지 확인했다.
- 이 Mac은 Documents 상위 디렉터리 열거가 지연되어 Runner 실행 폴더를 홈 아래 `.local/share/chs-actions-runner`로 분리했다. 배포 상태와 비밀정보는 기존 배포 루트에 유지한다.

## 수동 복구

먼저 `state/release.json`의 `previous.image`와 `previous-compose.yml`이 있는지 확인한다. 현재 디렉터리의 Python 배포 스크립트에 이전 이미지 ID와 이전 Compose 경로를 전달한다.

```sh
source /Users/jiw1018/Documents/Codex/deploy/chs-channel/runner.env
python3 scripts/deploy-was.py \
  --image 'sha256:실제_이전_이미지_ID' \
  --compose-file /Users/jiw1018/Documents/Codex/deploy/chs-channel/state/previous-compose.yml \
  --env-file /Users/jiw1018/Documents/Codex/deploy/chs-channel/.env.was \
  --state-dir /Users/jiw1018/Documents/Codex/deploy/chs-channel/state
```

## GitLab 전환

| 구분 | 현재 GitHub | 향후 GitLab |
| --- | --- | --- |
| 파이프라인 | `.github/workflows/channel-was.yml` | `.gitlab-ci.yml` |
| 실행 프로그램 | GitHub Actions Runner | GitLab Runner (shell executor 등) |
| 요청 검증 | pull_request 이벤트 | merge request pipeline |
| 배포 조건 | main push / workflow_dispatch | main 브랜치 pipeline / web 실행 |
| Runner 선택 | runs-on labels | runner tags |
| 동시 배포 제한 | concurrency | resource_group |
| 배포 호스트 설정 | repository vars + 호스트 파일 | CI/CD variables + 호스트 파일 |
| 코드·Docker·배포/복구 | `scripts/*`, Dockerfile, Compose | 같은 파일 재사용 |

즉 Runner와 파이프라인 선언/인증을 교체하면 된다. Spring Boot 코드나 Docker 실행 구조를 바꿀 필요는 없다. Linux 공용 서버로 이동하면 JDK·Docker·소켓·네트워크·바인딩과 Runner 태그를 해당 환경에 맞춘다. 빌드 서버와 실행 서버를 분리할 때에는 Registry에 SHA 태그 이미지를 올리고 실행 서버에서 pull하는 단계가 추가된다.

공식 참고: [GitHub Runner 추가](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners), [macOS 서비스](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/configure-the-application?platform=mac), [GitLab resource_group](https://docs.gitlab.com/ci/resource_groups/).
