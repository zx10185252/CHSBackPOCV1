# Build the bootJar before docker build. CI and local runs use the same artifact path.
ARG JAVA_RUNTIME=eclipse-temurin:17-jre-jammy
FROM ${JAVA_RUNTIME}
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --no-create-home app
ARG VCS_REF=local
LABEL org.opencontainers.image.revision=${VCS_REF}
WORKDIR /app
ARG APP_JAR=build/libs/CHSBackPOCV1-0.1.0-SNAPSHOT.jar
COPY --chown=app:app ${APP_JAR} /app/app.jar
ENV SERVER_ADDRESS=0.0.0.0 SERVER_PORT=8080
USER 10001:10001
EXPOSE 8080
# This is HTTP liveness, not a readiness check of DB/core integrations.
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
    CMD curl --fail --silent --output /dev/null http://127.0.0.1:8080/api/v1/upbit-lounge/onboarding || exit 1
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
