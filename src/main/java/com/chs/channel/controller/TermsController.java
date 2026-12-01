package com.chs.channel.controller;

import java.net.URI;
import java.util.UUID;

import com.chs.channel.dto.CreateTermsConsent;
import com.chs.channel.dto.TermsConsentResponse;
import com.chs.channel.dto.TermsDocumentResponse;
import com.chs.channel.service.TermsService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Pattern;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/terms")
public class TermsController {
    private final TermsService service;

    public TermsController(TermsService service) {
        this.service = service;
    }

    @GetMapping("/{termsNo}")
    public ResponseEntity<TermsDocumentResponse> findDocument(
            @PathVariable @Pattern(regexp = "[A-Z0-9_-]{1,40}") String termsNo) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(service.findDocument(termsNo));
    }

    @PostMapping("/{termsNo}/consents")
    public ResponseEntity<TermsConsentResponse> record(
            @PathVariable @Pattern(regexp = "[A-Z0-9_-]{1,40}") String termsNo,
            @Valid @RequestBody CreateTermsConsent request) {
        var response = service.record(termsNo, request);
        return ResponseEntity.created(URI.create("/api/v1/terms/consents/" + response.id()))
                .cacheControl(CacheControl.noStore()).body(response);
    }

    @GetMapping("/consents/{id}")
    public ResponseEntity<TermsConsentResponse> findConsent(@PathVariable UUID id) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(service.findConsent(id));
    }
}
