import { createContext, useContext } from 'react';
import type { UserReponseMe } from '../types/auth.types';

export interface AuthContextType {
  user: UserReponseMe | null;
  loading: boolean;
  isAuthenticated: boolean;
  login: () => Promise<UserReponseMe>;
  logout: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
  isAdminOrLeader: () => boolean;
  isOnlyMember: () => boolean;
  refreshUser: () => Promise<UserReponseMe | null>;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
