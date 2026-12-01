package com.chs.channel.service;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import com.chs.channel.dbio.TermsConsentRow;
import com.chs.channel.dbio.TermsDbio;
import com.chs.channel.dbio.TermsDocumentRow;
import com.chs.channel.dto.CreateTermsConsent;
import com.chs.channel.dto.TermsConsentResponse;
import com.chs.channel.dto.TermsDocumentResponse;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class TermsService {
    private final TermsDbio dbio;
    private final PocCustomerContext customer;
    private final Clock clock;

    public TermsService(TermsDbio dbio, PocCustomerContext customer, Clock clock) {
        this.dbio = dbio;
        this.customer = customer;
        this.clock = clock;
    }

    public TermsDocumentResponse findDocument(String termsNo) {
        var row = currentDocument(termsNo);
        return new TermsDocumentResponse(row.termsNo(), row.version(), row.title(), row.content(), row.contentType());
    }

    @Transactional
    public TermsConsentResponse record(String termsNo, CreateTermsConsent request) {
        var document = currentDocument(termsNo);
        // Persist the version actually shown to the user; never silently substitute newer text.
        if (!document.version().equals(request.version())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Terms changed; retrieve and review the current version");
        }
        var row = new TermsConsentRow(UUID.randomUUID(), customer.customerId(), termsNo,
                document.version(), request.agreed(), Instant.now(clock));
        // Both agreement and refusal are append-only records, not account-linking operations.
        dbio.insertConsent(row);
        return toResponse(row);
    }

    public TermsConsentResponse findConsent(UUID id) {
        return dbio.findConsent(id, customer.customerId()).map(TermsService::toResponse)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Consent record not found"));
    }

    private TermsDocumentRow currentDocument(String termsNo) {
        return dbio.findCurrent(termsNo).orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND, "Terms document not found"));
    }

    private static TermsConsentResponse toResponse(TermsConsentRow row) {
        return new TermsConsentResponse(row.id(), row.termsNo(), row.version(), row.agreed(), row.recordedAt());
    }
}
