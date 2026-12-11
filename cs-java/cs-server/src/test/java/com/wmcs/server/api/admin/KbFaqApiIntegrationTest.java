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
import org.springframework.jdbc.core.JdbcTemplate;

/** T1.5 验收：FAQ 发布后 outbox 有记录；多语言问法/答案可编辑。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class KbFaqApiIntegrationTest {

  @Autowired private TestRestTemplate rest;
  @Autowired private ObjectMapper objectMapper;
  @Autowired private JdbcTemplate jdbc;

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

  private JsonNode post(String path, String body) throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(path, HttpMethod.POST, new HttpEntity<>(body, bearer()), String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    return objectMapper.readTree(resp.getBody()).path("data");
  }

  @Test
  void createUpdatePublishFaqWritesOutbox() throws Exception {
    JsonNode faq =
        post(
            "/api/admin/v1/kb/faq",
            """
            {"category":"tracking","priority":10,
             "variants":[
               {"locale":"en_US","question":"Where is my parcel?"},
               {"locale":"en_US","question":"How do I track?"},
               {"locale":"ar_SA","question":"أين شحنتي؟"}],
             "answers":[
               {"locale":"en_US","answerMd":"Use your tracking number."},
               {"locale":"ar_SA","answerMd":"استخدم رقم التتبع."}]}
            """);
    long faqId = faq.path("id").asLong();
    assertThat(faq.path("status").asText()).isEqualTo("draft");
    assertThat(faq.path("variants").size()).isEqualTo(3);
    assertThat(faq.path("answers").size()).isEqualTo(2);

    // 更新问法/答案
    JsonNode updated =
        objectMapper
            .readTree(
                rest.exchange(
                        "/api/admin/v1/kb/faq/" + faqId,
                        HttpMethod.PUT,
                        new HttpEntity<>(
                            """
                            {"category":"tracking","priority":20,
                             "variants":[{"locale":"en_US","question":"Track my parcel"}],
                             "answers":[{"locale":"en_US","answerMd":"Tracking page."}]}
                            """,
                            bearer()),
                        String.class)
                    .getBody())
            .path("data");
    assertThat(updated.path("priority").asInt()).isEqualTo(20);
    assertThat(updated.path("variants").size()).isEqualTo(1);

    // 发布：status=published，outbox 有 kb.published 记录
    ResponseEntity<String> pub =
        rest.exchange(
            "/api/admin/v1/kb/faq/" + faqId + ":publish",
            HttpMethod.POST,
            new HttpEntity<>("{}", bearer()),
            String.class);
    assertThat(pub.getStatusCode()).isEqualTo(HttpStatus.OK);
    assertThat(objectMapper.readTree(pub.getBody()).path("data").path("status").asText())
        .isEqualTo("published");

    Integer outbox =
        jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_event WHERE aggregate_type='faq_entry'"
                + " AND aggregate_id=? AND event_type='kb.published' AND status='pending'",
            Integer.class,
            String.valueOf(faqId));
    assertThat(outbox).isEqualTo(1);

    // 列表包含该 FAQ
    JsonNode list =
        objectMapper
            .readTree(
                rest.exchange(
                        "/api/admin/v1/kb/faq",
                        HttpMethod.GET,
                        new HttpEntity<>(bearer()),
                        String.class)
                    .getBody())
            .path("data");
    assertThat(list).anySatisfy(f -> assertThat(f.path("id").asLong()).isEqualTo(faqId));
  }

  @Test
  void invalidFaqLocaleDuplicatesAreRejected() throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/kb/faq",
            HttpMethod.POST,
            new HttpEntity<>(
                """
                {"variants":[
                   {"locale":"en_US","question":"A"},
                   {"locale":"en_US","question":"A again"}],
                 "answers":[{"locale":"en_US","answerMd":"x"}]}
                """,
                bearer()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    // 重复问法允许（多问法聚合），但同一 locale 的答案只能一条
    ResponseEntity<String> dupAnswer =
        rest.exchange(
            "/api/admin/v1/kb/faq",
            HttpMethod.POST,
            new HttpEntity<>(
                """
                {"variants":[{"locale":"en_US","question":"B"}],
                 "answers":[
                   {"locale":"en_US","answerMd":"x"},
                   {"locale":"en_US","answerMd":"y"}]}
                """,
                bearer()),
            String.class);
    assertThat(dupAnswer.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
  }
}
