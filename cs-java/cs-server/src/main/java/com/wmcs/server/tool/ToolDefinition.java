package com.wmcs.server.tool;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import java.time.LocalDateTime;

/** 工具定义（V1 tool_definition + V2 mock_fault 列）。 */
@TableName("tool_definition")
public class ToolDefinition {

  @TableId(type = IdType.AUTO)
  private Long id;

  private String code;
  private String contractJson;
  private String mode;
  private String mockFault;
  private Integer status;
  private LocalDateTime updatedAt;

  public Long getId() {
    return id;
  }

  public void setId(Long id) {
    this.id = id;
  }

  public String getCode() {
    return code;
  }

  public void setCode(String code) {
    this.code = code;
  }

  public String getContractJson() {
    return contractJson;
  }

  public void setContractJson(String contractJson) {
    this.contractJson = contractJson;
  }

  public String getMode() {
    return mode;
  }

  public void setMode(String mode) {
    this.mode = mode;
  }

  public String getMockFault() {
    return mockFault;
  }

  public void setMockFault(String mockFault) {
    this.mockFault = mockFault;
  }

  public Integer getStatus() {
    return status;
  }

  public void setStatus(Integer status) {
    this.status = status;
  }

  public LocalDateTime getUpdatedAt() {
    return updatedAt;
  }

  public void setUpdatedAt(LocalDateTime updatedAt) {
    this.updatedAt = updatedAt;
  }
}
