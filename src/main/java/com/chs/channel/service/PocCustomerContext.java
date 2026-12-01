package com.chs.channel.service;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Local POC stand-in for a trusted login-session customer; does not authenticate callers. */
@Component
public class PocCustomerContext {
    private final String customerId;

    public PocCustomerContext(@Value("${channel.poc.customer-id:POC-CUSTOMER-001}") String customerId) {
        if (customerId.isBlank() || customerId.length() > 64) {
            throw new IllegalArgumentException("POC customer ID must contain 1 to 64 characters");
        }
        this.customerId = customerId;
    }

    public String customerId() {
        return customerId;
    }
}
