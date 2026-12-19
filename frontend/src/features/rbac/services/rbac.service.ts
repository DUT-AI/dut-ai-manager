import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type {
  RoleResponse,
  RoleCreate,
  RoleUpdate,
  PermissionResponse,
  PermissionCreate,
  PermissionUpdate,
  UserRolesResponse,
  UserRolesUpdate
} from '@/features/rbac/types/rbac.types';

export const rbacService = {
  // Roles
  getRoles: async (): Promise<ApiResponse<RoleResponse[]>> => {
    const response = await axiosInstance.get<ApiResponse<RoleResponse[]>>('/rbac/roles');
    return response.data;
  },

  getRoleById: async (id: number): Promise<ApiResponse<RoleResponse>> => {
    const response = await axiosInstance.get<ApiResponse<RoleResponse>>(`/rbac/roles/${id}`);
    return response.data;
  },

  createRole: async (data: RoleCreate): Promise<ApiResponse<RoleResponse>> => {
    const response = await axiosInstance.post<ApiResponse<RoleResponse>>('/rbac/roles', data);
    return response.data;
  },

  updateRole: async (id: number, data: RoleUpdate): Promise<ApiResponse<RoleResponse>> => {
    const response = await axiosInstance.put<ApiResponse<RoleResponse>>(`/rbac/roles/${id}`, data);
    return response.data;
  },

  deleteRole: async (id: number): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(`/rbac/roles/${id}`);
    return response.data;
  },

  // Permissions
  getPermissions: async (): Promise<ApiResponse<PermissionResponse[]>> => {
    const response = await axiosInstance.get<ApiResponse<PermissionResponse[]>>('/rbac/permissions');
    return response.data;
  },

  createPermission: async (data: PermissionCreate): Promise<ApiResponse<PermissionResponse>> => {
    const response = await axiosInstance.post<ApiResponse<PermissionResponse>>('/rbac/permissions', data);
    return response.data;
  },

  updatePermission: async (id: number, data: PermissionUpdate): Promise<ApiResponse<PermissionResponse>> => {
    const response = await axiosInstance.put<ApiResponse<PermissionResponse>>(`/rbac/permissions/${id}`, data);
    return response.data;
  },

  deletePermission: async (id: number): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(`/rbac/permissions/${id}`);
    return response.data;
  },

  // Linking
  addPermissionToRole: async (roleId: number, permId: number): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.post<ApiResponse<boolean>>(`/rbac/roles/${roleId}/permissions/${permId}`);
    return response.data;
  },

  removePermissionFromRole: async (roleId: number, permId: number): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(`/rbac/roles/${roleId}/permissions/${permId}`);
    return response.data;
  },

  getUserRoles: async (userId: number): Promise<ApiResponse<UserRolesResponse>> => {
    const response = await axiosInstance.get<ApiResponse<UserRolesResponse>>(`/rbac/users/${userId}/roles`);
    return response.data;
  },

  setUserRoles: async (userId: number, roleIds: number[]): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.put<ApiResponse<boolean>>(
      `/rbac/users/${userId}/roles`,
      { role_ids: roleIds } satisfies UserRolesUpdate
    );
    return response.data;
  },
};
