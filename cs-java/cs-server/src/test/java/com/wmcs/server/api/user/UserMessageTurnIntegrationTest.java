package com.wmcs.server.api.user;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.AfterAll;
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
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/**
 * T3.2 验收：发消息 → 流式回复（SSE 透传）→ 库中有记录；Python 不可用 → Java 兜底话术；重复 clientMsgId 回放。
 *
 * <p>用 JDK HttpServer 起一个假的 Python /internal/ai/respond（SSE 两次 delta + completed）。
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class UserMessageTurnIntegrationTest {

  private static final ObjectMapper MAPPER = new ObjectMapper();
  private static final HttpServer PY;
  private static volatile boolean pyHealthy = true;
  private static volatile boolean pyEmptyReply = false;
  private static volatile String lastPayload = "";

  static {
    try {
      PY = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
      PY.createContext(
          "/internal/ai/respond",
          exchange -> {
            lastPayload =
                new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            if (!pyHealthy) {
              exchange.sendResponseHeaders(503, -1);
              exchange.close();
              return;
            }
            exchange.getResponseHeaders().add("Content-Type", "text/event-stream");
            exchange.sendResponseHeaders(200, 0);
            try (OutputStream out = exchange.getResponseBody()) {
              write(out, "message.started", "{\"messageId\":\"m1\"}");
              if (pyEmptyReply) {
                // 工具全失败等场景：Python 正常结束但 answer 为空
                write(
                    out,
                    "message.completed",
                    "{\"messageId\":\"m1\",\"locale\":\"en_US\",\"reply\":\"\"}");
              } else {
                write(out, "message.delta", "{\"messageId\":\"m1\",\"text\":\"Your parcel \"}");
                write(out, "tool.step", "{\"name\":\"track_shipment\",\"status\":\"done\"}");
                write(
                    out,
                    "message.completed",
                    "{\"messageId\":\"m1\",\"locale\":\"en_US\",\"reply\":\"Your parcel is in transit.\","
                        + "\"citations\":[{\"type\":\"article\",\"title\":\"Tracking\"}],"
                        + "\"card\":{\"type\":\"tracking\",\"trackingNo\":\"UAE1\",\"statusCode\":\"in_transit\"},"
                        + "\"slots\":{\"last_tracking_no\":\"UAE1\"}}");
              }
            }
            exchange.close();
          });
      PY.start();
    } catch (Exception e) {
      throw new IllegalStateException(e);
    }
  }

  private static void write(OutputStream out, String name, String data) throws java.io.IOException {
    out.write(("event: " + name + "\ndata: " + data + "\n\n").getBytes(StandardCharsets.UTF_8));
    out.flush();
  }

  @DynamicPropertySource
  static void aiProps(DynamicPropertyRegistry registry) {
    registry.add("wmcs.ai.base-url", () -> "http://127.0.0.1:" + PY.getAddress().getPort());
  }

  @AfterAll
  static void stopPy() {
    PY.stop(0);
  }

  @Autowired private TestRestTemplate rest;
  @Autowired private ObjectMapper objectMapper;

  private HttpHeaders json() {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    return headers;
  }

  private String newToken() throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/u/v1/sessions", HttpMethod.POST, new HttpEntity<>("{}", json()), String.class);
    return objectMapper.readTree(resp.getBody()).path("data").path("sessionToken").asText();
  }

  private String createConversation(String token) throws Exception {
    HttpHeaders headers = json();
    headers.setBearerAuth(token);
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/u/v1/conversations",
            HttpMethod.POST,
            new HttpEntity<>("{\"locale\":\"en_US\"}", headers),
            String.class);
    return objectMapper.readTree(resp.getBody()).path("data").path("conversationId").asText();
  }

  private String sendMessage(String token, String cid, String clientMsgId, String text)
      throws Exception {
    HttpHeaders headers = json();
    headers.setBearerAuth(token);
    headers.set("Accept", "text/event-stream");
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/u/v1/conversations/" + cid + "/messages",
            HttpMethod.POST,
            new HttpEntity<>(
                "{\"clientMsgId\":\""
                    + clientMsgId
                    + "\",\"type\":\"text\",\"text\":\""
                    + text
                    + "\"}",
                headers),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    return resp.getBody();
  }

  @Test
  void messageFlowsThroughSseAndPersistsBotReply() throws Exception {
    pyHealthy = true;
    String token = newToken();
    String cid = createConversation(token);
    String body = sendMessage(token, cid, "cmid-t1", "where is my parcel");

    assertThat(body).contains("event: message.started");
    assertThat(body).contains("event: message.delta");
    assertThat(body).contains("event: tool.step");
    assertThat(body).contains("event: message.completed");
    assertThat(body).contains("Your parcel is in transit.");
    // Java 透传的 payload 含 runtime 契约字段
    JsonNode payload = objectMapper.readTree(lastPayload);
    assertThat(payload.path("conversationId").asText()).isEqualTo(cid);
    assertThat(payload.path("message").path("text").asText()).isEqualTo("where is my parcel");
    assertThat(payload.path("botVersionId").asLong()).isGreaterThan(0);

    // 库中有记录：用户消息 + 机器人消息（含 citations / locale）
    HttpHeaders headers = json();
    headers.setBearerAuth(token);
    JsonNode page =
        objectMapper
            .readTree(
                rest.exchange(
                        "/api/u/v1/conversations/" + cid + "/messages?afterSeq=0",
                        HttpMethod.GET,
                        new HttpEntity<>(headers),
                        String.class)
                    .getBody())
            .path("data");
    assertThat(page.path("messages").size()).isEqualTo(2);
    assertThat(page.path("messages").get(0).path("senderType").asText()).isEqualTo("user");
    JsonNode bot = page.path("messages").get(1);
    assertThat(bot.path("senderType").asText()).isEqualTo("bot");
    assertThat(bot.path("locale").asText()).isEqualTo("en_US");
    assertThat(bot.path("content").path("citations").get(0).path("title").asText())
        .isEqualTo("Tracking");
    // 查件富卡片随消息落库（T3.6）
    assertThat(bot.path("content").path("card").path("trackingNo").asText()).isEqualTo("UAE1");
  }

  @Test
  void duplicateClientMsgIdReplaysWithoutSecondBotReply() throws Exception {
    pyHealthy = true;
    String token = newToken();
    String cid = createConversation(token);
    sendMessage(token, cid, "cmid-dup", "hello");
    String replay = sendMessage(token, cid, "cmid-dup", "hello");
    assertThat(replay).contains("event: message.completed");
    assertThat(replay).contains("\"replayed\":true");

    HttpHeaders headers = json();
    headers.setBearerAuth(token);
    JsonNode page =
        objectMapper
            .readTree(
                rest.exchange(
                        "/api/u/v1/conversations/" + cid + "/messages?afterSeq=0",
                        HttpMethod.GET,
                        new HttpEntity<>(headers),
                        String.class)
                    .getBody())
            .path("data");
    assertThat(page.path("messages").size()).isEqualTo(2); // 仍只有一轮
  }

  @Test
  void pythonDownFallsBackToJavaReply() throws Exception {
    pyHealthy = false;
    try {
      String token = newToken();
      String cid = createConversation(token);
      String body = sendMessage(token, cid, "cmid-fb", "anything");
      assertThat(body).contains("event: message.started");
      assertThat(body).contains("event: message.completed");
      assertThat(body).contains("Sorry, I can't process your request right now.");
    } finally {
      pyHealthy = true;
    }
  }

  /** M4-T4.2 演练修复：Python 正常结束但回复为空（工具全失败）→ Java 兜底话术而非空气泡。 */
  @Test
  void emptyPythonReplyFallsBackToJavaReply() throws Exception {
    pyEmptyReply = true;
    try {
      String token = newToken();
      String cid = createConversation(token);
      String body = sendMessage(token, cid, "cmid-empty", "track UAE1000000001");
      assertThat(body).contains("event: message.completed");
      assertThat(body).contains("Sorry, I can't process your request right now.");
      assertThat(body).contains("\"fallback\":true");
    } finally {
      pyEmptyReply = false;
    }
  }
}
