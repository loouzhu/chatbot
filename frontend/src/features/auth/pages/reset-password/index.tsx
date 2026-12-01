import { useState, type FormEvent } from "react";
import { ArrowLeftOutlined, LockOutlined } from "@ant-design/icons";
import { Button } from "antd";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useMessageApi } from "@/app/context";
import { authApi } from "../../api/authApi";
import { AuthLayout } from "../../components/AuthLayout";
import { FormField } from "../../components/FormField";
import { StatusMessage } from "../../components/StatusMessage";
import { validatePassword, type FieldErrors } from "../../utils/validation";
import sharedStyles from "../../styles/index.module.less";

type ResetField = "password" | "confirmPassword";

interface ResetLocationState {
  email?: string;
  resetToken?: string;
}

export function ResetPasswordPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const messageApi = useMessageApi();
  const { email, resetToken } = (location.state as ResetLocationState | null) ?? {};
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [errors, setErrors] = useState<FieldErrors<ResetField>>({});
  const [requestError, setRequestError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email || !resetToken || submitting) return;

    const nextErrors: FieldErrors<ResetField> = {
      password: validatePassword(password),
    };
    if (!confirmPassword) nextErrors.confirmPassword = "请再次输入新密码";
    else if (password !== confirmPassword)
      nextErrors.confirmPassword = "两次输入的密码不一致";
    setErrors(nextErrors);
    setRequestError("");
    if (Object.values(nextErrors).some(Boolean)) return;

    setSubmitting(true);
    try {
      await authApi.resetPassword({
        email,
        resetToken,
        newPassword: password,
        confirmPassword,
      });
      messageApi.success("密码已重新设置，请使用新密码登录");
      navigate("/auth/login", { replace: true });
    } catch (error) {
      setRequestError(error instanceof Error ? error.message : "密码重置失败");
    } finally {
      setSubmitting(false);
    }
  }

  if (!email || !resetToken) {
    return (
      <AuthLayout
        eyebrow="链接失效"
        title="请重新验证身份"
        description="当前没有有效的密码重置凭证，请返回找回密码页面。"
        compact
      >
        <Link to="/auth/forgot-password">
          <Button className={sharedStyles.primaryButton} type="primary" block>
            重新验证
          </Button>
        </Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      eyebrow="最后一步"
      title="设置新密码"
      description="新密码需为 8–16 位，并至少包含两类字符。"
      compact
      footer={
        <Link className={sharedStyles.backLink} to="/auth/login">
          <ArrowLeftOutlined /> 返回登录
        </Link>
      }
    >
      <form
        className={sharedStyles.authForm}
        onSubmit={handleSubmit}
        noValidate
      >
        {requestError && (
          <StatusMessage type="error">{requestError}</StatusMessage>
        )}
        <FormField
          label="新密码"
          type="password"
          icon={<LockOutlined />}
          placeholder="请输入新密码"
          autoComplete="new-password"
          value={password}
          error={errors.password}
          readOnly={submitting}
          onChange={(event) => {
            setPassword(event.target.value);
            setErrors({});
          }}
        />
        <FormField
          label="确认新密码"
          type="password"
          icon={<LockOutlined />}
          placeholder="请再次输入新密码"
          autoComplete="new-password"
          value={confirmPassword}
          error={errors.confirmPassword}
          readOnly={submitting}
          onChange={(event) => {
            setConfirmPassword(event.target.value);
            setErrors((current) => ({
              ...current,
              confirmPassword: undefined,
            }));
          }}
        />
        <Button
          className={sharedStyles.primaryButton}
          type="primary"
          htmlType="submit"
          loading={submitting}
          block
        >
          确认修改
        </Button>
      </form>
    </AuthLayout>
  );
}
