package com.wmcs.server.knowledge;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;

/** FAQ 答案（V1 faq_answer）：(faq_id, locale) 唯一。 */
@TableName("faq_answer")
public class FaqAnswer {

  @TableId(type = IdType.AUTO)
  private Long id;

  private Long faqId;
  private String locale;
  private String answerMd;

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

  public String getAnswerMd() {
    return answerMd;
  }

  public void setAnswerMd(String answerMd) {
    this.answerMd = answerMd;
  }
}
