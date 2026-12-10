package com.wmcs.server.infra.config;

import com.wmcs.common.id.SnowflakeIdGenerator;
import java.time.ZoneOffset;
import java.util.TimeZone;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CoreConfig {

  /** 全库 UTC（方案 §4）；JVM 时区非 UTC 时统一纠正。 */
  @Bean
  public TimeZone utcTimeZone() {
    TimeZone utc = TimeZone.getTimeZone(ZoneOffset.UTC);
    TimeZone.setDefault(utc);
    return utc;
  }

  /** MVP 单实例固定 workerId=0；多实例部署时由环境变量分发。 */
  @Bean
  public SnowflakeIdGenerator snowflakeIdGenerator(@Value("${wmcs.worker-id:0}") long workerId) {
    return new SnowflakeIdGenerator(workerId);
  }
}
