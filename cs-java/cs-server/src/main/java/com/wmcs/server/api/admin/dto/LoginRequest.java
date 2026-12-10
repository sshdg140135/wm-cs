package com.wmcs.server.api.admin.dto;

import jakarta.validation.constraints.NotBlank;

public record LoginRequest(@NotBlank String userCode, @NotBlank String password) {}
