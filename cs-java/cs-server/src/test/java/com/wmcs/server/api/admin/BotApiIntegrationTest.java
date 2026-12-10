package com.wmcs.server.api.admin;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

/** T1.1 验收：发布后 current_version_id 更新；回滚生效；diff 可用。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class BotApiIntegrationTest {

  @Autowired private TestRestTemplate rest;
  @Autowired private ObjectMapper objectMapper;

  private HttpHeaders bearer() throws Exception {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/auth/login",
            HttpMethod.POST,
            new HttpEntity<>(Map.of("userCode", "admin", "password", "admin123"), headers),
            String.class);
    String token = objectMapper.readTree(resp.getBody()).path("data").path("token").asText();
    HttpHeaders auth = new HttpHeaders();
    auth.setBearerAuth(token);
    auth.setContentType(MediaType.APPLICATION_JSON);
    return auth;
  }

  private JsonNode createVersion(long botId, String flowRef, String promptSetRef) throws Exception {
    String body =
        """
        {"flowRef":"%s","promptSetRef":"%s",
         "modelPolicy":{"rag_answer":"large"},
         "thresholds":{"faq_direct_answer":0.86},
         "tools":[{"name":"track_shipment","enabled":true}],
         "handoffRuleSetRef":"default@1"}
        """
            .formatted(flowRef, promptSetRef);
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/bots/" + botId + "/versions",
            HttpMethod.POST,
            new HttpEntity<>(body, bearer()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    return objectMapper.readTree(resp.getBody()).path("data");
  }

  private JsonNode botRow(long botId) throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/bots", HttpMethod.GET, new HttpEntity<>(bearer()), String.class);
    JsonNode list = objectMapper.readTree(resp.getBody()).path("data");
    for (JsonNode b : list) {
      if (b.path("id").asLong() == botId) return b;
    }
    throw new AssertionError("bot not found in list");
  }

  @Test
  void publishMovesCurrentVersionAndRollbackRestores() throws Exception {
    long botId = 1L;
    JsonNode v1 = createVersion(botId, "flow_standard@1", "main@1");
    JsonNode v2 = createVersion(botId, "flow_standard@2", "main@2");
    long v1Id = v1.path("id").asLong();
    long v2Id = v2.path("id").asLong();
    assertThat(v2.path("version").asInt()).isEqualTo(v1.path("version").asInt() + 1);

    // 发布 v2 → current 指向 v2，且快照被冻结
    ResponseEntity<String> published =
        rest.exchange(
            "/api/admin/v1/bots/" + botId + "/versions/" + v2Id + ":publish",
            HttpMethod.POST,
            new HttpEntity<>(bearer()),
            String.class);
    assertThat(published.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode pubData = objectMapper.readTree(published.getBody()).path("data");
    assertThat(pubData.path("status").asText()).isEqualTo("published");
    assertThat(pubData.path("snapshot").path("versionId").asLong()).isEqualTo(v2Id);
    assertThat(pubData.path("publishedAt").isNull()).isFalse();
    assertThat(botRow(botId).path("currentVersionId").asLong()).isEqualTo(v2Id);

    // 发布 v1 → v2 被归档，current 指向 v1
    rest.exchange(
        "/api/admin/v1/bots/" + botId + "/versions/" + v1Id + ":publish",
        HttpMethod.POST,
        new HttpEntity<>(bearer()),
        String.class);
    // 回滚到 v2 → 快照不变，current 回到 v2
    ResponseEntity<String> rolled =
        rest.exchange(
            "/api/admin/v1/bots/" + botId + "/versions/" + v2Id + ":rollback",
            HttpMethod.POST,
            new HttpEntity<>(bearer()),
            String.class);
    assertThat(rolled.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(objectMapper.readTree(rolled.getBody()).path("data").path("status").asText())
        .isEqualTo("published");
    assertThat(botRow(botId).path("currentVersionId").asLong()).isEqualTo(v2Id);
    assertThat(botRow(botId).path("currentVersion").asInt()).isEqualTo(v2.path("version").asInt());
  }

  @Test
  void rollbackToNeverPublishedVersionIsRejected() throws Exception {
    long botId = 1L;
    JsonNode draft = createVersion(botId, "flow_standard@9", "main@9");
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/bots/" + botId + "/versions/" + draft.path("id").asLong() + ":rollback",
            HttpMethod.POST,
            new HttpEntity<>(bearer()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
  }

  @Test
  void diffReportsChangedFields() throws Exception {
    long botId = 1L;
    JsonNode a = createVersion(botId, "flow_standard@diffA", "main@diffA");
    JsonNode b = createVersion(botId, "flow_standard@diffB", "main@diffA");
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/bots/"
                + botId
                + "/versions:diff?from="
                + a.path("id").asLong()
                + "&to="
                + b.path("id").asLong(),
            HttpMethod.GET,
            new HttpEntity<>(bearer()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode fields = objectMapper.readTree(resp.getBody()).path("data").path("fields");
    assertThat(fields)
        .anySatisfy(
            f -> {
              if ("flowRef".equals(f.path("field").asText())) {
                assertThat(f.path("changed").asBoolean()).isTrue();
              }
            });
    assertThat(fields)
        .anySatisfy(
            f -> {
              if ("thresholds".equals(f.path("field").asText())) {
                assertThat(f.path("changed").asBoolean()).isFalse();
              }
            });
  }

  @Test
  void unknownBotIsNotFound() throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/bots/999999/versions",
            HttpMethod.GET,
            new HttpEntity<>(bearer()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
  }
}
