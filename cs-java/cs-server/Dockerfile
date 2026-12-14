# cs-server 镜像（M4-T4.4）：multi-stage 构建
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
# 先拷贝 pom 链利用层缓存
COPY cs-java/pom.xml cs-java/
COPY cs-java/cs-common/pom.xml cs-java/cs-common/
COPY cs-java/cs-server/pom.xml cs-java/cs-server/
RUN cd cs-java && mvn -q -B -pl cs-server -am dependency:go-offline -DskipTests || true
COPY cs-java/ cs-java/
RUN cd cs-java && mvn -q -B -pl cs-server -am package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN useradd -r -u 10001 appuser
COPY --from=build /src/cs-java/cs-server/target/cs-server-*.jar /app/cs-server.jar
USER appuser
EXPOSE 8080
ENV JAVA_OPTS="-XX:MaxRAMPercentage=75"
ENTRYPOINT ["sh", "-c", "java $JAVA_OPTS -jar /app/cs-server.jar"]
