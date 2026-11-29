import React, { createContext, useContext, useState, useEffect } from 'react';
import { authService } from '../services/auth.service';
import { resetSessionExpiredState } from '../../../services/axiosInstance';
import type { UserResponse } from '../../users/types/user.types';

interface AuthContextType {
    user: UserResponse | null;
    loading: boolean;
    isAuthenticated: boolean;
    login: () => Promise<UserResponse>;
    logout: () => Promise<void>;
    hasPermission: (permission: string) => boolean;
    isAdminOrLeader: () => boolean;
    isOnlyMember: () => boolean;
    refreshUser: () => Promise<UserResponse | null>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
    const [user, setUser] = useState<UserResponse | null>(null);
    const [loading, setLoading] = useState(true);

    const fetchUser = async (): Promise<UserResponse | null> => {
        try {
            const response = await authService.getMe();
            if (response.is_success && response.data) {
                setUser(response.data);
                return response.data;
            }
            setUser(null);
            return null;
        } catch (error) {
            console.error('Failed to fetch user:', error);
            setUser(null);
            return null;
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchUser();
    }, []);

    const login = async (): Promise<UserResponse> => {
        resetSessionExpiredState();
        const authenticatedUser = await fetchUser();
        if (!authenticatedUser) {
            throw new Error(
                'Đăng nhập thành công nhưng không thể xác minh phiên làm việc. Vui lòng thử lại hoặc kiểm tra cài đặt cookie của trình duyệt.'
            );
        }
        return authenticatedUser;
    };

    const logout = async () => {
        try {
            await authService.logout();
        } catch (error) {
            console.error('Logout error:', error);
        } finally {
            setUser(null);
            resetSessionExpiredState();
        }
    };

    const hasPermission = (permission: string): boolean => {
        if (!user) return false;
        const roles = user.role_names?.map((r) => r.toLowerCase()) || [];
        if (roles.includes('admin')) return true;
        const perms = user.permissions || [];
        return perms.includes(permission);
    };

    const isAdminOrLeader = (): boolean => {
        if (!user) return false;
        const roles = user.role_names?.map((r) => r.toLowerCase()) || [];
        return roles.includes('admin') || roles.includes('leader');
    };

    const isOnlyMember = (): boolean => {
        if (!user) return false;
        const roles = user.role_names?.map((r) => r.trim().toLowerCase()) || [];
        if (roles.length === 0) return true;
        const memberAliases = ['teammate', 'member', 'thành viên', 'thanh vien'];
        return roles.every((r) => memberAliases.includes(r));
    };

    const value = {
        user,
        loading,
        isAuthenticated: !!user,
        login,
        logout,
        hasPermission,
        isAdminOrLeader,
        isOnlyMember,
        refreshUser: fetchUser,
    };

    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
    const context = useContext(AuthContext);
    if (context === undefined) {
        throw new Error('useAuth must be used within an AuthProvider');
    }
    return context;
};
