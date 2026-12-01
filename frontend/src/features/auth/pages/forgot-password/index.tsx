import { useState, type FormEvent } from "react";
import {
  ArrowLeftOutlined,
  MailOutlined,
  SafetyCertificateOutlined,
} from "@ant-design/icons";
import { Button } from "antd";
import { Link, useNavigate } from "react-router-dom";
import { useMessageApi } from "@/app/context";
import { authApi } from "../../api/authApi";
import { AuthLayout } from "../../components/AuthLayout";
import { FormField } from "../../components/FormField";
import { StatusMessage } from "../../components/StatusMessage";
import { useVerificationCode } from "../../hooks/useVerificationCode";
import {
  validateEmail,
  validateEmailCode,
  type FieldErrors,
} from "../../utils/validation";
import styles from "../../styles/index.module.less";

type ForgotField = "email" | "emailCode";

export function ForgotPasswordPage() {
  const navigate = useNavigate();
  const messageApi = useMessageApi();
  const verification = useVerificationCode();
  const [email, setEmail] = useState("");
  const [emailCode, setEmailCode] = useState("");
  const [errors, setErrors] = useState<FieldErrors<ForgotField>>({});
  const [requestError, setRequestError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const pending = verification.sending || submitting;

  async function handleSendCode() {
    if (submitting || !verification.canSend) return;

    const emailError = validateEmail(email);
    setErrors((current) => ({ ...current, email: emailError }));
    setRequestError("");
    if (emailError) return;

    try {
      await verification.send(() => authApi.requestPasswordReset(email.trim()));
      setErrors((current) => ({ ...current, emailCode: undefined }));
      messageApi.info("如果邮箱已注册，验证码将发送到该邮箱");
    } catch (error) {
      setRequestError(
        error instanceof Error ? error.message : "验证码发送失败",
      );
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;

    const nextErrors: FieldErrors<ForgotField> = {
      email: validateEmail(email),
      emailCode: verification.hasSent
        ? validateEmailCode(emailCode)
        : "请先获取邮箱验证码",
    };
    setErrors(nextErrors);
    setRequestError("");
    if (Object.values(nextErrors).some(Boolean)) return;

    setSubmitting(true);
    try {
      const result = await authApi.verifyPasswordReset(email.trim(), emailCode);
      navigate("/auth/reset-password", {
        state: { email: email.trim(), resetToken: result.resetToken },
      });
    } catch (error) {
      setRequestError(
        error instanceof Error ? error.message : "验证失败，请稍后重试",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout
      title="重置密码"
      description="验证注册邮箱后，即可重新设置密码。"
      compact
      footer={
        <Link className={styles.backLink} to="/auth/login">
          <ArrowLeftOutlined /> 返回登录
        </Link>
      }
    >
      <form className={styles.authForm} onSubmit={handleSubmit} noValidate>
        {requestError && (
          <StatusMessage type="error">{requestError}</StatusMessage>
        )}

        <FormField
          label="注册邮箱"
          type="email"
          icon={<MailOutlined />}
          placeholder="name@example.com"
          autoComplete="email"
          value={email}
          error={errors.email}
          disabled={pending}
          onChange={(event) => {
            const nextEmail = event.target.value;
            if (nextEmail.trim() !== email.trim()) {
              verification.reset();
              setEmailCode("");
              setErrors({});
              setRequestError("");
            }
            setEmail(nextEmail);
          }}
        />
        <FormField
          label="邮箱验证码"
          inputMode="numeric"
          maxLength={6}
          icon={<SafetyCertificateOutlined />}
          placeholder="6 位验证码"
          autoComplete="one-time-code"
          value={emailCode}
          error={errors.emailCode}
          readOnly={submitting}
          onChange={(event) => {
            setEmailCode(event.target.value.replace(/\D/g, ""));
            setErrors((current) => ({ ...current, emailCode: undefined }));
          }}
          trailing={
            <Button
              className={styles.codeButton}
              onClick={handleSendCode}
              htmlType="button"
              disabled={submitting || !verification.canSend}
              size="small"
            >
              {verification.sending
                ? "发送中"
                : verification.countdown > 0
                  ? `${verification.countdown}s`
                  : "获取验证码"}
            </Button>
          }
        />

        <Button
          className={styles.primaryButton}
          type="primary"
          htmlType="submit"
          disabled={verification.sending}
          loading={submitting}
          block
        >
          验证并继续
        </Button>
      </form>
    </AuthLayout>
  );
}
