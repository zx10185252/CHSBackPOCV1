CREATE TABLE IF NOT EXISTS channel_request (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    subject VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at VARCHAR(30) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS terms_document (
    terms_no VARCHAR(40) NOT NULL,
    version VARCHAR(20) NOT NULL,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    content_type VARCHAR(40) NOT NULL,
    is_current TINYINT NOT NULL CHECK (is_current IN (0, 1)),
    -- NULLs permit historical versions; a non-NULL value must be unique per terms number.
    current_terms_no VARCHAR(40) GENERATED ALWAYS AS
        (CASE WHEN is_current = 1 THEN terms_no ELSE NULL END) PERSISTENT,
    PRIMARY KEY (terms_no, version),
    UNIQUE KEY uq_terms_document_current (current_terms_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS terms_consent (
    id VARCHAR(36) PRIMARY KEY NOT NULL,
    customer_id VARCHAR(64) NOT NULL,
    terms_no VARCHAR(40) NOT NULL,
    version VARCHAR(20) NOT NULL,
    agreed TINYINT NOT NULL CHECK (agreed IN (0, 1)),
    recorded_at VARCHAR(30) NOT NULL,
    CONSTRAINT fk_terms_consent_document FOREIGN KEY (terms_no, version)
        REFERENCES terms_document (terms_no, version),
    KEY idx_terms_consent_customer (customer_id, terms_no, recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Seed only a new terms number, never overwrite content or reactivate an older version.
INSERT INTO terms_document (terms_no, version, title, content, content_type, is_current)
SELECT 'UPBIT-USE-001', '1.0', '업비트 이용 의사 확인 (POC)',
       '[POC 샘플] 앞으로 업비트를 이용할 의사가 있음을 확인합니다. 실제 운영 약관이 아닙니다.',
       'text/plain', 1
WHERE NOT EXISTS (SELECT 1 FROM terms_document WHERE terms_no = 'UPBIT-USE-001')
ON DUPLICATE KEY UPDATE terms_no = terms_no;
