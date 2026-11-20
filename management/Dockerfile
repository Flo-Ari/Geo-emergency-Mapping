FROM maven:3.9.11-eclipse-temurin-21 AS build
WORKDIR /app
COPY pom.xml .
COPY src ./src
RUN mvn -q verify
FROM eclipse-temurin:21-jre-jammy
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/* && useradd --uid 1000 --create-home app
WORKDIR /app
COPY --from=build /app/target/management-0.1.0.jar app.jar
USER app
ENTRYPOINT ["java", "-jar", "app.jar"]
