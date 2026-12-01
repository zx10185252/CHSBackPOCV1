package com.chs.channel.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateTermsConsent(
        @NotBlank @Size(max = 20) String version,
        @NotNull Boolean agreed
) {}
