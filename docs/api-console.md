# 채널 백엔드 API 콘솔

WAS 실행 후 `http://localhost:8080/`를 연다. 별도 프론트 서버나 외부 CDN 없이 Spring Boot의 정적 리소스로 제공된다. 현재 서버의 `/api/v1/` API를 호출하며 외부 서버 주소를 입력받지 않는다.

## 현재 API 목록

| 메서드 | 경로 | 기능 | 실행 조건 |
| --- | --- | --- | --- |
| GET | `/api/v1/upbit-lounge/onboarding` | 온보딩 진입 판단 | 서버 현재 분의 짝수/홀수 POC |
| GET | `/api/v1/terms/{termsNo}` | 약관 문서 조회 | 예시 `UPBIT-USE-001` |
| POST | `/api/v1/terms/{termsNo}/consents` | 약관 동의·거절 저장 | DB 저장, 조회한 약관 버전 사용 |
| GET | `/api/v1/terms/consents/{id}` | 약관 동의 이력 조회 | 동의 저장 응답의 ID |
| POST | `/api/v1/channel-requests` | 샘플 채널 요청 저장 | DB 저장 |
| GET | `/api/v1/channel-requests/{id}` | 샘플 채널 요청 조회 | 생성 응답의 ID |
| POST | `/api/v1/core/product-inquiries` | 계정계 HTTP 상품 조회 | 계정계 서버·상품 코드 필요 |

## 사용 방법

1. 왼쪽에서 API를 선택한다. 경로 변수와 JSON 본문 예시가 자동 입력된다.
2. 필요한 값을 수정한 후 **API 실행**을 누른다. 페이지 진입·API 선택만으로 호출되거나 저장되지는 않는다.
3. 응답의 HTTP 상태, 소요 시간, 본문과 브라우저에서 확인 가능한 응답 헤더를 확인한다. HTTP 오류도 본문을 표시한다.
4. 요청 생성/동의 저장 성공 시 해당 조회 API의 ID를 자동 입력한다. 약관 조회 성공 시 동의 저장 예시의 약관 번호·버전을 갱신한다.
5. **예시로 초기화**하면 명세에 등록한 초기값으로 돌아간다. UUID 초기값은 형식 예시이므로 실제 저장 이력이 없으면 404가 정상이다.
6. **cURL 복사**로 현재 입력의 호출 명령을 얻는다. 브라우저 클립보드 권한이 필요하다.

입력 초안과 응답은 페이지 메모리에만 보관한다. 새로고침하면 초기화되며 localStorage에 고객 정보나 응답을 적재하지 않는다. 브라우저 대기 시간은 15초이며, 시간 초과가 서버의 저장 취소를 뜻하지는 않는다. 현재 인증은 POC 고객 고정값이며 운영용 관리자 콘솔의 인증·인가를 구현한 것은 아니다.

## 새 API 추가 / 기존 계약 변경

명세 원본: `src/main/resources/static/api-console/openapi.json` (OpenAPI 3.0.3).
배포된 원본: `/api-console/openapi.json`. JSON 파일을 Git에서 소스와 함께 관리한다.

1. Controller/DTO/검증 로직을 구현하거나 변경한다.
2. `paths`에 경로와 HTTP 메서드를 등록한다. `operationId`는 유일하게, `tags`는 목록 그룹으로, `summary`와 `description`은 한국어로 작성한다.
3. 경로 변수는 `parameters`에 `in: path`, `required: true`, `schema`, `example`을 등록한다. Query 변수도 지원한다. 현재 콘솔은 header/cookie 입력 및 multipart 업로드를 지원하지 않는다.
4. 본문은 `requestBody.content.application/json`에 `schema`와 `example`을 등록한다. 현재 콘솔은 JSON 본문과 로컬 `#/components/schemas/…` 참조를 지원한다. 서버 검증 조건도 스키마에 반영한다.
5. 응답 상태/구조와 오류를 `responses`에 적는다. 데이터 저장 작업은 `x-writes-data: true`를 등록하면 화면에 DB 저장 안내가 나타난다.
6. `bootJar` 및 Docker 이미지를 재생성하고 WAS를 교체한다. UI 코드를 수정하지 않아도 추가한 명세가 목록과 초기 입력에 반영된다.

예시:

```json
"/api/v1/example/{code}": {
  "get": {
    "operationId": "getExample",
    "tags": ["예시"],
    "summary": "예시 조회",
    "parameters": [{
      "name": "code", "in": "path", "required": true,
      "schema": {"type": "string"}, "example": "SAMPLE01"
    }],
    "responses": {"200": {"description": "조회 성공"}}
  }
}
```

명세는 Controller에서 자동 추출되지 않는다. API 추가/변경 시 명세를 같은 변경에 포함해 검토한다. 업무 간 ID·약관 버전을 연결하는 편의 동작은 `console.js`의 `updateRelatedExamples()`에서 관리한다. 새로운 API가 이 연결을 필요로 하는 경우에만 함수를 확장한다.

## 파일 구성

- `src/main/resources/static/index.html`: API 실행 화면
- `src/main/resources/static/api-console/console.css`: 화면 스타일 (모바일 포함)
- `src/main/resources/static/api-console/console.js`: 명세 기반 입력·실행·응답 표시
- `src/main/resources/static/api-console/openapi.json`: API 계약 및 초기 입력 예시

현재 계정계 서버가 실행되지 않았다면 상품 조회는 502/504로 실패할 수 있다. 기존 약관 샘플의 한글 저장값 문제는 Docker 실행 가이드의 검증 결과를 참고한다.
