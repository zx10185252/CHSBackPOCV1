# CHSBackPOCV1

채널 백엔드 PRD를 Spring Boot 코드로 옮기는 첫 번째 POC입니다. 참조 기능은 가상의 채널 요청 접수·조회입니다. `RECEIVED`는 로컬 DB에 접수 기록이 저장됐다는 뜻입니다.

## 시작하기

JDK 17, Spring Boot 4.1.2, Gradle Wrapper 8.14.7를 사용합니다. 첫 빌드에는 Gradle 배포본과 Maven 의존성을 받을 수 있는 네트워크가 필요합니다. MariaDB 11.8을 사용하며 OrbStack의 chs-mariadb 컨테이너가 실행 중이어야 합니다. MariaDB JDBC 드라이버는 Spring Boot BOM으로 관리하며, 현재 빌드에서 3.5.10이 적용됩니다. Spring Framework 7.0.10은 Boot 4.1.2의 BOM으로 관리하며, Boot 4의 Web MVC·RestClient 모듈과 Jackson 3를 사용합니다.

```sh
docker compose --env-file .env.mariadb -f compose.mariadb.yml up -d
python3 scripts/test-mariadb.py
./gradlew bootRun
```

프로젝트 루트에서 실행하면 Git 제외 파일 .env.mariadb를 읽어 chs_poc / chs_app으로 연결합니다. 다른 위치에서는 MARIADB_JDBC_URL·MARIADB_USER·MARIADB_PASSWORD를 환경변수로 지정합니다. 비밀번호는 소스에 넣지 않습니다. Gradle 인증서 오류는 아래 로컬 빌드 환경 안내를 참고합니다. 빌드된 JAR은 다음처럼 실행합니다.

```sh
java -jar build/libs/CHSBackPOCV1-0.1.0-SNAPSHOT.jar
```

기본 주소는 `http://127.0.0.1:8080`입니다. 포트가 사용 중이면 `SERVER_PORT=8081 ./gradlew bootRun`으로 실행합니다. 기본 JDBC URL은 `jdbc:mariadb://127.0.0.1:3306/chs_poc`입니다. 실행 시 MariaDB DDL과 샘플 약관을 초기화하며, 기존 행을 덮어쓰지 않습니다.

## 예제 REST 계약

| 예제 PRD ID | API | 요청 | 성공 | 검수 기준 |
| --- | --- | --- | --- | --- |
| REQ-001 | `POST /api/v1/channel-requests` | `{"subject":"POC 채널 요청"}` | `201 Created`, `Location` 및 응답 DTO | 공백 또는 120자 초과 제목은 `400`. 정상 접수는 DB에 저장 |
| REQ-002 | `GET /api/v1/channel-requests/{id}` | 경로의 UUID | `200 OK` 및 응답 DTO | 존재하지 않는 UUID는 `404`, UUID 형식 오류는 `400` |

```sh
curl -i http://127.0.0.1:8080/api/v1/channel-requests \
  -H 'Content-Type: application/json' \
  --data '{"subject":"POC 채널 요청"}'
# POST 응답의 Location 헤더 값을 대입해 조회합니다.
location="/api/v1/channel-requests/여기에-응답-UUID"
curl -i "http://127.0.0.1:8080${location}"
```

성공 응답은 `id`(UUID), `subject`, `status`, `createdAt`(ISO 8601 UTC) 필드를 사용합니다. 오류는 Spring MVC의 Problem Details 형식을 사용합니다.

## 코드 구조

```text
JSON → Controller → Service → DBIO → MariaDB
       요청·응답 DTO    업무 규칙       SQL·행 매핑
```

| 위치 | 역할 |
| --- | --- |
| `controller/` | 경로, HTTP 상태, 요청 객체 검증, JSON 응답 |
| `dto/` | 외부 공개 요청·응답 계약. Java record와 Bean Validation 사용 |
| `service/` | 업무 규칙, 트랜잭션 경계와 DTO 매핑 |
| `dbio/` | JdbcClient 바인딩 SQL과 DB 행 매핑. 외부 API DTO와 DB 행을 분리 |
| `src/main/resources/db/mariadb/schema.sql` | InnoDB 테이블·제약 및 샘플 약관 초기화 |
| `ChannelRequestApiTest` | API → Service → DBIO → 실제 MariaDB 통합 검증 |

## 다음 프로젝트에 전달할 기준

