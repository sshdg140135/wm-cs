package com.wmcs.server.knowledge;

import java.util.List;

/** FAQ 出参（契约见 api/openapi-admin.yaml kb 段）。 */
public record FaqDto(
    long id,
    String category,
    int priority,
    String status,
    String effectiveFrom,
    String effectiveTo,
    String createdAt,
    String updatedAt,
    List<VariantDto> variants,
    List<AnswerDto> answers) {

  public record VariantDto(long id, String locale, String question) {}

  public record AnswerDto(long id, String locale, String answerMd) {}
}
