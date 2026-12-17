package com.wmcs.server.api.internal;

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

/** T2.13 / T2.15 验收：工具运行时三个 Mock 场景 + 故障注入降级；runtime-config 聚合读取 + 内部鉴权。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InternalApiIntegrationTest {

  @Autowired private TestRestTemplate rest;
  @Autowired private ObjectMapper objectMapper;

  private HttpHeaders internalHeaders() {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.set("X-Internal-Token", "dev-internal-token");
    return headers;
  }

  private JsonNode invoke(String code, String trackingNo) throws Exception {
    String body =
        trackingNo == null
            ? "{\"params\":{}}"
            : "{\"params\":{\"trackingNo\":\"" + trackingNo + "\"}}";
    ResponseEntity<String> resp =
        rest.exchange(
            "/internal/tools/" + code + ":invoke",
            HttpMethod.POST,
            new HttpEntity<>(body, internalHeaders()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    return objectMapper.readTree(resp.getBody());
  }

  private HttpHeaders adminHeaders() throws Exception {
    HttpHeaders bearer = new HttpHeaders();
    bearer.setContentType(MediaType.APPLICATION_JSON);
    ResponseEntity<String> login =
        rest.exchange(
            "/api/admin/v1/auth/login",
            HttpMethod.POST,
            new HttpEntity<>(
                objectMapper
                    .createObjectNode()
                    .put("userCode", "admin")
                    .put("password", "admin123")
                    .toString(),
                bearer),
            String.class);
    String token = objectMapper.readTree(login.getBody()).path("data").path("token").asText();
    HttpHeaders auth = new HttpHeaders();
    auth.setBearerAuth(token);
    auth.setContentType(MediaType.APPLICATION_JSON);
    return auth;
  }

  private void setFault(String code, String fault) throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/tools/" + code + "/fault",
            HttpMethod.PUT,
            new HttpEntity<>("{\"mockFault\":\"" + fault + "\"}", adminHeaders()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
  }

  @Test
  void requiresInternalToken() {
    ResponseEntity<String> resp =
        rest.exchange(
            "/internal/tools/track_shipment:invoke",
            HttpMethod.POST,
            new HttpEntity<>("{\"params\":{}}", new HttpHeaders()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
  }

  @Test
  void trackShipmentThreeScenarios() throws Exception {
    setFault("track_shipment", "none");

    JsonNode inTransit = invoke("track_shipment", "UAE1000000001");
    assertThat(inTransit.path("ok").asBoolean()).isTrue();
    assertThat(inTransit.path("data").path("statusCode").asText()).isEqualTo("in_transit");
    assertThat(inTransit.path("data").path("estimatedDelivery").asText()).isNotBlank();
    assertThat(inTransit.path("data").path("events").size()).isGreaterThanOrEqualTo(2);

    JsonNode customs = invoke("track_shipment", "UAE1000000002");
    assertThat(customs.path("data").path("statusCode").asText()).isEqualTo("customs_hold");
    assertThat(customs.path("data").path("exception").path("type").asText())
        .isEqualTo("customs_hold");

    JsonNode failed = invoke("track_shipment", "UAE1000000003");
    assertThat(failed.path("data").path("statusCode").asText()).isEqualTo("delivery_failed");

    JsonNode unknown = invoke("track_shipment", "UAE9999999999");
    // 2026-12-17 用户决策：查无运单是正常结果（found=false），话术交给 LLM；不再是 errorCode
    assertThat(unknown.path("ok").asBoolean()).isTrue();
    assertThat(unknown.path("data").path("found").asBoolean()).isFalse();
    assertThat(unknown.path("data").path("trackingNo").asText()).isEqualTo("UAE9999999999");
  }

  @Test
  void estimateDeliveryAndExceptions() throws Exception {
    setFault("estimate_delivery", "none");
    setFault("list_exceptions", "none");

    JsonNode eta = invoke("estimate_delivery", "UAE1000000001");
    assertThat(eta.path("ok").asBoolean()).isTrue();
    assertThat(eta.path("data").path("minDays").asInt()).isEqualTo(3);
    assertThat(eta.path("data").path("maxDays").asInt()).isEqualTo(5);

    JsonNode exceptions = invoke("list_exceptions", "UAE1000000002");
    assertThat(exceptions.path("data").path("exceptions").size()).isEqualTo(1);
    assertThat(exceptions.path("data").path("exceptions").get(0).path("type").asText())
        .isEqualTo("customs_hold");
    assertThat(exceptions.path("data").path("exceptions").get(0).path("actions").size())
        .isGreaterThanOrEqualTo(2);
  }

  @Test
  void faultInjectionDegradesGracefully() throws Exception {
    setFault("track_shipment", "error");
    JsonNode error = invoke("track_shipment", "UAE1000000001");
    assertThat(error.path("ok").asBoolean()).isFalse();
    assertThat(error.path("errorCode").asText()).isEqualTo("TOOL_ERROR");

    setFault("track_shipment", "empty");
    JsonNode empty = invoke("track_shipment", "UAE1000000001");
    assertThat(empty.path("ok").asBoolean()).isTrue();
    assertThat(empty.path("data").size()).isZero();

    setFault("track_shipment", "timeout");
    JsonNode timeout = invoke("track_shipment", "UAE1000000001");
    assertThat(timeout.path("ok").asBoolean()).isFalse();
    assertThat(timeout.path("errorCode").asText()).isEqualTo("TOOL_TIMEOUT");

    setFault("track_shipment", "none"); // 恢复
  }

  @Test
  void runtimeConfigAggregatesVersionAndPrompts() throws Exception {
    HttpHeaders auth = adminHeaders();

    // 发布一条 main/system 的 prompt 供聚合
    String promptBody =
        """
        {"code":"main","scene":"system","locale":"*","content":"runtime config system prompt"}
        """;
    ResponseEntity<String> created =
        rest.exchange(
            "/api/admin/v1/prompts",
            HttpMethod.POST,
            new HttpEntity<>(promptBody, auth),
            String.class);
    long promptId = objectMapper.readTree(created.getBody()).path("data").path("id").asLong();
    rest.exchange(
        "/api/admin/v1/prompts/" + promptId + ":publish",
        HttpMethod.POST,
        new HttpEntity<>(auth),
        String.class);

    String versionBody =
        """
        {"flowRef":"flow_standard@1","promptSetRef":"main@1",
         "modelPolicy":{"rag_answer":"large"},
         "thresholds":{"groundedness_min":0.7},
         "tools":[{"name":"track_shipment","enabled":true,"mode":"mock"}],
         "handoffRuleSetRef":"default@1"}
        """;
    ResponseEntity<String> versionResp =
        rest.exchange(
            "/api/admin/v1/bots/1/versions",
            HttpMethod.POST,
            new HttpEntity<>(versionBody, auth),
            String.class);
    long versionId = objectMapper.readTree(versionResp.getBody()).path("data").path("id").asLong();

    ResponseEntity<String> resp =
        rest.exchange(
            "/internal/bots/versions/" + versionId + "/runtime-config?locale=en_US",
            HttpMethod.GET,
            new HttpEntity<>(internalHeaders()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode data = objectMapper.readTree(resp.getBody());
    assertThat(data.path("botVersionId").asLong()).isEqualTo(versionId);
    assertThat(data.path("thresholds").path("groundedness_min").asDouble()).isEqualTo(0.7);
    assertThat(data.path("tools").get(0).path("name").asText()).isEqualTo("track_shipment");
    assertThat(data.path("prompts").path("system").asText())
        .isEqualTo("runtime config system prompt");
    assertThat(data.path("timezone").asText()).isEqualTo("UTC");

    ResponseEntity<String> noToken =
        rest.exchange(
            "/internal/bots/versions/" + versionId + "/runtime-config",
            HttpMethod.GET,
            new HttpEntity<>(new HttpHeaders()),
            String.class);
    assertThat(noToken.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
  }
}
