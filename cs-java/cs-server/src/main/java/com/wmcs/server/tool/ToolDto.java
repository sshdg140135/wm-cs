package com.wmcs.server.tool;

import com.fasterxml.jackson.databind.JsonNode;

/** 工具定义出参（契约见 api/openapi-admin.yaml）。 */
public record ToolDto(
    long id,
    String code,
    JsonNode contract,
    String mode,
    String mockFault,
    int status,
    String updatedAt) {}
