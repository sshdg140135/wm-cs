package com.wmcs.server.api.user;

import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.session.Conversation;
import com.wmcs.server.session.SessionDto;
import com.wmcs.server.session.SessionService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 用户端会话 API（M3-T3.1/T3.3/T3.4，方案 §7.1 / §9.1 / §9.4）： 匿名 token、创建会话、历史分页（beforeSeq /
 * afterSeq）、切换回复语种；消息发送（SSE）在 T3.2 接入。
 */
@RestController
@RequestMapping("/api/u/v1")
public class UserSessionController {

  public record SessionRequest(String locale) {}

  public record ConversationRequest(String locale) {}

  public record ReplyLocaleRequest(@NotBlank String locale) {}

  private final SessionService sessionService;

  public UserSessionController(SessionService sessionService) {
    this.sessionService = sessionService;
  }

  @PostMapping("/sessions")
  public ApiResponse<SessionDto.SessionBootstrap> sessions(
      @RequestBody(required = false) SessionRequest request) {
    String locale = request == null ? null : request.locale();
    return ApiResponse.ok(sessionService.bootstrap(locale));
  }

  @PostMapping("/conversations")
  public ApiResponse<SessionDto.ConversationCreated> createConversation(
      @RequestHeader(value = "Authorization", required = false) String authorization,
      @RequestBody(required = false) ConversationRequest request) {
    String locale = request == null ? null : request.locale();
    return ApiResponse.ok(sessionService.createConversation(authorization, locale));
  }

  @GetMapping("/conversations/{conversationId}/messages")
  public ApiResponse<SessionDto.MessagePage> messages(
      @RequestHeader(value = "Authorization", required = false) String authorization,
      @PathVariable String conversationId,
      @RequestParam(required = false) Integer beforeSeq,
      @RequestParam(required = false) Integer afterSeq,
      @RequestParam(required = false) Integer limit) {
    Conversation conversation = sessionService.requireOwned(authorization, conversationId);
    return ApiResponse.ok(sessionService.history(conversation, beforeSeq, afterSeq, limit));
  }

  @PutMapping("/conversations/{conversationId}/reply-locale")
  public ApiResponse<SessionDto.ReplyLocaleUpdate> replyLocale(
      @RequestHeader(value = "Authorization", required = false) String authorization,
      @PathVariable String conversationId,
      @Valid @RequestBody ReplyLocaleRequest request) {
    Conversation conversation = sessionService.requireOwned(authorization, conversationId);
    return ApiResponse.ok(sessionService.updateReplyLocale(conversation, request.locale()));
  }
}
