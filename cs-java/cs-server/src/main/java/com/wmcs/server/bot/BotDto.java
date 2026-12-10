package com.wmcs.server.bot;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;

/** Bot 与管理端出参（契约见 api/openapi-admin.yaml）。 */
public record BotDto(
    long id,
    String code,
    String name,
    int status,
    Long currentVersionId,
    Integer currentVersion,
    String updatedAt) {

  public record BotVersionDto(
      long id,
      long botId,
      int version,
      String flowRef,
      String promptSetRef,
      JsonNode modelPolicy,
      JsonNode thresholds,
      JsonNode tools,
      String handoffRuleSetRef,
      JsonNode snapshot,
      String status,
      String publishedAt,
      String createdBy,
      String createdAt) {}

  /** 两版本间单个字段的差异；changed=false 时 from/to 相同。 */
  public record DiffEntry(String field, JsonNode from, JsonNode to, boolean changed) {}

  public record VersionDiff(
      long botId, BotVersionDto from, BotVersionDto to, List<DiffEntry> fields) {}
}
