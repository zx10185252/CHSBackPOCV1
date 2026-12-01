package com.chs.channel.dbio;

public record TermsDocumentRow(
        String termsNo, String version, String title, String content, String contentType
) {}
