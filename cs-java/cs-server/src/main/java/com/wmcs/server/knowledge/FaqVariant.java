package com.wmcs.server.knowledge;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;

/** FAQ 问法（V1 faq_variant）：同一 FAQ 可有同 locale 多条问法。 */
@TableName("faq_variant")
public class FaqVariant {

  @TableId(type = IdType.AUTO)
  private Long id;

  private Long faqId;
  private String locale;
  private String question;

  public Long getId() {
    return id;
  }

  public void setId(Long id) {
    this.id = id;
  }

  public Long getFaqId() {
    return faqId;
  }

  public void setFaqId(Long faqId) {
    this.faqId = faqId;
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
}
