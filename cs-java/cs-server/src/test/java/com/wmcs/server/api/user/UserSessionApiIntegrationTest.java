package com.wmcs.server.api.user;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.wmcs.server.session.Conversation;
import com.wmcs.server.session.Message;
import com.wmcs.server.session.SessionService;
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

/** T3.1 / T3.3 / T3.4 验收：匿名 token、创建会话、clientMsgId 幂等、历史分页、切语言。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class UserSessionApiIntegrationTest {

  @Autowired private TestRestTemplate rest;
  @Autowired private ObjectMapper objectMapper;
  @Autowired private SessionService sessionService;

  private JsonNode body(ResponseEntity<String> resp) throws Exception {
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    return objectMapper.readTree(resp.getBody()).path("data");
  }

  private HttpHeaders jsonHeaders() {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    return headers;
  }

  private HttpHeaders authHeaders(String token) {
    HttpHeaders headers = jsonHeaders();
    headers.setBearerAuth(token);
    return headers;
  }

  private String newToken() throws Exception {
    JsonNode data =
        body(
            rest.exchange(
                "/api/u/v1/sessions",
                HttpMethod.POST,
                new HttpEntity<>("{}", jsonHeaders()),
                String.class));
    return data.path("sessionToken").asText();
  }

  private String createConversation(String token, String locale) throws Exception {
    JsonNode data =
        body(
            rest.exchange(
                "/api/u/v1/conversations",
                HttpMethod.POST,
                new HttpEntity<>("{\"locale\":\"" + locale + "\"}", authHeaders(token)),
                String.class));
    return data.path("conversationId").asText();
  }

  private JsonNode page(String token, String cid, String query) throws Exception {
    return body(
        rest.exchange(
            "/api/u/v1/conversations/" + cid + "/messages" + query,
            HttpMethod.GET,
            new HttpEntity<>(authHeaders(token)),
            String.class));
  }

  @Test
  void bootstrapReturnsTokenLocalesWelcomeAndQuickReplies() throws Exception {
    JsonNode data =
        body(
            rest.exchange(
                "/api/u/v1/sessions",
                HttpMethod.POST,
                new HttpEntity<>("{\"locale\":\"en_US\"}", jsonHeaders()),
                String.class));
    assertThat(data.path("sessionToken").asText()).isNotBlank();
    assertThat(data.path("locales").path("primary").asText()).isEqualTo("en_US");
    assertThat(data.path("locales").path("rtl").get(0).asText()).isEqualTo("ar_SA");
    assertThat(data.path("welcome").path("en_US").asText()).isNotBlank();
    assertThat(data.path("quickReplies").size()).isGreaterThanOrEqualTo(1);
  }

  @Test
  void createConversationRequiresTokenAndUsesCurrentBotVersion() throws Exception {
    ResponseEntity<String> unauthorized =
        rest.exchange(
            "/api/u/v1/conversations",
            HttpMethod.POST,
            new HttpEntity<>("{\"locale\":\"en_US\"}", jsonHeaders()),
            String.class);
    assertThat(unauthorized.getStatusCode()).isEqualTo(HttpStatus.UNAUTHORIZED);

    String token = newToken();
    JsonNode data =
        body(
            rest.exchange(
                "/api/u/v1/conversations",
                HttpMethod.POST,
                new HttpEntity<>("{\"locale\":\"ar_SA\"}", authHeaders(token)),
                String.class));
    assertThat(data.path("conversationId").asText()).hasSize(26);
    assertThat(data.path("replyLocale").asText()).isEqualTo("ar_SA");
    assertThat(data.path("botVersionId").asLong()).isGreaterThan(0);
    assertThat(data.path("welcomeMessage").path("text").asText()).isNotBlank();
  }

  @Test
  void conversationOwnershipIsEnforced() throws Exception {
    String owner = newToken();
    String stranger = newToken();
    String cid = createConversation(owner, "en_US");

    ResponseEntity<String> resp =
        rest.exchange(
            "/api/u/v1/conversations/" + cid + "/messages",
            HttpMethod.GET,
            new HttpEntity<>(authHeaders(stranger)),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.FORBIDDEN);
  }

  @Test
  void replyLocaleSwitchValidatesLocale() throws Exception {
    String token = newToken();
    String cid = createConversation(token, "en_US");

    JsonNode updated =
        body(
            rest.exchange(
                "/api/u/v1/conversations/" + cid + "/reply-locale",
                HttpMethod.PUT,
                new HttpEntity<>("{\"locale\":\"ar_SA\"}", authHeaders(token)),
                String.class));
    assertThat(updated.path("replyLocale").asText()).isEqualTo("ar_SA");

    ResponseEntity<String> badLocale =
        rest.exchange(
            "/api/u/v1/conversations/" + cid + "/reply-locale",
            HttpMethod.PUT,
            new HttpEntity<>("{\"locale\":\"fr_FR\"}", authHeaders(token)),
            String.class);
    assertThat(badLocale.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
  }

  @Test
  void clientMsgIdIsIdempotent() throws Exception {
    String token = newToken();
    String cid = createConversation(token, "en_US");
    Conversation conversation = sessionService.requireOwned("Bearer " + token, cid);

    Message first =
        sessionService.appendUserMessage(conversation, "cmid-1", "hello", "t" + "0".repeat(31));
    Message second =
        sessionService.appendUserMessage(conversation, "cmid-1", "hello", "t" + "0".repeat(31));
    assertThat(second.getId()).isEqualTo(first.getId());
    assertThat(second.getSeq()).isEqualTo(first.getSeq());

    // 库中仅一条
    JsonNode after = page(token, cid, "?afterSeq=0");
    assertThat(after.path("messages").size()).isEqualTo(1);
  }

  @Test
  void historyPaginationSupportsBeforeAndAfterSeq() throws Exception {
    String token = newToken();
    String cid = createConversation(token, "en_US");
    Conversation conversation = sessionService.requireOwned("Bearer " + token, cid);
    for (int i = 1; i <= 5; i++) {
      sessionService.appendUserMessage(conversation, "cmid-" + i, "msg " + i, "t" + "0".repeat(31));
    }

    JsonNode firstPage = page(token, cid, "?limit=2");
    assertThat(firstPage.path("messages").size()).isEqualTo(2);
    assertThat(firstPage.path("hasMore").asBoolean()).isTrue();
    int newestSeq = firstPage.path("messages").get(1).path("seq").asInt();
    assertThat(newestSeq).isEqualTo(5);

    JsonNode olderPage = page(token, cid, "?beforeSeq=5&limit=2");
    assertThat(olderPage.path("messages").get(1).path("seq").asInt()).isEqualTo(4);

    JsonNode afterPage = page(token, cid, "?afterSeq=3");
    assertThat(afterPage.path("messages").size()).isEqualTo(2);
    assertThat(afterPage.path("messages").get(0).path("seq").asInt()).isEqualTo(4);
  }
}
