package com.wmcs.server.session;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import java.time.LocalDateTime;

/** 会话（V1 conversation；M3-T3.1）。public_id 为对外 ULID。 */
@TableName("conversation")
public class Conversation {

  @TableId(type = IdType.AUTO)
  private Long id;

  private String publicId;
  private Long botVersionId;
  private String anonymousToken;
  private String replyLocale;
  private String stateJson;
  private String status;
  private String closedReason;
  private LocalDateTime startedAt;
  private LocalDateTime closedAt;

  public Long getId() {
    return id;
  }

  public void setId(Long id) {
    this.id = id;
  }

  public String getPublicId() {
    return publicId;
  }

  public void setPublicId(String publicId) {
    this.publicId = publicId;
  }

  public Long getBotVersionId() {
    return botVersionId;
  }

  public void setBotVersionId(Long botVersionId) {
    this.botVersionId = botVersionId;
  }

  public String getAnonymousToken() {
    return anonymousToken;
  }

  public void setAnonymousToken(String anonymousToken) {
    this.anonymousToken = anonymousToken;
  }

  public String getReplyLocale() {
    return replyLocale;
  }

  public void setReplyLocale(String replyLocale) {
    this.replyLocale = replyLocale;
  }

  public String getStateJson() {
    return stateJson;
  }

  public void setStateJson(String stateJson) {
    this.stateJson = stateJson;
  }

  public String getStatus() {
    return status;
  }

  public void setStatus(String status) {
    this.status = status;
  }

  public String getClosedReason() {
    return closedReason;
  }

  public void setClosedReason(String closedReason) {
    this.closedReason = closedReason;
  }

  public LocalDateTime getStartedAt() {
    return startedAt;
  }

  public void setStartedAt(LocalDateTime startedAt) {
    this.startedAt = startedAt;
  }

  public LocalDateTime getClosedAt() {
    return closedAt;
  }

  public void setClosedAt(LocalDateTime closedAt) {
    this.closedAt = closedAt;
  }
}
