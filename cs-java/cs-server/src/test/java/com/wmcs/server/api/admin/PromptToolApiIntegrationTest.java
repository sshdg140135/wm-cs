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

/** T1.2 / T1.3 验收：Prompt 发布后 runtime-config 可读、工具故障开关切换生效。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class PromptToolApiIntegrationTest {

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

  @Test
  void promptDraftThenPublishMakesItReadable() throws Exception {
    String body =
        """
        {"code":"prompt_test","scene":"system","locale":"en_US","content":"v1 content"}
        """;
    ResponseEntity<String> created =
        rest.exchange(
            "/api/admin/v1/prompts",
            HttpMethod.POST,
            new HttpEntity<>(body, bearer()),
            String.class);
    assertThat(created.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode draft = objectMapper.readTree(created.getBody()).path("data");
    assertThat(draft.path("status").asText()).isEqualTo("draft");
    long id = draft.path("id").asLong();

    // 未发布前，published 查询返回空（在 versions 里能看到 draft）
    JsonNode versions =
        objectMapper
            .readTree(
                rest.exchange(
                        "/api/admin/v1/prompts/versions?code=prompt_test&scene=system&locale=en_US",
                        HttpMethod.GET,
                        new HttpEntity<>(bearer()),
                        String.class)
                    .getBody())
            .path("data");
    assertThat(versions).anySatisfy(v -> assertThat(v.path("status").asText()).isEqualTo("draft"));

    ResponseEntity<String> published =
        rest.exchange(
            "/api/admin/v1/prompts/" + id + ":publish",
            HttpMethod.POST,
            new HttpEntity<>(bearer()),
            String.class);
    assertThat(published.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(objectMapper.readTree(published.getBody()).path("data").path("status").asText())
        .isEqualTo("published");

    // 新版本发布后旧 published 被归档
    String body2 =
        """
        {"code":"prompt_test","scene":"system","locale":"en_US","content":"v2 content"}
        """;
    long id2 =
        objectMapper
            .readTree(
                rest.exchange(
                        "/api/admin/v1/prompts",
                        HttpMethod.POST,
                        new HttpEntity<>(body2, bearer()),
                        String.class)
                    .getBody())
            .path("data")
            .path("id")
            .asLong();
    rest.exchange(
        "/api/admin/v1/prompts/" + id2 + ":publish",
        HttpMethod.POST,
        new HttpEntity<>(bearer()),
        String.class);
    JsonNode after =
        objectMapper
            .readTree(
                rest.exchange(
                        "/api/admin/v1/prompts?code=prompt_test",
                        HttpMethod.GET,
                        new HttpEntity<>(bearer()),
                        String.class)
                    .getBody())
            .path("data");
    long publishedCount = 0;
    for (JsonNode p : after) {
      if ("published".equals(p.path("status").asText())) publishedCount++;
    }
    assertThat(publishedCount).isEqualTo(1);
  }

  @Test
  void toolFaultToggleTakesEffect() throws Exception {
    ResponseEntity<String> list =
        rest.exchange(
            "/api/admin/v1/tools", HttpMethod.GET, new HttpEntity<>(bearer()), String.class);
    assertThat(list.getStatusCode()).isEqualTo(HttpStatus.OK);

    // 直接用 seed 工具 track_shipment（本地 MySQL 有；H2 测试库没有则先建）
    JsonNode tools = objectMapper.readTree(list.getBody()).path("data");
    boolean hasTrack = false;
    for (JsonNode t : tools) {
      if ("track_shipment".equals(t.path("code").asText())) hasTrack = true;
    }
    if (!hasTrack) {
      rest.exchange(
          "/api/admin/v1/tools",
          HttpMethod.POST,
          new HttpEntity<>(
              """
              {"code":"track_shipment","contract":{"input":{"type":"object"}},"mode":"mock"}
              """,
              bearer()),
          String.class);
    }

    ResponseEntity<String> fault =
        rest.exchange(
            "/api/admin/v1/tools/track_shipment/fault",
            HttpMethod.PUT,
            new HttpEntity<>("{\"mockFault\":\"timeout\"}", bearer()),
            String.class);
    assertThat(fault.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(objectMapper.readTree(fault.getBody()).path("data").path("mockFault").asText())
        .isEqualTo("timeout");

    ResponseEntity<String> read =
        rest.exchange(
            "/api/admin/v1/tools/track_shipment",
            HttpMethod.GET,
            new HttpEntity<>(bearer()),
            String.class);
    assertThat(objectMapper.readTree(read.getBody()).path("data").path("mockFault").asText())
        .isEqualTo("timeout");

    // 还原
    rest.exchange(
        "/api/admin/v1/tools/track_shipment/fault",
        HttpMethod.PUT,
        new HttpEntity<>("{\"mockFault\":\"none\"}", bearer()),
        String.class);
  }

  @Test
  void invalidFaultIsRejected() throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/tools/track_shipment/fault",
            HttpMethod.PUT,
            new HttpEntity<>("{\"mockFault\":\"explode\"}", bearer()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
  }
}
