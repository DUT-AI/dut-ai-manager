import { createContext, useContext } from 'react';
import type { UserResponse } from '../../users/types/user.types';

export interface AuthContextType {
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

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
