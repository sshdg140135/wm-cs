package com.wmcs.server.tool;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Set;
import org.springframework.stereotype.Service;

/**
 * 工具定义管理（M1-T1.3）：CRUD + Mock 故障开关（方案 §7.5：timeout / error / empty）。
 *
 * <p>故障开关是演练与评测用的运行时行为，T2.13 的工具运行时会读取 mock_fault 决定 Mock 返回值。
 */
@Service
public class ToolService {

  public static final Set<String> FAULTS = Set.of("none", "timeout", "error", "empty");
  public static final Set<String> MODES = Set.of("mock", "real");
  private static final DateTimeFormatter TS =
      DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

  private final ToolDefinitionMapper mapper;
  private final ObjectMapper objectMapper;

  public ToolService(ToolDefinitionMapper mapper, ObjectMapper objectMapper) {
    this.mapper = mapper;
    this.objectMapper = objectMapper;
  }

  public List<ToolDto> list() {
    return mapper
        .selectList(Wrappers.<ToolDefinition>lambdaQuery().orderByAsc(ToolDefinition::getCode))
        .stream()
        .map(this::toDto)
        .toList();
  }

  public ToolDto get(String code) {
    return toDto(requireTool(code));
  }

  public ToolDto create(String code, JsonNode contract, String mode, String mockFault) {
    if (mapper.selectCount(Wrappers.<ToolDefinition>lambdaQuery().eq(ToolDefinition::getCode, code))
        > 0) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "tool code already exists: " + code);
    }
    ToolDefinition t = new ToolDefinition();
    t.setCode(code);
    t.setContractJson(contract.toString());
    t.setMode(validateMode(mode));
    t.setMockFault(validateFault(mockFault));
    t.setStatus(1);
    mapper.insert(t);
    return toDto(mapper.selectById(t.getId()));
  }

  public ToolDto update(String code, JsonNode contract, String mode, String mockFault) {
    ToolDefinition t = requireTool(code);
    if (contract != null) {
      t.setContractJson(contract.toString());
    }
    if (mode != null) {
      t.setMode(validateMode(mode));
    }
    if (mockFault != null) {
      t.setMockFault(validateFault(mockFault));
    }
    mapper.updateById(t);
    return toDto(mapper.selectById(t.getId()));
  }

  public ToolDto setFault(String code, String mockFault) {
    ToolDefinition t = requireTool(code);
    t.setMockFault(validateFault(mockFault));
    mapper.updateById(t);
    return toDto(mapper.selectById(t.getId()));
  }

  private static String validateFault(String fault) {
    if (fault == null) {
      return "none";
    }
    if (!FAULTS.contains(fault)) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "mockFault must be one of " + FAULTS);
    }
    return fault;
  }

  private static String validateMode(String mode) {
    if (mode == null) {
      return "mock";
    }
    if (!MODES.contains(mode)) {
      throw new BizException(ErrorCode.REQ_BAD_REQUEST, "mode must be one of " + MODES);
    }
    return mode;
  }

  private ToolDefinition requireTool(String code) {
    return mapper
        .selectList(
            Wrappers.<ToolDefinition>lambdaQuery()
                .eq(ToolDefinition::getCode, code)
                .last("LIMIT 1"))
        .stream()
        .findFirst()
        .orElseThrow(() -> new BizException(ErrorCode.REQ_NOT_FOUND, "tool not found: " + code));
  }

  private ToolDto toDto(ToolDefinition t) {
    JsonNode contract;
    try {
      contract = objectMapper.readTree(t.getContractJson());
    } catch (JsonProcessingException e) {
      throw new BizException(ErrorCode.SYS_INTERNAL, "tool contract JSON is invalid");
    }
    LocalDateTime at = t.getUpdatedAt();
    return new ToolDto(
        t.getId(),
        t.getCode(),
        contract,
        t.getMode(),
        t.getMockFault(),
        t.getStatus() == null ? 0 : t.getStatus(),
        at == null ? null : at.atOffset(ZoneOffset.UTC).format(TS));
  }
}
