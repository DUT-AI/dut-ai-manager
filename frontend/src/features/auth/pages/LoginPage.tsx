import { useState } from 'react';
import { Form, Input, Button, Card, Typography, message, Flex, Modal } from 'antd';
import { UserOutlined, LockOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { authService } from '../services/auth.service';
import { useAuth } from '../context/authContextState';
import type { LoginRequest } from '../types/auth.types';
import logo from '@/assets/logo.jpg';
import background from '@/assets/background.png';
import {
    ChristmasRobotLogo,
    LoginWinterCornerScene,
    LoginWreathOverlay,
    useSeasonalTheme,
} from '@/features/seasonal-theme';

const { Title, Text } = Typography;

function getApiErrorMessage(error: unknown, fallback: string): string {
    if (typeof error === 'object' && error !== null) {
        const axiosError = error as {
            response?: { data?: { message?: unknown } };
            message?: unknown;
        };
        if (typeof axiosError.response?.data?.message === 'string' && axiosError.response.data.message) {
            return axiosError.response.data.message;
        }
        if (typeof axiosError.message === 'string' && axiosError.message) {
            return axiosError.message;
        }
    }
    return fallback;
}

const LoginPage: React.FC = () => {
    const { login } = useAuth();
    const { isChristmasActive } = useSeasonalTheme();
    const navigate = useNavigate();
    const [loading, setLoading] = useState(false);
    const [messageApi, contextHolder] = message.useMessage();
    const [isForgotModalOpen, setIsForgotModalOpen] = useState(false);
    const [forgotLoading, setForgotLoading] = useState(false);
    const [forgotForm] = Form.useForm();

    const onFinish = async (values: LoginRequest) => {
        setLoading(true);
        try {
            const response = await authService.login(values);

            if (response.is_success && response.data) {
                await login();
                message.success('Login successful!');
                navigate('/dashboard', { replace: true });
            } else {
                messageApi.error(response.message || 'Login failed. Please try again.');
            }
        } catch (error: unknown) {
            messageApi.error(getApiErrorMessage(error, 'Login failed. Please try again.'));
        } finally {
            setLoading(false);
        }
    };

    const onForgotFinish = async (values: { email: string }) => {
        setForgotLoading(true);
        try {
            const response = await authService.forgotPassword(values.email);
            if (response.is_success) {
                messageApi.success('Chúng tôi đã gửi mật khẩu mới vào email của bạn. Vui lòng kiểm tra!');
                setIsForgotModalOpen(false);
                forgotForm.resetFields();
            } else {
                messageApi.error(response.message || 'Có lỗi xảy ra khi khôi phục mật khẩu.');
            }
        } catch (error: unknown) {
            messageApi.error(getApiErrorMessage(error, 'Có lỗi xảy ra khi khôi phục mật khẩu.'));
        } finally {
            setForgotLoading(false);
        }
    };

    return (
        <>
            {contextHolder}
            <div
                className="relative overflow-hidden min-h-screen flex items-center justify-start p-5 md:pl-32"
                style={{
                    backgroundImage: `url(${background})`,
                    backgroundSize: 'cover',
                    backgroundPosition: 'center',
                    backgroundRepeat: 'no-repeat'
                }}
            >
                {isChristmasActive && <LoginWinterCornerScene />}
                <div className="relative z-10 w-full max-w-[420px]">
                    {isChristmasActive && <LoginWreathOverlay />}
                    <Card
                        className="w-full rounded-2xl shadow-2xl transition-all duration-300 hover:shadow-3xl border-none backdrop-blur-sm bg-white/90"
                        styles={{
                            body: { padding: '40px' }
                        }}
                    >
                        <Flex vertical gap="large" className="w-full">
                            <div className="text-center">
                                <div className="flex justify-center mb-4">
                                    {isChristmasActive ? (
                                        <div className="w-24 h-24 rounded-full bg-white p-1.5 shadow-lg flex items-center justify-center overflow-hidden">
                                            <ChristmasRobotLogo />
                                        </div>
                                    ) : (
                                        <img
                                            src={logo}
                                            alt="Logo"
                                            className="w-24 h-24 rounded-full object-cover shadow-lg animate-bounce-subtle"
                                        />
                                    )}
                                </div>
                                <Title level={2} className="m-0 text-[#1a1a2e] font-bold tracking-tight">
                                    Welcome Back
                                </Title>
                                <Text className="text-gray-500 font-medium mt-2 block">
                                    Sign in to DUT AI Manager
                                </Text>
                                {isChristmasActive && (
                                    <div className="mt-3 flex justify-center">
                                        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-rose-50 text-rose-700 border border-rose-200">
                                            <span aria-hidden="true">🎄</span>
                                            <span>Merry Christmas · DUT AI Club</span>
                                        </span>
                                    </div>
                                )}
                            </div>

                        <Form
                            name="login"
                            onFinish={onFinish}
                            layout="vertical"
                            size="large"
                            requiredMark={false}
                            className="mt-4"
                        >
                            <Form.Item
                                name="email"
                                rules={[
                                    { required: true, message: 'Please enter your email' },
                                    { type: 'email', message: 'Please enter a valid email' },
                                ]}
                                className="mb-4"
                            >
                                <Input
                                    prefix={<UserOutlined className="text-[#667eea]" />}
                                    placeholder="Email"
                                    className="rounded-lg h-12 border-gray-200"
                                />
                            </Form.Item>

                            <Form.Item
                                name="password"
                                rules={[{ required: true, message: 'Please enter your password' }]}
                                className="mb-2"
                            >
                                <Input.Password
                                    prefix={<LockOutlined className="text-[#667eea]" />}
                                    placeholder="Password"
                                    className="rounded-lg h-12 border-gray-200"
                                />
                            </Form.Item>

                            <div style={{ textAlign: 'right', marginBottom: '24px' }}>
                                <Button
                                    type="link"
                                    onClick={() => setIsForgotModalOpen(true)}
                                    className="text-[#667eea] p-0 font-medium hover:text-[#764ba2]"
                                >
                                    Quên mật khẩu?
                                </Button>
                            </div>

                            <Form.Item className="mb-0">
                                <Button
                                    type="primary"
                                    htmlType="submit"
                                    loading={loading}
                                    block
                                    className="h-12 rounded-lg bg-linear-to-r from-[#667eea] to-[#764ba2] border-none text-base font-semibold shadow-md hover:opacity-90 transform transition hover:-translate-y-0.5 active:translate-y-0"
                                >
                                    {loading ? 'Signing in...' : 'Sign In'}
                                </Button>
                            </Form.Item>
                        </Form>
                        </Flex>
                    </Card>
                </div>
            </div>

            <Modal
                title={
                    <Title level={4} style={{ margin: 0, textAlign: 'center', color: '#1a1a2e' }}>
                        Khôi phục mật khẩu
                    </Title>
                }
                open={isForgotModalOpen}
                onCancel={() => {
                    setIsForgotModalOpen(false);
                    forgotForm.resetFields();
                }}
                footer={null}
                centered
                width={400}
            >
                <div style={{ padding: '12px 0' }}>
                    <Text type="secondary" style={{ display: 'block', textAlign: 'center', marginBottom: '24px' }}>
                        Nhập email tài khoản của bạn. Hệ thống sẽ tạo mật khẩu mới và gửi trực tiếp qua email.
                    </Text>
                    <Form
                        form={forgotForm}
                        onFinish={onForgotFinish}
                        layout="vertical"
                        size="large"
                    >
                        <Form.Item
                            name="email"
                            rules={[
                                { required: true, message: 'Vui lòng nhập email!' },
                                { type: 'email', message: 'Email không hợp lệ!' },
                            ]}
                        >
                            <Input
                                prefix={<UserOutlined className="text-[#667eea]" />}
                                placeholder="Email tài khoản"
                                className="rounded-lg h-12 border-gray-200"
                            />
                        </Form.Item>

                        <Form.Item style={{ marginBottom: 0 }}>
                            <Button
                                type="primary"
                                htmlType="submit"
                                loading={forgotLoading}
                                block
                                className="h-12 rounded-lg bg-linear-to-r from-[#667eea] to-[#764ba2] border-none text-base font-semibold shadow-md hover:opacity-90 transform transition hover:-translate-y-0.5"
                            >
                                Gửi yêu cầu
                            </Button>
                        </Form.Item>
                    </Form>
                </div>
            </Modal>
        </>
    );
};

export default LoginPage;
