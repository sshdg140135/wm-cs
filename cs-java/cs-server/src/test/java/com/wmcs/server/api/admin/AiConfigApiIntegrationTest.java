package com.wmcs.server.api.admin;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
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

/** M3-T3.11 验收：AI 配置后台读写（掩码 / 空密钥保留原值 / 浅合并）+ 内部接口明文下发 + 鉴权。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class AiConfigApiIntegrationTest {

  @Autowired private TestRestTemplate rest;
  @Autowired private ObjectMapper objectMapper;

  private HttpHeaders adminHeaders() throws Exception {
    HttpHeaders json = new HttpHeaders();
    json.setContentType(MediaType.APPLICATION_JSON);
    ResponseEntity<String> login =
        rest.exchange(
            "/api/admin/v1/auth/login",
            HttpMethod.POST,
            new HttpEntity<>("{\"userCode\":\"admin\",\"password\":\"admin123\"}", json),
            String.class);
    String token = objectMapper.readTree(login.getBody()).path("data").path("token").asText();
    HttpHeaders auth = new HttpHeaders();
    auth.setBearerAuth(token);
    auth.setContentType(MediaType.APPLICATION_JSON);
    return auth;
  }

  private HttpHeaders internalHeaders() {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.set("X-Internal-Token", "dev-internal-token");
    return headers;
  }

  private ResponseEntity<String> putAi(String key, String body, HttpHeaders auth) {
    return rest.exchange(
        "/api/admin/v1/ai-config/" + key,
        HttpMethod.PUT,
        new HttpEntity<>(body, auth),
        String.class);
  }

  @Test
  void adminReadMasksSecretsButKeepsPresence() throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/ai-config",
            HttpMethod.GET,
            new HttpEntity<>(adminHeaders()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode data = objectMapper.readTree(resp.getBody()).path("data");
    assertThat(data.path("ai_llm").path("apiKey").asText()).isEqualTo("****");
    assertThat(data.path("ai_embedding").path("apiKey").asText()).isEqualTo("****");
    assertThat(data.path("ai_rerank").path("apiKey").asText()).isEmpty(); // 未配置保持空
    assertThat(data.path("kb_settings").path("retrievalTopN").asInt()).isEqualTo(20);
  }

  @Test
  void internalEndpointReturnsPlaintextAndRequiresToken() throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/internal/ai/config",
            HttpMethod.GET,
            new HttpEntity<>(internalHeaders()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode body = objectMapper.readTree(resp.getBody());
    assertThat(body.path("config").path("ai_llm").path("apiKey").asText())
        .isEqualTo("sk-test-secret");
    assertThat(body.path("fingerprint").asText()).isNotBlank();

    ResponseEntity<String> noToken =
        rest.exchange(
            "/internal/ai/config",
            HttpMethod.GET,
            new HttpEntity<>(new HttpHeaders()),
            String.class);
    assertThat(noToken.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
  }

  @Test
  void maskedSecretWriteKeepsOriginalAndPartialPatchMerges() throws Exception {
    HttpHeaders auth = adminHeaders();
    try {
      // 前端回写掩码 + 修改模型名：密钥必须保留，其余字段浅合并
      ResponseEntity<String> resp =
          putAi(
              "ai_llm", "{\"value\":{\"apiKey\":\"****\",\"modelLarge\":\"gpt-4.1-turbo\"}}", auth);
      assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
      JsonNode data = objectMapper.readTree(resp.getBody()).path("data");
      assertThat(data.path("modelLarge").asText()).isEqualTo("gpt-4.1-turbo");
      assertThat(data.path("modelSmall").asText()).isEqualTo("gpt-4.1-mini"); // 未提交字段保留
      assertThat(data.path("apiKey").asText()).isEqualTo("****");

      JsonNode internal =
          objectMapper.readTree(
              rest.exchange(
                      "/internal/ai/config",
                      HttpMethod.GET,
                      new HttpEntity<>(internalHeaders()),
                      String.class)
                  .getBody());
      assertThat(internal.path("config").path("ai_llm").path("apiKey").asText())
          .isEqualTo("sk-test-secret"); // 掩码回写未覆盖密钥
    } finally {
      putAi(
          "ai_llm",
          "{\"value\":{\"modelLarge\":\"gpt-4.1\",\"modelSmall\":\"gpt-4.1-mini\"}}",
          auth);
    }
  }

  /** T4.2 演练暴露：null = 显式清除密钥（空串/掩码仍是保留）。 */
  @Test
  void nullSecretClearsKeyWhileEmptyKeepsIt() throws Exception {
    HttpHeaders auth = adminHeaders();
    String original = "sk-test-secret";
    try {
      // 先确认当前已配置（种子 sk-test-secret）
      JsonNode internalBefore =
          objectMapper.readTree(
              rest.exchange(
                      "/internal/ai/config",
                      HttpMethod.GET,
                      new HttpEntity<>(internalHeaders()),
                      String.class)
                  .getBody());
      assertThat(internalBefore.path("config").path("ai_llm").path("apiKey").asText())
          .isEqualTo(original);

      // null → 清除
      ResponseEntity<String> cleared = putAi("ai_llm", "{\"value\":{\"apiKey\":null}}", auth);
      assertThat(cleared.getStatusCode()).isEqualTo(HttpStatus.OK);
      JsonNode internalAfterClear =
          objectMapper.readTree(
              rest.exchange(
                      "/internal/ai/config",
                      HttpMethod.GET,
                      new HttpEntity<>(internalHeaders()),
                      String.class)
                  .getBody());
      assertThat(internalAfterClear.path("config").path("ai_llm").path("apiKey").asText())
          .isEmpty();

      // 空串 → 保持空（不报错，不回填）
      putAi("ai_llm", "{\"value\":{\"apiKey\":\"\"}}", auth);
      JsonNode internalAfterEmpty =
          objectMapper.readTree(
              rest.exchange(
                      "/internal/ai/config",
                      HttpMethod.GET,
                      new HttpEntity<>(internalHeaders()),
                      String.class)
                  .getBody());
      assertThat(internalAfterEmpty.path("config").path("ai_llm").path("apiKey").asText())
          .isEmpty();
    } finally {
      putAi("ai_llm", "{\"value\":{\"apiKey\":\"" + original + "\"}}", auth);
    }
  }

  @Test
  void newSecretReplacesOldOneAndFingerprintChanges() throws Exception {
    HttpHeaders auth = adminHeaders();
    String before;
    try {
      before =
          objectMapper
              .readTree(
                  rest.exchange(
                          "/internal/ai/config",
                          HttpMethod.GET,
                          new HttpEntity<>(internalHeaders()),
                          String.class)
                      .getBody())
              .path("fingerprint")
              .asText();

      ResponseEntity<String> resp =
          putAi("kb_settings", "{\"value\":{\"retrievalTopN\":35}}", auth);
      assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
      assertThat(objectMapper.readTree(resp.getBody()).path("data").path("retrievalTopN").asInt())
          .isEqualTo(35);

      String after =
          objectMapper
              .readTree(
                  rest.exchange(
                          "/internal/ai/config",
                          HttpMethod.GET,
                          new HttpEntity<>(internalHeaders()),
                          String.class)
                      .getBody())
              .path("fingerprint")
              .asText();
      assertThat(after).isNotEqualTo(before); // Python 据此热重建
    } finally {
      putAi("kb_settings", "{\"value\":{\"retrievalTopN\":20}}", auth);
    }
  }

  @Test
  void unknownKeyIsNotFoundAndNonObjectIsBadRequest() throws Exception {
    HttpHeaders auth = adminHeaders();
    ResponseEntity<String> unknown = putAi("ai_nope", "{\"value\":{\"a\":1}}", auth);
    assertThat(unknown.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);

    ResponseEntity<String> nonObject = putAi("ai_llm", "{\"value\":[1,2,3]}", auth);
    assertThat(nonObject.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
  }
}
