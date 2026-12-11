package com.wmcs.server.api.user;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import com.wmcs.common.trace.TraceIds;
import com.wmcs.server.session.Conversation;
import com.wmcs.server.session.MessageTurnService;
import com.wmcs.server.session.SessionService;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.io.IOException;
import java.io.OutputStream;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 用户端发消息（M3-T3.2，方案 §7.1 / §9.1）：{@code Accept: text/event-stream}，事件透传 Python 回合输出，
 * 收到完成事件后机器人消息落库；Python 不可用时 Java 兜底话术。
 */
@RestController
@RequestMapping("/api/u/v1")
public class UserMessageController {

  public record SendMessageRequest(
      @NotBlank String clientMsgId, String type, @NotBlank String text) {}

  private final SessionService sessionService;
  private final MessageTurnService turnService;
  private final ObjectMapper objectMapper;

  public UserMessageController(
      SessionService sessionService, MessageTurnService turnService, ObjectMapper objectMapper) {
    this.sessionService = sessionService;
    this.turnService = turnService;
    this.objectMapper = objectMapper;
  }

  @PostMapping("/conversations/{conversationId}/messages")
  public void send(
      @RequestHeader(value = "Authorization", required = false) String authorization,
      @PathVariable String conversationId,
      @Valid @RequestBody SendMessageRequest request,
      HttpServletResponse response)
      throws IOException {
    Conversation conversation = sessionService.requireOwned(authorization, conversationId);
    if (!"bot".equals(conversation.getStatus())) {
      throw new BizException(ErrorCode.CONV_CLOSED, "conversation is not in bot state");
    }

    response.setStatus(HttpServletResponse.SC_OK);
    response.setContentType("text/event-stream;charset=UTF-8");
    response.setCharacterEncoding("UTF-8");
    response.setHeader("Cache-Control", "no-cache");
    response.setHeader("X-Accel-Buffering", "no"); // Nginx 不缓冲 SSE
    OutputStream out = response.getOutputStream();

    String traceId = TraceIds.current();
    turnService.executeTurn(
        conversation,
        request.clientMsgId(),
        request.text(),
        traceId,
        (name, data) -> MessageTurnService.writeEvent(out, name, data));
  }

  @PostMapping("/conversations/{conversationId}/handoff")
  public void handoff(
      @RequestHeader(value = "Authorization", required = false) String authorization,
      @PathVariable String conversationId) {
    sessionService.requireOwned(authorization, conversationId);
    // MVP：接口保留，二期实现入队（方案 §7.1 / §9.2）
    throw new BizException(ErrorCode.CONV_HANDOFF_DISABLED, null);
  }
}
