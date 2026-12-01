import type {
  EmailCodeLoginInput,
  LoginResponse,
  PasswordLoginInput,
  PasswordResetVerification,
  RegisterInput,
  ResetPasswordInput,
  SendVerifyCodeResponse,
} from "../types";
import { request } from "@shared/utils/request";

export const authApi = {
  // 账密登录
  async loginWithPassword(input: PasswordLoginInput) {
    return request<LoginResponse>("/auth/session", {
      method: "POST",
      body: { username: input.username, password: input.password },
    });
  },

  // 验证码登录
  async loginWithEmailCode(input: EmailCodeLoginInput) {
    return request<LoginResponse>("/auth/session", {
      method: "POST",
      body: { email: input.email, verify_code: input.verifyCode },
    });
  },

  // 发送登录验证码
  async requestLoginCode(email: string): Promise<SendVerifyCodeResponse> {
    return request<SendVerifyCodeResponse>("/auth/verification-code", {
      method: "POST",
      body: { email, username: email, purpose: "login" },
    });
  },

  // 发送注册验证码
  async requestRegistrationCode(
    email: string,
    username: string,
  ): Promise<SendVerifyCodeResponse> {
    return request<SendVerifyCodeResponse>("/auth/verification-code", {
      method: "POST",
      body: { email, username, purpose: "register" },
    });
  },

  // 注册
  async register(input: RegisterInput): Promise<void> {
    return request<void>("/auth/user", {
      method: "POST",
      body: {
        email: input.email,
        username: input.username,
        password: input.password,
        confirm_password: input.confirmPassword,
        verify_code: input.verifyCode,
      },
    });
  },

  // 密码重置
  async requestPasswordReset(email: string): Promise<SendVerifyCodeResponse> {
    return request<SendVerifyCodeResponse>("/auth/verification-code", {
      method: "POST",
      body: { email, username: email, purpose: "password_reset" },
    });
  },

  // 验证密码重置
  async verifyPasswordReset(
    email: string,
    verifyCode: string,
  ): Promise<PasswordResetVerification> {
    const response = await request<{ reset_token: string } | null>(
      "/auth/password-reset/verify",
      { body: { email, verify_code: verifyCode } },
    );
    if (!response?.reset_token) throw new Error("验证失败，请重新获取验证码");
    return { resetToken: response.reset_token };
  },

  // 重置密码
  async resetPassword(input: ResetPasswordInput): Promise<void> {
    return request<void>("/auth/password-reset/complete", {
      body: {
        email: input.email,
        reset_token: input.resetToken,
        new_password: input.newPassword,
        confirm_password: input.confirmPassword,
      },
    });
  },

  // 退出登陆
  async logout() {
    return request("/auth/session", { method: "DELETE", auth: true });
  },
};
