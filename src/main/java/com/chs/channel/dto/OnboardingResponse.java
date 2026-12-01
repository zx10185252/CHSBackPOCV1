package com.chs.channel.dto;

/** First-entry routing contract; profit-case fields will be added after policy review. */
public record OnboardingResponse(NextStep nextStep) {
    public enum NextStep {
        INFO02,
        MAIN
    }
}
