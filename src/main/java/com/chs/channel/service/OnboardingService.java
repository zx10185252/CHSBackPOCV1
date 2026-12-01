package com.chs.channel.service;

import java.time.Clock;
import java.time.ZonedDateTime;

import com.chs.channel.dto.OnboardingResponse;
import com.chs.channel.dto.OnboardingResponse.NextStep;
import org.springframework.stereotype.Service;

@Service
public class OnboardingService {
    private final Clock clock;

    public OnboardingService(Clock clock) {
        this.clock = clock;
    }

    public OnboardingResponse inquire() {
        // DEC-001/002: temporary POC routing, not authentication or a VASP determination.
        // Replace with trusted login-session customer information when that service exists.
        int minute = ZonedDateTime.now(clock).getMinute();
        return new OnboardingResponse(minute % 2 == 0 ? NextStep.INFO02 : NextStep.MAIN);
    }
}
