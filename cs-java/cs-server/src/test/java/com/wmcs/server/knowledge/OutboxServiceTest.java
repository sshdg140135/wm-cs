package com.wmcs.server.knowledge;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.atLeastOnce;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

import com.wmcs.server.outbox.EventPublisher;
import com.wmcs.server.outbox.OutboxService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;

/** T1.6 验收：outbox 轮询把 pending 事件发布出去并置为 sent；失败保留 pending 并累计重试。 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OutboxServiceTest {

  @Autowired private OutboxService outboxService;
  @Autowired private JdbcTemplate jdbc;
  @MockBean private EventPublisher publisher;

  private long insertEvent(String payload) {
    jdbc.update(
        "INSERT INTO outbox_event (aggregate_type, aggregate_id, event_type, payload_json,"
            + " status, retry_count) VALUES ('kb_article','42','kb.published',?, 'pending', 0)",
        payload);
    return jdbc.queryForObject(
        "SELECT MAX(id) FROM outbox_event WHERE aggregate_type='kb_article' AND aggregate_id='42'",
        Long.class);
  }

  @Test
  void pollMarksSentOnSuccess() {
    long id = insertEvent("{\"type\":\"article\",\"id\":42}");
    outboxService.pollOnce();
    // pollOnce 会处理库里全部 pending 行（其他测试也会留下），只验证自己这条
    verify(publisher, atLeastOnce()).send(eq("kb_events"), eq("kb_article:42"), anyString());
    String status =
        jdbc.queryForObject("SELECT status FROM outbox_event WHERE id=?", String.class, id);
    assertThat(status).isEqualTo("sent");
  }

  @Test
  void pollKeepsPendingAndCountsRetryOnFailure() {
    long id = insertEvent("{\"type\":\"article\",\"id\":42}");
    doThrow(new RuntimeException("mq down"))
        .when(publisher)
        .send(anyString(), anyString(), anyString());
    outboxService.pollOnce();
    String status =
        jdbc.queryForObject("SELECT status FROM outbox_event WHERE id=?", String.class, id);
    Integer retry =
        jdbc.queryForObject("SELECT retry_count FROM outbox_event WHERE id=?", Integer.class, id);
    assertThat(status).isEqualTo("pending");
    assertThat(retry).isEqualTo(1);
  }
}
