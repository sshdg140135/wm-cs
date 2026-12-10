package com.wmcs.server.bot;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;

/** 智能体实例（V1 bot 表；MVP 单实例 bot_main）。 */
@TableName("bot")
public class Bot {

  @TableId(type = IdType.AUTO)
  private Long id;

  private String code;
  private String name;
  private Integer status;
  private Long currentVersionId;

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

  public String getName() {
    return name;
  }

  public void setName(String name) {
    this.name = name;
  }

  public Integer getStatus() {
    return status;
  }

  public void setStatus(Integer status) {
    this.status = status;
  }

  public Long getCurrentVersionId() {
    return currentVersionId;
  }

  public void setCurrentVersionId(Long currentVersionId) {
    this.currentVersionId = currentVersionId;
  }
}
