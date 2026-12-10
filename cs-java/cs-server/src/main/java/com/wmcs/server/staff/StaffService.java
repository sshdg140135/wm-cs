package com.wmcs.server.staff;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.wmcs.common.error.BizException;
import com.wmcs.common.error.ErrorCode;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

/** 管理端账号认证（userCode + bcrypt，方案 §4）。 */
@Service
public class StaffService {

  private final StaffMapper staffMapper;
  private final PasswordEncoder passwordEncoder;

  public StaffService(StaffMapper staffMapper, PasswordEncoder passwordEncoder) {
    this.staffMapper = staffMapper;
    this.passwordEncoder = passwordEncoder;
  }

  /** 认证失败不区分「用户不存在 / 密码错 / 已停用」，统一 401 防枚举。 */
  public Staff authenticate(String userCode, String password) {
    Staff staff =
        staffMapper.selectOne(
            Wrappers.<Staff>lambdaQuery().eq(Staff::getUserCode, userCode).last("LIMIT 1"));
    if (staff == null
        || staff.getStatus() == null
        || staff.getStatus() != 1
        || !passwordEncoder.matches(password, staff.getPasswordHash())) {
      throw new BizException(ErrorCode.AUTH_UNAUTHORIZED, "invalid userCode or password");
    }
    return staff;
  }
}
