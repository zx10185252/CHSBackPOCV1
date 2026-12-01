# BS02 · 업비트 이용 의사 동의 POC

- 추가 요구: 약관 번호로 문서를 조회하는 공통 API, 임의 문서 응답, 문서와 동의 여부의 DB 저장.
- 본 문서의 BS02는 사용자가 이번 요청에서 부여한 업무 식별자다. 기존 Figma 노드와의 정확한 매핑은 아직 확인되지 않았다.
- 동의 저장 성공만으로 계좌 연결이나 서비스 가입이 완료되지는 않는다.

## API 계약

| 요구사항 | 메서드·경로 | 입력 | 출력 |
|---|---|---|---|
| BS02-001 | GET /api/v1/terms/{termsNo} | 영문 대문자·숫자·하이픈·밑줄 1~40자의 약관 번호 | termsNo, version, title, content, contentType |
| BS02-002 | POST /api/v1/terms/{termsNo}/consents | version: 필수 문자열 1~20자, agreed: 필수 boolean | id, termsNo, version, agreed, recordedAt |
| BS02-003 | GET /api/v1/terms/consents/{id} | UUID 기록 ID | 현재 POC 고객의 저장 결과 |

현재 샘플 문서: UPBIT-USE-001 / 1.0 / 업비트 이용 의사 확인 (POC). 실제 법적 약관으로 사용할 수 있도록 검토된 본문이 아니라 기능 검증용 임의 텍스트다. contentType은 text/plain이다.

## 저장 구조

| 테이블 | 필드 | 제약 |
|---|---|---|
| terms_document | terms_no, version, title, content, content_type, is_current | 번호·버전 복합 PK, 번호별 현재 버전 최대 1개 |
| terms_consent | id, customer_id, terms_no, version, agreed, recorded_at | UUID PK, 문서 복합 FK, agreed는 0/1 |

- 동의/미동의 모두 append-only 이력으로 저장한다. 서버 시각은 ISO 8601 UTC Instant이다.
- 요청 버전이 현재 문서와 다르면 409로 거부하며 새 버전으로 자동 동의 처리하지 않는다.
- 문서 미존재는 404, 필수값 누락은 400. 현재 고객 외 기록 재조회는 404이다.
- 동일 입력의 재전송은 새 이력으로 저장하는 POC 선택이다. 별도 멱등키는 아직 없다.
- MariaDB db/mariadb/schema.sql로 초기화하고 기존 문서는 재시작 시 덮어쓰지 않는다. 새 버전 발행 시 기존 current를 해제하고 새 버전을 넣는 작업은 하나의 트랜잭션으로 수행해야 한다. 발행 API는 이번 범위에 없다.

## 고객 식별

세션이 없으므로 서버 설정 POC_CUSTOMER_ID를 사용한다. 기본값 POC-CUSTOMER-001이며 모든 로컬 요청이 이 고객을 공유한다. PocCustomerContext는 인증 기능이 아니며, 세션이 도입되면 해당 경계를 교체한다. 클라이언트 입력 고객번호는 신뢰하지 않는다.

## 요구사항 추적

| ID | 구현 | 검증 |
|---|---|---|
| BS02-001 | TermsController.findDocument → TermsService.findDocument → TermsDbio.findCurrent | 샘플 조회·없는 번호 |
| BS02-002 | TermsController.record → TermsService.record → TermsDbio.insertConsent | true/false DB 저장, 버전 불일치·누락 시 미적재 |
| BS02-003 | TermsController.findConsent → TermsService.findConsent → TermsDbio.findConsent | 재조회·다른 고객 접근 차단 |

## 후속 결정

- BS02의 정확한 화면·문구·필수/선택 여부 및 미동의 시 UX.
- 실제 약관 번호·버전·본문·발행 주체.
- 실제 로그인 세션 고객정보, 인증 실패 처리.
- 중복 요청 방지, 동의 철회, 보관 기간·개인정보 정책.
- MariaDB 마이그레이션, 버전 발행 시 동시성 처리.

## 초기 검증 기록 (SQLite 사용 당시)

- 기존 빌드 JAR의 의존성으로 현재 main Java 전체를 Java 17 컴파일.
- 임시 SQLite와 실제 Spring HTTP 서버로 문서 조회, true/false 저장과 재조회, 버전 불일치 409, 누락/null 400, 미존재 404 확인.
- SQLite 직접 조회로 서버 고객 ID와 동의 여부가 기록되는지 확인. 실패 요청은 적재되지 않음.
- 다른 고객 기록 조회 404, 기존 온보딩 API 200 확인.
- 서버 재시작 후 기록 보존과 샘플 문서 중복 미생성 확인. 임시 검증 서버는 종료함.
- TermsApiTest 소스 추가. Gradle 전체 테스트 및 배포 JAR 재빌드는 기존 Gradle 다운로드/JDK 신뢰 저장소 문제로 이번에 수행하지 않음. 기존 build/libs JAR에는 신규 API가 없음.

## MariaDB 전환 검증 · 2026-11-23

MariaDB를 기본 연결로 변경하고 terms_document·terms_consent를 InnoDB로 생성했다. 현재 버전은 generated column UNIQUE로, 문서 참조는 복합 FK로 검증한다. MariaDB에서 전체 테스트 16개 통과. 새 JAR의 실제 API 저장·재시작 보존도 확인했고 기존 JAR 미빌드 제한은 해소했다.
