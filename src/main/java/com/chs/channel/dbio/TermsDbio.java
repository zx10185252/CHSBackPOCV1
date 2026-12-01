package com.chs.channel.dbio;

import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
public class TermsDbio {
    private final JdbcClient jdbc;

    public TermsDbio(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<TermsDocumentRow> findCurrent(String termsNo) {
        return jdbc.sql("""
                SELECT terms_no, version, title, content, content_type
                FROM terms_document WHERE terms_no = :termsNo AND is_current = 1
                """)
                .param("termsNo", termsNo)
                .query((rs, row) -> new TermsDocumentRow(rs.getString("terms_no"),
                        rs.getString("version"), rs.getString("title"),
                        rs.getString("content"), rs.getString("content_type")))
                .optional();
    }

    public void insertConsent(TermsConsentRow row) {
        jdbc.sql("""
                INSERT INTO terms_consent (id, customer_id, terms_no, version, agreed, recorded_at)
                VALUES (:id, :customerId, :termsNo, :version, :agreed, :recordedAt)
                """)
                .param("id", row.id().toString())
                .param("customerId", row.customerId())
                .param("termsNo", row.termsNo())
                .param("version", row.version())
                .param("agreed", row.agreed() ? 1 : 0)
                .param("recordedAt", row.recordedAt().toString())
                .update();
    }

    public Optional<TermsConsentRow> findConsent(UUID id, String customerId) {
        return jdbc.sql("""
                SELECT id, customer_id, terms_no, version, agreed, recorded_at
                FROM terms_consent WHERE id = :id AND customer_id = :customerId
                """)
                .param("id", id.toString())
                .param("customerId", customerId)
                .query((rs, row) -> new TermsConsentRow(UUID.fromString(rs.getString("id")),
                        rs.getString("customer_id"), rs.getString("terms_no"), rs.getString("version"),
                        rs.getInt("agreed") == 1, Instant.parse(rs.getString("recorded_at"))))
                .optional();
    }
}
