package com.wmcs.server.api.admin;

import com.wmcs.common.api.ApiResponse;
import com.wmcs.server.api.admin.dto.LoginRequest;
import com.wmcs.server.api.admin.dto.LoginResponse;
import com.wmcs.server.infra.auth.JwtService;
import com.wmcs.server.staff.Staff;
import com.wmcs.server.staff.StaffService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** 管理端登录（M0-T0.8）：userCode + bcrypt → HS256 JWT（8h）。 */
@RestController
@RequestMapping("/api/admin/v1/auth")
public class AuthController {

  private final StaffService staffService;
  private final JwtService jwtService;

  public AuthController(StaffService staffService, JwtService jwtService) {
    this.staffService = staffService;
    this.jwtService = jwtService;
  }

  @PostMapping("/login")
  public ApiResponse<LoginResponse> login(@Valid @RequestBody LoginRequest request) {
    Staff staff = staffService.authenticate(request.userCode(), request.password());
    String token = jwtService.issue(staff.getId(), staff.getUserCode(), staff.getRole());
    return ApiResponse.ok(
        new LoginResponse(
            token,
            new LoginResponse.UserInfo(staff.getUserCode(), staff.getName(), staff.getRole())));
  }
}
