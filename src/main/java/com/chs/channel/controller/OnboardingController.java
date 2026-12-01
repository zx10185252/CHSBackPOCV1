package com.chs.channel.controller;

import com.chs.channel.dto.OnboardingResponse;
import com.chs.channel.service.OnboardingService;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/upbit-lounge/onboarding")
public class OnboardingController {
    private final OnboardingService service;

    public OnboardingController(OnboardingService service) {
        this.service = service;
    }

    @GetMapping
    public ResponseEntity<OnboardingResponse> inquire() {
        // The result changes with server time now, and will be customer-specific later.
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(service.inquire());
    }
}
