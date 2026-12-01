package com.chs.channel.dto;

import java.time.Instant;
import java.util.UUID;

public record TermsConsentResponse(
        UUID id, String termsNo, String version, boolean agreed, Instant recordedAt
) {}
