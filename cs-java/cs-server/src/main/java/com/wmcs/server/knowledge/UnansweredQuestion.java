package com.wmcs.server.knowledge;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import java.time.LocalDateTime;

/** 未命中问题（V1 unanswered_question，design.md §7.3）：由 Python 侧 no_answer 路径写入，管理端只读+标记。 */
@TableName("unanswered_question")
public class UnansweredQuestion {

  @TableId(type = IdType.AUTO)
  private Long id;

  private String locale;
  private String question;
  private String clusterId;
  private Integer resolved;
  private LocalDateTime createdAt;

  public Long getId() {
    return id;
  }

  public void setId(Long id) {
    this.id = id;
  }

  public String getLocale() {
    return locale;
  }

  public void setLocale(String locale) {
    this.locale = locale;
  }

  public String getQuestion() {
    return question;
  }

  public void setQuestion(String question) {
    this.question = question;
  }

  public String getClusterId() {
    return clusterId;
  }

  public void setClusterId(String clusterId) {
    this.clusterId = clusterId;
  }

  public Integer getResolved() {
    return resolved;
  }

  public void setResolved(Integer resolved) {
    this.resolved = resolved;
  }

  public LocalDateTime getCreatedAt() {
    return createdAt;
  }

  public void setCreatedAt(LocalDateTime createdAt) {
    this.createdAt = createdAt;
  }
}
