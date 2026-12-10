package com.wmcs.server.config;

import com.fasterxml.jackson.databind.JsonNode;

/** 配置条目出参（契约见 api/openapi-admin.yaml ConfigEntry）。 */
public record ConfigEntryDto(
    String key, JsonNode value, int version, String updatedBy, String updatedAt) {}
