# 로컬 MariaDB · OrbStack

구성일: 2026-11-23. MariaDB 11.8 공식 컨테이너를 사용한다. Spring Boot의 기본 DB는 MariaDB로 전환했다. 프로젝트 루트의 .env.mariadb를 읽는다.

## 실행과 정지

프로젝트 루트에서 실행한다. OrbStack이 먼저 실행되어 있어야 한다.

```sh
docker compose --env-file .env.mariadb -f compose.mariadb.yml up -d
docker compose --env-file .env.mariadb -f compose.mariadb.yml ps
docker compose --env-file .env.mariadb -f compose.mariadb.yml stop
```

- 컨테이너: chs-mariadb
- 이미지: mariadb:11.8. 동일 minor 내 patch 버전은 이미지 갱신 시 바뀔 수 있다.
- 데이터 볼륨: chs-mariadb-data → /var/lib/mysql
- 포트: 0.0.0.0:3306. 팀의 다른 Mac에서도 호스트 내부 IP로 접근하도록 공개한다. 현재 호스트 IP는 192.168.189.65이며 네트워크 변경 시 달라질 수 있다.
- restart: unless-stopped. OrbStack 엔진이 실행되어 있어야 복구된다.
- 문자셋: utf8mb4 / utf8mb4_unicode_ci

stop 또는 일반 down은 데이터 볼륨을 보존한다. `down -v`나 볼륨 삭제는 데이터를 제거하므로 일상 정지에는 사용하지 않는다. 볼륨은 컨테이너와 분리된 저장소이며 백업을 대신하지 않는다.

## 접속

| 항목 | DBeaver 값 |
|---|---|
| 종류 | MariaDB |
| Host | 127.0.0.1 |
| Port | 3306 |
| Database | chs_poc |
| User | chs_app |
| Password | .env.mariadb의 MARIADB_PASSWORD |

```sql
SELECT VERSION(), DATABASE(), CURRENT_USER();
```

클라이언트에서 첫 연결 시 MariaDB 드라이버 다운로드가 필요할 수 있다. 앱 계정은 chs_poc DB에 대한 권한을 가지며 root 계정은 로컬 컨테이너 관리용이다.

## 비밀번호

실제 비밀번호는 .env.mariadb에 자동 생성했고 Git에서 제외한다. .env.mariadb.example은 새 PC용 양식이다. 실제 파일을 공유 저장소나 PR에 추가하지 않는다.

초기 환경변수는 빈 볼륨에서 DB를 최초 생성할 때 적용된다. 이후 .env.mariadb를 바꾸는 것만으로 기존 DB 계정의 비밀번호는 변경되지 않는다. 변경이 필요하면 DB에서 계정 비밀번호를 변경하고 로컬 파일과 앱 연결 설정을 맞춘다.

## 앱 연결 및 검증

Spring Boot의 기본 DB는 chs_poc이다. DDL은 src/main/resources/db/mariadb/schema.sql이고 첫 실행 시 테이블과 샘플 약관을 준비한다. EIMS DB는 앱 DataSource에 연결하지 않는다.

프로젝트 루트에서 ./gradlew bootRun 또는 빌드된 JAR을 실행한다. 테스트는 python3 scripts/test-mariadb.py로 실행하여 별도 임시 DB·계정을 사용한다. 기존 SQLite 데이터 파일은 보존하고 scripts/migrate-sqlite-to-mariadb.py로 충돌 검사 후 복사한다.

## 초기 구성 검증 결과

2026-11-23: 실행 이미지의 서버 버전은 11.8.9-MariaDB-ubu2404, 컨테이너 healthy 확인. chs_app 계정 TCP 접속, utf8mb4 한글 저장, 호스트 127.0.0.1:3306 연결, 컨테이너 재시작 후 데이터 보존을 확인했다. 검증용 테이블은 제거했다. 비밀번호 없는 앱 계정 접속은 거부되는 것을 확인했다. .env.mariadb의 Git 제외도 확인했다.

최초 공개 이미지 pull 중 macOS 키체인 오류가 발생해 임시 Docker 설정으로 익명 다운로드했다. 기존 Docker 계정 설정은 변경하지 않았으며 임시 설정은 제거됐다. 이후 실행은 로컬 이미지를 사용한다. 이미지 갱신 시 같은 오류가 나면 사용자의 터미널에서 키체인 접근을 허용하여 pull하거나 공개 이미지에 한해 익명 다운로드 설정을 사용한다.

## 팀 공유 접속

2026-11-23 요청에 따라 0.0.0.0:3306으로 바인딩을 변경했다. 현재 내부 IP는 192.168.189.65이고, 같은 맥에서는 기존 127.0.0.1도 사용 가능하다. 다른 맥의 DBeaver는 192.168.189.65 / 3306 / chs_poc / chs_app과 로컬 비밀번호 파일의 MARIADB_PASSWORD를 사용한다. 실제 비밀번호는 이 문서에 기록하지 않는다. 접근 가능한 같은 내부망 또는 라우팅 가능한 네트워크가 필요하다. Mac과 OrbStack이 실행 중이어야 한다.

## 전문 관리 DB

같은 서버에 eims_poc DB와 eims_app 계정을 추가했다. [생성·접속 안내](eims/database.md)를 참고한다. 비밀번호는 별도 .env.eims에 보관한다.

## 앱 전환 완료 · 2026-11-23

chs_poc에 channel_request, terms_document, terms_consent를 생성하고 샘플 약관을 적재했다. 기존 SQLite의 channel_request 1건을 복사했다. 전용 임시 DB로 테스트 16개를 통과했고 Gradle Wrapper 8.14.7의 bootJar 빌드를 완료했다. 실제 JAR의 MariaDB 접속·저장·재시작 보존을 검증했다. 테스트용 DB·계정 및 검증 동의 데이터는 제거했고, SQLite 원본과 eims_poc는 보존했다.
