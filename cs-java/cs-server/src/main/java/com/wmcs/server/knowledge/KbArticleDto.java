package com.wmcs.server.knowledge;

import java.util.List;

/** 文章出参（契约见 api/openapi-admin.yaml kb 段）。 */
public record KbArticleDto(
    long id,
    String category,
    List<String> tags,
    String status,
    Long currentVersionId,
    Integer currentVersion,
    String locale,
    String title,
    String createdBy,
    String createdAt,
    String updatedAt,
    List<VersionDto> versions) {

  public record VersionDto(
      long id,
      long articleId,
      String locale,
      String title,
      String contentMd,
      int version,
      String reviewState,
      String publishedAt,
      String createdAt) {}
}
