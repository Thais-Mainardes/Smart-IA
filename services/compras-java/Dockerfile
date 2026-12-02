# Microsserviço de compras — Java 21 + Spring Boot
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /app
COPY pom.xml .
RUN mvn -B -q dependency:go-offline
COPY src ./src
RUN mvn -B -q package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /app/target/compras.jar app.jar
# uid 1000: o mesmo dos outros serviços, para gravar no banco compartilhado
USER 1000
EXPOSE 8081
ENTRYPOINT ["java", "-jar", "app.jar"]
