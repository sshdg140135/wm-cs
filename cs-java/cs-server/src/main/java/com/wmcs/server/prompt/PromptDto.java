package com.wmcs.server.prompt;

/** Prompt 出参（契约见 api/openapi-admin.yaml）。 */
public record PromptDto(
    long id,
    String code,
    String scene,
    String locale,
    String content,
    int version,
    String status,
    String createdAt) {}