1. PRDMaker에서 확정한 채널 백엔드 PRD의 문서 버전과 요구사항 ID를 코드 생성 입력으로 넘깁니다. 각 API에는 메서드·경로, DTO 필드와 필수 여부, 정상·오류 응답, 검수 기준을 명시합니다.
2. PRD에 정의된 업무 정책을 Service에 배치하고, 계정계 연계가 있으면 전문 ID·버전, 필드 매핑, 오류 코드와 타임아웃 정책을 확인한 뒤 전용 연계 모듈을 추가합니다. 누락된 계약은 확인 질문으로 남깁니다.
3. 테이블 변경은 키·제약, 저장 필드, 트랜잭션 범위와 함께 검토합니다. 현재 `CREATE TABLE IF NOT EXISTS`는 새 파일을 준비하는 용도입니다. 스키마가 진화하면 버전별 마이그레이션을 도입합니다.
4. 코드 생성 결과에 `요구사항 ID → API → DBIO/테이블 → 테스트` 매핑을 남기고 `python3 scripts/test-mariadb.py`로 전용 테스트 DB에서 검증합니다. 주석에는 계약이나 데이터 변환의 이유처럼 코드만으로 알기 어려운 결정을 적습니다.

이 버전은 채널 백엔드 참조 프로젝트입니다. PRD에서 코드 자동 생성, 운영 EIMS 연결과 실제 거래 로직은 후속 단계입니다.

## 계정계 HTTP와 EIMS 샘플

채널 API의 요청·응답은 `dto/`의 `ProductInquiryRequest`와 `ProductInquiryResponse`입니다. 계정계 HTTP 전문은 `integration/core/vo/`의 `CoreProductInquiryVo`로 정의합니다. 서비스에서 채널 DTO와 내부 조회 결과를 매핑하고, 외부 클라이언트에서 전문 VO를 구성·검증합니다.

```text
채널 JSON → Controller DTO → Service → CoreProductClient → 전문 VO → 계정계 HTTP
```

| 항목 | 샘플 계약 |
| --- | --- |
| 전문 | `CHS-CORE-001` v1.0, 상품 기본정보 조회 |
| 채널 API | `POST /api/v1/core/product-inquiries` |
| 계정계 HTTP | `POST /core/v1/product-inquiries`, JSON |
| 헤더 | `messageId`, `version`, 요청마다 새로 발급한 UUID `requestId`. 계정계가 응답에서 그대로 반환 |
| 본문 | 요청 `productCode`, 성공 응답 `productCode`·`productName` |
| 결과 | 전문 `0000` → 채널 200, `1001` → 404. HTTP 실패·계약 불일치 → 502, 타임아웃 → 504 |

[샘플 EIMS 등록 초안](docs/eims/CHS-CORE-001-v1.0.json)에 필드·결과 코드·요청 및 응답 예시가 있습니다. 전문 ID, 형식과 코드값은 POC에서 정한 예시입니다. 실제 연동에서는 승인된 EIMS 계약과 버전을 소스 생성 입력으로 받고, 전문 VO·클라이언트·계약 테스트를 같은 변경에서 반영합니다. 현재 채널 런타임은 계정계에 직접 요청합니다.

`CORE_BASE_URL` 기본값은 `http://127.0.0.1:8091`입니다. `CORE_CONNECT_TIMEOUT_MS`와 `CORE_READ_TIMEOUT_MS`로 타임아웃을 조정합니다. 요청은 계약상 조회이며 DB에 별도로 저장하지 않습니다.

계정계 샘플 서버 없이 검증하려면 `python3 scripts/test-mariadb.py ./gradlew --no-daemon test --tests '*CoreProductInquiryApiTest'`를 실행합니다. 테스트가 로컬 HTTP 스텁을 띄우고 실제 전송 JSON, 응답 DTO 매핑과 오류 처리를 확인합니다. 별도 계정계 서버를 띄웠다면 `CORE_BASE_URL`을 지정해 채널을 실행하고 아래 요청을 보냅니다.

```sh
curl -i http://127.0.0.1:8080/api/v1/core/product-inquiries \
  -H 'Content-Type: application/json' \
  --data '{"productCode":"SAMPLE-DEPOSIT"}'
```

## MariaDB 전환 완료

SQLite 런타임 의존성과 PRAGMA를 제거하고 MariaDB를 기본 DB로 사용합니다. DBIO는 JDBC 파라미터 바인딩 구조를 유지합니다. UTC 시각은 기존 API와 같은 ISO 8601 문자열로 저장합니다. 약관의 현재 버전 1개 제약은 generated column과 UNIQUE로, 동의 문서 버전은 FK로 보장합니다.

