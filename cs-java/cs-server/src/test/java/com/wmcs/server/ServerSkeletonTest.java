package com.wmcs.server;

import static org.assertj.core.api.Assertions.assertThat;

import com.wmcs.common.error.ErrorCode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ServerSkeletonTest {

  @Autowired private TestRestTemplate rest;

  @Test
  void healthzAndReadyzAreUp() {
    assertThat(rest.getForEntity("/healthz", String.class).getBody()).contains("\"ok\"");
    assertThat(rest.getForEntity("/readyz", String.class).getBody()).contains("\"ready\"");
  }

  @Test
  void traceIdIsGeneratedAndEchoed() {
    ResponseEntity<String> resp = rest.getForEntity("/healthz", String.class);
    assertThat(resp.getHeaders().getFirst("X-Trace-Id")).matches("[0-9a-f]{32}");
  }

  @Test
  void upstreamTraceparentIsPropagated() {
    HttpHeaders headers = new HttpHeaders();
    headers.set("traceparent", "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01");
    ResponseEntity<String> resp =
        rest.exchange("/healthz", HttpMethod.GET, new HttpEntity<>(headers), String.class);
    assertThat(resp.getHeaders().getFirst("X-Trace-Id"))
        .isEqualTo("4bf92f3577b34da6a3ce929d0e0e4736");
  }

  @Test
  void errorCodesAreWellFormed() {
    for (ErrorCode ec : ErrorCode.values()) {
      assertThat(ec.code()).matches("^CS-[A-Z]+-\\d{3}$");
    }
    assertThat(ErrorCode.OK.httpStatus()).isEqualTo(HttpStatus.OK.value());
  }
}
