package com.chs.channel.dto;

/** Plain-text terms; clients must not interpret content as executable HTML. */
public record TermsDocumentResponse(
        String termsNo, String version, String title, String content, String contentType
) {}
