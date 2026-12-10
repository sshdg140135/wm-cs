package com.wmcs.server.bot;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import java.time.LocalDateTime;

/** Bot 版本（V1 bot_version：不可变快照，发布时冻结 snapshot_json）。 */
@TableName("bot_version")
public class BotVersion {

  @TableId(type = IdType.AUTO)
  private Long id;

  private Long botId;
  private Integer version;
  private String flowRef;
  private String promptSetRef;
  private String modelPolicyJson;
  private String thresholdsJson;
  private String toolsJson;
  private String handoffRuleSetRef;
  private String snapshotJson;
  private String status;
  private LocalDateTime publishedAt;
  private String createdBy;
  private LocalDateTime createdAt;

  public Long getId() {
    return id;
  }

  public void setId(Long id) {
    this.id = id;
  }

  public Long getBotId() {
    return botId;
  }

  public void setBotId(Long botId) {
    this.botId = botId;
  }

  public Integer getVersion() {
    return version;
  }

  public void setVersion(Integer version) {
    this.version = version;
  }

  public String getFlowRef() {
    return flowRef;
  }

  public void setFlowRef(String flowRef) {
    this.flowRef = flowRef;
  }

  public String getPromptSetRef() {
    return promptSetRef;
  }

  public void setPromptSetRef(String promptSetRef) {
    this.promptSetRef = promptSetRef;
  }

  public String getModelPolicyJson() {
    return modelPolicyJson;
  }

  public void setModelPolicyJson(String modelPolicyJson) {
    this.modelPolicyJson = modelPolicyJson;
  }

  public String getThresholdsJson() {
    return thresholdsJson;
  }

  public void setThresholdsJson(String thresholdsJson) {
    this.thresholdsJson = thresholdsJson;
  }

  public String getToolsJson() {
    return toolsJson;
  }

  public void setToolsJson(String toolsJson) {
    this.toolsJson = toolsJson;
  }

  public String getHandoffRuleSetRef() {
    return handoffRuleSetRef;
  }

  public void setHandoffRuleSetRef(String handoffRuleSetRef) {
    this.handoffRuleSetRef = handoffRuleSetRef;
  }

  public String getSnapshotJson() {
    return snapshotJson;
  }

  public void setSnapshotJson(String snapshotJson) {
    this.snapshotJson = snapshotJson;
  }

  public String getStatus() {
    return status;
  }

  public void setStatus(String status) {
    this.status = status;
  }

  public LocalDateTime getPublishedAt() {
    return publishedAt;
  }

  public void setPublishedAt(LocalDateTime publishedAt) {
    this.publishedAt = publishedAt;
  }

  public String getCreatedBy() {
    return createdBy;
  }

  public void setCreatedBy(String createdBy) {
    this.createdBy = createdBy;
  }

  public LocalDateTime getCreatedAt() {
    return createdAt;
  }

  public void setCreatedAt(LocalDateTime createdAt) {
    this.createdAt = createdAt;
  }
}
