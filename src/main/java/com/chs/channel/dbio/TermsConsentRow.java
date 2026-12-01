package com.chs.channel.dbio;

import java.time.Instant;
import java.util.UUID;

public record TermsConsentRow(
        UUID id, String customerId, String termsNo, String version, boolean agreed, Instant recordedAt
) {}
