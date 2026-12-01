package com.chs.channel;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = "channel.poc.customer-id=POC-TERMS-TEST")
@ActiveProfiles("test")
@AutoConfigureMockMvc
class TermsApiTest {
    private static final String PATH = "/api/v1/terms/UPBIT-USE-001";

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcClient jdbc;

    @Test
    void retrievesSampleDocument() throws Exception {
        mvc.perform(get(PATH)).andExpect(status().isOk())
                .andExpect(jsonPath("$.termsNo").value("UPBIT-USE-001"))
                .andExpect(jsonPath("$.version").value("1.0"))
                .andExpect(jsonPath("$.contentType").value("text/plain"))
                .andExpect(jsonPath("$.content").isNotEmpty());
    }

    @Test
    void persistsBothAgreementAndRefusalForServerCustomer() throws Exception {
        for (boolean agreed : new boolean[]{true, false}) {
            String location = mvc.perform(post(PATH + "/consents")
                            .contentType(MediaType.APPLICATION_JSON)
                            .content("{\"version\":\"1.0\",\"agreed\":" + agreed + "}"))
                    .andExpect(status().isCreated())
                    .andExpect(jsonPath("$.agreed").value(agreed))
                    .andReturn().getResponse().getHeader("Location");
            mvc.perform(get(location)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.version").value("1.0"))
                    .andExpect(jsonPath("$.agreed").value(agreed));
            String id = location.substring(location.lastIndexOf('/') + 1);
            assertEquals("POC-TERMS-TEST", jdbc.sql("SELECT customer_id FROM terms_consent WHERE id = ?")
                    .param(id).query(String.class).single());
        }
    }

    @Test
    void rejectsMissingDecisionAndOutdatedVersionWithoutWriting() throws Exception {
        int before = jdbc.sql("SELECT count(*) FROM terms_consent").query(Integer.class).single();
        for (String body : new String[]{"{\"version\":\"1.0\"}",
                "{\"version\":\"1.0\",\"agreed\":null}", "{\"agreed\":true}"}) {
            mvc.perform(post(PATH + "/consents").contentType(MediaType.APPLICATION_JSON).content(body))
                    .andExpect(status().isBadRequest());
        }
        mvc.perform(post(PATH + "/consents").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"version\":\"0.9\",\"agreed\":true}"))
                .andExpect(status().isConflict());
        mvc.perform(post("/api/v1/terms/UNKNOWN/consents").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"version\":\"1.0\",\"agreed\":true}"))
                .andExpect(status().isNotFound());
        assertEquals(before, jdbc.sql("SELECT count(*) FROM terms_consent").query(Integer.class).single());
    }

    @Test
    void doesNotExposeAnotherCustomersRecord() throws Exception {
        String id = UUID.randomUUID().toString();
        jdbc.sql("""
                INSERT INTO terms_consent (id, customer_id, terms_no, version, agreed, recorded_at)
                VALUES (?, 'OTHER-CUSTOMER', 'UPBIT-USE-001', '1.0', 1, '2026-11-20T00:00:00Z')
                """).param(id).update();
        mvc.perform(get("/api/v1/terms/consents/" + id)).andExpect(status().isNotFound());
        mvc.perform(get("/api/v1/terms/UNKNOWN")).andExpect(status().isNotFound());
    }

    @Test
    @Transactional
    void mariaDbPreservesCurrentVersionUniquenessAndDocumentForeignKey() {
        String termsNo = "T" + UUID.randomUUID();
        jdbc.sql("""
                INSERT INTO terms_document (terms_no, version, title, content, content_type, is_current)
                VALUES (?, '1.0', 'test', 'test', 'text/plain', 1),
                       (?, '0.9', 'test', 'test', 'text/plain', 0)
                """).param(termsNo).param(termsNo).update();
        assertThrows(DataIntegrityViolationException.class, () -> jdbc.sql("""
                INSERT INTO terms_document (terms_no, version, title, content, content_type, is_current)
                VALUES (?, '2.0', 'test', 'test', 'text/plain', 1)
                """).param(termsNo).update());
        assertThrows(DataIntegrityViolationException.class, () -> jdbc.sql("""
                INSERT INTO terms_consent (id, customer_id, terms_no, version, agreed, recorded_at)
                VALUES (?, 'POC-TEST', ?, 'MISSING', 1, '2026-11-23T00:00:00Z')
                """).param(UUID.randomUUID().toString()).param(termsNo).update());
        assertEquals(2, jdbc.sql("SELECT count(*) FROM terms_document WHERE terms_no = ?")
                .param(termsNo).query(Integer.class).single());
    }
}
