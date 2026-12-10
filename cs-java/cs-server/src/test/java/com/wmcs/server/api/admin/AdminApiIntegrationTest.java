package com.wmcs.server.api.admin;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

/** T0.8 验收：登录发 token、无 token 401、角色校验；T0.9 验收：配置读写与缓存失效。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class AdminApiIntegrationTest {

  @Autowired private TestRestTemplate rest;
  @Autowired private ObjectMapper objectMapper;
  @LocalServerPort private int port;

  private ResponseEntity<String> login(String userCode, String password) {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    return rest.exchange(
        "/api/admin/v1/auth/login",
        HttpMethod.POST,
        new HttpEntity<>(Map.of("userCode", userCode, "password", password), headers),
        String.class);
  }

  private String adminToken() throws Exception {
    ResponseEntity<String> resp = login("admin", "admin123");
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    return objectMapper.readTree(resp.getBody()).path("data").path("token").asText();
  }

  private HttpHeaders bearer(String token) {
    HttpHeaders headers = new HttpHeaders();
    headers.setBearerAuth(token);
    headers.setContentType(MediaType.APPLICATION_JSON);
    return headers;
  }

  private ResponseEntity<String> getConfig(String token, String key) {
    return rest.exchange(
        "/api/admin/v1/configs/" + key,
        HttpMethod.GET,
        new HttpEntity<>(bearer(token)),
        String.class);
  }

  private ResponseEntity<String> putConfig(String token, String key, String valueJson) {
    return rest.exchange(
        "/api/admin/v1/configs/" + key,
        HttpMethod.PUT,
        new HttpEntity<>("{\"value\":" + valueJson + "}", bearer(token)),
        String.class);
  }

  @Test
  void loginReturnsTokenAndUserInfo() throws Exception {
    ResponseEntity<String> resp = login("admin", "admin123");
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode body = objectMapper.readTree(resp.getBody());
    assertThat(body.path("code").asText()).isEqualTo("CS-OK-000");
    assertThat(body.path("data").path("token").asText()).matches("[\\w-]+\\.[\\w-]+\\.[\\w-]+");
    assertThat(body.path("data").path("user").path("role").asText()).isEqualTo("admin");
  }

  /** 401 用 JDK HttpClient 发：JDK HttpURLConnection 对「流式 POST + 401」会抛 IOException 而非返回响应。 */
  @Test
  void wrongPasswordIsUnauthorized() throws Exception {
    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request =
        HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:" + port + "/api/admin/v1/auth/login"))
            .header("Content-Type", "application/json")
            .POST(
                HttpRequest.BodyPublishers.ofString(
                    "{\"userCode\":\"admin\",\"password\":\"wrong-password\"}"))
            .build();
    HttpResponse<String> resp = client.send(request, HttpResponse.BodyHandlers.ofString());
    assertThat(resp.statusCode()).isEqualTo(401);
    assertThat(objectMapper.readTree(resp.body()).path("code").asText()).isEqualTo("CS-AUTH-401");
  }

  @Test
  void missingOrGarbageTokenIsUnauthorized() throws Exception {
    ResponseEntity<String> noToken = rest.getForEntity("/api/admin/v1/configs", String.class);
    assertThat(noToken.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
    assertThat(objectMapper.readTree(noToken.getBody()).path("code").asText())
        .isEqualTo("CS-AUTH-401");

    ResponseEntity<String> badToken =
        rest.exchange(
            "/api/admin/v1/configs",
            HttpMethod.GET,
            new HttpEntity<>(bearer("garbage.token.value")),
            String.class);
    assertThat(badToken.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);
  }

  @Test
  void nonAdminRoleIsForbidden() throws Exception {
    ResponseEntity<String> resp = login("agent", "admin123");
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    String agentToken = objectMapper.readTree(resp.getBody()).path("data").path("token").asText();
    ResponseEntity<String> forbidden =
        rest.exchange(
            "/api/admin/v1/configs",
            HttpMethod.GET,
            new HttpEntity<>(bearer(agentToken)),
            String.class);
    assertThat(forbidden.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);
    assertThat(objectMapper.readTree(forbidden.getBody()).path("code").asText())
        .isEqualTo("CS-AUTH-403");
  }

  @Test
  void configListAndReadWithToken() throws Exception {
    String token = adminToken();
    ResponseEntity<String> list =
        rest.exchange(
            "/api/admin/v1/configs", HttpMethod.GET, new HttpEntity<>(bearer(token)), String.class);
    assertThat(list.getStatusCode()).isEqualTo(HttpStatus.OK);
    JsonNode data = objectMapper.readTree(list.getBody()).path("data");
    assertThat(data).anySatisfy(node -> assertThat(node.path("key").asText()).isEqualTo("brand"));

    ResponseEntity<String> brand = getConfig(token, "brand");
    assertThat(brand.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(
            objectMapper.readTree(brand.getBody()).path("data").path("value").path("name").asText())
        .isNotBlank();
  }

  @Test
  void updateIncrementsVersionAndTakesEffect() throws Exception {
    String token = adminToken();
    JsonNode before = objectMapper.readTree(getConfig(token, "brand").getBody()).path("data");
    int versionBefore = before.path("version").asInt();
    String originalValue = before.path("value").toString();

    try {
      ResponseEntity<String> resp = putConfig(token, "brand", "{\"name\":\"WM Logistics\"}");
      assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
      JsonNode body = objectMapper.readTree(resp.getBody());
      assertThat(body.path("data").path("value").path("name").asText()).isEqualTo("WM Logistics");
      assertThat(body.path("data").path("version").asInt()).isGreaterThan(versionBefore);
      assertThat(body.path("data").path("updatedBy").asText()).isEqualTo("admin");

      // 再次读取必须看到新值（缓存已失效）
      JsonNode after = objectMapper.readTree(getConfig(token, "brand").getBody()).path("data");
      assertThat(after.path("value").path("name").asText()).isEqualTo("WM Logistics");
    } finally {
      // H2 内存在同一 JVM 的测试上下文间共享，还原现场避免污染其他用例
      putConfig(token, "brand", originalValue);
    }
  }

  @Test
  void unknownConfigKeyIsNotFound() throws Exception {
    String token = adminToken();
    ResponseEntity<String> resp = getConfig(token, "no_such_key");
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
    assertThat(objectMapper.readTree(resp.getBody()).path("code").asText()).isEqualTo("CS-REQ-404");
  }

  @Test
  void blankLoginFieldsAreBadRequest() throws Exception {
    ResponseEntity<String> resp = login("", "");
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
  }
}
