package com.wmcs.server.api.system;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** 存活与就绪探针（M0-T0.6）。就绪探针在后续任务中逐步加入依赖检查（MySQL/Redis/ES）。 */
@RestController
public class HealthController {

  @GetMapping("/healthz")
  public Map<String, String> healthz() {
    return Map.of("status", "ok");
  }

  @GetMapping("/readyz")
  public Map<String, String> readyz() {
    return Map.of("status", "ready");
  }
}
