package com.chs.channel;

import java.time.Clock;
import java.time.LocalDateTime;
import java.time.ZoneId;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class OnboardingApiTest {
    @Autowired
    MockMvc mvc;

    @MockitoBean
    Clock onboardingClock;

    @ParameterizedTest
    @CsvSource({"0, INFO02", "1, MAIN", "2, INFO02", "58, INFO02", "59, MAIN"})
    void routesByServerMinuteWithoutLoginSession(int minute, String expected) throws Exception {
        ZoneId zone = ZoneId.of("Asia/Seoul");
        when(onboardingClock.getZone()).thenReturn(zone);
        when(onboardingClock.instant()).thenReturn(
                LocalDateTime.of(2026, 11, 20, 10, minute, 59).atZone(zone).toInstant());

        mvc.perform(get("/api/v1/upbit-lounge/onboarding"))
                .andExpect(status().isOk())
                .andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(content().json("{\"nextStep\":\"" + expected + "\"}"));
    }
}
