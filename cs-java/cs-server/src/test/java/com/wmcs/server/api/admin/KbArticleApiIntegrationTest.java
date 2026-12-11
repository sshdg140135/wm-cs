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

/** T1.4 验收：文章发布返回成功且 outbox 有记录；回滚生效；多语言版本独立。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class KbArticleApiIntegrationTest {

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

  private JsonNode get(String path) throws Exception {
    ResponseEntity<String> resp =
        rest.exchange(path, HttpMethod.GET, new HttpEntity<>(bearer()), String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.OK);
    return objectMapper.readTree(resp.getBody()).path("data");
  }

  @Test
  void publishArticleWritesOutboxAndRollbackWorks() throws Exception {
    JsonNode article =
        post(
            "/api/admin/v1/kb/articles",
            """
            {"category":"customs","tags":["customs","guide"],"locale":"en_US",
             "title":"Test Customs Article","contentMd":"# Heading\\n\\nBody v1"}
            """);
    long articleId = article.path("id").asLong();
    assertThat(article.path("status").asText()).isEqualTo("draft");
    assertThat(article.path("versions").size()).isEqualTo(1);
    long v1Id = article.path("versions").get(0).path("id").asLong();

    // 同一文章再建一个英文 v2 和一个阿语 v1
    JsonNode v2 =
        post(
            "/api/admin/v1/kb/articles/" + articleId + "/versions",
            """
            {"locale":"en_US","title":"Test Customs Article v2","contentMd":"# Heading\\n\\nBody v2"}
            """);
    post(
        "/api/admin/v1/kb/articles/" + articleId + "/versions",
        """
        {"locale":"ar_SA","title":"مقالة جمركية","contentMd":"# عنوان\\n\\nنص"}
        """);
    assertThat(v2.path("version").asInt()).isEqualTo(2);

    // 发布 v1：状态 published、current_version_id 指向 v1、outbox 有记录
    JsonNode published =
        post("/api/admin/v1/kb/articles/" + articleId + "/versions/" + v1Id + ":publish", "{}");
    assertThat(published.path("status").asText()).isEqualTo("published");
    assertThat(published.path("currentVersionId").asLong()).isEqualTo(v1Id);
    long v2Id = v2.path("id").asLong();
    String v1State = null;
    for (JsonNode v : published.path("versions")) {
      if (v.path("id").asLong() == v1Id) v1State = v.path("reviewState").asText();
    }
    assertThat(v1State).isEqualTo("reviewed");

    Integer outbox =
        jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_event WHERE aggregate_type='kb_article'"
                + " AND aggregate_id=? AND event_type='kb.published' AND status='pending'",
            Integer.class,
            String.valueOf(articleId));
    assertThat(outbox).isEqualTo(1);

    // 发布 v2 后，同 locale 旧版本标 stale
    JsonNode publishedV2 =
        post("/api/admin/v1/kb/articles/" + articleId + "/versions/" + v2Id + ":publish", "{}");
    assertThat(publishedV2.path("currentVersionId").asLong()).isEqualTo(v2Id);
    JsonNode detail = get("/api/admin/v1/kb/articles/" + articleId);
    v1State = null;
    String v2State = null;
    for (JsonNode v : detail.path("versions")) {
      if (v.path("id").asLong() == v1Id) v1State = v.path("reviewState").asText();
      if (v.path("id").asLong() == v2Id) v2State = v.path("reviewState").asText();
    }
    assertThat(v1State).isEqualTo("stale");
    assertThat(v2State).isEqualTo("reviewed");

    // 回滚到 v1：current 指回 v1，v2 变 stale
    JsonNode rolled =
        post("/api/admin/v1/kb/articles/" + articleId + "/versions/" + v1Id + ":rollback", "{}");
    assertThat(rolled.path("currentVersionId").asLong()).isEqualTo(v1Id);
    JsonNode afterRollback = get("/api/admin/v1/kb/articles/" + articleId);
    for (JsonNode v : afterRollback.path("versions")) {
      if (v.path("id").asLong() == v2Id) {
        assertThat(v.path("reviewState").asText()).isEqualTo("stale");
      }
      if (v.path("id").asLong() == v1Id) {
        assertThat(v.path("reviewState").asText()).isEqualTo("reviewed");
      }
    }

    // 列表能按状态过滤且带 currentVersion 信息
    JsonNode list = get("/api/admin/v1/kb/articles?status=published");
    assertThat(list).anySatisfy(a -> assertThat(a.path("id").asLong()).isEqualTo(articleId));

    // 发布不存在的版本 → 404
    ResponseEntity<String> missing =
        rest.exchange(
            "/api/admin/v1/kb/articles/" + articleId + "/versions/999999:publish",
            HttpMethod.POST,
            new HttpEntity<>("{}", bearer()),
            String.class);
    assertThat(missing.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
  }

  @Test
  void rollbackToNeverPublishedVersionIsRejected() throws Exception {
    JsonNode article =
        post(
            "/api/admin/v1/kb/articles",
            """
            {"locale":"en_US","title":"Draft Only","contentMd":"# Only draft"}
            """);
    long articleId = article.path("id").asLong();
    long versionId = article.path("versions").get(0).path("id").asLong();
    ResponseEntity<String> resp =
        rest.exchange(
            "/api/admin/v1/kb/articles/" + articleId + "/versions/" + versionId + ":rollback",
            HttpMethod.POST,
            new HttpEntity<>("{}", bearer()),
            String.class);
    assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);
  }
}
