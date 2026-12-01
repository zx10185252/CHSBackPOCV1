# 채널 WAS Docker 실행

Java 17 Spring Boot bootJar를 JRE 이미지에 넣어 실행한다. 임베디드 서버를 사용하며 별도 Tomcat 설치는 필요 없다. Dockerfile은 실행 이미지 전용이다. 소스 빌드·테스트는 이미지 생성 전 수행한다.

## 최초 준비
1. 기존 MariaDB 컨테이너가 실행 중인지 확인한다.
2. `docker inspect chs-mariadb --format '{{json .NetworkSettings.Networks}}'`로 DB 네트워크 이름을 확인한다.
3. `.env.was.example`을 `.env.was`로 복사하고 DB가 속한 네트워크와 채널 계정 비밀번호를 설정한다. `.env.mariadb`의 root 비밀번호를 WAS에 전달하지 않는다.
4. 기존 bootJar를 새 소스로 빌드한다. `./gradlew --no-daemon bootJar`. 테스트는 기존 전용 MariaDB 테스트 절차를 사용하며 실제 업무 DB에 테스트를 실행하지 않는다.

이 Mac의 Gradle 사내 CA 설정이 필요한 경우:

```sh
JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home \
./gradlew --no-daemon \
  -Djavax.net.ssl.trustStoreType=JKS \
  -Djavax.net.ssl.trustStore="$PWD/.gradle/local-trust/cacerts.jks" bootJar
```

## 실행

```sh
docker compose --env-file .env.was -f compose.was.yml up -d --build --wait
docker compose --env-file .env.was -f compose.was.yml ps
curl --fail http://127.0.0.1:8080/api/v1/upbit-lounge/onboarding
```

포트 충돌 시 .env.was의 CHS_HTTP_PORT를 8081 등으로 변경한다. 팀 접속이 필요하면 CHS_BIND_ADDRESS=0.0.0.0으로 명시하고 서버 LAN IP로 접속한다. 초기값은 localhost다.

MariaDB는 외부 네트워크의 기존 컨테이너다. WAS 재기동·삭제는 DB 컨테이너와 볼륨을 삭제하지 않는다. DB가 Compose로 재생성돼도 같은 네트워크 이름과 chs-mariadb DNS를 유지해야 한다. DB 네트워크/컨테이너가 없으면 먼저 기존 DB 실행 절차로 준비한다.

로그: `docker compose --env-file .env.was -f compose.was.yml logs --tail 100 channel-was`
종료: `docker compose --env-file .env.was -f compose.was.yml down`

헬스체크는 기존 온보딩 HTTP 200을 사용하는 liveness다. DB/계정계 준비 상태까지 보장하지 않는다. 현재 코드는 시작 시 DB SQL 초기화를 수행한다. 운영 스키마 변경은 버전별 마이그레이션이 필요하다.

## 자동 배포 연결 시

CI에서 테스트 → bootJar → docker build → 커밋 SHA 태그로 Registry Push. 서버에서는 동일 Compose 파일의 CHS_IMAGE를 Registry 이미지:SHA로 지정한 후 `pull`, `up -d --no-build --wait`를 수행한다. bootJar 경로/버전이 바뀌면 Docker build의 APP_JAR 인수로 지정한다. --build 실행과 Registry 배포(--no-build)는 구분한다.

Docker runtime base/apt 저장소 접근은 이미지 빌드에 필요하다. 사내 도입 시 승인된 내부 base image와 Registry로 대체하며 검증한 digest를 고정한다. 현재 로컬 Mac(ARM64) 이미지와 사내 Linux(AMD64)의 아키텍처가 다를 수 있어 CI 빌드 플랫폼을 맞춰야 한다.

GitHub/GitLab 이벤트·Runner·Registry 설정은 이번 단계에 포함하지 않는다.

## 이 Mac에서 확인된 Docker 키체인 오류

`error getting credentials ... Keychain Error (-67674)`가 발생하면 사용자 Docker 로그인 설정을 변경하지 않고, 공개 이미지 빌드에만 임시 인증 설정을 사용한다. 아래 경로는 Docker 인증정보를 저장하지 않는다.

```sh
mkdir -p /private/tmp/chs-docker-build-config
chmod 700 /private/tmp/chs-docker-build-config
printf '%s\n' '{"auths":{"https://index.docker.io/v1/":{}}}' > /private/tmp/chs-docker-build-config/config.json
DOCKER_CONFIG=/private/tmp/chs-docker-build-config \
DOCKER_HOST=unix:///Users/jiw1018/.orbstack/run/docker.sock \
docker build -t chs-channel-backend:local .
docker compose --env-file .env.was -f compose.was.yml up -d --no-build --wait
```

소켓 경로는 현재 Mac의 OrbStack 경로다. 다른 장비에서는 해당 장비의 Docker 소켓 경로로 바꾼다. 이 방식은 비공개 Registry 배포용 인증을 대체하지 않는다.

## 로컬 기동 검증 결과 (2026-12-01)

- Java 17 `bootJar` 빌드 성공 및 `chs-channel-backend:local` 이미지 생성.
- `chs-poc-was-channel-was-1` healthy, localhost:8080 연결 확인.
- 온보딩 조회 및 `UPBIT-USE-001` 약관 조회 HTTP 200, 기존 MariaDB 연결 확인.
- 약관 샘플의 한글은 DB 저장값 자체에 U+FFFD 대체 문자가 포함되어 있다. 컨테이너 JVM 인코딩은 UTF-8로 확인했다. 기존 DB 데이터를 이 작업에서 덮어쓰지 않았으며, 샘플 데이터 정비는 별도로 필요하다.
- 계정계 연계 호출 및 머지 이벤트 자동 배포는 이번 검증에 포함하지 않았다.