테스트는 `python3 scripts/test-mariadb.py`가 별도 DB·계정을 만들고 종료 시 제거합니다. 일반 chs_poc/eims_poc 데이터에 테스트를 쓰지 않습니다. 직접 Gradle test를 실행하려면 TEST_DB_URL·TEST_DB_USER·TEST_DB_PASSWORD를 지정해야 하며 앱 DB로 자동 대체되지 않습니다.

기존 SQLite는 그대로 보존합니다. MariaDB 초기화 후 `python3 scripts/migrate-sqlite-to-mariadb.py chsback-poc.sqlite3`로 기존 행을 복사할 수 있습니다. 동일 행은 건너뛰며 충돌하는 ID·내용은 덮어쓰지 않고 중단합니다. 이번 전환에서 기존 접수 데이터 1건을 복사했습니다.

현재 schema.sql은 POC의 최초 초기화용입니다. 기존 테이블 구조 변경에는 버전별 마이그레이션을 도입해야 하며 CREATE TABLE IF NOT EXISTS가 기존 구조를 갱신하지는 않습니다.

## 온보딩 PRD 계약 검토

[Figma 근거 기반 PRD](docs/prd/upbit-onboarding/source-prd.md)와 [순차 계약 검토 기록](docs/prd/upbit-onboarding/contract-review.md)을 기준으로 온보딩 계약을 구체화합니다. 최초 조회 API는 임시 시간 분기로 구현되어 있으며, 수익 사례 및 실제 로그인 세션 연계는 후속 단계입니다. 새 세션에서는 계약 검토 기록의 현재 단계와 결정 ID부터 이어갑니다.

### 온보딩 최초 진입 POC API

```sh
curl -i http://127.0.0.1:8080/api/v1/upbit-lounge/onboarding
```

요청 입력 없이 서버의 현재 분이 짝수이면 `{"nextStep":"INFO02"}`, 홀수이면 `{"nextStep":"MAIN"}`을 HTTP 200으로 반환합니다. 프론트가 응답을 읽고 해당 화면으로 이동합니다. 기본 시간대는 Asia/Seoul이며 `ONBOARDING_POC_ZONE`으로 변경할 수 있습니다. 응답은 `Cache-Control: no-store`입니다.

이 판정은 로그인 세션이 없는 동안의 POC 대체 구현입니다. 향후 서버 세션의 고객정보로 판정하도록 OnboardingService를 교체합니다. 현재 수익 사례·DB 저장·계정계 호출은 없으며, INFO02는 수익 사례 없이 온보딩 안내02로 진입한다는 뜻입니다.

## BS02 약관 조회·동의 결과 저장

공통 약관 API를 사용합니다. 임시 약관 번호는 `UPBIT-USE-001`, 버전은 `1.0`입니다. MariaDB 초기화 시 POC용 문서를 넣고, 재시작 시 기존 본문을 덮어쓰지 않습니다.

| 기능 | API | 결과 |
|---|---|---|
| 약관 번호로 현재 문서 조회 | `GET /api/v1/terms/{termsNo}` | 200: 번호·버전·제목·본문·contentType |
| 고객의 동의/미동의 저장 | `POST /api/v1/terms/{termsNo}/consents` | 201: 저장 ID·약관 번호·버전·동의 여부·기록 시각 |
| 저장한 결과 재조회 | `GET /api/v1/terms/consents/{id}` | 현재 고객의 기록만 반환 |

```sh
curl -i http://127.0.0.1:8080/api/v1/terms/UPBIT-USE-001
curl -i http://127.0.0.1:8080/api/v1/terms/UPBIT-USE-001/consents \
  -H 'Content-Type: application/json' \
  --data '{"version":"1.0","agreed":true}'
```

미동의는 `agreed:false`로 요청합니다. 동의 여부 누락/null은 400, 없는 약관은 404, 현재 문서와 요청 버전이 다르면 409입니다. 버전이 달라지면 문서를 다시 보여주고 의사를 받아야 합니다. 본문은 `text/plain`이며 클라이언트는 HTML로 실행하지 않습니다. 응답에는 `Cache-Control: no-store`를 사용합니다.

테이블은 `terms_document`(번호·버전별 본문, 현재 버전)와 `terms_consent`(고객·문서 버전·동의 여부·시각 이력)입니다. 저장 시 문서 확인과 결과 기록을 하나의 트랜잭션으로 처리하며, 두 테이블은 복합 외래키로 연결합니다. MariaDB InnoDB의 외래키와 현재 버전 generated column UNIQUE를 사용합니다.

로그인 전이므로 `PocCustomerContext`가 서버 설정 `POC_CUSTOMER_ID`(기본 `POC-CUSTOMER-001`)를 사용합니다. 모든 호출자가 동일한 시험 고객으로 저장되며 인증 기능은 아닙니다. 실제 세션 도입 시 이 클래스를 신뢰할 수 있는 세션 고객 조회로 교체합니다. 고객번호는 저장 요청에서 받지 않습니다.

이 API는 의사 기록만 저장합니다. 계좌 연결·업비트 앱 실행·VASP 상태 변경은 수행하지 않습니다. 재전송도 별도 이력으로 남기는 현재 POC 정책이며, 운영의 중복 방지·철회·보관 기간은 후속 결정입니다. 문서 버전의 본문은 발행 후 수정하지 않고 새 버전으로 추가합니다.

구조: `TermsController → TermsService → TermsDbio`. 공개 DTO와 DB 행 객체는 분리합니다. HTTP·MariaDB 계약 테스트는 `TermsApiTest`에 있습니다. 상세 결정은 [BS02 구현 계약](docs/prd/upbit-onboarding/bs02-terms.md)에 기록합니다.

## OrbStack 로컬 MariaDB

[로컬 MariaDB 실행·DBeaver 접속 안내](docs/mariadb-local.md)를 참고합니다. compose.mariadb.yml과 Git에서 제외한 .env.mariadb를 사용합니다. 앱 기본 DB는 MariaDB이며 .env.mariadb의 채널 계정으로 연결합니다.

## 이 Mac의 Gradle 인증서 설정

사용자 전역 Gradle의 KeychainStore 설정 때문에 인증서 다운로드가 실패하면, 승인된 사내 CA를 포함한 로컬 JKS를 사용합니다. 이번 작업에서는 Homebrew의 신뢰 CA에서 Kbank 공개 인증서를 가져와 JDK CA와 합친 `.gradle/local-trust/cacerts.jks`를 준비했습니다. 이 파일은 Git에서 제외되며 다른 PC에는 해당 PC의 승인 CA로 준비해야 합니다. 인증서 검증을 비활성화하지 않습니다.

```sh
./gradlew -Djavax.net.ssl.trustStoreType=JKS \
  -Djavax.net.ssl.trustStore="$PWD/.gradle/local-trust/cacerts.jks" bootRun

python3 scripts/test-mariadb.py ./gradlew --no-daemon \
  -Djavax.net.ssl.trustStoreType=JKS \
  -Djavax.net.ssl.trustStore="$PWD/.gradle/local-trust/cacerts.jks" test bootJar
```

## WAS Docker 실행

[Docker 이미지 생성·실행 안내](docs/docker-was.md)를 참고합니다. Dockerfile은 빌드된 bootJar만 담는 Java 17 실행 이미지입니다. compose.was.yml은 기존 MariaDB와 별도로 WAS를 실행합니다. .env.was에 DB 네트워크와 채널 계정만 지정하며 Git에서 제외합니다.

```sh
docker compose --env-file .env.was -f compose.was.yml up -d --build --wait
```

머지 자동 배포 연결은 다음 단계이며 아직 GitHub/GitLab 파이프라인은 설정하지 않았습니다.

## API 실행 화면

WAS 실행 후 [http://localhost:8080/](http://localhost:8080/)에서 API를 선택하고, 자동 입력된 예시를 수정해 호출할 수 있다. HTTP 상태·응답 본문·헤더·소요 시간을 확인한다. 저장 API는 실제 POC DB에 반영된다.

현재 7개 API의 OpenAPI 명세는 `src/main/resources/static/api-console/openapi.json`에서 소스와 함께 관리한다. API를 추가할 때 명세에 경로·입력 예시·응답 계약을 등록하면 재배포 후 화면에 나타난다. 상세 사용법 및 추가 절차: [docs/api-console.md](docs/api-console.md).

## GitHub 자동 배포

`main` push(머지 포함) → 전용 MariaDB 테스트 → SHA 태그 이미지 빌드 → 배포 Mac의 WAS 교체 → HTTP·DB 확인. 실패하면 이전 WAS 이미지로 복구한다. PR 검증은 GitHub-hosted Runner, 실제 배포는 `chs-channel-deploy` 라벨의 self-hosted Runner가 담당한다. Runner 최초 등록이 필요하다.

구성·실행·복구 및 GitLab 전환 방법: [docs/github-deploy.md](docs/github-deploy.md).
